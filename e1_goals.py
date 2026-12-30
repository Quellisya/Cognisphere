"""E1 owner-local learning outcomes. Agreement, schedule progress and evidence
are distinct. Canonical state lives alongside the legacy projection, which never
contains private proof content. Preview is bounded, ephemeral and write-free.
"""
from collections import OrderedDict
from copy import deepcopy
from datetime import date, datetime, timezone
from threading import RLock
from time import monotonic
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, uuid4, uuid5
import json
import logging
import secrets

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

import c3_changes as c3
import guide_api
import library_api as library
import notes
import surface_layout as surface

LOCK=RLock()
RECORDS='e1_goal_records'
RECEIPTS='e1_goal_receipts'
PREVIEWS=OrderedDict()
TTL=600
LIMIT=512
SCHEDULE_OPS={'create','adopt','edit','pause','resume','record-completion','reopen'}
ID=Annotated[str,Field(min_length=1,max_length=128)]
Token=Annotated[str,Field(pattern=r'^[a-f0-9]{64}$')]
Kind=Literal['mock-score','official-score','independent-criterion','personal-artifact']
Op=Literal['create','edit','adopt','pause','resume','record-completion','reopen','bind-exam','bind-task','record-official','withdraw-evidence']

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True,str_strip_whitespace=True)

class Condition(Strict):
    id:ID|None=None
    kind:Kind
    label:str=Field(min_length=1,max_length=500)
    operator:Literal['at-least','pass','verified']
    threshold:int|None=Field(default=None,ge=0,le=1000000)
    scale:int|None=Field(default=None,ge=1,le=1000000)
    knowledgeId:ID|None=None
    taskId:ID|None=None
    criterionIndex:int|None=Field(default=None,ge=0,lt=32)
    personalScope:str|None=Field(default=None,min_length=1,max_length=2000)

class Stage(Strict):
    id:ID|None=None
    title:str=Field(min_length=1,max_length=500)
    knowledgeId:ID|None=None
    taskId:ID|None=None
    nodeId:ID|None=None
    done:bool=False
    skipped:str=Field(default='',max_length=128)

class Draft(Strict):
    types:list[Literal['考试','实践','知识','能力','探索']]=Field(min_length=1,max_length=5)
    scope:str=Field(min_length=1,max_length=500)
    deadline:str=Field(min_length=10,max_length=10,pattern=r'^\d{4}-\d{2}-\d{2}$')
    outcome:str=Field(min_length=1,max_length=2000)
    dayBudgetMinutes:int|None=Field(default=None,ge=1,le=1440)
    restDays:list[Annotated[int,Field(ge=0,le=6)]]=Field(default_factory=list,max_length=7)
    conditionMode:Literal['all','any']='all'
    conditions:list[Condition]=Field(default_factory=list,max_length=100)
    stageRecords:list[Stage]=Field(default_factory=list,max_length=500)

class OfficialResult(Strict):
    score:int|None=Field(default=None,ge=0,le=1000000)
    maxScore:int|None=Field(default=None,ge=1,le=1000000)
    passed:bool|None=None

class PreviewRequest(Strict):
    path:str
    operation:Op
    goalId:ID|None=None
    expectedRevision:int|str|None=None
    draft:Draft|None=None
    reason:str|None=Field(default=None,min_length=1,max_length=1000)
    conditionId:ID|None=None
    examId:ID|None=None
    taskId:ID|None=None
    criterionIndex:int|None=Field(default=None,ge=0,lt=32)
    evidenceId:ID|None=None
    replaceEvidenceId:ID|None=None
    result:OfficialResult|None=None
    source:str|None=Field(default=None,min_length=1,max_length=500)
    proofText:str|None=Field(default=None,min_length=1,max_length=32000)
    attested:bool|None=None

class Confirm(Strict):
    path:str
    previewToken:Token
    requestKey:ID

class Cancel(Strict):
    path:str
    previewToken:Token

class Detail(Strict):
    path:str
    goalId:ID
    evidenceId:ID


def _at():
    return datetime.now(timezone.utc).isoformat()


def _id(seed,label):
    return str(uuid5(NAMESPACE_URL,'cognisphere:e1:'+seed+':'+label))


def _dump(obj):
    return c3.canonical(obj)


