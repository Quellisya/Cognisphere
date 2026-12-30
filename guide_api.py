"""C1 scoped provider profile and explicit local guide state.

Configuration lives outside the workspace backup, keyed by canonical host
path plus manifest ID. A restored independent copy starts offline, even if
its data has the original stable workspace ID. Legacy provider storage is
never silently imported or removed. Ordinary guide responses have no tools.
"""
import asyncio
from contextlib import nullcontext
import base64
import hmac
import secrets
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
from threading import RLock
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID,NAMESPACE_URL,uuid4,uuid5

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import text

import ai
import notes
import provider_settings
import guide_skills
import library_api
import guide_scopes

LOCK=RLock()
# Non-Windows secrets are process-local only. The disk profile has no key.
TEMP_KEYS={}
REPLY_SECRET=secrets.token_bytes(32)
LOCAL_DEFAULT="http://127.0.0.1:11434/v1"
ONLINE_DEFAULT="https://api.openai.com/v1"


def default_profile():
    return dict(mode="skip",localModel="",onlineModel="",endpoint=LOCAL_DEFAULT,
                address=ONLINE_DEFAULT,key="",revision=0,connection="untested",nativeTools="untested")


def profile_id(root):
    manifest=json.loads((root/"universe.json").read_text("utf8"))
    # Same-workspace reopen retains settings. Portable restore to a different
    # path, even with the same manifest ID, is a fresh configuration.
    identity=[str(root.resolve()),manifest["id"]]
    if instance:=manifest.get("profileInstanceId"):
        identity.append(instance)
    return sha256(json.dumps(identity,ensure_ascii=False).encode()).hexdigest()


def location(home,identity):
    return home/"guide-profiles"/(identity+(".dpapi" if provider_settings.persistent else ".json"))


def load_profile(home,identity):
    result=default_profile()
    file=location(home,identity)
    try:
        if file.exists():
            raw=file.read_bytes()
            if provider_settings.persistent:
                raw=provider_settings.protect(raw,True)
            result.update(json.loads(raw))
        if not provider_settings.persistent:
            result["key"]=TEMP_KEYS.get(identity,"")
        if result["mode"]=="online" and not result["key"]:
            result.update(connection="untested",nativeTools="untested")
        return result
    except (OSError,ValueError,TypeError,KeyError):
        raise HTTPException(409,"无法读取本工作区配置，请检查本机权限") from None


def save_profile(home,identity,profile):
    file=location(home,identity)
    temporary=file.with_name("stage-"+uuid4().hex+".tmp")
    try:
        file.parent.mkdir(parents=True,exist_ok=True)
        disk=dict(profile)
        if not provider_settings.persistent:
            disk.pop("key",None)
        raw=json.dumps(disk,ensure_ascii=False).encode()
        if provider_settings.persistent:
            raw=provider_settings.protect(raw)
        temporary.write_bytes(raw)
        temporary.replace(file)
        if not provider_settings.persistent:
            if profile["key"]:
                TEMP_KEYS[identity]=profile["key"]
            else:
                TEMP_KEYS.pop(identity,None)
    except (OSError,ValueError):
        raise HTTPException(409,"无法保存本工作区配置，请检查本机权限") from None
    finally:
        temporary.unlink(missing_ok=True)


def legacy_credentials():
    # Only used in explicit migration or a public availability check. No key
    # from the legacy profile is ever returned or automatically copied.
    try:
        return provider_settings.credentials()
    except HTTPException:
        return "",""


def active_model(profile):
    return profile["localModel"] if profile["mode"]=="local" else profile["onlineModel"] if profile["mode"]=="online" else ""


def ready(profile):
    return bool(active_model(profile)) and (profile["mode"]=="local" or profile["mode"]=="online" and bool(profile["key"]))


def direct_enabled(profile):
    pol=profile.get("directPolicy")
    return bool(isinstance(pol,dict) and pol.get("revision")==profile["revision"] and pol.get("enabled") and not pol.get("preparing"))

def public(profile):
    return dict(directFeeCap=profile.get("directFeeCap"),directManaged=bool(profile.get("directRequested") or isinstance(profile.get("directPolicy"),dict)),directEnabled=direct_enabled(profile),mode=profile["mode"],model=active_model(profile),localModel=profile["localModel"],onlineModel=profile["onlineModel"],
        endpoint=profile["endpoint"],address=profile["address"],configured=ready(profile),onlineConfigured=bool(profile["key"]),persistent=provider_settings.persistent,
        connection=profile["connection"],nativeTools=profile["nativeTools"],revision=profile["revision"],
        legacyAvailable=bool(legacy_credentials()[1]))


