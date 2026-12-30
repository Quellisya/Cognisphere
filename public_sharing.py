"""Versioned public interchange, deliberately independent of backups and private records."""
import json
import re
import unicodedata
import tag_release
from uuid import uuid4

FORMAT = "cognisphere.public.v1"
FORMAT2 = "cognisphere.public.v2"
FORMAT3 = "cognisphere.public.v3"
FORMAT4 = "cognisphere.public.v4"  # only explicit C4 public intake understands v4
RELATION_KINDS = ("依赖", "先修", "应用", "对比", "类比", "包含", "相关")
MEDIA_TYPES = ("image/png","image/jpeg","image/webp","image/gif","text/plain","text/markdown","application/pdf")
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
    require(not re.search(r"(?i)(?:\bsk-[a-z0-9_-]{8,}|\bbearer\s+\S+|[a-z]:[\\/]|file://|https?://|\\\\|(?:^|\s)(?:\.{1,2}[\\/]|~[\\/]|/(?:Users|home|mnt|tmp|var|etc)/)|[\w.+-]+@[\w.-]+\.[a-z]{2,})",name))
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


def _style(body):
    # No personal coordinates, render seed, mesh, user asset, theme path,
    # arbitrary CSS or extra hidden attributes enter a newly exported file.
    color,form=body.get("color"),body.get("form","自动")
    return dict(color=color,form=form) if color in COLORS and form in FORMS else None


def export_template(sky, selected, appearance, resources, routes, *, family_ids=(), relations=(), attachments=(), modern_appearance=True):
    import planet_environment as env
    items = walk(sky, selected)
    ids = {b["id"]:str(i+1) for i,b in enumerate(items)}
    nodes = []
    advanced=bool(appearance and modern_appearance or family_ids or relations)
    for b in items:
        node = dict(id=ids[b["id"]],parent=ids.get(b["parent"],""),name=clean_name(b["name"]),kind=b["kind"])
        if appearance:
            style=_style(b)
            if style is not None:node["appearance"]=style if advanced else dict(x=50,y=50,**style)
        if b["id"] in family_ids:
            require(b.get("visualType") in env.TYPES)
            require(b["kind"]=="天体" and b.get("celestial")!="卫星")
            node["family"]=b["visualType"]
        nodes.append(node)
    out = dict(format=FORMAT3 if advanced else FORMAT2 if attachments else FORMAT, nodes=nodes,
               resources=[dict(node=ids[n],reference=r) for n,r in resources if n in ids and reference(r)],
               routes=[dict(source=ids[a],target=ids[b]) for a,b in routes if a in ids and b in ids and a!=b])
    if advanced:
        out["attachments"]=list(attachments)
        out["relations"]=[dict(source=ids[a],target=ids[b],kind=k) for a,b,k in relations if a in ids and b in ids and a!=b]
    elif attachments:out["attachments"]=list(attachments)
    validate(out)
    return out


