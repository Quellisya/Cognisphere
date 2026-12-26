"""S10-B Native assistant actions. Natural language selects a typed native tool,
never a text command or keyword executor. All writes still require C4 approval.
"""
from typing import Literal
import json
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field,ValidationError

import ai
import c3_changes as c3
import c4_domain as c4
import c5_analysis as c5
import guide_api
import guide_scopes
import guide_skills
import knowledge_map
import library_api
import notes
import surface_layout


class Request(c3.PathRequest):
    scopeId:c3.KEY
    grantId:c3.KEY
    conversationId:c3.KEY|None=None
    prompt:str=Field(min_length=1,max_length=12000)
    timeoutSeconds:int=Field(default=30,ge=1,le=60)


class Expansion(c3.Strict):
    goal:str=Field(min_length=1,max_length=500)
    graphId:c3.KEY|None=None
    version:int=Field(default=0,ge=0)
    focus:list[c3.KEY]=Field(default_factory=list,max_length=10)


class Action(c3.Strict):
    kind:Literal['draft-domain','expand-knowledge','clarify']
    domain:c4.DomainDraft|None=None
    expansion:Expansion|None=None
    question:str|None=Field(default=None,max_length=500)


TOOL={'type':'function','function':{'name':'choose_agent_action','description':'只能选择一个原生产品操作并返回完整草案或明确追问。','parameters':Action.model_json_schema()}}


def fail(status,code,message):c3.fail(status,code,message)


def parse(msg):
    try:
        calls=msg['tool_calls']
        if not isinstance(calls,list) or len(calls)!=1:raise ValueError
        call=calls[0];f=call['function'];uid=call['id']
        if call['type']!='function' or f['name']!='choose_agent_action' or not isinstance(uid,str) or not 1<=len(uid)<=160 or not isinstance(f['arguments'],str) or len(f['arguments'])>200000:raise ValueError
        action=Action.model_validate_json(f['arguments'])
        if action.kind=='draft-domain' and (action.domain is None or action.expansion or action.question):raise ValueError
        if action.kind=='expand-knowledge' and (action.expansion is None or action.domain or action.question):raise ValueError
        if action.kind=='clarify' and (action.domain or action.expansion or not str(action.question or '').strip()):raise ValueError
        return uid,action
    except (KeyError,TypeError,ValueError,ValidationError,IndexError,AttributeError):fail(422,'native-invalid','模型未返回合法的原生操作；没有执行任何产品工具。')


def domain_contract(draft,ctx,scope):
    # Intent preview contains no original note content, so it cannot assert
    # exact evidence or fabricate stable source references. C4 does its own
    # duplicate/source/permissions checks and formal approval separately.
    if not all(str(v or '').strip() for v in (draft.definition,draft.scope,draft.route)) or not draft.knowledge or not draft.relations:
        fail(422,'incomplete-domain','建星/建域候选必须包含定义、领域范围、学习路线、知识候选及候选关系；未执行。')
    nodes={n.id:n for n in draft.knowledge}
    if len(nodes)!=len(draft.knowledge) or len({c4.norm(n.name) for n in nodes.values()})!=len(nodes):fail(422,'duplicate-candidate','知识候选身份或名称重复，请使用明确领域限定。')
    if any(not str(n.definition or '').strip() or n.noteId or not set(n.dependsOn)<=nodes.keys() for n in nodes.values()):fail(422,'invalid-candidate','知识候选需定义、真实局部依赖，不可编造原笔记或稳定来源。')
    if any(r.source not in nodes or r.target not in nodes or r.source==r.target or r.evidence for r in draft.relations):fail(422,'invalid-relation','候选关系仅连接本次候选；未经原始依据核验，不能声称有正式关系证据。')
    if len({r.id for r in draft.relations})!=len(draft.relations) or set(nodes)&{r.id for r in draft.relations}:fail(422,'duplicate-candidate','候选关系身份重复。')
    sky=ctx['sky']
    if draft.galaxyId:
        g=sky.get(draft.galaxyId)
        if not g or draft.galaxyId not in scope['galaxyIds'] or g.get('kind')!='星系' or c4.norm(g.get('name',''))!=c4.norm(draft.galaxyName):fail(403,'scope','模型星系身份不在明确授权范围或名称不一致。')
    if draft.planetId:
        p=sky.get(draft.planetId)
        if not p or not surface_layout.is_planet(p,sky) or p.get('parent') not in scope['galaxyIds'] or c4.norm(p.get('name',''))!=c4.norm(draft.planetName) or (draft.galaxyId and p.get('parent')!=draft.galaxyId):fail(403,'scope','模型行星身份不在明确授权范围或名称不一致。')
    return draft


