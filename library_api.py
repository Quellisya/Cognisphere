"""C2 local library: stable source identity, exact historical note bytes,
scoped reading metadata and explicit per-domain eligibility. No model call.
"""
from hashlib import sha256
import json
from pathlib import Path,PureWindowsPath
from threading import RLock
from typing import Literal
from urllib.parse import quote
from uuid import UUID,uuid4

from fastapi import APIRouter,Depends,Header,HTTPException,Response
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import text

import notes
import surface_layout

LOCK=RLock()
DEFAULT=dict(read="allow",send="allow") # send means eligible, never a grant


def instance_key(root):
    manifest=json.loads((root/"universe.json").read_text("utf8"))
    return manifest_instance_key(root,manifest)


def manifest_instance_key(root,manifest):
    return sha256(json.dumps([str(root.resolve()),manifest["id"],manifest.get("profileInstanceId")],ensure_ascii=False).encode()).hexdigest()


def load_policy(home,root):
    file=home/"library-policies"/(instance_key(root)+".json")
    with LOCK:
        try:
            if file.exists():return json.loads(file.read_text("utf8"))
            # A data-only restored namespace is locally readable but is not
            # eligible to send source content until the owner explicitly
            # configures this new instance's privacy policy. Fresh original
            # workspaces and ordinary same-instance restarts keep their rules.
            manifest=json.loads((root/"universe.json").read_text("utf8"))
            default=dict(read="allow",send="deny") if manifest.get("profileInstanceId") else dict(DEFAULT)
            return dict(revision=0,default=default,domains={})
        except (ValueError,TypeError,OSError):raise HTTPException(409,"无法读取资料权限设置") from None


def save_policy(home,root,p):
    file=home/"library-policies"/(instance_key(root)+".json");temp=file.with_name("stage-"+uuid4().hex+".tmp")
    try:
        file.parent.mkdir(parents=True,exist_ok=True);temp.write_text(json.dumps(p,ensure_ascii=False),"utf8");temp.replace(file)
    except OSError:raise HTTPException(409,"无法保存资料权限设置") from None
    finally:temp.unlink(missing_ok=True)


def bodies(db):
    raw=db.scalar(text("SELECT data FROM sky WHERE id=1")) if db.dialect.has_table(db,"sky") else None
    return {b["id"]:b for b in json.loads(raw or "[]")}


def ancestors(uid,sky):
    chain=[];seen=set()
    while uid in sky and uid not in seen:
        seen.add(uid);chain.append(uid);uid=sky[uid].get("parent","")
    return chain


def policy_for(policy,gids):
    # Separate read and send, strictest applicable override; a default deny
    # controls unassigned sources and domains without an explicit override.
    rules=[policy["domains"].get(g,policy["default"]) for g in gids] or [policy["default"]]
    return {k:all(rule[k]=="allow" for rule in rules) for k in ("read","send")}


def title(note):
    return next((s.strip().lstrip("#").strip()[:160] for s in note["body"].splitlines() if s.strip().lstrip("#").strip()),"未命名笔记")


def _review_records(folder):
    """Windows only. Require a complete, stable census before using any record."""
    import stat
    from contextlib import closing
    from f2_compact_notes import windows_read
    from f2_summary_fence import native_watch, identity, Invalidated

    try:
        try:
            root_stat=folder.lstat()
        except FileNotFoundError:
            return {}
        if not stat.S_ISDIR(root_stat.st_mode) or root_stat.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise Invalidated("invalid knowledge directory")
        before=root_stat.st_dev,root_stat.st_ino
        records={}
        pending=[folder]
        with closing(native_watch(folder)) as watch:
            while pending:
                base=pending.pop()
                if base.resolve(strict=True)!=base:
                    raise Invalidated("directory moved")
                for path in base.iterdir():
                    info=path.lstat()
                    if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                        raise Invalidated("reparse point in knowledge")
                    if stat.S_ISDIR(info.st_mode):
                        pending.append(path)
                    elif path.name.lower().endswith(".md"):
                        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1:
                            raise Invalidated("unsupported note")
                        note=windows_read(path,folder,info.st_size)
                        if note is None:continue
                        if note["id"] in records:
                            raise HTTPException(409,"重复的节点 ID")
                        records[note["id"]]=(path,note)
            if identity(folder)!=before or folder.resolve(strict=True)!=folder or watch.changed():
                raise Invalidated("review census changed")
            return records
    except (OSError,Invalidated,ValueError) as exc:
        raise HTTPException(409,"复习笔记读取失效") from exc