def validate(p):
    import planet_environment as env
    require(isinstance(p,dict) and p.get("format") in (FORMAT,FORMAT2,FORMAT3))
    modern=p["format"]==FORMAT3
    keys={"format","nodes","resources","routes"}
    if p["format"] in (FORMAT2,FORMAT3):keys.add("attachments")
    if modern:keys.add("relations")
    require(set(p)==keys)
    for k in ("nodes","resources","routes"):
        require(isinstance(p[k],list) and len(p[k])<=2000)
    ids = {};kinds={}
    for b in p["nodes"]:
        required={"id","name","parent","kind"};allowed=required|{"appearance"}|({"family"} if modern else set())
        require(isinstance(b,dict) and required<=set(b)<=allowed)
        require(isinstance(b["id"],str) and re.fullmatch(r"[1-9][0-9]{0,4}",b["id"]) and b["id"] not in ids and isinstance(b["parent"],str))
        clean_name(b["name"])
        require(b["kind"] in ("星系","天体"))
        if "appearance" in b:
            a=b["appearance"]
            required_appearance={"color","form"} if modern else {"x","y","color","form"}
            require(isinstance(a,dict) and set(a)==required_appearance and a["color"] in COLORS and a["form"] in FORMS)
            if not modern:require(all(type(a[k]) is int and 0<=a[k]<=100 for k in ("x","y")))
        if "family" in b:require(modern and b["kind"]=="天体" and b["family"] in env.TYPES)
        ids[b["id"]] = b["parent"];kinds[b["id"]]=b["kind"]
    checked=set()
    for n in ids:
        seen=set()
        while n and n not in checked:
            require(n in ids and n not in seen)
            seen.add(n);n=ids[n]
        checked.update(seen)
    for b in p["nodes"]:
        if "family" in b:require(not b["parent"] or kinds.get(b["parent"])=="星系")
    seen=set()
    for r in p["resources"]:
        require(isinstance(r,dict) and set(r)=={"node","reference"} and r["node"] in ids and reference(r["reference"]))
        key=(r["node"],r["reference"]);require(key not in seen);seen.add(key)
    seen=set()
    for r in p["routes"]:
        require(isinstance(r,dict) and set(r)=={"source","target"} and r["source"] in ids and r["target"] in ids and r["source"]!=r["target"])
        key=(r["source"],r["target"]);require(key not in seen);seen.add(key)
    if "attachments" in p:
        require(isinstance(p["attachments"],list) and len(p["attachments"])<=100)
        seen=set()
        for a in p["attachments"]:
            require(isinstance(a,dict) and set(a)=={"node","name","mediaType","kind"} and a["node"] in ids and a["kind"]=="metadata-only" and a["mediaType"] in MEDIA_TYPES)
            clean_name(a["name"]);key=(a["node"],a["name"],a["mediaType"]);require(key not in seen);seen.add(key)
    if modern:
        require(isinstance(p["relations"],list) and len(p["relations"])<=2000)
        seen=set()
        for r in p["relations"]:
            require(isinstance(r,dict) and set(r)=={"source","target","kind"} and r["source"] in ids and r["target"] in ids and r["source"]!=r["target"] and r["kind"] in RELATION_KINDS)
            key=(r["source"],r["target"],r["kind"]);require(key not in seen);seen.add(key)


def public_appearance(node):
    # Legacy v1/v2 files may contain coordinates. Accept their safe schema for
    # backward compatibility, but use a new local default position on import.
    a=node.get("appearance") or {}
    return dict(x=50,y=50,color=a.get("color",COLORS[0]),form=a.get("form",FORMS[0]))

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
                    **public_appearance(b)))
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
                    raise HTTPException(409,"请使用新版选择性导入预览并明确批准")
                sky=json.loads(db.scalar(text("SELECT data FROM sky WHERE id=1")) or "[]") if db.dialect.has_table(db,"sky") else []
                refs=[tuple(r) for r in db.exec_driver_sql("SELECT node,ref FROM public_refs")] if db.dialect.has_table(db,"public_refs") else []
                paths=[tuple(r) for r in db.exec_driver_sql("SELECT source,target FROM public_routes")] if db.dialect.has_table(db,"public_routes") else []
                if action=="catalog":
                    manifest=json.loads((root/"universe.json").read_text("utf8"))
                    result=dict(workspaceId=manifest["id"],profileInstanceId=manifest.get("profileInstanceId"),resources=refs,routes=paths,relations=[dict(source=a,target=b,kind=k) for a,b,k in db.exec_driver_sql("SELECT source,target,kind FROM public_relation_refs ORDER BY source,target,kind")] if db.dialect.has_table(db,"public_relation_refs") else [])
                    if db.dialect.has_table(db,"public_attachment_metadata"):
                        result["metadata"]=[dict(node=row[0],name=row[1],mediaType=row[2],kind="metadata-only")
                            for row in db.exec_driver_sql("SELECT node,name,media_type FROM public_attachment_metadata ORDER BY rowid")]
                    return result
                if action=="export":
                    raise HTTPException(403,"公开导出须使用新版逐项预览及最终确认，旧直出入口已停止")
                require(action=="preview")
                out,refs,paths,duplicates=import_plan(sky,data["template"],data["selected"])
                return dict(added=len(out)-len(sky),duplicates=duplicates,resources=len(refs),routes=len(paths))
        except (TypeError,KeyError,ValueError) as e:
            raise HTTPException(422,"无效的公开模板或分支") from e
    return api


