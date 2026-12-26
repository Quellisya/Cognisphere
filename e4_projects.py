"""E4 explicit projects, source versions, and individually frozen outcome tasks."""
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from threading import RLock
from time import monotonic
from typing import Annotated, Literal
from uuid import uuid4, uuid5, NAMESPACE_URL
import json
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
import c3_changes as c3
import evaluation_protocol as proto
import contributions, echoes, e4_provenance as prov
import guide_api, guide_scopes, library_api as library, notes
import surface_layout as surface
import verification

PROJECTS="e4_projects"
INDEX="e4_project_task_index"
ACTIONS="e4_project_actions"
CREDIT="e4_project_credit"
E3_ATTEMPTS="e3_evaluation_attempts"
LOCK=RLock(); PREVIEWS={}
Key=Annotated[str,Field(min_length=1,max_length=128)]
Label=Annotated[str,Field(min_length=1,max_length=240)]
Classification=Literal["historical","new","uncertain"]
Dimension=Literal["识别","回忆","理解","关联","应用","迁移"]

class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True,str_strip_whitespace=True)
class Path(Strict):
    path:str
    expectedProfileInstanceId:Key|None=None
class Create(Path):
    requestKey:Key
    title:Label
class Revision(Path):
    revision:int=Field(ge=1)
class Mutation(Revision):
    requestKey:Key
class Artifact(Mutation):
    artifact:prov.ArtifactInput
class ReadArtifact(Path):
    locator:prov.Locator
class WithdrawalPreview(Revision):
    withdrawn:bool
class Withdrawal(Mutation):
    withdrawn:bool
    previewToken:Key
class Version(Mutation):
    label:Label
    purpose:Literal["material","outcome","undecided"]
    classification:Classification
    team:bool=False
    personalContribution:str=Field(default="",max_length=4000)
    deltaDescription:str=Field(default="",max_length=4000)
    previousVersionId:Key|None=None
    artifactVersionIds:list[Key]=Field(min_length=1,max_length=64)
class Claim(Mutation):
    versionId:Key
    claim:prov.ClaimInput
class Criterion(Strict):
    dimension:Dimension
    standard:str=Field(min_length=1,max_length=1500)
class Item(Strict):
    knowledgeId:Key|None=None
    candidateTitle:Label|None=None
    planetId:Key|None=None
    kind:Literal["understanding","practice","relation"]
    criterion:Criterion
    classification:Classification
    conclusionKey:str=Field(min_length=1,max_length=160)
    conditions:str=Field(min_length=1,max_length=500)
    claimIds:list[Key]=Field(default_factory=list,max_length=32)
    practiceMode:Literal["personal-work","equivalent-task"]|None=None
    relationId:Key|None=None
    relatedKnowledgeId:Key|None=None
class ItemPreview(Revision):
    versionId:Key
    items:list[Item]=Field(min_length=1,max_length=32)
class ItemConfirm(Mutation):
    previewToken:Key
    selectedIds:list[Key]=Field(min_length=1,max_length=32)
class AttachPreview(Revision):
    knowledgeId:Key
class AttachConfirm(Mutation):
    previewToken:Key

def need(value,code,message):
    if not value:raise HTTPException(code,message)
def now():return datetime.now(timezone.utc).isoformat()
def setup(db):
    db.exec_driver_sql(f"CREATE TABLE IF NOT EXISTS {PROJECTS} (id TEXT PRIMARY KEY,revision INTEGER NOT NULL,snapshot TEXT NOT NULL)")
    db.exec_driver_sql(f"CREATE TABLE IF NOT EXISTS {INDEX} (task TEXT PRIMARY KEY,project_id TEXT NOT NULL,item_id TEXT NOT NULL,UNIQUE(project_id,item_id))")
    db.exec_driver_sql(f"CREATE TABLE IF NOT EXISTS {ACTIONS} (project_id TEXT NOT NULL,action_key TEXT NOT NULL,digest TEXT NOT NULL,result TEXT NOT NULL,PRIMARY KEY(project_id,action_key))")
    db.exec_driver_sql(f"CREATE TABLE IF NOT EXISTS {CREDIT} (unit TEXT PRIMARY KEY,task TEXT NOT NULL,item_id TEXT NOT NULL,receipt_id TEXT NOT NULL)")
def managed(db,uid):
    return surface.has(db,INDEX) and db.scalar(text(f"SELECT 1 FROM {INDEX} WHERE task=:id"),dict(id=uid)) is not None
def project(db,pid,mandatory=True):
    raw=db.scalar(text(f"SELECT snapshot FROM {PROJECTS} WHERE id=:id"),dict(id=pid)) if surface.has(db,PROJECTS) else None
    if mandatory:need(raw is not None,404,"项目不存在")
    return json.loads(raw) if raw else None
def item(p,uid):return next((i for i in p["items"] if i["id"]==uid),None)
def version(p,uid):
    v=next((i for i in p["versions"] if i["id"]==uid),None)
    need(v is not None,404,"项目版本不存在");return v
def bound(db,uid):
    if not managed(db,uid):return None,None
    row=db.execute(text(f"SELECT project_id,item_id FROM {INDEX} WHERE task=:id"),dict(id=uid)).first()
    p=project(db,row[0],False);return p,item(p,row[1]) if p else None
def save(db,old,new):
    new=dict(new,revision=old["revision"]+1)
    count=db.execute(text(f"UPDATE {PROJECTS} SET revision=:revision,snapshot=:raw WHERE id=:id AND revision=:old AND snapshot=:previous"),
        dict(revision=new["revision"],raw=c3.canonical(new),id=old["id"],old=old["revision"],previous=c3.canonical(old))).rowcount
    need(count==1,409,"项目已变化，请重新预览");return new
