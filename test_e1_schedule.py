import unittest
from datetime import date,timedelta
from e1_schedule import normalize,plan_reviews,propose,Preview,validate,overlay,changes

DAY=date.today()+timedelta(days=1)

def goal(uid,cap=4,active=True,rest=()):
 return dict(id=uid,revision=1,state='active' if active else 'paused',effectiveActive=active,deadline=(DAY+timedelta(days=7)).isoformat(),dayBudgetMinutes=cap,restDays=list(rest),knowledgeIds=['same'],stages=[],outcome='')

def review(n,due=DAY):return dict(id=f'unit{n}',cycle=f'actual-cycle{n}',knowledgeId='same',title=f'复习{n}',due=due.isoformat(),minutes=2)

def plan(tasks=(),**kwargs):return dict(version=2,budget=4,rest=[],startup=False,autoReplan=True,tasks=list(tasks),**kwargs)

class ScheduleTests(unittest.TestCase):
 def test_legacy_task_stable_id(self):
  raw=dict(version=7,tasks=[dict(day=DAY.isoformat(),goal='a',shared=['b'],minutes=1,title='x',done=False)])
  a=normalize(raw,'ws'); b=normalize(raw,'ws')
  self.assertEqual(a,b);self.assertNotEqual(a['tasks'][0]['id'],normalize(raw,'other')['tasks'][0]['id'])
 def test_legacy_rest_sunday_monday_once_preserves_calendar(self):
  sunday=DAY+timedelta(days=(6-DAY.weekday())%7);monday=sunday+timedelta(days=1)
  g=goal('a',4);g['deadline']=(monday+timedelta(days=7)).isoformat();gs={'a':g}
  def from_raw(raw):
   p=normalize(raw,'ws');p['autoReplan']=True;return p
  sun=from_raw({'rest':[0]});self.assertEqual(sun['rest'],[6]);mon=from_raw({'rest':[1]});self.assertEqual(mon['rest'],[0])
  self.assertEqual(normalize({'e1':{'schema':1},'rest':[6,0]},'ws')['rest'],[0,6])
  r=review(1,sunday);suggest,err=plan_reviews(sun,gs,{r['id']:r},set(),sunday,3,'ws');self.assertFalse(err);self.assertEqual(suggest['tasks'][0]['day'],monday.isoformat())
  r=review(2,monday);suggest,err=plan_reviews(mon,gs,{r['id']:r},set(),monday,3,'ws');self.assertFalse(err);self.assertEqual(suggest['tasks'][0]['day'],(monday+timedelta(days=1)).isoformat())
 def test_shared_budget_one_actual_cycle_and_paused_excluded(self):
  goals={g['id']:g for g in [goal('a',2),goal('b',2),goal('paused',2,False)]}
  reviews={r['id']:r for r in [review(1),review(2),review(3)]}
  p,e=plan_reviews(plan(),goals,reviews,set(),DAY,3,'ws')
  self.assertFalse(e);self.assertEqual(len(p['tasks']),3);self.assertEqual(len({t['reviewCycle'] for t in p['tasks']}),3)
  self.assertEqual([t['goal'] for t in p['tasks']],['a','b','a']);self.assertEqual([t['day'] for t in p['tasks']], [DAY.isoformat(),DAY.isoformat(),(DAY+timedelta(days=1)).isoformat()]);self.assertEqual(p['tasks'][0]['shared'],['b']);self.assertNotIn('paused',str(p['tasks']))
  self.assertFalse(validate(p,goals));q,e=plan_reviews(p,goals,reviews,set(),DAY,3,'ws');self.assertEqual(p,q)
 def test_locked_rest_and_conflict_no_silent_loss(self):
  g=goal('a',2,rest=(DAY.weekday(),));goals={'a':g};r=review(1);reviews={r['id']:r}
  old=dict(id='stable',kind='review',reviewCycle=r['cycle'],reviewUnitId=r['id'],knowledgeId='same',title=r['title'],goal='a',shared=[],day=DAY.isoformat(),minutes=2,locked=True,done=False)
  p,e=plan_reviews(plan([old]),goals,reviews,set(),DAY,1,'ws');self.assertEqual(p['tasks'],[old]);self.assertTrue(any(c['code']=='calendar-constraint' for c in validate(p,goals)))
  old['locked']=False;p,e=plan_reviews(plan([old]),goals,reviews,set(),DAY,1,'ws');self.assertEqual(p['tasks'],[old]);self.assertEqual(e[0]['code'],'review-capacity')
 def test_future_cycle_and_actual_completion(self):
  g=goal('a');r=review(1,DAY+timedelta(days=2));goals={'a':g};reviews={r['id']:r}
  p,e=plan_reviews(plan(),goals,reviews,set(),DAY,1,'ws');self.assertEqual(p['tasks'],[])
  p,e=plan_reviews(plan(),goals,reviews,set(),DAY,4,'ws');self.assertEqual(p['tasks'][0]['day'],r['due']);self.assertFalse(overlay(p,reviews,set(),goals)['tasks'][0]['done']);self.assertTrue(overlay(p,reviews,{r['cycle']},goals)['tasks'][0]['done'])
 def test_unauthorized_replan_and_manual_review_cannot_complete(self):
  goals={'a':goal('a')}; r=review(1);reviews={r['id']:r}; p=plan();p['autoReplan']=False
  request=Preview(path='x',version=2,action='replan',startDay=DAY)
  after,errors=propose(p,goals,reviews,set(),request,'ws');self.assertEqual(errors[0]['code'],'authorization-required');self.assertFalse(changes(p,after))
  p,_=plan_reviews(plan(),goals,reviews,set(),DAY,2,'ws');t=p['tasks'][0]
  edit=Preview(path='x',version=2,action='upsert',task={k:t[k] for k in ('id','title','goal','shared','day','minutes','locked')}|{'done':True})
  with self.assertRaises(Exception):propose(p,goals,reviews,set(),edit,'ws')

 def test_locked_manual_stage_replan_and_completed_minutes(self):
  g=goal('a',4);g['stages']=[{'id':'s1'},{'id':'s2'}];goals={'a':g}
  first=dict(id='manual1',kind='manual',title='first',goal='a',shared=[],day=(DAY+timedelta(days=2)).isoformat(),minutes=2,locked=False,done=False,stageId='s1')
  second=dict(first,id='manual2',title='second',day=(DAY+timedelta(days=1)).isoformat(),locked=True,stageId='s2')
  completed=dict(first,id='complete',title='complete',stageId=None,day=DAY.isoformat(),minutes=4,done=True)
  p,e=plan_reviews(plan([first,second,completed]),goals,{},set(),DAY,5,'ws')
  self.assertFalse(e);rows={t['id']:t for t in p['tasks']};self.assertEqual(rows['manual2'],second);self.assertEqual(rows['complete'],completed);self.assertEqual(rows['manual1']['day'],second['day']);self.assertFalse(validate(p,goals))

 def test_real_sqlite_http_preview_cas_and_receipt(self):
  import json
  from pathlib import Path
  from tempfile import TemporaryDirectory
  from fastapi import FastAPI
  from fastapi.testclient import TestClient
  from sqlalchemy import create_engine,text
  from e1_schedule import Service,PREVIEWS,replan_on_change
  from e1_goals import RECORDS
  with TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'knowledge').mkdir();(root/'universe.json').write_text(json.dumps({'profileInstanceId':'profile'}),encoding='utf8')
   engine=create_engine('sqlite:///'+str(root/'workspace.sqlite'))
   record=dict(id='goal',revision=1,state='active',scope='目标',deadline=(DAY+timedelta(days=7)).isoformat(),dayBudgetMinutes=10,restDays=[],conditions=[],stageRecords=[],outcome='actual')
   with engine.begin() as db:
    db.execute(text('CREATE TABLE workspaces(id TEXT)'));db.execute(text("INSERT INTO workspaces VALUES ('ws')"));db.execute(text('CREATE TABLE long_goals(id TEXT PRIMARY KEY,snapshot TEXT)'));db.execute(text("INSERT INTO long_goals VALUES ('goal','{}')"));db.execute(text(f'CREATE TABLE {RECORDS}(goal_id TEXT PRIMARY KEY, record TEXT)'));db.execute(text(f'INSERT INTO {RECORDS} VALUES (:id,:r)'),dict(id='goal',r=json.dumps(record)))
   app=FastAPI();app.include_router(Service().routes(lambda:None,lambda path:root,lambda r:engine));client=TestClient(app);url='/api/v2/learning/plan';path=str(root)
   self.assertEqual(client.get(url,params={'path':path}).json()['version'],0)
   cfg={'path':path,'version':0,'action':'configure','config':{'budget':20,'rest':[],'startup':False,'autoReplan':True}}
   preview=client.post(url+'/preview',json=cfg).json();self.assertTrue(preview['canConfirm']);self.assertEqual(client.get(url,params={'path':path}).json()['version'],0)
   confirm={'path':path,'version':0,'previewToken':preview['previewToken'],'requestKey':'first'}
   receipt=client.post(url+'/confirm',json=confirm);self.assertEqual(receipt.status_code,200,receipt.text);self.assertEqual(receipt.json()['plan']['version'],1)
   PREVIEWS.clear();self.assertEqual(client.post(url+'/confirm',json=confirm).json(),receipt.json())
   p=client.post(url+'/preview',json={'path':path,'version':1,'action':'upsert','task':{'title':'学习成果','goal':'goal','day':DAY.isoformat(),'minutes':2}});self.assertEqual(p.status_code,200,p.text)
   data=p.json();self.assertTrue(data['canConfirm']);self.assertEqual(len(data['changes']),1)
   record['revision']=2
   with engine.begin() as db:db.execute(text(f'UPDATE {RECORDS} SET record=:r'),dict(r=json.dumps(record)))
   stale=client.post(url+'/confirm',json={'path':path,'version':1,'previewToken':data['previewToken'],'requestKey':'stale'});self.assertEqual(stale.status_code,409);self.assertEqual(client.get(url,params={'path':path}).json()['tasks'],[])
   fresh=client.post(url+'/preview',json={'path':path,'version':1,'action':'upsert','task':{'title':'学习成果','goal':'goal','day':DAY.isoformat(),'minutes':2}}).json()
   committed=client.post(url+'/confirm',json={'path':path,'version':1,'previewToken':fresh['previewToken'],'requestKey':'fresh'}).json();uid=committed['plan']['tasks'][0]['id']
   record['revision']=3;record['restDays']=[DAY.weekday()]
   with engine.begin() as db:db.execute(text(f'UPDATE {RECORDS} SET record=:r'),dict(r=json.dumps(record)))
   report=replan_on_change(root,lambda r:engine,'goal-changed','real-goal-version-3');self.assertEqual(report['status'],'adjusted');self.assertEqual(report['version'],3);self.assertEqual(replan_on_change(root,lambda r:engine,'goal-changed','real-goal-version-3'),report)
   current=client.get(url,params={'path':path}).json();self.assertEqual(current['latestFeedback'],report);self.assertEqual(current['tasks'][0]['id'],uid);self.assertNotEqual(current['tasks'][0]['day'],DAY.isoformat())
   task=current['tasks'][0];rec=client.post(url+'/preview',json={'path':path,'version':3,'action':'upsert','task':{k:task[k] for k in ('id','title','goal','shared','day','minutes','done')}|{'locked':True}}).json();self.assertTrue(rec['canConfirm']);self.assertEqual(client.post(url+'/confirm',json={'path':path,'version':3,'previewToken':rec['previewToken'],'requestKey':'lock'}).status_code,200)
   record['revision']=4;record['restDays']=list(range(7))
   with engine.begin() as db:db.execute(text(f'UPDATE {RECORDS} SET record=:r'),dict(r=json.dumps(record)))
   conflict=replan_on_change(root,lambda r:engine,'goal-changed','real-goal-version-4');self.assertEqual(conflict['status'],'conflict');self.assertEqual(conflict['version'],4);state=client.get(url,params={'path':path}).json();self.assertEqual(state['version'],4);self.assertTrue(state['tasks'][0]['locked']);self.assertEqual(state['tasks'][0]['day'],task['day']);self.assertEqual(state['latestFeedback'],conflict)
   engine.dispose()

if __name__=='__main__':unittest.main()