def _get(db, table, uid, field='snapshot'):
    if not surface.has(db,table):return None
    key='goal_id' if table==RECORDS else 'id'
    raw=db.scalar(text(f'SELECT {field} FROM {table} WHERE {key}=:id'),dict(id=uid))
    return json.loads(raw) if raw is not None else None


def _legacy_record(uid,snapshot,context):
    stages=[]
    for i,old in enumerate(snapshot.get('stages',[])):
        node=old.get('node')
        plot=next((p for p in context['layout'] if p['knowledgeId']==node),None)
        if not plot and node in context['notes']:
            plot=context['primary'].get(surface.resolve(node,context['aliases']))
        body=context['bodies'].get(node)
        title=plot['name'] if plot else body['name'] if body else '既有阶段 '+str(i+1)
        stages.append(dict(id=_id(uid,'legacy-stage:'+str(i)),title=title,knowledgeId=plot['knowledgeId'] if plot else None,
                           taskId=None,nodeId=node,done=old.get('done',False),skipped=old.get('skipped','')))
    return dict(id=uid,revision='legacy:'+c3.digest(snapshot),state='legacy-review-required',
                types=snapshot['types'],scope=snapshot['scope'],deadline=snapshot['deadline'],outcome=snapshot['outcome'],
                dayBudgetMinutes=None,restDays=[],conditionMode='all',conditions=[],stageRecords=stages,
                evidence=[],history=[],legacyBudget=snapshot.get('budget'))


def is_managed(db,uid):
    return surface.has(db,RECORDS) and db.scalar(text(f'SELECT 1 FROM {RECORDS} WHERE goal_id=:id'),dict(id=uid)) is not None


def route_goal_active(db,uid):
    """Legacy manual route remains accessible; managed paused/completed are inert."""
    managed=_get(db,RECORDS,uid,'record')
    return managed is None or managed['state']=='active'


def _record(db,uid,context):
    canonical=_get(db,RECORDS,uid,'record')
    if canonical is not None:return canonical
    old=_get(db,'long_goals',uid)
    return _legacy_record(uid,old,context) if old is not None else None


def _records(db,context):
    canonical={uid:json.loads(raw) for uid,raw in db.execute(text(f'SELECT goal_id,record FROM {RECORDS}'))} if surface.has(db,RECORDS) else {}
    out=[]
    if surface.has(db,'long_goals'):
        for uid,raw in db.execute(text('SELECT id,snapshot FROM long_goals ORDER BY rowid DESC')):
            record=canonical.pop(uid,None)
            out.append(record if record is not None else _legacy_record(uid,json.loads(raw),context))
    if canonical:raise HTTPException(409,'学习目标与兼容投影不一致')
    return out


def affected_goal_impact(db,ctx,entities,related_tasks):
    """D1/D4 preview dependency, supplementing legacy route-node references.

    Only existing canonical objects/task bindings, current E1 conditions and
    active explicitly bound evidence are named. A valid archived object remains
    relevant to restoration. No private proof, rule content or history leaks.
    Revision plus exact affected IDs/signature is bound by the caller's preview
    HMAC; no goal, historical receipt or task is modified here.
    """
    if not surface.has(db,RECORDS):return [],[]
    aliases=ctx['aliases'];sky=ctx.get('sky',ctx.get('bodies',{}));records=ctx['records']
    targets={surface.resolve(uid,aliases) for uid in entities}
    valid=set(sky)|set(records)
    valid.update(p['knowledgeId'] for p in surface.rows(db) if p['planetId'] in sky and surface.resolve(p['sourceNoteId'],aliases) in records)
    targets&=valid
    task_ids={tid for tid,task in related_tasks if surface.resolve(task.get('body_id',''),aliases) in targets}
    summaries=[];stamps=[]
    for gid,raw in db.execute(text(f'SELECT goal_id,record FROM {RECORDS} ORDER BY goal_id')):
        goal=json.loads(raw)
        if not isinstance(goal,dict) or goal.get('id')!=gid:raise HTTPException(409,'目标影响记录无效')
        def target(uid):return bool(uid) and surface.resolve(uid,aliases) in targets
        stage_ids=[];indices=[]
        for i,s in enumerate(goal['stageRecords']):
            if target(s.get('knowledgeId')) or target(s.get('nodeId')) or s.get('taskId') in task_ids:
                stage_ids.append(s['id']);indices.append(i+1)
        conditions={r['id']:r for r in goal['conditions']}
        condition_ids={cid for cid,rule in conditions.items() if target(rule.get('knowledgeId')) or rule.get('taskId') in task_ids}
        evidence_ids=[]
        for e in goal['evidence']:
            if e.get('state')=='active' and e.get('conditionId') in conditions and e.get('kind')=='cognitive-task' and e.get('taskId') in task_ids:
                evidence_ids.append(e['id']);condition_ids.add(e['conditionId'])
        if not indices and not condition_ids and not evidence_ids:continue
        summary=dict(id=gid,affectedStages=indices,affectedStageIds=stage_ids,affectedConditionIds=sorted(condition_ids),affectedEvidenceIds=sorted(evidence_ids))
        summaries.append(summary)
        stamps.append(dict(revision=goal['revision'],**summary))
    # Relevant real task evidence may be corrected after impact preview even if
    # its goal agreement version is unchanged. Bind exact affected task state,
    # but never include its raw history in the public response.
    proof=[]
    if summaries and task_ids and surface.has(db,'verification'):
        proof=[dict(taskId=tid,revision=rev,digest=c3.digest(json.loads(raw))) for tid,rev,raw in db.execute(text('SELECT task,revision,state FROM verification ORDER BY task')) if tid in task_ids]
    return summaries,[stamps,proof] if summaries else []