def submission(data,kind):return c3.digest([kind,data.model_dump(mode="json")])
def replay(db,pid,data,kind):
    row=db.execute(text(f"SELECT digest,result FROM {ACTIONS} WHERE project_id=:id AND action_key=:key"),
                   dict(id=pid,key=data.requestKey)).first() if surface.has(db,ACTIONS) else None
    if row:
        need(row[0]==submission(data,kind),409,"同一操作标识不得修改内容");return json.loads(row[1])
    return None
def result(db,pid,data,kind,value):
    db.execute(text(f"INSERT INTO {ACTIONS} VALUES (:id,:key,:digest,:result)"),
               dict(id=pid,key=data.requestKey,digest=submission(data,kind),result=c3.canonical(value)))
    return value
def binding(db,pid,i):return prov.source_binding(db,pid,i["claimIds"],i["conclusionKey"],i["conditions"])
def fragments(b):return b.get("fragments",[])
def artifact_export(b,personal_scope=''):
    """Exact outbound character coordinates for explicitly selected originals."""
    chosen=[];seen=set()
    for f in fragments(b):
        if f.get("method")!="original" or not f.get("independent"):continue
        k=(f["anchorDigest"],tuple(f.get("rootIds",[])),f.get("stance"))
        if k in seen:continue
        seen.add(k);chosen.append(f)
    rows=[];ranges=[];offset=1
    for f in chosen:
        row=dict(sourceId=f["sourceId"],sourceVersion=f["sourceVersion"],offset=f["offset"],length=f["length"],
                 anchorDigest=f["anchorDigest"],content=f["content"])
        raw=c3.canonical(row);content=c3.canonical(f["content"])
        start=raw.index('"content":')+len('"content":')
        ranges.append(dict(offset=offset+start,length=len(content),rootIds=f.get("rootIds",[]) if f.get("stance")=="support" else []))
        offset+=len(raw)+1;rows.append(row)
    if rows and personal_scope:
        # Owner declaration is context, not an independent root. Its range is
        # deliberately absent from root coverage and it is sent only under
        # explicit personal-work artifact consent.
        rows.append(dict(personalContributionDeclaration=personal_scope))
    body=c3.canonical(rows) if rows else ""
    need(len(body)<=24000,422,"Selected evidence fragments exceed limit")
    return body,ranges
def artifact_body(b,i=None):return artifact_export(b, i.get("personalScope","") if i and i.get("practiceMode")=="personal-work" else "")[0]
def source_key(b):
    return c3.digest([b.get("state"),sorted(b.get("validRootIds",[])),
        [(f.get("sourceId"),f.get("sourceVersion"),f.get("offset"),f.get("length"),f.get("anchorDigest")) for f in fragments(b)]])
def accepted(db,uid,h):
    r=h.get("evaluationReceipt")
    if not isinstance(r,dict) or not isinstance(r.get("usedEvidence"),list) or not surface.has(db,E3_ATTEMPTS):return None
    raw=db.scalar(text(f"SELECT record FROM {E3_ATTEMPTS} WHERE task=:task AND attempt_id=:attempt AND status='accepted'"),
                  dict(task=uid,attempt=r.get("attemptId")))
    if not raw:return None
    v=json.loads(raw)
    if v.get("phase") not in ("grade","appeal") or v.get("receiptId")!=r.get("id") or v.get("resultDigest")!=r.get("resultDigest"):return None
    u=r["usedEvidence"]
    try:
        # Recover the exact accepted structured grade from its authoritative
        # receipt and canonical history. A pasted or edited score/used span is
        # not silently admitted as the earlier actual model result.
        actual=proto.GradeResult(requestBinding=v["binding"],attemptId=r["attemptId"],taskId=uid,
            criterionIndex=h["index"],expectedRevision=v["expectedRevision"],kind=v["phase"],usedEvidence=u,
            score=h["score"],reason=h["reason"],confidence=h["confidence"],
            criticalError=h["critical_error"],sufficient=h["sufficient"])
        if c3.digest(actual.model_dump(mode="json"))!=r["resultDigest"]:return None
        raw=db.scalar(text("SELECT snapshot FROM cognitive_tasks WHERE id=:id"),dict(id=uid))
        criterion_digest=c3.digest(json.loads(raw)["criteria"][h["index"]])
        answer=h["answer"] if v["phase"]=="grade" else c3.canonical(dict(originalAnswer=h["answer"],
                   objection=h["objection"],supplement=h["supplement"]))
        answer_digest=sha256(answer.encode("utf8")).hexdigest()
        if not any(x.get("kind")=="criterion" and x.get("sourceId")==uid+":criterion:0" and x.get("sourceVersion")==criterion_digest for x in u):return None
        if not any(x.get("kind")=="answer" and x.get("sourceVersion")==answer_digest for x in u):return None
    except (KeyError,TypeError,ValueError,IndexError):return None
    return r
def independent(h):
    return (h.get("passed") is True and h.get("mode")=="独立" and h.get("confidence")=="high" and
            h.get("sufficient") is True and h.get("critical_error") is False and type(h.get("score")) is int and h["score"] in (3,4))
