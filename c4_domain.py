"""C4: explicit domain and intake plans, sharing C3's write gates and durable receipt rules.
Graph rows and journaled note stages commit together; previews never write.
"""
from hashlib import sha256
import json
from pathlib import Path
import unicodedata
import tag_release
from time import time
from typing import Literal, Annotated
from uuid import uuid4, uuid5, NAMESPACE_URL

from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import text
import c3_changes as c3
import guide_api, guide_scopes, guide_skills, library_api, notes
import planet_environment as env
import public_sharing as public
import surface_layout as surf

KEY=c3.KEY

class Knowledge(c3.Strict):
    id:KEY
    name:str=Field(min_length=1,max_length=120)
    noteId:KEY|None=None
    definition:str|None=Field(default=None,max_length=3000)
    dependsOn:list[KEY]=Field(default_factory=list,max_length=20)

class Basis(c3.Strict):
    noteId:KEY
    sourceVersion:c3.V
    offset:int=Field(ge=0,le=1048576)
    length:int=Field(ge=1,le=1000)
    claim:str=Field(min_length=1,max_length=500)
    conditions:str=Field(min_length=1,max_length=500)

class Relation(c3.Strict):
    id:KEY
    source:KEY
    target:KEY
    kind:Literal["依赖","应用","对比"]
    evidence:Basis|None=None

class DomainDraft(c3.Strict):
    mode:Literal["planet","domain"]="planet"
    title:str|None=Field(default=None,max_length=120)
    galaxyName:str=Field(min_length=1,max_length=80)
    galaxyId:KEY|None=None
    planetName:str=Field(min_length=1,max_length=80)
    planetId:KEY|None=None
    visualType:env.VisualType|None=None
    definition:str|None=Field(default=None,max_length=8000)
    scope:str|None=Field(default=None,max_length=8000)
    route:str|None=Field(default=None,max_length=8000)
    knowledge:list[Knowledge]=Field(default_factory=list,max_length=100)
    relations:list[Relation]=Field(default_factory=list,max_length=100)

class DomainRequest(c3.PathRequest):
    mode:Literal["planet","domain"]|None=None
    title:str|None=Field(default=None,max_length=120)
    galaxyName:str|None=Field(default=None,max_length=80)
    galaxyId:KEY|None=None
    planetName:str|None=Field(default=None,max_length=80)
    planetId:KEY|None=None
    visualType:env.VisualType|None=None
    definition:str|None=Field(default=None,max_length=8000)
    scope:str|None=Field(default=None,max_length=8000)
    route:str|None=Field(default=None,max_length=8000)
    knowledge:list[Knowledge]|None=Field(default=None,max_length=100)
    relations:list[Relation]|None=Field(default=None,max_length=100)
    selected:list[KEY]|None=Field(default=None,max_length=250)
    proposalId:KEY|None=None
    expectedVersion:int|None=Field(default=None,ge=1)

class MaterialRequest(c3.PathRequest):
    purpose:Literal["material","historical","inbox","unknown"]|None=None
    body:str|None=Field(default=None,max_length=1048576)
    source:str|None=Field(default=None,max_length=500)
    noteId:KEY|None=None
    planetId:KEY|None=None
    selected:list[KEY]|None=Field(default=None,max_length=100)
    proposalId:KEY|None=None
    expectedVersion:int|None=Field(default=None,ge=1)

class PublicRequest(c3.PathRequest):
    template:dict|None=None
    selected:list[KEY]|None=Field(default=None,max_length=250)
    proposalId:KEY|None=None
    expectedVersion:int|None=Field(default=None,ge=1)

def norm(s):return unicodedata.normalize("NFKC",s).strip().casefold()
def uid(workspace,*args):return str(uuid5(NAMESPACE_URL,"cognisphere:c4:"+workspace+":"+c3.canonical(args)))
def error(code,message,status=422):c3.fail(status,code,message)
def validated_tag_template(p):
    import re
    import celestial_tags as labels
    require=public.require
    require(tag_release.RELEASE.public_import)
    # Legacy validator continues to reject v4 everywhere outside this explicit C4 path.
    public.validate(dict({k:v for k,v in p.items() if k!="tags"},format=public.FORMAT3))
    tags=p["tags"];require(isinstance(tags,list) and 0<len(tags)<=250)
    ids={n["id"] for n in p["nodes"]};pairs=[];counts={}
    for i,r in enumerate(tags,1):
        require(isinstance(r,dict) and set(r)=={"id","node","name"} and r["id"]=="t"+str(i) and r["node"] in ids)
        display,key=labels.normalise_name(r["name"]);normed=unicodedata.normalize("NFKC",display)
        require(display==r["name"] and public.clean_name(display)==display)
        public.clean_name(normed)
        require(not re.search(r"(?i)[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}",normed))
        pairs.append((int(r["node"]),key));counts[r["node"]]=counts.get(r["node"],0)+1
    require(pairs==sorted(set(pairs)) and max(counts.values())<=labels.MAX_TAGS)


def tag_readable(sky,policy,bid):
    chain=library_api.ancestors(bid,sky)
    galaxies=c3.galaxies_for({"sky":sky,"domain":{}},bid)
    return (chain and sky[chain[-1]].get("parent")=="" and not any(sky[i].get("archived") for i in chain)
            and galaxies and library_api.policy_for(policy,galaxies)["read"])


def tag_receipt(raw,home,root,db):
    result=json.loads(raw)
    if "publicTagCreated" not in result:return result
    # A receipt is read-only, but must not redisclose snapshot bodies after access is revoked.
    if not tag_release.RELEASE.public_import:
        error("candidate","公开标签传输暂不可用；私有标签保留在本地。",409)
    sky=library_api.bodies(db);policy=library_api.load_policy(home,root);edit=c3.load_policy(home,root)
    if any(not tag_readable(sky,policy,b["id"]) or not c3.permitted(edit,{"sky":sky,"domain":{}},[b["id"]]) for b in result["bodies"]):
        error("stale-receipt","目标已变或权限已撤回。",409)
    return result