def context(home,root,db,*,compact=None,captured_policy=None,guard_review=False):
    sky=bodies(db);folder=root/"knowledge"
    if folder.resolve()!=root.resolve()/"knowledge":raise HTTPException(409,"笔记目录无效")
    records=compact
    if records is None:
        records=_review_records(folder) if guard_review else notes.scan(folder)
    aliases=surface_layout.aliases(db);layout=surface_layout.rows(db)
    links=[dict(row) for row in db.execute(text("SELECT * FROM knowledge_links ORDER BY id")).mappings()] if db.dialect.has_table(db,"knowledge_links") else []
    policy=load_policy(home,root) if captured_policy is None else captured_policy
    refs={};domain={};strict=set()
    def add(uid,bid):
        uid=surface_layout.resolve(uid,aliases)
        if uid not in records:return
        domain.setdefault(uid,set()).update(ancestors(bid,sky))
    for uid,record in records.items():
        local = record.strict if compact is not None else "严格本地" in record[0].relative_to(folder).parts
        if local:strict.add(surface_layout.resolve(uid,aliases))
    for plot in layout:
        primary=surface_layout.resolve(plot["sourceNoteId"],aliases)
        for uid in dict.fromkeys(surface_layout.resolve(n,aliases) for n in plot["noteRefs"]):
            add(uid,plot["planetId"])
            refs.setdefault(uid,[]).append(dict(plotId=plot["id"],knowledgeId=plot["knowledgeId"],planetId=plot["planetId"],name=plot["name"],primary=uid==primary))
    for link in links:
        if link["kind"]=="投影":add(link["node"],link["target"])
    epochs=dict(db.execute(text("SELECT node_id,MAX(seq) FROM note_versions GROUP BY node_id")).all()) if db.dialect.has_table(db,"note_versions") else {}
    # Monotonic structural epochs also prevent ABA move-away-and-back from
    # reviving a grant with the same body hash or current domain membership.
    membership_epoch=[]
    for table,column in (("structure_history","revision"),(surface_layout.HISTORY,"seq"),("chronicle_changes","seq")):
        membership_epoch.append(db.scalar(text(f"SELECT COALESCE(MAX({column}),0) FROM {table}")) if db.dialect.has_table(db,table) else 0)
    return dict(root=root,records=records,aliases=aliases,sky=sky,refs=refs,domain=domain,strict=strict,policy=policy,epochs=epochs,membershipEpoch=membership_epoch)


def info(ctx,uid):
    uid=surface_layout.resolve(uid,ctx["aliases"])
    if uid not in ctx["records"]:raise HTTPException(404,"原始笔记不存在或已失效")
    path,note=ctx["records"][uid];scope=ctx["domain"].get(uid,set());sky=ctx["sky"]
    galaxies=sorted(bid for bid in scope if sky[bid]["kind"]=="星系")
    planets=sorted(bid for bid in scope if surface_layout.is_planet(sky.get(bid),sky))
    permitted=policy_for(ctx["policy"],galaxies)
    strict=uid in ctx["strict"]
    return dict(noteId=uid,title=title(note),source=note["source"],kind="ai" if note.get("metadata",{}).get("kind")=="ai" else "personal",
                version=note["expected_version"],galaxyIds=galaxies,planetIds=planets,strict=strict,
                agentReadable=permitted["read"],shareEligible=permitted["read"] and permitted["send"] and not strict,
                plotIds=[ref["plotId"] for ref in ctx["refs"].get(uid,[])],excerpt=note["body"][:400])


