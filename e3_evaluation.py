"""E3 independent verification routed through the real #125 native and explicitly approved CLI adapters.

The browser provides a task turn, explicit local-owner authorization, and an
idempotency key. The server binds the actual frozen criterion/question and
approved answer sources. Native results can only update the existing
verification history, mastery, and credit once under the same CAS transaction.
"""
import asyncio
from contextlib import contextmanager
from hashlib import sha256
import json
from threading import Event, RLock
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request as HttpRequest
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text

import c3_changes as c3
import contributions
import e1_schedule
import echoes
import evaluation_protocol as proto
import evaluation_provider as native
import e4_projects
import cli_evaluation_provider as cli
import guide_api
import guide_scopes
import library_api as library
import notes
import surface_layout as surface
import verification
import weekly


ATTEMPTS = "e3_evaluation_attempts"
LOCK = RLock()
PROCESS = str(uuid4())
ACTIVE = {}
Key = Annotated[str, Field(min_length=1,max_length=128)]


class CliTurn(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True)
    provider: Literal["codex","claude"]
    model: Key
    galaxyIds: list[Key] = Field(max_length=100)
    allowPaid: Literal[True]
    allowSubscriptionQuota: Literal[True]
    maxInputChars: int = Field(default=50000,ge=100,le=500000)
    maxOutputTokens: int = Field(default=4096,ge=1,le=4096)

    @field_validator("allowPaid","allowSubscriptionQuota",mode="before")
    @classmethod
    def explicit_true(cls,value):
        if value is not True:raise ValueError("Explicit consent required")
        return value


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True)
    path: str
    revision: int = Field(ge=0)
    action: Literal["ask","answer","skip","end","appeal"]
    questionLanguage: proto.QuestionLanguage | None = None
    requestKey: Key
    scopeId: Key | None = None
    grantId: Key | None = None
    grantVersion: int | None = Field(default=None,ge=1)
    cli: CliTurn | None = None
    answer: str = Field(default="",max_length=16000)
    mode: proto.AnswerMode = "独立"
    target: int = Field(default=0,ge=0)
    objection: str = Field(default="",max_length=2000)
    includeArtifact: bool = False
    timeoutSeconds: int = Field(default=20,ge=1,le=120)
    expectedProfileInstanceId: Key | None = None