def _assessment(db,context,record):
    import e1_evidence
    return e1_evidence.assess(db,context,record)


def _public(db,context,record,assessment=None):
    if record is None:return None
    assessment=assessment if assessment is not None else _assessment(db,context,record)
    result={k:deepcopy(v) for k,v in record.items() if k!='evidence'}
    result['evidence']=[{k:deepcopy(v) for k,v in ev.items() if k!='proofText'} for ev in record['evidence']]
    result['assessment']=assessment
    result['currentStatus']='needs-evidence' if record['state']=='completed' and assessment['status']!='met' else assessment['status']
    result['effectiveActive']=record['state']=='active'
    return result


def scheduler_inputs(db,root):
    # No assessment or skill read is necessary to determine lifecycle. Preserve
    # shared knowledge IDs, not names; invalid/missing current knowledge is not
    # an active scheduling target. Legacy old plans remain manually visible.
    context=surface.load_context(db,root)
    out=[]
    for goal in _records(db,context):
        ids=[]
        def add(uid):
            if uid and _knowledge(context,uid) is not None and uid not in ids:ids.append(uid)
        for stage in goal['stageRecords']:add(stage.get('knowledgeId'))
        for condition in goal['conditions']:add(condition.get('knowledgeId'))
        out.append(dict(id=goal['id'],revision=goal['revision'],state=goal['state'],effectiveActive=goal['state']=='active',
                        deadline=goal['deadline'],dayBudgetMinutes=goal['dayBudgetMinutes'],restDays=goal['restDays'],
                        knowledgeIds=ids,stages=deepcopy(goal['stageRecords']),outcome=goal['outcome'],scope=goal['scope']))
    return out


def _knowledge(ctx,uid):
    if '_e1_plots' not in ctx:ctx['_e1_plots']={p['knowledgeId']:p for p in ctx['layout']}
    p=ctx['_e1_plots'].get(uid)
    if not p or not surface.is_planet(ctx['bodies'].get(p['planetId']),ctx['bodies']) or not surface.active_body(p['planetId'],ctx['bodies']):return None
    if surface.resolve(p['sourceNoteId'],ctx['aliases']) not in ctx['notes']:return None
    return p


def _task(db,uid):
    return _get(db,'cognitive_tasks',uid)


def _matches(context,task,knowledge_id):
    if not knowledge_id:return True
    plot=_knowledge(context,knowledge_id)
    if not plot:return False
    body=surface.resolve(task.get('body_id',''),context['aliases'])
    return body in (knowledge_id,surface.resolve(plot['sourceNoteId'],context['aliases']))


def _actual_exam(db,ctx,uid):
    import e1_evidence
    actual=e1_evidence.mock_attempt(db,ctx,uid)
    if actual is None:return None
    row=db.scalar(text('SELECT snapshot FROM exams WHERE id=:id'),dict(id=uid))
    paper=json.loads(row)['paper']
    title='模拟卷 · '+(paper.get('scope') or uid)
    return dict(id=uid,title=title,**actual)