def assessment(db,uid,state,i,b):
    good=[];negative=[];stale=[]
    current=set(b.get("supportRootIds",[]))&set(i["frozenRoots"])
    support=bool(current) and b.get("state")=="supported"
    for h in state.get("history",[]):
        r=accepted(db,uid,h)
        if not r:continue
        refs=[x for x in r["usedEvidence"] if x.get("kind")=="artifact"]
        used=set()
        for ref in refs:
            start=ref["offset"];end=start+ref["length"]
            for span in i.get("frozenRootRanges",[]):
                if start<span["offset"]+span["length"] and end>span["offset"]:
                    used.update(span["rootIds"])
        used_live=bool(used&current) and support
        live=not refs or used_live
        if i["kind"]=="practice" and i.get("practiceMode")=="personal-work":live=live and bool(refs) and used_live
        if i["kind"]=="relation":live=live and bool(refs) and used_live
        if independent(h):
            (good if live else stale).append((h,r))
        elif h.get("mode")=="\u72ec\u7acb" and h.get("confidence")=="high" and h.get("sufficient") is True and live:negative.append((h,r))
    if good:return "verified",good[0]
    if stale:return "needs-evidence",stale[0]
    if negative:return "not-met",negative[-1]
    if (i["claimIds"] and b.get("state")!="supported") or (i["kind"] in ("practice","relation") and
       (i["kind"]=="relation" or i.get("practiceMode")=="personal-work") and not support):return "needs-evidence",None
    return "pending",None
def view_item(db,p,i,state=None):
    state=state if state is not None else verification.load(db,i["taskId"],readonly=True)
    b=binding(db,p["id"],i);status,chosen=assessment(db,i["taskId"],state,i,b)
    formal=bool(i.get("knowledgeId") and i["kind"]!="relation" and status=="verified")
    reasons={"verified":"独立核验通过","needs-evidence":"来源失效、证据不足或待独立实践","not-met":"独立核验未达标","pending":"尚无独立核验回执"}
    action={"verified":"none" if formal else ("relation-review" if i["kind"]=="relation" else "attach-knowledge"),
        "needs-evidence":"supplement-evidence","not-met":"retry-assessment","pending":"start-assessment"}[status]
    return dict(i,verification=dict(status=status,historyCount=len(state.get("history",[])),
        receiptId=chosen[1]["id"] if chosen else None,currentEvidenceRoots=b.get("validRootIds",[]),
        reason=reasons[status],nextAction=action,formalEligible=formal,score=chosen[0].get("score") if chosen else None,
        assessmentVersion=len(chosen[0].get("versions",[]))+1 if chosen else None,criterionIndex=0,taskRevision=state.get("revision",0)))
def eligible_history(db,uid,task,state):
    """Shared read projections cannot count an unbound or stale project grade."""
    if not managed(db,uid):return None if task.get("e4Project") else state
    p,i=bound(db,uid)
    if not p or not i or not i.get("knowledgeId") or i["kind"]=="relation" or task.get("body_id")!=i["knowledgeId"]:return None
    status,chosen=assessment(db,uid,state,i,binding(db,p["id"],i))
    return dict(state,history=[chosen[0]] if chosen and status in ("verified","not-met") else [],current=None)
def project_outcome(db,uid):
    p,i=bound(db,uid)
    if not p or not i:return None
    current=view_item(db,p,i)["verification"];b=binding(db,p["id"],i)
    return dict(projectId=p["id"],itemId=i["id"],requiresArtifact=i["kind"]=="relation" or
                (i["kind"]=="practice" and i.get("practiceMode")=="personal-work"),
                artifactAvailable=b.get("state")=="supported" and source_key(b)==i["sourceBinding"] and bool(artifact_body(b,i)),**current)
def personal_task_allowed(db,uid):
    p,i=bound(db,uid);return bool(p and i and i["kind"]=="practice")

def guard_evaluation(db,uid,task,*,include_artifact,action=None):
    if not managed(db,uid):
        need(not task.get("e4Project"),409,"Project task index missing")
        return
    p,i=bound(db,uid)
    need(p and i and task.get("body_id")== (i["knowledgeId"] or i["planetId"]) and task.get("e4Project")==p["id"] and task.get("e4Item")==i["id"] and task.get("criteria")==[i["criterion"]],409,"项目核验绑定已变化")
    if (i["kind"]=="relation" or (i["kind"]=="practice" and i.get("practiceMode")=="personal-work")) and action in ("answer","appeal"):
        need(include_artifact,403,"Personal work requires explicit current artifact evidence or equivalent solo task")
    if include_artifact:
        b=binding(db,p["id"],i);body=artifact_body(b,i)
        need(b.get("state")=="supported" and source_key(b)==i["sourceBinding"] and bool(body) and body==task.get("evidence"),403,"源证据已变化、未授权或不可读")
    return i
def extra_target_galaxies(db,ctx,uid):
    if not managed(db,uid):return set(),True
    p,i=bound(db,uid)
    if not p or not i:return set(),False
    if not i.get("relatedKnowledgeId"):return set(),True
    info=knowledge(db,ctx,i["relatedKnowledgeId"],False)
    return (set(info["galaxyIds"]),True) if info else (set(),False)