def c2_router(home,active_workspace,database,authorize):
    """Preview binds exact sanitized bytes, actual source revisions and one
    workspace instance; confirmation consumes only that live capability."""
    import hmac,secrets
    from time import monotonic
    from hashlib import sha256
    from threading import RLock
    from fastapi import APIRouter,Depends,HTTPException,Response
    from pydantic import BaseModel,ConfigDict,Field
    import notes,library_api,c3_changes as c3,surface_layout as surface,planet_environment as env
    from sqlalchemy import text
    import guide_api
    lock=RLock();secret=secrets.token_bytes(32);previews={}
    api=APIRouter(prefix="/api/v2/public-template",dependencies=[Depends(authorize)],route_class=guide_api.RedactedRoute)
    class PublicAttachment(BaseModel):
        model_config=ConfigDict(extra="forbid",strict=True)
        id:str;nodeId:str;name:str=Field(min_length=1,max_length=80)
    class PublicRelation(BaseModel):
        model_config=ConfigDict(extra="forbid",strict=True)
        id:str;sourceId:str;targetId:str
    class PublicTag(BaseModel):
        model_config=ConfigDict(extra="forbid",strict=True)
        id:str=Field(min_length=36,max_length=36,pattern=r"^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$")
        nodeId:str=Field(min_length=1,max_length=180)
        revision:int=Field(ge=1,le=2**63-1)
        name:str=Field(min_length=1,max_length=80)  # explicitly approved public label
    class Preview(BaseModel):
        model_config=ConfigDict(extra="forbid")
        path:str;expectedProfileInstanceId:str|None=None
        selected:list[str]=Field(min_length=1,max_length=2000);appearance:bool=False
        resources:list[tuple[str,str]]=Field(default_factory=list,max_length=2000)
        routes:list[tuple[str,str]]=Field(default_factory=list,max_length=2000)
        rename:dict[str,str]=Field(default_factory=dict,max_length=2000)
        remove:list[str]=Field(default_factory=list,max_length=2000)
        tags:list[PublicTag]=Field(default_factory=list,max_length=250)
        expectedWorkspaceId:str|None=Field(default=None,min_length=1,max_length=180)
        attachments:list[PublicAttachment]=Field(default_factory=list,max_length=100)
        attachmentAliases:dict[str,str]=Field(default_factory=dict,max_length=2000)
        familyIds:list[str]=Field(default_factory=list,max_length=2000)
        relations:list[PublicRelation]=Field(default_factory=list,max_length=2000)
    class Confirm(Preview):
        previewToken:str=Field(min_length=64,max_length=64)
    class Cancel(BaseModel):
        model_config=ConfigDict(extra="forbid")
        path:str;expectedProfileInstanceId:str|None=None;previewToken:str=Field(min_length=64,max_length=64)

    def active(data):
        root=active_workspace(data.path)
        m=json.loads((root/"universe.json").read_text("utf8"))
        if "expectedProfileInstanceId" in data.model_fields_set and m.get("profileInstanceId")!=data.expectedProfileInstanceId:
            raise HTTPException(409,"工作区实例已变化，请重新打开")
        return root,m
    def activation():
        current=home/"current.json"
        if not current.exists():return None
        st=current.stat();return [st.st_mtime_ns,st.st_size,sha256(current.read_bytes()).hexdigest()]
    def body_allowed(ctx,bid):
        gids={k for k in library_api.ancestors(bid,ctx["sky"]) if ctx["sky"][k]["kind"]=="星系"}
        return all(library_api.policy_for(ctx["policy"],gids).values())
    def relation_options(db,ctx,kept):
        options={};fingerprint=[]
        for edge in c3.effective_links(db,ctx["records"],aliases=set(ctx["aliases"])):
            if edge["kind"] not in RELATION_KINDS:continue
            a=surface.resolve(edge["node"],ctx["aliases"]);b=surface.resolve(edge["target"],ctx["aliases"])
            if a not in ctx["records"] or b not in ctx["records"]:continue
            if not library_api.info(ctx,a)["shareEligible"] or not library_api.info(ctx,b)["shareEligible"]:continue
            sa=sorted(set(ctx["domain"].get(a,set()))&kept);sb=sorted(set(ctx["domain"].get(b,set()))&kept)
            sa=[k for k in sa if body_allowed(ctx,k)];sb=[k for k in sb if body_allowed(ctx,k)]
            if not any(x!=y for x in sa for y in sb):continue
            options[edge["id"]]=dict(id=edge["id"],kind=edge["kind"],sourceIds=sa,targetIds=sb,origin="confirmed-reference")
            fingerprint.append(edge)
        if db.dialect.has_table(db,"public_relation_refs"):
            for a,b,k in db.exec_driver_sql("SELECT source,target,kind FROM public_relation_refs ORDER BY source,target,kind"):
                if a in kept and b in kept and a!=b and k in RELATION_KINDS and body_allowed(ctx,a) and body_allowed(ctx,b):
                    uid="public:"+c3.digest([a,b,k]);options[uid]=dict(id=uid,kind=k,sourceIds=[a],targetIds=[b],origin="public-reference")
                    fingerprint.append([a,b,k])
        return options,fingerprint

    def public_tag_rows(root,db,ctx,choices,public_ids):
        # Never enumerate a private workspace catalogue for publication, or even
        # look up IDs on a removed/denied body. Owner list/edit is a separate API.
        import celestial_tags as authority
        require(len({t.id for t in choices})==len(choices))
        # V4 includes all retained public body names and relationships. Do not
        # release a mixed-scope package merely because the tagged body is allowed.
        if any(not body_allowed(ctx,bid) for bid in public_ids):
            raise HTTPException(403,"One or more selected bodies cannot be shared.")
        found={};pairs=[];seen=set();bound=[]
        for t in choices:
            if t.nodeId not in public_ids or not body_allowed(ctx,t.nodeId):
                raise HTTPException(403,"Tag not shareable in this selection.")
            if t.nodeId not in found:
                from types import SimpleNamespace
                # Same active physical celestial + local read rules as A. A row in
                # the database alone is not a grant or proof of an active body.
                authority._ctx(home,root,db,SimpleNamespace(bodyId=t.nodeId),False)
                rows=authority.rows(db,t.nodeId)
                if len(rows)>authority.MAX_TAGS: raise HTTPException(409,"Invalid tag catalogue.")
                found[t.nodeId]={r["id"]:r for r in rows}
            row=found[t.nodeId].get(t.id)
            if not row: raise HTTPException(403,"Tag not shareable in this selection.")
            if row["revision"]!=t.revision: raise HTTPException(409,"Tag changed; preview again.")
            label,key=authority.normalise_name(t.name)
            clean_name(label);clean_name(unicodedata.normalize("NFKC",label))
            require(not re.search(r"(?i)[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}",unicodedata.normalize("NFKC",label)))
            public=public_ids[t.nodeId]
            require((public,key) not in seen)
            seen.add((public,key));pairs.append((int(public),key,label))
            bound.append([t.nodeId,t.id,row["revision"],row["name"]])
        tags=[dict(id="t"+str(i),node=str(node),name=label)
              for i,(node,_,label) in enumerate(sorted(pairs),1)]
        return tags,sorted(bound)

    def make(data):
        with notes.lock,library_api.LOCK,c3.LOCK:
            root,m=active(data);epoch=activation();instance=library_api.instance_key(root)
            if data.tags:
                if not tag_release.RELEASE.public_export:
                    raise HTTPException(403,"Public tag export is not enabled.")
                if data.expectedWorkspaceId!=m["id"] or "expectedProfileInstanceId" not in data.model_fields_set:
                    raise HTTPException(409,"Bind the current workspace and profile for label export.")
            elif data.expectedWorkspaceId is not None and data.expectedWorkspaceId!=m["id"]:
                raise HTTPException(409,"Workspace changed.")
            with database(root).begin() as db:
                db.exec_driver_sql("BEGIN")
                ctx=library_api.context(home,root,db)
                sky=[b for b in ctx["sky"].values() if surface.active_body(b["id"],ctx["sky"])]
                selected=walk(sky,data.selected);ids={b["id"] for b in selected}
                require(len(set(data.selected))==len(data.selected) and len(set(data.remove))==len(data.remove) and set(data.remove)<=ids and set(data.rename)<=ids)
                require(len(set(data.familyIds))==len(data.familyIds) and set(data.familyIds)<=ids)
                require(len(set(data.resources))==len(data.resources) and len(set(data.routes))==len(data.routes))
                removed={b["id"] for b in walk(selected,data.remove)} if data.remove else set()
                kept=[];issues=[]
                for i,b in enumerate(selected):
                    if b["id"] in removed:continue
                    label=data.rename.get(b["id"],b["name"])
                    try:label=clean_name(label)
                    except ValueError:
                        label="公开节点 "+str(i+1);issues.append(dict(id=b["id"],code="name",message="名称可能包含敏感字段。请明确匿名替换或移除后重新预览。"))
                    kept.append(dict(b,name=label))
                if not kept:issues.append(dict(id=None,code="empty",message="副本没有选择任何可公开对象。"))
                keep_ids={b["id"] for b in kept}
                for n,r in data.resources:require(n in ids and reference(r))
                for a,b in data.routes:require(a in ids and b in ids and a!=b)
                kept_map={b["id"]:b for b in kept}
                family_options=[dict(id=b["id"],family=b["visualType"],label=env.TYPES[b["visualType"]])
                    for b in kept if surface.is_planet(b,ctx["sky"]) and b.get("visualType") in env.TYPES
                    and (b.get("parent") not in keep_ids or kept_map[b["parent"]]["kind"]=="星系")]
                family_allowed={b["id"] for b in family_options}
                require(set(data.familyIds)&keep_ids<=family_allowed)
                options,relation_fingerprint=relation_options(db,ctx,keep_ids)
                selected_relations=[]
                for choice in data.relations:
                    require(choice.sourceId in ids and choice.targetId in ids and choice.sourceId!=choice.targetId)
                    if choice.sourceId not in keep_ids or choice.targetId not in keep_ids:continue
                    opt=options.get(choice.id)
                    if not opt or choice.sourceId not in opt["sourceIds"] or choice.targetId not in opt["targetIds"]:
                        raise HTTPException(403,"关系不是当前获准的实际公开参考")
                    selected_relations.append((choice.sourceId,choice.targetId,opt["kind"]))
                require(len(set(selected_relations))==len(selected_relations))
                # IDs in the package are new ordinal aliases; the preview's local
                # selection identifiers and original names never enter its bytes.
                public_ids={b["id"]:str(i+1) for i,b in enumerate(kept)}
                items=[dict(id=b["id"],publicId=public_ids[b["id"]],name=b["name"]) for b in kept]
                visible_notes=sorted(uid for uid,scope in ctx["domain"].items() if scope & keep_ids and uid in ctx["records"])
                personal=ai=0;attachment_map={};included=[];source_notes=[];attachment_fingerprint=[]
                for uid in visible_notes:
                    record=ctx["records"][uid][1]
                    if record.get("metadata",{}).get("kind")=="ai":ai+=1
                    else:personal+=1
                    info=library_api.info(ctx,uid)
                    source_notes.append([uid,record.get("expected_version"),ctx["epochs"].get(uid),sorted(ctx["domain"].get(uid,set())),info["shareEligible"]])
                    for attachment in library_api.attachments(db,uid):
                        eligible=info["shareEligible"] and attachment["mediaType"] in MEDIA_TYPES
                        targets=sorted(k for k in set(ctx["domain"].get(uid,set()))&keep_ids if body_allowed(ctx,k))
                        row=dict(id=attachment["id"],name=attachment["name"],reason="私有原件不导出",nodeIds=targets,shareEligible=eligible,mediaType=attachment["mediaType"])
                        attachment_map[row["id"]]=row
                        attachment_fingerprint.append([row["id"],attachment["digest"],attachment["size"],uid])
                require(set(data.attachmentAliases)<=attachment_map.keys() and len({item.id for item in data.attachments})==len(data.attachments))
                for aid,name in data.attachmentAliases.items():attachment_map[aid]["name"]=clean_name(name)
                for chosen in data.attachments:
                    row=attachment_map.get(chosen.id)
                    if row is None or not row["shareEligible"] or chosen.nodeId not in row["nodeIds"] or chosen.nodeId not in public_ids:
                        raise HTTPException(403,"附件不可公开或不属于所选范围；严格本地和未经允许的来源不得导出")
                    included.append(dict(node=public_ids[chosen.nodeId],name=clean_name(chosen.name),mediaType=row["mediaType"],kind="metadata-only"))
                package=export_template(kept,[b["id"] for b in kept],data.appearance,data.resources,data.routes,
                        family_ids=set(data.familyIds)&keep_ids,relations=selected_relations,attachments=included,
                        modern_appearance=bool(data.tags or {"familyIds","relations"}&data.model_fields_set))
                bound_tags=[]
                if data.tags:
                    tags,bound_tags=public_tag_rows(root,db,ctx,data.tags,public_ids)
                    # Normalise the v3 envelope only after original validation.
                    # Only explicit C4 accepts v4; legacy readers reject, never discard tags.
                    package=dict(package,format=FORMAT4,attachments=package.get("attachments",[]),
                                 relations=package.get("relations",[]),tags=tags)
                selected_attachments={item.id for item in data.attachments}
                detail=[row for aid,row in attachment_map.items() if aid not in selected_attachments]
                excluded=dict(personalNotes=personal,aiNotes=ai,attachments=len(detail),attachmentDetails=detail,
                              tags=None,tagsAvailable=False,tagNotice=("本次未选择公开标签，私有标签不会导出。" if tag_release.RELEASE.public_export
                                         else "公开标签传输暂不可用，私有标签保留在本地。"),credentials=True)
                if data.tags:
                    excluded.update(tagsAvailable=True,tagNotice="仅公开明确选中的标签别名；接收方须逐项选择并确认导入。")
                content=json.dumps(package,ensure_ascii=False,indent=2)
                body=dict(workspaceId=m["id"],profileInstanceId=m.get("profileInstanceId"),package=package,content=content,
                          contentHash=sha256(content.encode("utf8")).hexdigest(),items=items,excluded=excluded,includedAttachments=included,
                          issues=issues,canConfirm=not issues,familyOptions=family_options,relationOptions=list(options.values())[:2000],relationOptionsTotal=len(options),
                          routeSemantics="公开模板导航与关系参考（非正式知识关系，不含核验证据或掌握度）")
                # Bind current source revisions, attachment bytes' digest and actual
                # relation authority internally, including changes with identical label.
                # None of these source identifiers/hashes goes into package/content.
                source=dict(instance=instance,activation=epoch,sky=selected,policy=ctx["policy"],
                            structure=ctx["membershipEpoch"],notes=source_notes,attachments=attachment_fingerprint,
                            relations=relation_fingerprint,aliases=ctx["aliases"])
                if data.tags: source["selectedTags"]=bound_tags
                active(data)
                if activation()!=epoch or library_api.instance_key(root)!=instance:
                    raise HTTPException(409,"工作区已切换，请重新预览")
                fingerprint=hmac.new(secret,c3.canonical(dict(source=source,request=data.model_dump(exclude={"previewToken"}),modernAppearance=bool({"familyIds","relations"}&data.model_fields_set),body=body)).encode("utf8"),sha256).hexdigest()
                return instance,fingerprint,body

    @api.post("/preview-export")
    def preview(data:Preview,response:Response):
        response.headers['Cache-Control']='no-store'
        try:
            with lock:
                instance,fingerprint,body=make(data)
                current=monotonic()
                for key,row in list(previews.items()):
                    if row["deadline"]<=current or row["instance"]==instance:previews.pop(key,None)
                if len(previews)>=100:raise HTTPException(429,"公开预览过多，请稍后重试")
                token=secrets.token_hex(32);previews[token]=dict(instance=instance,fingerprint=fingerprint,deadline=current+600,tagExport=bool(data.tags))
                return dict(previewToken=token,**body)
        except (ValueError,TypeError,KeyError):raise HTTPException(422,"公开字段无效，请移除敏感名称或非法引用") from None

    @api.post("/confirm-export")
    def confirm(data:Confirm,response:Response):
        response.headers['Cache-Control']='no-store'
        try:
            with lock:
                prior=previews.get(data.previewToken)
                if not prior or monotonic()>=prior["deadline"]:raise HTTPException(409,"公开预览失效，请重新预览")
                # Tag capability is one-shot even if permissions, revision or the
                # request body changed. Existing v1-v3 flow remains unchanged.
                if prior.get("tagExport"): previews.pop(data.previewToken,None)
                instance,fingerprint,body=make(data)
                if instance!=prior["instance"] or not hmac.compare_digest(prior["fingerprint"],fingerprint):
                    raise HTTPException(409,"公开预览或实际来源已变化，请重新确认")
                if not body["canConfirm"]:raise HTTPException(422,"请先逐项匿名或移除不可公开内容")
                previews.pop(data.previewToken,None)
                return body["package"]
        except (ValueError,TypeError,KeyError):raise HTTPException(422,"公开字段无效，请重新预览") from None

    @api.post("/cancel-export")
    def cancel(data:Cancel,response:Response):
        response.headers['Cache-Control']='no-store'
        with lock:
            root,m=active(data);row=previews.get(data.previewToken)
            if row and row["instance"]==library_api.instance_key(root):previews.pop(data.previewToken,None)
            return dict(workspaceId=m["id"],profileInstanceId=m.get("profileInstanceId"),cancelled=True)
    return api
