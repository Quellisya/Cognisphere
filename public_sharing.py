"""Versioned public interchange, deliberately independent of backups and private records."""
import json
import re
import unicodedata
from uuid import uuid4

FORMAT = "cognisphere.public.v1"
COLORS = ("#88ccff", "#ffbb55", "#de99ff")
FORMS = ("自动", "星云", "星团", "双星")


def require(value):
    if not value:
        raise ValueError("Invalid public template")


def clean_name(name):
    require(isinstance(name, str) and 0 < len(name.strip()) <= 80 and
            all(not unicodedata.category(c).startswith("C") for c in name))
    # Reject obvious credential/path/link-like strings as public labels;
    # ordinary mathematical and programming concepts remain valid names.
    require(not re.search(r"(?i)(?:\bsk-[a-z0-9_-]{8,}|\bbearer\s+\S+|[a-z]:[\\/]|file://|https?://|\\\\|[\w.+-]+@[\w.-]+\.[a-z]{2,})",name))
    return name.strip()


def walk(sky, chosen):
    ids = {b["id"] for b in sky}
    require(set(chosen) <= ids)
    keep = set(chosen)
    while True:
        more = {b["id"] for b in sky if b["parent"] in keep} - keep
        if not more:
            return [b for b in sky if b["id"] in keep]
        keep.update(more)


def reference(value):
    # Explicit bibliographic identifiers only: never accept raw URLs, filenames or local attachments.
    return isinstance(value,str) and re.fullmatch(r"(?:ISBN:(?:[0-9]{13}|[0-9]{9}[0-9X])|arXiv:[0-9]{4}\.[0-9]{4,5}(?:v[1-9][0-9]*)?)",value)


def export_template(sky, selected, appearance, resources, routes):
    items = walk(sky, selected)
    ids = {b["id"]:str(i+1) for i,b in enumerate(items)}
    nodes = []
    for b in items:
        node = dict(id=ids[b["id"]],parent=ids.get(b["parent"],""),name=clean_name(b["name"]),kind=b["kind"])
        if appearance:
            node["appearance"] = {k:b.get(k,"自动") for k in ("x","y","color","form")}
        nodes.append(node)
    out = dict(format=FORMAT, nodes=nodes,
               resources=[dict(node=ids[n],reference=r) for n,r in resources if n in ids and reference(r)],
               routes=[dict(source=ids[a],target=ids[b]) for a,b in routes if a in ids and b in ids and a!=b])
    validate(out)
    return out


def validate(p):
    require(isinstance(p,dict) and set(p)=={"format","nodes","resources","routes"} and p["format"]==FORMAT)
    for k in ("nodes","resources","routes"):
        require(isinstance(p[k],list) and len(p[k])<=2000)
    ids = {}
    for b in p["nodes"]:
        require(isinstance(b,dict) and set(b) in ({"id","name","parent","kind"},{"id","name","parent","kind","appearance"}))
        require(isinstance(b["id"],str) and re.fullmatch(r"[1-9][0-9]{0,4}",b["id"]) and b["id"] not in ids and isinstance(b["parent"],str))
        clean_name(b["name"])
        require(b["kind"] in ("星系","天体"))
        if "appearance" in b:
            a=b["appearance"]
            require(isinstance(a,dict) and set(a)=={"x","y","color","form"} and a["color"] in COLORS and a["form"] in FORMS
                    and all(type(a[k]) is int and 0<=a[k]<=100 for k in ("x","y")))
        ids[b["id"]] = b["parent"]
    checked=set()
    for n in ids:
        seen=set()
        while n and n not in checked:
            require(n in ids and n not in seen)
            seen.add(n)
            n=ids[n]
        checked.update(seen)
    for r in p["resources"]:
        require(isinstance(r,dict) and set(r)=={"node","reference"} and r["node"] in ids and reference(r["reference"]))
    for r in p["routes"]:
        require(isinstance(r,dict) and set(r)=={"source","target"} and r["source"] in ids and r["target"] in ids and r["source"]!=r["target"])