def options(db,ctx,kind,query,limit):
    items=[]
    if kind=='knowledge':
        for p in ctx['layout']:
            if _knowledge(ctx,p['knowledgeId']):items.append(dict(id=p['knowledgeId'],knowledgeId=p['knowledgeId'],title=p['name'],
                                                                    noteId=surface.resolve(p['sourceNoteId'],ctx['aliases'])))
    elif kind=='task' and surface.has(db,'cognitive_tasks'):
        for uid,raw in db.execute(text('SELECT id,snapshot FROM cognitive_tasks ORDER BY rowid DESC')):
            t=json.loads(raw);body=surface.resolve(t.get('body_id',''),ctx['aliases'])
            p=next((p for p in ctx['layout'] if body in (p['knowledgeId'],surface.resolve(p['sourceNoteId'],ctx['aliases']))),None)
            if p and not _knowledge(ctx,p['knowledgeId']):continue
            items.append(dict(id=uid,taskId=uid,title=t['scope'],knowledgeId=p['knowledgeId'] if p else None,source=t['source'],
                              criteria=[dict(index=i,dimension=v['dimension'],text=v['standard']) for i,v in enumerate(t['criteria'])]))
    elif kind=='exam' and surface.has(db,'exams'):
        for uid, in db.execute(text('SELECT id FROM exams WHERE submitted=1 ORDER BY rowid DESC')):
            item=_actual_exam(db,ctx,uid)
            if item:items.append(item)
    q=query.casefold().strip()
    items=[item for item in items if q in item['title'].casefold() or q in item['id'].casefold()]
    return dict(kind=kind,items=items[:limit],total=len(items),workspaceId=ctx['workspaceId'])


def _need(condition,status,message):
    if not condition:raise HTTPException(status,message)


def _validate_condition(db,ctx,rule,prior):
    kind=rule['kind'];op=rule['operator'];threshold=rule['threshold'];scale=rule['scale']
    k=rule['knowledgeId'];t=rule['taskId'];ix=rule['criterionIndex'];personal=rule['personalScope']
    if kind in ('mock-score','official-score'):
        _need(op=='at-least' or (kind=='official-score' and op=='pass'),422,'成绩条件操作不适用')
        _need((threshold is not None and scale is not None and threshold<=scale) if op=='at-least' else threshold is None and scale is None,422,'请约定完整的成绩尺度与阈值')
        _need(not any(v is not None for v in (k,t,ix,personal)),422,'成绩不等于知识核验/实践')
    else:
        _need(op=='verified' and threshold is None and scale is None,422,'独立核验不使用正式成绩或模拟分数')
        _need(ix is None or t is not None,422,'核验标准必须绑定实际任务')
        _need(personal is not None if kind=='personal-artifact' else personal is None,422,'仅实践条件声明个人贡献')
        _need(kind!='personal-artifact' or (t is None or ix is not None),422,'实践条件需明确应用/迁移核验标准')
        if k and not (prior and prior.get('knowledgeId')==k):_need(_knowledge(ctx,k) is not None,422,'选择真实活动知识')
        if t and not (prior and prior.get('taskId')==t and prior.get('criterionIndex')==ix):
            task=_task(db,t)
            _need(task is not None and _matches(ctx,task,k),422,'实际任务与知识不匹配')
            _need(ix is None or ix<len(task['criteria']),422,'核验标准不存在')
            if kind=='personal-artifact':_need(task['source']=='外部成果' and task['criteria'][ix]['dimension'] in ('应用','迁移'),422,'需实际个人成果的应用/迁移核验')


