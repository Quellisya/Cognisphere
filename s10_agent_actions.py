"""S10-B Native assistant actions. Natural language selects a typed native tool,
never a text command or keyword executor. All writes still require C4 approval.
"""
from typing import Literal
import json,re
from uuid import uuid4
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
from s10_action_receipts import Receipts
import e1_schedule,e1_goals
from datetime import date,timedelta


class Request(c3.PathRequest):
    scopeId:c3.KEY
    grantId:c3.KEY
    conversationId:c3.KEY|None=None
    prompt:str=Field(min_length=1,max_length=12000)
    timeoutSeconds:int=Field(default=30,ge=1,le=60)
    requestKey:c3.KEY|None=None


# Explicit candidate-only creation is a read-only preview shortcut, not a
# keyword executor. Ambiguous/composite instructions stay with the native agent.
def explicit_new_candidate_goal(prompt):
    raw=prompt.strip().rstrip('。.!！').strip()
    m=re.fullmatch(r'(?:请(?:帮我)?|帮我)?(?:新建|创建|生成|起草)(?:一份|一个|一张)?\s*(?:「([^「」]{1,120})」|“([^“”]{1,120})”|《([^《》]{1,120})》|([^「」“”《》()（）？，。；！：,;!?]{1,100}?))\s*的?候选知识(?:网络|图谱|图)(?:草案|草稿)?(?:[（(]([^()（）]{1,160})[）)])?',raw)
    if not m:return None
    goal=next(x.strip() for x in m.groups()[:4] if x is not None)
    if not goal or any(x in goal for x in ('并','然后','同时','不要','已有','建星','建域','创建星球','？','?')):return None
    # Never discard substantive scope restrictions or qualifications.
    qualifiers=set(re.split(r'[，,；;、]',m[5] or ''))
    if not {x.strip() for x in qualifiers}<={'','范围不限','由我先给候选','由你先给候选','由AI先给候选','全部待你确认','全部待我确认','待确认','未核验','不写入星图'}:return None
    return goal


class Expansion(c3.Strict):
    goal:str=Field(min_length=1,max_length=500)
    graphId:c3.KEY|None=None
    version:int=Field(default=0,ge=0)
    focus:list[c3.KEY]=Field(default_factory=list,max_length=10)


class PlanIntent(c3.Strict):
    goalIds:list[c3.KEY]=Field(min_length=1,max_length=100)
    expectedVersion:int=Field(ge=0)
    startDay:str|None=Field(default=None,max_length=10)
    horizonDays:int=Field(default=30,ge=1,le=180)


class RouteStage(c3.Strict):
    title:str=Field(min_length=1,max_length=240)
    # Only a literal name in the user's own prompt, never a provider-supplied ID.
    knowledgeName:str|None=Field(default=None,min_length=1,max_length=240)

class RouteDraft(c3.Strict):
    scope:str=Field(min_length=1,max_length=500)
    outcome:str=Field(min_length=1,max_length=500)
    deadline:str|None=Field(default=None,pattern=r'^\d{4}-\d{2}-\d{2}$')
    stages:list[RouteStage]=Field(min_length=1,max_length=12)

