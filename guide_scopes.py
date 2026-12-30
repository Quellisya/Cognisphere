"""C2 process-local read scopes, task budgets and one-shot material grants.
No permission is stored in a backup or renewed on restart. A child can only
narrow its parent's real authorized domains, original note IDs and budget.
"""
import json
from hashlib import sha256
from threading import RLock
from time import monotonic
from uuid import uuid4
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict,Field
import library_api

LOCK=RLock();SCOPES={};PREVIEWS={};GRANTS={}
MAX_AGE=3600


class ScopeRequest(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True,str_strip_whitespace=True)
    path:str;label:str=Field(min_length=1,max_length=120);galaxyIds:list[str]=Field(max_length=100)
    noteIds:list[str]|None=Field(default=None,max_length=1000)
    maxCalls:int=Field(ge=1,le=50);maxInputChars:int=Field(default=500000,ge=1,le=500000)


class ScopePath(BaseModel):
    model_config=ConfigDict(extra="forbid")
    path:str


class ScopeSearch(ScopePath):
    query:str=Field(default="",max_length=2000)


class Preview(ScopePath):
    scopeId:str;materialId:str;version:str=Field(max_length=128);purpose:str=Field(min_length=1,max_length=32000)


class Confirm(Preview):
    previewToken:str=Field(min_length=1,max_length=128)


class Revoke(ScopePath):
    grantToken:str=Field(min_length=1,max_length=128)


def model(profile):return profile["localModel"] if profile["mode"]=="local" else profile["onlineModel"] if profile["mode"]=="online" else ""
def service(profile):return profile["endpoint"] if profile["mode"]=="local" else "online" if profile["mode"]=="online" else "offline"
def config_key(profile):return (profile["revision"],profile["mode"],model(profile),profile["endpoint"],profile["address"])


def get_scope(uid,identity,profile,ctx):
    s=SCOPES.get(uid)
    if not s or s["identity"]!=identity:raise HTTPException(403,"任务范围不存在或不属于当前工作区")
    chain=[s]
    while chain[-1]["parentId"]:
        parent=SCOPES.get(chain[-1]["parentId"])
        if not parent:raise HTTPException(403,"父任务权限已失效")
        chain.append(parent)
    if any(not x["active"] or monotonic()>x["expires"] or x["config"]!=config_key(profile) or x["policyRevision"]!=ctx["policy"]["revision"] for x in chain):
        raise HTTPException(409,"任务已取消、过期或权限/服务配置已变化，请重新授权")
    return s,chain


def live_ids(s,ctx):
    galaxies=set(s["galaxyIds"])
    if not library_api.policy_for(ctx["policy"],galaxies)["read"]:return set()
    result=set()
    for uid in s["noteIds"]:
        if uid not in ctx["records"] or uid in ctx["aliases"]:continue
        row=library_api.info(ctx,uid)
        if row["agentReadable"] and (galaxies.intersection(row["galaxyIds"]) or not galaxies and not row["galaxyIds"] and uid in s.get("unassignedExplicit",[])):
            result.add(uid)
    return result


def eligible_chain(chain,ctx):
    return set.intersection(*(live_ids(x,ctx) for x in chain))


def public_scope(s,chain,ctx):
    return dict(id=s["id"],label=s["label"],galaxyIds=list(s["galaxyIds"]),noteIds=sorted(eligible_chain(chain,ctx)),parentId=s["parentId"],model=s["model"],service=s["service"],transport=s.get("transport","native"),
                maxCalls=s["maxCalls"],maxInputChars=s["maxInputChars"],remainingCalls=min(x["maxCalls"]-x["calls"] for x in chain),
                remainingInputChars=min(x["maxInputChars"]-x["chars"] for x in chain),active=s["active"],
                changeActions=list(s.get("changeActions",[])) if not s["parentId"] and s["active"] else [])