def _draft(db,ctx,request,old,seed):
    draft=request.draft.model_dump()
    try:date.fromisoformat(draft['deadline'])
    except ValueError:raise HTTPException(422,'目标截止日期无效') from None
    _need(len(set(draft['types']))==len(draft['types']) and len(set(draft['restDays']))==len(draft['restDays']),422,'类别或休息日重复')
    draft['restDays']=sorted(draft['restDays'])
    prior_rules={r['id']:r for r in (old['conditions'] if old else [])}
    prior_stages={s['id']:s for s in (old['stageRecords'] if old else [])}
    kept=set()
    for i,rule in enumerate(draft['conditions']):
        uid=rule['id'];prior=prior_rules.get(uid)
        _need(uid is None or prior is not None,422,'条件ID必须来自当前目标或由系统新建')
        if prior:
            _need({k:v for k,v in rule.items() if k!='label'}=={k:prior.get(k) for k in rule if k!='label'},409,'改变已约定条件的事实需要新条件ID，旧凭据不会自动继承')
        _validate_condition(db,ctx,rule,prior)
        rule['id']=uid or _id(seed,'condition:'+str(i))
        _need(rule['id'] not in kept,422,'条件ID重复');kept.add(rule['id'])
    evidence=deepcopy(old['evidence']) if old else []
    removed=set(prior_rules)-kept
    for ev in evidence:
        if ev['conditionId'] in removed and ev['state']=='active':
            ev['state']='withdrawn';ev['version']+=1;ev['withdrawReason']='用户在目标修订中移除了关联条件'
    used=set()
    for i,stage in enumerate(draft['stageRecords']):
        uid=stage['id'];prior=prior_stages.get(uid)
        _need(uid is None or prior is not None,422,'阶段ID必须来自当前目标或由系统新建')
        k,t,node=(stage[x] for x in ('knowledgeId','taskId','nodeId'))
        if prior:
            _need((k,t,node)==tuple(prior.get(x) for x in ('knowledgeId','taskId','nodeId')),409,'替换阶段实际对象须创建新阶段ID')
        else:
            if k:_need(_knowledge(ctx,k) is not None,422,'阶段知识不是活动的实际知识')
            if t:
                task=_task(db,t);_need(task is not None and _matches(ctx,task,k),422,'阶段任务与实际知识不匹配')
            _need(node is None or node==k,422,'阶段导航必须绑定真实知识ID，不以笔记或标题猜测')
            stage['nodeId']=k
        stage['id']=uid or _id(seed,'stage:'+str(i))
        _need(stage['id'] not in used,422,'阶段ID重复')
        _need(stage['skipped']=='' or (prior and stage['skipped']==prior['skipped']) or stage['skipped'] in used,422,'阶段跳过来源须是实际先前阶段ID')
        used.add(stage['id'])
    return draft,evidence,removed


def _event(record,seed,operation,at,data=None):
    record['history'].append(dict(id=_id(seed,'event'),operation=operation,at=at,**(data or {})))


def _fields(request):
    common={'path','operation','goalId','expectedRevision','reason'}
    fields={'create':{'draft'},'adopt':{'draft'},'edit':{'draft'},'pause':set(),'resume':set(),
            'record-completion':set(),'reopen':set(),'bind-exam':{'conditionId','examId'},
            'bind-task':{'conditionId','taskId','criterionIndex'},'record-official':{'conditionId','result','source','proofText','attested','replaceEvidenceId'},
            'withdraw-evidence':{'evidenceId'}}[request.operation]
    _need(not (set(request.model_dump(exclude_none=True))-common-fields),422,'目标操作包含无关字段')