def goal_draft(route,prompt,db,ctx):
    # Resolve optional names LOCALLY and only if explicitly named by this user.
    # A hidden/missing/ambiguous target is an unbound stage, not a guessed ID.
    names={}
    for row in surface_layout.rows(db):
        title=row['name'].strip().casefold()
        if not title or title not in prompt.casefold():continue
        sky=ctx['sky'];planet=sky.get(row['planetId']);note=surface_layout.resolve(row['sourceNoteId'],ctx['aliases'])
        if not surface_layout.is_planet(planet,sky) or not surface_layout.active_body(row['planetId'],sky):continue
        gids={g for g in ctx['domain'].get(note,set()) if sky.get(g,{}).get('kind')=='星系'}|{planet['parent']}
        eligible=note in ctx['records'] and note not in ctx['strict'] and library_api.policy_for(ctx['policy'],gids)['read']
        # Count all actual active same-name objects, including unreadable ones.
        # Do not disclose their existence or silently pick the visible duplicate.
        names.setdefault(title,[]).append((row['knowledgeId'],eligible,row['name']))
    stages=[];conditions=[];bound=set()
    for stage in route.stages:
        title=stage.title.strip()
        if not title:fail(422,'route-input','路线阶段不能为空。')
        requested=(stage.knowledgeName or '').strip().casefold()
        ids=names.get(requested,[])
        # An overlapping shorter title is not a reliable explicit reference.
        ambiguous=any(requested and requested!=name and requested in name for name in names)
        k=ids[0][0] if len(ids)==1 and ids[0][1] and not ambiguous else None
        stages.append(dict(title=title,knowledgeId=k))
        if k and k not in bound:
            conditions.append(e1_goals.Condition(kind='independent-criterion',operator='verified',
                label='完整核验：'+ids[0][2],knowledgeId=k))
            bound.add(k)
        elif not k:
            # Unbound stages deliberately have no evidence inference.
            conditions.append(e1_goals.Condition(kind='independent-criterion',operator='verified',
                label='待选择核验对象：'+title))
    try:deadline=date.fromisoformat(route.deadline) if route.deadline else date.today()+timedelta(days=14)
    except ValueError:fail(422,'route-date','路线日期无效。')
    draft=e1_goals.Draft(types=['知识'],scope=route.scope,deadline=deadline.isoformat(),outcome=route.outcome,
        conditionMode='all',conditions=conditions,
        stageRecords=[e1_goals.Stage(**x) for x in stages])
    return draft.model_dump(exclude_none=True)|{'dayBudgetMinutes':None}

class Action(c3.Strict):
    kind:Literal['draft-domain','expand-knowledge','clarify','chat','plan-preview','draft-route']
    domain:c4.DomainDraft|None=None
    expansion:Expansion|None=None
    question:str|None=Field(default=None,max_length=500)
    message:str|None=Field(default=None,max_length=12000)
    plan:PlanIntent|None=None
    route:RouteDraft|None=None


TOOL={'type':'function','function':{'name':'choose_agent_action','description':'只能选择一个原生产品操作并返回完整草案或明确追问。','parameters':Action.model_json_schema()}}


def expansion_tool(maps,direct=False):
    """Per-request schema: new goals contain no map identity; extension choices come only from authorized metadata."""
    tool=json.loads(json.dumps(TOOL))
    definitions=tool['function']['parameters']['$defs']
    if not direct:
        props=tool['function']['parameters']['properties']
        props['kind']['enum'].remove('draft-route');props.pop('route')
        definitions.pop('RouteDraft');definitions.pop('RouteStage')
    base=definitions['Expansion']
    def branch(properties,required):
        return dict(type='object',additionalProperties=False,properties=properties,required=required)
    new=branch(dict(goal=base['properties']['goal'],
                    graphId={'type':'null'},version={'type':'integer','enum':[0]},
                    focus={'type':'array','maxItems':0,'items':{'type':'string'}}),['goal'])
    existing=[branch(dict(goal={'type':'string','enum':[g['goal']]},
                    graphId={'type':'string','enum':[g['id']]},
                    version={'type':'integer','enum':[g['version']]},
                    focus={'type':'array','minItems':1,'maxItems':10,'uniqueItems':True,
                           'items':{'type':'string','enum':[n['id'] for n in g['nodes']]}}),
                    ['goal','graphId','version','focus']) for g in maps if g['nodes']]
    definitions['Expansion']={'oneOf':[new,*existing]} if existing else new
    return tool


def fail(status,code,message):c3.fail(status,code,message)