class PlotStart(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    path:str
    requestKey:Key
    expectedBinding:str=Field(min_length=64,max_length=64)
    preferredTaskId:Key|None=None
    expectedProfileInstanceId:Key|None=None
    questionLanguage:proto.QuestionLanguage="zh-CN"


class Cancel(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True)
    path: str
    requestKey: Key
    expectedProfileInstanceId: Key | None = None


def need(condition,status,detail):
    if not condition:
        raise HTTPException(status,detail)


def _now():
    return verification.datetime.now(verification.timezone.utc).isoformat()


def _schema(db):
    db.execute(text(f"""CREATE TABLE IF NOT EXISTS {ATTEMPTS} (
        task TEXT NOT NULL, request_key TEXT NOT NULL, attempt_id TEXT NOT NULL,
        record TEXT NOT NULL, owner TEXT NOT NULL, status TEXT NOT NULL,
        PRIMARY KEY(task,request_key), UNIQUE(attempt_id)
    )"""))


def managed(db,uid):
    """Old local V1 writes cannot bypass explicit scoped E3 authority once adopted."""
    return e4_projects.managed(db,uid) or (surface.has(db,"cognitive_tasks") and bool(db.scalar(text("SELECT json_extract(snapshot,'$.e3PlotBound') FROM cognitive_tasks WHERE id=:id"),dict(id=uid)))) or (surface.has(db,ATTEMPTS) and db.scalar(text(
        f"SELECT 1 FROM {ATTEMPTS} WHERE task=:task LIMIT 1"),dict(task=uid)) is not None)


def _get(db,uid,key):
    if not surface.has(db,ATTEMPTS):
        return None
    raw = db.scalar(text(f"SELECT record FROM {ATTEMPTS} WHERE task=:task AND request_key=:key"),dict(task=uid,key=key))
    return json.loads(raw) if raw else None


def _store(db,uid,key,old,**fields):
    updated = dict(old,**fields)
    result = db.execute(text(f"""UPDATE {ATTEMPTS} SET record=:record,status=:status
        WHERE task=:task AND request_key=:key AND status=:old AND record=:previous"""),
        dict(task=uid,key=key,status=updated["status"],record=c3.canonical(updated),
             old=old["status"],previous=c3.canonical(old)))
    need(result.rowcount==1,409,"核验回执已经变化")
    return updated


def _task_state(db,uid):
    need(surface.has(db,"cognitive_tasks"),404,"实际核验任务不存在")
    row = db.scalar(text("SELECT snapshot FROM cognitive_tasks WHERE id=:task"),dict(task=uid))
    need(row is not None,404,"实际核验任务不存在")
    return json.loads(row), verification.load(db,uid,readonly=True)


def _scope_target(db,ctx,task,uid=None):
    body = task.get("body_id")
    galaxies = set()
    sources = []
    eligible = True
    if body:
        canonical = surface.resolve(body,ctx["aliases"])
        plot = next((p for p in surface.rows(db) if p["knowledgeId"]==canonical),None)
        if plot:
            planet = plot["planetId"]
            source = surface.resolve(plot["sourceNoteId"],ctx["aliases"])
            eligible = (planet in ctx["sky"] and surface.active_body(planet,ctx["sky"])
                        and source in ctx["records"])
            if eligible:
                info = library.info(ctx,source)
                # Even when the task is tied to the building, a shared source's
                # entire read/send domain applies, not just one of its galaxies.
                eligible = info["agentReadable"] and info["shareEligible"]
                galaxies.update(info["galaxyIds"])
                galaxies.update(x for x in library.ancestors(planet,ctx["sky"]) if ctx["sky"][x]["kind"]=="星系")
        elif canonical in ctx["records"]:
            info = library.info(ctx,canonical)
            eligible = info["agentReadable"] and info["shareEligible"]
            eligible &= not info["planetIds"] or any(surface.active_body(p,ctx["sky"]) for p in info["planetIds"])
            galaxies.update(info["galaxyIds"])
            sources = [canonical]
        elif canonical in ctx["sky"]:
            eligible = surface.active_body(canonical,ctx["sky"])
            galaxies.update(x for x in library.ancestors(canonical,ctx["sky"]) if ctx["sky"][x]["kind"]=="星系")
        else:
            eligible = False
    if uid is not None:
        extra,ok=e4_projects.extra_target_galaxies(db,ctx,uid)
        galaxies.update(extra);eligible=eligible and ok
    policy = library.policy_for(ctx["policy"],galaxies)
    eligible = bool(eligible and policy["read"] and policy["send"] and
                    all(surface.active_body(g,ctx["sky"]) for g in galaxies))
    return dict(galaxyIds=sorted(galaxies) if eligible else [],
                noteIds=sources if eligible else [],eligible=eligible,
                reason=None if eligible else "任务目标已失效、归档或禁止外发；保留本地历史")


def _plan(task,state,turn):
    need(turn.revision==state["revision"],409,"核验任务状态已变化")
    active=state["current"];history=state["history"];criteria=task["criteria"]
    need(turn.action=="end" or bool(active)==(turn.action not in ("ask","appeal")),409,"当前核验步骤不匹配")
    if turn.action=="ask":
        passed={item["index"] for item in history if item.get("passed") is True}
        pending=set(range(len(criteria)))-passed
        need(bool(pending),409,"当前所有独立核验标准已经通过")
        weights=dict(理解=30,应用=25,回忆=15,关联=15,迁移=10,识别=5)
        index=min(pending,key=lambda i:(sum(h["index"]==i for h in history),-weights.get(criteria[i]["dimension"],0),i))
        return "question",index,None
    if turn.action=="answer":
        need(bool(turn.answer.strip()),422,"请提交本次真实作答")
        return "grade",active["index"],active
    if turn.action=="appeal":
        need(turn.target<len(history) and bool(turn.answer.strip()) and bool(turn.objection.strip()),422,"请明确异议和补证")
        item=history[turn.target]
        need("score" in item and isinstance(item.get("answer"),str) and bool(item.get("question")),422,"指定历史核验结果无法复评")
        return "appeal",item["index"],item
    return None,None,None


def _sources(uid,attempt,task,state,turn):
    phase,index,item=_plan(task,state,turn)
    if phase is None:
        return None,None,[],{}
    criterion=task["criteria"][index]
    criterion_digest=c3.digest(criterion)
    records=[];refs=[]
    def add(kind,sid,content):
        digest=sha256(content.encode("utf8")).hexdigest()
        records.append(native.Source(kind,sid,digest,content))
        refs.append(proto.EvidenceRef(kind=kind,sourceId=sid,sourceVersion=digest,offset=0,length=len(content)))
        return sid,digest
    add("criterion",f"{uid}:criterion:{index}",c3.canonical(criterion))
    other={}
    if phase=="question" and turn.questionLanguage is not None:other["questionLanguage"]=turn.questionLanguage
    if phase in ("grade","appeal"):
        qid,qver=add("question",attempt+":question",item["question"])
        answer=turn.answer if phase=="grade" else c3.canonical(dict(originalAnswer=item["answer"],objection=turn.objection,supplement=turn.answer))
        aid,aver=add("answer",attempt+":answer",answer)
        other.update(questionId=qid,questionDigest=qver,answerId=aid,answerDigest=aver,
                     answerMode=turn.mode if phase=="grade" else item["mode"])
    if phase=="appeal":
        # The prior receipt is a specific actual item, not the whole personal
        # history or a provider-supplied replacement. Earlier versions reside
        # in the canonical history and never become a new score automatically.
        previous={k:item[k] for k in ("index","score","reason","confidence","critical_error",
                 "sufficient","mode","passed","at","evaluationReceipt") if k in item}
        sid,version=add("assessment",attempt+":prior",c3.canonical(previous))
        other.update(priorReceiptId=sid,priorReceiptDigest=version)
    if turn.includeArtifact:
        evidence=task.get("evidence")
        need(isinstance(evidence,str) and bool(evidence.strip()),422,"真实任务没有可明确提交的文字成果")
        add("artifact",uid+":artifact",evidence)
    return phase,index,records,dict(other,criterionDigest=criterion_digest,evidence=refs)


def _effect(db,uid,task,state,turn):
    # Existing actual mastery and echo rules are the only score/reward rules.
    target=turn.target if turn.action=="appeal" else -1
    if turn.action=="appeal" or (turn.action=="answer" and state["history"][target]["passed"]):
        item=state["history"][target]
        contributions.mastery(db,uid,task,state["history"],item["at"],turn.objection)
        if turn.action!="appeal":
            body="body:"+task["body_id"] if task.get("body_id") else task["scope"]
            unit=echoes.identity(body,**task["criteria"][item["index"]])
            state["credited"]=echoes.credit(db,[(unit,item["question"],item["answer"])],
                         echoes.datetime.fromisoformat(item["at"]).timestamp(),"实践",uid)


class Service:
    def __init__(self,home,active_workspace,database,grants,activation=None,cli_adapter=None):
        self.home=home;self.active_workspace=active_workspace;self.database=database
        self.grants=grants;self.activation=activation or (lambda:None)
        self.adapter=native.Service(home,active_workspace,database,grants)
        self.cli_adapter=cli_adapter

    def cli_providers(self):
        # Display trusted deployment configuration only. Actual executable
        # isolation and MCP capability are verified by the adapter at dispatch.
        providers=self.cli_adapter.transport.providers if self.cli_adapter is not None else {}
        return [dict(provider=provider,configured=bool(providers.get(provider)),
                     models=list(providers[provider][2]) if provider in providers else [])
                for provider in ("codex","claude")]

    @contextmanager
    def locked(self,path,*,write=False):
        # Same canonical lock order as the native adapter, no HTTP while held.
        with notes.lock,library.LOCK,guide_api.LOCK,guide_scopes.LOCK,self.grants.lock,LOCK:
            root=self.active_workspace(path);identity=guide_api.profile_id(root)
            manifest=json.loads((root/"universe.json").read_text("utf8"))
            profile=guide_api.load_profile(self.home,identity);activation=self.activation()
            with self.database(root).begin() as db:
                db.exec_driver_sql("BEGIN IMMEDIATE" if write else "BEGIN")
                self.active_workspace(path)
                yield root,identity,manifest,profile,activation,db
                self.active_workspace(path)
                need(self.activation()==activation and guide_api.profile_id(root)==identity,409,"核验工作区实例或激活范围已变化")

    def envelope(self,manifest,uid,**data):
        return dict(workspaceId=manifest["id"],profileInstanceId=manifest.get("profileInstanceId"),taskId=uid,**data)

    @staticmethod
    def profile_guard(manifest,turn):
        if "expectedProfileInstanceId" in turn.model_fields_set:
            need(manifest.get("profileInstanceId")==turn.expectedProfileInstanceId,409,"工作区实例已变化")

    def _plot_target(self,root,identity,manifest,profile,activation,db,plot_id,ctx=None):
        ctx=ctx or library.context(self.home,root,db)
        matches=[p for p in surface.rows(db) if p["id"]==plot_id]
        need(len(matches)==1,404,"活动知识地块不存在")
        plot=matches[0];note=surface.resolve(plot["sourceNoteId"],ctx["aliases"])
        need(plot["planetId"] in ctx["sky"] and surface.active_body(plot["planetId"],ctx["sky"]) and note in ctx["records"],409,"知识地块已归档或原始依据已失效")
        name=str(plot.get("name") or "").strip()
        need(bool(name) and len(name)<=500,409,"知识名称无效")
        target=_scope_target(db,ctx,dict(body_id=plot["knowledgeId"]))
        need(target["eligible"],403,"当前知识依据不允许评估")
        # A locally derived binding, not content sent to the model.
        source=library.info(ctx,note)
        binding=c3.digest(dict(identity=identity,activation=activation,plot=plot,noteId=note,sourceVersion=source["version"],
             membership=ctx["membershipEpoch"],policy=ctx["policy"]["revision"]))
        return ctx,plot,note,name,binding

    def plot_info(self,path,plot_id):
        with self.locked(path) as (root,identity,m,profile,epoch,db):
            _,plot,note,name,binding=self._plot_target(root,identity,m,profile,epoch,db,plot_id)
            return dict(workspaceId=m["id"],profileInstanceId=m.get("profileInstanceId"),plotId=plot_id,knowledgeId=plot["knowledgeId"],noteId=note,name=name,binding=binding,
                        canStart=guide_api.direct_enabled(profile) and profile["mode"] in ("local","online") and profile["nativeTools"]=="supported")

    def start_plot(self,plot_id,data,signal=None):
        """One explicit plot action creates/resumes an actual frozen task and asks
        a real question. No model call is made by the read-only plot-info route.
        """
        signal=signal or Event()
        with self.locked(data.path,write=True) as (root,identity,m,profile,epoch,db):
            self.profile_guard(m,data)
            ctx,plot,note,name,binding=self._plot_target(root,identity,m,profile,epoch,db,plot_id)
            need(data.expectedBinding==binding,409,"知识地块或原始依据已变化，请重新选择")
            need(guide_api.direct_enabled(profile) and profile["nativeTools"]=="supported",403,"请先在 AI 服务设置启用支持核验的向导。")
            need(not signal.is_set(),409,"已取消本次核验")
            db.execute(text("CREATE TABLE IF NOT EXISTS cognitive_tasks (id TEXT PRIMARY KEY,snapshot TEXT NOT NULL)"))
            db.execute(text("CREATE TABLE IF NOT EXISTS e3_plot_starts (request_key TEXT PRIMARY KEY,binding TEXT NOT NULL,task_id TEXT NOT NULL)"))
            request_binding=c3.digest(dict(plotId=plot_id,expectedBinding=binding,preferredTaskId=data.preferredTaskId,language=data.questionLanguage))
            previous=db.execute(text("SELECT binding,task_id FROM e3_plot_starts WHERE request_key=:key"),dict(key=data.requestKey)).first()
            candidates=[]
            for tid,raw in db.execute(text("SELECT id,snapshot FROM cognitive_tasks ORDER BY id")):
                task=json.loads(raw)
                body=surface.resolve(task.get("body_id") or "",ctx["aliases"])
                if body not in (plot["knowledgeId"],note):continue
                if data.preferredTaskId is not None and tid!=data.preferredTaskId:continue
                target=_scope_target(db,ctx,task,tid)
                if not target["eligible"]:continue
                state=verification.load(db,tid,readonly=True)
                passed={h["index"] for h in state["history"] if h.get("passed") is True}
                missing=len(task["criteria"])-len(passed)
                candidates.append((missing==0,not bool(state["current"]),missing,tid,task,state))
            if previous:
                need(previous[0]==request_binding,409,"本次核验请求键已用于其他操作")
                matches=[c for c in candidates if c[3]==previous[1]]
                need(len(matches)==1,409,"原核验任务已失效")
                selected=matches[0]
            else:
                need(data.preferredTaskId is None or bool(candidates),409,"原核验任务不属于当前知识")
                if candidates:selected=min(candidates,key=lambda c:c[:4])
                else:
                    tid=str(uuid4())
                    task=dict(core=False,body_id=plot["knowledgeId"],source="学习日志",
                              evidence="尚未提供独立核验依据；本记录仅用于发起知识核验，不代表完成任何学习成果。",
                              scope=name,difficulty="普通知识学习",output="独立解释知识原理，并在新情境中说明实际使用方法及限制。",
                              criteria=[dict(dimension="理解",standard=f"用自己的话准确解释「{name}」的关键概念、原理和成立条件，说明原因而非仅给结论。"),
                                        dict(dimension="应用",standard=f"用新的具体情境举例说明「{name}」如何应用，解释关键步骤、结果与限制。")],
                              e3PlotBound=True)
                    db.execute(text("INSERT INTO cognitive_tasks VALUES (:id,:snapshot)"),dict(id=tid,snapshot=c3.canonical(task)))
                    state=verification.load(db,tid,readonly=True);selected=(False,True,2,tid,task,state)
                db.execute(text("INSERT INTO e3_plot_starts VALUES (:key,:binding,:tid)"),dict(key=data.requestKey,binding=request_binding,tid=selected[3]))
            complete,_,_,uid,task,state=selected
            result=dict(workspaceId=m["id"],profileInstanceId=m.get("profileInstanceId"),plotId=plot_id,knowledgeId=plot["knowledgeId"],noteId=note,taskId=uid)
            revision=state["revision"]
            ask_key=sha256((data.requestKey+"|plot-ask").encode()).hexdigest()
            prior_ask=_get(db,uid,ask_key)
            if prior_ask and prior_ask["status"]!="accepted":
                need(False,409,"该次核验正在处理或未完成，请读取原题或重新开始")
            # Existing project tasks retain their deliberate attachment/evidence workflow.
            ask=not prior_ask and not complete and state["current"] is None and not task.get("e4Project")
        if ask:
            turn=Turn(path=data.path,revision=revision,action="ask",questionLanguage=data.questionLanguage,requestKey=ask_key,**({"expectedProfileInstanceId":data.expectedProfileInstanceId} if "expectedProfileInstanceId" in data.model_fields_set else {}))
            # Reuse actual E3 typed provider, metering, durable attempt idempotency, late
            # evidence/source guards and no fabricated question success.
            self.execute(uid,turn,signal,plot_bound=dict(plotId=plot_id,binding=binding))
        return result

    def inspect(self,path,uid):
        with self.locked(path) as (root,identity,manifest,profile,_activation,db):
            task,state=_task_state(db,uid);ctx=library.context(self.home,root,db)
            return self.envelope(manifest,uid,state=state,criteria=task["criteria"],managed=managed(db,uid),plotBound=bool(task.get("e3PlotBound")),
                scopeTarget=_scope_target(db,ctx,task,uid),
                projectOutcome=e4_projects.project_outcome(db,uid),
                cliProviders=self.cli_providers(),
                provider=dict(mode=profile["mode"],model=guide_api.active_model(profile),
                              nativeTools=profile["nativeTools"],directEnabled=guide_api.direct_enabled(profile)))

    def _view(self,manifest,uid,row,state,*,replayed=False):
        return self.envelope(manifest,uid,state=state,attemptId=row["attemptId"],receiptId=row["receiptId"],
                             usage=row.get("usage"),authorization=row.get("authorization"),replayed=replayed)

    def _prepare(self,uid,turn,signal,plot_bound=None):
        with self.locked(turn.path,write=True) as (root,identity,manifest,profile,activation,db):
            self.profile_guard(manifest,turn)
            task,state=_task_state(db,uid)
            if plot_bound:
                ctx,plot,note,_,binding=self._plot_target(root,identity,manifest,profile,activation,db,plot_bound["plotId"])
                need(binding==plot_bound["binding"] and surface.resolve(task.get("body_id") or "",ctx["aliases"]) in (plot["knowledgeId"],note),409,"知识地块已变化")
            need(turn.action=="ask" or turn.questionLanguage is None,422,"出题语言仅用于新的独立核验问题")
            # Older clients and historical idempotency receipts retain the exact submission digest.
            omitted={k for k in ("cli","questionLanguage") if getattr(turn,k) is None}
            submission=c3.digest(turn.model_dump(mode="json",exclude=omitted))
            old=_get(db,uid,turn.requestKey)
            if old:
                need(old["profile"]==identity and old["submission"]==submission,409,"同一请求身份不得改变核验内容")
                if old["status"]=="accepted":
                    return self._view(manifest,uid,old,state,replayed=True),None
                if old["status"]=="failed":raise HTTPException(409,dict(code="evaluation-attempt-failed",message="本次核验未提交，原作答已保留。"))
                raise HTTPException(409,"该核验请求已使用或正在运行，请手动发起新请求检查结果")
            if surface.has(db,ATTEMPTS):
                # A prior process may have terminated after admission. Its
                # history/usage is not inferred; a new explicit request may
                # retry while old keys remain fenced.
                active_rows=db.execute(text(f"SELECT request_key,record,owner FROM {ATTEMPTS} WHERE task=:task AND status='active'"),dict(task=uid))
                for key,raw,owner in active_rows:
                    prev=json.loads(raw)
                    need(owner!=PROCESS or prev["attemptId"] not in ACTIVE,409,"该任务已有核验正在运行")
                    _store(db,uid,key,prev,status="interrupted",finishedAt=_now())
            attempt=str(uuid4())
            need(not task.get("e3PlotBound") or not turn.includeArtifact,422,"知识核验没有预置成果，只依据实际独立作答评分。")
            e4_projects.guard_evaluation(db,uid,task,include_artifact=turn.includeArtifact,action=turn.action)
            phase,index,_records,options=_sources(uid,attempt,task,state,turn)
            request=None
            if turn.cli:
                # Explicit CLI consent is never native authorization and never
                # authorizes a no-provider action or another task/domain.
                need(phase and all(v is None for v in (turn.scopeId,turn.grantId,turn.grantVersion)),422,
                     "CLI 与原生核验授权必须分离")
            if phase:
                ctx=library.context(self.home,root,db);target=_scope_target(db,ctx,task,uid)
                need(target["eligible"],403,target["reason"] or "当前资料禁止外发")
                if turn.cli:
                    config=turn.cli
                    need(self.cli_adapter is not None and any(
                        p["provider"]==config.provider and p["configured"] and config.model in p["models"]
                        for p in self.cli_providers()),409,"CLI 执行环境或模型未经过受信配置")
                    need(len(set(config.galaxyIds))==len(config.galaxyIds) and
                         set(config.galaxyIds)==set(target["galaxyIds"]),409,"核验所属领域已变化，请重新查看授权范围")
                    # Legacy direct-note targets require the exact note grant
                    # in the adapter. This route intentionally never transmits
                    # a raw note in order to evaluate a learning outcome.
                    need(not target["noteIds"],403,"原文关联任务暂不支持 CLI 核验；请使用授权原生核验")
                    plan=cli.Plan(provider=config.provider,model=config.model,galaxyIds=target["galaxyIds"],
                        noteIds=[],attemptId=attempt,idempotencyKey=turn.requestKey,taskId=uid,
                        criterionIndex=index,expectedRevision=turn.revision,phase=phase,
                        budget=proto.Budget(maxCalls=1,maxInputChars=config.maxInputChars,
                            maxOutputTokens=config.maxOutputTokens,timeoutSeconds=turn.timeoutSeconds,
                            maxFeeCents=None,allowPaid=config.allowPaid,
                            allowSubscriptionQuota=config.allowSubscriptionQuota),**options)
                    # No arbitrary runner/criterion/result is accepted from
                    # the browser. The adapter issues a one-use actual scope
                    # and grant bound to the exact server-side attempt.
                    # Authorization itself acquires the existing non-reentrant
                    # notes lock and may probe a provisioned executable. Keep
                    # the actual attempt reservation here, authorize separately.
                    request=plan
                else:
                    need(profile["mode"] in ("local","online") and profile["nativeTools"]=="supported",409,
                         "请先配置并实际验证任务适用的原生核验服务；不会回退到聊天评分")
                    turn=self.grants.assessment_input(turn,identity,profile,ctx,target)
                    need(turn.scopeId and turn.grantId and turn.grantVersion is not None,403,"请在 AI 服务设置启用向导后再开始核验。")
                    granted_notes,granted_galaxies=guide_scopes.allowed(turn.scopeId,identity,profile,ctx)
                    need(set(target["galaxyIds"])<=granted_galaxies and set(target["noteIds"])<=granted_notes,
                         403,"核验对象超出当前父范围")
                    grant=self.grants.guard(turn.grantId,identity,profile,ctx["policy"]["revision"],turn.scopeId,"learning-eval")
                    need(grant["purpose"]=="task" and grant["version"]==turn.grantVersion,409,"当前任务预算授权版本已变化")
                    cap=self.grants.cap(turn.grantId,identity,profile,ctx["policy"]["revision"],turn.scopeId,"learning-eval")
                    remaining=min(1_000_000,grant["maxInputChars"]-grant["inputChars"])
                    fee=None if grant["maxFeeCents"] is None else grant["maxFeeCents"]-grant["feeCents"]
                    need(remaining>0 and (fee is None or fee>=0),429,"任务核验预算已耗尽")
                    request=proto.Request(workspaceId=manifest["id"],profileInstanceId=manifest.get("profileInstanceId") or identity,
                        scopeId=turn.scopeId,grantId=turn.grantId,grantRevision=turn.grantVersion,
                        attemptId=attempt,idempotencyKey=turn.requestKey,taskId=uid,criterionIndex=index,
                        expectedRevision=turn.revision,phase=phase,provider=proto.Provider(
                            mode=profile["mode"],runnerId=native.RUNNER,model=guide_api.active_model(profile)),
                        budget=proto.Budget(maxCalls=1,maxInputChars=remaining,maxOutputTokens=cap,
                            timeoutSeconds=turn.timeoutSeconds,maxFeeCents=fee,allowPaid=grant["allowPaid"]),**options)
            record=dict(attemptId=attempt,profile=identity,submission=submission,
                 binding=request.binding() if isinstance(request,proto.Request) else submission,
                 status="active",phase=phase,expectedRevision=turn.revision,snapshot=c3.digest([task,state]),
                 startedAt=_now(),receiptId=None)
            if plot_bound:record["plotBound"]=plot_bound
            _schema(db)
            db.execute(text(f"INSERT INTO {ATTEMPTS} VALUES (:task,:key,:attempt,:record,:owner,'active')"),
                dict(task=uid,key=turn.requestKey,attempt=attempt,record=c3.canonical(record),owner=PROCESS))
            ACTIVE[attempt]=signal
            return None,(record,request,activation,identity)

    def _bind_cli(self,uid,turn,record,plan,request,activation,identity,signal):
        with self.locked(turn.path,write=True) as (root,current,manifest,profile,epoch,db):
            self.profile_guard(manifest,turn)
            old=_get(db,uid,turn.requestKey);task,state=_task_state(db,uid)
            need(current==identity and epoch==activation and old==record and old["status"]=="active"
                 and c3.digest([task,state])==record["snapshot"] and not signal.is_set(),409,
                 "核验任务已经取消或授权期间发生变化")
            ctx=library.context(self.home,root,db);target=_scope_target(db,ctx,task,uid)
            need(target["eligible"] and not target["noteIds"] and set(target["galaxyIds"])==set(plan.galaxyIds),
                 403,"核验所属领域或原文权限已变化")
            need(request.attemptId==plan.attemptId==record["attemptId"] and request.taskId==uid and
                 request.workspaceId==manifest["id"] and request.profileInstanceId==(manifest.get("profileInstanceId") or identity) and
                 request.provider.mode=="cli" and request.provider.model==plan.model and
                 self.cli_adapter._provider(request)==plan.provider and
                 all(getattr(request,k)==getattr(plan,k) for k in
                     ("idempotencyKey","expectedRevision","phase","criterionIndex","criterionDigest",
                      "questionId","questionDigest","answerId","answerDigest","answerMode","priorReceiptId",
                      "priorReceiptDigest","questionLanguage","evidence","budget")),409,"实际授权与核验任务不匹配")
            _notes,galaxies=guide_scopes.allowed(request.scopeId,identity,profile,ctx)
            need(not _notes and set(plan.galaxyIds)==galaxies,403,"CLI 授权范围与实际核验不匹配")
            return _store(db,uid,turn.requestKey,old,binding=request.binding(),
                          authorization=dict(scopeId=request.scopeId,grantId=request.grantId,
                                             grantVersion=request.grantRevision))

    def _close_failed_cli(self,request,identity):
        # If authorization succeeded but the task changed before binding or
        # dispatch, close only this exact one-use authorization. No receipt or
        # used budget is erased; accepted attempts remain queryable.
        if not isinstance(request,proto.Request) or request.provider.mode!="cli":return
        with guide_scopes.LOCK,self.grants.lock:
            grant=self.grants.rows.get(request.grantId)
            if not grant or grant.get("cliEvaluationBinding")!=request.binding() or grant["signature"][0]!=identity:return
            if not grant["revoked"]:
                grant["revoked"]=True;grant["version"]+=1
            scope=guide_scopes.SCOPES.get(request.scopeId)
            if scope and scope["identity"]==identity:scope["active"]=False

    def _loader(self,uid,turn,initial,request,activation):
        def load_attempt(db,root,ctx,actual):
            need(self.activation()==activation and actual.binding()==request.binding(),409,"核验任务范围已变化")
            record=_get(db,uid,turn.requestKey);task,state=_task_state(db,uid)
            need(record and record["attemptId"]==initial["attemptId"] and record["binding"]==request.binding()
                and record["status"]=="active" and c3.digest([task,state])==initial["snapshot"],409,"实际任务或核验回合已变化")
            target=_scope_target(db,ctx,task,uid)
            profile=guide_api.load_profile(self.home,guide_api.profile_id(root))
            if initial.get("plotBound"):
                bound=initial["plotBound"]
                _,plot,note,_,binding=self._plot_target(root,guide_api.profile_id(root),None,profile,activation,db,bound["plotId"],ctx)
                need(binding==bound["binding"] and surface.resolve(task.get("body_id") or "",ctx["aliases"]) in (plot["knowledgeId"],note),409,"知识地块已变化，旧评估结果不生效")
            allowed_notes,allowed_galaxies=guide_scopes.allowed(request.scopeId,guide_api.profile_id(root),profile,ctx)
            need(target["eligible"] and set(target["galaxyIds"])<=allowed_galaxies and set(target["noteIds"])<=allowed_notes,
                 403,"任务对象已超出授权")
            e4_projects.guard_evaluation(db,uid,task,include_artifact=turn.includeArtifact,action=turn.action)
            _,_,sources,options=_sources(uid,initial["attemptId"],task,state,turn)
            need(options["criterionDigest"]==request.criterionDigest and options["evidence"]==request.evidence,409,"原核验来源已经变化")
            live=proto.LiveAttempt(workspaceId=request.workspaceId,profileInstanceId=request.profileInstanceId,
                scopeId=request.scopeId,grantId=request.grantId,grantRevision=request.grantRevision,
                attemptId=request.attemptId,requestBinding=request.binding(),revision=state["revision"],
                state="active",scopeActive=True,evidenceCurrent=True)
            return live,sources
        return load_attempt

    def _commit(self,db,uid,turn,record,decision,usage,signal):
        live=_get(db,uid,turn.requestKey);task,state=_task_state(db,uid)
        need(live and live["attemptId"]==record["attemptId"] and live["status"]=="active" and
            c3.digest([task,state])==record["snapshot"] and not signal.is_set(),409,"实际核验已取消或变更")
        prepared=verification.Turn(revision=turn.revision,action=turn.action,target=turn.target,
             objection=turn.objection,mode=turn.mode,answer=turn.answer)
        receipt_id=usage.receiptId if usage else str(uuid4())
        receipt=None
        if decision:
            receipt=dict(id=receipt_id,attemptId=record["attemptId"],resultDigest=decision.resultDigest,
                         usedEvidence=[ref.model_dump(mode="json") for ref in decision.usedEvidence])
        def actual(schema,_context):
            need(decision is not None,409,"原生核验回执缺失")
            if schema is verification.Question:
                need(decision.question is not None,409,"未获得本次原生问题")
                return dict(question=decision.question)
            need(schema is verification.Assessment and decision.assessment is not None,409,"未获得本次原生评分")
            return decision.assessment
        if turn.action=="appeal":
            # Closely follow the existing correction semantics; no mere
            # forgetting or resource consultation ever calls this path.
            weekly.settle(db)
        state=verification.advance(db,uid,prepared,evaluated=actual,receipt=receipt)
        project_managed=e4_projects.managed(db,uid)
        if not project_managed:_effect(db,uid,task,state,turn)
        need(not signal.is_set(),409,"核验已取消，不写入")
        final=_store(db,uid,turn.requestKey,live,status="accepted",receiptId=receipt_id,
                     resultDigest=decision.resultDigest if decision else c3.digest([turn.action,turn.revision]),
                     usage=usage.model_dump(mode="json") if usage else None,resultRevision=state["revision"],
                     authorization=(dict(live["authorization"],grantVersion=self.grants.lookup(
                         live["authorization"]["grantId"],live["profile"])["version"]) if live.get("authorization") else None),
                     finishedAt=_now())
        if project_managed:
            e4_projects.apply_result(db,uid,task,state,turn.action,turn.objection)
            need(not signal.is_set(),409,"Project evaluation cancelled before commit")
        if turn.action in ("answer","appeal") and decision is not None:
            import e5_progress
            e5_progress.record_stage_events(db,self.home,self.active_workspace(turn.path),record["attemptId"],
                "assessment-corrected" if turn.action=="appeal" else "independent-verification",taskId=uid)
            need(not signal.is_set(),409,"Evaluation cancelled before stage event commit")
        return final,state

    def execute(self,path_uid,turn,signal=None,plot_bound=None):
        uid=path_uid;signal=signal or Event()
        replay,prepared=self._prepare(uid,turn,signal,plot_bound)
        if replay is not None:
            return replay
        record,request,activation,identity=prepared
        usage=None
        try:
            if isinstance(request,cli.Plan):
                plan=request
                need(not signal.is_set(),409,"核验已取消")
                request=self.cli_adapter.authorize(turn.path,plan)
                record=self._bind_cli(uid,turn,record,plan,request,activation,identity,signal)
            if request:
                loader=self._loader(uid,turn,record,request,activation)
                adapter=self.cli_adapter if request.provider.mode=="cli" else self.adapter
                need(adapter is not None,409,"核验执行方式已失效")
                outcome=adapter.evaluate(turn.path,request,loader,cancelled=signal)
                usage=outcome.usage
                final,state=adapter.finalize(turn.path,request,outcome,loader,
                    lambda db,decision,meter:self._commit(db,uid,turn,record,decision,meter,signal),cancelled=signal)
            else:
                with self.locked(turn.path,write=True) as (_root,current,manifest,_profile,epoch,db):
                    need(current==identity and epoch==activation,409,"核验工作区已变化")
                    final,state=self._commit(db,uid,turn,record,None,None,signal)
            # Feedback scheduling follows the actual accepted transaction only.
            root=self.active_workspace(turn.path)
            if guide_api.profile_id(root)==identity and activation==self.activation() and turn.action in ("answer","appeal"):
                reason="assessment-corrected" if turn.action=="appeal" else "verification-recorded"
                try:
                    report=e1_schedule.replan_on_change(root,self.database,reason,uid+":"+str(state["revision"]))
                    if report and report.get("status")!="not-authorized":state["planFeedback"]=report
                except Exception:
                    state["planFeedback"]=dict(status="failed",reason=reason)
            manifest=json.loads((root/"universe.json").read_text("utf8"))
            need(guide_api.profile_id(root)==identity,409,"核验记录已提交，工作区目前已变化")
            return self._view(manifest,uid,final,state)
        except HTTPException as exc:
            self._close_failed_cli(request,identity)
            meter=getattr(exc,"usage",None) or usage
            if meter:
                usage=meter
            terminal_failed=False
            try:
                with self.locked(turn.path,write=True) as (_root,current,_manifest,_profile,_epoch,db):
                    old=_get(db,uid,turn.requestKey)
                    if current==identity and old and old["attemptId"]==record["attemptId"] and old["status"] in ("active","cancelled"):
                        failure_status="cancelled" if signal.is_set() or old["status"]=="cancelled" else "failed"
                        _store(db,uid,turn.requestKey,old,status=failure_status,
                               usage=usage.model_dump(mode="json") if usage else None,finishedAt=_now())
                        terminal_failed=failure_status=="failed"
            except HTTPException:
                terminal_failed=False
            if terminal_failed and not isinstance(exc,verification.ExplanationEvidenceConflict):
                detail=dict(code="evaluation-attempt-failed",message="本次核验未提交，原作答已保留。")
                if usage:detail.update(attemptId=record["attemptId"],usage=usage.model_dump(mode="json"))
                raise HTTPException(exc.status_code,detail) from None
            if usage:
                detail=dict(message=exc.detail if isinstance(exc.detail,str) else "核验未提交",
                            attemptId=record["attemptId"],usage=usage.model_dump(mode="json"))
                if isinstance(exc,verification.ExplanationEvidenceConflict):
                    detail["code"]=exc.code
                    if terminal_failed:detail["retryFresh"]=True
                raise HTTPException(exc.status_code,detail) from None
            if isinstance(exc,verification.ExplanationEvidenceConflict):
                raise HTTPException(exc.status_code,dict(code=exc.code,message=exc.detail,**({"retryFresh":True} if terminal_failed else {}))) from None
            raise
        finally:
            with LOCK:
                ACTIVE.pop(record["attemptId"],None)

    def cancel(self,uid,turn):
        with self.locked(turn.path,write=True) as (_root,identity,manifest,_profile,_activation,db):
            self.profile_guard(manifest,turn)
            record=_get(db,uid,turn.requestKey)
            need(record and record["profile"]==identity,404,"本工作区无指定核验请求")
            if record["status"]=="active":
                signal=ACTIVE.get(record["attemptId"])
                if signal:signal.set()
                record=_store(db,uid,turn.requestKey,record,status="cancelled",finishedAt=_now())
            return self.envelope(manifest,uid,attemptId=record["attemptId"],status=record["status"])

    def routes(self,authorize):
        api=APIRouter(prefix="/api/v2/learning/evaluation",route_class=guide_api.RedactedRoute)

        @api.get("/plots/{plot_id}")
        def plot_info(plot_id:str,path:str,request:HttpRequest,origin:str|None=Header(None),x_session:str=Header()):
            authorize(origin=origin or f"{request.url.scheme}://{request.url.netloc}",x_session=x_session)
            return self.plot_info(path,plot_id)

        @api.post("/plots/{plot_id}/start",dependencies=[Depends(authorize)])
        async def plot_start(plot_id:str,data:PlotStart,request:HttpRequest):
            signal=Event()
            worker=asyncio.create_task(asyncio.to_thread(self.start_plot,plot_id,data,signal))
            try:
                while not worker.done():
                    if await request.is_disconnected():signal.set()
                    await asyncio.sleep(.04)
                return await worker
            finally:
                if not worker.done():signal.set()

        @api.get("/tasks/{uid}")
        def inspect(uid:str,path:str,request:HttpRequest,origin:str|None=Header(None),x_session:str=Header()):
            # Browser same-origin GET normally lacks Origin; authenticate
            # against the actual trusted local Host and session header.
            authorize(origin=origin or f"{request.url.scheme}://{request.url.netloc}",x_session=x_session)
            return self.inspect(path,uid)

        @api.post("/tasks/{uid}/turn",dependencies=[Depends(authorize)])
        async def turn(uid:str,data:Turn,request:HttpRequest):
            signal=Event()
            worker=asyncio.create_task(asyncio.to_thread(self.execute,uid,data,signal))
            try:
                while not worker.done():
                    if await request.is_disconnected():
                        signal.set()
                    await asyncio.sleep(.04)
                return await worker
            finally:
                if not worker.done():signal.set()

        @api.post("/tasks/{uid}/cancel",dependencies=[Depends(authorize)])
        def cancel(uid:str,data:Cancel):
            return self.cancel(uid,data)
        return api


def router(home,active_workspace,database,authorize,grants,activation=None,cli_adapter=None):
    return Service(home,active_workspace,database,grants,activation,cli_adapter).routes(authorize)