class Service:
    def __init__(self,grants,domains,analyses):
        self.grants=grants;self.domains=domains;self.analyses=analyses;self.home=domains.home
        self.active=domains.active;self.db=domains.db

    def context(self,data,root,db,capability):
        current=self.active(data.path)
        if current!=root:fail(409,'scope-changed','工作区已变化。')
        identity=guide_api.profile_id(root);profile=guide_api.load_profile(self.home,identity)
        if profile['nativeTools']!='supported' or profile['mode'] not in ('online','local') or not guide_api.ready(profile):fail(409,'native-probe','请先通过实际原生工具能力探测。')
        if profile.get('key') and profile['key'] in data.prompt:fail(422,'secret','消息不能包含服务密钥。')
        ctx=library_api.context(self.home,root,db);scope,chain=guide_scopes.get_scope(data.scopeId,identity,profile,ctx)
        if scope['parentId'] or not library_api.policy_for(ctx['policy'],set(scope['galaxyIds']))['send']:fail(403,'scope','仅允许明确授权父任务向模型发送本次必要内容。')
        self.grants.validate_scope(data.scopeId,identity,profile,ctx)
        self.grants.guard(data.grantId,identity,profile,ctx['policy']['revision'],data.scopeId,capability,data.conversationId)
        return identity,profile,ctx,scope,chain

    def payload(self,data,profile,ctx,scope,domain_skill,analysis_skill,cap,allowed,db):
        # Only stable IDs and names of explicitly scoped celestial bodies;
        # no note bodies, claims, credentials, chat history or arbitrary paths.
        sky=[dict(id=b['id'],name=b['name'],kind=b['kind'],parent=b.get('parent','')) for b in ctx['sky'].values() if b['id'] in scope['galaxyIds'] or (b.get('parent') in scope['galaxyIds'] and surface_layout.is_planet(b,ctx['sky']))]
        sky=sorted(sky,key=lambda b:b['id'])[:100]
        maps=[]
        if 'knowledge-expand' in allowed:
            # Existing graph identity, goal and node titles are authorized scope
            # metadata; only user prompt sent otherwise. Keep bounded context.
            rows,gids,_,_=self.analyses.maps.read(self.active(data.path),db,data.scopeId)
            maps=[dict(id=g['id'],goal=g['goal'],version=g['version'],nodes=[dict(id=n['id'],title=n['title']) for n in g['nodes'][:50]]) for g in rows.values() if g['galaxyIds']==gids][:12]
        system=('你是知穹本地产品工具选择器，必须调用 choose_agent_action 原生工具且只调用一次。'
                '按用户真实意图选择 draft-domain（建星或建域）, expand-knowledge（知识网络拓展）或 clarify（缺目标/范围时追问）。'
                '普通建星 mode=planet，仅星球经确认创建；明确批量建域 mode=domain，候选待用户确认。两类均提供完整定义、范围、学习路线、至少一个带定义知识候选及候选关系。'
                '知识ID用本次局部候选ID，关系只连接这些局部ID，禁止编造 noteId/evidence/实际完成或正式关系。'
                '拓展仅返回目标及当前图版本/焦点稳定ID，首图version=0、focus=[]；已有图须实际给出1–10焦点ID。'
                '未授权能力不得选择，不得尝试文件、任意代码、正式提交。所有候选未核验。')
        return {'model':guide_api.active_model(profile),'messages':[{'role':'system','content':system},{'role':'user','content':json.dumps(dict(request=data.prompt,allowedCapabilities=allowed,domainSkill={'id':domain_skill['id'],'version':domain_skill['version'],'instructions':domain_skill['instructions']},analysisSkill={'id':analysis_skill['id'],'version':analysis_skill['version'],'instructions':analysis_skill['instructions']},authorizedCelestial=sky,authorizedExpansionGraphs=maps),ensure_ascii=False)}], 'tools':[TOOL], 'tool_choice':{'type':'function','function':{'name':'choose_agent_action'}},'max_tokens':cap}

    def execute(self,data):
        root=self.active(data.path)
        with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,c5.LOCK,self.db(root).begin() as db:
            identity,profile,ctx,scope,chain=self.context(data,root,db,'skill-preview')
            view=self.grants.receipt(data.grantId,identity,profile,ctx['policy']['revision'],data.scopeId,'skill-preview',data.conversationId)
            allowed=[x for x in ('domain-draft','knowledge-expand') if x in view['capabilities']]
            if not allowed:fail(403,'capability','任务授权没有产品工具能力。')
            domain_skill=guide_skills.selected(db,'builtin:domain',1);analysis_skill=guide_skills.selected(db,'builtin:analysis',1)
            cap=self.grants.cap(data.grantId,identity,profile,ctx['policy']['revision'],data.scopeId,'skill-preview',data.conversationId)
            # Build all payload context within the same workspace transaction.
            payload=self.payload(data,profile,ctx,scope,domain_skill,analysis_skill,cap,allowed,db)
            cost=ai.wire_chars(payload);meter=ai.Message(mode=profile['mode'],endpoint=profile['endpoint'],model=guide_api.active_model(profile),prompt=data.prompt,allowPaid=profile['mode']=='online')
            self.grants.admit(data.grantId,identity,profile,ctx['policy']['revision'],data.scopeId,'skill-preview',data.conversationId,cost,cap,lambda:guide_scopes.admit(data.scopeId,None,data.prompt,lambda _:cost,identity,profile,ctx,lambda:self.analyses.usage(self.home,meter)))
        # No lock around external model I/O. Late response gets full guard again.
        msg,reported=c5.exchange(profile,guide_api.active_model(profile),payload,data.timeoutSeconds)
        if reported is not None and reported>cap:fail(502,'provider-budget','模型返回超过授权输出预算，未执行。')
        uid,action=parse(msg)
        with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,c5.LOCK,self.db(root).begin() as db:
            new_identity,live,ctx,scope,chain=self.context(data,root,db,'skill-preview')
            if new_identity!=identity or guide_scopes.config_key(live)!=guide_scopes.config_key(profile):fail(409,'scope-changed','模型或工作区已变化，迟返未执行。')
            receipt=dict(callId=uid,tool='choose_agent_action',status='preview-only',confirmationRequired=True,writesPerformed=0)
            if action.kind=='clarify':return dict(kind='clarification',message=action.question,toolReceipt=dict(receipt,status='clarify',confirmationRequired=False))
            if action.kind=='draft-domain':
                self.grants.guard(data.grantId,identity,live,ctx['policy']['revision'],data.scopeId,'domain-draft',data.conversationId)
                draft=domain_contract(action.domain,ctx,scope)
                skill=guide_skills.selected(db,'builtin:domain',1);sc,_=self.domains.native_gate(root,db,ctx,data.scopeId,skill,mode=draft.mode)
                plan,preview=self.domains.native(root,db,ctx,draft,data.scopeId,skill,sc.get('changeRevision'))
                preview=self.domains.register_native(root,db,plan)
                return dict(kind='domain-preview',domainProposal=preview,toolReceipt=dict(receipt,tool='universe.draft.create',proposalId=preview['proposalId'],version=preview['version'],skillId=skill['id'],skillVersion=skill['version']))
            self.grants.guard(data.grantId,identity,live,ctx['policy']['revision'],data.scopeId,'knowledge-expand',data.conversationId)
            expansion=action.expansion;rows,gids,_,_=self.analyses.maps.read(root,db,data.scopeId)
            expected=c4.uid(self.domains.ident(root),'map',gids,knowledge_map.normalized(expansion.goal))
            existing=rows.get(expected)
            if expansion.graphId and expansion.graphId!=expected or existing and expansion.graphId!=expected or expansion.version!=int((existing or {}).get('version',0)):
                fail(409,'map-version','拓展目标身份或版本已变化，请重新预览。')
            budget_view=self.grants.receipt(data.grantId,identity,live,ctx['policy']['revision'],data.scopeId,'knowledge-expand',data.conversationId)
            remaining=budget_view['remaining'];scope_view=guide_scopes.public_scope(scope,chain,ctx);per_call=budget_view['outputPerCall']
            if min(remaining['calls'],scope_view['remainingCalls'])<2 or remaining['outputTokens']<2*per_call or per_call<64:fail(429,'budget','后续真实图拓展须两个获准调用及足够输出预算。')
            max_input=min(remaining['inputChars'],scope_view['remainingInputChars'],500000)
            if max_input<1:fail(429,'budget','后续图拓展无输入预算。')
            max_output=min(2*per_call,50000)
            request=knowledge_map.Preview(path=data.path,scopeId=data.scopeId,goal=expansion.goal,version=expansion.version,focus=expansion.focus,maxInputChars=max_input,maxOutputTokens=max_output,maxFeeCents=remaining['feeCents'],timeoutSeconds=data.timeoutSeconds,allowPaid=budget_view['allowPaid'])
            view=self.analyses.maps.preview(root,db,request);plan=self.analyses.plans[view['previewToken']]
            plan.update(_s10GrantId=data.grantId,_s10ConversationId=data.conversationId,_s10Capability='knowledge-expand')
            return dict(kind='knowledge-expansion-preview',analysisPreview=view,expansionInput=request.model_dump(mode='json'),toolReceipt=dict(receipt,tool='knowledge.expand',graphId=view['graphId'],version=view['version'],skillId='builtin:analysis',skillVersion=1))

    def routes(self,authorize):
        api=APIRouter(prefix='/api/v2/agent/actions',dependencies=[Depends(authorize)],route_class=guide_api.RedactedRoute)
        @api.post('/preview')
        def preview(data:Request):return self.execute(data)
        return api

