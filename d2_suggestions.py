"""D2 single local suggestion ledger. Candidates are never formal edits.
All callers use the same workspace-local sqlite connection. The job supplies
trusted scanner findings and server-owned scope, not untrusted model objects.
"""
from __future__ import annotations

import json
import re
from hashlib import sha256
from time import time
import sqlite3
from uuid import NAMESPACE_URL, uuid5
from fastapi import HTTPException

KINDS={"orphan","same-name","cross-domain-reference","missing-reference","prerequisite-gap","evidence-review"}
STATUSES={"pending","snoozed","ignored","expired","reviewed"}
HEX=re.compile(r"^[a-f0-9]{64}$")
TTL=30*86400
MAX_ITEMS=100000

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False)

def digest(value):
    return sha256(canonical(value).encode()).hexdigest()

def deny(code,message,status=409):
    raise HTTPException(status,{"code":code,"message":message})

def schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS d2_suggestions(
      id TEXT PRIMARY KEY, stable_key TEXT NOT NULL UNIQUE, revision INTEGER NOT NULL,
      fingerprint TEXT NOT NULL, payload TEXT NOT NULL, scope TEXT NOT NULL,
      status TEXT NOT NULL, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL,
      expires_at INTEGER NOT NULL, snooze_until INTEGER, expired_reason TEXT,
      proposal_id TEXT, proposal_fingerprint TEXT, receipt_id TEXT
    )""")
    if "receipt_id" not in {r[1] for r in conn.execute("PRAGMA table_info(d2_suggestions)")}:
        conn.execute("ALTER TABLE d2_suggestions ADD COLUMN receipt_id TEXT")
    conn.execute("CREATE INDEX IF NOT EXISTS d2_suggestions_order ON d2_suggestions(status,updated_at,id)")

def clean_finding(value):
    # Only the scanner's stable pointer and classification fields are stored.
    kind=value.get("kind")
    versions=value.get("sourceVersions")
    ids=value.get("endpointIds")
    if kind not in KINDS or not isinstance(versions,dict) or not versions or len(versions)>64:
        deny("candidate-shape","建议缺少可复核来源",422)
    if not all(isinstance(k,str) and k and isinstance(v,str) and HEX.fullmatch(v) for k,v in versions.items()):
        deny("candidate-version","建议来源版本不合法",422)
    if not isinstance(ids,list) or not ids or len(ids)>64 or not all(isinstance(x,str) and 0<len(x)<=160 for x in ids):
        deny("candidate-endpoints","建议端点不合法",422)
    result={"kind":kind,"endpointIds":sorted(set(ids)),"sourceVersions":dict(sorted(versions.items()))}
    for key,limit in (("claim",500),("conditions",500),("reason",1000)):
        val=value.get(key)
        if not isinstance(val,str) or not val or len(val)>limit:
            deny("candidate-shape","建议缺少有效复核说明",422)
        result[key]=val
    evidence=[]
    for p in value.get("evidence",[]):
        if not isinstance(p,dict) or versions.get(p.get("noteId"))!=p.get("sourceVersion"):continue
        off,n=p.get("offset"),p.get("length")
        if type(off)!=int or type(n)!=int or not 0<=off<=1048576 or not 1<=n<=1000:continue
        pointer={k:p[k] for k in ("noteId","sourceVersion","offset","length")}
        if p.get("independence") in ("independent","derivative","unknown"):
            pointer["independence"]=p["independence"]
        if pointer not in evidence:evidence.append(pointer)
    result["evidence"]=sorted(evidence,key=canonical)[:64]
    # Detailed scanner notices remain bounded, with no excerpts or raw content.
    if isinstance(value.get("relationId"),str):result["relationId"]=value["relationId"][:160]
    if value.get("independence") is not None:
        val=value["independence"]
        if isinstance(val,(str,int,bool)):result["independence"]=val
        elif isinstance(val,dict):result["independence"]={k:v for k,v in val.items() if isinstance(v,(str,int,bool)) and len(str(v))<250}
    if isinstance(value.get("details"),dict):
        safe={}
        def pointer_only(v,depth=0):
            if depth>4:return None
            if isinstance(v,(str,int,bool)) or v is None:return v if len(str(v))<=500 else None
            if isinstance(v,list):return [pointer_only(x,depth+1) for x in v[:64]]
            if isinstance(v,dict):return {str(k):pointer_only(x,depth+1) for k,x in v.items() if str(k).lower() not in {"body","excerpt","text","content","raw","original"}}
            return None
        safe=pointer_only(value["details"])
        if len(canonical(safe))<=16000:result["details"]=safe
    return result

def stable_key(finding):
    return digest([finding["kind"],finding["endpointIds"],finding["claim"],finding["conditions"],finding.get("relationId")])

class Ledger:
    """validate(payload,scope) -> (valid:bool, endpoints:list[dict], reason:str).
    The callback MUST consult current workspace/actual source versions and current
    scope authority, not just a cached index or caller-provided fields.
    It is injected so jobs and approval guards use identical access boundaries.
    """
    def __init__(self,conn,validate,now=None):
        self.conn=conn;self.validate=validate;self.now=now or time
        schema(conn)

    def _read(self,id):
        cur=self.conn.execute("SELECT * FROM d2_suggestions WHERE id=?",(id,))
        row=cur.fetchone()
        if row is None:return None
        return dict(zip((x[0] for x in cur.description),row))

    def _scope(self,row):return json.loads(row["scope"])
    def _payload(self,row):return json.loads(row["payload"])

    def _update(self,row,**changes):
        # Atomic expected-version update; never change another request's record.
        changes.update(revision=row["revision"]+1,updated_at=int(self.now()))
        args=list(changes.values())+[row["id"],row["revision"]]
        q="UPDATE d2_suggestions SET "+",".join(k+"=?" for k in changes)+" WHERE id=? AND revision=?"
        if self.conn.execute(q,args).rowcount!=1:deny("suggestion-version","建议已变更，请重新读取")
        return self._read(row["id"])

    def ingest(self,finding,scope):
        payload=clean_finding(finding);now=int(self.now())
        valid,endpoints,reason=self.validate(payload,scope)
        if not valid:return None
        key=stable_key(payload)
        uid=str(uuid5(NAMESPACE_URL,"cognisphere:d2:suggestion:"+key))
        fp=digest([payload,scope])
        row=self._read(uid)
        if row:
            # Identical repeated rounds neither reset snooze nor resurrect old
            # ignored/expired/reviewed records. New actual source/scope data
            # increments revision and clears every previous approval binding.
            if row["fingerprint"]==fp:return self.public(row)
            status="ignored" if row["status"]=="ignored" else "pending"
            row=self._update(row,fingerprint=fp,payload=canonical(payload),scope=canonical(scope),status=status,
                expires_at=now+TTL,snooze_until=None,expired_reason=None,proposal_id=None,proposal_fingerprint=None,receipt_id=None)
        else:
            if self.conn.execute("SELECT count(*) FROM d2_suggestions").fetchone()[0]>=MAX_ITEMS:
                deny("suggestion-limit","建议历史已达本地限制")
            self.conn.execute("""INSERT OR IGNORE INTO d2_suggestions
               (id,stable_key,revision,fingerprint,payload,scope,status,created_at,updated_at,expires_at)
               VALUES(?,?,1,?,?,?,'pending',?,?,?)""",(uid,key,fp,canonical(payload),canonical(scope),now,now,now+TTL))
            row=self._read(uid)
        return self.public(row)

    def refresh(self,row):
        if row["status"] in ("expired","reviewed"):return row
        now=int(self.now())
        valid,_,reason=self.validate(self._payload(row),self._scope(row))
        if not valid or row["expires_at"]<=now:
            return self._update(row,status="expired",expired_reason=reason if not valid else "建议已过期",
                                snooze_until=None,proposal_id=None,proposal_fingerprint=None)
        if row["status"]=="snoozed" and (row["snooze_until"] or 0)<=now:
            return self._update(row,status="pending",snooze_until=None,proposal_id=None,proposal_fingerprint=None)
        return row

    def public(self,row):
        payload=self._payload(row);valid,endpoints,reason=self.validate(payload,self._scope(row))
        # A withdrawn source must not reveal previously retained claim, title or
        # evidence. Expired metadata is only an ID/status plus generic message.
        if not valid:
            return dict(id=row["id"],revision=row["revision"],kind=payload["kind"],status="reviewed" if row["status"]=="reviewed" else "expired",
                proposalId=row["proposal_id"] if row["status"]=="reviewed" else None,changeId=row.get("receipt_id") if row["status"]=="reviewed" else None,claim="建议来源已不可用",conditions="",reason="来源或授权发生变化",endpoints=[],evidence=[],
                sourceVersions={},sourceRevision=None,fingerprint=row["fingerprint"],canPreview=False,blocking=["来源或授权发生变化"])
        status=row["status"]
        can=status=="pending" and payload["kind"] in ("cross-domain-reference","evidence-review") and len(endpoints)==2 and all(e.get("noteId") for e in endpoints)
        result={**payload,"id":row["id"],"revision":row["revision"],"status":status,"endpoints":endpoints,
            "fingerprint":row["fingerprint"],"sourceRevision":digest(payload["sourceVersions"]),
            "canPreview":can,"blocking":[] if can else [row["expired_reason"] or "仅供人工复核"],
            "snoozeUntil":row["snooze_until"],"expiresAt":row["expires_at"],"proposalId":row["proposal_id"],"changeId":row.get("receipt_id")}
        return result

    def query(self,status=None,cursor=None,limit=50,id=None,kind=None,endpointId=None):
        limit=max(1,min(100,int(limit)))
        if id:
            row=self._read(id);items=[self.public(self.refresh(row))] if row else []
            if status:items=[item for item in items if item["status"]==status]
            return dict(items=items,nextCursor=None,total=len(items))
        if status and status not in STATUSES:deny("suggestion-status","未知建议状态",422)
        if kind and kind not in KINDS:deny("suggestion-kind","未知建议类型",422)
        # No unbounded live source validation. SQLite filters index metadata,
        # then refreshes only a bounded keyset page. Expired metadata is
        # reconciled lazily; pending/expired counts are durable ledger counts,
        # not claims about unchecked live permission.
        clauses=[];params=[]
        if status:clauses.append("status=?");params.append(status)
        if kind:clauses.append("json_extract(payload,'$.kind')=?");params.append(kind)
        if endpointId:clauses.append("EXISTS(SELECT 1 FROM json_each(payload,'$.endpointIds') WHERE value=?)");params.append(endpointId)
        where=(" WHERE "+" AND ".join(clauses)) if clauses else ""
        suffix=(" AND " if where else " WHERE ")+"id>?" if cursor else ""
        args=params+([cursor] if cursor else [])
        candidates=self.conn.execute("SELECT id FROM d2_suggestions"+where+suffix+" ORDER BY id LIMIT ?",args+[limit+1]).fetchall()
        items=[];last=None
        for (uid,) in candidates[:limit]:
            last=uid;item=self.public(self.refresh(self._read(uid)))
            if not status or item["status"]==status:items.append(item)
        total=self.conn.execute("SELECT count(*) FROM d2_suggestions"+where,params).fetchone()[0]
        return dict(items=items,nextCursor=last if len(candidates)>limit else None,total=total,
                    totalIsLedgerCount=True)

    def require(self,id,expected_revision):
        row=self._read(id)
        if not row:deny("suggestion-not-found","建议不存在",404)
        row=self.refresh(row)
        if row["revision"]!=expected_revision:deny("suggestion-version","建议已变更，请重新读取")
        if row["status"] in ("expired","reviewed"):deny("suggestion-expired","旧建议已失效，不可重新提交")
        return row

    def state(self,id,expected_revision,action,until=None):
        row=self.require(id,expected_revision)
        status=row["status"];now=int(self.now())
        if action=="ignore" and status in ("pending","snoozed"):new="ignored";until=None
        elif action=="snooze" and status=="pending":
            new="snoozed";until=int(until or now+86400)
            if not now<until<=min(now+TTL,row["expires_at"]):deny("suggestion-snooze","暂缓时间不合法",422)
        elif action=="restore" and status in ("ignored","snoozed"):new="pending";until=None
        else:deny("suggestion-transition","建议状态不允许此操作")
        return self.public(self._update(row,status=new,snooze_until=until,proposal_id=None,proposal_fingerprint=None))

    def preview_binding(self,id,expected_revision):
        row=self.require(id,expected_revision)
        item=self.public(row)
        if not item["canPreview"]:deny("suggestion-preview","请先复核来源与两个正式端点")
        return dict(suggestionId=id,suggestionRevision=row["revision"],suggestionFingerprint=row["fingerprint"]),item

    def bind(self,binding,proposal_id,operation_fingerprint):
        row=self.require(binding["suggestionId"],binding["suggestionRevision"])
        if row["status"]!="pending" or row["fingerprint"]!=binding["suggestionFingerprint"]:
            deny("suggestion-expired","建议已失效")
        # Binding is not a new suggestion revision. Re-preview replaces the
        # approval pointer so an older C3 approval cannot be reused.
        q="UPDATE d2_suggestions SET proposal_id=?,proposal_fingerprint=? WHERE id=? AND revision=? AND fingerprint=? AND status='pending'"
        if self.conn.execute(q,(proposal_id,operation_fingerprint,row["id"],row["revision"],row["fingerprint"])).rowcount!=1:
            deny("suggestion-version","建议已变更")
        return binding

    def guard(self,binding,proposal_id,operation_fingerprint):
        row=self.require(binding["suggestionId"],binding["suggestionRevision"])
        if row["status"]!="pending" or row["fingerprint"]!=binding["suggestionFingerprint"] or row["proposal_id"]!=proposal_id or row["proposal_fingerprint"]!=operation_fingerprint:
            deny("suggestion-binding","旧审批不可提交，请再次预览")
        return True

    def committed(self,binding,proposal_id,operation_fingerprint,receipt_id=None):
        # C3 completion is already durable. Do not rerun source revision gates
        # after its own successful change, nor mistake commit for a second write.
        row=self._read(binding["suggestionId"])
        if row and row["revision"]==binding["suggestionRevision"] and row["proposal_id"]==proposal_id and row["proposal_fingerprint"]==operation_fingerprint:
            self._update(row,status="reviewed",receipt_id=receipt_id)
        return row

class Store(Ledger):
    def __init__(self,root,engine,home,conn):
        self.root=root;self.engine=engine;self.home=home
        self._graph_snapshot=None;self._permission_revision=None;self._source_checks={}
        super().__init__(conn,self._validate)

    def _lookup(self):
        import d2_index
        return d2_index.Lookup(self.conn,self.root,self.engine)

    def _snapshot(self):
        import d2_index
        if self._graph_snapshot is None:
            self._graph_snapshot=d2_index.live_graph(self.home,self.root,self.engine)
            self._permission_revision=d2_index.live_scope_revision(self.root,self.engine,self.home)
        return self._permission_revision,self._graph_snapshot

    @staticmethod
    def _relation_stamp(payload,graph):
        rid=payload.get("relationId")
        if not rid:return None
        for note in payload["sourceVersions"]:
            for rel in graph["relations"].get(note,[]):
                if rel["id"]==rid:
                    declared=payload.get("details",{}).get("proofRevision")
                    if "proofRevision" in payload.get("details",{}) and declared!=rel.get("proofRevision"):
                        return None
                    return digest([rid,rel.get("node"),rel.get("target"),rel.get("kind"),rel.get("proofRevision")])
        return None

    def _validate(self,payload,scope):
        import d2_index
        revision,graph=self._snapshot()
        if revision!=scope.get("permissionRevision"):
            return False,[],"权限或归属已改变"
        if payload.get("relationId") and (not scope.get("relationStamp") or self._relation_stamp(payload,graph)!=scope.get("relationStamp")):
            return False,[],"正式关系或依据已改变"
        lookup=self._lookup()
        versions=payload["sourceVersions"]
        for note,version in versions.items():
            current=lookup.by_note(note)
            if not current or current.get("sourceEpoch")!=scope.get("sourceEpochs",{}).get(note):
                return False,[],"原文版本或权限已改变"
            key=(note,version,current.get("sourceEpoch"))
            if key not in self._source_checks:
                self._source_checks[key]=d2_index.source_current(self.root,self.engine,self.home,note,version,self.conn,graph=graph)
            if not self._source_checks[key]:
                return False,[],"原文版本或权限已改变"
        endpoints=[]
        for uid in payload["endpointIds"]:
            item=d2_index.item(self.conn,uid)
            if not item or not item.get("allowed") or item.get("archived") or item.get("noteId") not in versions:
                return False,[],"建议端点已不可用"
            endpoints.append({k:item.get(k) for k in ("id","knowledgeId","noteId","title","planetIds")})
        return True,endpoints,""

    def refresh(self,row):
        if row.get("proposal_id") and row["status"]=="pending":
            from sqlalchemy import text
            with self.engine.begin() as db:
                if db.dialect.has_table(db,"c3_commits"):
                    raw=db.scalar(text("SELECT result FROM c3_commits WHERE instance=:instance AND proposal=:proposal"),
                          {"instance":library_api.instance_key(self.root),"proposal":row["proposal_id"]})
                    if raw:
                        return self._update(row,status="reviewed",receipt_id=json.loads(raw).get("changeId"))
        return super().refresh(row)

    def ingest(self,finding,lookup):
        import d2_index
        scope={"permissionRevision":self._snapshot()[0],"relationStamp":self._relation_stamp(finding,self._snapshot()[1]),
               "sourceEpochs":{note:(lookup.by_note(note) or {}).get("sourceEpoch") for note in finding["sourceVersions"]}}
        return super().ingest(finding,scope)


import c3_changes as c3
import notes, library_api, guide_api, guide_scopes
from typing import Literal
from pydantic import Field
from fastapi import APIRouter, Depends

class Query(c3.PathRequest):
    status:str|None=None
    cursor:str|None=None
    id:str|None=None
    kind:str|None=None
    endpointId:str|None=None
    limit:int=Field(default=50,ge=1,le=100)

class State(c3.PathRequest):
    expectedRevision:int=Field(ge=1)
    action:Literal["ignore","snooze","restore"]
    until:int|None=None

class Preview(c3.PathRequest):
    expectedRevision:int=Field(ge=1)
    relationKind:Literal["依赖","应用","对比"]|None=None
    claim:str|None=Field(default=None,min_length=1,max_length=500)
    conditions:str|None=Field(default=None,min_length=1,max_length=500)
    noteId:str|None=None
    sourceVersion:c3.V|None=None
    offset:int|None=Field(default=None,ge=0,le=1048576)
    length:int|None=Field(default=None,ge=1,le=1000)
    confirmOriginal:bool=False

def operations_hash(p):
    return digest([p["operations"],p["selected"]])

class Service:
    def __init__(self,home,active_workspace,database,c3Service):
        self.home=home;self.active=active_workspace;self.database=database;self.c3=c3Service

    def _store(self,root,conn):
        return Store(root,self.database(root),self.home,conn)

    from contextlib import contextmanager
    @contextmanager
    def approval_context(self,root,p):
        import d2_index
        if not p or not p.get("d2Suggestion"):
            yield;return
        # The graph transaction and local suggestion transaction share the
        # existing authorisation locks; hold the local writer fence until
        # actual C3 commit/rollback has resolved.
        conn=d2_index.connect(self.home,root)
        conn.execute("BEGIN IMMEDIATE")
        self._approval_conn=conn;self._formal_committed=False
        try:
            yield
            try:conn.commit()
            except sqlite3.Error:
                if not self._formal_committed:raise
                # The formal receipt is durable. A local acknowledgement
                # interrupted here is repaired by refresh/receipt retry.
                conn.rollback()
        except Exception:
            conn.rollback();raise
        finally:
            self._approval_conn=None;conn.close()

    def guard(self,root,p):
        binding=p.get("d2Suggestion")
        if not binding:return
        conn=getattr(self,"_approval_conn",None)
        if conn is None:deny("suggestion-context","必须通过正式审批入口复核建议")
        self._store(root,conn).guard(binding,p["proposalId"],operations_hash(p))

    def committed(self,root,p,result):
        binding=p.get("d2Suggestion")
        if not binding:return
        conn=getattr(self,"_approval_conn",None)
        if conn is not None:
            self._formal_committed=True
            try:self._store(root,conn).committed(binding,p["proposalId"],operations_hash(p),result.get("changeId"))
            except sqlite3.Error:conn.rollback()

    def routes(self,authorize):
        import d2_index
        api=APIRouter(prefix="/api/v2/maintenance/suggestions")
        locks=(notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK)
        from contextlib import ExitStack
        def enter():
            stack=ExitStack()
            for lock in locks:stack.enter_context(lock)
            return stack

        @api.post("/query",dependencies=[Depends(authorize)])
        def query(data:Query):
            with enter():
                root=self.active(data.path)
                with d2_index.connect(self.home,root) as conn:
                    result=self._store(root,conn).query(data.status,data.cursor,data.limit,data.id,data.kind,data.endpointId)
                    self.active(data.path)
                    return result

        @api.post("/{uid}/state",dependencies=[Depends(authorize)])
        def state(uid:str,data:State):
            with enter():
                root=self.active(data.path)
                with d2_index.connect(self.home,root) as conn:
                    result=self._store(root,conn).state(uid,data.expectedRevision,data.action,data.until)
                    self.active(data.path)
                    return result

        @api.post("/{uid}/preview",dependencies=[Depends(authorize)])
        def preview(uid:str,data:Preview):
            with enter():
                root=self.active(data.path)
                with d2_index.connect(self.home,root) as conn, self.database(root).begin() as db:
                    store=self._store(root,conn);binding,item=store.preview_binding(uid,data.expectedRevision)
                    endpoints=item["endpoints"]
                    node,target=(e["noteId"] for e in endpoints)
                    if item.get("details",{}).get("sourceNoteId")==target:node,target=target,node
                    ops=[]
                    if item["kind"]=="cross-domain-reference":
                        if not data.relationKind:deny("suggestion-kind","请选择明确的关系类型",422)
                        ops.append(dict(id="relation",kind="relation",action="create",reason="用户主动复核引用，预览关系",
                                        relation=dict(node=node,target=target,kind=data.relationKind)))
                        rid="relation"
                    else:
                        rid=item.get("relationId")
                        if not rid:deny("suggestion-relation","未找到原有正式关系",422)
                    # Never treat a bare link/AI synthesis or candidate itself
                    # as independent evidence. Only user-selected, current
                    # source span can be submitted as original via C3.
                    if not data.confirmOriginal or not all(x is not None for x in (data.claim,data.conditions,data.noteId,data.sourceVersion,data.offset,data.length)):
                        deny("suggestion-original","需要选择独立原始证据及对应结论、适用条件",422)
                    if item["sourceVersions"].get(data.noteId)!=data.sourceVersion:
                        deny("suggestion-source","所选来源不在本建议当前范围",403)
                    from uuid import uuid4
                    ops.append(dict(id="basis",kind="evidence",action="attach",reason="用户明确选择原始证据",
                        dependsOn=["relation"] if rid=="relation" else [],
                        evidence=dict(relationId=rid,noteId=data.noteId,sourceVersion=data.sourceVersion,
                                      offset=data.offset,length=data.length,claim=data.claim,conditions=data.conditions,method="original",stance="support")))
                    request=c3.PreviewRequest(path=data.path,title="复核知识建议",operations=[c3.Operation.model_validate(op) for op in ops])
                    result=self.c3.revise(root,db,request)
                    p=self.c3.local_plans(root)[result["proposalId"]]
                    # C3 creates only a preview; bind it before returning its
                    # ID to UI. A binding error invalidates the new approval.
                    try:
                        store.bind(binding,p["proposalId"],operations_hash(p));p["d2Suggestion"]=binding
                    except Exception:
                        p.update(status="cancelled",expiresAt=0)
                        raise
                    self.active(data.path)
                    return {**result,**binding,"d2SuggestionId":binding["suggestionId"]}

        return api