def apply_result(db,uid,task,state,action,objection=""):
    p,i=bound(db,uid)
    if not p or not i or not i.get("knowledgeId") or i["kind"]=="relation":return
    current=view_item(db,p,i,state)["verification"]
    if current["status"]!="verified":
        if action=="appeal" and db.scalar(text(f"SELECT 1 FROM {CREDIT} WHERE task=:id"),dict(id=uid)):
            contributions.mastery(db,uid,task,[h for h in state["history"] if accepted(db,uid,h)],state["history"][-1]["at"],objection)
        return
    if i["classification"]!="new":return
    unit=c3.digest([i["canonicalEntity"],i["kind"],i["criterion"]["dimension"]])
    chosen=eligible_history(db,uid,task,state)["history"][0]
    inserted=db.execute(text(f"INSERT OR IGNORE INTO {CREDIT} VALUES (:unit,:task,:item,:receipt)"),
       dict(unit=unit,task=uid,item=i["id"],receipt=current["receiptId"])).rowcount
    if inserted or (action=="appeal" and db.scalar(text(f"SELECT task FROM {CREDIT} WHERE unit=:unit"),dict(unit=unit))==uid):
        contributions.mastery(db,uid,task,[chosen],chosen["at"],objection)
    if inserted:
        ident=echoes.identity("body:"+task["body_id"],**task["criteria"][0])
        state["credited"]=echoes.credit(db,[(ident,chosen["question"],chosen["answer"])],
                           datetime.fromisoformat(chosen["at"]).timestamp(),"\u5b9e\u6d4b",uid)
def knowledge(db,ctx,uid,mandatory=True):
    plots=ctx.setdefault("_e4Plots",{p["knowledgeId"]:p for p in surface.rows(db)}) if "_e4Plots" not in ctx else ctx["_e4Plots"]
    plot=plots.get(uid);found=None
    if plot:
        planet=plot["planetId"];src=surface.resolve(plot["sourceNoteId"],ctx["aliases"])
        if planet in ctx["sky"] and surface.active_body(planet,ctx["sky"]) and src in ctx["records"]:
            meta=library.info(ctx,src);anc=library.ancestors(planet,ctx["sky"])
            gids=set(meta["galaxyIds"])|{g for g in anc if ctx["sky"][g]["kind"]=="星系"}
            if meta["agentReadable"] and meta["shareEligible"] and all(library.policy_for(ctx["policy"],gids).values()):
                found=dict(knowledgeId=uid,title=plot["name"],planetId=planet,galaxyId=next((g for g in anc if ctx["sky"][g]["kind"]=="星系"),None),
                           galaxyIds=sorted(gids),canonicalEntity=src)
    if mandatory:need(found is not None,403,"正式知识不存在、已归档或不可授权")
    return found
def planet(ctx,uid):
    need(uid in ctx["sky"] and surface.is_planet(ctx["sky"][uid],ctx["sky"]) and surface.active_body(uid,ctx["sky"]),403,"星球不存在或已归档")
    gids={g for g in library.ancestors(uid,ctx["sky"]) if ctx["sky"][g]["kind"]=="星系"}
    need(all(library.policy_for(ctx["policy"],gids).values()),403,"领域不可授权")
    return dict(planetId=uid,title=ctx["sky"][uid]["name"])
def options(db,ctx):
    knowledge_rows=[];by_src={}
    for plot in surface.rows(db):
        k=knowledge(db,ctx,plot["knowledgeId"],False)
        if k:
            public={x:k[x] for x in ("knowledgeId","title","planetId","galaxyId")}
            knowledge_rows.append(public);by_src[k["canonicalEntity"]]=public
    relations=[]
    for edge in c3.effective_links(db,ctx["records"],aliases=set(ctx["aliases"])):
        if edge["kind"]=="投影":continue
        a=by_src.get(surface.resolve(edge["node"],ctx["aliases"]));b=by_src.get(surface.resolve(edge["target"],ctx["aliases"]))
        if a and b and a["knowledgeId"]!=b["knowledgeId"]:
            relations.append(dict(relationId=edge["id"],title=f'{a["title"]} · {edge["kind"]} · {b["title"]}',
                                  fromKnowledgeId=a["knowledgeId"],toKnowledgeId=b["knowledgeId"]))
    planets=[]
    for uid in ctx["sky"]:
        if surface.is_planet(ctx["sky"][uid],ctx["sky"]):
            try:planets.append(planet(ctx,uid))
            except HTTPException:pass
    exams=[]
    if surface.has(db,"exams"):
        for uid,raw,revision in db.execute(text("SELECT id,snapshot,revision FROM exams WHERE submitted=1 ORDER BY id")):
            paper=json.loads(raw).get("paper",{});exams.append(dict(examId=uid,title=paper.get("title") or "已提交试卷",revision=revision,submitted=True))
    return dict(knowledgeOptions=knowledge_rows[:10000],planetOptions=planets[:2000],relationOptions=relations[:10000],examOptions=exams[:1000])
def criterion(inp,v):
    s=inp.criterion.standard
    if inp.kind=="practice":
        need(inp.criterion.dimension in ("应用","迁移"),422,"实践核验须使用应用或迁移判据")
        if inp.practiceMode=="personal-work":
            need(bool(v["personalContribution"]),422,"个人实践需要明确个人贡献")
            s+="；核验本人实际产物与独立实现，团队其他模块或仅解释不能证明个人实践。"
        else:s+="；要求独立完成等价实际操作、实现或测试；仅解释概念不得判实践通过。"
    elif inp.kind=="relation":s+="；分别核验关系方向、共同机制、差异和适用边界，不以共同主题或引用代替独立验证。"
    else:
        need(inp.criterion.dimension in ("识别","回忆","理解","关联"),422,"理解与实践须使用不同独立判据")
        s+="；须独立解释，不能仅复述资料或团队署名。"
    return dict(dimension=inp.criterion.dimension,standard=s)
def classify(inp,v,p):
    if v["classification"]=="uncertain" or inp.classification=="uncertain":return "uncertain"
    if v["classification"]=="historical" or inp.classification=="historical":return "historical"
    if v.get("previousVersionId") and v["sourceDigest"]==version(p,v["previousVersionId"])["sourceDigest"]:return "uncertain"
    return "new"

