"""JR101 private, owner-edited celestial labels; no publication, rewards or note IO."""
from hashlib import sha256
from hmac import compare_digest
import json
import re
import unicodedata
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import text

import c3_changes as c3
import library_api as library
import notes
import surface_layout as surface

UUID4 = r"^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$"
BodyId = Annotated[str, Field(min_length=1,max_length=180)]
TagId = Annotated[str, Field(pattern=UUID4)]
MAX_TAGS = 32

class Scope(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    path: str = Field(min_length=1,max_length=4096)
    workspaceId: str = Field(min_length=1,max_length=180)
    profileInstanceId: str | None = Field(max_length=180)
    bodyId: BodyId

class Edit(Scope):
    expectedVersion: str = Field(pattern=r"^[a-f0-9]{64}$")
    requestKey: TagId
    op: Literal["create","rename","delete"]
    tagId: TagId | None = None
    name: str | None = Field(default=None,max_length=80)
    @model_validator(mode="after")
    def shape(self):
        if ((self.op=="create")!=(self.tagId is None) or (self.op=="delete")!=(self.name is None)):
            raise ValueError("invalid tag operation fields")
        return self

def bad(message="Invalid tag name"):
    raise HTTPException(422,message)

def normalise_name(value):
    if not isinstance(value,str) or len(value)>80: bad()
    display=value.strip(" ")
    norm=unicodedata.normalize("NFKC",display).strip()
    key=norm.casefold()
    if not key or len(norm)>80: bad()
    if any(unicodedata.category(c)[0] in {"C","Z"} and c!=" " for c in display+norm): bad()
    if len(key.encode("utf8"))>320: bad()
    if any(c in norm for c in '<>/\\:[]{}|\x60') or re.search(r'(?:https?://|www\.|gh[pousr]_|github_pat_|sk-|AKIA[A-Z0-9]{16}|Bearer\s+\S+)',norm,re.I): bad()
    return display,key

def _has(db,name):
    return db.dialect.has_table(db,name)

def schema(db):
    # Lazy, only after accepted explicit edit; entire transaction rolls back on rejection.
    db.exec_driver_sql("""CREATE TABLE IF NOT EXISTS celestial_tags(
        id TEXT PRIMARY KEY NOT NULL,body_id TEXT NOT NULL,name TEXT NOT NULL,name_key TEXT NOT NULL,
        revision INTEGER NOT NULL CHECK(revision>0), UNIQUE(body_id,name_key))""")
    db.exec_driver_sql("CREATE TABLE IF NOT EXISTS celestial_tag_state(body_id TEXT PRIMARY KEY NOT NULL, epoch INTEGER NOT NULL CHECK(epoch>0))")
    db.exec_driver_sql("""CREATE TABLE IF NOT EXISTS celestial_tag_requests(
        request_key TEXT PRIMARY KEY NOT NULL, body_id TEXT NOT NULL, digest TEXT NOT NULL,
        post_version TEXT NOT NULL)""")
    db.exec_driver_sql("CREATE INDEX IF NOT EXISTS celestial_tag_requests_body ON celestial_tag_requests(body_id)")

def rows(db,body_id):
    """Internal authority only. Caller must check target visibility/consent in its own transaction."""
    if not _has(db,"celestial_tags"):return []
    return [dict(id=i,bodyId=body_id,name=n,revision=v) for i,n,v in db.execute(text(
        "SELECT id,name,revision FROM celestial_tags WHERE body_id=:b ORDER BY name_key,id LIMIT 33"),{"b":body_id})]

def impact(db,body_id):
    if not _has(db,"celestial_tags"):return 0
    return db.scalar(text("SELECT count(*) FROM celestial_tags WHERE body_id=:b"),{"b":body_id})

def guard_removal(db,removed):
    # All normal sky and lifecycle writer paths call this in the mutation transaction.
    for bid in removed:
        if impact(db,bid):
            raise HTTPException(409,"Remove this body's labels explicitly before permanent deletion.")
        for tbl in ("celestial_tag_requests","celestial_tag_state","celestial_tag_imports"):
            if _has(db,tbl):
                db.execute(text(f"DELETE FROM {tbl} WHERE body_id=:b"),{"b":bid})

def _hash(value):
    return sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def _identity(root,req):
    m=json.loads((root/"universe.json").read_text("utf8"))
    if m.get("id")!=req.workspaceId or m.get("profileInstanceId")!=req.profileInstanceId:
        raise HTTPException(409,"Workspace instance changed.")
    return [str(root.resolve()),m["id"],m.get("profileInstanceId")]

def _ctx(home,root,db,req,write):
    sky=library.bodies(db); bid=req.bodyId
    chain=library.ancestors(bid,sky)
    # Reject malformed ancestry (cycle, missing parent, synthetic/unmanaged projection).
    if not chain or sky[chain[-1]].get("parent")!="" or any(sky[i].get("archived") for i in chain):
        raise HTTPException(404,"No active body.")
    gids=c3.galaxies_for({"sky":sky,"domain":{}},bid)
    body=sky[bid]
    parent=sky.get(body.get("parent"))
    physical=(body.get("kind")=="星系" or surface.is_planet(body,sky) or
              (body.get("kind")=="天体" and body.get("celestial") in (None,"卫星") and surface.is_planet(parent,sky)))
    if not gids or not physical:raise HTTPException(404,"No active body.")
    policy=library.load_policy(home,root)
    if not library.policy_for(policy,gids)["read"]:raise HTTPException(404,"No active body.")
    edit_policy=c3.load_policy(home,root)
    if write and not c3.permitted(edit_policy,{"sky":sky,"domain":{}},[bid]):
        raise HTTPException(403,"Body editing unavailable.")
    head=db.scalar(text("SELECT coalesce(max(seq),0) FROM chronicle_changes")) if _has(db,"chronicle_changes") else 0
    return [chain,head,policy,edit_policy]

def _view(db,bid,guard):
    e=db.scalar(text("SELECT epoch FROM celestial_tag_state WHERE body_id=:b"),{"b":bid}) if _has(db,"celestial_tag_state") else 0
    items=rows(db,bid)
    if len(items)>MAX_TAGS: raise HTTPException(409,"Invalid stored label count.")
    return dict(tags=items,expectedVersion=_hash([guard,bid,e or 0,items]))

def router(home,active_workspace,database,authorize,activation):
    api=APIRouter(prefix="/api/v2/celestial-tags",dependencies=[Depends(authorize)])
    def run(req,write):
        with notes.lock,library.LOCK,c3.LOCK:
            root=active_workspace(req.path); ident=_identity(root,req); act=activation()
            def fence():
                if active_workspace(req.path)!=root or _identity(root,req)!=ident or activation()!=act:
                    raise HTTPException(409,"Active workspace changed.")
            with database(root,readonly=not write).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE" if write else "BEGIN")
                guard=[ident,act,_ctx(home,root,db,req,write)]
                b=req.bodyId
                before=_view(db,b,guard)
                if not write:
                    fence();return before
                digest=_hash(req.model_dump())
                old=db.execute(text("SELECT body_id,digest,post_version FROM celestial_tag_requests WHERE request_key=:k"),
                               {"k":req.requestKey}).first() if _has(db,"celestial_tag_requests") else None
                if old:
                    if old[0]!=b or not compare_digest(old[1],digest) or not compare_digest(old[2],before["expectedVersion"]):
                        raise HTTPException(409,"Request changed or superseded; refresh.")
                    fence();return before
                if not compare_digest(before["expectedVersion"],req.expectedVersion):raise HTTPException(409,"Labels changed; refresh.")
                ids={t["id"] for t in before["tags"]}
                if req.op!="create" and req.tagId not in ids:raise HTTPException(404,"Label not found.")
                if req.op=="create" and len(ids)>=MAX_TAGS:raise HTTPException(409,"Too many labels.")
                schema(db)
                p=dict(b=b,i=req.tagId if req.tagId else str(uuid4()))
                if req.op!="delete":
                    p["n"],p["key"]=normalise_name(req.name)
                    same=db.scalar(text("SELECT id FROM celestial_tags WHERE body_id=:b AND name_key=:key"),p)
                    if same is not None and same!=p["i"]:raise HTTPException(409,"Label already exists.")
                if req.op=="create":
                    db.execute(text("INSERT INTO celestial_tags VALUES(:i,:b,:n,:key,1)"),p)
                elif req.op=="rename":
                    db.execute(text("UPDATE celestial_tags SET name=:n,name_key=:key,revision=revision+1 WHERE id=:i AND body_id=:b"),p)
                else:
                    db.execute(text("DELETE FROM celestial_tags WHERE id=:i AND body_id=:b"),p)
                db.execute(text("""INSERT INTO celestial_tag_state VALUES(:b,1)
                                   ON CONFLICT(body_id) DO UPDATE SET epoch=epoch+1"""),p)
                after=_view(db,b,guard)
                db.execute(text("INSERT INTO celestial_tag_requests VALUES(:k,:b,:d,:v)"),
                           dict(k=req.requestKey,b=b,d=digest,v=after["expectedVersion"]))
                fence();return after
    @api.post("/list")
    def listing(req:Scope):return run(req,False)
    @api.post("/edit")
    def editing(req:Edit):return run(req,True)
    return api
