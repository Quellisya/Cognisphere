"""C3 local graph approvals: no candidate is a formal write.

One transaction changes only approved objects, relation claims and audit.
Preview/checkpoint state and task authority belong to the current local
instance, never to the backup or the model.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit
from threading import RLock
from time import time, sleep
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, uuid4, uuid5

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import text

import approval
import guide_api
import guide_scopes
import guide_skills
import library_api
import notes

LOCK = RLock()
TTL = 300
MAX_PLANS = 100
KEY = Annotated[str, Field(min_length=1, max_length=160)]
V = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class PathRequest(Strict):
    path: str


class Relation(Strict):
    id: KEY | None = None
    node: KEY
    target: KEY
    kind: Literal["依赖", "应用", "对比"]


class Proof(Strict):
    id: KEY | None = None
    relationId: KEY
    noteId: KEY | None = None
    sourceVersion: V | None = None
    offset: int | None = Field(default=None, ge=0, le=1048576)
    length: int | None = Field(default=None, ge=1, le=1000)
    claim: str | None = Field(default=None, min_length=1, max_length=500)
    conditions: str | None = Field(default=None, min_length=1, max_length=500)
    method: Literal["original", "derivative"] = "original"
    originIds: list[KEY] = Field(default_factory=list, max_length=12)
    stance: Literal["support", "contradict"] = "support"


class Operation(Strict):
    id: KEY
    group: str = Field(default="变更", min_length=1, max_length=120)
    reason: str = Field(min_length=1, max_length=500)
    dependsOn: list[KEY] = Field(default_factory=list, max_length=50)
    kind: Literal["body", "relation", "evidence"]
    action: Literal["create", "reuse", "move", "remove", "update", "attach", "withdraw", "restore"]
    body: dict | None = None
    relation: Relation | None = None
    evidence: Proof | None = None


class ModelDraft(Strict):
    title: str = Field(min_length=1, max_length=120)
    operations: list[Operation] = Field(min_length=1, max_length=30)


class PreviewRequest(PathRequest):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    operations: list[Operation] | None = Field(default=None, min_length=1, max_length=100)
    selected: list[KEY] | None = Field(default=None, max_length=100)
    proposalId: KEY | None = None
    expectedVersion: int | None = Field(default=None, ge=1)


class RequestVersion(PathRequest):
    version: int = Field(ge=1)


class Confirm(RequestVersion):
    requestKey: KEY


class Undo(PathRequest):
    reason: str = Field(min_length=1, max_length=500)


class Policy(PathRequest):
    galaxyId: KEY | None = None
    write: Literal["allow", "deny"]
    expectedRevision: int = Field(ge=0)


class ScopeGrant(PathRequest):
    scopeId: KEY
    actions: list[Literal["relation","domain"]] = Field(min_length=1, max_length=2)
    allowed: bool


def fail(status, code, message, **detail):
    raise HTTPException(status, dict(code=code, message=message, **detail))


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def derived_id(plan_id, op_id):
    return str(uuid5(NAMESPACE_URL, "cognisphere:c3:" + plan_id + ":" + op_id))


def local_state_path(file):
    """Use the same local state file even past Win32 MAX_PATH.

    Only filesystem access is normalized: workspace identity and the hashed
    instance key are unchanged. The prefix also applies to the staging file
    in the same directory, preserving the atomic replacement contract.
    """
    path=Path(file)
    if os.name!="nt":return path
    absolute=os.path.abspath(path)
    if absolute.startswith("\\\\?\\"):return Path(absolute)
    if absolute.startswith("\\\\"):return Path("\\\\?\\UNC\\"+absolute[2:])
    return Path("\\\\?\\"+absolute)


def local_state_io(action):
    # Windows file scanners/readers can hold a briefly incompatible share
    # handle. Retry only the real transient share/access codes, at the same
    # path and privileges, for a bounded time. Persistent denial still fails.
    for delay in (.02,.05,.10,.20,None):
        try:return action()
        except OSError as exc:
            if os.name!="nt" or getattr(exc,"winerror",None) not in {5,32,33} or delay is None:raise
            sleep(delay)


def read_json(file, default):
    try:
        file=local_state_path(file)
        return json.loads(local_state_io(lambda:file.read_text("utf8")))
    except FileNotFoundError:
        return default
    except (OSError, TypeError, ValueError):
        fail(409,"local-state","无法读取变更检查点或权限")


def write_json(file, value):
    file=local_state_path(file)
    temp=file.with_name("stage-"+uuid4().hex+".tmp")
    failed=False
    try:
        local_state_io(lambda:file.parent.mkdir(parents=True,exist_ok=True))
        content=canonical(value)
        local_state_io(lambda:temp.write_text(content,"utf8"))
        local_state_io(lambda:temp.replace(file))
    except OSError:
        failed=True
    finally:
        try:local_state_io(lambda:temp.unlink(missing_ok=True))
        except OSError:failed=True
    if failed:fail(409,"local-state","无法保存变更检查点或权限")


def policy_path(home, root):
    return home/"approval-policy"/(library_api.instance_key(root)+".json")


def load_policy(home, root):
    return read_json(policy_path(home,root),dict(revision=0,default="allow",domains={}))


def public_policy(policy, sky):
    return dict(revision=policy["revision"],default=policy["default"],
        domains=[dict(id=uid,name=b["name"],write=policy["domains"].get(uid,policy["default"]),
                      overridden=uid in policy["domains"]) for uid,b in sky.items() if b["kind"]=="星系"])


def galaxies_for(ctx,uid):
    if uid in ctx["sky"]:
        return {d for d in library_api.ancestors(uid,ctx["sky"]) if ctx["sky"][d]["kind"]=="星系"}
    return {d for d in ctx["domain"].get(uid,set()) if ctx["sky"][d]["kind"]=="星系"}


def permitted(policy,ctx,uids):
    # Include each unassigned endpoint separately: a loose domain override
    # cannot silently waive the stricter global unassigned rule.
    for uid in set(uids):
        galaxies=galaxies_for(ctx,uid)
        if not all(policy["domains"].get(g,policy["default"])=="allow" for g in galaxies or {None}):
            return False
    return True


def link_rows(db):
    if not db.dialect.has_table(db,"knowledge_links"):
        return {}
    return {row["id"]:dict(row) for row in db.execute(text("SELECT * FROM knowledge_links ORDER BY id")).mappings()}


def evidence_rows(db):
    if not db.dialect.has_table(db,"c3_relation_evidence"):
        return {}
    return {uid:json.loads(raw) for uid,raw in db.execute(text("SELECT relation_id,record FROM c3_relation_evidence ORDER BY relation_id"))}


def managed(db,rid):
    return (db.dialect.has_table(db,"c3_relation_evidence") and
            db.scalar(text("SELECT 1 FROM c3_relation_evidence WHERE relation_id=:id"),dict(id=rid)) is not None)


def empty_proof():
    return dict(proofs={})


def no_original(value):
    """Audits preserve selected operations, not unneeded original content."""
    if isinstance(value,dict):
        return {key:no_original(item) for key,item in value.items() if key not in
                {"excerpt","noteTitle","source","nodeTitle","targetTitle"}}
    if isinstance(value,list):return [no_original(item) for item in value]
    return value


def normalize(s):
    return " ".join(s.split()).casefold()


def source_identity(source):
    # A known publication locator can show dependence even when two local
    # copies paraphrase or translate it. Arbitrary human labels (e.g. '实验')
    # are not unique IDs and cannot reliably establish sameness.
    if not isinstance(source,str):return None
    source=source.strip()
    if source.lower().startswith(("http://","https://")):
        try:
            url=urlsplit(source)
            return digest([url.hostname,url.port,url.path.rstrip("/"),url.query]) if url.hostname else None
        except ValueError:
            return None
    match=re.fullmatch(r"(?i)(doi|isbn):\s*(\S+)",source)
    return digest([match[1].casefold(),match[2].casefold().replace("-","") if match[1].casefold()=="isbn" else match[2].casefold()]) if match else None


def edge_key(edge):
    return [edge["node"],edge["target"],edge["kind"]]


def import_valid(edge):
    return edge.get("valid") is not False and all(edge.get(k) in
        (None,"confirmed","active","valid","已确认","已核验","有效") for k in ("status","state"))


def endpoints_present(edge,records,aliases):
    return all(uid in records and uid not in aliases for uid in (edge["node"],edge["target"]))


def anchor_verdict(db,edge,p,records,aliases=frozenset(),*,historical_limit=None):
    """Local anchor authority only. No originality aggregation or excerpt."""
    source=records.get(p["noteId"]) if p["noteId"] not in aliases else None
    valid=False;loc=None;current=None
    if source is not None:
        note=source[1];current=note["expected_version"];body=note["body"];start=p["offset"];length=p["length"]
        if current==p["sourceVersion"]:
            anchor=body[start:start+length]
            if len(anchor)==length and digest(anchor)==p["anchorDigest"]:loc=start
        else:
            # Use only the application's existing version store to check
            # a relocated anchor. No second copy of the original text is
            # kept in a proposal, relation, receipt, or backup audit.
            if historical_limit is not None and db.dialect.has_table(db,"note_versions"):
                length_bytes=db.scalar(text("SELECT length(raw) FROM note_versions WHERE node_id=:id AND version=:v ORDER BY seq DESC LIMIT 1"),
                                       dict(id=p["noteId"],v=p["sourceVersion"]))
                if length_bytes is not None and length_bytes>historical_limit:
                    raise HTTPException(503,"历史依据超出紧凑核验上限")
            try:
                _,old=notes.version_bytes(db,records,p["noteId"],p["sourceVersion"])
                anchor=old["body"][start:start+length]
            except HTTPException:
                anchor=""
            if anchor and digest(anchor)==p["anchorDigest"] and body.count(anchor)==1:
                loc=body.index(anchor)
        valid=(loc is not None and not p["withdrawn"] and p["relation"]==edge_key(edge)
               and (p["method"]!="original" or (note.get("metadata",{}).get("kind")!="ai"
                    and isinstance(note.get("source"),str) and bool(note["source"].strip())
                    and (not p.get("originKey") or source_identity(note["source"])==p["originKey"]))))
    return dict(present=source is not None,valid=valid,location=loc,currentVersion=current)


def proof_state(db,edge,bundle,records,aliases=frozenset()):
    """Re-evaluate only linked claims, not a note's unrelated edits.

    The exact original anchored text can be relocated after safe edits. A
    repeated ambiguous occurrence cannot turn a stale quote into evidence.
    A copied/AI/derivative note is never an independent original.
    """
    anchors={};details={}
    for uid,p in sorted(bundle["proofs"].items(),key=lambda pair:(pair[1]["ordinal"],pair[0])):
        source=records.get(p["noteId"]) if p["noteId"] not in aliases else None
        verdict=anchor_verdict(db,edge,p,records,aliases)
        anchors[uid]=verdict
        loc=verdict["location"]
        details[uid]=dict(excerpt=source[1]["body"][loc:loc+p["length"]] if source is not None and loc is not None and not p["withdrawn"] else "",
                          noteTitle=library_api.title(source[1]) if source else None,
                          source=source[1]["source"] if source else None)
    return reduce_proof_state(edge,bundle,anchors,endpoints_present(edge,records,aliases),details=details)


def reduce_proof_state(edge,bundle,anchors,endpoints_ok,*,details=None):
    """Pure existing cross-proof authority. All local anchor verdicts required."""
    if set(anchors)!=set(bundle["proofs"]):raise ValueError("incomplete anchor verdict set")
    entries=bundle["proofs"]
    found={}
    source_groups=set()
    stances={};independent_stances={};source_stances={};root_ids={}
    for uid,p in sorted(entries.items(),key=lambda pair:(pair[1]["ordinal"],pair[0])):
        verdict=anchors[uid]
        valid,loc,current=verdict["valid"],verdict["location"],verdict["currentVersion"]
        present=verdict["present"]
        detail=(details or {}).get(uid,{})
        matches=[(other_id,other) for other_id,other in entries.items()
                 if other["method"]=="original" and other["ordinal"]<p["ordinal"]
                 and normalize(p["claim"])==normalize(other["claim"])
                 and normalize(p["conditions"])==normalize(other["conditions"])
                 and (p["noteId"]==other["noteId"] or p["normalizedDigest"]==other["normalizedDigest"]
                      or (p.get("originKey") is not None and p["originKey"]==other.get("originKey")))]
        copied=bool(present and p["method"]=="original" and matches)
        prior=min(matches,key=lambda pair:(pair[1]["ordinal"],pair[0]))[0] if matches else uid
        root_ids[uid]=root_ids.get(prior,prior)
        # An identical quote does not create a second independent original.
        # A replacement with distinct proof can establish fresh support.
        found[uid]=dict(id=uid,noteId=p["noteId"],sourceVersion=p["sourceVersion"],currentVersion=current,
            offset=p["offset"] if loc is None else loc,sourceOffset=p["offset"],length=p["length"],claim=p["claim"],
            conditions=p["conditions"],method=p["method"],originIds=p["originIds"],stance=p["stance"],
            valid=valid,independent=valid and p["method"]=="original" and not copied,
            excerpt=detail.get("excerpt",""),withdrawn=p["withdrawn"], conflict=False,
            noteTitle=detail.get("noteTitle"),source=detail.get("source"))
        if valid and p["method"]=="original":
            group=(normalize(p["claim"]),normalize(p["conditions"]))
            if found[uid]["independent"]:
                source_groups.add((p["noteId"],group,p["stance"]))
                independent_stances.setdefault(group,set()).add(p["stance"])
            source_stances.setdefault((group,root_ids[uid]),set()).add(p["stance"])
            stances.setdefault(group,set()).add(p["stance"])
    # Derivatives are visible but only valid while their real origin is valid;
    # no derivative chain or exact copy may revive a withdrawn origin.
    for p in found.values():
        if p["method"]=="derivative":
            p["valid"] &= bool(p["originIds"]) and all(found.get(x,{}).get("independent",False) for x in p["originIds"])
        group=(normalize(p["claim"]),normalize(p["conditions"]))
        p["independentConflict"]=len(independent_stances.get(group,set()))>1
        p["sourceConflict"]=any(g==group and len(values)>1 for (g,_),values in source_stances.items())
        p["conflict"]=p["independentConflict"] or p["sourceConflict"]
    independent_conflict=any(len(k)>1 for k in independent_stances.values())
    source_conflict=any(len(k)>1 for k in source_stances.values())
    conflict=independent_conflict or source_conflict
    support=sum(1 for origin in source_groups if origin[2]=="support")
    required={tuple(key) for key in bundle.get("requiredClaims",[])}
    supported={group for _,group,stance in source_groups if stance=="support"}
    return dict(status="confirmed" if support and required<=supported and not conflict and import_valid(edge)
                and endpoints_ok else "pending",
                conflict=conflict,independentConflict=independent_conflict,sourceConflict=source_conflict,
                independentCount=support,evidence=list(found.values()),
                claimStates=[dict(claim=claim,conditions=cond,supported=(claim,cond) in supported,
                                  required=(claim,cond) in required,
                                  independentConflict=len(independent_stances.get((claim,cond),set()))>1,
                                  sourceConflict=any(g==(claim,cond) and len(values)>1 for (g,_),values in source_stances.items()),
                                  conflict=len(independent_stances.get((claim,cond),set()))>1 or
                                           any(g==(claim,cond) and len(values)>1 for (g,_),values in source_stances.items()))
                             for claim,cond in sorted(required|stances.keys())])


def _inactive_note_ids(db,rows):
    import surface_layout as surface
    sky=library_api.bodies(db);membership={}
    def add(uid,bid):
        if surface.is_planet(sky.get(bid),sky):membership.setdefault(uid,[]).append(bid)
    for plot in surface.rows(db):
        for uid in {plot["sourceNoteId"],*plot.get("noteRefs",[])}:add(uid,plot["planetId"])
    for row in rows:
        if row["kind"]=="投影":add(row["node"],row["target"])
    return {uid for uid,bids in membership.items() if not any(surface.active_body(bid,sky) for bid in bids)}


def effective_links(db, records, rows=None, aliases=frozenset()):
    """Exclude pending managed and archived-only edges from confirmed inference."""
    rows=list(link_rows(db).values() if rows is None else rows)
    managed_rows=evidence_rows(db);inactive=_inactive_note_ids(db,rows)
    return [dict(edge) for edge in rows if edge["kind"]=="投影" or
            (import_valid(edge) and endpoints_present(edge,records,aliases)
             and edge["node"] not in inactive and edge["target"] not in inactive and
             (edge["id"] not in managed_rows or
              proof_state(db,edge,managed_rows[edge["id"]],records,aliases)["status"]=="confirmed"))]


def readable_relation_note(ctx,uid):
    return uid in ctx["records"] and uid not in ctx["aliases"] and library_api.policy_for(
        ctx["policy"],galaxies_for(ctx,uid))["read"]


def active_relation_note(ctx,uid):
    import surface_layout as surface
    sky=ctx["sky"];planets=[bid for bid in ctx["domain"].get(uid,[]) if surface.is_planet(sky.get(bid),sky)]
    return not planets or any(surface.active_body(bid,sky) for bid in planets)


def redact_relation(row,ctx):
    """Live read projection only; does not modify stored proof validity."""
    if row is None:return None
    if any(not readable_relation_note(ctx,row[k]) for k in ("node","target")):return None
    all_proofs=row.get("evidence",[])
    accessible=[q for q in all_proofs if readable_relation_note(ctx,q.get("noteId"))]
    if len(accessible)==len(all_proofs):return row
    ids={q["id"] for q in accessible}
    claims={(normalize(q["claim"]),normalize(q["conditions"])) for q in accessible}
    states=row.get("claimStates",[])
    visible_states=[q for q in states if (normalize(q["claim"]),normalize(q["conditions"])) in claims]
    return {**row,"evidence":[{**q,"originIds":[i for i in q.get("originIds",[]) if i in ids]} for q in accessible],
            "claimStates":visible_states,"redactedEvidenceCount":len(all_proofs)-len(accessible),
            "redactedClaimCount":len(states)-len(visible_states)}

def pending_links(db,ctx,rows=None):
    """Visible pending identity only; never eligible for navigation/inference.

    Both original note endpoints must be locally available in at least one
    active domain and readable under the stricter applicable read policy.
    A denied source cannot be surfaced through a route or excerpt.
    """
    import surface_layout as surface
    sky=ctx["sky"];records=ctx["records"];aliases=ctx["aliases"]
    managed=evidence_rows(db)
    if rows is None:rows=link_rows(db).values()
    def available(uid):
        if not readable_relation_note(ctx,uid):return False
        members=ctx["domain"].get(uid,[])
        return any(surface.is_planet(sky.get(bid),sky) and surface.active_body(bid,sky) for bid in members)
    result=[]
    for edge in rows:
        if edge["kind"]=="投影" or edge["id"] not in managed:continue
        if not available(edge["node"]) or not available(edge["target"]):continue
        if proof_state(db,edge,managed[edge["id"]],records,aliases)["status"]=="pending":
            result.append({**edge,"status":"pending"})
    return result


def redact_commit_result(result,ctx):
    if "relationStates" not in result:return result
    return {**result,"relationStates":[visible for row in result["relationStates"]
                      if (visible:=redact_relation(row,ctx)) is not None]}


def named_relation(edge,bundles,ctx):
    if edge is None:return None
    def name(uid):
        return library_api.title(ctx["records"][uid][1]) if uid in ctx["records"] else uid
    if not readable_relation_note(ctx,edge["node"]) or not readable_relation_note(ctx,edge["target"]):return None
    return redact_relation({**edge,"nodeTitle":name(edge["node"]),"targetTitle":name(edge["target"]),
        **(proof_state(ctx["db"],edge,bundles[edge["id"]],ctx["records"],ctx["aliases"])
        if edge["id"] in bundles else dict(
            status="legacy" if import_valid(edge) and endpoints_present(edge,ctx["records"],ctx["aliases"]) else "pending",
            independentCount=0,evidence=[],conflict=False))},ctx)


class Service:
    def __init__(self,home,active_workspace,database,Body,persist,structure,record):
        self.home=home;self.active=active_workspace;self.database=database
        self.Body=Body;self.persist=persist;self.structure=structure;self.record=record
        self.plans={}

    def identity(self,root):
        return library_api.instance_key(root)

    def checkpoint(self,root):
        return local_state_path(self.home/"approval-checkpoints"/(self.identity(root)+".json"))

    def local_plans(self,root):
        current=self.plans.get(self.identity(root))
        if current is None:
            current=read_json(self.checkpoint(root),{})
            # No task authority or prior confirmation is renewed on restart.
            current={k:v for k,v in current.items() if v.get("status")=="paused"}
            self.plans[self.identity(root)]=current
        return current

    def plan(self,root,uid):
        if getattr(self,"journal_cleaned",None) and self.journal_cleaned(root,uid):fail(409,"source-cleared","原始会话已清理，不恢复未提交候选")
        plan=self.local_plans(root).get(uid)
        if plan is None:fail(404,"not-found","找不到当前工作区的提案")
        return plan

    def expect_version(self,plan,requested):
        if requested!=plan["version"]:fail(409,"version-conflict","提案版本已变化，请重新预览")
        if plan["status"] in {"cancelled","committed"}:
            fail(409,"finished","本提案已取消或完成")

    def save_checkpoints(self,root):
        # Persist paused drafts only, separately from the knowledge store.
        # Never persist task credentials, provider configuration or a sent payload.
        entries={}
        for uid,p in self.local_plans(root).items():
            if p["status"]=="paused":
                entries[uid]={**p,"grantRevision":None,"preview":None}
        write_json(self.checkpoint(root),entries)

    def state(self,root,db):
        ctx=library_api.context(self.home,root,db)
        ctx["db"]=db
        policy=load_policy(self.home,root)
        links=link_rows(db);proofs=evidence_rows(db)
        head=db.scalar(text("SELECT MAX(rowid) FROM c3_commits")) if db.dialect.has_table(db,"c3_commits") else None
        legacy=db.scalar(text("SELECT MAX(rowid) FROM graph_changes")) if db.dialect.has_table(db,"graph_changes") else None
        domain_head=db.scalar(text("SELECT MAX(rowid) FROM c4_commits")) if db.dialect.has_table(db,"c4_commits") else None
        rev={"工作区实例":self.identity(root),"星图":digest(list(ctx["sky"].values())),
             "关系":digest([links,proofs,ctx["membershipEpoch"],head,legacy,domain_head]),
             "笔记":digest([{k:v[1]["expected_version"] for k,v in ctx["records"].items()},ctx["epochs"]]),
             "权限":digest([ctx["policy"]["revision"],policy["revision"]])}
        return ctx,policy,links,proofs,rev

    def grant_check(self,root,ctx,scope_id,prior=None,action="relation"):
        identity=guide_api.profile_id(root)
        profile=guide_api.load_profile(self.home,identity)
        scope,chain=guide_scopes.get_scope(scope_id,identity,profile,ctx)
        if scope["parentId"]:fail(403,"child-readonly","子任务只能提交候选和证据，不能独立拥有结构批准权限")
        if (action not in scope.get("changeActions",[]) or scope.get("changePolicyRevision")!=load_policy(self.home,root)["revision"]
            or (prior is not None and prior!=scope.get("changeRevision"))):
            fail(403,"task-authority","当前任务未获关系提案许可或原许可已撤回")
        return scope,guide_scopes.eligible_chain(chain,ctx)

    def native_gate(self,root,db,ctx,scope_id,skill,prior=None):
        scope,ids=self.grant_check(root,ctx,scope_id,prior)
        latest=guide_skills.selected(db,skill["id"],skill["version"])
        if "create_relation" not in latest["capabilities"]:
            fail(403,"skill-capability","此 Skill 未声明关系提案能力")
        return scope,ids

    def revise(self,root,db,data):
        plans=self.local_plans(root)
        old=self.plan(root,data.proposalId) if data.proposalId else None
        if old:self.expect_version(old,data.expectedVersion)
        if old and old.get("d2Suggestion"):
            fail(409,"suggestion-repreview","请从当前建议重新复核来源并生成新预览")
        if old and old.get("undoOf") and data.operations is not None:
            fail(422,"undo-readonly","撤销内容只能由实际提交生成")
        if not old and (not data.operations or not data.title or data.expectedVersion is not None):
            fail(422,"draft","需要标题和至少一项真实变更")
        if not old and len(plans)>=MAX_PLANS:
            expired=[uid for uid,p in plans.items() if p["status"]!="paused" and p["expiresAt"]<time()]
            for uid in expired:del plans[uid]
            if len(plans)>=MAX_PLANS:fail(409,"draft-limit","提案过多，请先取消旧提案")
        p={**(old or dict(proposalId=str(uuid4()),version=0,origin="manual",scopeId=None,undoOf=None))}
        p["version"]+=1
        p.update(status="preview",expiresAt=int(time()+TTL),title=data.title or p.get("title"))
        if old and old["origin"]=="native":
            # The trusted UI may re-preview a stale/paused candidate as a
            # new manual approval, but never reuse expired AI task authority.
            try:
                ctx=self.state(root,db)[0]
                self.native_gate(root,db,ctx,old["scopeId"],old["skill"],old.get("grantRevision",-1) or -1)
            except HTTPException:
                p.update(origin="manual",scopeId=None,grantRevision=None,resumedManually=True)
        if data.operations is not None:
            if p["origin"]=="native" and any(op.kind=="body" for op in data.operations):
                fail(422,"native-scope","此原生提案只允许关系及依据，不得加入天体操作")
            p["operations"]=[op.model_dump(exclude_none=True) for op in data.operations]
        p["selected"]=list(data.selected) if data.selected is not None else (
            list(p.get("selected",[])) if old and data.operations is None else [op["id"] for op in p["operations"]])
        result,_,_=self.build(root,db,p)
        p["preview"]=result;plans[p["proposalId"]]=p
        if old and old["status"]=="paused":
            try:self.save_checkpoints(root)
            except Exception:
                plans[p["proposalId"]]=old;raise
        if getattr(self,"journal_hook",None):self.journal_hook(root,p)
        return result

    def native(self,root,db,ctx,draft,scope_id,skill,prior):
        p=dict(proposalId=str(uuid4()),version=1,status="preview",title=draft.title,origin="native",
               scopeId=scope_id,skill=dict(id=skill["id"],version=skill["version"]),grantRevision=prior,undoOf=None,
               expiresAt=int(time()+TTL),operations=[op.model_dump(exclude_none=True) for op in draft.operations],
               selected=[op.id for op in draft.operations])
        if any(op.kind=="body" for op in draft.operations):
            fail(422,"native-scope","此工具只可提出关系及依据，不可操作天体")
        self.native_gate(root,db,ctx,scope_id,skill,prior)
        result,_,_=self.build(root,db,p)
        if result["blocking"] or any(not item["allowed"] for item in result["items"]):
            fail(403,"native-candidate","原生提案超出许可或依赖/依据无效，不进行任何正式修改")
        plans=self.local_plans(root)
        if len(plans)>=MAX_PLANS:fail(409,"draft-limit","提案数已达上限，请取消旧提案")
        p["preview"]=result
        return p,result

    def register_native(self,root,db,p):
        result,_,_=self.build(root,db,p)
        if result["baseRevision"]!=p["preview"]["baseRevision"] or result["blocking"]:
            fail(409,"baseline-conflict","领域资料已变化，未保存旧提案，请重新讨论")
        plans=self.local_plans(root)
        if len(plans)>=MAX_PLANS:fail(409,"draft-limit","提案数已达上限，请取消旧提案")
        p["preview"]=result;plans[p["proposalId"]]=p
        if getattr(self,"journal_hook",None):self.journal_hook(root,p)
        return result

    def build(self,root,db,p):
        ctx,policy,links,proofs,revision=self.state(root,db)
        old_sky=ctx["sky"]
        if p.get("undoOf"):
            return self.build_undo(root,db,p,ctx,policy,links,proofs,revision)
        ops={op["id"]:op for op in p["operations"]}
        if len(ops)!=len(p["operations"]) or len(set(p["selected"]))!=len(p["selected"]) or set(p["selected"])-ops.keys():
            fail(422,"selection","操作 ID 或选择重复、未知")
        selected=set(p["selected"]);errors={};items={};ordered=[];done=set();visiting=set()
        proof_ids={op_id:derived_id(p["proposalId"],op_id) for op_id,op in ops.items() if op["kind"]=="evidence" and op["action"]=="attach"}
        relation_ids={op_id:derived_id(p["proposalId"],op_id) for op_id,op in ops.items() if op["kind"]=="relation" and op["action"]=="create"}
        body_ids={op.get("body",{}).get("id"):op_id for op_id,op in ops.items() if op["kind"]=="body" and op["action"]=="create"}
        def visit(uid):
            if uid in visiting:fail(422,"dependency-cycle","批次依赖成环")
            if uid in done:return
            visiting.add(uid)
            op=ops[uid];dep=list(op["dependsOn"])
            # Use the operation ID, not an unapproved permanent entity ID, to
            # resolve a relationship or its proof inside a proposed batch.
            if op["kind"]=="body" and op.get("body",{}).get("parent") in body_ids:
                dep.append(body_ids[op["body"]["parent"]])
            if op["kind"]=="evidence" and op.get("evidence"):
                e=op["evidence"]
                if e["relationId"] in relation_ids:dep.append(e["relationId"])
                dep.extend(k for k in e["originIds"] if k in proof_ids)
            if len(set(op["dependsOn"]))!=len(op["dependsOn"]) or any(d not in ops for d in dep):
                fail(422,"dependency","批次包含未知或重复的依赖")
            for d in dict.fromkeys(dep):visit(d)
            visiting.remove(uid);done.add(uid);ordered.append((uid,list(dict.fromkeys(dep))))
        for uid in ops:visit(uid)
        sky=dict(old_sky);after_links=dict(links);after_proofs=json.loads(canonical(proofs))
        scope_ids=None;scope_galaxies=None
        if p["origin"]=="native":
            scope,scope_ids=self.native_gate(root,db,ctx,p["scopeId"],p["skill"],p["grantRevision"])
            scope_galaxies=set(scope["galaxyIds"])
        def authorized(op_ids):
            if not permitted(policy,ctx,op_ids):
                fail(403,"domain-denied","此变更的至少一个端点或依据所在星系禁止结构修改")
            if scope_ids is not None and any(uid not in scope_ids or not galaxies_for(ctx,uid)<=scope_galaxies for uid in op_ids):
                fail(403,"task-denied","端点或依据超出本任务的当前可见范围")
        def old_shape(edge):
            return named_relation(edge,proofs,ctx)
        def validate_relation(r):
            if not r or r["node"]==r["target"] or not {r["node"],r["target"]}<=ctx["records"].keys()-ctx["aliases"].keys():
                fail(422,"endpoint","关系需两条不同且可解析的稳定原始笔记 ID")
            authorized((r["node"],r["target"]))
            if any(not readable_relation_note(ctx,uid) for uid in (r["node"],r["target"])):
                fail(403,"relation-read-denied","关系两端当前读取权限不足")
        def bundle_auth(bundle,r):
            prior_ids=[x["noteId"] for x in bundle["proofs"].values() if x["noteId"] in ctx["records"] and not x["withdrawn"]]
            authorized([r["node"],r["target"],*prior_ids])
        needs_basis={};touched_relations=set();revised_bodies=set()
        for uid,dep in ordered:
            op=ops[uid];kind=op["kind"];action=op["action"]
            item={k:op[k] for k in ("id","group","kind","action","reason")}
            item.update(dependsOn=dep,before=None,after=None,allowed=True)
            fields=[f for f in ("body","relation","evidence") if op.get(f) is not None]
            try:
                if fields!=[kind]:
                    fail(422,"shape","操作类型和参数必须一致，不能夹带其他参数")
                if any(d not in selected or d in errors for d in dep):
                    if uid in selected:
                        fail(422,"dependency-selection","本项依赖未获批准或无效，请明确补选或撤选本分支")
                    item.update(issue="选定上游后可重新检查本项")
                    items[uid]=item
                    continue
                if kind=="body":
                    if action not in {"create","reuse","move","remove"} or not op["body"].get("id"):
                        fail(422,"body-shape","天体操作需明确 ID 和允许的动作")
                    if set(op["body"])-self.Body.model_fields.keys():
                        fail(422,"body-shape","天体含不受支持的字段")
                    body=self.Body.model_validate(op["body"],strict=True).model_dump(exclude_none=True)
                    bid=body["id"];prior=sky.get(bid);item.update(before=prior,after=None if action=="remove" else body)
                    if bid in revised_bodies:fail(422,"duplicate-target","同一对象不可重复变更")
                    if action=="create":
                        if bid in sky or bid in ctx["records"]:fail(409,"body-conflict","实体 ID 已被占用")
                        if not permitted(policy,{**ctx,"sky":sky},[body["parent"]] if body["parent"] else [""]):
                            fail(403,"domain-denied","归属范围不允许创建")
                    else:
                        if prior is None:fail(409,"body-missing","原实体不存在")
                        if not permitted(policy,{**ctx,"sky":sky},[bid,body["parent"]] if body["parent"] else [bid]):
                            fail(403,"domain-denied","原归属或目标归属禁止调整")
                        if body!=({**prior,"parent":body["parent"]} if action=="move" else prior):
                            fail(409,"body-conflict","操作不得覆盖既有名称、类型、坐标或其他字段")
                    if uid in selected:
                        revised_bodies.add(bid)
                        if action=="remove":del sky[bid]
                        elif action!="reuse":sky[bid]=body
                elif kind=="relation":
                    if action not in {"create","update","remove","reuse"}:
                        fail(422,"relation-shape","不支持的关系操作")
                    r=op["relation"];rid=relation_ids[uid] if action=="create" else r.get("id")
                    if (action=="create" and r.get("id") is not None) or not rid:
                        fail(422,"relation-id","新关系由服务器分配 ID，修改需稳定原关系 ID")
                    edge={**r,"id":rid};old=after_links.get(rid);item.update(before=old_shape(old),after=None if action=="remove" else old_shape(edge))
                    if rid in touched_relations:fail(422,"duplicate-target","同一关系不可重复调整")
                    if action=="create":
                        if old:fail(409,"relation-conflict","关系 ID 已存在")
                    else:
                        if not old or old["kind"]=="投影":fail(404,"relation-missing","正式关系不存在")
                        authorized((old["node"],old["target"]))
                        if action!="update" and old!=edge:
                            fail(409,"relation-conflict","原关系方向或类型已经变化")
                        if rid in after_proofs:
                            bundle_auth(after_proofs[rid],old)
                    validate_relation(edge)
                    if action in {"create","update"} and any(other["id"]!=rid and edge_key(other)==edge_key(edge) for other in after_links.values()):
                        fail(409,"duplicate-relation","已有同方向同类型关系，请选择复用")
                    if uid in selected and action!="reuse":
                        touched_relations.add(rid)
                        if action=="remove":
                            del after_links[rid];after_proofs.pop(rid,None)
                        else:
                            after_links[rid]=edge
                            after_proofs.setdefault(rid,empty_proof())
                            needs_basis[rid]=uid
                else:
                    if action not in {"attach","withdraw","restore"}:fail(422,"proof-shape","不支持的依据操作")
                    e=op["evidence"];rid=relation_ids.get(e["relationId"],e["relationId"])
                    edge=after_links.get(rid)
                    if not edge or edge["kind"]=="投影":
                        fail(422,"proof-edge","依据必须对应实际关系或同批获选关系")
                    validate_relation(edge)
                    bundle=after_proofs.get(rid,empty_proof())
                    bundle_auth(bundle,edge)
                    if action=="withdraw":
                        evidence_id=e.get("id")
                        before=bundle["proofs"].get(evidence_id)
                        if not before or before["withdrawn"]:
                            fail(409,"proof-missing","依据已撤回或不存在")
                        authorized([edge["node"],edge["target"],before["noteId"]])
                        after={**before,"withdrawn":True}
                    elif action=="restore":
                        if p["origin"]!="manual":fail(403,"proof-restore-user","恢复原依据必须由创造者明确预览")
                        evidence_id=e.get("id")
                        before=bundle["proofs"].get(evidence_id)
                        if not before or not before["withdrawn"]:
                            fail(409,"proof-restore-state","只恢复已撤回的稳定原依据")
                        if any(e.get(key) is not None for key in ("noteId","sourceVersion","offset","length","claim","conditions")):
                            fail(422,"proof-restore-shape","恢复原依据不重新指定来源、结论或片段")
                        authorized([edge["node"],edge["target"],before["noteId"]])
                        if any(not active_relation_note(ctx,uid) for uid in (edge["node"],edge["target"])):
                            fail(409,"proof-restore-archived","已归档端点不能恢复正式航道")
                        for source_id in (edge["node"],edge["target"],before["noteId"]):
                            if source_id not in ctx["records"] or source_id in ctx["aliases"] or not library_api.policy_for(
                                ctx["policy"],galaxies_for(ctx,source_id))["read"]:
                                fail(403,"proof-restore-source","原依据或关系端点当前不可访问")
                        after={**before,"withdrawn":False}
                        repaired={**bundle,"proofs":{**bundle["proofs"],evidence_id:after}}
                        check=next(q for q in proof_state(db,edge,repaired,ctx["records"],ctx["aliases"])["evidence"] if q["id"]==evidence_id)
                        if not check["valid"]:
                            fail(409,"proof-restore-anchor","原依据锚点、版本或依赖源当前无效，不能恢复")
                    else:
                        evidence_id=proof_ids[uid];note_id=e.get("noteId")
                        needed={"noteId","sourceVersion","offset","length","claim","conditions"}
                        if not needed<=e.keys() or note_id not in ctx["records"] or note_id in ctx["aliases"] or e.get("id"):
                            fail(422,"proof-source","依据需稳定原文、版本、位置、结论与适用条件")
                        authorized([edge["node"],edge["target"],note_id])
                        if not readable_relation_note(ctx,note_id):
                            fail(403,"proof-read-denied","原始依据当前读取权限不足")
                        note=ctx["records"][note_id][1];pos=e["offset"];length=e["length"]
                        quote=note["body"][pos:pos+length]
                        if note["expected_version"]!=e["sourceVersion"] or len(quote)!=length or not quote.strip():
                            fail(409,"proof-version","原文或指定位置已变，请重选依据")
                        roots=[proof_ids.get(i,i) for i in e["originIds"]]
                        if e["method"]=="original" and (roots or note.get("metadata",{}).get("kind")=="ai"):
                            fail(422,"proof-origin","AI 摘要、转引或有上游来源的材料不是独立原始证据")
                        for source_id in roots:
                            original=bundle["proofs"].get(source_id)
                            if not original or original["method"]!="original" or original["relation"]!=edge_key(edge):
                                fail(422,"proof-origin","转引必须追溯到同一关系的真实原始依据")
                            authorized([edge["node"],edge["target"],original["noteId"]])
                            if (normalize(e["claim"]),normalize(e["conditions"]),e["stance"])!=(
                                    normalize(original["claim"]),normalize(original["conditions"]),original["stance"]):
                                fail(422,"proof-claim","原始依据只证明对应具体结论及适用条件")
                        if len(set(roots))!=len(roots) or evidence_id in bundle["proofs"]:
                            fail(422,"proof-duplicate","依据重复")
                        before=None
                        after=dict(noteId=note_id,sourceVersion=e["sourceVersion"],offset=pos,length=length,
                            anchorDigest=digest(quote),normalizedDigest=digest(normalize(quote)),
                            originKey=source_identity(note["source"]),claim=e["claim"],conditions=e["conditions"],method=e["method"],originIds=roots,
                            stance=e["stance"],relation=edge_key(edge),withdrawn=False,
                            ordinal=max((s["ordinal"] for s in bundle["proofs"].values()),default=0)+1)
                    def show(proof):
                        if proof is None or not readable_relation_note(ctx,proof["noteId"]):return None
                        preview_state=proof_state(db,edge,{**bundle,"proofs":{**bundle["proofs"],evidence_id:proof}},ctx["records"],ctx["aliases"])
                        return {**next(value for value in preview_state["evidence"] if value["id"]==evidence_id),"relationId":rid}
                    item.update(before=show(before),after=show(after))
                    if uid in selected:
                        bundle["proofs"][evidence_id]=after
                        after_proofs[rid]=bundle
            except ValidationError:
                errors[uid]="天体字段不合法"
            except HTTPException as exc:
                errors[uid]=exc.detail["message"] if isinstance(exc.detail,dict) else str(exc.detail)
            if uid in errors:item.update(allowed=False,issue=errors[uid])
            items[uid]=item
        for rid,uid in needs_basis.items():
            edge=after_links[rid];bundle=after_proofs[rid]
            basis=proof_state(db,edge,bundle,ctx["records"],ctx["aliases"])
            keys=sorted({(normalize(r["claim"]),normalize(r["conditions"])) for r in basis["evidence"] if r["independent"] and r["stance"]=="support"})
            bundle["requiredClaims"]=[list(k) for k in keys]
            if not keys or basis["status"]!="confirmed":
                errors[uid]="新建或调整需针对当前方向及条件的独立有效原始依据，矛盾项需先复核"
                # Item is selectable but pending its chosen basis; the
                # preview cannot confirm until required evidence is selected.
                items[uid].update(issue=errors[uid])
            items[uid]["after"]=named_relation(edge,after_proofs,ctx)
        for uid in sky:
            cursor=uid;seen=set()
            while cursor:
                if cursor not in sky or cursor in seen:
                    errors["hierarchy"]="存在依赖、缺少父级或归属成环，请调整选择";break
                seen.add(cursor);cursor=sky[cursor]["parent"]
            if "hierarchy" in errors:break
        removed=old_sky.keys()-sky.keys()
        if any(r["kind"]=="投影" and r["target"] in removed for r in after_links.values()) or any(
                ref["planetId"] in removed for refs in ctx["refs"].values() for ref in refs):
            errors["saved-deps"]="待删除天体仍有知识投影或正式地块，请先保留或迁移"
        before=dict(bodies=old_sky,links=links,proofs=proofs)
        after=dict(bodies=sky,links=after_links,proofs=after_proofs)
        blocking=[issue for uid,issue in errors.items() if uid in selected or uid in {"hierarchy","saved-deps"}]
        if not selected or before==after:blocking.append("没有获选的有效变更")
        return self.projection(p,revision,ctx,before,after,[items[k] for k in ops],blocking),before,after

    def projection(self,p,revision,ctx,before,after,items,blocking):
        active_edges={uid for uid in before["links"].keys()|after["links"].keys()
                      if before["links"].get(uid)!=after["links"].get(uid) or before["proofs"].get(uid)!=after["proofs"].get(uid)}
        def view(material):
            return [row for uid,edge in sorted(material["links"].items())
                    if uid in active_edges and edge["kind"]!="投影"
                    if (row:=named_relation(edge,material["proofs"],ctx)) is not None]
        node_ids={edge[k] for material in (before,after) for uid,edge in material["links"].items()
                  if uid in active_edges and all(readable_relation_note(ctx,edge[k]) for k in ("node","target"))
                  for k in ("node","target")}
        targets=[]
        for uid in sorted(node_ids):
            if readable_relation_note(ctx,uid):
                info=library_api.info(ctx,uid)
                targets.append(dict(id=uid,title=info["title"],planetId=next(iter(info["planetIds"]),None),
                                    galaxyId=next(iter(info["galaxyIds"]),None)))
        return {**{k:p[k] for k in ("proposalId","version","title","origin","scopeId","status","expiresAt","selected")},
                "undoOf":p.get("undoOf"),"resumedManually":p.get("resumedManually",False),
                "baseRevision":revision,"items":items,"blocking":list(dict.fromkeys(blocking)),
                "bodiesBefore":list(before["bodies"].values()),"bodiesAfter":list(after["bodies"].values()),
                "relationsBefore":view(before),"relationsAfter":view(after),"targets":targets}

    def build_undo(self,root,db,p,ctx,policy,links,proofs,revision):
        saved=db.execute(text("SELECT rowid,* FROM c3_commits WHERE id=:id"),dict(id=p["undoOf"])).mappings().first()
        if not saved or saved["undo_of"] or db.scalar(text("SELECT 1 FROM c3_commits WHERE undo_of=:id"),dict(id=p["undoOf"])):
            fail(409,"undo-finished","此提交不存在、已经撤销或不是可逆原提交")
        delta=json.loads(saved["delta"]);summary=json.loads(saved["summary"])
        history=[json.loads(raw) for raw in db.scalars(text("SELECT delta FROM c3_commits WHERE rowid>:seq"),dict(seq=saved["rowid"]))]
        before=dict(bodies=ctx["sky"],links=links,proofs=proofs)
        after={key:vals.copy() for key,vals in before.items()};blocking=[];items=[]
        for model,changes in delta.items():
            for uid,(prior,applied) in changes.items():
                if before[model].get(uid)!=applied or any(uid in later[model] for later in history):
                    blocking.append("目标已有后续修改，不覆盖之后的内容")
                kinds={"bodies":"sky","links":"link"}
                epoch=summary["chronicleEpoch"]
                if model in kinds and db.dialect.has_table(db,"chronicle_changes") and db.scalar(text(
                    "SELECT 1 FROM chronicle_changes WHERE seq>:seq AND object_id=:id AND kind=:kind LIMIT 1"),
                    dict(seq=epoch,id=uid,kind=kinds[model])):
                    blocking.append("目标已有后续结构变更，不覆盖之后的内容")
                if prior is None:after[model].pop(uid,None)
                else:after[model][uid]=prior
                if model=="links":
                    for e in (applied,prior):
                        if e and (not permitted(policy,ctx,[e["node"],e["target"]]) or any(not readable_relation_note(ctx,u) for u in (e["node"],e["target"]))):
                            blocking.append("当前两端权限禁止逆向调整")
                if model=="proofs":
                    edge=before["links"].get(uid) or after["links"].get(uid)
                    proof_sources=[entry["noteId"] for bundle in (applied,prior) if bundle for entry in bundle["proofs"].values()
                                   if not entry["withdrawn"] and entry["noteId"] in ctx["records"]]
                    if edge and (not permitted(policy,ctx,[edge["node"],edge["target"],*proof_sources]) or any(not readable_relation_note(ctx,u) for u in (edge["node"],edge["target"],*proof_sources))):
                        blocking.append("当前关系或原始依据的归属权限禁止撤销")
                if model=="bodies":
                    candidates=[(b.get("parent") or b["id"]) for b in (applied,prior) if b]
                    if not permitted(policy,ctx,candidates):
                        blocking.append("当前归属权限禁止逆向调整")
                items.append(dict(id=model+":"+uid,group="撤销本次实际提交",reason=p["reason"],
                    kind={"bodies":"body","links":"relation","proofs":"evidence"}[model],action="undo",
                    before=(named_relation(applied,proofs,ctx) if model=="links" else applied if model=="bodies" else None),
                    after=(named_relation(prior,after["proofs"],ctx) if model=="links" else prior if model=="bodies" else None),
                    dependsOn=[],allowed=True))
        removed=before["bodies"].keys()-after["bodies"].keys()
        if any(b["parent"] and b["parent"] not in after["bodies"] for b in after["bodies"].values()) or any(
            r["kind"]=="投影" and r["target"] in removed for r in after["links"].values()) or any(
            r["planetId"] in removed for refs in ctx["refs"].values() for r in refs):
            blocking.append("目标已有后续天体、笔记投影或地块，撤销会破坏依赖")
        if removed and db.dialect.has_table(db,"cognitive_tasks") and any(
                json.loads(raw).get("body_id") in removed for raw in db.scalars(text("SELECT snapshot FROM cognitive_tasks"))):
            blocking.append("目标已有后续学习任务，请保留正式对象")
        removed_links=before["links"].keys()-after["links"].keys()
        if removed_links and db.dialect.has_table(db,"contributions") and any(
                json.loads(raw).get("link") in removed_links for raw in db.scalars(text("SELECT event FROM contributions"))):
            blocking.append("此关系已有独立成果，请保留后续学习证据")
        p["selected"]=[item["id"] for item in items]
        return self.projection(p,revision,ctx,before,after,items,blocking),before,after

    def read_relations(self,root,db):
        ctx,_,links,proofs,_=self.state(root,db)
        return {"relations":[row for e in links.values() if e["kind"]!="投影"
                             if (row:=named_relation(e,proofs,ctx)) is not None]}

    def confirm(self,root,db,uid,data):
        db.exec_driver_sql("BEGIN IMMEDIATE")
        db.execute(text("""CREATE TABLE IF NOT EXISTS c3_commits (
            id TEXT PRIMARY KEY, instance TEXT NOT NULL, request_key TEXT NOT NULL,
            proposal TEXT NOT NULL, version INTEGER NOT NULL, undo_of TEXT UNIQUE,
            signature TEXT NOT NULL, summary TEXT NOT NULL, delta TEXT NOT NULL, result TEXT,
            UNIQUE(instance,request_key), UNIQUE(instance,proposal))"""))
        instance=self.identity(root);signature=digest([uid,data.version])
        old=db.execute(text("SELECT * FROM c3_commits WHERE instance=:instance AND request_key=:key"),
                       dict(instance=instance,key=data.requestKey)).mappings().first()
        if old:
            if old["signature"]!=signature:
                fail(409,"request-conflict","幂等键已用于其他内容")
            result=json.loads(old["result"])
            current=self.state(root,db)[0]
            return redact_commit_result(result,current)
        old=db.execute(text("SELECT * FROM c3_commits WHERE instance=:instance AND proposal=:id"),
                       dict(instance=instance,id=uid)).mappings().first()
        if old:
            if old["signature"]!=signature:fail(409,"version-conflict","此提案其他版本已经提交")
            result=json.loads(old["result"])
            current=self.state(root,db)[0]
            return redact_commit_result(result,current)
        p=self.plan(root,uid)
        self.expect_version(p,data.version)
        if p["status"]!="preview":fail(409,"paused","请先恢复并重新预览，暂停状态不能确认")
        if p.get("d2Suggestion"):
            if not getattr(self,"suggestion_guard",None):fail(409,"suggestion-guard","建议审批授权不可用")
            self.suggestion_guard(root,p)
        if time()>=p["expiresAt"]:fail(409,"expired","审批已过期，请重新预览")
        preview,before,after=self.build(root,db,p)
        old_revision=p["preview"]["baseRevision"]
        changes=[k for k,value in preview["baseRevision"].items() if old_revision.get(k)!=value]
        if changes:fail(409,"baseline-conflict","基线已变化，请重新比较差异后确认",changes=changes)
        if preview["blocking"]:
            fail(422,"blocked","请求包含无效或缺少依赖的操作",changes=preview["blocking"])
        delta={k:{i:[a.get(i),after[k].get(i)] for i in sorted(a.keys()|after[k].keys()) if a.get(i)!=after[k].get(i)}
               for k,a in before.items()}
        if delta["links"]:
            prev=self.structure(db)
            for rid in delta["links"]:
                db.execute(text("DELETE FROM knowledge_links WHERE id=:id"),dict(id=rid))
            update=[after["links"][rid] for rid in delta["links"] if rid in after["links"]]
            if update:db.execute(text("INSERT INTO knowledge_links VALUES (:id,:node,:target,:kind)"),update)
            self.record(db,prev,"C3 · "+p["title"],prev["aliases"])
        if delta["bodies"]:
            self.persist(db,[self.Body.model_validate(body) for body in after["bodies"].values()])
        if delta["proofs"]:
            db.execute(text("CREATE TABLE IF NOT EXISTS c3_relation_evidence (relation_id TEXT PRIMARY KEY,record TEXT NOT NULL)"))
            for rid in delta["proofs"]:
                if rid in after["proofs"]:
                    db.execute(text("INSERT OR REPLACE INTO c3_relation_evidence VALUES (:id,:record)"),
                               dict(id=rid,record=canonical(after["proofs"][rid])))
                else:db.execute(text("DELETE FROM c3_relation_evidence WHERE relation_id=:id"),dict(id=rid))
        epoch=db.scalar(text("SELECT COALESCE(MAX(seq),0) FROM chronicle_changes")) if db.dialect.has_table(db,"chronicle_changes") else 0
        change=str(uuid4())
        summary=dict(changeId=change,undoOf=p["undoOf"],actor="创造者",title=p["title"],origin=p["origin"],
                     proposalId=uid,version=p["version"],items=no_original([i for i in preview["items"] if i["id"] in p["selected"]]),
                     at=datetime.now(timezone.utc).isoformat(),chronicleEpoch=epoch,operations=[])
        db.execute(text("""INSERT INTO c3_commits(id,instance,request_key,proposal,version,undo_of,signature,summary,delta,result)
                            VALUES (:id,:instance,:key,:proposal,:version,:undo,:signature,:summary,:delta,NULL)"""),
                   dict(id=change,instance=instance,key=data.requestKey,proposal=uid,version=data.version,undo=p["undoOf"],
                        signature=signature,summary=canonical(summary),delta=canonical(delta)))
        after_ctx,_,actual_links,actual_proofs,revision=self.state(root,db)
        result=dict(changeId=change,proposalId=uid,version=p["version"],bodies=list(after_ctx["sky"].values()),
                    focusId=next((i for i,(prior,new) in delta["bodies"].items() if prior is None and new is not None),""),
                    revision=revision,relationStates=no_original([row for rid in
                        sorted(delta["links"].keys()|delta["proofs"].keys()) if rid in actual_links
                        if (row:=named_relation(actual_links[rid],actual_proofs,after_ctx)) is not None]),undoAvailable=not p["undoOf"])
        db.execute(text("UPDATE c3_commits SET result=:result WHERE id=:id"),dict(id=change,result=canonical(result)))
        return result

    def routes(self,authorize):
        api=APIRouter(prefix="/api/v2/changes")

        @api.get("/policy")
        def policy(path:str):
            with notes.lock,LOCK:
                root=self.active(path)
                with self.database(root).begin() as db:return public_policy(load_policy(self.home,root),library_api.bodies(db))

        @api.put("/policy",dependencies=[Depends(authorize)])
        def update_policy(data:Policy):
            with notes.lock,LOCK:
                root=self.active(data.path)
                with self.database(root).begin() as db:sky=library_api.bodies(db)
                p=load_policy(self.home,root)
                if p["revision"]!=data.expectedRevision:fail(409,"policy-version","结构权限已变化")
                if data.galaxyId is None:p["default"]=data.write
                elif data.galaxyId in sky and sky[data.galaxyId]["kind"]=="星系":p["domains"][data.galaxyId]=data.write
                else:fail(404,"policy-domain","星系不存在")
                p["revision"]+=1;write_json(policy_path(self.home,root),p)
                return public_policy(p,sky)

        @api.post("/scope-grant",dependencies=[Depends(authorize)])
        def change_grant(data:ScopeGrant):
            with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,LOCK:
                root=self.active(data.path);identity=guide_api.profile_id(root)
                with self.database(root).begin() as db:ctx=library_api.context(self.home,root,db)
                scope,_=guide_scopes.get_scope(data.scopeId,identity,guide_api.load_profile(self.home,identity),ctx)
                if scope["parentId"]:fail(403,"child-readonly","不向子任务授予独立结构权限")
                prior=scope.get("changeActions",[])
                if len(set(data.actions))!=len(data.actions):fail(422,"scope-actions","任务能力重复")
                policy_rev=load_policy(self.home,root)["revision"]
                current=set(prior) if scope.get("changePolicyRevision")==policy_rev else set()
                actions=sorted(current|set(data.actions) if data.allowed else current-set(data.actions))
                if prior!=actions or actions and scope.get("changePolicyRevision")!=policy_rev:
                    scope["changeActions"]=list(actions)
                    scope["changePolicyRevision"]=policy_rev if actions else None
                    scope["changeRevision"]=scope.get("changeRevision",0)+1
                return dict(scopeId=data.scopeId,active=bool(actions),actions=scope.get("changeActions",[]))

        @api.post("/preview",dependencies=[Depends(authorize)])
        def preview(data:PreviewRequest):
            with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,LOCK:
                root=self.active(data.path)
                with self.database(root).begin() as db:
                    db.exec_driver_sql("BEGIN");return self.revise(root,db,data)

        @api.post("/{uid}/confirm",dependencies=[Depends(authorize)])
        def confirm(uid:str,data:Confirm):
            with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,LOCK:
                root=self.active(data.path)
                from contextlib import nullcontext
                plan=self.local_plans(root).get(uid)
                context=getattr(self,"suggestion_context",None)
                with context(root,plan) if context else nullcontext():
                    with self.database(root).begin() as db:
                        result=self.confirm(root,db,uid,data)
                        self.active(data.path)
                    p=self.local_plans(root).get(uid)
                    if p:
                        p["status"]="committed"
                        hook=getattr(self,"suggestion_committed",None)
                        if hook:hook(root,p,result)
                return result

        def stop(uid,data,status):
            with notes.lock,LOCK:
                root=self.active(data.path);p=self.plan(root,uid)
                self.expect_version(p,data.version)
                prior=p.copy()
                p.update(status=status,version=p["version"]+1,expiresAt=0)
                try:
                    if status=="paused" or prior["status"]=="paused":self.save_checkpoints(root)
                except Exception:
                    self.local_plans(root)[uid]=prior;raise
                if getattr(self,"journal_hook",None):self.journal_hook(root,p)
                return dict(proposalId=uid,version=p["version"],status=status)

        @api.post("/{uid}/pause",dependencies=[Depends(authorize)])
        def pause(uid:str,data:RequestVersion):return stop(uid,data,"paused")

        @api.post("/{uid}/cancel",dependencies=[Depends(authorize)])
        def cancel(uid:str,data:RequestVersion):return stop(uid,data,"cancelled")

        @api.get("/proposals")
        def proposals(path:str):
            with notes.lock,LOCK:
                root=self.active(path);plans=self.local_plans(root)
                with self.database(root).begin() as db:
                    done=set(db.scalars(text("SELECT proposal FROM c3_commits WHERE instance=:id"),
                              dict(id=self.identity(root)))) if db.dialect.has_table(db,"c3_commits") else set()
                    live_revision=self.state(root,db)[-1]
                result=[]
                for p in reversed(list(plans.values())):
                    if p["proposalId"] in done or p["status"]=="committed" or (getattr(self,"journal_cleaned",None) and self.journal_cleaned(root,p["proposalId"])):continue
                    summary={k:p[k] for k in ("proposalId","version","title","scopeId","origin","status","expiresAt","selected")}
                    if p.get("d2Suggestion"):summary["d2SuggestionId"]=p["d2Suggestion"]["suggestionId"]
                    if p["status"]=="preview" and time()>=p["expiresAt"]:summary["status"]="expired"
                    visible=p.get("preview") or {}
                    if visible.get("baseRevision")!=live_revision or summary["status"]!="preview":
                        visible={}
                    result.append({**visible,**summary})
                return dict(proposals=result)

        @api.get("/relations")
        def relations(path:str):
            with notes.lock,LOCK:
                root=self.active(path)
                with self.database(root).begin() as db:return self.read_relations(root,db)

        @api.post("/{uid}/undo-preview",dependencies=[Depends(authorize)])
        def undo_preview(uid:str,data:Undo):
            with notes.lock,LOCK:
                root=self.active(data.path)
                with self.database(root).begin() as db:
                    db.exec_driver_sql("BEGIN")
                    if not db.dialect.has_table(db,"c3_commits"):fail(404,"undo-missing","找不到可撤销的正式记录")
                    p=dict(proposalId=str(uuid4()),version=1,title="撤销正式变更",status="preview",origin="manual",scopeId=None,
                           expiresAt=int(time()+TTL),selected=[],undoOf=uid,reason=data.reason)
                    result,_,_=self.build(root,db,p)
                    p["preview"]=result;self.local_plans(root)[p["proposalId"]]=p
                    return result
        return api


def discover(world,ctx,scope_id,identity,profile):
    scope,_=guide_scopes.get_scope(scope_id,identity,profile,ctx)
    return not scope["parentId"] and "relation" in scope.get("changeActions",[])


def history(db,ctx=None):
    if not db.dialect.has_table(db,"c3_commits"):return []
    rows=[json.loads(raw) for raw in db.scalars(text("SELECT summary FROM c3_commits ORDER BY rowid DESC"))]
    if ctx is None:return rows
    known=link_rows(db);known_proofs=evidence_rows(db)
    def clean_shape(value,edges):
        if not isinstance(value,dict):return value
        if "node" in value and "target" in value:return redact_relation(value,ctx)
        if "noteId" in value:
            edge=edges.get(value.get("relationId"))
            if not readable_relation_note(ctx,value["noteId"]) or not edge or any(
                not readable_relation_note(ctx,edge[k]) for k in ("node","target")):return None
            # Origin proof IDs alone may identify a withdrawn source; only
            # retain links when the origin proof is also currently readable.
            if value.get("originIds"):
                bundle=known_proofs.get(edge["id"],{}).get("proofs",{})
                return {**value,"originIds":[uid for uid in value["originIds"] if uid in bundle
                         and readable_relation_note(ctx,bundle[uid]["noteId"])]}
        return value
    result=[]
    for row in rows:
        edges=dict(known)
        for item in row.get("items",[]):
            for key in ("before","after"):
                value=item.get(key)
                if isinstance(value,dict) and all(k in value for k in ("id","node","target")):
                    edges[value["id"]]=value
        changed=False;items=[]
        for item in row.get("items",[]):
            before=clean_shape(item.get("before"),edges);after=clean_shape(item.get("after"),edges)
            if before!=item.get("before") or after!=item.get("after"):
                changed=True
                item={**item,"before":before,"after":after,"reason":"历史变更中的部分来源当前不可见"}
            items.append(item)
        result.append({**row,"title":"历史变更（部分来源当前不可见）" if changed else row["title"],"items":items})
    return result

