"""S10 session/task authorization. This is a call budget, never a write grant.

In-memory grants are intentionally invalid after process restart. Scope, profile,
workspace activation and policy revision bind each grant. Every admitted upstream
request reserves its full wire-character cost and output cap; unknown provider
fees with a finite bound fail before sending. No prompt, key or source retained.
"""
from threading import RLock
from time import monotonic,time
from typing import Literal
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel,ConfigDict,Field
import budget,guide_scopes,notes,library_api
from s10_action_receipts import Receipts

Capability=Literal["chat","skill-preview","relation-draft","domain-draft","knowledge-expand","memory-read","learning-eval","plan-preview"]

class Create(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    path:str
    scopeId:str|None=Field(default=None,max_length=160)
    conversationId:str|None=Field(default=None,max_length=160)
    purpose:Literal["conversation","task"]
    maxCalls:int=Field(ge=1,le=256)
    maxInputChars:int=Field(ge=100,le=2_000_000)
    maxOutputTokens:int=Field(ge=1,le=200_000)
    maxFeeCents:int|None=Field(default=None,ge=0,le=100_000_000)
    ttlSeconds:int=Field(ge=30,le=8*3600)
    allowPaid:bool=False
    capabilities:list[Capability]=Field(min_length=1,max_length=8)
    assessmentReuse:Literal["scoped-session"]|None=None

class Query(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    path:str

class DirectStatus(Query):
    conversationId:str|None=Field(default=None,max_length=160)

class DirectEnable(DirectStatus):
    previousFeeCap:int|None=Field(default=None,ge=0,le=100000000,strict=True)
    enableId:str=Field(min_length=16,max_length=80)
    previousId:str|None=Field(default=None,max_length=160)
    expectedRevision:int
    allowPaid:bool
    maxFeeCents:int|None=Field(default=None,ge=0,le=100000000)

class Revoke(Query):
    version:int=Field(ge=1)

class AssessmentResume(Query):
    scopeId:str=Field(min_length=1,max_length=160)
    version:int=Field(ge=1)

class Service:
    def __init__(self,home,active_workspace,database,activation):
        self.home=home;self.active_workspace=active_workspace;self.database=database;self.activation=activation
        self.lock=RLock();self.rows={};self.direct_slots={};self.native_receipts=Receipts()
    def validate_scope(self,scope_id,identity,profile,ctx,*,transport="native"):
        if scope_id is None:return None
        import surface_layout
        with guide_scopes.LOCK:
            row,chain=guide_scopes.get_scope(scope_id,identity,profile,ctx)
            if any(s.get("transport","native")!=transport for s in chain):
                raise HTTPException(403,"Scope transport mismatch")
            if row["parentId"] or not all(g in ctx["sky"] and ctx["sky"][g].get("kind")=="星系" and surface_layout.active_body(g,ctx["sky"]) for g in row["galaxyIds"]):
                raise HTTPException(409,"授权父范围不存在、失效或已归档")
            return row
    def assessment_scope(self,r,identity,profile,ctx):
        """Only a new explicit R05 opt-in may be re-associated, never a legacy task."""
        if r.get("assessmentReuse")!="scoped-session":return None
        row=self.validate_scope(r["scopeId"],identity,profile,ctx)
        if not row.get("explicitNoteSelection") or row["galaxyIds"]!=r["assessmentGalaxies"] or row["noteIds"]!=r["assessmentNotes"]:
            raise HTTPException(409,"评估会话授权范围已变化")
        live_notes,galaxies=guide_scopes.allowed(row["id"],identity,profile,ctx)
        permitted=library_api.policy_for(ctx["policy"],galaxies)
        if set(r["assessmentNotes"])!=live_notes or not permitted["read"] or not permitted["send"]:
            raise HTTPException(409,"评估会话资料范围已变化")
        for uid in live_notes:
            actual=library_api.info(ctx,uid)
            if not actual["shareEligible"] or not set(actual["galaxyIds"])<=galaxies:
                raise HTTPException(409,"评估会话资料权限已变化")
        return row

    def policy(self,identity,profile):
        import guide_api
        cfg=guide_api.load_profile(self.home,identity)
        policy=cfg.get("directPolicy")
        if not isinstance(policy,dict) or policy.get("revision")!=profile.get("revision") or cfg["revision"]!=profile["revision"]:
            return cfg,None
        return cfg,policy

    def direct_charge(self,r,identity,profile,cost,cap,fee,charge):
        cfg,pol=self.policy(identity,profile)
        if not pol or not pol["enabled"] or pol["generation"]!=r["generation"]:
            raise HTTPException(409,"直接向导已关闭或服务已变更，未发送。")
        now=int(time())
        if now>=pol["start"]+3600:
            pol.update(start=now,calls=0,chars=0,tokens=0)
        if pol["calls"]+1>12 or pol["chars"]+cost>100000 or pol["tokens"]+cap>24000:
            raise HTTPException(429,"本小时的模型用量已达上限；稍后自动恢复，无需重新启用。")
        if pol["feeCap"] is not None and (fee is None or pol["fee"]+fee>pol["feeCap"]):
            raise HTTPException(429,"无法核算费用或累计金额已到上限，未发送；请在 AI 服务设置中查看。")
        charge()
        pol.update(calls=pol["calls"]+1,chars=pol["chars"]+cost,tokens=pol["tokens"]+cap,fee=pol["fee"]+(fee or 0),unknown=pol.get("unknown",False) or fee is None)
        import guide_api
        guide_api.save_profile(self.home,identity,cfg)

    def fee(self,profile):
        return budget.amount(profile["mode"].upper()+"_FEE","0" if profile["mode"]=="local" else "")
    def signature(self,identity,profile,policy_revision):
        return (identity,self.activation(),guide_scopes.config_key(profile),policy_revision)
    def state(self,r,signature):
        if r["revoked"]:return "revoked"
        if monotonic()>=r["deadline"]:return "expired"
        if r["signature"]!=signature:return "scope-changed"
        return "active"
    def view(self,r,signature):
        remaining=dict(calls=r["maxCalls"]-r["calls"],inputChars=r["maxInputChars"]-r["inputChars"],outputTokens=r["maxOutputTokens"]-r["outputTokens"],feeCents=None if r["maxFeeCents"] is None else r["maxFeeCents"]-r["feeCents"])
        state=self.state(r,signature)
        if signature is not None and r.get("transport","native")=="native":
            import guide_api
            cfg=guide_api.load_profile(self.home,signature[0]);pol=cfg.get("directPolicy") or {}
            if state=="active" and (r.get("direct") or r.get("directLedger") or cfg.get("directRequested")):
                if not pol.get("enabled") or r.get("generation")!=pol.get("generation") or not (r.get("direct") or r.get("directLedger")):
                    state="scope-changed"
        if signature is not None and (r.get("direct") or r.get("directLedger")):
            if pol.get("generation")==r.get("generation"):
                if time()<pol["start"]+3600:
                    for k,source,limit in (("calls","calls",12),("inputChars","chars",100000),("outputTokens","tokens",24000)):
                        remaining[k]=max(0,min(remaining[k],limit-pol[source]))
                if pol["feeCap"] is not None:remaining["feeCents"]=max(0,pol["feeCap"]-pol["fee"])
        return {"id":r["id"],"version":r["version"],"state":state,"purpose":r["purpose"],
            "scopeId":r["scopeId"],"conversationId":r["conversationId"],"profileRevision":r["signature"][2][0],
            "model":r.get("cliModel",r["signature"][2][2]),"mode":r["signature"][2][1],"transport":r.get("transport","native"),"expiresAt":r["expiresAt"],
            "capabilities":list(r["capabilities"]),"allowPaid":r["allowPaid"],"feeUnknown":r["feeUnknown"],
            "direct":bool(r.get("direct")),"assessmentReuse":r.get("assessmentReuse"),"limits":(
                {k:r[k] for k in ("maxCalls","maxInputChars","maxOutputTokens","maxFeeCents","ttlSeconds")}
                if r.get("assessmentReuse")=="scoped-session" or r.get("direct") else None),
            "outputPerCall":r["outputPerCall"],"remaining":remaining}
    def lookup(self,uid,identity):
        r=self.rows.get(uid)
        if not r or r["signature"][0]!=identity:raise HTTPException(403,"任务预算授权不存在或不属于当前工作区")
        return r
    def guard(self,uid,identity,profile,policy_revision,scope_id,capability,conversation_id=None,*,transport="native",model=None):
        with self.lock:
            r=self.lookup(uid,identity);signature=self.signature(identity,profile,policy_revision)
            if r.get("transport","native")!=transport or (transport!="native" and r.get("cliModel")!=model):
                raise HTTPException(403,"Grant transport or model mismatch")
            if transport=="native":
                _,pol=self.policy(identity,profile)
                if r.get("direct"):
                    if not pol or not pol["enabled"] or pol["generation"]!=r["generation"]:raise HTTPException(409,"向导已关闭或服务已更改。")
                elif pol is not None or profile.get("directRequested"):
                    # Explicit advanced native tasks can be newly authorized in
                    # the active generation only; never revive pre-opt-in grants.
                    if not pol or not pol["enabled"] or pol.get("preparing") or not r.get("directLedger") or r.get("generation")!=pol["generation"]:
                        raise HTTPException(403,"向导已关闭或旧任务授权已失效；不能继续调用模型。")
            if self.state(r,signature)!="active":raise HTTPException(409,"会话或任务授权已撤回、到期或范围变化")
            if r["scopeId"]!=scope_id or capability not in r["capabilities"] or r["conversationId"] is not None and r["conversationId"]!=conversation_id:
                raise HTTPException(403,"授权范围或能力不匹配")
            if profile["mode"]=="online" and not r["allowPaid"]:raise HTTPException(403,"在线请求未授权费用")
            return r
    def cap(self,uid,identity,profile,policy_revision,scope_id,capability,conversation_id=None):
        with self.lock:
            r=self.guard(uid,identity,profile,policy_revision,scope_id,capability,conversation_id)
            if r["calls"]>=r["maxCalls"] or r["outputTokens"]+r["outputPerCall"]>r["maxOutputTokens"]:
                raise HTTPException(429,"会话或任务调用/输出预算已耗尽")
            return r["outputPerCall"]
    def admit(self,uid,identity,profile,policy_revision,scope_id,capability,conversation_id,cost,cap,charge):
        """Run within caller's existing scope/material guard and canonical lock.
        Reserve after global fee guard succeeds, before request can leave.
        """
        if type(cost) is not int or cost<0 or type(cap) is not int or cap<1:raise HTTPException(422,"无效调用计量")
        with self.lock:
            r=self.guard(uid,identity,profile,policy_revision,scope_id,capability,conversation_id)
            fee=self.fee(profile)
            if r["calls"]>=r["maxCalls"] or r["inputChars"]+cost>r["maxInputChars"] or cap>r["outputPerCall"] or r["outputTokens"]+cap>r["maxOutputTokens"]:
                raise HTTPException(429,"会话或任务调用、输入或输出预算不足，未发送")
            if r["maxFeeCents"] is not None and (fee is None or r["feeCents"]+fee>r["maxFeeCents"]):
                raise HTTPException(429,"费用未知或授权预算不足，未发送")
            if r.get("direct") or r.get("directLedger"):self.direct_charge(r,identity,profile,cost,cap,fee,charge)
            else:charge()
            r["calls"]+=1;r["inputChars"]+=cost;r["outputTokens"]+=cap
            if fee is None:r["feeUnknown"]=True
            else:r["feeCents"]+=fee
            r["version"]+=1
            return self.view(r,self.signature(identity,profile,policy_revision))
    def receipt(self,uid,identity,profile,policy_revision,scope_id,capability,conversation_id=None):
        with self.lock:
            r=self.guard(uid,identity,profile,policy_revision,scope_id,capability,conversation_id)
            return self.view(r,self.signature(identity,profile,policy_revision))
    def direct_map(self,path,identity,profile,ctx,gids):
        """Internal candidate-only lease for one explicitly selected graph."""
        with self.lock:
            _,pol=self.policy(identity,profile)
            if not pol or not pol["enabled"] or pol.get("preparing"):
                raise HTTPException(403,"请在 AI 服务设置启用向导。")
            if profile["nativeTools"]!="supported":raise HTTPException(409,"当前模型不支持知识拓展。")
            fee=self.fee(profile)
            active_window=time()<pol["start"]+3600
            calls=12-pol["calls"] if active_window else 12
            chars=100000-pol["chars"] if active_window else 100000
            tokens=24000-pol["tokens"] if active_window else 24000
            if calls<2 or chars<1 or tokens<4000:raise HTTPException(429,"本小时模型用量已达上限，稍后自动恢复。")
            remain=None if pol["feeCap"] is None else pol["feeCap"]-pol["fee"]
            if remain is not None and (fee is None or fee*2>remain):raise HTTPException(429,"价格未知或剩余金额不足，未发送。")
            if len(self.rows)>=1000:raise HTTPException(429,"本地任务过多，请重启，已使用额度保留。")
            scope=guide_scopes.create(guide_scopes.ScopeRequest(path=path,label="所选知识图",galaxyIds=gids,noteIds=[],maxCalls=2,maxInputChars=chars),identity,profile,ctx)
            raw,_=guide_scopes.get_scope(scope["id"],identity,profile,ctx)
            raw.update(directBlank=True,directGeneration=pol["generation"])
            deadline=min(raw["expires"],monotonic()+300)
            r=dict(id=str(uuid4()),scopeId=scope["id"],conversationId=None,purpose="task",maxCalls=2,maxInputChars=chars,maxOutputTokens=4000,maxFeeCents=pol["feeCap"],ttlSeconds=300,allowPaid=profile["mode"]=="online",capabilities=("knowledge-expand",),direct=True,generation=pol["generation"],version=1,signature=self.signature(identity,profile,ctx["policy"]["revision"]),deadline=deadline,expiresAt=int(time()+deadline-monotonic()),revoked=False,calls=0,inputChars=0,outputTokens=0,feeCents=0,feeUnknown=fee is None,outputPerCall=2000)
            self.rows[r["id"]]=r
            return r

    def direct_assessment(self,path,identity,profile,ctx,target):
        """Only called by actual E3/E6 task resolver under canonical locks.
        No browser-supplied source identifiers, no note text in the provider wire.
        """
        _,pol=self.policy(identity,profile)
        if not pol or not pol["enabled"] or pol.get("preparing"):raise HTTPException(403,"请在 AI 服务设置启用向导后再开始核验。")
        if profile["nativeTools"]!="supported":raise HTTPException(409,"此模型不能进行独立核验，请选择支持原生工具调用的模型。")
        if not target["eligible"]:raise HTTPException(403,"当前知识依据已失效或不允许外发。")
        fee=self.fee(profile)
        if pol["feeCap"] is not None and (fee is None or pol["fee"]+fee>pol["feeCap"]):raise HTTPException(429,"无法核算费用或金额已到上限，未发送。")
        if len(self.rows)>=1000:raise HTTPException(429,"本次服务任务过多，请重启；用量保持。")
        scope=guide_scopes.create(guide_scopes.ScopeRequest(path=path,label="当前核验对象",galaxyIds=target["galaxyIds"],noteIds=target["noteIds"],maxCalls=1,maxInputChars=100000),identity,profile,ctx)
        raw,_=guide_scopes.get_scope(scope["id"],identity,profile,ctx)
        raw.update(directBlank=True,directGeneration=pol["generation"],directAssessment=True)
        signature=self.signature(identity,profile,ctx["policy"]["revision"])
        deadline=min(raw["expires"],monotonic()+300)
        r=dict(id=str(uuid4()),scopeId=scope["id"],conversationId=None,purpose="task",maxCalls=1,maxInputChars=100000,maxOutputTokens=2000,maxFeeCents=pol["feeCap"],ttlSeconds=300,allowPaid=profile["mode"]=="online",capabilities=("learning-eval",),direct=True,directAssessment=True,generation=pol["generation"],version=1,signature=signature,deadline=deadline,expiresAt=int(time()+deadline-monotonic()),revoked=False,calls=0,inputChars=0,outputTokens=0,feeCents=0,feeUnknown=fee is None,outputPerCall=2000)
        self.rows[r["id"]]=r
        return r

    def assessment_input(self,data,identity,profile,ctx,target):
        _,pol=self.policy(identity,profile)
        if pol and pol["enabled"]:
            if any(getattr(data,k) is not None for k in ("scopeId","grantId","grantVersion")):
                raise HTTPException(403,"当前向导已启用，请直接开始核验；不使用旧授权。")
            r=self.direct_assessment(data.path,identity,profile,ctx,target)
            return data.model_copy(update={"scopeId":r["scopeId"],"grantId":r["id"],"grantVersion":r["version"]})
        if pol is not None or profile.get("directRequested"):raise HTTPException(403,"向导已关闭；请在 AI 服务设置启用。")
        return data

    def create_cli(self,data,identity,profile,ctx,*,transport,model,goal):
        """Trusted host entry only: no public transport selector on native grant route."""
        if data.assessmentReuse is not None or transport not in ("codex-cli","claude-cli") or goal not in ("expand","draft","evaluation") or not data.scopeId or data.purpose!="task" or data.maxCalls!=1 or not data.allowPaid or data.maxFeeCents is not None or data.conversationId is not None:
            raise HTTPException(422,"External usage requires an explicit single-task grant")
        allowed={"learning-eval"} if goal=="evaluation" else {"skill-preview","domain-draft","knowledge-expand"}
        if set(data.capabilities)-allowed or (goal=="evaluation" and set(data.capabilities)!=allowed) or len(set(data.capabilities))!=len(data.capabilities):
            raise HTTPException(403,"Unsupported CLI capability")
        with self.lock:
            self.validate_scope(data.scopeId,identity,profile,ctx,transport=transport)
            for k,r in list(self.rows.items()):
                if monotonic()>r["deadline"]+3600:self.rows.pop(k,None)
            if len(self.rows)>=1000:raise HTTPException(429,"Grant limit reached")
            signature=self.signature(identity,profile,ctx["policy"]["revision"])
            r={**data.model_dump(exclude={"path","ttlSeconds"}),"id":str(uuid4()),"version":1,"signature":signature,
                "transport":transport,"cliModel":model,"cliGoal":goal,"capabilities":tuple(data.capabilities),"deadline":monotonic()+data.ttlSeconds,
                "expiresAt":int(time()+data.ttlSeconds),"revoked":False,"calls":0,"inputChars":0,"outputTokens":0,"feeCents":0,
                "feeUnknown":True,"outputPerCall":min(4096,data.maxOutputTokens)}
            self.rows[r["id"]]=r
            return self.view(r,signature)

    def routes(self,authorize,usage=None):
        import guide_api
        api=APIRouter(prefix="/api/v2/agent/grants",route_class=guide_api.RedactedRoute)
        def context(path):
            root=self.active_workspace(path); identity=guide_api.profile_id(root);profile=guide_api.load_profile(self.home,identity)
            policy=library_api.load_policy(self.home,root)
            return root,identity,profile,policy["revision"]
        @api.post("",dependencies=[Depends(authorize)])
        def create(data:Create):
            with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,self.lock:
                root,identity,profile,revision=context(data.path);guide_api.check_call(profile,data.allowPaid)
                _,pol=self.policy(identity,profile)
                managed=pol is not None or profile.get("directRequested")
                if managed and (not pol or not pol["enabled"] or pol.get("preparing")):
                    raise HTTPException(403,"向导尚未启用或已关闭；不能建立新的在线任务授权。")
                if len(set(data.capabilities))!=len(data.capabilities):raise HTTPException(422,"能力重复")
                if data.purpose=="conversation" and any(c!="chat" and c!="memory-read" for c in data.capabilities):
                    raise HTTPException(422,"会话授权仅适用于对话和明确记忆使用")
                assessment_row=None
                if data.scopeId is not None:
                    with self.database(root).begin() as db:
                        ctx=library_api.context(self.home,root,db)
                        row=self.validate_scope(data.scopeId,identity,profile,ctx)
                        if data.assessmentReuse:
                            if (data.purpose!="task" or data.capabilities!=["learning-eval"] or data.conversationId is not None
                                    or profile["nativeTools"]!="supported" or not row.get("explicitNoteSelection")
                                    or not (row["galaxyIds"] or row["noteIds"])):
                                raise HTTPException(422,"评估会话需独立选择原生学习评估能力、星系或明确资料")
                            if data.maxCalls>row["maxCalls"]-row["calls"] or data.maxInputChars>row["maxInputChars"]-row["chars"]:
                                raise HTTPException(422,"评估会话预算不得扩大当前资料范围")
                            assessment_row={"assessmentReuse":data.assessmentReuse,"scopeId":data.scopeId,
                                            "assessmentGalaxies":list(row["galaxyIds"]),"assessmentNotes":list(row["noteIds"])}
                            self.assessment_scope(assessment_row,identity,profile,ctx)
                if data.assessmentReuse and assessment_row is None:
                    raise HTTPException(422,"缺少明确评估会话范围")
                if any(c in ("domain-draft","relation-draft","knowledge-expand","skill-preview","plan-preview") for c in data.capabilities):
                    if profile["nativeTools"]!="supported" or not data.scopeId:raise HTTPException(409,"需已验证原生工具与明确范围")
                if data.maxOutputTokens<data.maxCalls:raise HTTPException(422,"输出预算不足以分配每次调用上限")
                fee=self.fee(profile)
                if data.maxFeeCents is not None and (fee is None or fee>data.maxFeeCents):raise HTTPException(429,"费用未知或不足，不创建有限付费预算授权")
                for k,r in list(self.rows.items()):
                    if monotonic()>r["deadline"]+3600:self.rows.pop(k,None)
                if len(self.rows)>=1000:raise HTTPException(429,"授权记录数已达上限")
                r={**data.model_dump(exclude={"path","ttlSeconds"}),"id":str(uuid4()),"version":1,"signature":self.signature(identity,profile,revision),
                    "capabilities":tuple(data.capabilities),"deadline":monotonic()+data.ttlSeconds,"expiresAt":int(time()+data.ttlSeconds),
                    "revoked":False,"calls":0,"inputChars":0,"outputTokens":0,"feeCents":0,"feeUnknown":fee is None,
                    "outputPerCall":min(4096,data.maxOutputTokens//data.maxCalls)}
                if managed:
                    # This is still an explicitly selected advanced scope, not
                    # an ordinary direct-empty task. Share the durable ledger.
                    r.update(directLedger=True,generation=pol["generation"],outputPerCall=min(r["outputPerCall"],2000))
                if assessment_row:
                    r.update(assessment_row,ttlSeconds=data.ttlSeconds)
                    r["deadline"]=min(r["deadline"],row["expires"])
                    r["expiresAt"]=int(time()+max(0,r["deadline"]-monotonic()))
                self.rows[r["id"]]=r
                return self.view(r,r["signature"])
        # Durable opt-in is local to this workspace and service revision. Sessions receive
        # ephemeral empty scopes; the durable fee ledger and hourly limits never reset on reload.
        def direct_view(row,signature,ctx):
            receipt=self.view(row,signature)
            scope=None
            if receipt["state"]=="active":
                try:scope=guide_scopes.get(row["scopeId"],signature[0],guide_api.load_profile(self.home,signature[0]),ctx)
                except HTTPException:receipt["state"]="scope-changed"
            fields=("scopeId","conversationId","purpose","maxCalls","maxInputChars","maxOutputTokens","maxFeeCents","ttlSeconds","allowPaid","capabilities")
            return dict(grant=dict(receipt=receipt,approved={k:row[k] for k in fields}),scope=scope,preparing=row.get("preparing",False))

        def lease(data,identity,p,rev,ctx,pol):
            import c3_changes as c3
            key=(identity,self.activation(),data.conversationId);sig=self.signature(identity,p,rev)
            old=self.rows.get(self.direct_slots.get(key))
            if old and old.get("generation")==pol["generation"] and self.state(old,sig)=="active":
                try:guide_scopes.get_scope(old["scopeId"],identity,p,ctx);return old
                except HTTPException as exc:
                    # Never circumvent a deliberate scope revoke.
                    if exc.status_code!=410 and monotonic()<old["deadline"]:raise
            if len(self.rows)>=1000:raise HTTPException(429,"会话过多，请重启本地服务；累计预算保留。")
            if not library_api.policy_for(ctx["policy"],set())["send"]:raise HTTPException(403,"当前工作区禁止模型外发。")
            sc=guide_scopes.create(guide_scopes.ScopeRequest(path=data.path,label="直接向导",galaxyIds=[],noteIds=[],maxCalls=12,maxInputChars=100000),identity,p,ctx)
            raw,_=guide_scopes.get_scope(sc["id"],identity,p,ctx);raw.update(directBlank=True,directGeneration=pol["generation"])
            seconds=max(1,min(3600,pol["start"]+3600-time())) if time()<pol["start"]+3600 else 3600
            deadline=min(raw["expires"],monotonic()+seconds)
            row=dict(id=str(uuid4()),scopeId=sc["id"],conversationId=data.conversationId,purpose="conversation",maxCalls=12,maxInputChars=100000,maxOutputTokens=24000,maxFeeCents=pol["feeCap"],ttlSeconds=3600,allowPaid=p["mode"]=="online",capabilities=("chat",),direct=True,generation=pol["generation"],version=1,signature=sig,deadline=deadline,expiresAt=int(time()+deadline-monotonic()),revoked=False,calls=0,inputChars=0,outputTokens=0,feeCents=0,feeUnknown=self.fee(p) is None,outputPerCall=2000,preparing=bool(pol.get("preparing")))
            if p["nativeTools"]=="supported":
                row.update(purpose="task",capabilities=("chat","skill-preview","domain-draft","knowledge-expand"))
                raw.update(changeActions=["domain"],changePolicyRevision=c3.load_policy(self.home,Path(data.path).resolve())["revision"],changeRevision=1)
            self.rows[row["id"]]=row;self.direct_slots[key]=row["id"];return row

        @api.post("/direct/status",dependencies=[Depends(authorize)])
        def direct_status(data:DirectStatus):
            with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,self.lock:
                root,identity,p,rev=context(data.path);_,pol=self.policy(identity,p)
                if not pol or not pol["enabled"]:return {"grant":None,"scope":None}
                if pol.get("preparing") and not any(x.get("generation")==pol["generation"] and x.get("preparing") for x in self.rows.values()):
                    # Restart during capability detection: keep paid reservations; do not resend.
                    pol["preparing"]=False;p["directPolicy"]=pol;guide_api.save_profile(self.home,identity,p)
                with self.database(root).begin() as db:ctx=library_api.context(self.home,root,db)
                return direct_view(lease(data,identity,p,rev,ctx,pol),self.signature(identity,p,rev),ctx)

        @api.post("/direct/enable",dependencies=[Depends(authorize)])
        def enable_direct(data:DirectEnable):
            import c3_changes as c3
            import ai
            with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,self.lock:
                root,identity,p,rev=context(data.path);guide_api.check_call(p,data.allowPaid)
                if p["revision"]!=data.expectedRevision:raise HTTPException(409,"服务配置已变化，请重新查看配置。")
                sig=self.signature(identity,p,rev);_,old=self.policy(identity,p)
                with self.database(root).begin() as db:ctx=library_api.context(self.home,root,db)
                if not library_api.policy_for(ctx["policy"],set())["send"]:raise HTTPException(403,"当前工作区禁止模型外发。")
                if any(r["signature"]==sig and self.state(r,sig)=="active" and not r.get("direct") and r["maxFeeCents"] is not None and (data.maxFeeCents is None or data.maxFeeCents>r["maxFeeCents"]-r["feeCents"]) for r in self.rows.values()):
                    raise HTTPException(409,"已有较低的手动费用限制；请保留剩余额度，不能用新启用方式取消该限制。")
                if old and old["enabled"]:
                    if old["feeCap"]!=data.maxFeeCents:raise HTTPException(409,"当前费用上限已保留。如需更改，请先关闭向导。")
                    return direct_view(lease(data,identity,p,rev,ctx,old),sig,ctx)
                if old and old.get("lastEnable")==data.enableId:raise HTTPException(409,"这是已关闭的旧请求，未重新启用。")
                preference=p.get("directFeeCap")
                if preference is not None and (data.maxFeeCents is None or data.maxFeeCents>preference) and data.previousFeeCap!=preference:
                    raise HTTPException(409,"已保留先前设置的金额上限，请先在费用设置中明确修改。")
                if preference!=data.maxFeeCents or not p.get("directRequested"):
                    p.update(directRequested=True,directFeeCap=data.maxFeeCents);guide_api.save_profile(self.home,identity,p)
                fee=self.fee(p)
                if data.maxFeeCents is not None and fee is None:raise HTTPException(429,"该服务没有配置可核算的单次价格，不能保证你设置的金额上限；已保留上限，未发起调用。")
                if data.maxFeeCents is not None and (old or {}).get("unknown"):raise HTTPException(429,"以往调用包含未知费用，无法保证所设累计金额上限，未发送。")
                if data.maxFeeCents is not None and fee+(old or {}).get("fee",0)>data.maxFeeCents:raise HTTPException(429,"累计费用将超过所设上限，未调用。")
                needs_probe=p["nativeTools"]=="untested" and usage is not None
                pol=dict(old or {"start":int(time()),"calls":0,"chars":0,"tokens":0,"fee":0})
                pol.update(enabled=True,revision=p["revision"],generation=str(uuid4()),lastEnable=data.enableId,feeCap=data.maxFeeCents,preparing=needs_probe)
                p["directPolicy"]=pol;guide_api.save_profile(self.home,identity,p)
                row=lease(data,identity,p,rev,ctx,pol);raw,_=guide_scopes.get_scope(row["scopeId"],identity,p,ctx)
            try:
                if needs_probe:
                    msg=guide_api.message(p,prompt="Reply OK",allowPaid=data.allowPaid,maxOutputTokens=128)
                    def reserve(chars,cap):
                        with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,self.lock:
                            rr,ii,pp,vv=context(data.path)
                            if ii!=identity or self.signature(ii,pp,vv)!=sig:raise HTTPException(409,"启用期间配置已变化")
                            with self.database(rr).begin() as db:cc=library_api.context(self.home,rr,db)
                            self.admit(row["id"],ii,pp,vv,raw["id"],"chat",data.conversationId,chars,cap,lambda:guide_scopes.admit(raw["id"],None,msg.prompt,lambda _:chars,ii,pp,cc,lambda:usage(self.home,msg)))
                    outcome=ai.probe(msg,"native-tools",provider=(p["address"],p["key"]),reserve=reserve)
                with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,self.lock:
                    rr,ii,pp,vv=context(data.path)
                    if ii!=identity or self.signature(ii,pp,vv)!=sig:raise HTTPException(409,"启用期间工作区或配置已变化")
                    self.guard(row["id"],ii,pp,vv,raw["id"],"chat",data.conversationId)
                    with self.database(rr).begin() as db:cc=library_api.context(self.home,rr,db)
                    raw,_=guide_scopes.get_scope(row["scopeId"],ii,pp,cc)
                    if needs_probe:pp["nativeTools"]=outcome["status"]
                    pp["directPolicy"]["preparing"]=False;guide_api.save_profile(self.home,ii,pp)
                    if pp["nativeTools"]=="supported":
                        row.update(purpose="task",capabilities=("chat","skill-preview","domain-draft","knowledge-expand"))
                        raw.update(changeActions=["domain"],changePolicyRevision=c3.load_policy(self.home,rr)["revision"],changeRevision=1)
                    row["preparing"]=False
                    return direct_view(row,sig,cc)
            except BaseException:
                with guide_api.LOCK,self.lock:
                    row.update(preparing=False,revoked=True);cfg,active=self.policy(identity,p)
                    if active and active["generation"]==row["generation"]:
                        active.update(enabled=False,preparing=False);guide_api.save_profile(self.home,identity,cfg)
                raise

        @api.post("/summary",dependencies=[Depends(authorize)])
        def summary(data:Query):
            # Owner-authenticated metadata only. No prompts, note contents,
            # conversation IDs, material/MCP bearer values or profile secrets.
            with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,self.lock:
                root,identity,profile,revision=context(data.path)
                signature=self.signature(identity,profile,revision)
                with self.database(root).connect() as db:
                    if any(r["signature"][0]==identity and r.get("assessmentReuse")=="scoped-session" and self.state(r,signature)=="active" for r in self.rows.values()):
                        ctx=library_api.context(self.home,root,db)
                    else:ctx={"policy":{"revision":revision},"sky":library_api.bodies(db)}
                def scope_state(row):
                    if not row["active"]:return "revoked"
                    if monotonic()>row["expires"]:return "expired"
                    try:
                        self.validate_scope(row["id"],identity,profile,ctx,transport=row.get("transport","native"))
                        return "active"
                    except HTTPException:return "scope-changed"
                grants=[]
                for row in self.rows.values():
                    if row["signature"][0]!=identity:continue
                    status=self.state(row,signature)
                    if status=="active" and row["scopeId"]:
                        try:
                            self.validate_scope(row["scopeId"],identity,profile,ctx,transport=row.get("transport","native"))
                            self.assessment_scope(row,identity,profile,ctx)
                        except HTTPException:status="scope-changed"
                    view=self.view(row,signature)
                    view["state"]=status if status!="active" else view["state"];view["externalSession"]=bool(row.get("externalSession",False))
                    view.pop("conversationId",None);grants.append(view)
                scopes=[]
                for row in guide_scopes.SCOPES.values():
                    if row["identity"]!=identity or row["parentId"]:continue
                    scopes.append(dict(id=row["id"],transport=row.get("transport","native"),state=scope_state(row),
                        galaxyIds=list(row["galaxyIds"]),noteCount=len(row["noteIds"]),
                        maxCalls=row["maxCalls"],maxInputChars=row["maxInputChars"],
                        remainingCalls=max(0,row["maxCalls"]-row["calls"]),remainingInputChars=max(0,row["maxInputChars"]-row["chars"])))
                counts=dict(active=0,expired=0,scopeChanged=0)
                for row in guide_scopes.GRANTS.values():
                    if row["identity"]!=identity:continue
                    if monotonic()>row["expires"]:counts["expired"]+=1;continue
                    scope_id=row.get("request",{}).get("scopeId")
                    try:guide_scopes.get_scope(scope_id,identity,profile,ctx)
                    except HTTPException:counts["scopeChanged"]+=1
                    else:
                        if row.get("config")!=guide_scopes.config_key(profile) or row.get("policyRevision")!=revision:counts["scopeChanged"]+=1
                        else:counts["active"]+=1
                grants.sort(key=lambda x:(x["state"]!="active",-x["expiresAt"],x["id"]))
                scopes.sort(key=lambda x:(x["state"]!="active",x["id"]))
                return dict(grants=grants,scopes=scopes,materialGrantCounts=counts)
        @api.post("/{uid}/query",dependencies=[Depends(authorize)])
        def query(uid:str,data:Query):
            with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,self.lock:
                root,identity,profile,revision=context(data.path);r=self.lookup(uid,identity);signature=self.signature(identity,profile,revision)
                if r["scopeId"] and self.state(r,signature)=="active":
                    try:
                        with self.database(root).begin() as db:
                            ctx=library_api.context(self.home,root,db)
                            self.validate_scope(r["scopeId"],identity,profile,ctx,transport=r.get("transport","native"))
                            self.assessment_scope(r,identity,profile,ctx)
                    except HTTPException:return self.view(r,None)
                return self.view(r,signature)
        @api.post("/{uid}/assessment-resume",dependencies=[Depends(authorize)])
        def assessment_resume(uid:str,data:AssessmentResume):
            # Read-only explicit re-association, not authorization to dispatch a turn.
            with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,self.lock:
                root,identity,profile,revision=context(data.path)
                r=self.guard(uid,identity,profile,revision,data.scopeId,"learning-eval")
                if r.get("assessmentReuse")!="scoped-session" or r["purpose"]!="task":
                    raise HTTPException(403,"原任务授权不适用于跨任务评估会话复用")
                if r["version"]!=data.version:raise HTTPException(409,"授权版本已变化")
                self.cap(uid,identity,profile,revision,data.scopeId,"learning-eval")
                with self.database(root).connect() as db:
                    ctx=library_api.context(self.home,root,db)
                    row=self.assessment_scope(r,identity,profile,ctx)
                    fee=self.fee(profile)
                    if r["inputChars"]>=r["maxInputChars"] or row["calls"]>=row["maxCalls"] or row["chars"]>=row["maxInputChars"] or (r["maxFeeCents"] is not None and (fee is None or r["feeCents"]+fee>r["maxFeeCents"])):
                        raise HTTPException(429,"评估会话预算不足")
                    return dict(grant=self.view(r,self.signature(identity,profile,revision)),
                                scope=guide_scopes.get(data.scopeId,identity,profile,ctx))
        @api.post("/{uid}/revoke",dependencies=[Depends(authorize)])
        def revoke(uid:str,data:Revoke):
            with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,self.lock:
                _,identity,profile,revision=context(data.path);r=self.lookup(uid,identity)
                if not r["revoked"] and r["version"]!=data.version:raise HTTPException(409,"授权版本已变化，请刷新后撤回")
                if r.get("direct"):
                    cfg,pol=self.policy(identity,profile)
                    if pol and pol["generation"]==r["generation"]:
                        pol.update(enabled=False,preparing=False);guide_api.save_profile(self.home,identity,cfg)
                        for other in self.rows.values():
                            if other is not r and other.get("generation")==pol["generation"]:other["revoked"]=True
                if not r["revoked"]:r["revoked"]=True;r["version"]+=1
                return self.view(r,self.signature(identity,profile,revision))
        return api