def plan_public_tags(db,t,mapped,projected,policy,read_policy,items,item,check_select,selected,state):
    """Preview only. No lazy DDL, no allocation of a local UUID until confirm."""
    from collections import Counter
    import celestial_tags as labels
    digest=c3.digest(t);guards=[];planned=Counter();cache={}
    aliases=Counter(mapped.values());body_items={i["id"]:i for i in items if i["kind"]=="public-node"}
    bindings={};allowed={}
    has_bind=labels._has(db,"celestial_tag_imports")
    if has_bind:
        bindings={k:(b,i) for k,b,i in db.exec_driver_sql(
            "SELECT public_tag_id,body_id,local_tag_id FROM celestial_tag_imports WHERE package_digest=?",(digest,))}
    for r in t["tags"]:
        pid=r["id"];node=r["node"];bid=mapped[node];body=projected[bid]
        if bid not in allowed:
            chain=library_api.ancestors(bid,projected);parent=projected.get(body["parent"])
            galaxies=c3.galaxies_for({"sky":projected,"domain":{}},bid)
            physical=(body.get("kind")=="星系" or surf.is_planet(body,projected) or
                      (body.get("kind")=="天体" and body.get("celestial") in (None,"卫星") and surf.is_planet(parent,projected)))
            allowed[bid]=(chain and projected[chain[-1]].get("parent")=="" and not any(projected[i].get("archived") for i in chain)
                and galaxies and physical and library_api.policy_for(read_policy,galaxies)["read"]
                and c3.permitted(policy,{"sky":projected,"domain":{}},[bid]))
        issue=None;action="create";lid=None;bound=bindings.get(pid);epoch=0;existing=[]
        if aliases[bid]!=1 or not body_items[node]["allowed"] or not allowed[bid]:
            issue="目标不可用，请重新选择。"
        else:
            if bid not in cache:
                existing=labels.rows(db,bid)
                epoch=(db.exec_driver_sql("SELECT epoch FROM celestial_tag_state WHERE body_id=?",(bid,)).scalar() or 0) if labels._has(db,"celestial_tag_state") else 0
                cache[bid]=(existing,epoch)
            existing,epoch=cache[bid];key=labels.normalise_name(r["name"])[1]
            if bound:
                b,lid=bound
                if b!=bid or not any(x["id"]==lid for x in existing):issue="此前导入的标签已删除或目标已变；不会自动恢复。"
                else:action="reuse"
            else:
                same=[x for x in existing if labels.normalise_name(x["name"])[1]==key]
                if same:action="reuse";lid=same[0]["id"]
            if not issue and action=="create" and len(existing)+planned[bid]>=labels.MAX_TAGS:
                issue="此天体的标签数量已达上限。"
        rid="public-tag:"+pid
        row=item(rid,"public-tag",r["name"],action,[node],after={"name":r["name"],"node":node},issue=issue)
        if rid in selected:
            guards.append([pid,bid,epoch,bound,lid,action,issue])
        if check_select(row):
            if action=="create":planned[bid]+=1
            state["publicTags"].append((digest,pid,bid,lid,r["name"],bool(bound)))
    return c3.digest([digest,guards])


def write_public_tags(db,entries):
    import celestial_tags as labels
    if not entries:return (0,0)
    labels.schema(db)
    db.exec_driver_sql("""CREATE TABLE IF NOT EXISTS celestial_tag_imports(
        package_digest TEXT NOT NULL,public_tag_id TEXT NOT NULL,local_tag_id TEXT NOT NULL,body_id TEXT NOT NULL,
        PRIMARY KEY(package_digest,public_tag_id))""")
    created=0
    for digest,pid,bid,lid,name,bound in entries:
        if lid is None:
            lid=str(uuid4());_,key=labels.normalise_name(name)
            db.exec_driver_sql("INSERT INTO celestial_tags VALUES(?,?,?,?,1)",(lid,bid,name,key))
            db.exec_driver_sql("INSERT INTO celestial_tag_state VALUES(?,1) ON CONFLICT(body_id) DO UPDATE SET epoch=epoch+1",(bid,))
            created+=1
        if not bound:
            db.exec_driver_sql("INSERT INTO celestial_tag_imports VALUES(?,?,?,?)",(digest,pid,lid,bid))
    return created,len(entries)-created


def safe_public(p):
    # Public interchange v1/v2 remain readable; v3 carries only whitelisted
    # family/appearance and typed nonformal references. No source IDs or proof.
    try:
        if isinstance(p,dict) and p.get("format")=="cognisphere.public.v4":validated_tag_template(p)
        else:public.validate(p)
    except (ValueError,TypeError,KeyError):error("template","无效或含不允许字段的公开模板")
    return p

