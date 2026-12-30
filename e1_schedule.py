"""E1 deterministic, workspace-local activity planner. No grading or model calls.
One persisted planner snapshot backs calendar, board, route and guide projections.
"""
from collections import defaultdict
from datetime import date, datetime, timedelta
import hashlib
import json
import secrets
from threading import RLock
from time import time
from typing import Literal
from uuid import NAMESPACE_URL, uuid5

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

import echoes
import surface_layout as surface
import notes
import library_api
import c3_changes

LOCK = RLock()
PREVIEWS = {}
TTL = 300


def fail(message, code='plan-conflict', status=409):
    raise HTTPException(status, detail={'code':code,'message':message})


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def stable(*parts):
    return str(uuid5(NAMESPACE_URL, canonical(parts)))


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Config(Strict):
    budget:int=Field(ge=1,le=1440)
    rest:list[int]=Field(max_length=6)
    startup:bool=False
    autoReplan:bool=False


class TaskEdit(Strict):
    id:str|None=None
    title:str=Field(min_length=1,max_length=200)
    goal:str=Field(min_length=1,max_length=128)
    shared:list[str]=Field(default_factory=list,max_length=128)
    day:date
    minutes:int=Field(ge=1,le=1440)
    done:bool=False
    locked:bool=False
    stageId:str|None=None


class Preview(Strict):
    path:str
    version:int=Field(ge=0)
    action:Literal['configure','upsert','remove','replan']
    config:Config|None=None
    task:TaskEdit|None=None
    taskId:str|None=None
    startDay:date|None=None
    horizonDays:int=Field(default=30,ge=1,le=180)


class Confirm(Strict):
    path:str
    version:int=Field(ge=0)
    previewToken:str=Field(min_length=1,max_length=128)
    requestKey:str=Field(min_length=1,max_length=128)


def workspace_id(db):
    return db.scalar(text('SELECT id FROM workspaces'))


def raw_plan(db):
    raw=db.scalar(text('SELECT snapshot FROM planner WHERE id=1')) if surface.has(db,'planner') else None
    return json.loads(raw or '{}')


def managed(db):
    return bool(raw_plan(db).get('e1'))


def normalize(raw, workspace):
    tasks=[]
    for index,t in enumerate(raw.get('tasks',[])):
        row=dict(t)
        row.setdefault('id',stable(workspace,'legacy-planned-task',index,t))
        row.setdefault('kind','manual');row.setdefault('locked',False)
        row.setdefault('shared',[]);row.setdefault('done',False)
        tasks.append(row)
    # V1 JavaScript getDay: Sunday=0; canonical E1 date.weekday: Monday=0.
    rest=sorted(raw.get('rest',[]) if raw.get('e1') else [(n+6)%7 for n in raw.get('rest',[])])
    return dict(version=raw.get('version',0),budget=raw.get('budget',60),rest=rest,startup=raw.get('startup',False),autoReplan=raw.get('autoReplan',False),tasks=tasks)


def goals(db,root):
    import e1_goals
    return {g['id']:g for g in e1_goals.scheduler_inputs(db,root)}