def import_plan(sky,p,chosen):
    validate(p)
    require(isinstance(chosen,list) and chosen and len(chosen)<=2000)
    items=walk(p["nodes"],chosen)
    mapped={"":""}
    pending={b["id"]:b for b in items}
    out=list(sky)
    key=lambda b,parent:(parent, b["kind"],unicodedata.normalize("NFKC",b["name"].strip()).casefold())
    known={key(b,b["parent"]):b["id"] for b in sky}
    duplicates=[]
    while pending:
        for uid,b in list(pending.items()):
            parent=b["parent"]
            if parent in pending:
                continue
            pid=mapped.get(parent,"")
            ident=key(b,pid)
            if ident in known:
                local=known[ident]
                duplicates.append(b["name"])
            else:
                local=known[ident]=str(uuid4())
                out.append(dict(id=local,parent=pid,name=b["name"].strip(),kind=b["kind"],
                    **b.get("appearance",dict(x=50,y=50,color=COLORS[0],form=FORMS[0]))))
            mapped[uid]=local
            del pending[uid]
    refs=[(mapped[r["node"]],r["reference"]) for r in p["resources"] if r["node"] in mapped]
    routes=[(mapped[r["source"]],mapped[r["target"]]) for r in p["routes"]
            if r["source"] in mapped and r["target"] in mapped and mapped[r["source"]]!=mapped[r["target"]]]
    return out,refs,routes,duplicates


def router(current,database,authorize,persist_sky):
    from fastapi import APIRouter, Depends, Header, HTTPException
    from sqlalchemy import text
    from pathlib import Path
    from urllib.parse import unquote
    api=APIRouter(prefix="/api/v1/public-template",dependencies=[Depends(authorize)])

    @api.post("/{action}")
    def transfer(action:str,data:dict,x_workspace:str=Header()):
        root=Path(json.loads(current.read_text("utf8"))["path"])
        if str(root)!=unquote(x_workspace):
            raise HTTPException(409)
        try:
            with database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE")
                if action=="import":
                    db.exec_driver_sql("CREATE TABLE IF NOT EXISTS public_refs (node TEXT, ref TEXT, PRIMARY KEY(node,ref))")
                    db.exec_driver_sql("CREATE TABLE IF NOT EXISTS public_routes (source TEXT,target TEXT,PRIMARY KEY(source,target))")
                sky=json.loads(db.scalar(text("SELECT data FROM sky WHERE id=1")) or "[]") if db.dialect.has_table(db,"sky") else []
                refs=[tuple(r) for r in db.exec_driver_sql("SELECT node,ref FROM public_refs")] if db.dialect.has_table(db,"public_refs") else []
                paths=[tuple(r) for r in db.exec_driver_sql("SELECT source,target FROM public_routes")] if db.dialect.has_table(db,"public_routes") else []
                if action=="catalog":
                    return dict(resources=refs,routes=paths)
                if action=="export":
                    raise HTTPException(403,"公开导出须使用新版逐项预览及最终确认，旧直出入口已停止")
                require(action in ("preview","import"))
                out,refs,paths,duplicates=import_plan(sky,data["template"],data["selected"])
                if action=="import":
                    persist_sky(db, out)
                    for r in refs: db.exec_driver_sql("INSERT OR IGNORE INTO public_refs VALUES (?,?)",r)
                    for r in paths: db.exec_driver_sql("INSERT OR IGNORE INTO public_routes VALUES (?,?)",r)
                return dict(added=len(out)-len(sky),duplicates=duplicates,resources=len(refs),routes=len(paths))
        except (TypeError,KeyError,ValueError) as e:
            raise HTTPException(422,"无效的公开模板或分支") from e
    return api