def _plan(db,ctx,request,seed,at):
    _fields(request);op=request.operation
    old=_record(db,request.goalId,ctx) if request.goalId else None
    if op=='create':_need(request.goalId is None and request.expectedRevision is None and request.draft is not None,422,'新建目标不能覆盖已有目标')
    else:
        _need(old is not None,404,'目标不存在')
        _need(request.expectedRevision==old['revision'] and type(request.expectedRevision) is type(old['revision']),409,'目标版本已变化，请重新预览')
        _need((old['state']=='legacy-review-required')==(op=='adopt'),409,'旧目标必须显式采用新约定')
    before_assess=_assessment(db,ctx,old) if old else None
    if op in ('create','edit','adopt'):
        _need(request.draft is not None,422,'需要目标约定草稿')
        _need(not old or old['state']!='completed',409,'完成目标不可直接改约定，请按实际失效证据重新开启')
        draft,evidence,removed=_draft(db,ctx,request,old,seed)
        after=dict(id=old['id'] if old else _id(seed,'goal'),revision=1 if op in ('adopt','create') else old['revision']+1,
                   state='active' if op in ('adopt','create') else old['state'],**draft,evidence=evidence,history=deepcopy(old['history']) if old else [])
        _event(after,seed,op,at,dict(removedConditionIds=sorted(removed),reason=request.reason))
    else:
        after=deepcopy(old);after['revision']+=1
        detail={}
        if op=='pause':
            _need(old['state']=='active',409,'仅活动目标可以暂停');after['state']='paused'
        elif op=='resume':
            _need(old['state']=='paused',409,'仅暂停目标可以恢复');after['state']='active'
        elif op=='record-completion':
            _need(old['state']=='active' and before_assess['status']=='met' and bool(old['conditions']),409,'当前目标尚无足够约定依据，不能记录完成')
            after['state']='completed';detail.update(assessmentFingerprint=before_assess['fingerprint'],conditions=deepcopy(before_assess['conditions']),metrics=deepcopy(before_assess['metrics']))
        elif op=='reopen':
            _need(old['state']=='completed' and before_assess['status']!='met',409,'仅历史完成而当前待补证的目标可以显式重新开启');after['state']='active'
        elif op=='withdraw-evidence':
            ev=next((e for e in after['evidence'] if e['id']==request.evidenceId),None)
            _need(ev is not None and ev['state']=='active' and request.reason is not None,422,'需要实际活动凭据和撤回原因')
            ev.update(state='withdrawn',version=ev['version']+1,withdrawReason=request.reason,withdrawnAt=at);detail['evidenceId']=ev['id']
        else:
            rule=next((r for r in after['conditions'] if r['id']==request.conditionId),None)
            _need(rule is not None,422,'请选择当前目标的实际条件')
            active=[e for e in after['evidence'] if e['conditionId']==rule['id'] and e['state']=='active']
            new=dict(id=_id(seed,'evidence'),conditionId=rule['id'],state='active',version=1,recordedAt=at)
            if op=='bind-exam':
                _need(rule['kind']=='mock-score' and request.examId and _actual_exam(db,ctx,request.examId),422,'仅绑定实际已提交已评分的模拟卷')
                _need(not any(e.get('examId')==request.examId for e in active),409,'同一实际模拟卷已绑定')
                new.update(kind='exam-attempt',examId=request.examId)
            elif op=='bind-task':
                _need(rule['kind'] in ('independent-criterion','personal-artifact') and request.taskId is not None,422,'仅绑定实际独立核验任务')
                task=_task(db,request.taskId);ix=request.criterionIndex
                _need(task is not None and _matches(ctx,task,rule['knowledgeId']),422,'实际任务与知识不匹配')
                _need(rule['taskId'] is None or rule['taskId']==request.taskId,422,'该条件已冻结指定任务')
                if rule['kind']=='independent-criterion' and (rule['taskId'] is not None or rule['knowledgeId'] is not None):
                    _need(rule['criterionIndex']==ix,422,'不允许把已约定的完整任务核验替换为单项标准')
                else:_need(rule['criterionIndex'] is None or rule['criterionIndex']==ix,422,'该条件已冻结指定核验标准')
                _need(ix is None or ix<len(task['criteria']),422,'核验标准不存在')
                if rule['kind']=='personal-artifact':_need(task['source']=='外部成果' and ix is not None and task['criteria'][ix]['dimension'] in ('应用','迁移'),422,'个人成果须指定实际应用/迁移核验')
                _need(not any(e.get('taskId')==request.taskId and e.get('criterionIndex')==ix for e in active),409,'同一实际核验已绑定')
                new.update(kind='cognitive-task',taskId=request.taskId,criterionIndex=ix)
            elif op=='record-official':
                _need(rule['kind']=='official-score' and request.result and request.source and request.proofText and request.attested is True,422,'正式成绩需要用户明确提供、确认的实际凭据')
                result=request.result.model_dump(exclude_none=True)
                numeric='score' in result or 'maxScore' in result
                _need((not numeric or ('score' in result and 'maxScore' in result and result['score']<=result['maxScore'])) and bool(result),422,'正式结果需要真实完整分数尺度或明确通过状态')
                _need(rule['operator']!='at-least' or numeric,422,'约定成绩阈值需要实际完整分数')
                _need(rule['operator']!='pass' or 'passed' in result,422,'通过条件需要明确通过结果，不从分数猜测')
                _need((not active and request.replaceEvidenceId is None) or (len(active)==1 and active[0]['id']==request.replaceEvidenceId),409,'替换正式凭据须指定当前旧凭据')
                if active:active[0].update(state='withdrawn',version=active[0]['version']+1,withdrawReason='用户提交替代正式成绩凭据',withdrawnAt=at)
                new.update(kind='official-record',result=result,source=request.source,proofText=request.proofText,proofStatus='user-attested-external',attested=True)
            after['evidence'].append(new);detail['evidenceId']=new['id']
        _event(after,seed,op,at,dict(reason=request.reason,**detail))
    after_assess=_assessment(db,ctx,after)
    raw_plan=db.scalar(text('SELECT snapshot FROM planner WHERE id=1')) if surface.has(db,'planner') else None
    config=json.loads(raw_plan) if raw_plan else {}
    impact=dict(scheduleChanged=False,scheduleAutoAdjustmentPossible=op in SCHEDULE_OPS and bool(config.get('e1') and config.get('autoReplan')),knowledgeChanged=False,rewardsChanged=False,historyRetained=True,affectedGoalId=after['id'])
    if old and old['state']!=after['state']:impact['lifecycleChanged']=True
    report=dict(operation=op,before=_public(db,ctx,old,before_assess),after=_public(db,ctx,after,after_assess),impact=impact,blocking=[])
    return report,after,c3.digest([old,before_assess,after,after_assess])