def review_records(db):
    units=echoes.units(db,readonly=True)
    # Preserve historic legacy records, but modern completion requires the
    # immutable accepted E6 receipt and a consumed cycle.
    finished=set()
    if surface.has(db,'echo_history'):
        for cycle,raw in db.execute(text('SELECT cycle,evidence FROM echo_history')):
            event=json.loads(raw)
            if event.get('evaluationReceipt') is not None and (event.get('consumesCycle') is not True or not echoes.receipt_valid(db,event)):continue
            finished.add(cycle)
    from e6_reviews import read_settings,current_policy
    settings=read_settings(db)
    aliases=surface.aliases(db);layout=surface.rows(db)
    raw=db.scalar(text('SELECT data FROM sky WHERE id=1')) if surface.has(db,'sky') else None
    bodies={b['id']:b for b in json.loads(raw or '[]')}
    live=[p for p in layout if surface.active_body(p['planetId'],bodies)]
    by_knowledge={p['knowledgeId']:p for p in live}
    by_note=surface.primary_index(live,aliases)
    result={}
    for unit in units.values():
        body=surface.resolve(unit.get('body_id') or '',aliases)
        target=by_knowledge.get(unit.get('knowledgeId') or body) or by_note.get(body)
        if not target:continue  # no guessed association by wording/planet membership
        planet=target['planetId'];gals=[];ancestor=planet;seen=set()
        while ancestor and ancestor not in seen and ancestor in bodies:
            seen.add(ancestor);actual=bodies[ancestor]
            if actual.get('kind')=='星系':gals.append(ancestor)
            ancestor=actual.get('parent')
        cfg=current_policy(settings,planet,sorted(gals))
        if cfg['frequency']=='暂停' or cfg['intent']=='仅收录':continue
        due=unit['due'].astimezone().date().isoformat()
        result[unit['id']]=dict(id=unit['id'],cycle=unit['cycle'],knowledgeId=target['knowledgeId'],title=unit['scope']+' · '+unit['dimension'],due=due,minutes=unit['minutes'])
    return result,finished


def current(db,root):
    workspace=workspace_id(db); raw=raw_plan(db);plan=normalize(raw,workspace)
    gs=goals(db,root);reviews,finished=review_records(db)
    return workspace,raw,plan,gs,reviews,finished


def active(goal):
    return bool(goal and goal.get('effectiveActive') and goal.get('state')=='active')


def goal_limit(goal):
    value=goal.get('dayBudgetMinutes') if goal else None
    return value if isinstance(value,int) and not isinstance(value,bool) and value>0 else None


def stage_order(goal, stage_id):
    for index,stage in enumerate(goal.get('stages',[]) if goal else []):
        if stage['id']==stage_id:return index,stage
    return None,None


def overlay(plan,reviews,finished,gs):
    rows=[]
    for task in plan['tasks']:
        row=dict(task)
        row.pop('status',None)
        if row.get('kind')=='review':
            if row.get('reviewCycle') in finished:row['done']=True
            elif not reviews.get(row.get('reviewUnitId')) or reviews[row['reviewUnitId']]['cycle']!=row.get('reviewCycle'):row['status']='unavailable';row['done']=False
            else:row['done']=False
        if not row.get('done') and not active(gs.get(row.get('goal'))):row['status']='inactive'
        rows.append(row)
    return dict(plan,tasks=rows)


def bounded_day(task,gs,plan):
    d=date.fromisoformat(task['day']);g=gs.get(task['goal'])
    return active(g) and goal_limit(g) is not None and d.weekday() not in plan['rest'] and d.weekday() not in g.get('restDays',[]) and task['day']<=str(g['deadline'])


def conflict(code,message,**fields):return dict(code=code,message=message,**fields)


def validate(plan,gs):
    problems=[];workspace=defaultdict(int);per_goal=defaultdict(int);ids=set();cycles=set();stages=defaultdict(list)
    for task in plan['tasks']:
        uid=task['id'];gid=task['goal'];day=task['day'];g=gs.get(gid)
        if uid in ids:problems.append(conflict('duplicate-task','同一任务 ID 重复。',taskId=uid))
        ids.add(uid)
        if task.get('kind')=='review':
            cycle=task.get('reviewCycle')
            if cycle in cycles:problems.append(conflict('duplicate-review','同一实际复习周期重复。',taskId=uid))
            cycles.add(cycle)
        if task.get('done') or task.get('status') in ('inactive','unavailable'):continue
        workspace[day]+=task['minutes'];per_goal[(gid,day)]+=task['minutes']
        if not bounded_day(task,gs,plan):problems.append(conflict('calendar-constraint','任务与目标有效状态、预算、休息日或截止日冲突；可调整时间、范围或目标。',taskId=uid,goalId=gid,day=day))
        if task.get('stageId'):
            index,stage=stage_order(g,task['stageId'])
            if index is None:problems.append(conflict('unknown-stage','阶段已不可用。',taskId=uid,goalId=gid))
            else:stages[gid].append((index,day,uid))
    for day,minutes in workspace.items():
        if minutes>plan['budget']:problems.append(conflict('workspace-budget','共享工作区当天分钟超限；请增加时间或调整计划。',day=day))
    for (gid,day),minutes in per_goal.items():
        limit=goal_limit(gs.get(gid))
        if limit is None or minutes>limit:problems.append(conflict('goal-budget','目标当天分钟超限或预算未设置。',goalId=gid,day=day))
    for gid,rows in stages.items():
        rows.sort();last=''
        for _,day,uid in rows:
            if day<last:problems.append(conflict('stage-order','阶段日期与原学习顺序冲突。',taskId=uid,goalId=gid,day=day))
            last=max(last,day)
    return problems