class Service:
    def __init__(self,home,active_workspace,database,activation=None):
        self.home=home;self.active=active_workspace;self.db=database;self.activation=activation or (lambda:None)
    @contextmanager
    def locked(self,data,*,write=False):
        with notes.lock,library.LOCK,guide_api.LOCK,guide_scopes.LOCK,LOCK:
            root=self.active(data.path);identity=guide_api.profile_id(root);epoch=self.activation()
            manifest=json.loads((root/"universe.json").read_text("utf8"))
            if "expectedProfileInstanceId" in data.model_fields_set:need(data.expectedProfileInstanceId==manifest.get("profileInstanceId"),409,"工作区实例已变化")
            with self.db(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE" if write else "BEGIN")
                if write:setup(db)
                yield root,identity,epoch,manifest,db,library.context(self.home,root,db)
                self.active(data.path);need(guide_api.profile_id(root)==identity and self.activation()==epoch,409,"工作区已切换")
    @staticmethod
    def envelope(m,**kw):return dict(workspaceId=m["id"],profileInstanceId=m.get("profileInstanceId"),**kw)
    def view(self,db,ctx,m,p,value=None):
        public=dict(p,artifacts=prov.describe(db,p["id"]),claims=prov.describe_claims(db,p["id"]),items=[view_item(db,p,i) for i in p["items"]])
        return self.envelope(m,project=public,result=value,**options(db,ctx))
    def list(self,data):
        with self.locked(data) as (_r,_i,_e,m,db,ctx):
            rows=db.execute(text(f"SELECT snapshot FROM {PROJECTS} ORDER BY rowid DESC LIMIT 1000")) if surface.has(db,PROJECTS) else ()
            projects=[]
            for raw, in rows:
                p=json.loads(raw);projects.append(dict(id=p["id"],title=p["title"],revision=p["revision"],createdAt=p["createdAt"],versionCount=len(p["versions"]),itemCount=len(p["items"])))
            return self.envelope(m,projects=projects,**options(db,ctx))
    def inspect(self,pid,data):
        with self.locked(data) as (_r,_i,_e,m,db,ctx):return self.view(db,ctx,m,project(db,pid))
    def create(self,data):
        with self.locked(data,write=True) as (_r,identity,_e,m,db,ctx):
            pid=str(uuid5(NAMESPACE_URL,f"cognisphere:e4:{identity}:{data.requestKey}"))
            prior=replay(db,pid,data,"create")
            if prior:return self.view(db,ctx,m,project(db,pid),prior)
            p=dict(id=pid,title=data.title,revision=1,createdAt=now(),versions=[],items=[])
            db.execute(text(f"INSERT INTO {PROJECTS} VALUES (:id,1,:raw)"),dict(id=pid,raw=c3.canonical(p)))
            return self.view(db,ctx,m,p,result(db,pid,data,"create",dict(projectId=pid)))
    def mutate(self,pid,data,kind,fn):
        with self.locked(data,write=True) as (_root,identity,epoch,m,db,ctx):
            old=project(db,pid);prior=replay(db,pid,data,kind)
            if prior is not None:return self.view(db,ctx,m,old,prior)
            need(data.revision==old["revision"],409,"项目版本已变化")
            p=json.loads(c3.canonical(old));value,changed=fn(db,ctx,p,identity,epoch)
            if changed:p=save(db,old,p)
            if kind.startswith("attach:") and value.get("inherited"):
                uid=value["taskId"];raw=db.scalar(text("SELECT snapshot FROM cognitive_tasks WHERE id=:id"),dict(id=uid))
                apply_result(db,uid,json.loads(raw),verification.load(db,uid,readonly=True),"attach")
            if changed and (kind.startswith("withdraw:") or kind.startswith("attach:")):
                import e5_progress
                event_source=("evidence-withdrawn" if value.get("withdrawn") else "evidence-restored") if kind.startswith("withdraw:") else "approved-formal-attachment"
                e5_progress.record_stage_events(db,self.home,_root,data.requestKey,event_source,
                    taskId=value.get("taskId") if kind.startswith("attach:") else None)
            return self.view(db,ctx,m,p,result(db,pid,data,kind,value))
    def artifact(self,pid,data):
        def add(db,ctx,p,*_):
            a=prov.put(db,pid,data.artifact)
            return dict(artifactId=a["artifactId"],artifactVersionId=a["versionId"]),True
        return self.mutate(pid,data,"artifact",add)
    def read(self,pid,vid,data):
        with self.locked(data) as (_r,_i,_e,m,db,ctx):
            project(db,pid);return self.envelope(m,source=prov.resolve(db,pid,vid,data.locator))
    def version(self,pid,data):
        def add(db,ctx,p,*_):
            need(len(p["versions"])<256,409,"项目版本数量达到上限")
            need(len(set(data.artifactVersionIds))==len(data.artifactVersionIds),422,"证据版本重复")
            rows={r["versionId"]:r for r in prov.describe(db,pid)}
            need(all(v in rows and not rows[v]["withdrawn"] for v in data.artifactVersionIds),403,"证据版本无效或已撤回")
            if data.previousVersionId:version(p,data.previousVersionId)
            if p["versions"] and data.classification=="new":
                need(data.previousVersionId and bool(data.deltaDescription),422,"新增须选择历史版本并说明实际新增")
            if data.purpose!="outcome":need(not data.personalContribution and data.classification!="new",422,"资料或未确认用途不能声明新增学习成果")
            actual=data.model_dump(exclude={"path","revision","requestKey","expectedProfileInstanceId"},mode="json")
            def semantic(row):
                ranges=row.get("readRanges",[])
                return c3.digest([row["kind"],[(part.get("part"),part.get("digest")) for part in ranges]]) if ranges else row.get("sourceKey") or row["digest"]
            digest=c3.digest(sorted({semantic(rows[v]) for v in data.artifactVersionIds}))
            d=c3.digest(dict(sourceDigest=digest,purpose=data.purpose,team=data.team,personalContribution=data.personalContribution,
                             classification=data.classification,deltaDescription=data.deltaDescription))
            prior=next((v for v in p["versions"] if v["digest"]==d),None)
            if prior:return dict(versionId=prior["id"],reused=True),False
            uid=str(uuid4());actual=dict(actual,id=uid,versionId=uid,digest=d,sourceDigest=digest,createdAt=now())
            if data.previousVersionId and version(p,data.previousVersionId)["sourceDigest"]==digest and data.classification=="new":actual["classification"]="uncertain"
            p["versions"].append(actual);return dict(versionId=uid,reused=False),True
        return self.mutate(pid,data,"version",add)
    def claim(self,pid,data):
        def add(db,ctx,p,*_):
            v=version(p,data.versionId);need(v["purpose"]=="outcome",409,"只有明确学习成果可提交独立证据")
            need(data.claim.artifactVersionId in v["artifactVersionIds"],403,"证据不属于本项目版本")
            row=prov.claim(db,pid,data.claim);return dict(claimId=row["claimId"],versionId=v["id"]),True
        return self.mutate(pid,data,"claim",add)
    def preview(self,p,identity,epoch,kind,payload):
        current=monotonic()
        for k,v in list(PREVIEWS.items()):
            if current>=v["deadline"]:PREVIEWS.pop(k,None)
        need(len(PREVIEWS)<256,429,"预览数量过多")
        token=str(uuid4());PREVIEWS[token]=dict(projectId=p["id"],revision=p["revision"],identity=identity,epoch=epoch,
                                              kind=kind,payload=payload,deadline=current+600);return token
    def get_preview(self,p,token,identity,epoch,kind):
        r=PREVIEWS.get(token)
        need(r and r["projectId"]==p["id"] and r["revision"]==p["revision"] and r["identity"]==identity and r["epoch"]==epoch and
             r["kind"]==kind and monotonic()<r["deadline"],409,"预览已过期或实际内容已变化")
        return r["payload"]
    def impact(self,db,p,vid,withdrawn):
        before={i["id"]:binding(db,p["id"],i) for i in p["items"]};nested=db.begin_nested()
        try:
            prov.withdraw(db,p["id"],vid,withdrawn);after={i["id"]:binding(db,p["id"],i) for i in p["items"]}
        finally:nested.rollback()
        changed=[k for k,v in before.items() if source_key(v)!=source_key(after[k])]
        retained=sorted({r for k in changed for r in set(before[k].get("validRootIds",[]))&set(after[k].get("validRootIds",[]))})
        return dict(affectedItemIds=changed,retainedRootIds=retained)
    def withdraw_preview(self,pid,vid,data):
        with self.locked(data,write=True) as (_r,identity,epoch,m,db,_ctx):
            p=project(db,pid);need(p["revision"]==data.revision,409,"项目已变化")
            need(any(a["versionId"]==vid for a in prov.describe(db,pid)),404,"证据版本不存在")
            payload=dict(artifactVersionId=vid,withdrawn=data.withdrawn,**self.impact(db,p,vid,data.withdrawn))
            token=self.preview(p,identity,epoch,"withdraw",payload)
            return self.envelope(m,projectId=pid,revision=p["revision"],previewToken=token,**payload)
    def withdraw(self,pid,vid,data):
        def update(db,ctx,p,identity,epoch):
            old=self.get_preview(p,data.previewToken,identity,epoch,"withdraw")
            impact=self.impact(db,p,vid,data.withdrawn);new=dict(artifactVersionId=vid,withdrawn=data.withdrawn,**impact)
            need(old==new,409,"证据影响范围已变化");prov.withdraw(db,pid,vid,data.withdrawn)
            return new,True
        return self.mutate(pid,data,"withdraw:"+vid,update)
    def item_row(self,db,ctx,p,v,inp):
        need(v["purpose"]=="outcome",409,"资料或未确认用途不得进入核验")
        need(bool(inp.knowledgeId)!=bool(inp.candidateTitle),422,"请选择正式知识或待收录候选")
        need(len(inp.claimIds)==len(set(inp.claimIds)),422,"证据声明重复")
        k=knowledge(db,ctx,inp.knowledgeId) if inp.knowledgeId else None
        if k:
            need(inp.planetId is None or inp.planetId==k["planetId"],422,"知识与星球不匹配")
            target=k["planetId"];entity=k["canonicalEntity"];title=k["title"]
        else:
            need(inp.planetId,422,"候选须选择真实目标星球")
            target=planet(ctx,inp.planetId)["planetId"];entity="candidate:"+target+":"+contributions.key(inp.candidateTitle);title=inp.candidateTitle
        if inp.kind=="relation":
            need(k and inp.relatedKnowledgeId and inp.relatedKnowledgeId!=inp.knowledgeId,422,"关系核验需两个正式知识")
            other=knowledge(db,ctx,inp.relatedKnowledgeId)
            if inp.relationId:
                edge=next((r for r in c3.effective_links(db,ctx["records"],aliases=set(ctx["aliases"])) if r["id"]==inp.relationId),None)
                need(edge and edge["kind"]!="投影" and surface.resolve(edge["node"],ctx["aliases"])==entity and
                     surface.resolve(edge["target"],ctx["aliases"])==other["canonicalEntity"],422,"实际关系方向不匹配")
        else:need(not inp.relatedKnowledgeId and not inp.relationId,422,"非关系核验不能绑定航道")
        if inp.kind=="practice":need(inp.practiceMode is not None,422,"请选择个人实践或等价独立任务")
        else:need(inp.practiceMode is None,422,"非实践不能声明个人实践方式")
        all_claims={x["claimId"]:x for x in prov.describe_claims(db,p["id"])}
        need(all(c in all_claims and all_claims[c]["artifactVersionId"] in v["artifactVersionIds"] for c in inp.claimIds),403,"证据声明跨项目或项目版本")
        need(all(all_claims[c]["conclusionKey"]==inp.conclusionKey and all_claims[c]["conditions"]==inp.conditions for c in inp.claimIds),422,"声明不支持相同结论及条件")
        row=inp.model_dump(mode="json")
        row.update(planetId=target,criterion=criterion(inp,v),canonicalEntity=entity,knowledgeTitle=title,
                   classification=classify(inp,v,p),personalScope=v["personalContribution"] if inp.kind=="practice" else "",versionId=v["id"])
        b=binding(db,p["id"],row);body,root_ranges=artifact_export(b,row["personalScope"] if row.get("practiceMode")=="personal-work" else "")
        row["frozenRootRanges"]=root_ranges
        row["sourceBinding"]=source_key(b)
        row["frozenRoots"]=sorted(set(b.get("explicitRootIds",[]))&set(b.get("supportRootIds",[])))
        row["itemKey"]=c3.digest([entity,row["kind"],row["criterion"],inp.conclusionKey,inp.conditions,inp.relatedKnowledgeId,inp.practiceMode,row["frozenRoots"]])
        old=next((i for i in p["items"] if i["itemKey"]==row["itemKey"]),None)
        row.update(selectionId=c3.digest([row["itemKey"],v["id"]]),action="reuse" if old else "create",existingItemId=old["id"] if old else None,
                   status=view_item(db,p,old)["verification"]["status"] if old else ("needs-evidence" if inp.claimIds and b.get("state")!="supported" else "pending"))
        return row,body
    def items_preview(self,pid,data):
        with self.locked(data) as (_r,identity,epoch,m,db,ctx):
            p=project(db,pid);need(p["revision"]==data.revision,409,"项目已变化")
            v=version(p,data.versionId);pairs=[self.item_row(db,ctx,p,v,i) for i in data.items]
            rows=[r for r,_ in pairs];need(len({r["selectionId"] for r in rows})==len(rows),422,"重复核验项")
            payload=dict(versionId=v["id"],inputs=[x.model_dump(mode="json") for x in data.items],rows=rows)
            return self.envelope(m,projectId=pid,revision=p["revision"],previewToken=self.preview(p,identity,epoch,"items",payload),items=rows)
    def freeze_task(self,db,p,row,body):
        tid=str(uuid4());iid=str(uuid4());i={k:v for k,v in row.items() if k not in ("selectionId","action","existingItemId","status")}
        i.update(id=iid,itemId=iid,taskId=tid,versionIds=[row["versionId"]],createdAt=now())
        task=dict(body_id=row["knowledgeId"] or row["planetId"],scope=row["knowledgeTitle"],source="外部成果",
                  difficulty="综合实践任务" if row["kind"]=="practice" else ("核心原理理解" if row["kind"]=="relation" else "普通知识学习"),
                  output=row["conclusionKey"],criteria=[row["criterion"]],evidence=body or "未选择可读原始成果片段；须独立作答",
                  core=False,e4Project=p["id"],e4Item=iid)
        db.exec_driver_sql("CREATE TABLE IF NOT EXISTS cognitive_tasks (id TEXT PRIMARY KEY,snapshot TEXT NOT NULL)")
        db.execute(text("INSERT INTO cognitive_tasks VALUES (:id,:snapshot)"),dict(id=tid,snapshot=c3.canonical(task)))
        db.execute(text(f"INSERT INTO {INDEX} VALUES (:task,:project,:item)"),dict(task=tid,project=p["id"],item=iid))
        p["items"].append(i);return i
    def items_confirm(self,pid,data):
        def confirm(db,ctx,p,identity,epoch):
            preview=self.get_preview(p,data.previewToken,identity,epoch,"items")
            need(len(set(data.selectedIds))==len(data.selectedIds),422,"重复选择")
            v=version(p,preview["versionId"]);pairs=[self.item_row(db,ctx,p,v,Item.model_validate(x)) for x in preview["inputs"]]
            need([r for r,_ in pairs]==preview["rows"],409,"证据、判据或目标范围已变化，请重新预览")
            need(set(data.selectedIds)<={r["selectionId"] for r,_ in pairs},422,"选择超出实际预览")
            made=[];reused=[];changed=False
            for row,body in pairs:
                if row["selectionId"] not in data.selectedIds:continue
                if row["action"]=="reuse":
                    i=item(p,row["existingItemId"]);reused.append(i["id"])
                    if v["id"] not in i["versionIds"]:i["versionIds"].append(v["id"]);changed=True
                else:
                    need(len(p["items"])<512,409,"项目核验项数量已达上限")
                    i=self.freeze_task(db,p,row,body);made.append(i["id"]);changed=True
            return dict(createdItemIds=made,reusedItemIds=reused),changed
        return self.mutate(pid,data,"items-confirm",confirm)
    def attachment(self,db,ctx,p,iid,kid):
        i=item(p,iid);need(i and not i["knowledgeId"] and i.get("candidateTitle"),409,"仅未收录候选可选择正式归属")
        k=knowledge(db,ctx,kid)
        need(k["planetId"]==i["planetId"] and contributions.key(k["title"])==contributions.key(i["candidateTitle"]),409,"正式知识与候选名称或目标范围不匹配")
        raw=db.scalar(text("SELECT snapshot FROM cognitive_tasks WHERE id=:id"),dict(id=i["taskId"]))
        need(raw is not None,409,"实际核验任务不存在")
        state=verification.load(db,i["taskId"],readonly=True)
        return dict(itemId=iid,knowledgeId=kid,canonicalEntity=k["canonicalEntity"],taskSnapshotDigest=c3.digest(json.loads(raw)),
                    taskRevision=state["revision"],status=view_item(db,p,i,state)["verification"]["status"])
    def attach_preview(self,pid,iid,data):
        with self.locked(data) as (_r,identity,epoch,m,db,ctx):
            p=project(db,pid);need(p["revision"]==data.revision,409,"项目已变化")
            extra=self.attachment(db,ctx,p,iid,data.knowledgeId)
            return self.envelope(m,projectId=pid,revision=p["revision"],previewToken=self.preview(p,identity,epoch,"attach",extra),**extra)
    def attach_confirm(self,pid,iid,data):
        def attach(db,ctx,p,identity,epoch):
            prior=self.get_preview(p,data.previewToken,identity,epoch,"attach")
            extra=self.attachment(db,ctx,p,iid,prior["knowledgeId"]);need(extra==prior,409,"候选、核验证据或正式归属已变化")
            i=item(p,iid);old=db.scalar(text("SELECT snapshot FROM cognitive_tasks WHERE id=:id"),dict(id=i["taskId"]));task=json.loads(old)
            task.update(body_id=extra["knowledgeId"],scope=i["candidateTitle"])
            i.update(knowledgeId=extra["knowledgeId"],canonicalEntity=extra["canonicalEntity"],attachedAt=now())
            i["itemKey"]=c3.digest([i["canonicalEntity"],i["kind"],i["criterion"],i["conclusionKey"],i["conditions"],i["relatedKnowledgeId"],i["practiceMode"],i["frozenRoots"]])
            need(db.execute(text("UPDATE cognitive_tasks SET snapshot=:new WHERE id=:id AND snapshot=:old"),
                    dict(new=c3.canonical(task),id=i["taskId"],old=old)).rowcount==1,409,"核验任务已变化")
            return dict(itemId=iid,knowledgeId=extra["knowledgeId"],taskId=i["taskId"],inherited=extra["status"]=="verified"),True
        return self.mutate(pid,data,"attach:"+iid,attach)
    def routes(self,authorize):
        api=APIRouter(prefix="/api/v2/learning/projects",route_class=guide_api.RedactedRoute)
        def read_auth(request,origin,token):authorize(origin=origin or f"{request.url.scheme}://{request.url.netloc}",x_session=token)
        dep=[Depends(authorize)]
        @api.get("")
        def listing(path:str,request:Request,origin:str|None=Header(None),x_session:str=Header()):
            read_auth(request,origin,x_session);return self.list(Path(path=path))
        @api.get("/{pid}")
        def get(pid:str,path:str,request:Request,origin:str|None=Header(None),x_session:str=Header()):
            read_auth(request,origin,x_session);return self.inspect(pid,Path(path=path))
        @api.post("",dependencies=dep)
        def create(data:Create):return self.create(data)
        @api.post("/{pid}/artifacts",dependencies=dep)
        def artifact(pid:str,data:Artifact):return self.artifact(pid,data)
        @api.post("/{pid}/artifacts/{vid}/read",dependencies=dep)
        def read(pid:str,vid:str,data:ReadArtifact):return self.read(pid,vid,data)
        @api.post("/{pid}/artifacts/{vid}/withdraw-preview",dependencies=dep)
        def wp(pid:str,vid:str,data:WithdrawalPreview):return self.withdraw_preview(pid,vid,data)
        @api.post("/{pid}/artifacts/{vid}/withdraw",dependencies=dep)
        def w(pid:str,vid:str,data:Withdrawal):return self.withdraw(pid,vid,data)
        @api.post("/{pid}/versions",dependencies=dep)
        def v(pid:str,data:Version):return self.version(pid,data)
        @api.post("/{pid}/claims",dependencies=dep)
        def c(pid:str,data:Claim):return self.claim(pid,data)
        @api.post("/{pid}/items/preview",dependencies=dep)
        def ip(pid:str,data:ItemPreview):return self.items_preview(pid,data)
        @api.post("/{pid}/items/confirm",dependencies=dep)
        def ic(pid:str,data:ItemConfirm):return self.items_confirm(pid,data)
        @api.post("/{pid}/items/{iid}/attach-preview",dependencies=dep)
        def ap(pid:str,iid:str,data:AttachPreview):return self.attach_preview(pid,iid,data)
        @api.post("/{pid}/items/{iid}/attach-confirm",dependencies=dep)
        def ac(pid:str,iid:str,data:AttachConfirm):return self.attach_confirm(pid,iid,data)
        return api
def router(home,active_workspace,database,authorize,activation=None):
    return Service(home,active_workspace,database,activation).routes(authorize)