def _schema(db):
    db.execute(text(f'CREATE TABLE IF NOT EXISTS {RECORDS} (goal_id TEXT PRIMARY KEY, record TEXT NOT NULL)'))
    db.execute(text(f'CREATE TABLE IF NOT EXISTS {RECEIPTS} (profile TEXT NOT NULL, request_key TEXT NOT NULL, token TEXT NOT NULL, receipt TEXT NOT NULL, PRIMARY KEY(profile,request_key), UNIQUE(profile,token))'))
    db.execute(text('CREATE TABLE IF NOT EXISTS long_goals (id TEXT PRIMARY KEY,snapshot TEXT NOT NULL)'))


def _legacy_projection(record):
    stages=[]
    # Only actual navigable saved nodes, never invented note/planet IDs. A
    # free-form stage remains a real E1 stage, but no fake route edge is made.
    for stage in record['stageRecords']:
        if stage['nodeId']:
            skipped=stage['skipped']
            byid=next((s['nodeId'] for s in record['stageRecords'] if s['id']==skipped),None)
            stages.append(dict(node=stage['nodeId'],done=stage['done'],skipped=byid or skipped))
    budget=record['dayBudgetMinutes']
    return dict(types=record['types'],scope=record['scope'],deadline=record['deadline'],outcome=record['outcome'],
                budget=str(budget)+' 分钟/日' if budget is not None else '未约定日预算',stages=stages)


def _persist(db,record):
    _schema(db)
    db.execute(text(f'INSERT OR REPLACE INTO {RECORDS} VALUES (:id,:data)'),dict(id=record['id'],data=_dump(record)))
    db.execute(text('INSERT INTO long_goals (id,snapshot) VALUES (:id,:data) ON CONFLICT(id) DO UPDATE SET snapshot=excluded.snapshot'),
               dict(id=record['id'],data=_dump(_legacy_projection(record))))


def _prune():
    for token,entry in list(PREVIEWS.items()):
        if monotonic()>=entry['expires']:PREVIEWS.pop(token,None)
    while len(PREVIEWS)>=LIMIT:PREVIEWS.popitem(last=False)


def _profile(root):return guide_api.profile_id(root)