def plan_reviews(plan,gs,reviews,finished,start,horizon,workspace):
    # Preserve manual, completed and locked rows byte-for-byte. Recompute only the
    # unlocked review tasks from their real current cycle and active goal memberships.
    fixed=[];old={};blocked=[];existing_cycle=set();floating=[]
    end=start+timedelta(days=horizon-1)
    for t in plan['tasks']:
        if t.get('kind')!='review':
            if (not t.get('done') and not t.get('locked') and t.get('status') not in ('inactive','unavailable')
                and date.fromisoformat(t['day'])<=end and active(gs.get(t['goal']))):floating.append(t)
            else:fixed.append(t)
        elif t.get('done') or t.get('locked') or t.get('status')=='unavailable':
            fixed.append(t);existing_cycle.add(t.get('reviewCycle'))
        else:old[t.get('reviewCycle')]=t
    used=defaultdict(int);goal_used=defaultdict(int);stage_dates=defaultdict(list)
    def occupy(t):
        if t.get('status') not in ('inactive','unavailable') and t['day']>=start.isoformat():
            used[t['day']]+=t['minutes'];goal_used[(t['goal'],t['day'])]+=t['minutes']
        if t.get('stageId') and not t.get('done') and t.get('status') not in ('inactive','unavailable'):
            i,_=stage_order(gs.get(t['goal']),t['stageId'])
            if i is not None:stage_dates[t['goal']].append((i,date.fromisoformat(t['day'])))
    for t in fixed:occupy(t)
    def order(t):
        g=gs[t['goal']];i,_=stage_order(g,t.get('stageId'))
        return str(g['deadline']),g['id'],i if i is not None else 100000,t['day'],t['id']
    for t in sorted(floating,key=order):
        g=gs[t['goal']];i,_=stage_order(g,t.get('stageId'));min_day=start;max_day=min(end,date.fromisoformat(str(g['deadline'])))
        if i is not None:
            lower=[d for j,d in stage_dates[g['id']] if j<i];upper=[d for j,d in stage_dates[g['id']] if j>i]
            if lower:min_day=max(min_day,max(lower))
            if upper:max_day=min(max_day,min(upper))
        def fits(d):
            ds=d.isoformat();cap=goal_limit(g)
            return (min_day<=d<=max_day and cap is not None and d.weekday() not in plan['rest'] and d.weekday() not in g.get('restDays',[])
                    and used[ds]+t['minutes']<=plan['budget'] and goal_used[(g['id'],ds)]+t['minutes']<=cap)
        preferred=date.fromisoformat(t['day']);chosen=preferred if fits(preferred) else next((min_day+timedelta(days=k) for k in range(max(0,(max_day-min_day).days+1)) if fits(min_day+timedelta(days=k))),None)
        if chosen is None:
            blocked.append(conflict('task-capacity','未锁定任务无法在真实阶段顺序、锁定项、截止和预算内重排；保留原任务并等待调整。',taskId=t['id'],goalId=g['id']))
            fixed.append(t);occupy(t)
        else:
            moved=dict(t,day=chosen.isoformat());fixed.append(moved);occupy(moved)
    for r in sorted(reviews.values(),key=lambda r:(r['due'],r['cycle'])):
        if r['cycle'] in existing_cycle or r['cycle'] in finished or date.fromisoformat(r['due'])>end:continue
        eligible=[g for g in gs.values() if active(g) and r['knowledgeId'] in g.get('knowledgeIds',[])]
        if not eligible:continue
        eligible.sort(key=lambda g:(str(g['deadline']),g['id']))
        first=max(start,date.fromisoformat(r['due']));found=None
        for offset in range((end-first).days+1):
            d=first+timedelta(days=offset);ds=d.isoformat()
            if d.weekday() in plan['rest'] or used[ds]+r['minutes']>plan['budget']:continue
            for g in eligible:
                cap=goal_limit(g)
                if cap is None or ds>str(g['deadline']) or d.weekday() in g.get('restDays',[]) or goal_used[(g['id'],ds)]+r['minutes']>cap:continue
                found=(ds,g);break
            if found:break
        if not found:
            blocked.append(conflict('review-capacity','真实复习周期无法在活跃目标截止日和共享预算内安排；可增加时间、压缩范围或维持节奏。',taskId=stable(workspace,'review',r['cycle'])))
            # Never silently remove an extant unresolved review on a blocked preview.
            if r['cycle'] in old:fixed.append(old[r['cycle']])
            continue
        ds,g=found;uid=old[r['cycle']]['id'] if r['cycle'] in old else stable(workspace,'review',r['cycle'])
        shared=[x['id'] for x in eligible if x['id']!=g['id']]
        fixed.append(dict(id=uid,kind='review',title=r['title'],goal=g['id'],shared=shared,day=ds,minutes=r['minutes'],done=False,locked=False,reviewUnitId=r['id'],reviewCycle=r['cycle'],knowledgeId=r['knowledgeId']))
        used[ds]+=r['minutes'];goal_used[(g['id'],ds)]+=r['minutes']
    return dict(plan,tasks=fixed),blocked