class Service:
    def __init__(self,changes):
        self.c3=changes;self.home=changes.home;self.plans={}
        self.active=changes.active;self.db=changes.database

    def ident(self,root):return self.c3.identity(root)
    def checkpoint(self,root):return c3.local_state_path(self.home/"domain-checkpoints"/(self.ident(root)+".json"))
    def local(self,root):
        key=self.ident(root)
        if key not in self.plans:self.plans[key]=c3.read_json(self.checkpoint(root),{})
        return self.plans[key]
    def pause_save(self,root):
        c3.write_json(self.checkpoint(root),{k:{**v,"preview":None,"grantRevision":None} for k,v in self.local(root).items() if v["status"]=="paused"})
    def saved(self,root,db,proposal):
        if getattr(self,"journal_cleaned",None) and self.journal_cleaned(root,proposal):error("source-cleared","原始会话已清理，不恢复未提交候选",409)
        p=self.local(root).get(proposal)
        if p:return p
        if db.dialect.has_table(db,"c4_blueprints"):
            raw=db.scalar(text("SELECT state FROM c4_blueprints WHERE instance=:i AND id=:p"),dict(i=self.ident(root),p=proposal))
            if raw:
                p=json.loads(raw);self.local(root)[proposal]=p;return p
        error("not-found","找不到当前实例的候选",404)
    def native_gate(self,root,db,ctx,scope_id,skill,prior=None,mode=None):
        sc,ids=self.c3.grant_check(root,ctx,scope_id,prior,action="domain")
        actual=guide_skills.selected(db,skill["id"],skill["version"])
        if not ("create_planet" in actual["capabilities"] and (mode!="domain" or "create_knowledge" in actual["capabilities"])):
            error("skill-capability","Skill 未声明相应建星/建域能力",403)
        return sc,ids
    def native(self,root,db,ctx,draft,scope_id,skill,prior):
        declared=guide_skills.selected(db,skill["id"],skill["version"])["capabilities"]
        if draft.relations and "create_relation" not in declared:
            error("skill-capability","当前 Skill 未声明关系能力，拒绝这份原生工具返回的关系提案",403)
        p=dict(proposalId=str(uuid4()),version=1,status="preview",origin="native",scopeId=scope_id,
               grantRevision=prior,skill={"id":skill["id"],"version":skill["version"]},kind="domain",
               draft=draft.model_dump(exclude_none=True),selected=None,expiresAt=int(time()+c3.TTL))
        # Native tool is strictly drafting. Model-selected material never
        # travels to the supplier; only user-provided arguments were sent.
        result,_=self.build(root,db,p)
        p["preview"]=result;p["selected"]=result["selected"]
        return p,result
    def register_native(self,root,db,p):
        value,_=self.build(root,db,p)
        if value["baseRevision"]!=p["preview"]["baseRevision"]:error("baseline-conflict","领域状态已变，请重新讨论",409)
        p["preview"]=value;self.local(root)[p["proposalId"]]=p
        if getattr(self,"journal_hook",None):self.journal_hook(root,p)
        return value
    def revise(self,root,db,req,kind):
        data=req.model_dump(exclude_unset=True,exclude={"path","proposalId","expectedVersion","selected"})
        old=self.saved(root,db,req.proposalId) if req.proposalId else None
        if old:
            if old["kind"]!=kind or old["version"]!=req.expectedVersion or old["status"]=="cancelled":
                error("version-conflict","候选来源或版本已变",409)
        elif req.expectedVersion is not None:error("version-conflict","缺候选身份",409)
        p={**(old or dict(proposalId=str(uuid4()),version=0,origin="manual",scopeId=None,kind=kind,draft={}))}
        draft={**p["draft"],**data}
        if kind=="domain":draft=DomainDraft.model_validate(draft).model_dump(exclude_none=True)
        elif kind=="material":
            if not draft.get("purpose"):error("material","请选择资料、历史成果或待整理")
        else:
            safe_public(draft.get("template"))
            if old and "template" in data and old["draft"].get("template")!=data["template"] and "cognisphere.public.v4" in (data["template"].get("format"),(old["draft"].get("template") or {}).get("format")) and req.selected is None:
                error("selection","模板已变，请明确重新选择。",409)
        if old and old["origin"]=="native":
            try:self.native_gate(root,db,self.c3.state(root,db)[0],old["scopeId"],old["skill"],old.get("grantRevision",-1) or -1,draft.get("mode"))
            except HTTPException:
                # An inline selection must not widen a revoked native proposal
                # by silently converting its authority to a manual draft.
                if kind=="domain" and old["draft"].get("mode")=="planet" and draft.get("mode")=="domain" and req.selected and any(k not in {"galaxy","planet"} for k in req.selected):
                    raise
                p.update(origin="manual",scopeId=None,grantRevision=None)
        p.update(draft=draft,status="preview",version=p["version"]+1,expiresAt=int(time()+c3.TTL))
        p["selected"]=req.selected if req.selected is not None else (None if not old else p.get("selected"))
        result,_=self.build(root,db,p);p["preview"]=result;p["selected"]=result["selected"]
        if not old and len(self.local(root))>=100: error("candidate-limit","请先取消旧候选",409)
        self.local(root)[p["proposalId"]]=p
        if old and old["status"]=="paused":
            try:self.pause_save(root)
            except Exception:
                self.local(root)[p["proposalId"]]=old;raise
        if getattr(self,"journal_hook",None):self.journal_hook(root,p)
        return result
    def build(self,root,db,p):
        if p.get("c5Guard"):
            if not getattr(self,"c5_guard",None):error("c5-stale","分析任务授权已失效",409)
            self.c5_guard(root,db,p)
        ctx,policy,links,proofs,rev=self.c3.state(root,db)
        sky={k:v.copy() for k,v in ctx["sky"].items()}
        records=dict(ctx["records"]);plots=surf.rows(db)
        material=surf.load_context(db,root)
        workspace=material["workspaceId"]
        state=dict(sky=sky,links=dict(links),proofs=json.loads(c3.canonical(proofs)),plots=list(plots),newNotes={},
                   publicRefs=[],publicRoutes=[],publicMeta=[],publicRelations=[],tasks={},intake=None)
        items=[];blocking=[];remaining=[];created=[];reused=[];selected=p["selected"];draft=p["draft"]
        def item(id,kind,name,action,deps=(),before=None,after=None,issue=None):
            row=dict(id=id,kind=kind,name=name,action=action,dependsOn=list(deps),allowed=not issue,before=before,after=after)
            if issue:row.update(issue=issue)
            items.append(row);return row
        def check_select(row):
            if row["id"] not in selected:return False
            if not row["allowed"]:blocking.append(row["issue"]);return False
            if any(dep not in selected or any(i["id"]==dep and not i["allowed"] for i in items) for dep in row["dependsOn"]):
                blocking.append(row["name"]+" 缺少已选依赖");return False
            return True
        def permission(ids):
            return c3.permitted(policy,ctx,ids)
        def new_note(title,source,body=None,identity=None):
            rawbody=body if body is not None else "# "+title+"\n\n待核验；此处是明确确认的知识占位原文，不代表掌握或 AI 笔记。"
            identity=identity or uid(workspace,"knowledge",norm(title))
            raw=f"---\nnode_id: {identity}\nsource: {json.dumps(source,ensure_ascii=False)}\n---\n{rawbody}".encode()
            parsed=notes.parse_note(raw)
            if identity in records:
                if records[identity][1]["expected_version"]!=parsed["expected_version"]:error("note-conflict","原笔记已存在，不能覆盖",409)
                return identity
            records[identity]=(None,parsed)
            state["newNotes"][identity]=raw
            return identity
        def by_name(title):
            return [n for n,(_,record) in records.items() if n not in ctx["aliases"] and norm(library_api.title(record))==norm(title)]
        def context(planet):
            return {**material,"planetId":planet,"bodies":sky,"bodyIds":set(sky),"layout":state["plots"],
                    "notes":{n:v[1] for n,v in records.items()},"links":list(state["links"].values()),
                    "primary":surf.primary_index(state["plots"],ctx["aliases"])}
        def add_link(a,b,kind,edge_id=None):
            if any((e["node"],e["target"],e["kind"])==(a,b,kind) for e in state["links"].values()):return
            rid=edge_id or uid(workspace,"link",a,b,kind)
            state["links"][rid]=dict(id=rid,node=a,target=b,kind=kind)
        def place(n,planet,title=None):
            layout=context(planet);previous=layout["primary"].get(n)
            if previous:
                if previous["planetId"]!=planet:add_link(n,planet,"投影")
                return previous
            data=surf.Place(path=str(root),planetId=planet,noteId=n,name=title)
            entry,_=surf.plan_place(db,layout,data)
            state["plots"].append(entry);add_link(n,planet,"投影")
            return entry
        visual=None;environment_recipe=None;focus=""
        if p["kind"]=="domain":
            domain=DomainDraft.model_validate(draft)
            sc=None;allowed_notes=None;relation_capable=True
            if p["origin"]=="native":
                sc,allowed_notes=self.native_gate(root,db,ctx,p["scopeId"],p["skill"],p["grantRevision"],domain.mode)
                relation_capable="create_relation" in guide_skills.selected(db,p["skill"]["id"],p["skill"]["version"])["capabilities"]
            kn={k.id:k for k in domain.knowledge};relations={r.id:r for r in domain.relations}
            keys=set(kn)|set(relations)
            if len(keys)!=len(domain.knowledge)+len(domain.relations) or keys&{"galaxy","planet"}:
                error("items","候选 ID 重复或与系统冲突")
            if selected is None:
                selected=["galaxy","planet",*(list(kn) if domain.mode=="domain" else []),
                          *([r.id for r in domain.relations if r.evidence] if domain.mode=="domain" else [])]
            if len(set(selected))!=len(selected) or set(selected)-keys-{"planet","galaxy"}:error("selection","所选项未知或重复")
            if domain.mode=="planet":
                selected=[k for k in selected if k in {"planet","galaxy"}]
            def sky_pick(name,kind,parent,explicit):
                found=[b for b in sky.values() if b["kind"]==kind and b["parent"]==parent and norm(b["name"])==norm(name)]
                if explicit:
                    b=sky.get(explicit)
                    if b and b["kind"]==kind and b["parent"]==parent:return b,None
                    return None,"所选稳定对象不在该层级"
                if len(found)>1:return None,"同名存在多个稳定对象，请明确选择 ID"
                return (found[0],None) if found else (None,None)
            galaxy,issue=sky_pick(domain.galaxyName,"星系","",domain.galaxyId)
            gid=galaxy["id"] if galaxy else uid(workspace,"galaxy",norm(domain.galaxyName))
            if not permission([gid if galaxy else ""]):issue="星系结构权限禁止"
            if sc and (galaxy and gid not in sc["galaxyIds"] or not galaxy and sc["galaxyIds"]):
                issue="星系不在本父任务的明确建域范围"
            gr=galaxy or dict(id=gid,name=domain.galaxyName,parent="",kind="星系",x=50,y=50,color="#88ccff",form="自动")
            g=item("galaxy","galaxy",gr["name"],"reuse" if galaxy else "create",before=galaxy,after=gr,issue=issue)
            # A chosen planet always has the necessary existing/new galaxy;
            # public template imports (below) do not enlarge branch selection.
            if "planet" in selected and not galaxy and "galaxy" not in selected:selected=["galaxy",*selected]
            if check_select(g) and not galaxy:sky[gid]=gr
            planet,pissue=sky_pick(domain.planetName,"天体",gid,domain.planetId)
            if planet and not surf.is_planet(planet,sky):pissue="这不是可收录知识的实际行星"
            if planet and planet.get("archived"):pissue="目标行星已归档，请先显式恢复"
            if issue:pissue=issue
            pid=planet["id"] if planet else uid(workspace,"planet",gid,norm(domain.planetName))
            typ=env.describe(planet)["visualType"] if planet else (domain.visualType or env.DEFAULT)
            if planet and domain.visualType and domain.visualType!=typ:pissue="已有行星保留原环境；不要以建域改写历史"
            pr=planet or dict(id=pid,name=domain.planetName,parent=gid,kind="天体",celestial="行星",x=50,y=50,
                             color="#88ccff",form="自动",visualType=typ,environmentRecipe=env.recipe(pid,typ))
            if not permission([gid] if galaxy else [""]):pissue="目标星系禁止结构写入"
            visual=typ;environment_recipe=env.describe(pr)["environmentRecipe"];focus=pid
            r=item("planet","planet",pr["name"],"reuse" if planet else "create",["galaxy"] if not galaxy else (),planet,pr,pissue)
            if check_select(r) and not planet:sky[pid]=pr
            # DFS: dependency closure is checked server-side, in order.
            order=[];done=set();stack=set()
            def visit(k):
                if k in stack:error("dependency","候选依赖形成环")
                if k in done:return
                stack.add(k)
                for d in kn[k].dependsOn:
                    if d not in kn:error("dependency","未知知识依赖")
                    visit(d)
                stack.remove(k);done.add(k);order.append(k)
            for k in kn:visit(k)
            mapping={}
            before_primary=material["primary"]
            for k in order:
                v=kn[k];deps=["planet",*v.dependsOn];known=by_name(v.name)
                n=v.noteId or (known[0] if len(known)==1 else None)
                ni=None
                if planet and "planet" not in selected and domain.mode=="domain":ni="请明确选择目标行星"
                if v.noteId and (n not in records or n in ctx["aliases"]):ni="指定原笔记已失效"
                if not v.noteId and len(known)>1:ni="同名不同来源，需选择稳定原笔记 ID"
                if n and not permission([n]):ni="已有原文所在域禁止本次复用"
                if n and allowed_notes is not None and (n not in allowed_notes or not c3.galaxies_for(ctx,n)<=set(sc["galaxyIds"])):
                    ni="该原文或共享归属超出授权父任务"
                previous=before_primary.get(n) if n else None
                action="reuse" if previous and previous["planetId"]==pid else "project" if previous else "create"
                if n and not previous:action="reuse"
                row=item(k,"knowledge",v.name,action,deps,
                    dict(noteId=n,plotId=previous["id"] if previous else None,source=records[n][1]["source"]) if n and n in records else None,
                    dict(noteId=n,planetId=pid,status="pending"),ni)
                if check_select(row) and pid in sky and domain.mode=="domain":
                    if not n:n=new_note(v.name,"建域确认 · 待核验")
                    entry=place(n,pid,title=v.name);mapping[k]=n
                    record=dict(itemId=k,noteId=n,knowledgeId=entry["knowledgeId"],plotId=entry["id"],planetId=entry["planetId"])
                    (reused if row["action"]!="create" else created).append(record);row["after"]=record
                elif n and not ni:mapping[k]=n
                else:remaining.append(k)
            for rid,v in relations.items():
                a=mapping.get(v.source,v.source if v.source in records else None)
                b=mapping.get(v.target,v.target if v.target in records else None)
                deps=[k for k in (v.source,v.target) if k in kn]
                issue=None
                if not a or not b or a==b:issue="依赖端点尚未明确归属"
                if not v.evidence:issue="关系还需要独立原始依据，保持待复核候选"
                if not relation_capable:issue="当前 Skill 没有声明建立关系能力，选择其他 Skill 或人工重新预览"
                if a and b and not permission([a,b]):issue="端点所在域权限禁止"
                if a and b and allowed_notes is not None and any(n in ctx["records"] and
                    (n not in allowed_notes or not c3.galaxies_for(ctx,n)<=set(sc["galaxyIds"])) for n in (a,b)):
                    issue="关系端点超出父任务所能读取的真实域和笔记"
                existing=next((e for e in state["links"].values() if (e["node"],e["target"],e["kind"])==(a,b,v.kind)),None)
                action="reuse" if existing else "create" if not issue else "review"
                e=v.evidence
                if e and (e.noteId not in ctx["records"] or not permission([e.noteId]) or
                          allowed_notes is not None and (e.noteId not in allowed_notes or not c3.galaxies_for(ctx,e.noteId)<=set(sc["galaxyIds"]))):
                    issue="依据不在获准的稳定原文或共享域范围"
                bundle=state["proofs"].get(existing["id"]) if existing else None
                if bundle and c3.proof_state(db,existing,bundle,records,ctx["aliases"])["status"]!="confirmed":
                    issue="既有关系依据待证，请在维护中心复核";action="review"
                row=item(rid,"relation",v.kind,action,deps,existing,dict(node=a,target=b,kind=v.kind),issue)
                if check_select(row) and domain.mode=="domain":
                    if existing and bundle:
                        continue
                    # An old unproven legacy edge can retain the same ID,
                    # but only supplied independent proof can qualify it. Never
                    # label historical absence of proof as newly verified.
                    note=ctx["records"][e.noteId][1];quote=note["body"][e.offset:e.offset+e.length]
                    if note["expected_version"]!=e.sourceVersion or len(quote)!=e.length or not quote.strip() or note.get("metadata",{}).get("kind")=="ai":
                        blocking.append("关系原始依据版本或独立性无效");remaining.append(rid);continue
                    edgeid=existing["id"] if existing else uid(workspace,"link",a,b,v.kind)
                    add_link(a,b,v.kind,edgeid);edge=state["links"][edgeid]
                    pidproof=uid(workspace,"basis",edgeid,e.noteId,e.sourceVersion,e.offset,e.length)
                    proof=dict(noteId=e.noteId,sourceVersion=e.sourceVersion,offset=e.offset,length=e.length,
                        anchorDigest=c3.digest(quote),normalizedDigest=c3.digest(c3.normalize(quote)),originKey=c3.source_identity(note["source"]),
                        claim=e.claim,conditions=e.conditions,method="original",originIds=[],stance="support",relation=c3.edge_key(edge),withdrawn=False,ordinal=1)
                    bundle=dict(proofs={pidproof:proof},requiredClaims=[[c3.normalize(e.claim),c3.normalize(e.conditions)]])
                    state["proofs"][edgeid]=bundle
                    if c3.proof_state(db,edge,bundle,records,ctx["aliases"])["status"]!="confirmed":blocking.append("独立有效依据不足")
                else:remaining.append(rid)
            # All unchecked knowledge remains a candidate; never count pending as formal.
            remaining=list(dict.fromkeys([k for k in [*kn,*relations] if k not in selected]+remaining))
            if "planet" not in selected and "galaxy" not in selected:blocking.append("请选择本次建星或显式建域范围")
        elif p["kind"]=="material":
            purpose=draft["purpose"];n=draft.get("noteId");raw=draft.get("body");src=draft.get("source")
            if n and (n not in records or n in ctx["aliases"]):error("note-missing","原笔记失效",409)
            if n:
                existing=records[n][1]
                if raw is not None and raw!=existing["body"] or src is not None and src!=existing["source"]:
                    error("note-conflict","不会通过资料导入覆盖已有笔记",409)
                raw,src=existing["body"],existing["source"]
            if not raw or (not n and not src):error("material","新资料需要实际正文和来源，不能伪造已有笔记来源")
            nid=n or uid(workspace,"intake",c3.digest([raw,src]))
            hits=[]
            if purpose in ("material","historical"):
                for canonical,plot in material["primary"].items():
                    if canonical not in records or canonical==nid:continue
                    title=library_api.title(records[canonical][1])
                    if norm(title) and norm(title) in norm(raw):hits.append((canonical,plot,title))
            if selected is None:selected=["archive",*(["historical"] if purpose=="historical" else [])]
            item("archive","archive","保存唯一原始记录","reuse" if nid in records else "create",after=dict(noteId=nid,source=src))
            for target,plot,title in hits:
                item("ref:"+target,"reference",title,"reuse" if nid in plot["noteRefs"] else "project",["archive"],None,dict(noteId=target,plotId=plot["id"]),
                    None if permission([target,nid]) else "原文或目标知识所在域禁止关联")
            if purpose=="historical":item("historical","historical","登记待核验历史成果","create",["archive"],after=dict(status="pending-verification"))
            if purpose=="inbox" and draft.get("planetId"):
                planet=draft["planetId"]
                item("classify","classify","明确归类至行星","reuse" if nid in material["primary"] else "create",["archive"],after=dict(planetId=planet,noteId=nid),
                    issue=None if surf.is_planet(sky.get(planet),sky) and permission([planet,nid]) else "归类行星或原文权限无效")
            if purpose=="unknown":blocking.append("用途不明，请先选择普通资料、历史成果或待整理")
            for row in items:
                if not check_select(row):continue
                k=row["id"]
                if k=="archive":
                    if nid not in records:new_note("",src,raw,nid)
                elif k.startswith("ref:"):
                    target=k[4:];plot=next(pl for pl in state["plots"] if pl["id"]==material["primary"][target]["id"])
                    if nid not in plot["noteRefs"]:
                        state["plots"][state["plots"].index(plot)]={**plot,"noteRefs":[*plot["noteRefs"],nid]}
                elif k=="classify":
                    prior=material["primary"].get(nid)
                    if prior and prior["planetId"]!=draft["planetId"]:blocking.append("已有主归属请从维护入口调整，不复制造楼")
                    else:place(nid,draft["planetId"])
                elif k=="historical":
                    tid=uid(workspace,"historical-task",nid)
                    if not (db.dialect.has_table(db,"cognitive_tasks") and db.scalar(text("SELECT 1 FROM cognitive_tasks WHERE id=:id"),dict(id=tid))):
                        state["tasks"][tid]=dict(core=True,body_id=nid,source="外部成果",evidence="原始材料 ID："+nid,scope=library_api.title(records[nid][1]),
                           difficulty="综合实践任务",output="独立说明与历史成果待核验",criteria=[{"dimension":"理解","standard":"明确个人范围及原始条件"}])
                    state["taskId"]=tid
            state["intake"]=dict(noteId=nid,purpose=purpose,status="pending-verification" if purpose=="historical" else "archived")
            focus=""
        else:
            t=safe_public(draft["template"]);nodes={b["id"]:b for b in t["nodes"]}
            if selected is None:selected=[]
            mapped={};pending=set(nodes)
            while pending:
                ready=sorted(k for k in pending if nodes[k]["parent"] not in pending)
                if not ready:error("template","公开结构存在循环")
                for k in ready:
                    n=nodes[k];parent=mapped.get(n["parent"],"")
                    matches=[b for b in sky.values() if b["parent"]==parent and b["kind"]==n["kind"] and norm(b["name"])==norm(n["name"])]
                    issue="同名不同对象，不能自动匹配" if len(matches)>1 else None
                    old=matches[0] if len(matches)==1 else None
                    if old and not surf.active_body(old["id"],sky):issue="同名天体已归档，请先恢复或另用公开名称"
                    local=old["id"] if old else uid(workspace,"public",parent,n["kind"],norm(n["name"]))
                    # Never import a personal position or source recipe seed.
                    # A known family only creates a new local recipe for a new
                    # actual planet; an existing same-name body stays byte-identical.
                    new=old or dict(id=local,parent=parent,name=n["name"],kind=n["kind"],**public.public_appearance(n))
                    template_parent=nodes.get(n["parent"],{})
                    if not old and n["kind"]=="天体" and (not parent or template_parent.get("kind")=="星系"):
                        family=n.get("family",env.DEFAULT)
                        new.update(celestial="行星",visualType=family,environmentRecipe=env.recipe(local,family))
                    if not old and n["kind"]=="天体" and template_parent.get("kind")=="天体":new["celestial"]="卫星"
                    if not permission([old["id"] if old else parent]):issue="现有归属权限禁止导入"
                    row=item(k,"public-node",n["name"],"reuse" if old else "create",[n["parent"]] if n["parent"] else (),old,new,issue)
                    mapped[k]=local
                    if check_select(row) and not old:sky[local]=new
                    pending.remove(k)
            if t["format"]=="cognisphere.public.v4":
                state["publicTags"]=[]
                projected={**sky,**{i["after"]["id"]:i["after"] for i in items if i["kind"]=="public-node"}}
                rev=dict(rev,publicTags=plan_public_tags(db,t,mapped,projected,policy,ctx["policy"],items,item,check_select,selected,state))
            for i,r in enumerate(t["resources"]):
                row=item("resource:"+str(i),"public-resource",r["reference"],"reference",[r["node"]],after=r)
                if check_select(row):state["publicRefs"].append((mapped[r["node"]],r["reference"]))
            for i,r in enumerate(t["routes"]):
                row=item("route:"+str(i),"public-route","公开导航参考（不建正式知识边）","reference",[r["source"],r["target"]],after=r,
                         issue="两个模板名称复用为同一对象，不能形成自环" if mapped[r["source"]]==mapped[r["target"]] else None)
                if check_select(row):state["publicRoutes"].append((mapped[r["source"]],mapped[r["target"]]))
            for i,r in enumerate(t.get("relations",[])):
                # This is a public navigation reference, never a C3 formal
                # knowledge edge and never an assessment, evidence, or reward.
                row=item("public-relation:"+str(i),"public-route","公开关系参考："+r["kind"]+"（非正式关系）","reference",
                         [r["source"],r["target"]],after=r,
                         issue="两个模板名称复用为同一对象，不能形成自环" if mapped[r["source"]]==mapped[r["target"]] else None)
                if check_select(row):state["publicRelations"].append((mapped[r["source"]],mapped[r["target"]],r["kind"]))
            for i,r in enumerate(t.get("attachments",[])):
                row=item("metadata:"+str(i),"public-metadata",r["name"]+"（仅目录，不含原件）","reference",[r["node"]],after=r)
                if check_select(row):state["publicMeta"].append((mapped[r["node"]],r["name"],r["mediaType"]))
        if len(set(selected))!=len(selected) or set(selected)-{i["id"] for i in items}:error("selection","请选择实际预览中的项目")
        if "publicTags" in state:
            # A v4 preview must not reveal unrelated recipient bodies or hidden matching rows.
            for r in items:
                if r["kind"]=="public-node" and not tag_readable(projected,ctx["policy"],mapped[r["id"]]):
                    r.update(before=None,after=None,allowed=False,issue="目标不可用，请重新选择。")
                    if r["id"] in selected:blocking.append(r["issue"])
        if not selected:blocking.append("尚未选择任何要确认的项目")
        state.update(createdKnowledge=created,reusedKnowledge=reused,remainingCandidates=remaining,focusId=focus)
        shown_draft={k:v for k,v in draft.items() if k!="body"}
        view=dict(proposalId=p["proposalId"],version=p["version"],status=p["status"],origin=p["origin"],scopeId=p["scopeId"],
                  title=draft.get("title") or draft.get("planetName") or "选择性导入",mode=draft.get("mode",p["kind"]),draft=shown_draft,
                  selected=selected,expiresAt=p["expiresAt"],items=items,blocking=list(dict.fromkeys(blocking)),
                  bodiesBefore=list(ctx["sky"].values()),bodiesAfter=list(sky.values()),visualType=visual,
                  environmentRecipe=environment_recipe,baseRevision=rev,remainingCandidates=remaining)
        if "publicTags" in state:
            for k in ("bodiesBefore","bodiesAfter"):
                view[k]=[b for b in view[k] if tag_readable(projected,ctx["policy"],b["id"])]
        return view,state


    def confirm(self,root,engine,user,proposal):
        # C3 uses the same global note/policy/scope lock ordering; no model or
        # child task owns this route or the write transaction.
        stages=[];committed=False;folder=root/"knowledge"
        with engine.begin() as db:
            pending=db.dialect.has_table(db,"note_operations") and db.scalar(text("SELECT 1 FROM note_operations WHERE done=0 LIMIT 1"))
        if pending:notes.recover(folder,engine)
        try:
            with engine.begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE")
                db.execute(text("""CREATE TABLE IF NOT EXISTS c4_commits(
                    id TEXT PRIMARY KEY, instance TEXT NOT NULL, proposal TEXT NOT NULL,
                    version INTEGER NOT NULL, request_key TEXT NOT NULL,result TEXT,
                    UNIQUE(instance,request_key),UNIQUE(instance,proposal,version))"""))
                identity=self.ident(root)
                existing=db.execute(text("SELECT * FROM c4_commits WHERE instance=:i AND request_key=:k"),
                                     dict(i=identity,k=user.requestKey)).mappings().first()
                if existing:
                    if (existing["proposal"],existing["version"])!=(proposal,user.version):
                        error("request-conflict","幂等键已用于另一批候选",409)
                    return tag_receipt(existing["result"],self.home,root,db)
                prior=db.scalar(text("SELECT result FROM c4_commits WHERE instance=:i AND proposal=:p AND version=:v"),
                                dict(i=identity,p=proposal,v=user.version))
                if prior:return tag_receipt(prior,self.home,root,db)
                p=self.saved(root,db,proposal)
                if p["version"]!=user.version or p["status"]!="preview" or time()>=p["expiresAt"]:
                    error("expired","候选版本已变、过期或暂停，请重新预览",409)
                old_view=p["preview"]
                view,state=self.build(root,db,p)
                if view["baseRevision"]!=old_view["baseRevision"]:error("baseline-conflict","星图、依据或权限已变，请重新比较并确认",409)
                if view["blocking"]:c3.fail(422,"blocked","只可一次确认获选依赖闭包",changes=view["blocking"])
                old_sky=library_api.bodies(db)
                if old_sky!=state["sky"]:
                    self.c3.persist(db,[self.c3.Body.model_validate(b) for b in state["sky"].values()])
                if state["newNotes"]:
                    db.execute(text("""CREATE TABLE IF NOT EXISTS note_operations(
                        request_id TEXT PRIMARY KEY,node_id TEXT,old_hash TEXT,new_hash TEXT,done INTEGER DEFAULT 0)"""))
                    for nid,raw in state["newNotes"].items():
                        # Physical staging name is random and internal; a
                        # crash before SQLite commit cannot create a visible
                        # note. A committed row is recoverable by notes.recover.
                        journal="c4-"+str(uuid4());path=folder/(journal+".tmp")
                        with path.open("xb") as output:
                            output.write(raw);output.flush()
                            import os
                            os.fsync(output.fileno())
                        stages.append(path)
                        notes.record_version(db,nid,raw,"domain-create")
                        db.execute(text("INSERT INTO note_operations VALUES (:r,:n,NULL,:h,0)"),
                                  dict(r=journal,n=nid,h=sha256(raw).hexdigest()))
                old_links=c3.link_rows(db)
                delta=[row for k,row in state["links"].items() if k not in old_links]
                if delta:
                    before=self.c3.structure(db)
                    db.execute(text("INSERT INTO knowledge_links VALUES (:id,:node,:target,:kind)"),delta)
                    self.c3.record(db,before,"C4 · 明确确认选中闭包",before["aliases"])
                old_proofs=c3.evidence_rows(db)
                if old_proofs!=state["proofs"]:
                    db.execute(text("CREATE TABLE IF NOT EXISTS c3_relation_evidence (relation_id TEXT PRIMARY KEY,record TEXT NOT NULL)"))
                    for rid,record in state["proofs"].items():
                        if old_proofs.get(rid)!=record:
                            db.execute(text("INSERT OR REPLACE INTO c3_relation_evidence VALUES (:id,:record)"),dict(id=rid,record=c3.canonical(record)))
                old_plots={r["id"]:r for r in surf.rows(db)}
                for plot in state["plots"]:
                    before=old_plots.get(plot["id"])
                    if before!=plot:surf.persist(db,plot,previous=before,operation="domain-confirm" if before is None else "reference-intake")
                if state["tasks"]:
                    db.execute(text("CREATE TABLE IF NOT EXISTS cognitive_tasks(id TEXT PRIMARY KEY,snapshot TEXT NOT NULL)"))
                    for tid,task in state["tasks"].items():
                        db.execute(text("INSERT INTO cognitive_tasks VALUES (:id,:snapshot)"),dict(id=tid,snapshot=c3.canonical(task)))
                if state["intake"]:
                    db.execute(text("CREATE TABLE IF NOT EXISTS c4_intake(note_id TEXT,purpose TEXT,record TEXT,PRIMARY KEY(note_id,purpose))"))
                    row=state["intake"]
                    db.execute(text("INSERT OR IGNORE INTO c4_intake VALUES (:id,:purpose,:record)"),
                              dict(id=row["noteId"],purpose=row["purpose"],record=c3.canonical(row)))
                for name,ddl,entries in (
                    ("public_refs","node TEXT,ref TEXT,PRIMARY KEY(node,ref)",state["publicRefs"]),
                    ("public_routes","source TEXT,target TEXT,PRIMARY KEY(source,target)",state["publicRoutes"]),
                    ("public_relation_refs","source TEXT,target TEXT,kind TEXT,PRIMARY KEY(source,target,kind)",state["publicRelations"]),
                    ("public_attachment_metadata","node TEXT,name TEXT,media_type TEXT,PRIMARY KEY(node,name,media_type)",state["publicMeta"])):
                    if entries:
                        db.execute(text(f"CREATE TABLE IF NOT EXISTS {name} ({ddl})"))
                        for row in entries:db.exec_driver_sql(f"INSERT OR IGNORE INTO {name} VALUES ({','.join('?' for _ in row)})",row)
                if "publicTags" in state:tag_outcome=write_public_tags(db,state["publicTags"])
                cid=str(uuid4())
                p_saved={**p,"status":"committed","preview":None,"grantRevision":None,"origin":"manual","scopeId":None,
                         "remainingCandidates":state["remainingCandidates"]}
                if p["kind"]=="domain":
                    db.execute(text("CREATE TABLE IF NOT EXISTS c4_blueprints(instance TEXT,id TEXT,state TEXT,PRIMARY KEY(instance,id))"))
                    db.execute(text("INSERT OR REPLACE INTO c4_blueprints VALUES (:i,:id,:state)"),dict(i=identity,id=proposal,state=c3.canonical(p_saved)))
                result=dict(changeId=cid,proposalId=proposal,version=p["version"],revision={"提交":cid},focusId=state["focusId"],
                            bodies=list(library_api.bodies(db).values()),createdKnowledge=state["createdKnowledge"],
                            reusedKnowledge=state["reusedKnowledge"],remainingCandidates=state["remainingCandidates"],
                            publicMetadataCount=len(state["publicMeta"]),resources=len(state["publicRefs"]),routes=len(state["publicRoutes"]),publicRelationCount=len(state["publicRelations"]),
                            noteId=state["intake"]["noteId"] if state["intake"] else None,taskId=state.get("taskId"))
                if "publicTags" in state:
                    selected_ids={r["after"]["id"] for r in view["items"] if r["kind"]=="public-node" and r["id"] in view["selected"]}
                    result.update(publicTagCreated=tag_outcome[0],publicTagReused=tag_outcome[1],
                                  bodies=[b for b in result["bodies"] if b["id"] in selected_ids])
                db.execute(text("INSERT INTO c4_commits VALUES (:id,:i,:p,:v,:k,:result)"),
                           dict(id=cid,i=identity,p=proposal,v=user.version,k=user.requestKey,result=c3.canonical(result)))
                # A real formal collection may complete an already confirmed exploration stage.
                # Preserve its completed historical snapshot atomically without planning or mastery writes.
                import e5_progress
                if "publicTags" not in state:e5_progress.record_collections(db,self.home,root,cid)
                self.active(str(root))
            committed=True
            notes.recover(folder,engine)
            self.local(root)[proposal]=p_saved
            if self.checkpoint(root).exists():self.pause_save(root)
            return result
        finally:
            if not committed:
                # Only this attempt's internal newly created files are
                # removed, never a note or another attempt's journal.
                for file in stages:file.unlink(missing_ok=True)

    def routes(self,authorize):
        api=APIRouter(prefix="/api/v2/domain")
        def locking():
            # An explicit helper is unnecessary; use the same locks as C3.
            return None
        def draft(kind,data):
            with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK:
                root=self.active(data.path)
                with self.db(root).begin() as db:
                    db.exec_driver_sql("BEGIN")
                    return self.revise(root,db,data,kind)
        @api.post("/preview",dependencies=[Depends(authorize)])
        def preview(data:DomainRequest):return draft("domain",data)
        @api.post("/material-preview",dependencies=[Depends(authorize)])
        def material(data:MaterialRequest):return draft("material",data)
        @api.post("/public-preview",dependencies=[Depends(authorize)])
        def public_preview(data:PublicRequest):return draft("public",data)
        @api.post("/{proposal}/confirm",dependencies=[Depends(authorize)])
        def confirm(proposal:str,data:c3.Confirm):
            with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK:
                root=self.active(data.path)
                return self.confirm(root,self.db(root),data,proposal)
        def status(proposal,data,phase):
            with notes.lock,c3.LOCK:
                root=self.active(data.path)
                with self.db(root).begin() as db:p=self.saved(root,db,proposal)
                if p["version"]!=data.version or p["status"]=="cancelled":error("version-conflict","候选版本已变",409)
                prior=p.copy()
                p.update(status=phase,expiresAt=0,version=p["version"]+1)
                try:self.pause_save(root)
                except Exception:
                    p.clear();p.update(prior);raise
                # Already-committed domain candidates keep their data, but an
                # explicitly cancelled continuation must stay cancelled.
                if p["kind"]=="domain":
                    with self.db(root).begin() as db:
                        if db.dialect.has_table(db,"c4_blueprints"):
                            previous=db.scalar(text("SELECT 1 FROM c4_blueprints WHERE instance=:i AND id=:id"),dict(i=self.ident(root),id=proposal))
                            if previous:
                                stored={**p,"preview":None,"grantRevision":None}
                                db.execute(text("UPDATE c4_blueprints SET state=:s WHERE instance=:i AND id=:id"),
                                           dict(i=self.ident(root),id=proposal,s=c3.canonical(stored)))
                if getattr(self,"journal_hook",None):self.journal_hook(root,p)
                return dict(proposalId=proposal,version=p["version"],status=phase)
        @api.post("/{proposal}/pause",dependencies=[Depends(authorize)])
        def pause(proposal:str,data:c3.RequestVersion):return status(proposal,data,"paused")
        @api.post("/{proposal}/cancel",dependencies=[Depends(authorize)])
        def cancel(proposal:str,data:c3.RequestVersion):return status(proposal,data,"cancelled")
        @api.get("/proposals")
        def proposals(path:str):
            with notes.lock,c3.LOCK:
                root=self.active(path);plans=self.local(root)
                with self.db(root).begin() as db:
                    if db.dialect.has_table(db,"c4_blueprints"):
                        for key,raw in db.execute(text("SELECT id,state FROM c4_blueprints WHERE instance=:id"),dict(id=self.ident(root))):
                            if key not in plans:plans[key]=json.loads(raw)
                    live=self.c3.state(root,db)[-1]
                result=[]
                for p in reversed(list(plans.values())):
                    if getattr(self,"journal_cleaned",None) and self.journal_cleaned(root,p["proposalId"]):continue
                    summary={k:p[k] for k in ("proposalId","version","status","origin","scopeId","expiresAt","selected")}
                    summary.update(mode=p["draft"].get("mode",p["kind"]),title=p["draft"].get("title") or p["draft"].get("planetName") or "选择性导入",
                                   draft={k:v for k,v in p["draft"].items() if k!="body"},remainingCandidates=p.get("remainingCandidates",[]))
                    visible=p.get("preview") or {}
                    if p["status"]!="preview" or p["expiresAt"]<time() or visible.get("baseRevision")!=live:visible={}
                    result.append({**visible,**summary})
                return dict(proposals=result)
        @api.get("/environment")
        def environment(path:str,planetId:str|None=None):
            with notes.lock:
                root=self.active(path)
                with self.db(root).begin() as db:sky=library_api.bodies(db)
                if planetId is None:return dict(types=env.types())
                if not surf.is_planet(sky.get(planetId),sky):error("planet","行星不存在",404)
                return env.describe(sky[planetId])
        return api