def search_rows(ctx,query="",scope_id=None,kind="all",limit=100,offset=0,allowed=None):
    if scope_id and scope_id not in ctx["sky"]:raise HTTPException(404,"检索范围不存在")
    q=query.strip().casefold();ranked=[]
    for uid in ctx["records"]:
        canonical=surface_layout.resolve(uid,ctx["aliases"])
        if uid!=canonical or allowed is not None and uid not in allowed:continue
        if scope_id and scope_id not in ctx["domain"].get(uid,set()):continue
        row=info(ctx,uid)
        if kind!="all" and row["kind"]!=kind:continue
        # For internal tasks, current policy applies even if an earlier task
        # captured this source. Local owner search is independent of model read.
        if allowed is not None and not row["agentReadable"]:continue
        fields=[uid.casefold(),row["title"].casefold(),row["source"].casefold()]
        original=ctx["records"][uid][1]["body"];body=original.casefold()
        field_names=["id","title","source"]
        if not q:rank=3;match_field="none"
        elif q in fields:rank=0;match_field=field_names[fields.index(q)]
        elif any(q in x for x in fields):rank=1;match_field=next(field_names[i] for i,v in enumerate(fields) if q in v)
        elif q in body:rank=2;match_field="body"
        else:continue
        folded_offset=body.find(q) if q else -1
        # Casefold can expand Unicode characters: map the folded match back to
        # exact character positions in the original, not a guessed offset.
        start=finish=None
        if folded_offset>=0:
            cursor=0
            for index,ch in enumerate(original):
                end=cursor+len(ch.casefold())
                if start is None and end>folded_offset:start=index
                if end>=folded_offset+len(q):finish=index+1;break
                cursor=end
        start_excerpt=max(0,start-80) if start is not None else 0
        row.update(excerpt=original[start_excerpt:start_excerpt+400],matchField=match_field,
                   matchOffset=start,excerptOffset=start_excerpt,matchLength=finish-start if start is not None and finish is not None else 0)
        ranked.append((rank,uid,row))
    ranked.sort(key=lambda r:(r[0],r[1]));return dict(results=[r[2] for r in ranked[offset:offset+limit]],omitted=max(0,len(ranked)-offset-limit),total=len(ranked))


def media_type(source):
    return {".pdf":"application/pdf",".txt":"text/plain",".md":"text/markdown",".markdown":"text/markdown",".html":"text/html",".htm":"text/html",".png":"image/png",".jpg":"image/jpeg",".jpeg":"image/jpeg",".gif":"image/gif",".webp":"image/webp"}.get(Path(source).suffix.lower(),"application/octet-stream")


def attachments(db,uid,raw=False):
    if not db.dialect.has_table(db,"resources"):return []
    result=[]
    for source,digest,original in db.execute(text("SELECT source,digest,original FROM resources WHERE node=:id ORDER BY rowid"),dict(id=uid)):
        source=str(source);attachment=sha256(json.dumps([uid,digest,source],ensure_ascii=False).encode()).hexdigest()
        name=PureWindowsPath(source).name or "attachment"
        item=dict(id=attachment,source=source,name=name,size=len(original),digest=sha256(original).hexdigest(),mediaType=media_type(source))
        if raw:item["raw"]=original
        result.append(item)
    return result


class Search(BaseModel):
    model_config=ConfigDict(extra="forbid")
    path:str;query:str=Field(default="",max_length=2000);scopeId:str|None=None;kind:Literal["all","personal","ai"]="all"
    offset:int=Field(default=0,ge=0);limit:int=Field(default=100,ge=1,le=100)


class Policy(BaseModel):
    model_config=ConfigDict(extra="forbid")
    path:str;galaxyId:str|None=None;read:Literal["allow","deny"];send:Literal["allow","deny"];expectedRevision:int|None=None