def propose(plan,gs,reviews,finished,request,workspace):
    plan=overlay(plan,reviews,finished,gs);after=dict(plan,tasks=[dict(t) for t in plan['tasks']]);error=[]
    if request.action=='configure':
        if request.config is None:fail('缺少排程设置。',status=422)
        cfg=request.config.model_dump()
        if len(set(cfg['rest']))!=len(cfg['rest']) or any(d not in range(7) for d in cfg['rest']):fail('休息日无效。',status=422)
        after.update(cfg)
    elif request.action=='upsert':
        if request.task is None:fail('缺少任务。',status=422)
        row=request.task.model_dump(mode='json');uid=row.pop('id')
        existing=next((t for t in after['tasks'] if t['id']==uid),None)
        if uid and not existing:fail('任务已不可用。')
        if existing and existing.get('kind')=='review':
            if existing.get('done') or existing.get('status')=='unavailable' or row['done'] or any(row[k]!=existing.get(k) for k in ('title','goal','shared','stageId')):fail('真实复习身份和实际结果不可手动覆盖。')
            actual=reviews.get(existing.get('reviewUnitId'))
            if not actual or row['day']<actual['due']:fail('复习计划不能早于实际周期到期日。')
            row=dict(existing,day=row['day'],minutes=row['minutes'],locked=row['locked'])
        if row['goal'] not in gs or any(g not in gs for g in row['shared']) or row['goal'] in row['shared'] or len(set(row['shared']))!=len(row['shared']):fail('目标或共享成员无效。',status=422)
        if not existing or existing.get('kind')!='review':row.update(id=uid or str(uuid5(NAMESPACE_URL,secrets.token_hex(32))),kind='manual')
        if not active(gs.get(row['goal'])):error.append(conflict('inactive-goal','暂停或历史完成目标不能新增学习任务。',taskId=row['id']))
        after['tasks']=[t for t in after['tasks'] if t['id']!=uid]+[row]
    elif request.action=='remove':
        task=next((t for t in after['tasks'] if t['id']==request.taskId),None)
        if not task:fail('任务已不存在。')
        if task.get('kind')=='review':fail('不能删除真实复习要求；可调整目标授权或时间。')
        after['tasks']=[t for t in after['tasks'] if t['id']!=request.taskId]
    else:
        if not plan['autoReplan']:error.append(conflict('authorization-required','先明确启用自动排程授权。'))
        elif request.startDay and request.startDay<date.today():error.append(conflict('past-start','排程起日不能早于今天。'))
        else:after,extra=plan_reviews(after,gs,reviews,finished,request.startDay or date.today(),request.horizonDays,workspace);error+=extra
    error+=validate(after,gs)
    return after,error