def create(data,identity,profile,ctx,parent_id=None,*,transport="native"):
    if transport not in ("native","codex-cli","claude-cli"):
        raise HTTPException(403,"Unsupported scope transport")
    with LOCK:
        galaxies=set(data.galaxyIds)
        if len(galaxies)!=len(data.galaxyIds) or any(g not in ctx["sky"] or ctx["sky"][g]["kind"]!="星系" for g in galaxies):raise HTTPException(422,"任务星系范围无效")
        parent,chain=get_scope(parent_id,identity,profile,ctx) if parent_id else (None,[])
        if parent and any(x.get("transport","native") != transport for x in chain):
            raise HTTPException(403,"Scope transport mismatch")
        if parent and (not galaxies<=set(parent["galaxyIds"]) or data.maxCalls>min(x["maxCalls"]-x["calls"] for x in chain) or data.maxInputChars>min(x["maxInputChars"]-x["chars"] for x in chain)):
            raise HTTPException(403,"子任务不得扩大父任务域或预算")
        eligible=set()
        source_read=library_api.policy_for(ctx["policy"],galaxies)["read"]
        if source_read and data.noteIds!=[]:
            for uid in ctx["records"]:
                if uid in ctx["aliases"]:continue
                row=library_api.info(ctx,uid)
                if row["agentReadable"] and (galaxies.intersection(row["galaxyIds"]) or not galaxies and not row["galaxyIds"] and data.noteIds is not None):eligible.add(uid)
        if parent:eligible&=eligible_chain(chain,ctx)
        if data.noteIds is not None:
            wanted=set(data.noteIds)
            if not wanted<=eligible or len(wanted)!=len(data.noteIds):raise HTTPException(403,"任务要求的原文超出获准读取范围")
            eligible=wanted
        if len(SCOPES)>2000:raise HTTPException(409,"本次会话任务数量已达上限，请重新开启服务")
        s=dict(id=str(uuid4()),identity=identity,label=data.label,galaxyIds=sorted(galaxies),noteIds=sorted(eligible),parentId=parent_id,
               model=model(profile),service=service(profile),transport=transport,config=config_key(profile),policyRevision=ctx["policy"]["revision"],
               unassignedExplicit=sorted(eligible) if not galaxies and data.noteIds is not None else [],
               explicitNoteSelection=data.noteIds is not None,
               maxCalls=data.maxCalls,maxInputChars=data.maxInputChars,calls=0,chars=0,active=True,expires=monotonic()+MAX_AGE)
        SCOPES[s["id"]]=s;return public_scope(s,[s,*chain],ctx)


def get(uid,identity,profile,ctx):
    with LOCK:s,chain=get_scope(uid,identity,profile,ctx);return public_scope(s,chain,ctx)


def cancel(uid,identity,profile,ctx):
    with LOCK:
        s,chain=get_scope(uid,identity,profile,ctx);s["active"]=False;return public_scope(s,chain,ctx)


def allowed(uid,identity,profile,ctx):
    with LOCK:
        s,chain=get_scope(uid,identity,profile,ctx)
        return eligible_chain(chain,ctx),set(s["galaxyIds"])


def material_version(row,identity,profile,ctx,scope_id):
    return sha256(json.dumps([identity,config_key(profile),ctx["policy"]["revision"],scope_id,row["noteId"],row["version"],ctx["epochs"].get(row["noteId"],0),ctx["membershipEpoch"],row["galaxyIds"],row["planetIds"],sorted(ctx["domain"].get(row["noteId"],set())),ctx["refs"].get(row["noteId"],[])],ensure_ascii=False).encode()).hexdigest()


def material(ctx,uid,identity,profile,scope_id=None):
    if scope_id:
        note_ids,galaxies=allowed(scope_id,identity,profile,ctx)
        if uid not in note_ids:raise HTTPException(403,"此资料不在任务获准读取范围")
    row=library_api.info(ctx,uid);canonical=row["noteId"]
    if uid!=canonical:raise HTTPException(409,"请使用稳定原始笔记 ID")
    if scope_id:
        if not row["agentReadable"]:raise HTTPException(403,"此资料不在任务获准读取范围")
        source=library_api.policy_for(ctx["policy"],galaxies)
        row["shareEligible"]=row["shareEligible"] and source["read"] and source["send"]
    elif not row["agentReadable"]:row["excerpt"]=""
    relative=str(ctx["records"][canonical][0].parent.relative_to(ctx["root"]/"knowledge"))
    return {**row,"id":canonical,"noteKind":row["kind"],"kind":"original","sourceVersion":row["version"],"version":material_version(row,identity,profile,ctx,scope_id),"region":relative}


def catalog(identity,profile,ctx,scope_id=None):
    ids=allowed(scope_id,identity,profile,ctx)[0] if scope_id else set(ctx["records"])-set(ctx["aliases"])
    return [material(ctx,uid,identity,profile,scope_id) for uid in sorted(ids) if uid in ctx["records"] and (not scope_id or library_api.info(ctx,uid)["agentReadable"])]


def search(scope_id,query,identity,profile,ctx):
    ids,_=allowed(scope_id,identity,profile,ctx)
    return library_api.search_rows(ctx,query,allowed=ids)


def tools(scope_id,identity,profile,ctx):
    ids,_=allowed(scope_id,identity,profile,ctx)
    capabilities=[dict(id="inspect_scope",name="检查任务范围",available=True),
        dict(id="search_sources",name="限定范围检索",available=bool(ids)),dict(id="read_source",name="原文最小片段",available=bool(ids))]
    changes=get(uid=scope_id,identity=identity,profile=profile,ctx=ctx)["changeActions"]
    if "relation" in changes:
        capabilities.append(dict(id="propose_changes",name="生成关系变更提案",available=True))
    if "domain" in changes:
        capabilities.append(dict(id="propose_domain",name="生成建域候选",available=True))
    return dict(scopeId=scope_id,capabilities=capabilities)