def sanitize_address(value,local):
    if not isinstance(value,str):
        raise ValueError
    value=value.strip().rstrip("/")
    parts=urlsplit(value)
    if (not value or len(value)>2048 or not parts.hostname or parts.username is not None or
            parts.password is not None or parts.query or parts.fragment or parts.port==0 or
            any(c in value for c in "?#\\") or any(c.isspace() for c in value) or value.endswith("/chat/completions")):
        raise ValueError
    if local:
        if parts.scheme!="http" or parts.hostname not in ("127.0.0.1","localhost","::1"):
            raise ValueError
    elif parts.scheme!="https":
        raise ValueError
    return value


def sanitized_model(value):
    if not isinstance(value,str) or not value.strip() or len(value)>256 or any(ord(c)<32 for c in value):
        raise ValueError
    return value.strip()


def sanitized_key(value):
    if not isinstance(value,str) or not value or len(value)>4096 or not value.isascii() or not value.isprintable() or any(c.isspace() for c in value):
        raise ValueError
    return value


class Settings(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    path:str
    mode:Literal["skip","local","online"]
    model:str|None=None
    endpoint:str|None=None
    address:str|None=None
    key:str|None=None
    clearKey:bool=False
    useLegacy:bool=False
    expectedRevision:int|None=None


def update_profile(old,data):
    if data.expectedRevision is not None and data.expectedRevision!=old["revision"]:
        raise HTTPException(409,"服务配置已变化，请重新打开设置")
    profile=dict(old,mode=data.mode)
    if data.clearKey:
        if data.mode!="skip" or data.useLegacy or data.key:
            raise ValueError
        profile["key"]=""
    if data.mode=="local":
        if data.key or data.useLegacy or data.address is not None:
            raise ValueError
        profile["endpoint"]=sanitize_address(data.endpoint if data.endpoint is not None else old["endpoint"],True)
        profile["localModel"]=sanitized_model(data.model if data.model is not None else old["localModel"])
    elif data.mode=="online":
        if data.endpoint is not None:
            raise ValueError
        if data.useLegacy:
            if data.key or data.address is not None:
                raise ValueError
            address,key=legacy_credentials()
            profile["address"]=sanitize_address(address,False)
            profile["key"]=sanitized_key(key)
        else:
            address=sanitize_address(data.address if data.address is not None else old["address"],False)
            if data.key:
                profile["key"]=sanitized_key(data.key.strip())
            elif address!=old["address"] or not old["key"]:
                raise ValueError
            profile["address"]=address
        profile["onlineModel"]=sanitized_model(data.model if data.model is not None else old["onlineModel"])
    elif any(v is not None for v in (data.model,data.endpoint,data.address,data.key)) or data.useLegacy:
        raise ValueError
    # Prevent accidental key reuse in any visible/model field.
    if profile["key"] and any(profile["key"] in profile[field] for field in ("address","endpoint","localModel","onlineModel")):
        raise ValueError
    if profile!=old:
        profile.update(revision=old["revision"]+1,connection="untested",nativeTools="untested")
    return profile


class Probe(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    path:str
    kind:Literal["connection","native-tools"]
    allowPaid:bool=False


class GuideChat(BaseModel):
    model_config=ConfigDict(extra="forbid")
    path:str
    prompt:str=Field(min_length=1,max_length=32000)
    language:Literal["","中文","英文"]=""
    style:Literal["","简洁","详细","启发式"]=""
    memories:list[Annotated[str,Field(max_length=2000)]]=Field(default_factory=list,max_length=50)
    grant:ai.Grant|None=None
    allowPaid:bool=False
    grantId:str|None=Field(default=None,min_length=1,max_length=160)
    requestKey:str|None=Field(default=None,min_length=1,max_length=160)
    skillId:str|None=Field(default=None,max_length=160)
    skillVersion:int|None=Field(default=None,ge=1,strict=True)
    scopeId:str|None=Field(default=None,max_length=160)
    materialGrant:str|None=Field(default=None,max_length=128)
    proposalMode:bool=Field(default=False,strict=True)
    domainMode:Literal["planet","domain"]|None=None
    conversationId:str|None=Field(default=None,max_length=160)
    conversationVersion:int|None=Field(default=None,ge=1,strict=True)
    draftEditId:str|None=Field(default=None,min_length=1,max_length=160)
    memoryGrant:str|None=Field(default=None,max_length=128)



class AINote(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    path:str
    body:str=Field(min_length=1,max_length=1048576)
    replyId:str=Field(min_length=36,max_length=36)
    receipt:str=Field(min_length=64,max_length=4096)
    candidateTopic:str|None=Field(default=None,max_length=160)


def origin_receipt(identity,profile,prompt,reply,skill=None):
    origin=dict(kind="ai",origin="guide-reply",replyId=str(uuid4()),replyDigest=sha256(reply.encode()).hexdigest(),
        promptDigest=sha256(prompt.encode()).hexdigest(),model=active_model(profile),mode=profile["mode"],createdAt=datetime.now(timezone.utc).isoformat())
    if skill:
        origin.update(skillId=skill["id"],skillVersion=skill["version"])
    raw=json.dumps(dict(instance=identity,metadata=origin),sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
    encoded=base64.urlsafe_b64encode(raw).decode().rstrip("=")
    signature=hmac.new(REPLY_SECRET,encoded.encode(),sha256).hexdigest()
    return dict(replyId=origin["replyId"],receipt=encoded+"."+signature)


def verify_origin(identity,data):
    try:
        encoded,signature=data.receipt.split(".")
        expected=hmac.new(REPLY_SECRET,encoded.encode(),sha256).hexdigest()
        if not hmac.compare_digest(signature,expected):
            raise ValueError
        raw=base64.urlsafe_b64decode(encoded+"="*((-len(encoded))%4))
        signed=json.loads(raw)
        meta=signed["metadata"]
        if (signed["instance"]!=identity or meta["replyId"]!=data.replyId or
                meta["replyDigest"]!=sha256(data.body.encode()).hexdigest()):
            raise ValueError
        if data.candidateTopic and data.candidateTopic.strip():
            meta["candidateTopic"]=data.candidateTopic.strip()
        return meta
    except (ValueError,TypeError,KeyError):
        raise HTTPException(403,"AI 笔记来源无效、已过期或正文不匹配；请从实际向导回复显式保存") from None

def check_call(profile,allow_paid):
    if not ready(profile):
        raise HTTPException(409,"请先配置本工作区服务，离线模式不会发送任何消息")
    if profile["mode"]=="online" and allow_paid is not True:
        raise HTTPException(403,"在线测试或对话可能产生费用，请明确授权本次调用")



def restored_profile(home,root):
    """Only independent restores tighten legacy network entrypoints.

    Original workspaces retain the existing provider API compatibility. A
    restored copy has a new local profile and cannot use global credentials
    or its former endpoint/model until it is explicitly configured anew.
    """
    manifest=json.loads((root/"universe.json").read_text("utf8"))
    if not manifest.get("profileInstanceId"):
        return None
    with LOCK:
        identity=profile_id(root)
        return identity,load_profile(home,identity)


def restored_guard(home,root,mode,endpoint,model,allow_paid):
    restored=restored_profile(home,root)
    if restored is None:
        return None
    _,profile=restored
    check_call(profile,allow_paid)
    if mode!=profile["mode"] or model!=active_model(profile) or (mode=="local" and endpoint!=profile["endpoint"]):
        raise HTTPException(409,"恢复副本须使用重新配置的本工作区服务和模型")
    return profile["address"],profile["key"]

def message(profile,**fields):
    return ai.Message(mode=profile["mode"],endpoint=profile["endpoint"],model=active_model(profile),**fields)


def destination(profile):
    return profile["address"] if profile["mode"]=="online" else profile["endpoint"]


def material_scope(profile,identity):
    # Binding includes configuration revision; an old grant cannot be replayed
    # after service/key/model changes even if the text itself is unchanged.
    return destination(profile)+"#guide-instance="+identity+"&revision="+str(profile["revision"])


async def await_call(request,fn):
    # A cancelled browser request stops waiting and discards results. Already
    # transmitted upstream work can still be billed; no automatic retry.
    job=asyncio.create_task(asyncio.to_thread(fn))
    try:
        while not job.done():
            if await request.is_disconnected():
                job.cancel()
                raise HTTPException(499,"请求已取消；已发送的在线调用仍可能计费")
            await asyncio.wait((job,),timeout=.1)
        if await request.is_disconnected():
            raise HTTPException(499,"请求已取消；已发送的在线调用仍可能计费")
        return job.result()
    except asyncio.CancelledError:
        job.cancel()
        raise


class Draft(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    path:str
    prompt:str=Field(max_length=32000)
    expectedRevision:int|None=None


class Suggestion(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True,strict=True)
    path:str
    text:str=Field(min_length=1,max_length=32000)
    source:str=Field(min_length=1,max_length=256)
    expectedRevision:int|None=None


class SuggestionStatus(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    path:str
    status:Literal["pending","snoozed","ignored"]
    expectedRevision:int|None=None


def read_state(db):
    if not db.dialect.has_table(db,"guide_state"):
        return dict(revision=0,prompt="",suggestions=[])
    row=db.scalar(text("SELECT record FROM guide_state WHERE id=1"))
    return json.loads(row) if row else dict(revision=0,prompt="",suggestions=[])


def update_state(db,data,action,uid=None):
    db.exec_driver_sql("BEGIN IMMEDIATE")
    state=read_state(db)
    if data.expectedRevision is not None and state["revision"]!=data.expectedRevision:
        raise HTTPException(409,dict(message="向导记录已变化，请重新读取后保存",revision=state["revision"]))
    if action=="draft":
        if state["prompt"]==data.prompt:
            return state
        state["prompt"]=data.prompt
    elif action=="suggestion":
        # Duplicate advice must not revive an ignored suggestion or confer
        # any formal knowledge identity. Only explicit UI saves this candidate.
        if any(item["text"]==data.text and item["source"]==data.source for item in state["suggestions"]):
            return state
        if len(state["suggestions"])>=200:
            raise HTTPException(409,"本工作区建议记录已达上限")
        state["suggestions"].append(dict(id=str(uuid4()),text=data.text,source=data.source,status="pending"))
    else:
        item=next((item for item in state["suggestions"] if item["id"]==uid),None)
        if not item:
            raise HTTPException(404,"建议不存在")
        if item["status"]==data.status:
            return state
        item["status"]=data.status
    state["revision"]+=1
    db.execute(text("CREATE TABLE IF NOT EXISTS guide_state(id INTEGER PRIMARY KEY,record TEXT NOT NULL)"))
    db.execute(text("INSERT OR REPLACE INTO guide_state VALUES(1,:record)"),dict(record=json.dumps(state,ensure_ascii=False)))
    return state


class RedactedRoute(APIRoute):
    def get_route_handler(self):
        original=super().get_route_handler()
        async def redacted(request):
            try:
                return await original(request)
            except RequestValidationError:
                # A misplaced credential or private draft must never be echoed
                # as FastAPI's default raw `input` validation detail.
                raise HTTPException(422,"请求字段无效，请检查输入") from None
        return redacted


def router(home,active_workspace,database,authorize,usage,materials,changes=None,domains=None,journal=None,agent_grants=None):
    api=APIRouter(prefix="/api/v2/guide",route_class=RedactedRoute)

    def scoped(path):
        root=active_workspace(path)
        try:
            return root,profile_id(root)
        except (OSError,ValueError,TypeError,KeyError):
            raise HTTPException(409,"当前工作区无效") from None

    @api.get("/settings")
    def settings(path:str):
        with LOCK:
            _,identity=scoped(path)
            return public(load_profile(home,identity))

    @api.put("/settings",dependencies=[Depends(authorize)])
    async def configure(request:Request):
        # Generic validation is necessary: FastAPI's default invalid-input
        # response could include a malformed credential in its error body.
        try:
            data=Settings.model_validate(await request.json())
            with LOCK:
                _,identity=scoped(data.path)
                old=load_profile(home,identity)
                profile=update_profile(old,data)
                if profile!=old:
                    save_profile(home,identity,profile)
                return public(profile)
        except (ValidationError,ValueError,TypeError,KeyError):
            raise HTTPException(422,"配置无效：请检查服务模式、基础地址、模型和密钥") from None

    @api.post("/test",dependencies=[Depends(authorize)])
    async def test(data:Probe,request:Request):
        with LOCK:
            _,identity=scoped(data.path)
            profile=load_profile(home,identity)
            check_call(profile,data.allowPaid)
            # No caller prompt, memory, note, grant or tool arguments accepted.
            msg=message(profile,prompt="Reply OK")
            provider=(profile["address"],profile["key"])
        usage(home,msg)
        outcome=await await_call(request,lambda:ai.probe(msg,data.kind,provider=provider))
        with LOCK:
            _,now=scoped(data.path)
            current=load_profile(home,identity)
            if now!=identity or current["revision"]!=profile["revision"]:
                raise HTTPException(409,"服务配置或工作区已变化，测试结果已丢弃")
            current["connection" if data.kind=="connection" else "nativeTools"]=outcome["status"]
            save_profile(home,identity,current)
        return outcome

    def task_context(path):
        with LOCK:
            root,identity=scoped(path)
            profile=load_profile(home,identity)
        with notes.lock,database(root).begin() as db:
            ctx=library_api.context(home,root,db)
        return root,identity,profile,ctx

    @api.get("/materials")
    def scoped_materials(path:str,scopeId:str|None=None):
        _,identity,profile,ctx=task_context(path)
        return guide_scopes.catalog(identity,profile,ctx,scopeId)

    @api.post("/scopes",dependencies=[Depends(authorize)])
    def create_scope(data:guide_scopes.ScopeRequest):
        _,identity,profile,ctx=task_context(data.path)
        return guide_scopes.create(data,identity,profile,ctx)

    @api.get("/scopes/{uid}")
    def scope(uid:str,path:str):
        _,identity,profile,ctx=task_context(path)
        return guide_scopes.get(uid,identity,profile,ctx)

    @api.post("/scopes/{uid}/fork",dependencies=[Depends(authorize)])
    def fork(uid:str,data:guide_scopes.ScopeRequest):
        _,identity,profile,ctx=task_context(data.path)
        return guide_scopes.create(data,identity,profile,ctx,uid)

    @api.post("/scopes/{uid}/cancel",dependencies=[Depends(authorize)])
    def cancel_scope(uid:str,data:guide_scopes.ScopePath):
        _,identity,profile,ctx=task_context(data.path)
        with LOCK,guide_scopes.LOCK:
            row,_=guide_scopes.get_scope(uid,identity,profile,ctx)
            if row.get("directBlank"):
                current=load_profile(home,identity);pol=current.get("directPolicy")
                if pol and pol.get("generation")==row.get("directGeneration") and pol.get("enabled"):
                    pol.update(enabled=False,preparing=False);save_profile(home,identity,current)
            return guide_scopes.cancel(uid,identity,profile,ctx)

    @api.get("/scopes/{uid}/tools")
    def discover(uid:str,path:str):
        _,identity,profile,ctx=task_context(path)
        return guide_scopes.tools(uid,identity,profile,ctx)

    @api.post("/scopes/{uid}/search",dependencies=[Depends(authorize)])
    def scope_search(uid:str,data:guide_scopes.ScopeSearch):
        _,identity,profile,ctx=task_context(data.path)
        return guide_scopes.search(uid,data.query,identity,profile,ctx)

    @api.get("/scopes/{uid}/notes/{note_id}")
    def scope_read(uid:str,note_id:str,path:str):
        _,identity,profile,ctx=task_context(path)
        return guide_scopes.material(ctx,note_id,identity,profile,uid)

    @api.post("/grant-preview",dependencies=[Depends(authorize)])
    def preview_grant(data:guide_scopes.Preview):
        _,identity,profile,ctx=task_context(data.path)
        return guide_scopes.preview(data,identity,profile,ctx)

    @api.post("/grant-confirm",dependencies=[Depends(authorize)])
    def confirm_grant(data:guide_scopes.Confirm):
        _,identity,profile,ctx=task_context(data.path)
        return guide_scopes.confirm(data,identity,profile,ctx)

    @api.post("/grant-revoke",dependencies=[Depends(authorize)])
    def revoke_grant(data:guide_scopes.Revoke):
        _,identity=scoped(data.path)
        return guide_scopes.revoke(data.grantToken,identity)

    from s10_action_receipts import Receipts
    chat_receipts=getattr(agent_grants,'native_receipts',None) or Receipts()

    @api.post("/chat",dependencies=[Depends(authorize)])
    async def chat(data:GuideChat,request:Request):
        if not data.requestKey:return await _chat(data,request)
        if not data.grantId or agent_grants is None:raise HTTPException(403,"Retry key requires an active session grant")
        capability="domain-draft" if data.domainMode else "relation-draft" if data.proposalMode else "skill-preview" if data.skillId else "memory-read" if data.memoryGrant else "chat"
        with notes.lock,library_api.LOCK,LOCK:
            root,identity=scoped(data.path);profile=load_profile(home,identity)
            revision=library_api.load_policy(home,root)["revision"]
            with database(root).begin() as db:
                agent_grants.validate_scope(data.scopeId,identity,profile,library_api.context(home,root,db))
            grant=agent_grants.guard(data.grantId,identity,profile,revision,data.scopeId,capability,data.conversationId)
            binding=(data.grantId,grant['signature'],data.scopeId,data.conversationId,'chat')
            entry,replay=chat_receipts.claim(binding,data.requestKey,data.model_dump(mode='json'),grant['deadline'])
            if entry is None:return replay
        try:
            result=await _chat(data,request);chat_receipts.finish(entry,result=result);return result
        except BaseException as exc:
            chat_receipts.finish(entry,error=exc);raise

    async def _chat(data:GuideChat,request:Request):
        capability="domain-draft" if data.domainMode else "relation-draft" if data.proposalMode else "skill-preview" if data.skillId else "memory-read" if data.memoryGrant else "chat"
        def grant_lock():return agent_grants.lock if data.grantId and agent_grants is not None else nullcontext()
        with notes.lock,library_api.LOCK,LOCK,grant_lock():
            root,identity=scoped(data.path)
            profile=load_profile(home,identity)
            output_cap=None;direct_blank=False
            if (profile.get("directRequested") or isinstance(profile.get("directPolicy"),dict)) and not data.grantId:
                raise HTTPException(403,"请启用直接向导后再发送；已关闭或失效的向导不会调用模型。")
            if data.grantId:
                if agent_grants is None:raise HTTPException(409,"当前服务不支持会话授权")
                revision=library_api.load_policy(home,root)["revision"]
                direct_blank=bool(agent_grants.lookup(data.grantId,identity).get("direct"))
                if direct_blank and (data.materialGrant or data.skillId or data.memoryGrant or data.memories or data.grant or data.domainMode or data.proposalMode):raise HTTPException(403,"直接向导只使用本次输入，不自动发送材料、记忆或私人资料。")
                output_cap=agent_grants.cap(data.grantId,identity,profile,revision,data.scopeId,capability,data.conversationId)
            check_call(profile,data.allowPaid or bool(data.grantId))
            provider=(profile["address"],profile["key"])
        if data.memoryGrant and (journal is None or data.scopeId or data.skillId or data.materialGrant or data.memories):
            raise HTTPException(403,"长期记忆授权不得与其他任务或自动记忆混用")
        if data.memories and journal is not None:
            raise HTTPException(403,"本工作区记忆必须显式预览及确认，不能注入普通记忆列表")
        if data.conversationId and (journal is None or data.memories):
            raise HTTPException(403,"记录会话不自动携带历史记忆；请显式确认所选记忆")
        if data.grant:
            raise HTTPException(403,"资料外发须经当前任务的预览及显式确认，旧授权不可重用")
        if data.scopeId and data.memories:
            raise HTTPException(403,"任务只允许已批准的原始资料片段，不继承其他记忆")
        if data.domainMode and (domains is None or data.proposalMode or not data.scopeId or not data.skillId):
            raise HTTPException(403,"建域须明确选择受权父任务与 Skill")
        if data.proposalMode and (changes is None or not data.scopeId or not data.skillId):
            raise HTTPException(403,"关系提案须由明确选择的 Skill 和授权父任务发起")
        if profile["key"] and profile["key"] in data.prompt:raise HTTPException(422,"消息中不能包含服务密钥")
        config,record_revision,submitted_edit=journal.chat_context(root,data.conversationId,data.conversationVersion,data.draftEditId,data.prompt) if journal else (dict(name="向导",style=""),None,None)
        if direct_blank:config=dict(name="向导",style="")
        msg=message(profile,prompt=data.prompt,language=data.language,style="" if direct_blank else data.style,memories=data.memories,personaName=config['name'] if config['name']!='向导' else '',personaStyle=config['style'])
        if output_cap is not None:msg=msg.model_copy(update={"maxOutputTokens":output_cap})
        def deliver(result):
            with notes.lock,library_api.LOCK,LOCK,grant_lock():
                if data.grantId:
                    current_config()
                    revision=library_api.load_policy(home,root)["revision"]
                    result["agentGrant"]=agent_grants.receipt(data.grantId,identity,profile,revision,data.scopeId,capability,data.conversationId)
                if journal and data.conversationId:
                    current_config()
                    turn,draft_state=journal.record_chat(root,data.conversationId,record_revision,data.prompt,result,submitted_edit)
                    if turn:result["conversationTurnId"]=turn
                    if draft_state:result["draftState"]=draft_state
            return result
        def current_config():
            actual,now=scoped(data.path)
            with library_api.LOCK,LOCK,grant_lock():
                if now!=identity or load_profile(home,identity)["revision"]!=profile["revision"]:
                    raise HTTPException(409,"服务配置或工作区已变化，请重新发送")
                if data.grantId:
                    revision=library_api.load_policy(home,root)["revision"]
                    agent_grants.guard(data.grantId,identity,profile,revision,data.scopeId,capability,data.conversationId)
            return actual

        # Ordinary chat does not interpret plain text/JSON as tool commands.
        # An explicit manually loaded, versioned Skill opts into one bounded
        # native read-only scope preview, then exactly one matched follow-up.
        skill=None
        if (data.skillId is None)!=(data.skillVersion is None):
            raise HTTPException(422,"请明确选择 Skill 和版本")
        if data.skillId is not None:
            if profile["nativeTools"]!="supported":
                raise HTTPException(409,"请先通过原生工具调用测试；未通过不可执行 Skill")
            if data.materialGrant or data.memories:
                raise HTTPException(403,"Skill 范围探测不携带授权资料或记忆")
            with notes.lock:
                current_config()
                with database(root).begin() as db:
                    skill=guide_skills.selected(db,data.skillId,data.skillVersion)
        def latest_gate(callback,with_db=False):
            # Linearize scope admission with policy settings, profile changes,
            # and actual note/layout mutations. Once admitted an upstream
            # request may bill; cancellation/changes discard late results.
            with notes.lock,library_api.LOCK,LOCK,grant_lock(),database(root).begin() as db:
                current_config()
                ctx=library_api.context(home,root,db)
                if data.grantId:agent_grants.validate_scope(data.scopeId,identity,profile,ctx)
                if skill is not None:
                    guide_skills.selected(db,data.skillId,data.skillVersion)
                return callback(ctx,db) if with_db else callback(ctx)
        def meter(ctx,cost):
            if data.grantId:
                return agent_grants.admit(data.grantId,identity,profile,ctx["policy"]["revision"],data.scopeId,capability,data.conversationId,
                    cost,output_cap,lambda:usage(home,msg))
            return usage(home,msg)
        def scope_admit(ctx,token,payload_cost):
            measured={}
            def measure(evidence):
                measured["cost"]=payload_cost(evidence)
                return measured["cost"]
            def charge():
                if data.grantId:return meter(ctx,measured["cost"] if "cost" in measured else measure(""))
                return usage(home,msg)
            return guide_scopes.admit(data.scopeId,token,data.prompt,measure,identity,profile,ctx,charge)
        def admit(token,payload_cost):
            return latest_gate(lambda ctx:scope_admit(ctx,token,payload_cost))
        def late(admission):
            return latest_gate(lambda ctx:guide_scopes.verify_late(data.scopeId,admission,identity,profile,ctx))
        if skill is None:
            if data.memoryGrant:
                recalled,binding=latest_gate(lambda ctx:journal.admit_memory(root,data.memoryGrant,data.prompt,data.conversationId,profile,lambda:usage(home,msg),
                    (lambda texts:meter(ctx,ai.wire_chars(ai.complete_payload(msg.model_copy(update={"memories":texts}))))) if data.grantId else None))
                explicit=msg.model_copy(update={"memories":recalled})
                result=await await_call(request,lambda:ai.complete(explicit,provider=provider))
                latest_gate(lambda _:journal.verify_memory_late(root,binding))
            else:
                admission=admit(data.materialGrant,lambda evidence:ai.wire_chars(ai.complete_payload(msg,evidence)))
                result=await await_call(request,lambda:ai.complete(msg,admission["evidence"],provider=provider))
                late(admission)
            return deliver({**result,"replyOrigin":origin_receipt(identity,profile,data.prompt,result["reply"])})
        if data.domainMode:
            import c3_changes,c4_domain
            authorized_revision=None
            def native_gate(ctx,db,callback):
                with guide_scopes.LOCK,c3_changes.LOCK:
                    sc,_=domains.native_gate(root,db,ctx,data.scopeId,skill,authorized_revision,data.domainMode)
                    return callback(sc.get("changeRevision"),ctx,db)
            authorized_revision=latest_gate(lambda ctx,db:native_gate(ctx,db,lambda rev,*_:rev),True)
            tool={"type":"function","function":{"name":"propose_domain",
                 "description":"仅草拟本次明确的建星或建域。原生调用不能创建正式图谱或读出私有材料；获选项仍须用户审批。",
                 "parameters":c4_domain.DomainDraft.model_json_schema()}}
            kwargs=dict(provider=provider,skill=skill,tool=tool)
            def scoped_admit(cost):
                return latest_gate(lambda ctx,db:native_gate(ctx,db,lambda _rev,live,_db:
                    scope_admit(live,None,cost)),True)
            first_admission=scoped_admit(lambda _:ai.wire_chars(ai.skill_first_payload(msg,skill,tool,provider=provider)))
            first=await await_call(request,lambda:ai.skill_first(msg,**kwargs))
            late(first_admission)
            try:
                draft=c4_domain.DomainDraft.model_validate(first["arguments"])
                if draft.mode!=data.domainMode:raise ValueError
            except (ValidationError,ValueError):
                raise HTTPException(422,"原生候选与用户选择的建域模式不一致，不执行") from None
            plan,preview=latest_gate(lambda ctx,db:native_gate(ctx,db,lambda rev,live,conn:
                domains.native(root,conn,live,draft,data.scopeId,skill,rev)),True)
            receipt=dict(callId=first["callId"],tool="propose_domain",status="preview-only",confirmationRequired=True,
                         skillId=skill["id"],skillVersion=skill["version"],writesPerformed=0,proposalId=preview["proposalId"],version=preview["version"])
            second_admission=scoped_admit(lambda _:ai.wire_chars(ai.skill_followup_payload(msg,first,receipt,skill,provider=provider)))
            result=await await_call(request,lambda:ai.skill_followup(msg,first,receipt,**kwargs))
            late(second_admission)
            preview=latest_gate(lambda ctx,db:native_gate(ctx,db,lambda _rev,_live,conn:domains.register_native(root,conn,plan)),True)
            return deliver(dict(reply=result["reply"],skill=dict(id=skill["id"],version=skill["version"]),toolReceipt=receipt,
                        followup=True,domainProposal=preview,replyOrigin=origin_receipt(identity,profile,data.prompt,result["reply"],skill)))
        if data.proposalMode:
            import c3_changes
            selected_revision=None
            def check_native(ctx,db,callback):
                with guide_scopes.LOCK,c3_changes.LOCK:
                    scope,_=changes.native_gate(root,db,ctx,data.scopeId,skill,selected_revision)
                    return callback(scope.get("changeRevision"),ctx,db)
            selected_revision=latest_gate(lambda ctx,db:check_native(ctx,db,lambda rev,*_:rev),True)
            tool={"type":"function","function":{"name":"propose_changes",
                "description":"仅为明确授权的父任务草拟关系与依据变更，返回待确认提案。不提交、不读取原文。",
                "parameters":c3_changes.ModelDraft.model_json_schema()}}
            kwargs=dict(provider=provider,skill=skill,tool=tool)
            def scoped_admit(cost):
                return latest_gate(lambda ctx,db:check_native(ctx,db,lambda _rev,live,_db:(
                    scope_admit(live,None,cost))),True)
            first_admission=scoped_admit(lambda _:ai.wire_chars(ai.skill_first_payload(msg,skill,tool,provider=provider)))
            first=await await_call(request,lambda:ai.skill_first(msg,**kwargs))
            late(first_admission)
            try:draft=c3_changes.ModelDraft.model_validate(first["arguments"])
            except ValidationError:
                raise HTTPException(422,"原生关系提案的参数无效，未执行任何变更") from None
            plan,preview=latest_gate(lambda ctx,db:check_native(ctx,db,lambda rev,live,database_conn:
                changes.native(root,database_conn,live,draft,data.scopeId,skill,rev)),True)
            receipt=dict(callId=first["callId"],tool="propose_changes",status="preview-only",confirmationRequired=True,
                         skillId=skill["id"],skillVersion=skill["version"],writesPerformed=0,
                         proposalId=preview["proposalId"],version=preview["version"])
            second_admission=scoped_admit(lambda _:ai.wire_chars(ai.skill_followup_payload(msg,first,receipt,skill,provider=provider)))
            result=await await_call(request,lambda:ai.skill_followup(msg,first,receipt,**kwargs))
            late(second_admission)
            preview=latest_gate(lambda ctx,db:check_native(ctx,db,lambda _rev,_live,database_conn:
                changes.register_native(root,database_conn,plan)),True)
            return deliver(dict(reply=result["reply"],skill=dict(id=skill["id"],version=skill["version"]),toolReceipt=receipt,
                        followup=True,proposal=preview,replyOrigin=origin_receipt(identity,profile,data.prompt,result["reply"],skill)))
        tool=guide_skills.tool_definition()
        kwargs=dict(provider=provider,skill=skill,tool=tool)
        first_admission=admit(None,lambda _:ai.wire_chars(ai.skill_first_payload(msg,skill,tool,provider=provider)))
        first=await await_call(request,lambda:ai.skill_first(msg,**kwargs))
        late(first_admission)
        receipt=guide_skills.receipt(skill,first["scope"],first["callId"])
        # Second request rechecks current scope and actual full serialized
        # payload (including repeated instructions, native call and receipt).
        second_admission=admit(None,lambda _:ai.wire_chars(ai.skill_followup_payload(msg,first,receipt,skill,provider=provider)))
        result=await await_call(request,lambda:ai.skill_followup(msg,first,receipt,**kwargs))
        late(second_admission)
        return deliver(dict(reply=result["reply"],skill=dict(id=skill["id"],version=skill["version"]),toolReceipt=receipt,followup=True,
                    replyOrigin=origin_receipt(identity,profile,data.prompt,result["reply"],skill)))

    @api.post("/ai-note",dependencies=[Depends(authorize)])
    def ai_note(data:AINote,idempotency_key:UUID=Header()):
        # Only explicit creator action saves independent AI note. A signed
        # origin is bound to this actual workspace instance and raw response.
        with notes.lock:
            root,identity=scoped(data.path)
            metadata=verify_origin(identity,data)
            folder=root/"knowledge"
            if folder.resolve()!=root.resolve()/"knowledge":
                raise HTTPException(409,"笔记目录无效")
            engine=database(root)
            notes.recover(folder,engine)
            # Repeating a save for the exact same reply cannot make copies,
            # even with a fresh idempotency key. Stable note survives placement.
            uid=uuid5(NAMESPACE_URL,"cognisphere:guide-reply:"+metadata["replyId"])
            draft=notes.Draft(body=data.body,source="AI 笔记 · 向导回复")
            return notes.write_capture(folder,engine,draft,idempotency_key,metadata=metadata,new_id=uid)

    @api.get("/skills")
    def skills(path:str):
        with notes.lock:
            root=active_workspace(path)
            with database(root).begin() as db:
                return guide_skills.registry(db)

    @api.get("/skills/{uid}")
    def read_skill(uid:str,path:str):
        with notes.lock:
            root=active_workspace(path)
            with database(root).begin() as db:
                return guide_skills.find(db,uid)

    @api.post("/skills/copy",dependencies=[Depends(authorize)])
    def copy_skill(data:guide_skills.Copy):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                return guide_skills.copy(db,data)

    @api.put("/skills/{uid}",dependencies=[Depends(authorize)])
    def edit_skill(uid:str,data:guide_skills.Edit):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                return guide_skills.edit(db,uid,data)

    @api.get("/state")
    def state(path:str):
        with notes.lock:
            root=active_workspace(path)
            if journal and journal.draft_mode(root):journal.activate_drafts(root)
            with database(root).begin() as db:
                return read_state(db)

    @api.put("/draft",dependencies=[Depends(authorize)])
    def draft(data:Draft):
        with notes.lock:
            root=active_workspace(data.path)
            if journal and journal.draft_mode(root):
                journal.activate_drafts(root)
                raise HTTPException(403,"C6 已隔离各会话草稿；旧共享草稿不再可写")
            with database(root).begin() as db:
                return update_state(db,data,"draft")

    @api.post("/suggestions",dependencies=[Depends(authorize)])
    def suggestion(data:Suggestion):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                return update_state(db,data,"suggestion")

    @api.patch("/suggestions/{uid}",dependencies=[Depends(authorize)])
    def suggestion_status(uid:str,data:SuggestionStatus):
        with notes.lock:
            root=active_workspace(data.path)
            with database(root).begin() as db:
                return update_state(db,data,"status",uid)

    return api