def changes(before,after):
    a={t['id']:t for t in before['tasks']};b={t['id']:t for t in after['tasks']};rows=[]
    for uid in sorted(a.keys()|b.keys()):
        if a.get(uid)!=b.get(uid):rows.append(dict(id=uid,kind='added' if uid not in a else 'removed' if uid not in b else 'changed',before=a.get(uid),after=b.get(uid)))
    return rows


def profile(root):
    return digest([str(root),json.loads((root/'universe.json').read_text('utf8')).get('profileInstanceId')])

def signature(workspace,raw,gs,reviews,finished,root):
    return digest([workspace,profile(root),raw,gs,reviews,sorted(finished)])


def feedback_latest(db):
    if not surface.has(db,'e1_plan_feedback'):return None
    raw=db.scalar(text('SELECT report FROM e1_plan_feedback ORDER BY seq DESC LIMIT 1'))
    return json.loads(raw) if raw else None


def replan_on_change(root,database,reason,event_id):
    """Internal-only post-commit hook. Call only after a real domain result.
    Automatic scheduling permission is not knowledge/grade/write authorization.
    Lock order matches preview/confirm; plan and report commit atomically.
    """
    import e1_goals
    if reason not in ('goal-changed','verification-recorded','review-recorded','assessment-corrected') or not isinstance(event_id,str) or not 1<=len(event_id)<=200:
        raise ValueError('invalid real learning event identity')
    with notes.lock,library_api.LOCK,c3_changes.LOCK,e1_goals.LOCK,LOCK,database(root).begin() as db:
        db.execute(text('BEGIN IMMEDIATE'))
        raw=raw_plan(db)
        if not raw.get('e1') or not raw.get('autoReplan'):return dict(status='not-authorized',reason=reason,changes=[],conflicts=[])
        # The triggering event is committed upstream; derive the effective
        # schedule from actual new goal/echo state, never supplied estimates.
        workspace,raw,plan,gs,reviews,finished=current(db,root)
        db.execute(text('CREATE TABLE IF NOT EXISTS e1_plan_feedback (seq INTEGER PRIMARY KEY AUTOINCREMENT,event TEXT UNIQUE NOT NULL,report TEXT NOT NULL)'))
        event=digest([profile(root),reason,event_id])
        previous=db.scalar(text('SELECT report FROM e1_plan_feedback WHERE event=:e'),dict(e=event))
        if previous:return json.loads(previous)
        before=overlay(plan,reviews,finished,gs)
        after,conflicts=plan_reviews(before,gs,reviews,finished,date.today(),30,workspace)
        conflicts+=validate(after,gs)
        delta=changes(plan,after);status='conflict' if conflicts else 'adjusted' if delta else 'unchanged'
        report=dict(id=stable(workspace,'feedback',event),status=status,reason=reason,at=datetime.now().astimezone().isoformat(),beforeVersion=plan['version'],version=plan['version']+int(status=='adjusted'),changes=delta if not conflicts else [],conflicts=conflicts)
        if status=='adjusted':
            next_plan=dict(after,version=report['version'],e1={'schema':1})
            db.execute(text('UPDATE planner SET snapshot=:raw WHERE id=1'),dict(raw=canonical(next_plan)))
        db.execute(text('INSERT INTO e1_plan_feedback(event,report) VALUES (:e,:r)'),dict(e=event,r=canonical(report)))
        return report


