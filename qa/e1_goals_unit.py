"""E1 domain/router isolated fixture. Direct SQLite seeds here are unit inputs,
not the independent acceptance environment (which uses real product APIs).
"""
from datetime import date,timedelta
from pathlib import Path
import json
import tempfile
import unittest
from uuid import uuid4

from fastapi import FastAPI,Header,HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine,text
from sqlalchemy.pool import NullPool
import e1_goals as g


class GoalRouterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='e1-goals-unit-')
        self.root=Path(self.tmp.name);(self.root/'knowledge').mkdir();(self.root/'database').mkdir()
        self.path=str(self.root);self.current=self.path;self.workspace=str(uuid4());self.instance=str(uuid4())
        (self.root/'universe.json').write_text(json.dumps(dict(id=self.workspace,profileInstanceId=self.instance)),encoding='utf8')
        self.engine=create_engine('sqlite:///'+str(self.root/'database'/'unit.db'),poolclass=NullPool)
        with self.engine.begin() as db:
            db.exec_driver_sql('CREATE TABLE workspaces(id TEXT PRIMARY KEY)');db.execute(text('INSERT INTO workspaces VALUES (:id)'),{'id':self.workspace})
            db.exec_driver_sql('CREATE TABLE cognitive_tasks(id TEXT PRIMARY KEY,snapshot TEXT NOT NULL)')
            db.exec_driver_sql('CREATE TABLE verification(task TEXT PRIMARY KEY,revision INTEGER,state TEXT)')
            db.exec_driver_sql('CREATE TABLE exams(id TEXT PRIMARY KEY,snapshot TEXT,deadline REAL,submitted INTEGER,revision INTEGER)')
            db.exec_driver_sql('CREATE TABLE long_goals(id TEXT PRIMARY KEY,snapshot TEXT NOT NULL)')
        def active(path=None):
            if path!=self.current:raise HTTPException(409,'stale path')
            return self.root
        def auth(x_session:str=Header()):
            if x_session!='unit':raise HTTPException(403)
        app=FastAPI();app.include_router(g.router(active,lambda root:self.engine,auth));self.client=TestClient(app)
        self.headers={'X-Session':'unit'};self.base='/api/v2/learning/goals'
        self.draft=dict(types=['考试','能力'],scope='实际自由目标',deadline=str(date.today()+timedelta(days=7)),outcome='达到真实约定',dayBudgetMinutes=45,restDays=[6],conditionMode='all',conditions=[],stageRecords=[])

    def tearDown(self):
        self.client.close();self.engine.dispose();self.tmp.cleanup();g.PREVIEWS.clear()

    def snap(self):
        with self.engine.connect() as db:return tuple(db.connection.driver_connection.iterdump())

    def get(self,suffix='',**params):
        return self.client.get(self.base+suffix,params=dict(path=self.path,**params))

    def post(self,suffix,**data):return self.client.post(self.base+suffix,json=dict(path=self.path,**data),headers=self.headers)

    def preview(self,op,goal=None,**data):
        if goal:data.update(goalId=goal['id'],expectedRevision=goal['revision'])
        return self.post('/preview',operation=op,**data)

    def ok(self,response):
        self.assertEqual(response.status_code,200,response.text);return response.json()

    def apply(self,op,goal=None,**kwargs):
        p=self.ok(self.preview(op,goal,**kwargs));r=self.ok(self.post('/confirm',previewToken=p['previewToken'],requestKey=str(uuid4())))
        self.assertEqual(r['goal']['id'],p['after']['id']);return r['goal']

    def create(self,conditions=None,stageRecords=None):
        return self.apply('create',draft={**self.draft,'conditions':conditions or [],'stageRecords':stageRecords or []})

    def test_freeform_preview_cancel_replay_and_no_side_effect(self):
        before=self.snap();self.assertEqual(self.ok(self.get())['goals'],[])
        d={**self.draft,'stageRecords':[dict(title='独立实现但无需笔记')]}
        p=self.ok(self.preview('create',draft=d));self.assertEqual(p['after']['currentStatus'],'unconfigured');self.assertEqual(before,self.snap())
        self.ok(self.post('/cancel',previewToken=p['previewToken']));self.assertEqual(self.post('/confirm',previewToken=p['previewToken'],requestKey='cancel').status_code,409);self.assertEqual(before,self.snap())
        p=self.ok(self.preview('create',draft=d));r=self.ok(self.post('/confirm',previewToken=p['previewToken'],requestKey='once'))
        after=self.snap();self.assertEqual(self.ok(self.post('/confirm',previewToken=p['previewToken'],requestKey='once')),r)
        self.assertEqual(self.post('/confirm',previewToken=p['previewToken'],requestKey='other').status_code,409);self.assertEqual(after,self.snap())
        goal=r['goal'];self.assertEqual(goal['stageRecords'][0]['nodeId'],None)
        self.assertEqual(self.preview('record-completion',goal).status_code,409)
        self.assertEqual(self.ok(self.get())['goals'][0]['stageRecords'][0]['id'],goal['stageRecords'][0]['id'])
        with self.engine.connect() as db:
            self.assertTrue(g.is_managed(db,goal['id']));self.assertTrue(g.route_goal_active(db,goal['id']))
            self.assertEqual(json.loads(db.scalar(text('SELECT snapshot FROM long_goals')))['stages'],[])

    def test_official_provenance_history_correction_and_private_payload(self):
        rule=dict(kind='official-score',label='正式成绩80',operator='at-least',threshold=80,scale=100)
        goal=self.create([rule]);cid=goal['conditions'][0]['id'];self.assertEqual(goal['currentStatus'],'pending')
        self.assertEqual(self.preview('record-official',goal,conditionId=cid,result={'score':85,'maxScore':100},source='actual external',proofText='private proof').status_code,422)
        args=dict(conditionId=cid,result={'score':85,'maxScore':100},source='actual external',proofText='private proof',attested=True)
        goal=self.apply('record-official',goal,**args);self.assertEqual(goal['currentStatus'],'met');self.assertNotIn('private proof',json.dumps(goal))
        ev=goal['evidence'][0];self.assertEqual(ev['proofStatus'],'user-attested-external');self.assertEqual(goal['assessment']['metrics']['mock'],[])
        detail=self.ok(self.post('/evidence-detail',goalId=goal['id'],evidenceId=ev['id']));self.assertEqual(detail['proofText'],'private proof')
        self.assertEqual(self.client.post(self.base+'/evidence-detail',json=dict(path=self.path,goalId=goal['id'],evidenceId=ev['id']),headers={'X-Session':'denied'}).status_code,403)
        goal=self.apply('record-completion',goal);self.assertEqual(goal['state'],'completed');self.assertFalse(goal['effectiveActive'])
        complete=next(e for e in goal['history'] if e['operation']=='record-completion');self.assertEqual(complete['metrics']['official'][0]['score'],85)
        self.assertEqual(self.preview('reopen',goal).status_code,409)
        goal=self.apply('withdraw-evidence',goal,evidenceId=ev['id'],reason='test real withdrawal');self.assertEqual(goal['state'],'completed');self.assertEqual(goal['currentStatus'],'needs-evidence')
        self.assertFalse(goal['effectiveActive']);self.assertIn(complete,goal['history']);self.assertEqual(goal['evidence'][0]['version'],2)
        with self.engine.connect() as db:
            self.assertFalse(g.route_goal_active(db,goal['id']));snapshot=json.loads(db.scalar(text('SELECT snapshot FROM long_goals')));self.assertNotIn('private proof',json.dumps(snapshot))
        goal=self.apply('reopen',goal,reason='user explicitly reopens');self.assertEqual(goal['state'],'active');self.assertIn(complete,goal['history']);self.assertEqual(goal['currentStatus'],'pending')

    def test_stale_preview_and_instance_no_replay(self):
        goal=self.create();p=self.ok(self.preview('pause',goal));other=self.apply('pause',goal)
        before=self.snap();self.assertEqual(self.post('/confirm',previewToken=p['previewToken'],requestKey='stale').status_code,409);self.assertEqual(before,self.snap())
        p=self.ok(self.preview('resume',other));(self.root/'universe.json').write_text(json.dumps(dict(id=self.workspace,profileInstanceId=str(uuid4()))),encoding='utf8')
        self.assertEqual(self.post('/confirm',previewToken=p['previewToken'],requestKey='new-instance').status_code,409)
        self.current='changed';self.assertEqual(self.get().status_code,409)

    def test_actual_mock_78_separate_from_official_and_read_only(self):
        with self.engine.begin() as db:
            for uid,mode,submitted in [('mock','模拟卷',1),('unsubmitted','模拟卷',0),('diagnostic','摸底卷',1)]:
                data={'paper':{'mode':mode,'kind':'简答','scope':'mock actual','points':100,'questions':['secret question'],'total':100},'answers':['secret answer'],'grades':[{'score':78,'basis':'secret basis'}]}
                db.execute(text('INSERT INTO exams VALUES (:id,:s,0,:submitted,2)'),dict(id=uid,s=json.dumps(data),submitted=submitted))
        goal=self.create([dict(kind='mock-score',label='实际模拟卷80',operator='at-least',threshold=80,scale=100),dict(kind='official-score',label='正式成绩80',operator='at-least',threshold=80,scale=100)])
        cid=goal['conditions'][0]['id'];before=self.snap();options=self.ok(self.get('/options',kind='exam'))
        self.assertEqual([e['id'] for e in options['items']],['mock']);self.assertEqual(options['items'][0]['score'],78);self.assertEqual(before,self.snap())
        self.assertNotIn('secret',json.dumps(options));self.assertEqual(self.preview('bind-exam',goal,conditionId=cid,examId='unsubmitted').status_code,422)
        goal=self.apply('bind-exam',goal,conditionId=cid,examId='mock');self.assertEqual(goal['currentStatus'],'not-met');self.assertEqual(goal['assessment']['metrics']['mock'][0]['score'],78);self.assertFalse(goal['assessment']['metrics']['official'])
        self.assertEqual(self.preview('record-completion',goal).status_code,409)
        # A genuine underlying grade correction invalidates a stale approval.
        p=self.ok(self.preview('pause',goal))
        with self.engine.begin() as db:
            raw=json.loads(db.scalar(text('SELECT snapshot FROM exams WHERE id="mock"')));raw['grades'][0]['score']=85;db.execute(text('UPDATE exams SET snapshot=:s,revision=3 WHERE id="mock"'),dict(s=json.dumps(raw)))
        before=self.snap();self.assertEqual(self.post('/confirm',previewToken=p['previewToken'],requestKey='corrected').status_code,409);self.assertEqual(before,self.snap())

    def test_adopt_legacy_stage_and_rule_identity(self):
        old=dict(types=['实践'],scope='legacy',deadline=self.draft['deadline'],budget='自由文字不推断',outcome='historic task',stages=[dict(node='legacy-node',done=True,skipped='')])
        with self.engine.begin() as db:db.execute(text('INSERT INTO long_goals VALUES ("legacy",:s)'),dict(s=json.dumps(old)))
        legacy=self.ok(self.get())['goals'][0];self.assertFalse(legacy['effectiveActive']);self.assertIsNone(legacy['dayBudgetMinutes'])
        self.assertTrue(legacy['revision'].startswith('legacy:'));self.assertTrue(legacy['stageRecords'][0]['done'])
        self.assertEqual(self.preview('pause',legacy).status_code,409)
        goal=self.apply('adopt',legacy,draft={**self.draft,'stageRecords':legacy['stageRecords'],'conditions':[dict(kind='official-score',label='pass',operator='pass')]})
        self.assertEqual(goal['id'],'legacy');self.assertEqual(goal['stageRecords'][0]['id'],legacy['stageRecords'][0]['id']);self.assertEqual(goal['revision'],1)
        changed={**self.draft,'stageRecords':goal['stageRecords'],'conditions':[{**goal['conditions'][0],'operator':'at-least','threshold':60,'scale':100}]}
        self.assertEqual(self.preview('edit',goal,draft=changed).status_code,409)
        changed['conditions'][0].pop('id');updated=self.apply('edit',goal,draft=changed);self.assertNotEqual(updated['conditions'][0]['id'],goal['conditions'][0]['id'])

    def test_frozen_whole_task_cannot_bind_single_criterion(self):
        task=dict(body_id='',scope='actual standalone',source='外部成果',evidence='private task evidence',output='real implementation',criteria=[{'dimension':'应用','standard':'test A'},{'dimension':'理解','standard':'test B'}])
        with self.engine.begin() as db:db.execute(text('INSERT INTO cognitive_tasks VALUES ("task",:s)'),dict(s=json.dumps(task)))
        goal=self.create([dict(kind='independent-criterion',label='全部核验',operator='verified',taskId='task')]);cid=goal['conditions'][0]['id'];self.assertEqual(self.preview('bind-task',goal,conditionId=cid,taskId='task',criterionIndex=0).status_code,422)
        before=self.snap();options=self.ok(self.get('/options',kind='task'));self.assertEqual(options['items'][0]['taskId'],'task');self.assertNotIn('private task evidence',json.dumps(options));self.assertEqual(before,self.snap())
        goal=self.apply('bind-task',goal,conditionId=cid,taskId='task');self.assertEqual(goal['currentStatus'],'pending')

if __name__=='__main__':unittest.main(verbosity=2)