def router(active_workspace,database,authorize):
    api=APIRouter(prefix='/api/v2/learning/goals',route_class=guide_api.RedactedRoute)
    guard=[Depends(authorize)]

    @api.get('')
    def get_goals(path:str,goalId:str|None=None):
        with notes.lock,library.LOCK,c3.LOCK,LOCK:
            root=active_workspace(path)
            with database(root).begin() as db:
                db.exec_driver_sql('BEGIN')
                ctx=surface.load_context(db,root)
                if goalId is not None:
                    snapshot=_get(db,'long_goals',goalId)
                    _need(snapshot is not None,404,'实际学习目标不存在')
                    goal=_get(db,RECORDS,goalId,'record') or _legacy_record(goalId,snapshot,ctx)
                    return dict(workspaceId=ctx['workspaceId'],goals=[_public(db,ctx,goal)])
                return dict(workspaceId=ctx['workspaceId'],goals=[_public(db,ctx,g) for g in _records(db,ctx)])

    @api.get('/options')
    def get_options(path:str,kind:Literal['knowledge','task','exam'],query:str=Query('',max_length=500),limit:int=Query(30,ge=1,le=100)):
        with notes.lock,library.LOCK,c3.LOCK,LOCK:
            root=active_workspace(path)
            with database(root).begin() as db:
                db.exec_driver_sql('BEGIN')
                return options(db,surface.load_context(db,root),kind,query,limit)

    @api.post('/evidence-detail',dependencies=guard)
    def evidence_detail(request:Detail):
        with notes.lock,library.LOCK,c3.LOCK,LOCK:
            root=active_workspace(request.path)
            with database(root).begin() as db:
                record=_get(db,RECORDS,request.goalId,'record')
                ev=next((e for e in record['evidence'] if e['id']==request.evidenceId),None) if record else None
                _need(ev is not None,404,'目标凭据不存在')
                return dict(goalId=record['id'],evidenceId=ev['id'],evidence=ev,source=ev.get('source'),proofText=ev.get('proofText'))

    @api.post('/preview',dependencies=guard)
    def preview(request:PreviewRequest):
        with notes.lock,library.LOCK,c3.LOCK,LOCK:
            root=active_workspace(request.path);profile=_profile(root)
            token=secrets.token_hex(32);at=_at()
            with database(root).begin() as db:
                db.exec_driver_sql('BEGIN')
                report,_,fingerprint=_plan(db,surface.load_context(db,root),request,token,at)
            active_workspace(request.path);_need(_profile(root)==profile,409,'工作区实例已经变化')
            _prune();PREVIEWS[token]=dict(profile=profile,request=request,at=at,fingerprint=fingerprint,expires=monotonic()+TTL)
            return dict(previewToken=token,**report)

    @api.post('/cancel',dependencies=guard)
    def cancel(request:Cancel):
        with LOCK:
            root=active_workspace(request.path);profile=_profile(root)
            entry=PREVIEWS.get(request.previewToken)
            if entry and entry['profile']==profile:PREVIEWS.pop(request.previewToken,None)
            return dict(cancelled=True)

    @api.post('/confirm',dependencies=guard)
    def confirm(request:Confirm):
        with notes.lock,library.LOCK,c3.LOCK,LOCK:
            root=active_workspace(request.path);profile=_profile(root)
            with database(root).begin() as db:
                db.exec_driver_sql('BEGIN IMMEDIATE')
                if surface.has(db,RECEIPTS):
                    previous=db.execute(text(f'SELECT token,receipt FROM {RECEIPTS} WHERE profile=:profile AND request_key=:key'),dict(profile=profile,key=request.requestKey)).first()
                    if previous:
                        _need(previous.token==request.previewToken,409,'确认键已用于另一个预览')
                        return json.loads(previous.receipt)
                    duplicate=db.scalar(text(f'SELECT 1 FROM {RECEIPTS} WHERE profile=:profile AND token=:token'),dict(profile=profile,token=request.previewToken))
                    _need(not duplicate,409,'预览已经确认过')
                entry=PREVIEWS.get(request.previewToken)
                _need(entry and entry['profile']==profile and monotonic()<entry['expires'],409,'预览过期、已取消或属于其他实例，请重新预览')
                ctx=surface.load_context(db,root)
                report,record,fingerprint=_plan(db,ctx,entry['request'],request.previewToken,entry['at'])
                _need(fingerprint==entry['fingerprint'],409,'目标或实际依据已变化，请重新预览')
                active_workspace(request.path);_need(_profile(root)==profile,409,'工作区实例已经变化')
                _persist(db,record)
                receipt=dict(changeId=_id(request.previewToken,'change'),operation=entry['request'].operation,goal=report['after'],workspaceId=ctx['workspaceId'])
                db.execute(text(f'INSERT INTO {RECEIPTS} VALUES (:profile,:key,:token,:data)'),dict(profile=profile,key=request.requestKey,token=request.previewToken,data=_dump(receipt)))
                active_workspace(request.path)
            PREVIEWS.pop(request.previewToken,None)
        # Real scheduling feedback is a separate, previously authorized action.
        # Goal commit is already durable; never invoke on GET, replay or a
        # completed goal's evidence-only correction/withdrawal.
        if receipt['operation'] in SCHEDULE_OPS:
            try:
                active_workspace(request.path)
                if _profile(root)==profile:
                    import e1_schedule
                    e1_schedule.replan_on_change(root,database,'goal-changed',receipt['changeId'])
            except Exception:
                # Unit/goal state must not disappear on an optional scheduling
                # failure. Authoritative planner state/report is read separately.
                logging.getLogger(__name__).warning('E1 authorized planner feedback failed for committed change %s',receipt['changeId'])
        return receipt
    return api