def preview_locked(root,db,request,authorize_diff=None):
    ws,raw,plan,gs,reviews,finished=current(db,root)
    if request.version!=plan['version']:fail('排程版本已变化，请刷新。')
    before=overlay(plan,reviews,finished,gs);after,conflicts=propose(plan,gs,reviews,finished,request,ws)
    if authorize_diff:authorize_diff(before,after)
    token=secrets.token_urlsafe(24)
    for expired in [x for x,p in PREVIEWS.items() if p['expires']<time()]:PREVIEWS.pop(expired,None)
    if len(PREVIEWS)>=256:fail('过多未确认预览，请稍后重试。')
    PREVIEWS[token]=dict(workspace=ws,version=plan['version'],signature=signature(ws,raw,gs,reviews,finished,root),after=after,conflicts=conflicts,expires=time()+TTL)
    return dict(previewToken=token,version=plan['version'],before=before,after=after,changes=changes(before,after),conflicts=conflicts,canConfirm=not conflicts)

class Service:
    def routes(self,authorize,active_workspace,database):
        router=APIRouter(prefix='/api/v2/learning/plan')
        import e1_goals

        @router.get('')
        def read(path:str):
            root=active_workspace(path)
            with notes.lock,library_api.LOCK,c3_changes.LOCK,e1_goals.LOCK,LOCK,database(root).begin() as db:
                _,_,plan,gs,reviews,finished=current(db,root);return dict(overlay(plan,reviews,finished,gs),latestFeedback=feedback_latest(db))

        @router.post('/preview',dependencies=[Depends(authorize)])
        def preview(request:Preview):
            root=active_workspace(request.path)
            with notes.lock,library_api.LOCK,c3_changes.LOCK,e1_goals.LOCK,LOCK,database(root).begin() as db:
                return preview_locked(root,db,request)

        @router.post('/confirm',dependencies=[Depends(authorize)])
        def confirm(request:Confirm):
            root=active_workspace(request.path)
            with notes.lock,library_api.LOCK,c3_changes.LOCK,e1_goals.LOCK,LOCK,database(root).begin() as db:
                db.execute(text('BEGIN IMMEDIATE'))
                ws,raw,plan,gs,reviews,finished=current(db,root)
                db.execute(text('CREATE TABLE IF NOT EXISTS e1_plan_receipts (request_key TEXT PRIMARY KEY,token TEXT NOT NULL,profile TEXT NOT NULL,response TEXT NOT NULL)'))
                receipt=db.execute(text('SELECT token,profile,response FROM e1_plan_receipts WHERE request_key=:k'),dict(k=request.requestKey)).first()
                if receipt:
                    if receipt[0]!=request.previewToken or receipt[1]!=profile(root):fail('请求键已用于其他预览。')
                    return json.loads(receipt[2])
                p=PREVIEWS.get(request.previewToken)
                if not p or p['expires']<time() or p['workspace']!=ws or p['version']!=request.version or request.version!=plan['version'] or p['signature']!=signature(ws,raw,gs,reviews,finished,root):fail('预览、目标、复习周期或工作区已变化，请重新预览。')
                if p['conflicts']:fail('预览包含未解决的约束冲突。')
                after=dict(p['after'],version=plan['version']+1,e1={'schema':1})
                db.execute(text('CREATE TABLE IF NOT EXISTS planner (id INTEGER PRIMARY KEY,snapshot TEXT NOT NULL)'))
                db.execute(text('INSERT INTO planner VALUES (1,:raw) ON CONFLICT(id) DO UPDATE SET snapshot=excluded.snapshot'),dict(raw=canonical(after)))
                result=dict(plan={k:v for k,v in after.items() if k!='e1'},receiptId=stable(ws,'plan-receipt',request.requestKey))
                db.execute(text('INSERT INTO e1_plan_receipts VALUES (:k,:t,:p,:r)'),dict(k=request.requestKey,t=request.previewToken,p=profile(root),r=canonical(result)))
                return result
        return router
