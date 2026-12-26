"""S10 session/task authorization. This is a call budget, never a write grant.

In-memory grants are intentionally invalid after process restart. Scope, profile,
workspace activation and policy revision bind each grant. Every admitted upstream
request reserves its full wire-character cost and output cap; unknown provider
fees with a finite bound fail before sending. No prompt, key or source retained.
"""
from threading import RLock
from time import monotonic,time
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel,ConfigDict,Field
import budget,guide_scopes,notes,library_api

Capability=Literal["chat","skill-preview","relation-draft","domain-draft","knowledge-expand","memory-read","learning-eval"]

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
    capabilities:list[Capability]=Field(min_length=1,max_length=7)

class Query(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    path:str

class Revoke(Query):
    version:int=Field(ge=1)

class Service:
    def __init__(self,home,active_workspace,database,activation):
        self.home=home;self.active_workspace=active_workspace;self.database=database;self.activation=activation
        self.lock=RLock();self.rows={}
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
        return {"id":r["id"],"version":r["version"],"state":self.state(r,signature),"purpose":r["purpose"],
            "scopeId":r["scopeId"],"conversationId":r["conversationId"],"profileRevision":r["signature"][2][0],
            "model":r.get("cliModel",r["signature"][2][2]),"mode":r["signature"][2][1],"transport":r.get("transport","native"),"expiresAt":r["expiresAt"],
            "capabilities":list(r["capabilities"]),"allowPaid":r["allowPaid"],"feeUnknown":r["feeUnknown"],
            "outputPerCall":r["outputPerCall"],"remaining":{"calls":r["maxCalls"]-r["calls"],
                "inputChars":r["maxInputChars"]-r["inputChars"],"outputTokens":r["maxOutputTokens"]-r["outputTokens"],
                "feeCents":None if r["maxFeeCents"] is None else r["maxFeeCents"]-r["feeCents"]}}
    def lookup(self,uid,identity):
        r=self.rows.get(uid)
        if not r or r["signature"][0]!=identity:raise HTTPException(403,"任务预算授权不存在或不属于当前工作区")
        return r
    def guard(self,uid,identity,profile,policy_revision,scope_id,capability,conversation_id=None,*,transport="native",model=None):
        with self.lock:
            r=self.lookup(uid,identity);signature=self.signature(identity,profile,policy_revision)
            if r.get("transport","native")!=transport or (transport!="native" and r.get("cliModel")!=model):
                raise HTTPException(403,"Grant transport or model mismatch")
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
            charge()
            r["calls"]+=1;r["inputChars"]+=cost;r["outputTokens"]+=cap
            if fee is None:r["feeUnknown"]=True
            else:r["feeCents"]+=fee
            r["version"]+=1
            return self.view(r,self.signature(identity,profile,policy_revision))
    def receipt(self,uid,identity,profile,policy_revision,scope_id,capability,conversation_id=None):
        with self.lock:
            r=self.guard(uid,identity,profile,policy_revision,scope_id,capability,conversation_id)
            return self.view(r,self.signature(identity,profile,policy_revision))
    def create_cli(self,data,identity,profile,ctx,*,transport,model,goal):
        """Trusted host entry only: no public transport selector on native grant route."""
        if transport not in ("codex-cli","claude-cli") or goal not in ("expand","draft","evaluation") or not data.scopeId or data.purpose!="task" or data.maxCalls!=1 or not data.allowPaid or data.maxFeeCents is not None or data.conversationId is not None:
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

    def routes(self,authorize):
        import guide_api
        api=APIRouter(prefix="/api/v2/agent/grants",route_class=guide_api.RedactedRoute)
        def context(path):
            root=self.active_workspace(path); identity=guide_api.profile_id(root);profile=guide_api.load_profile(self.home,identity)
            policy=library_api.load_policy(self.home,root)
            return root,identity,profile,policy["revision"]
        @api.post("",dependencies=[Depends(authorize)])
        def create(data:Create):
            with notes.lock,library_api.LOCK,guide_api.LOCK,self.lock:
                root,identity,profile,revision=context(data.path);guide_api.check_call(profile,data.allowPaid)
                if len(set(data.capabilities))!=len(data.capabilities):raise HTTPException(422,"能力重复")
                if data.purpose=="conversation" and any(c!="chat" and c!="memory-read" for c in data.capabilities):
                    raise HTTPException(422,"会话授权仅适用于对话和明确记忆使用")
                if data.scopeId is not None:
                    with self.database(root).begin() as db:
                        self.validate_scope(data.scopeId,identity,profile,library_api.context(self.home,root,db))
                if any(c in ("domain-draft","relation-draft","knowledge-expand","skill-preview") for c in data.capabilities):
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
                self.rows[r["id"]]=r
                return self.view(r,r["signature"])
        @api.post("/{uid}/query",dependencies=[Depends(authorize)])
        def query(uid:str,data:Query):
            with notes.lock,library_api.LOCK,guide_api.LOCK,self.lock:
                root,identity,profile,revision=context(data.path);r=self.lookup(uid,identity);signature=self.signature(identity,profile,revision)
                if r["scopeId"] and self.state(r,signature)=="active":
                    try:
                        with self.database(root).begin() as db:self.validate_scope(r["scopeId"],identity,profile,library_api.context(self.home,root,db),transport=r.get("transport","native"))
                    except HTTPException:return self.view(r,None)
                return self.view(r,signature)
        @api.post("/{uid}/revoke",dependencies=[Depends(authorize)])
        def revoke(uid:str,data:Revoke):
            with notes.lock,library_api.LOCK,guide_api.LOCK,self.lock:
                _,identity,profile,revision=context(data.path);r=self.lookup(uid,identity)
                if not r["revoked"] and r["version"]!=data.version:raise HTTPException(409,"授权版本已变化，请刷新后撤回")
                if not r["revoked"]:r["revoked"]=True;r["version"]+=1
                return self.view(r,self.signature(identity,profile,revision))
        return api