def c2_router(home,active_workspace,database,authorize):
    """Read-only exact recipient preview and explicit one-shot confirmation.
    Only the public interchange whitelist enters the downloadable package.
    """
    import hmac,secrets
    from hashlib import sha256
    from fastapi import APIRouter,Depends,HTTPException
    from pydantic import BaseModel,ConfigDict,Field
    import notes,library_api
    secret=secrets.token_bytes(32)
    api=APIRouter(prefix="/api/v2/public-template",dependencies=[Depends(authorize)])
    class PublicAttachment(BaseModel):
        model_config=ConfigDict(extra="forbid")
        id:str;nodeId:str;name:str=Field(min_length=1,max_length=80)
    class Preview(BaseModel):
        model_config=ConfigDict(extra="forbid")
        path:str;selected:list[str]=Field(min_length=1,max_length=2000);appearance:bool=False
        resources:list[tuple[str,str]]=Field(default_factory=list,max_length=2000)
        routes:list[tuple[str,str]]=Field(default_factory=list,max_length=2000)
        rename:dict[str,str]=Field(default_factory=dict,max_length=2000)
        remove:list[str]=Field(default_factory=list,max_length=2000)
        attachments:list[PublicAttachment]=Field(default_factory=list,max_length=100)
        attachmentAliases:dict[str,str]=Field(default_factory=dict,max_length=2000)
    class Confirm(Preview):
        previewToken:str=Field(min_length=64,max_length=64)
    def make(data):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                ctx=library_api.context(home,root,db);sky=list(ctx["sky"].values())
                selected=walk(sky,data.selected);ids={b["id"] for b in selected}
                require(set(data.remove)<=ids and set(data.rename)<=ids)
                removed={b["id"] for b in walk(selected,data.remove)} if data.remove else set()
                kept=[dict(b,name=data.rename.get(b["id"],b["name"])) for b in selected if b["id"] not in removed]
                for n,r in data.resources:require(n in ids and reference(r))
                for a,b in data.routes:require(a in ids and b in ids and a!=b)
                # Passing every kept ID does not re-introduce excluded children.
                package=export_template(kept,[b["id"] for b in kept],data.appearance,data.resources,data.routes)
                items=[dict(id=b["id"],publicId=package["nodes"][i]["id"],name=package["nodes"][i]["name"]) for i,b in enumerate(kept)]
                keep_ids={b["id"] for b in kept};visible_notes=[uid for uid,scope in ctx["domain"].items() if scope & keep_ids and uid in ctx["records"]]
                detail=[];personal=ai=0;attachment_map={};included=[]
                for uid in visible_notes:
                    record=ctx["records"][uid][1]
                    if record.get("metadata",{}).get("kind")=="ai":ai+=1
                    else:personal+=1
                    info=library_api.info(ctx,uid)
                    for attachment in library_api.attachments(db,uid):
                        eligible=info["shareEligible"] and attachment["mediaType"] in ("image/png","image/jpeg","image/webp","image/gif","text/plain","text/markdown","application/pdf")
                        row=dict(id=attachment["id"],name=attachment["name"],reason="私有原件不导出",nodeIds=sorted(ctx["domain"].get(uid,set())&keep_ids),shareEligible=eligible,mediaType=attachment["mediaType"])
                        attachment_map[row["id"]]=row
                require(set(data.attachmentAliases)<=attachment_map.keys() and len({item.id for item in data.attachments})==len(data.attachments))
                for aid,name in data.attachmentAliases.items():attachment_map[aid]["name"]=clean_name(name)
                public_ids={item["id"]:item["publicId"] for item in items}
                for chosen in data.attachments:
                    row=attachment_map.get(chosen.id)
                    if row is None or not row["shareEligible"] or chosen.nodeId not in row["nodeIds"] or chosen.nodeId not in public_ids:
                        raise HTTPException(403,"附件不可公开或不属于所选范围；严格本地和未经允许的来源不得导出")
                    # Only an explicitly supplied safe display name and MIME
                    # category can cross the public boundary. Never raw bytes,
                    # original file name/path, internal ID, size, hash or EXIF.
                    included.append(dict(node=public_ids[chosen.nodeId],name=clean_name(chosen.name),mediaType=row["mediaType"],kind="metadata-only"))
                selected_attachments={item.id for item in data.attachments}
                detail=[row for aid,row in attachment_map.items() if aid not in selected_attachments]
                if included:
                    package={**package,"format":"cognisphere.public.v2","attachments":included}
                excluded=dict(personalNotes=personal,aiNotes=ai,attachments=len(detail),attachmentDetails=detail,
                              tags=None,tagsAvailable=False,tagNotice="当前产品无独立标签存储，未承诺标签导出。",credentials=True)
                body=dict(package=package,items=items,excluded=excluded,includedAttachments=included,
                          routeSemantics="公开模板导航参考（非正式知识关系，不含核验证据或掌握度）")
                fingerprint=dict(instance=library_api.instance_key(root),request=data.model_dump(exclude={"previewToken"}),body=body)
                token=hmac.new(secret,json.dumps(fingerprint,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode(),sha256).hexdigest()
                return dict(previewToken=token,**body)
    @api.post("/preview-export")
    def preview(data:Preview):
        try:return make(data)
        except (ValueError,TypeError,KeyError):raise HTTPException(422,"公开字段无效，请移除敏感名称或非法引用") from None
    @api.post("/confirm-export")
    def confirm(data:Confirm):
        try:result=make(data)
        except (ValueError,TypeError,KeyError):raise HTTPException(422,"公开字段无效，请重新预览") from None
        if not hmac.compare_digest(data.previewToken,result["previewToken"]):raise HTTPException(409,"公开预览已变化，请重新确认")
        return result["package"]
    return api