class Restore(BaseModel):
    model_config=ConfigDict(extra="forbid")
    path:str;version:str=Field(pattern=r"^[0-9a-f]{64}$");expectedVersion:str=Field(pattern=r"^[0-9a-f]{64}$")


def public_policy(p,sky):
    return dict(revision=p["revision"],default=p["default"],domains=[dict(id=b["id"],name=b["name"],**p["domains"].get(b["id"],p["default"]),overridden=b["id"] in p["domains"]) for b in sky.values() if b["kind"]=="星系"])


def router(home,active_workspace,database,authorize):
    api=APIRouter(prefix="/api/v2/library")
    @api.post("/search",dependencies=[Depends(authorize)])
    def search(data:Search):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:return search_rows(context(home,root,db),data.query,data.scopeId,data.kind,data.limit,data.offset)
    @api.get("/policies")
    def policy(path:str):
        root=active_workspace(path)
        with database(root).begin() as db:return public_policy(load_policy(home,root),bodies(db))
    @api.put("/policies",dependencies=[Depends(authorize)])
    def policy_update(data:Policy):
        with LOCK:
            root=active_workspace(data.path)
            with database(root).begin() as db:sky=bodies(db)
            p=load_policy(home,root)
            if data.expectedRevision is not None and data.expectedRevision!=p["revision"]:raise HTTPException(409,"权限配置已改变")
            if data.galaxyId is not None and (data.galaxyId not in sky or sky[data.galaxyId]["kind"]!="星系"):raise HTTPException(404,"星系不存在")
            rule=dict(read=data.read,send=data.send)
            if data.galaxyId is None:p["default"]=rule
            else:p["domains"][data.galaxyId]=rule
            p["revision"]+=1;save_policy(home,root,p);return public_policy(p,sky)
    @api.get("/note/{note_id}")
    def read_note(note_id:str,path:str,plotId:str|None=None):
        with notes.lock:
            root=active_workspace(path)
            with database(root).begin() as db:
                ctx=context(home,root,db);row=info(ctx,note_id);uid=row["noteId"];refs=ctx["refs"].get(uid,[])
                if plotId and not any(r["plotId"]==plotId for r in refs):raise HTTPException(404,"此引用不属于所选建筑")
                note=ctx["records"][uid][1]
                return dict(note=note,resolvedId=uid,references=refs,attachments=attachments(db,uid),versions=notes.versions(db,note),
                    **{k:row[k] for k in ("strict","agentReadable","shareEligible","galaxyIds","planetIds")})
    @api.get("/note/{note_id}/version/{version}")
    def read_version(note_id:str,version:str,path:str):
        with notes.lock:
            root=active_workspace(path)
            with database(root).begin() as db:
                ctx=context(home,root,db);uid=info(ctx,note_id)["noteId"]
                return notes.version_bytes(db,ctx["records"],uid,version)[1]
    @api.post("/note/{note_id}/restore",dependencies=[Depends(authorize)])
    def restore(note_id:str,data:Restore,idempotency_key:UUID=Header()):
        with notes.lock:
            root=active_workspace(data.path);folder=root/"knowledge";engine=database(root)
            if folder.resolve()!=root.resolve()/"knowledge":raise HTTPException(409)
            notes.recover(folder,engine)
            return notes.restore_version(folder,engine,note_id,data.version,data.expectedVersion,idempotency_key)
    @api.get("/note/{note_id}/attachment/{attachment_id}")
    def attachment(note_id:str,attachment_id:str,path:str):
        with notes.lock:
            root=active_workspace(path)
            with database(root).begin() as db:
                ctx=context(home,root,db);uid=info(ctx,note_id)["noteId"]
                item=next((r for r in attachments(db,uid,raw=True) if r["id"]==attachment_id),None)
                if not item:raise HTTPException(404,"附件不存在或已失效")
                return Response(item["raw"],media_type=item["mediaType"],headers={"Content-Disposition":"attachment; filename*=UTF-8''"+quote(item["name"],safe=""),"X-Content-Type-Options":"nosniff","Cache-Control":"no-store"})
    return api