def preview(data,identity,profile,ctx):
    with LOCK:
        if not model(profile) or service(profile)=="offline":raise HTTPException(409,"离线模式不授予模型外发")
        _,chain=get_scope(data.scopeId,identity,profile,ctx)
        if any(x.get("transport","native")!="native" for x in chain):
            raise HTTPException(403,"Native material grant cannot consume CLI scope")
        row=material(ctx,data.materialId,identity,profile,data.scopeId)
        if not row["shareEligible"]:raise HTTPException(403,"严格本地资料或域权限禁止外发")
        if row["version"]!=data.version:raise HTTPException(409,"资料、权限或服务版本已改变")
        token=uuid4().hex;binding=dict(identity=identity,request=data.model_dump(),config=config_key(profile),policyRevision=ctx["policy"]["revision"],expires=monotonic()+300)
        PREVIEWS[token]=binding
        if len(PREVIEWS)>1000:PREVIEWS.pop(next(iter(PREVIEWS)))
        return dict(previewToken=token,scopeId=data.scopeId,material=row,model=model(profile),service=service(profile),purpose=data.purpose)


def confirm(data,identity,profile,ctx):
    with LOCK:
        old=PREVIEWS.get(data.previewToken)
        request=data.model_dump(exclude={"previewToken"})
        if not old or old["identity"]!=identity or old["request"]!=request or old["expires"]<monotonic() or old["config"]!=config_key(profile) or old["policyRevision"]!=ctx["policy"]["revision"]:
            raise HTTPException(409,"外发预览已失效，请重新确认")
        _,chain=get_scope(data.scopeId,identity,profile,ctx)
        if any(x.get("transport","native")!="native" for x in chain):
            raise HTTPException(403,"Native material grant cannot consume CLI scope")
        row=material(ctx,data.materialId,identity,profile,data.scopeId)
        if not row["shareEligible"] or row["version"]!=data.version:raise HTTPException(403,"资料授权范围已改变")
        PREVIEWS.pop(data.previewToken)
        token=uuid4().hex;GRANTS[token]={**old,"expires":monotonic()+300}
        if len(GRANTS)>1000:GRANTS.pop(next(iter(GRANTS)))
        return dict(grantToken=token,scopeId=data.scopeId,materialId=data.materialId,version=data.version,purpose=data.purpose,model=model(profile),service=service(profile))


def revoke(token,identity):
    with LOCK:
        grant=GRANTS.get(token)
        if not grant or grant["identity"]!=identity:raise HTTPException(404,"授权不存在")
        GRANTS.pop(token);return dict(revoked=True)


def admit(scope_id,token,prompt,payload_cost,identity,profile,ctx,charge):
    """Validate explicit scope/grant, shared budgets, then admit one request.
    Charge global fee guard first; failed admission neither consumes a grant
    nor increments task cost. Once admitted, already sent requests may bill.
    """
    with LOCK:
        if not scope_id:
            if token:raise HTTPException(403,"外发授权必须绑定当前任务")
            charge();return dict(evidence="",materialId=None,materialVersion=None)
        s,chain=get_scope(scope_id,identity,profile,ctx)
        if any(x.get("transport","native")!="native" for x in chain):
            raise HTTPException(403,"Native provider cannot consume CLI scope")
        evidence="";material_id=material_version_value=None
        if token:
            grant=GRANTS.get(token)
            if not grant or grant["identity"]!=identity or grant["expires"]<monotonic() or grant["config"]!=config_key(profile) or grant["policyRevision"]!=ctx["policy"]["revision"]:
                raise HTTPException(403,"资料授权已失效、撤回或使用过")
            data=grant["request"]
            if data["scopeId"]!=scope_id or data["purpose"]!=prompt:raise HTTPException(403,"资料授权与本次任务或用途不匹配")
            row=material(ctx,data["materialId"],identity,profile,scope_id)
            if not row["shareEligible"] or row["version"]!=data["version"]:raise HTTPException(403,"来源版本或外发权限已变化")
            evidence=row["excerpt"];material_id=row["id"];material_version_value=row["version"]
        cost=payload_cost(evidence)
        if any(x["calls"]>=x["maxCalls"] or x["chars"]+cost>x["maxInputChars"] for x in chain):raise HTTPException(429,"任务调用次数或输入字符预算不足，未发送")
        charge()
        for x in chain:x["calls"]+=1;x["chars"]+=cost
        if token:GRANTS.pop(token)
        return dict(evidence=evidence,materialId=material_id,materialVersion=material_version_value)


def verify_late(scope_id,admission,identity,profile,ctx):
    if not scope_id:return
    with LOCK:
        get_scope(scope_id,identity,profile,ctx)
        if admission and admission.get("materialId"):
            row=material(ctx,admission["materialId"],identity,profile,scope_id)
            if not row["shareEligible"] or row["version"]!=admission["materialVersion"]:
                raise HTTPException(409,"资料范围或版本已变化，迟到的回复已丢弃")
