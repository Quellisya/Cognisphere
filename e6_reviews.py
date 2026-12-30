"""E6 scope-bound canonical reviews. Only accepted common #125 receipts update a due cycle."""
import asyncio
import json
import os
from datetime import datetime,timezone,date
from hashlib import sha256
from threading import Event,RLock
from uuid import uuid4
from fastapi import APIRouter,Depends,Header,HTTPException,Request as HttpRequest
from pydantic import BaseModel,ConfigDict,Field,field_validator
from typing import Literal
from sqlalchemy import text
import c3_changes as c3
import e3_evaluation as e3
import e6_review_policy as policy
import echoes
import e1_schedule
import evaluation_protocol as proto
import evaluation_provider as native
import cli_evaluation_provider as cli
import guide_api,guide_scopes
import library_api as library
import surface_layout as surface
import contributions
import verification

ATTEMPTS="e6_review_attempts"
SETTINGS="e6_review_policy"
ACTIONS="e6_review_actions"
SELF="e6_initial_self"
LOCK=RLock()
PROCESS=str(uuid4())
ACTIVE={}
Key=e3.Key


# Keep the review predicate stable while sharing its grading rule with initial verification.
explanation_evidence_conflict = verification.explanation_evidence_conflict

class Scoped(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    path:str
    expectedProfileInstanceId:Key|None=None

class Version(Scoped):
    revision:int=Field(ge=0)
    requestKey:Key

class Cycle(Version):
    cycle:Key

class Prediction(Cycle):
    independent:bool

class ExamSource(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    examId:Key
    examRevision:int=Field(ge=0)
    itemIndex:int=Field(ge=0,le=49)
    sourceDigest:proto.Digest
    contextNoteIds:list[Key]|None=Field(default=None,max_length=128)
    independent:Literal[True]
    @field_validator("independent",mode="before")
    @classmethod
    def true_only(cls,v):
        if v is not True:raise ValueError("明确声明独立作答")
        return v

class Turn(Cycle):
    action: str="review"
    answer:str=Field(default="",max_length=16000)
    mode:proto.AnswerMode="独立"
    early:bool=False
    goalId:Key|None=None
    scopeId:Key|None=None
    grantId:Key|None=None
    grantVersion:int|None=Field(default=None,ge=1)
    cli:e3.CliTurn|None=None
    examSource:ExamSource|None=None
    timeoutSeconds:int=Field(default=20,ge=1,le=120)

class Cancel(Scoped):
    requestKey:Key

class Policy(Version):
    scopeId:Key="universe"
    intent:str="长期"
    frequency:str="活跃"
    budgetMinutes:int|None=Field(default=None,ge=0,le=1440)

class Batch(Scoped):
    scopeId:Key="universe"
    goalId:Key|None=None
    budgetMinutes:int|None=Field(default=None,ge=0,le=1440)
    mode:str="scheduled"

class InitialSelf(Version):
    taskId:Key
    criterionIndex:int=Field(ge=0)
    independent:bool

def now():return datetime.now(timezone.utc)
def need(condition,status,detail):e3.need(condition,status,detail)
def schema(db):
    db.execute(text(f"CREATE TABLE IF NOT EXISTS {ATTEMPTS} (unit TEXT NOT NULL, request_key TEXT NOT NULL, attempt_id TEXT UNIQUE NOT NULL, record TEXT NOT NULL, owner TEXT NOT NULL,status TEXT NOT NULL, PRIMARY KEY(unit,request_key))"))
    db.execute(text(f"CREATE TABLE IF NOT EXISTS {SETTINGS} (id INTEGER PRIMARY KEY,record TEXT NOT NULL)"))
    db.execute(text(f"CREATE TABLE IF NOT EXISTS {ACTIONS} (request_key TEXT PRIMARY KEY,submission TEXT NOT NULL,result TEXT NOT NULL)"))
    db.execute(text(f"CREATE TABLE IF NOT EXISTS {SELF} (task TEXT,criterion INTEGER,record TEXT NOT NULL,PRIMARY KEY(task,criterion))"))
    echoes.units(db)

def read_settings(db):
    raw=db.scalar(text(f"SELECT record FROM {SETTINGS} WHERE id=1")) if surface.has(db,SETTINGS) else None
    return json.loads(raw) if raw else dict(revision=0,budgetMinutes=12,scopes={})

def get(db,uid,key):
    raw=db.scalar(text(f"SELECT record FROM {ATTEMPTS} WHERE unit=:u AND request_key=:k"),dict(u=uid,k=key)) if surface.has(db,ATTEMPTS) else None
    return json.loads(raw) if raw else None

def put(db,uid,key,record,**fields):
    changed=dict(record,**fields)
    row=db.execute(text(f"UPDATE {ATTEMPTS} SET record=:new,status=:status WHERE unit=:u AND request_key=:k AND record=:old"),
                   dict(new=c3.canonical(changed),status=changed["status"],u=uid,k=key,old=c3.canonical(record)))
    need(row.rowcount==1,409,"复习回执已变化")
    return changed

def replay_action(db,data,kind):
    if not surface.has(db,ACTIONS):return None
    row=db.execute(text(f"SELECT submission,result FROM {ACTIONS} WHERE request_key=:k"),dict(k=data.requestKey)).first()
    if row:
        need(row[0]==c3.digest([kind,data.model_dump(mode="json")]),409,"同一操作标识不得改变内容")
        return json.loads(row[1])
    return None

def save_action(db,data,kind,result):
    db.execute(text(f"INSERT INTO {ACTIONS} VALUES (:k,:s,:r)"),dict(k=data.requestKey,s=c3.digest([kind,data.model_dump(mode="json")]),r=c3.canonical(result)))
    return result

def active_unit(db,uid,turn=None):
    unit=echoes.units(db,readonly=True).get(uid)
    need(unit is not None,404,"实际复习单元不存在或证据已失效")
    if turn:need(unit["cycle"]==turn.cycle and unit["revision"]==turn.revision,409,"实际复习周期或回合已经变化")
    return unit

def snapshot(unit):
    return c3.digest({k:unit[k] for k in ("id","cycle","revision","scopeBodyIds","sourceBinding","question","dimension","standard","relationId")})

def scope_target(db,ctx,unit):
    gids=set();nids=set();eligible=True
    for body in unit["scopeBodyIds"] or [""]:
        target=e3._scope_target(db,ctx,dict(body_id=body))
        eligible=eligible and target["eligible"];gids.update(target["galaxyIds"]);nids.update(target["noteIds"])
    if unit.get("relationId"):
        edge=next((e for e in c3.effective_links(db,ctx["records"],aliases=set(ctx["aliases"])) if e["id"]==unit["relationId"] and e["kind"]!="投影"),None)
        eligible=eligible and bool(edge)
    return dict(galaxyIds=sorted(gids) if eligible else [],noteIds=sorted(nids) if eligible else [],eligible=bool(eligible),
        reason=None if eligible else "复习依据、正式关系或所属领域已失效/禁止外发")

def domains(db,ctx,unit):
    plots={p["knowledgeId"]:p for p in surface.rows(db)}
    primary=plots.get(unit.get("knowledgeId"));planet=primary["planetId"] if primary else None
    galaxies=sorted(g for g in library.ancestors(planet,ctx["sky"]) if ctx["sky"][g]["kind"]=="星系") if planet else []
    return planet,galaxies

def projection_domains(db,ctx,unit):
    plots={p["knowledgeId"]:p for p in surface.rows(db)}
    members=[plots[k] for k in unit.get("scopeBodyIds",[]) if k in plots]
    planets={p["planetId"] for p in members}
    sources={surface.resolve(p["sourceNoteId"],ctx["aliases"]) for p in members}
    for e in c3.link_rows(db).values():
        if e["kind"]=="投影" and surface.resolve(e["node"],ctx["aliases"]) in sources and surface.active_body(e["target"],ctx["sky"]):
            planets.add(e["target"])
    galaxies={g for p in planets for g in library.ancestors(p,ctx["sky"]) if ctx["sky"][g]["kind"]=="星系"}
    return sorted(planets),sorted(galaxies)

def domain_id(db,ctx,unit,galaxies):
    if unit.get("relationId"):
        actual=scope_target(db,ctx,unit)["galaxyIds"]
        if actual:return "relation:"+"|".join(actual)
    return galaxies[0] if galaxies else "local:"+unit["scope"]

def current_policy(settings,planet,galaxies):
    out=dict(intent="长期",frequency="活跃")
    for k in ["universe",*galaxies,planet]:
        if k and k in settings["scopes"]:out.update(settings["scopes"][k])
    return out

def public_unit(db,ctx,unit,settings,at,gs=None):
    planet,galaxies=domains(db,ctx,unit);cfg=current_policy(settings,planet,galaxies)
    risk=policy.risk_projection(unit["passed"],unit.get("success_stage",0),unit["due"],at,unit["history"],1 if unit["core"] else None)
    state=risk["memory"]["state"];actual=state if state in ("declined","relearn") else "due" if risk["due"] else "stable"
    history=[{k:v for k,v in h.items() if k not in ("verifiedReceipt",)} for h in unit["history"]]
    if surface.has(db,ATTEMPTS):
        for raw, in db.execute(text(f"SELECT record FROM {ATTEMPTS} WHERE unit=:u AND status='accepted' ORDER BY rowid"),dict(u=unit["id"])):
            row=json.loads(raw);event=row.get("event")
            if event and not event.get("consumesCycle"):history.append(event)
    history.sort(key=lambda x:x.get("at",""))
    due=unit["due"].isoformat()
    all_planets,all_galaxies=projection_domains(db,ctx,unit)
    goal_ids=[g["id"] for g in (gs or {}).values() if e1_schedule.active(g) and unit.get("knowledgeId") in g.get("knowledgeIds",[])]
    return dict({k:unit[k] for k in ("id","cycle","revision","knowledgeId","taskId","criterionIndex","relationId","scopeBodyIds","scope","question","standard","dimension","stage","minutes","prediction","variant","legacyProof","proofReceiptId","hasModernProof")},
                unitId=unit["id"],due=due,dueAt=due,isDue=unit["due"]<=at,risk=risk["risk"],riskDetail=risk,priority=risk["priority"],
                actualState=actual,planetId=planet,planetIds=all_planets,galaxyIds=all_galaxies or galaxies,domainId=domain_id(db,ctx,unit,galaxies),
                reviewPaused=cfg["frequency"]=="暂停" or cfg["intent"]=="仅收录",reviewIntent=cfg["intent"],frequency=cfg["frequency"],
                activeGoalIds=goal_ids,scopeTarget=scope_target(db,ctx,unit),history=history)

def occupied(db,plan,gs,today,exclude_cycles,records=None,finished=None):
    """Actual E1 reservations and today's E6 attempts, counted once by cycle."""
    from collections import defaultdict
    day=today.isoformat();used=0;goal_used=defaultdict(int);spent=set();domains_used=set()
    if records is None or finished is None:records,finished=e1_schedule.review_records(db)
    live_cycles={r["cycle"] for r in records.values()}
    finished_today=set()
    if finished and surface.has(db,"echo_history"):
        for cycle,raw in db.execute(text("SELECT cycle,evidence FROM echo_history")):
            if cycle not in finished:continue
            event=json.loads(raw)
            recorded_day=event.get("local_day")
            if not recorded_day and event.get("at"):
                try:recorded_day=datetime.fromisoformat(event["at"]).astimezone().date().isoformat()
                except (TypeError,ValueError):continue
            if recorded_day==day:finished_today.add(cycle)
    if surface.has(db,ATTEMPTS):
        for raw,owner,status in db.execute(text(f"SELECT record,owner,status FROM {ATTEMPTS} WHERE status IN ('active','accepted')")):
            r=json.loads(raw)
            if status=="active" and (owner!=PROCESS or r.get("attemptId") not in ACTIVE):continue
            if r.get("localDay")!=day:continue
            m=r.get("minutes",0);used+=m;g=r.get("goalId")
            if g:goal_used[g]+=m
            if m and r.get("cycle"):spent.add(r["cycle"])
            evt=r.get("event",{})
            if m and evt.get("domainId"):domains_used.add(evt["domainId"])
    reserved=set()
    for row in plan["tasks"]:
        if row.get("day")!=day or not e1_schedule.active(gs.get(row.get("goal"))):continue
        cycle=row.get("reviewCycle")
        if row.get("kind")=="review":
            # Paused, withdrawn, expired and duplicate unexecuted reservations
            # must not consume review budget. A true same-day completion or
            # actual E6 attempt is kept once even if its policy later changes.
            if cycle in spent or cycle in exclude_cycles or cycle in reserved or cycle not in live_cycles|finished_today:continue
            reserved.add(cycle)
        minutes=row.get("minutes",0);used+=minutes;goal_used[row["goal"]]+=minutes
    return used,goal_used,domains_used

def actual_trust(units):
    rows=[]
    for unit in units.values():
        rows.extend(h for h in unit["history"] if h.get("verifiedReceipt") is True)
    return policy.trust_stats(rows)

def revival(db,ctx,unit,receipt):
    if unit.get("relationId"):return dict(eventId=receipt,directKnowledgeIds=[],projectionPlanetIds=[],neighborKnowledgeIds=[],relationId=unit["relationId"])
    kid=unit.get("knowledgeId")
    if not kid:return dict(eventId=receipt,directKnowledgeIds=[],projectionPlanetIds=[],neighborKnowledgeIds=[],relationId=None)
    plots={p["knowledgeId"]:p for p in surface.rows(db)};p=plots.get(kid)
    if not p:return dict(eventId=receipt,directKnowledgeIds=[],projectionPlanetIds=[],neighborKnowledgeIds=[],relationId=None)
    nid=surface.resolve(p["sourceNoteId"],ctx["aliases"]);by_note=surface.primary_index(list(plots.values()),ctx["aliases"]);neighbors=set();projections={p["planetId"]}
    for edge in c3.effective_links(db,ctx["records"],aliases=set(ctx["aliases"])):
        if edge["kind"]=="投影":
            if edge["node"]==nid and surface.active_body(edge["target"],ctx["sky"]):projections.add(edge["target"])
            continue
        other=edge["target"] if edge["node"]==nid else edge["node"] if edge["target"]==nid else None
        q=by_note.get(other)
        if q and q["knowledgeId"]!=kid and surface.active_body(q["planetId"],ctx["sky"]):neighbors.add(q["knowledgeId"])
    return dict(eventId=receipt,directKnowledgeIds=[kid],projectionPlanetIds=sorted(projections),neighborKnowledgeIds=sorted(neighbors),relationId=None)

def exam_source(db,ctx,unit,data):
    if not data.examSource:return None
    import e6_exam_bridge
    args=data.examSource
    row=e6_exam_bridge.source(db,args.examId,args.examRevision,args.itemIndex,unit["id"],data.cycle,data.revision,now(),
        ctx=ctx,expectedDigest=args.sourceDigest)
    need(row["sourceDigest"]==args.sourceDigest and row["unitId"]==unit["id"] and row["cycle"]==unit["cycle"],409,"实际考试依据已变化")
    if data.cli:
        ids=row["scopeTarget"]["noteIds"]
        need(args.contextNoteIds is not None and sorted(args.contextNoteIds)==ids,403,"Exact exam context consent required")
    else:
        need(args.contextNoteIds is None,422,"CLI context only")
    return row

def exam_answer(data,source):
    if source is None:return data.answer
    value=c3.canonical(dict(originalExamQuestion=source["question"],originalExamAnswer=source["answer"],ownerIndependentDeclaration=True))
    need(len(value)<=16000,422,"真实独立考试作答超出本次核验长度，请改为普通独立复习")
    return value

def with_exam_scope(target,source,is_cli):
    if source is None:return target
    return dict(target,galaxyIds=sorted(set(target["galaxyIds"])|set(source["scopeTarget"]["galaxyIds"])),
        noteIds=target["noteIds"] if is_cli else sorted(set(target["noteIds"])|set(source["scopeTarget"]["noteIds"])))

def sources(uid,attempt,unit,data,exam=None):
    criterion=dict(dimension=unit["dimension"],standard=unit["standard"]);refs=[];records=[]
    def add(kind,sid,content):
        digest=sha256(content.encode("utf8")).hexdigest()
        refs.append(proto.EvidenceRef(kind=kind,sourceId=sid,sourceVersion=digest,offset=0,length=len(content)))
        records.append(native.Source(kind,sid,digest,content));return sid,digest
    _,cd=add("criterion",uid+":criterion:0",c3.canonical(criterion))
    qid,qd=add("question",attempt+":question",unit["question"])
    aid,ad=add("answer",attempt+":answer",exam_answer(data,exam))
    return records,dict(criterionDigest=cd,questionId=qid,questionDigest=qd,answerId=aid,answerDigest=ad,answerMode=data.mode,evidence=refs)

class Service(e3.Service):
    def envelope(self,m,uid=None,**fields):
        return dict(workspaceId=m["id"],profileInstanceId=m.get("profileInstanceId"),**({"unitId":uid} if uid else {}),**fields)

    def view(self,path,scope_id="universe",goal_id=None):
        with self.locked(path) as (root,identity,m,profile,epoch,db):
            # No persistent cache. These existence checks and every subsequent
            # SQL read use the transaction opened by locked(), even in WAL mode.
            import e1_goals
            def populated(table):
                return surface.has(db,table) and db.scalar(text(f"SELECT 1 FROM {table} LIMIT 1")) is not None
            has_tasks=populated("cognitive_tasks") or populated("verification")
            has_goals=populated("long_goals") or populated(e1_goals.RECORDS)
            if not has_tasks and not has_goals:
                # No authoritative task or goal could have a source dependency.
                # This is a real empty local queue, NOT global note validation.
                need(surface.has(db,"workspaces") and db.scalar(text("SELECT id FROM workspaces"))==m["id"],409,"工作区数据库身份不一致")
                folder=root/"knowledge"
                need(folder.resolve()==root.resolve()/"knowledge",409,"笔记目录无效")
                library.load_policy(self.home,root)
                ctx=dict(sky=library.bodies(db))
                result=self._view_all(db,root,ctx,m,profile,scope_id,goal_id,known_goals={},known_units={})
                return dict(result,noteAuthority="not-needed-for-empty-queue")
            if os.environ.get("COGNISPHERE_F2_CANDIDATE")!="1":
                ctx=library.context(self.home,root,db)
                return self._view_all(db,root,ctx,m,profile,scope_id,goal_id)
            # A real task/goal must still perform the full duplicate-ID, policy,
            # active source and E4 anchor checks. Reuse only these request-local
            # original records; never a partial ID index or summary projections.
            ctx=library.context(self.home,root,db,guard_review=os.name=="nt")
            def effective():
                yield from c3.effective_links(db,ctx["records"],aliases=set(ctx["aliases"]))
            if echoes._root(db)==root:
                units=echoes.units(db,readonly=True,compact_records=ctx["records"],compact_links=effective())
            else:
                units=echoes.units(db,readonly=True)
            return self._view_all(db,root,ctx,m,profile,scope_id,goal_id,known_goals=None if has_goals else {},known_units=units)

    def _view_all(self,db,root,ctx,m,profile,scope_id="universe",goal_id=None,*,known_goals=None,known_units=None):
        at=now();settings=read_settings(db);gs=e1_schedule.goals(db,root) if known_goals is None else known_goals
        need(scope_id=="universe" or scope_id in ctx["sky"] and surface.active_body(scope_id,ctx["sky"]),404,"复习范围已不存在")
        need(goal_id is None or goal_id in gs,404,"学习目标已不存在")
        units=echoes.units(db,readonly=True) if known_units is None else known_units
        rows=[public_unit(db,ctx,u,settings,at,gs) for u in units.values()]
        if scope_id!="universe":rows=[r for r in rows if scope_id in [*r["planetIds"],*r["galaxyIds"]]]
        if goal_id:rows=[r for r in rows if r["knowledgeId"] in gs[goal_id]["knowledgeIds"]]
        rows.sort(key=lambda x:(not x["isDue"],-x["priority"],x["due"],x["id"]))
        regions=[dict(id=k,title=v["name"],kind="星系" if v["kind"]=="星系" else "行星") for k,v in ctx["sky"].items()
                 if (v["kind"]=="星系" or surface.is_planet(v,ctx["sky"])) and surface.active_body(k,ctx["sky"])]
        pending=[]
        if surface.has(db,SELF):
            for raw, in db.execute(text(f"SELECT record FROM {SELF} ORDER BY rowid")):
                item=json.loads(raw)
                try:task,state=e3._task_state(db,item["taskId"]);current=any(h.get("index")==item["criterionIndex"] and h.get("passed") is True for h in state["history"])
                except HTTPException:current=False
                pending.append(dict(item,currentlyVerified=current))
        return self.envelope(m,scopeId=scope_id,goalId=goal_id,asOf=at.isoformat(),units=rows,due=[r for r in rows if r["isDue"]],future=[r for r in rows if not r["isDue"]],
                 goals=list(gs.values()),regions=regions,policy=settings,trust=actual_trust(units),initialSelfAssessments=pending,
                 intervals=list(policy.INTERVALS),provider=dict(mode=profile["mode"],model=guide_api.active_model(profile),nativeTools=profile["nativeTools"],directEnabled=guide_api.direct_enabled(profile)),cliProviders=self.cli_providers())

    def inspect(self,path,uid):
        with self.locked(path) as (root,identity,m,profile,epoch,db):
            unit=active_unit(db,uid);ctx=library.context(self.home,root,db)
            return self.envelope(m,uid,unit=public_unit(db,ctx,unit,read_settings(db),now(),e1_schedule.goals(db,root)),
                provider=dict(mode=profile["mode"],model=guide_api.active_model(profile),nativeTools=profile["nativeTools"],directEnabled=guide_api.direct_enabled(profile)),cliProviders=self.cli_providers())

    def prediction(self,uid,data):
        with self.locked(data.path,write=True) as (root,identity,m,profile,epoch,db):
            self.profile_guard(m,data);old=replay_action(db,data,"prediction:"+uid)
            if old:return old
            unit=active_unit(db,uid,data);need(unit["due"]<=now() and not unit["prediction"],409,"实际到期自评已保存或周期未到")
            schema(db);prediction=dict(independent=data.independent,sampled=True,trusted=False,variant=unit["variant"]["kind"],
                         provisional=dict(state="pending-independent",reason="自评采纳比例未配置，保留核验后的正式分和已有建设",formalScoreChanged=False,rewardEligible=False),at=now().isoformat())
            db.execute(text("INSERT INTO predictions VALUES (:c,:p)"),dict(c=unit["cycle"],p=c3.canonical(prediction)))
            unit=active_unit(db,uid);ctx=library.context(self.home,root,db)
            return save_action(db,data,"prediction:"+uid,self.envelope(m,uid,unit=public_unit(db,ctx,unit,read_settings(db),now()),prediction=prediction))

    def read_initial_self(self,path,task_id,index):
        with self.locked(path) as (root,identity,m,profile,epoch,db):
            task,state=e3._task_state(db,task_id)
            need(0<=index<len(task["criteria"]),404,"实际核验项不存在")
            raw=db.scalar(text(f"SELECT record FROM {SELF} WHERE task=:t AND criterion=:c"),dict(t=task_id,c=index)) if surface.has(db,SELF) else None
            return self.envelope(m,assessment=json.loads(raw) if raw else None,revision=state["revision"],
                currentlyVerified=any(h.get("index")==index and h.get("passed") is True for h in state["history"]))

    def first_self(self,data):
        with self.locked(data.path,write=True) as (root,identity,m,profile,epoch,db):
            self.profile_guard(m,data);old=replay_action(db,data,"initial-self")
            if old:return old
            task,state=e3._task_state(db,data.taskId)
            need(state["revision"]==data.revision and data.criterionIndex<len(task["criteria"]),409,"任务或评分项已变化")
            need(not any(h.get("index")==data.criterionIndex and h.get("passed") is True for h in state["history"]),409,"已有独立核验请使用真实复习单元")
            ctx=library.context(self.home,root,db);need(e3._scope_target(db,ctx,task,data.taskId)["eligible"],403,"任务目标已失效")
            schema(db);row=dict(taskId=data.taskId,criterionIndex=data.criterionIndex,criterion=task["criteria"][data.criterionIndex],
                independent=data.independent,state="pending-independent",at=now().isoformat(),formalScoreChanged=False,rewardEligible=False)
            need(db.execute(text(f"INSERT OR IGNORE INTO {SELF} VALUES (:t,:c,:r)"),dict(t=data.taskId,c=data.criterionIndex,r=c3.canonical(row))).rowcount==1,409,"首次自评已保存")
            return save_action(db,data,"initial-self",self.envelope(m,assessment=row))

    def set_policy(self,data):
        need(data.intent in ("仅收录","了解","短期","长期","核心") and data.frequency in ("活跃","低频","暂停"),422,"无效复习意图或频率")
        with self.locked(data.path,write=True) as (root,identity,m,profile,epoch,db):
            self.profile_guard(m,data);old=replay_action(db,data,"policy")
            if old:return old
            settings=read_settings(db);need(data.revision==settings["revision"],409,"复习政策已经变化")
            ctx=library.context(self.home,root,db);need(data.scopeId=="universe" or data.scopeId in ctx["sky"] and surface.active_body(data.scopeId,ctx["sky"]),404,"真实复习领域已失效")
            schema(db);settings["revision"]+=1;settings["scopes"][data.scopeId]=dict(intent=data.intent,frequency=data.frequency)
            if data.budgetMinutes is not None:settings["budgetMinutes"]=data.budgetMinutes
            db.execute(text(f"INSERT INTO {SETTINGS} VALUES (1,:r) ON CONFLICT(id) DO UPDATE SET record=:r"),dict(r=c3.canonical(settings)))
            return save_action(db,data,"policy",self.envelope(m,policy=settings))

    def batch(self,data):
        need(data.mode in ("scheduled","sample","exam-prep"),422,"无效复习模式")
        with self.locked(data.path) as (root,identity,m,profile,epoch,db):
            self.profile_guard(m,data);ctx=library.context(self.home,root,db);view=self._view_all(db,root,ctx,m,profile,data.scopeId,data.goalId)
            at=now();p=read_settings(db);gs=e1_schedule.goals(db,root)
            _,_,plan,_,records,finished=e1_schedule.current(db,root)
            cap=min(p["budgetMinutes"],plan["budget"],data.budgetMinutes if data.budgetMinutes is not None else 1440)
            today=at.astimezone().date()
            rows=view["units"] if data.mode=="exam-prep" else view["due"]
            used,goal_used,already=occupied(db,plan,gs,today,{r["cycle"] for r in rows},records,finished)
            if today.weekday() in plan["rest"]:cap=0
            if data.goalId:
                g=gs[data.goalId]
                goal_remaining=max(0,(g.get("dayBudgetMinutes") or 0)-goal_used.get(data.goalId,0)) if e1_schedule.active(g) and today.weekday() not in g.get("restDays",[]) and today.isoformat()<=str(g["deadline"]) else 0
            else:goal_remaining=1440
            remaining=min(max(0,cap-used),goal_remaining);available=remaining
            candidates=[];uncovered=[];low=set(already)
            for r in rows:
                if r["reviewPaused"] or not r["scopeTarget"]["eligible"]:
                    uncovered.append(dict(r,reason="paused-or-unavailable"));continue
                domain=r["domainId"]
                if r["frequency"]=="低频" or r["reviewIntent"]=="了解":
                    if domain in low:uncovered.append(dict(r,reason="low-frequency-limit"));continue
                    low.add(domain)
                candidates.append(r)
            if data.mode=="sample":
                pools={}
                for candidate in candidates:pools.setdefault(candidate["domainId"],[]).append(candidate)
                candidates=[]
                while pools:
                    for key in list(pools):
                        candidates.append(pools[key].pop(0))
                        if not pools[key]:pools.pop(key)
            selected=[]
            for r in candidates:
                if r["minutes"]>remaining:uncovered.append(dict(r,reason="daily-budget-exhausted"));continue
                selected.append(dict(r,goalId=data.goalId,early=data.mode=="exam-prep"));remaining-=r["minutes"]
            return self.envelope(m,scopeId=data.scopeId,goalId=data.goalId,mode=data.mode,selected=selected,uncovered=uncovered,
                plannedMinutes=available-remaining,remainingMinutes=remaining,availableBudgetMinutes=available,
                previewOnly=True,policyVersion=policy.VERSION)
    def _budget(self,db,root,unit,data):
        settings=read_settings(db);at=now();today=at.astimezone().date()
        _,_,plan,gs,records,finished=e1_schedule.current(db,root)
        need(today.weekday() not in plan["rest"],409,"今日工作区已设休息日")
        ctx=library.context(self.home,root,db);planet,gals=domains(db,ctx,unit);cfg=current_policy(settings,planet,gals)
        need(cfg["frequency"]!="暂停" and cfg["intent"]!="仅收录",409,"当前领域已暂停或仅收录，请明确调整复习政策")
        cap=min(settings["budgetMinutes"],plan["budget"])
        used,goal_used,already=occupied(db,plan,gs,today,{unit["cycle"]},records,finished)
        domain=domain_id(db,ctx,unit,gals)
        if cfg["frequency"]=="低频" or cfg["intent"]=="了解":need(domain not in already,409,"该领域今日低频复习已安排")
        if data.goalId:
            g=gs.get(data.goalId)
            need(e1_schedule.active(g) and unit["knowledgeId"] in g["knowledgeIds"] and today.weekday() not in g.get("restDays",[]) and today.isoformat()<=str(g["deadline"]),409,"指定目标不活跃、范围不符或今日休息")
            goal_cap=g.get("dayBudgetMinutes") or 0
            need(goal_used.get(data.goalId,0)+unit["minutes"]<=goal_cap,429,"活跃目标今日预算已用完")
        need(used+unit["minutes"]<=cap,429,"今日复习预算已用完；请调整明确预算或改日")

    def _response(self,m,uid,record,unit,ctx,db,replayed=False):
        return self.envelope(m,uid,event=record["event"],unit=public_unit(db,ctx,unit,read_settings(db),now()) if unit else None,
               attemptId=record["attemptId"],receiptId=record["receiptId"],usage=record.get("usage"),
               authorization=record.get("authorization"),replayed=replayed)

    def _prepare(self,uid,data,signal):
        need(data.action in ("review","skip"),422,"此操作不支持")
        need((data.action=="skip" and not data.answer and data.cli is None and data.scopeId is None and data.grantId is None and data.grantVersion is None and data.examSource is None)
             or (data.action=="review" and (bool(data.answer.strip())!=bool(data.examSource)) and (not data.examSource or data.mode=="独立")),422,"提交真实作答、确切独立考试证据或明确跳过")
        with self.locked(data.path,write=True) as (root,identity,m,profile,epoch,db):
            self.profile_guard(m,data)
            # Preserve pre-bridge native idempotency hashes. An explicit [] is still consent.
            payload=data.model_dump(mode="json")
            if data.examSource and data.examSource.contextNoteIds is None:
                payload["examSource"].pop("contextNoteIds",None)
            submission=c3.digest(payload);old=get(db,uid,data.requestKey)
            if old:
                need(old["profile"]==identity and old["submission"]==submission,409,"同一复习请求不得改变内容")
                if old["status"]=="accepted":
                    need(not (data.cli and data.examSource),409,"Exam review already settled")
                    ctx=library.context(self.home,root,db)
                    return self._response(m,uid,old,echoes.units(db,readonly=True).get(uid),ctx,db,True),None
                if old["status"]=="failed":raise HTTPException(409,dict(code="review-attempt-failed",message="本次复习评分未提交，原作答已保留。"))
                raise HTTPException(409,"该请求已运行或结束，请重新查看")
            unit=active_unit(db,uid,data);at=now()
            need(data.early or unit["due"]<=at or data.action=="skip",409,"复习尚未到期，请显式选择提前练习")
            if surface.has(db,ATTEMPTS):
                for key,raw,owner in db.execute(text(f"SELECT request_key,record,owner FROM {ATTEMPTS} WHERE unit=:u AND status='active'"),dict(u=uid)):
                    row=json.loads(raw);need(owner!=PROCESS or row["attemptId"] not in ACTIVE,409,"此复习单元正在运行")
                    put(db,uid,key,row,status="interrupted")
            attempt=str(uuid4());request=None;ctx=library.context(self.home,root,db);exam=exam_source(db,ctx,unit,data)
            if data.action=="review":
                self._budget(db,root,unit,data);target=with_exam_scope(scope_target(db,ctx,unit),exam,bool(data.cli));need(target["eligible"],403,target["reason"])
                _,options=sources(uid,attempt,unit,data,exam)
                if data.cli:
                    args=data.cli;need(all(x is None for x in (data.scopeId,data.grantId,data.grantVersion)),422,"CLI 不能复用原生核验授权")
                    need(self.cli_adapter is not None and any(p["provider"]==args.provider and p["configured"] and args.model in p["models"] for p in self.cli_providers()),409,"CLI 复习服务尚未经可信配置")
                    need(set(args.galaxyIds)==set(target["galaxyIds"]) and len(set(args.galaxyIds))==len(args.galaxyIds) and not target["noteIds"],403,"CLI 领域或原文权限不匹配")
                    request=cli.Plan(provider=args.provider,model=args.model,galaxyIds=target["galaxyIds"],noteIds=[],attemptId=attempt,
                        idempotencyKey=data.requestKey,taskId=uid,criterionIndex=0,expectedRevision=data.revision,phase="review",
                        budget=proto.Budget(maxCalls=1,maxInputChars=args.maxInputChars,maxOutputTokens=args.maxOutputTokens,
                           timeoutSeconds=data.timeoutSeconds,maxFeeCents=None,allowPaid=args.allowPaid,allowSubscriptionQuota=args.allowSubscriptionQuota),**options)
                else:
                    need(profile["mode"] in ("local","online") and profile["nativeTools"]=="supported",409,"请配置真实支持原生工具的评分服务")
                    data=self.grants.assessment_input(data,identity,profile,ctx,target)
                    need(data.scopeId and data.grantId and data.grantVersion is not None,403,"请在 AI 服务设置启用向导后再开始复习。")
                    granted_notes,granted_galaxies=guide_scopes.allowed(data.scopeId,identity,profile,ctx)
                    need(set(target["galaxyIds"])<=granted_galaxies and set(target["noteIds"])<=granted_notes,403,"复习对象超出授权")
                    grant=self.grants.guard(data.grantId,identity,profile,ctx["policy"]["revision"],data.scopeId,"learning-eval")
                    need(grant["purpose"]=="task" and grant["version"]==data.grantVersion,409,"核验授权版本已变化")
                    cap=self.grants.cap(data.grantId,identity,profile,ctx["policy"]["revision"],data.scopeId,"learning-eval")
                    remaining=min(1_000_000,grant["maxInputChars"]-grant["inputChars"]);fee=None if grant["maxFeeCents"] is None else grant["maxFeeCents"]-grant["feeCents"]
                    need(remaining>0 and (fee is None or fee>=0),429,"评分预算已耗尽")
                    request=proto.Request(workspaceId=m["id"],profileInstanceId=m.get("profileInstanceId") or identity,
                        scopeId=data.scopeId,grantId=data.grantId,grantRevision=data.grantVersion,attemptId=attempt,
                        idempotencyKey=data.requestKey,taskId=uid,criterionIndex=0,expectedRevision=data.revision,phase="review",
                        provider=proto.Provider(mode=profile["mode"],runnerId=native.RUNNER,model=guide_api.active_model(profile)),
                        budget=proto.Budget(maxCalls=1,maxInputChars=remaining,maxOutputTokens=cap,timeoutSeconds=data.timeoutSeconds,maxFeeCents=fee,allowPaid=grant["allowPaid"]),**options)
            schema(db);record=dict(attemptId=attempt,profile=identity,submission=submission,binding=request.binding() if isinstance(request,proto.Request) else submission,
                 status="active",snapshot=snapshot(unit),cycle=unit["cycle"],expectedRevision=data.revision,localDay=at.astimezone().date().isoformat(),
                 minutes=unit["minutes"] if data.action=="review" else 0,goalId=data.goalId,startedAt=at.isoformat(),receiptId=None,
                 examSource=data.examSource.model_dump(mode="json",exclude={"contextNoteIds"}) if data.examSource else None)
            db.execute(text(f"INSERT INTO {ATTEMPTS} VALUES (:u,:k,:a,:r,:o,'active')"),dict(u=uid,k=data.requestKey,a=attempt,r=c3.canonical(record),o=PROCESS))
            ACTIVE[attempt]=signal
            return None,(record,request,epoch,identity)

    def _bind(self,uid,data,record,plan,request,epoch,identity,signal):
        with self.locked(data.path,write=True) as (root,current,m,profile,actual_epoch,db):
            self.profile_guard(m,data);old=get(db,uid,data.requestKey);unit=active_unit(db,uid,data)
            need(current==identity and epoch==actual_epoch and old==record and snapshot(unit)==record["snapshot"] and not signal.is_set(),409,"复习授权期间实际对象已经变化")
            ctx=library.context(self.home,root,db);exam=exam_source(db,ctx,unit,data);target=with_exam_scope(scope_target(db,ctx,unit),exam,bool(data.cli))
            need(target["eligible"] and not target["noteIds"] and set(target["galaxyIds"])==set(plan.galaxyIds),403,"实际复习范围已变化")
            need(request.attemptId==plan.attemptId==record["attemptId"] and request.taskId==uid and request.workspaceId==m["id"]
                and request.profileInstanceId==(m.get("profileInstanceId") or identity) and request.provider.mode=="cli" and request.provider.model==plan.model
                and self.cli_adapter._provider(request)==plan.provider and all(getattr(request,k)==getattr(plan,k) for k in
                ("idempotencyKey","expectedRevision","phase","criterionIndex","criterionDigest","questionId","questionDigest","answerId","answerDigest","answerMode","evidence","budget")),409,"实际 CLI 授权和复习请求不匹配")
            return put(db,uid,data.requestKey,old,binding=request.binding(),authorization=dict(scopeId=request.scopeId,grantId=request.grantId,grantVersion=request.grantRevision))

    def _loader(self,uid,data,record,request,epoch):
        def load(db,root,ctx,actual):
            row=get(db,uid,data.requestKey);unit=active_unit(db,uid,data)
            need(self.activation()==epoch and actual.binding()==request.binding() and row and row["status"]=="active"
                and row["attemptId"]==record["attemptId"] and row["binding"]==request.binding() and snapshot(unit)==record["snapshot"],409,"复习周期、冻结问题或授权已经变化")
            exam=exam_source(db,ctx,unit,data);target=with_exam_scope(scope_target(db,ctx,unit),exam,bool(data.cli));profile=guide_api.load_profile(self.home,guide_api.profile_id(root))
            notes,galaxies=guide_scopes.allowed(request.scopeId,guide_api.profile_id(root),profile,ctx)
            if data.cli:
                scope,_=guide_scopes.get_scope(request.scopeId,guide_api.profile_id(root),profile,ctx)
                need(not scope["noteIds"] and not notes and not target["noteIds"] and galaxies==set(target["galaxyIds"]),403,"CLI review scope changed")
            need(target["eligible"] and set(target["galaxyIds"])<=galaxies and set(target["noteIds"])<=notes,403,"实际复习对象超出授权")
            records,options=sources(uid,record["attemptId"],unit,data,exam)
            need(options["criterionDigest"]==request.criterionDigest and options["evidence"]==request.evidence,409,"冻结复习来源已经变化")
            return proto.LiveAttempt(workspaceId=request.workspaceId,profileInstanceId=request.profileInstanceId,scopeId=request.scopeId,grantId=request.grantId,
                grantRevision=request.grantRevision,attemptId=request.attemptId,requestBinding=request.binding(),revision=unit["revision"],
                state="active",scopeActive=True,evidenceCurrent=True),records
        return load

    def _commit_review(self,db,uid,data,record,decision,usage,signal):
        row=get(db,uid,data.requestKey);unit=active_unit(db,uid,data)
        need(row and row["status"]=="active" and row["attemptId"]==record["attemptId"] and snapshot(unit)==row["snapshot"] and not signal.is_set(),409,"复习实际回合已取消或变化")
        at=now();actual=decision.assessment if decision else None
        mode="skip" if data.action=="skip" else data.mode
        root=self.active_workspace(data.path);ctx=library.context(self.home,root,db);exam=exam_source(db,ctx,unit,data)
        # Inspect the actual answer, not the canonical envelope of an imported exam.
        rubric_question=unit["question"]
        if (unit.get("variant") or {}).get("kind")=="independent-application-template" and "\n" in rubric_question:
            # Generated practice prefixes are not frozen question-type requirements.
            rubric_question=rubric_question.split("\n",1)[1]
        conflict=bool(actual and actual.get("sufficient") is True and type(actual.get("score")) is int and actual["score"]>=3
            and explanation_evidence_conflict(rubric_question,unit["standard"],exam["answer"] if exam is not None else data.answer))
        classified=dict(actual,sufficient=False) if conflict else actual
        result=policy.transition(unit["stage"],unit["due"],at,classified,mode,"early" if data.early else "scheduled")
        receipt=usage.receiptId if usage else str(uuid4())
        evaluation=dict(id=receipt,attemptId=row["attemptId"],resultDigest=decision.resultDigest,
             usedEvidence=[r.model_dump(mode="json") for r in decision.usedEvidence]) if decision else None
        planet,galaxies=domains(db,ctx,unit);pred=unit["prediction"]
        next_cycle=policy.next_cycle_id(uid,unit["cycle"],result["dueAt"]) if result["consumesCycle"] else unit["cycle"]
        event=dict(unitId=uid,cycle=unit["cycle"],scope=unit["scope"],dimension=unit["dimension"],standard=unit["standard"],question=unit["question"],
            answer=exam_answer(data,exam),mode=data.mode,hinted=data.mode=="提示后",outcome=result["result"],result=result["legacyResult"] or {"pending":"待核验","skipped":"跳过","open-book":"开卷练习","self-assessed":"自评待核验"}.get(result["result"],result["result"]),
            stage=result["stage"],days=result["days"],due=result["dueAt"],next=next_cycle,at=at.isoformat(),local_day=at.astimezone().date().isoformat(),
            domainId=domain_id(db,ctx,unit,galaxies),policyVersion=result["policyVersion"],measured=result["measured"],early=result["early"],
            consumesCycle=result["consumesCycle"],rewardEligible=result["eligibleReward"],rewardRecorded=False,minutes=row["minutes"],goalId=data.goalId,
            reason=(actual or {}).get("reason",result["reason"]),score=(actual or {}).get("score"),confidence=(actual or {}).get("confidence"),
            sufficient=(actual or {}).get("sufficient"),critical_error=(actual or {}).get("critical_error"),evaluationReceipt=evaluation,
            revival=None,examSource={k:exam[k] for k in ("examId","examRevision","itemIndex","sourceDigest","gradeReceiptId","gradeEvidenceDigest","submittedAt")} if exam else None)
        if result["consumesCycle"] and result["independent"] and pred and pred.get("sampled") is True:
            event.update(prediction=dict(independent=pred["independent"],sampled=True),predictedIndependent=pred["independent"],
                predictionSampled=True,match=pred["independent"]==(result["result"]=="independent-correct"))
        if conflict:
            event.update(evidenceConflict="explanation-required",reason="本题要求解释或论证，仅凭一个数字或选项不能判定独立掌握；请补充依据。",providerReason=(actual or {}).get("reason"))
        if result["eligibleReward"]:
            event["revival"]=revival(db,ctx,unit,receipt)
            contributions.retention(db,unit,event)
            event["rewardRecorded"]=bool(db.scalar(text("SELECT 1 FROM contributions WHERE id=:id"),dict(id=unit["cycle"])))
        if result["consumesCycle"]:
            need(db.execute(text("INSERT INTO echo_history(unit,cycle,evidence) VALUES (:u,:c,:r) ON CONFLICT(cycle) DO NOTHING"),
                dict(u=uid,c=unit["cycle"],r=c3.canonical(event))).rowcount==1,409,"该复习周期已经消费")
        need(not signal.is_set(),409,"复习在提交前已取消")
        final=put(db,uid,data.requestKey,row,status="accepted",receiptId=receipt,resultDigest=decision.resultDigest if decision else c3.digest(["skip",data.revision]),
                event=event,eventDigest=c3.digest(event),usage=usage.model_dump(mode="json") if usage else None,
                authorization=(dict(row["authorization"],grantVersion=self.grants.lookup(row["authorization"]["grantId"],row["profile"])["version"]) if row.get("authorization") else None),finishedAt=at.isoformat())
        return final

    def execute(self,uid,data,signal=None):
        signal=signal or Event();replay,prepared=self._prepare(uid,data,signal)
        if replay is not None:return replay
        row,request,epoch,identity=prepared;usage=None
        try:
            if isinstance(request,cli.Plan):
                plan=request;need(not signal.is_set(),409,"复习已取消");request=self.cli_adapter.authorize(data.path,plan)
                row=self._bind(uid,data,row,plan,request,epoch,identity,signal)
            if request:
                adapter=self.cli_adapter if request.provider.mode=="cli" else self.adapter
                loader=self._loader(uid,data,row,request,epoch);outcome=adapter.evaluate(data.path,request,loader,cancelled=signal);usage=outcome.usage
                final=adapter.finalize(data.path,request,outcome,loader,
                       lambda db,decision,meter:self._commit_review(db,uid,data,row,decision,meter,signal),cancelled=signal)
            else:
                with self.locked(data.path,write=True) as (root,current,m,profile,actual_epoch,db):
                    need(current==identity and epoch==actual_epoch,409,"复习范围变化")
                    final=self._commit_review(db,uid,data,row,None,None,signal)
            root=self.active_workspace(data.path)
            if final["event"]["consumesCycle"] and self.activation()==epoch and guide_api.profile_id(root)==identity:
                try:e1_schedule.replan_on_change(root,self.database,"review-recorded",uid+":"+data.cycle)
                except Exception:pass
            with self.locked(data.path) as (root,current,m,profile,actual_epoch,db):
                need(current==identity and epoch==actual_epoch,409,"复习已记录，当前工作区发生变化")
                ctx=library.context(self.home,root,db)
                return self._response(m,uid,final,echoes.units(db,readonly=True).get(uid),ctx,db)
        except HTTPException as exc:
            self._close_failed_cli(request,identity);usage=getattr(exc,"usage",None) or usage
            terminal_failed=False
            try:
                with self.locked(data.path,write=True) as (root,current,m,profile,actual_epoch,db):
                    old=get(db,uid,data.requestKey)
                    if current==identity and old and old["attemptId"]==row["attemptId"] and old["status"] in ("active","cancelled"):
                        failure_status="cancelled" if signal.is_set() or old["status"]=="cancelled" else "failed"
                        put(db,uid,data.requestKey,old,status=failure_status,
                            usage=usage.model_dump(mode="json") if usage else None,finishedAt=now().isoformat())
                        terminal_failed=failure_status=="failed"
            except HTTPException:terminal_failed=False
            if terminal_failed:
                detail=dict(code="review-attempt-failed",message="本次复习评分未提交，原作答已保留。")
                if usage:detail.update(attemptId=row["attemptId"],usage=usage.model_dump(mode="json"))
                raise HTTPException(exc.status_code,detail) from None
            if usage:raise HTTPException(exc.status_code,dict(message=exc.detail if isinstance(exc.detail,str) else "复习未提交",attemptId=row["attemptId"],usage=usage.model_dump(mode="json"))) from None
            raise
        finally:
            with LOCK:ACTIVE.pop(row["attemptId"],None)

    def cancel(self,uid,data):
        with self.locked(data.path,write=True) as (root,identity,m,profile,epoch,db):
            self.profile_guard(m,data);row=get(db,uid,data.requestKey);need(row and row["profile"]==identity,404,"指定复习不存在")
            if row["status"]=="active":
                signal=ACTIVE.get(row["attemptId"])
                if signal:signal.set()
                row=put(db,uid,data.requestKey,row,status="cancelled",finishedAt=now().isoformat())
            return self.envelope(m,uid,attemptId=row["attemptId"],status=row["status"])

    def routes(self,authorize):
        api=APIRouter(prefix="/api/v2/learning/reviews",route_class=guide_api.RedactedRoute);dep=[Depends(authorize)]
        def auth(request,origin,token):authorize(origin=origin or f"{request.url.scheme}://{request.url.netloc}",x_session=token)
        @api.get("")
        def overview(path:str,request:HttpRequest,scopeId:str="universe",goalId:str|None=None,origin:str|None=Header(None),x_session:str=Header()):
            auth(request,origin,x_session);return self.view(path,scopeId,goalId)
        @api.get("/units/{uid}")
        def inspect(uid:str,path:str,request:HttpRequest,origin:str|None=Header(None),x_session:str=Header()):
            auth(request,origin,x_session);return self.inspect(path,uid)
        @api.post("/units/{uid}/prediction",dependencies=dep)
        def prediction(uid:str,data:Prediction):return self.prediction(uid,data)
        @api.get("/initial-self")
        def initial_read(path:str,taskId:str,criterionIndex:int,request:HttpRequest,origin:str|None=Header(None),x_session:str=Header()):
            auth(request,origin,x_session);return self.read_initial_self(path,taskId,criterionIndex)
        @api.post("/initial-self",dependencies=dep)
        def first_self(data:InitialSelf):return self.first_self(data)
        @api.post("/policy",dependencies=dep)
        def set_policy(data:Policy):return self.set_policy(data)
        @api.post("/batch/preview",dependencies=dep)
        def batch(data:Batch):return self.batch(data)
        @api.post("/units/{uid}/turn",dependencies=dep)
        async def turn(uid:str,data:Turn,request:HttpRequest):
            signal=Event();worker=asyncio.create_task(asyncio.to_thread(self.execute,uid,data,signal))
            try:
                while not worker.done():
                    if await request.is_disconnected():signal.set()
                    await asyncio.sleep(.04)
                return await worker
            finally:
                if not worker.done():signal.set()
        @api.post("/units/{uid}/cancel",dependencies=dep)
        def cancel(uid:str,data:Cancel):return self.cancel(uid,data)
        return api

def router(home,active_workspace,database,authorize,grants,activation=None,cli_adapter=None):
    return Service(home,active_workspace,database,grants,activation,cli_adapter).routes(authorize)

def guard_legacy(db,uid):
    # Once a real E6 scope has touched a unit, legacy endpoint/model JSON may
    # never bypass its receipt/CAS path. Modern workspaces always use E6.
    if surface.has(db,ATTEMPTS) and db.scalar(text(f"SELECT 1 FROM {ATTEMPTS} WHERE unit=:u LIMIT 1"),dict(u=uid)):
        raise HTTPException(409,"请使用当前工作区统一复习评分")
    if surface.has(db,SETTINGS):raise HTTPException(409,"请使用当前工作区统一复习评分")
    unit=echoes.units(db,readonly=True).get(uid)
    if unit and unit.get("hasModernProof"):raise HTTPException(409,"该真实核验成果必须使用统一复习评分")