def expansion_contract(expansion,expected,existing,offered):
    chosen=next((g for g in offered if g['id']==expected),None)
    if existing is None:
        if chosen is not None:fail(409,'map-version','拓展目标在模型请求期间已消失，请重新预览。')
        if expansion.graphId is not None or expansion.version!=0 or expansion.focus:
            fail(409,'map-version','新拓展图必须省略图身份（或为 null）、版本为 0、焦点为空。')
        return expansion.goal
    if (expansion.graphId!=expected or not chosen or
            expansion.version!=chosen['version'] or expansion.version!=existing['version'] or
            knowledge_map.normalized(expansion.goal)!=knowledge_map.normalized(chosen['goal']) or
            knowledge_map.normalized(existing['goal'])!=knowledge_map.normalized(chosen['goal'])):
        fail(409,'map-version','拓展目标不在本次已授权图目录或其版本已变化，请重新选择。')
    if not expansion.focus or len(set(expansion.focus))!=len(expansion.focus) or not set(expansion.focus)<={n['id'] for n in chosen['nodes']} or not set(expansion.focus)<={n['id'] for n in existing['nodes']}:
        fail(409,'map-version','续拓展须使用本次已授权且仍有效的真实焦点。')
    return existing['goal']


def parse(msg):
    try:
        calls=msg['tool_calls']
        if not isinstance(calls,list) or len(calls)!=1:raise ValueError
        call=calls[0];f=call['function'];uid=call['id']
        if call['type']!='function' or f['name']!='choose_agent_action' or not isinstance(uid,str) or not 1<=len(uid)<=160 or not isinstance(f['arguments'],str) or len(f['arguments'])>200000:raise ValueError
        action=Action.model_validate_json(f['arguments'])
        present={k for k in ('domain','expansion','question','message','plan','route') if getattr(action,k) is not None}
        required={'draft-domain':'domain','expand-knowledge':'expansion','clarify':'question','chat':'message','plan-preview':'plan','draft-route':'route'}[action.kind]
        if present!={required} or required in ('question','message') and not getattr(action,required).strip():raise ValueError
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
        self.active=domains.active;self.db=domains.db;self.receipts=getattr(grants,'native_receipts',None) or Receipts()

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

    def plan_context(self,root,db,ctx,scope):
        ws,raw,plan,gs,reviews,finished=e1_schedule.current(db,root)
        active={gid:g for gid,g in gs.items() if e1_schedule.active(g)}
        plots={p['knowledgeId']:p for p in surface_layout.rows(db)}
        def inside(uid):
            p=plots.get(uid);sky=ctx['sky'];pid=p.get('planetId') if p else None
            return bool(pid and pid in sky and surface_layout.active_body(pid,sky) and sky[pid].get('parent') in scope['galaxyIds'])
        if not active or any(not g['knowledgeIds'] or not all(inside(k) for k in g['knowledgeIds']) for g in active.values()):return None
        return dict(version=plan['version'],goalIds=sorted(active),binding=e1_schedule.signature(ws,raw,gs,reviews,finished,root))

    def payload(self,data,profile,ctx,scope,domain_skill,analysis_skill,cap,allowed,db,authorized_plan):
        # Only stable IDs and names of explicitly scoped celestial bodies;
        # no note bodies, claims, credentials, chat history or arbitrary paths.
        sky=[dict(id=b['id'],name=b['name'],kind=b['kind'],parent=b.get('parent','')) for b in ctx['sky'].values() if b['id'] in scope['galaxyIds'] or (b.get('parent') in scope['galaxyIds'] and surface_layout.is_planet(b,ctx['sky']))]
        sky=sorted(sky,key=lambda b:b['id'])[:100]
        maps=[]
        if 'knowledge-expand' in allowed and not scope.get('directBlank'):
            # Existing graph identity, goal and node titles are authorized scope
            # metadata; only user prompt sent otherwise. Keep bounded context.
            rows,gids,_,_=self.analyses.maps.read(self.active(data.path),db,data.scopeId)
            maps=[dict(id=g['id'],goal=g['goal'],version=g['version'],nodes=[dict(id=n['id'],title=n['title']) for n in g['nodes'][:50]]) for g in rows.values() if g['galaxyIds']==gids][:12]
        plan_context={k:authorized_plan[k] for k in ('version','goalIds')} if authorized_plan else None
        plan_skill=guide_skills.selected(db,'builtin:study-plan',1) if plan_context else None
        system=('你是知穹的 AI 向导青穹，服务学习成果评估，不是教学平台或可任意写图的代码 Agent。'
                '职责是帮助发现未知、提出候选知识网络、建星建域及学习计划；只有用户明确选择并确认的候选才可纳入个人知识网，进入待建状态；正式掌握、建设度与成长奖励需要另行真实独立核验，候选确认本身不代表学习成果。'
                '你是本地产品工具选择器，必须调用 choose_agent_action 原生工具且只调用一次；普通问答用 chat，意图或目标不清必须 clarify，而不是编造一个执行结果。'
                '按用户真实意图选择 draft-domain（建星或建域）, expand-knowledge（知识网络拓展）或 clarify（缺目标/范围时追问）。'
                '普通建星 mode=planet，仅星球经确认创建；明确批量建域 mode=domain，候选待用户确认。两类均提供完整定义、范围、学习路线、至少一个带定义知识候选及候选关系。'
                '知识ID用本次局部候选ID，关系只连接这些局部ID，禁止编造 noteId/evidence/实际完成或正式关系。'
                '拓展新图只填写用户语义目标，graphId 必须省略或 null，version 省略或 0、focus 省略或 []；服务端生成图身份。'
                '请求生成候选知识网络、概念图或知识图谱草案时选 expand-knowledge，不是建星建域；范围不限不需要追问。不要把仅待确认的候选变成正式知识。'
                '例如空图目录中“拓展 CSAPP”合法工具参数：{"kind":"expand-knowledge","expansion":{"goal":"CSAPP"}}。'
                '续拓展已有图须逐字选 authorizedExpansionGraphs 里真实 goal、id 作为 graphId、对应 version 以及该图1–10个唯一现存焦点 ID。禁止发明、猜测或自行生成身份/版本/焦点，也不能把已有图当成新图。目标或焦点找不到、多个目标不明确时 clarify。'
                '未授权能力不得选择，不得尝试文件、任意代码、正式提交。所有候选未核验。')
        if scope.get('directBlank'):
            system+=' 用户提出安排学习路线、设定目标、如何检验成果时，用 draft-route，仅给 scope、outcome、stages（有序成果阶段），不要误用需要现有目标的日历排程 plan-preview。未指定日期省略 deadline；stage.knowledgeName 仅能原样引用用户输入中主动点名的知识名，不要猜 ID。没有实际知识可生成自由阶段。单纯讨论仍用 chat。'
        system+=' Ordinary conversation uses chat with message only. For scheduling use plan-preview with exact authorizedPlan goalIds/version and horizonDays, no fabricated goals. If no authorizedPlan, clarify. No tool commits. Explicit ordinary planet requests must use mode=planet; only explicit domain batch uses mode=domain.'
        return {'model':guide_api.active_model(profile),'messages':[{'role':'system','content':system},{'role':'user','content':json.dumps(dict(request=data.prompt,allowedCapabilities=allowed,domainSkill={'id':domain_skill['id'],'version':domain_skill['version'],'instructions':domain_skill['instructions']},analysisSkill={'id':analysis_skill['id'],'version':analysis_skill['version'],'instructions':analysis_skill['instructions']},authorizedCelestial=sky,authorizedExpansionGraphs=maps,authorizedPlan=plan_context,planSkill={k:plan_skill[k] for k in ('id','version','instructions')} if plan_skill else None),ensure_ascii=False)}], 'tools':[expansion_tool(maps,bool(scope.get('directBlank')))], 'tool_choice':{'type':'function','function':{'name':'choose_agent_action'}},'max_tokens':cap}

    def execute(self,data):
        if not data.requestKey:return self._execute(data)
        root=self.active(data.path)
        with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,c5.LOCK,self.db(root).begin() as db:
            identity,profile,ctx,scope,chain=self.context(data,root,db,'skill-preview')
            grant=self.grants.guard(data.grantId,identity,profile,ctx['policy']['revision'],data.scopeId,'skill-preview',data.conversationId)
            binding=(data.grantId,grant['signature'],data.scopeId,data.conversationId,'action')
            entry,replay=self.receipts.claim(binding,data.requestKey,data.model_dump(mode='json'),grant['deadline'])
            if entry is None:return replay
        try:
            result=self._execute(data);self.receipts.finish(entry,result=result);return result
        except BaseException as exc:
            self.receipts.finish(entry,error=exc);raise

    def _execute(self,data):
        root=self.active(data.path)
        with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,c5.LOCK,self.db(root).begin() as db:
            identity,profile,ctx,scope,chain=self.context(data,root,db,'skill-preview')
            view=self.grants.receipt(data.grantId,identity,profile,ctx['policy']['revision'],data.scopeId,'skill-preview',data.conversationId)
            allowed=[x for x in ('domain-draft','knowledge-expand','plan-preview','chat') if x in view['capabilities']]
            if view.get('direct') and scope.get('directBlank'):allowed.append('draft-route')
            if not allowed:fail(403,'capability','任务授权没有产品工具能力。')
            domain_skill=guide_skills.selected(db,'builtin:domain',1);analysis_skill=guide_skills.selected(db,'builtin:analysis',1)
            cap=self.grants.cap(data.grantId,identity,profile,ctx['policy']['revision'],data.scopeId,'skill-preview',data.conversationId)
            # Build all payload context within the same workspace transaction.
            with e1_goals.LOCK,e1_schedule.LOCK:
                authorized_plan=self.plan_context(root,db,ctx,scope) if 'plan-preview' in allowed else None
            explicit=explicit_new_candidate_goal(data.prompt) if view.get('direct') and scope.get('directBlank') and 'knowledge-expand' in allowed else None
            if explicit:
                offered=[]
            else:
                payload=self.payload(data,profile,ctx,scope,domain_skill,analysis_skill,cap,allowed,db,authorized_plan)
                offered=json.loads(payload['messages'][1]['content'])['authorizedExpansionGraphs']
                payload=ai.deepseek_native_payload(payload,mode=profile['mode'],base=guide_api.destination(profile))
                cost=ai.wire_chars(payload);meter=ai.Message(mode=profile['mode'],endpoint=profile['endpoint'],model=guide_api.active_model(profile),prompt=data.prompt,allowPaid=profile['mode']=='online')
                self.grants.admit(data.grantId,identity,profile,ctx['policy']['revision'],data.scopeId,'skill-preview',data.conversationId,cost,cap,lambda:guide_scopes.admit(data.scopeId,None,data.prompt,lambda _:cost,identity,profile,ctx,lambda:self.analyses.usage(self.home,meter)))
        if explicit:
            # No provider call for this local dispatch. Generation retains its
            # normal capability, budgets, version checks and candidate-only merge.
            uid='local-preview-'+uuid4().hex
            action=Action(kind='expand-knowledge',expansion=Expansion(goal=explicit))
        else:
            msg,reported=c5.exchange(profile,guide_api.active_model(profile),payload,data.timeoutSeconds)
            if reported is not None and reported>cap:fail(502,'provider-budget','模型返回超过授权输出预算，未执行。')
            uid,action=parse(msg)
        with notes.lock,library_api.LOCK,guide_api.LOCK,guide_scopes.LOCK,c3.LOCK,c5.LOCK,self.db(root).begin() as db:
            new_identity,live,ctx,scope,chain=self.context(data,root,db,'skill-preview')
            if new_identity!=identity or guide_scopes.config_key(live)!=guide_scopes.config_key(profile):fail(409,'scope-changed','模型或工作区已变化，迟返未执行。')
            receipt=dict(callId=uid,tool='choose_agent_action',status='preview-only',confirmationRequired=True,writesPerformed=0)
            if explicit:receipt['dispatch']='explicit-local-preview'
            if action.kind=='clarify':return dict(kind='clarification',message=action.question,toolReceipt=dict(receipt,status='clarify',confirmationRequired=False))
            if action.kind=='chat':
                self.grants.guard(data.grantId,identity,live,ctx['policy']['revision'],data.scopeId,'chat',data.conversationId)
                return dict(kind='chat',message=action.message,toolReceipt=dict(receipt,status='chat',confirmationRequired=False))
            if action.kind=='plan-preview':
                self.grants.guard(data.grantId,identity,live,ctx['policy']['revision'],data.scopeId,'plan-preview',data.conversationId)
                skill=guide_skills.selected(db,'builtin:study-plan',1)
                if 'draft_learning_plan' not in skill['capabilities']:fail(403,'skill-capability','Learning plan tool is not authorized by the exact built-in Skill')
                with e1_goals.LOCK,e1_schedule.LOCK:
                    p=action.plan;available=self.plan_context(root,db,ctx,scope)
                    if not available or available!=authorized_plan or sorted(set(p.goalIds))!=available['goalIds'] or len(p.goalIds)!=len(set(p.goalIds)) or p.expectedVersion!=available['version']:
                        fail(409,'plan-scope','Plan requires all affected active goals in the approved scope and an unchanged version')
                    try:request=e1_schedule.Preview(path=data.path,version=p.expectedVersion,action='replan',startDay=date.fromisoformat(p.startDay) if p.startDay else None,horizonDays=p.horizonDays)
                    except (ValidationError,ValueError):fail(422,'plan-input','Invalid plan preview dates')
                    def permitted_diff(before,after):
                        old={t['id']:t for t in before['tasks']};new={t['id']:t for t in after['tasks']}
                        allowed_ids=set(available['goalIds'])
                        for tid in old.keys()|new.keys():
                            if old.get(tid)==new.get(tid):continue
                            for task in (old.get(tid),new.get(tid)):
                                if task and (task.get('locked') or not ({task.get('goal')}|set(task.get('shared',[])))<=allowed_ids):
                                    fail(409,'plan-scope','Actual plan diff affects locked or unapproved goals; use the full planner')
                    preview=e1_schedule.preview_locked(root,db,request,permitted_diff)
                return dict(kind='plan-preview',planPreview=preview,toolReceipt=dict(receipt,tool='learning.plan.preview',version=preview['version'],skillId=skill['id'],skillVersion=skill['version']))
            if action.kind=='draft-route':
                if not scope.get('directBlank') or not view.get('direct'):fail(403,'direct-route','请使用已启用的直接向导。')
                draft=goal_draft(action.route,data.prompt,db,ctx)
                return dict(kind='route-draft',routeDraft=draft,toolReceipt=dict(receipt,tool='learning.goal.draft'))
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
            if scope.get('directBlank') and (existing or expansion.graphId or expansion.focus or expansion.version):fail(409,'explicit-map','请选择已有知识图再续拓；直接向导不会发送现有图的内容。')
            canonical_goal=expansion_contract(expansion,expected,existing,offered)
            budget_view=self.grants.receipt(data.grantId,identity,live,ctx['policy']['revision'],data.scopeId,'knowledge-expand',data.conversationId)
            remaining=budget_view['remaining'];scope_view=guide_scopes.public_scope(scope,chain,ctx);per_call=budget_view['outputPerCall']
            if min(remaining['calls'],scope_view['remainingCalls'])<2 or remaining['outputTokens']<2*per_call or per_call<64:fail(429,'budget','后续真实图拓展须两个获准调用及足够输出预算。')
            max_input=min(remaining['inputChars'],scope_view['remainingInputChars'],500000)
            if max_input<1:fail(429,'budget','后续图拓展无输入预算。')
            max_output=min(2*per_call,50000)
            request=knowledge_map.Preview(path=data.path,scopeId=data.scopeId,goal=canonical_goal,version=expansion.version,focus=expansion.focus,maxInputChars=max_input,maxOutputTokens=max_output,maxFeeCents=remaining['feeCents'],timeoutSeconds=data.timeoutSeconds,allowPaid=budget_view['allowPaid'])
            view=self.analyses.maps.preview(root,db,request,output_per_call=per_call);plan=self.analyses.plans[view['previewToken']]
            plan.update(_s10GrantId=data.grantId,_s10ConversationId=data.conversationId,_s10Capability='knowledge-expand')
            return dict(kind='knowledge-expansion-preview',analysisPreview=view,expansionInput=request.model_dump(mode='json'),toolReceipt=dict(receipt,tool='knowledge.expand',graphId=view['graphId'],version=view['version'],skillId='builtin:analysis',skillVersion=1))

    def routes(self,authorize):
        api=APIRouter(prefix='/api/v2/agent/actions',dependencies=[Depends(authorize)],route_class=guide_api.RedactedRoute)
        @api.post('/preview')
        def preview(data:Request):return self.execute(data)
        return api

