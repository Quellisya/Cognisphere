"""Tiny isolated SQLite evaluator fixtures, no provider/model or product writes."""
import json
import unittest
from copy import deepcopy
from sqlalchemy import create_engine, text
import e1_evidence as evidence


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.engine=create_engine('sqlite:///:memory:')
        self.db=self.engine.connect()
        self.db.exec_driver_sql('CREATE TABLE cognitive_tasks(id TEXT PRIMARY KEY,snapshot TEXT)')
        self.db.exec_driver_sql('CREATE TABLE verification(task TEXT PRIMARY KEY,revision INTEGER,state TEXT)')
        self.db.exec_driver_sql('CREATE TABLE exams(id TEXT PRIMARY KEY,snapshot TEXT,deadline REAL,submitted INTEGER,revision INTEGER)')
        self.db.exec_driver_sql('CREATE TABLE surface_knowledge_layout(knowledge_id TEXT PRIMARY KEY,source_note_id TEXT,planet_id TEXT,record TEXT)')
        self.context={'aliases':{},'records':{'noteA':{},'noteB':{}},'bodies':{'g':{'id':'g','kind':'星系','parent':''},'p':{'id':'p','kind':'天体','parent':'g','celestial':'行星'}}}
        for k,n in [('A','noteA'),('B','noteB')]:
            self.db.execute(text('INSERT INTO surface_knowledge_layout VALUES (:k,:n,"p",:record)'),{'k':k,'n':n,'record':json.dumps({'knowledgeId':k,'sourceNoteId':n,'planetId':'p'})})

    def tearDown(self):
        self.db.close();self.engine.dispose()

    def snapshot(self):
        return list(self.db.connection.driver_connection.iterdump())

    def mock(self, uid, score=78, maximum=100, submitted=True, mode='模拟卷'):
        exam={'paper':{'mode':mode,'kind':'简答','questions':['secret question'],'points':maximum,'total':maximum},'answers':['private answer'], 'grades':[{'score':score,'basis':'private grade basis'}]}
        self.db.execute(text('INSERT OR REPLACE INTO exams VALUES (:id,:s,0,:submitted,1)'),{'id':uid,'s':json.dumps(exam,ensure_ascii=False),'submitted':int(submitted)})

    def task(self, uid, body='A', source='外部成果', dims=('理解','应用'), history=None, revision=1):
        s={'body_id':body,'source':source,'evidence':'secret artifact evidence','output':'secret output','criteria':[{'dimension':d,'standard':'secret criterion '+d} for d in dims]}
        self.db.execute(text('INSERT OR REPLACE INTO cognitive_tasks VALUES (:id,:s)'),{'id':uid,'s':json.dumps(s,ensure_ascii=False)})
        self.db.execute(text('INSERT OR REPLACE INTO verification VALUES (:id,:revision,:s)'),{'id':uid,'revision':revision,'s':json.dumps({'history':history or []},ensure_ascii=False)})

    @staticmethod
    def pass_item(index,**overrides):
        return dict({'index':index,'mode':'独立','score':4,'confidence':'high','critical_error':False,'sufficient':True,'passed':True,'at':'2026-12-01T00:00:00Z','answer':'secret answer'},**overrides)

    @staticmethod
    def bind(cid,kind,**data):
        return dict({'id':cid+'-evidence','conditionId':cid,'kind':kind,'state':'active','version':1},**data)

    def test_three_separate_metrics_real_simulation_78_not_official_success(self):
        self.mock('m',78)
        self.task('t',history=[self.pass_item(0),self.pass_item(1)])
        goal={'conditionMode':'all','conditions':[{'id':'mock','kind':'mock-score','operator':'at-least','threshold':80,'scale':100},{'id':'official','kind':'official-score','operator':'at-least','threshold':80,'scale':100},{'id':'know','kind':'independent-criterion','operator':'verified','knowledgeId':'A'}], 'evidence':[self.bind('mock','exam-attempt',examId='m')]}
        before=self.snapshot();v=evidence.assess(self.db,self.context,goal)
        self.assertEqual([(c['id'],c['status']) for c in v['conditions']],[('mock','not-met'),('official','pending'),('know','met')]);self.assertEqual(v['status'],'not-met')
        self.assertEqual(v['metrics']['mock'][0]['score'],78);self.assertEqual(v['metrics']['official'],[]);self.assertTrue(all(x['score'] is None for x in v['metrics']['independent']))
        self.assertNotIn('secret',json.dumps(v));self.assertEqual(before,self.snapshot())
        self.assertEqual(evidence.assess(self.db,self.context,{**goal,'conditionMode':'any'})['status'],'met')

    def test_mock_pending_unsubmitted_even_expired_and_nonmock_is_not_bound(self):
        self.mock('unsubmitted',100,submitted=False);self.mock('diagnostic',100,mode='摸底卷')
        goal={'conditions':[{'id':'mock','kind':'mock-score','operator':'at-least','threshold':80,'scale':100}],'evidence':[self.bind('mock','exam-attempt',examId='unsubmitted'),self.bind('mock','exam-attempt',examId='diagnostic',id='other')]}
        before=self.snapshot();v=evidence.assess(self.db,self.context,goal)
        self.assertEqual(v['status'],'pending');self.assertFalse(v['metrics']['mock']);self.assertEqual(before,self.snapshot())
        self.mock('real',8,10);goal['evidence']=[self.bind('mock','exam-attempt',examId='real')];self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'met')
        self.mock('real',79,99);self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'not-met')
        goal['conditions'][0]['operator']='pass';self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')

    def test_actual_objective_grade_no_keys_or_answers_exposed(self):
        self.db.execute(text('INSERT INTO exams VALUES ("mc",:s,0,1,7)'),{'s':json.dumps({'paper':{'mode':'模拟卷','kind':'单选','questions':['q1','q2'],'points':5,'total':10},'answers':['A',' B '],'keys':['A','C']},ensure_ascii=False)})
        goal={'conditions':[{'id':'m','kind':'mock-score','operator':'at-least','threshold':5,'scale':10}],'evidence':[self.bind('m','exam-attempt',examId='mc')]}
        before=self.snapshot();v=evidence.assess(self.db,self.context,goal);self.assertEqual(v['status'],'met');self.assertEqual(v['metrics']['mock'][0]['score'],5);self.assertNotIn('keys',json.dumps(v));self.assertNotIn('q1',json.dumps(v));self.assertEqual(before,self.snapshot())

    def test_official_result_needs_source_and_attestation_and_explicit_pass_flag(self):
        condition={'id':'o','kind':'official-score','operator':'pass'};record=self.bind('o','official-record',result={'score':100,'maxScore':100},proofText='secret certificate',source='secret provenance',attested=True)
        goal={'conditions':[condition],'evidence':[record]};self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')
        record['result']['passed']=True;v=evidence.assess(self.db,self.context,goal);self.assertEqual(v['status'],'met');self.assertEqual(v['metrics']['official'][0]['provenance'],'user-attested-external');self.assertNotIn('secret',json.dumps(v))
        record['attested']=False;self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending');record['attested']=True;record['proofText']='';self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')

    def test_current_correction_not_archived_pass_and_unrelated_writes_dont_change_fingerprint(self):
        old=self.pass_item(0);history=[old,self.pass_item(1)];self.task('t',history=history)
        condition={'id':'k','kind':'independent-criterion','operator':'verified','taskId':'t','criterionIndex':0,'knowledgeId':'A'};goal={'conditions':[condition]}
        a=evidence.assess(self.db,self.context,goal);self.assertEqual(a['status'],'met')
        # An unrelated criterion's new assessment, task-state revision and schedule change cannot alter this proof.
        self.task('t',history=[old,self.pass_item(1,score=3)],revision=2)
        b=evidence.assess(self.db,self.context,{**goal,'deadline':'2099-01-01','state':'paused'});self.assertEqual(a['fingerprint'],b['fingerprint'])
        corrected=self.pass_item(0,score=1,passed=False,critical_error=True,versions=[old])
        self.task('t',history=[corrected,history[1]],revision=3);v=evidence.assess(self.db,self.context,goal)
        self.assertEqual(v['status'],'not-met');self.assertNotEqual(a['fingerprint'],v['fingerprint']);self.assertEqual(v['conditions'][0]['observations'][0]['assessmentVersion'],2)
        self.assertFalse(v['conditions'][0]['observations'][0]['qualified'])
        self.context['records'].pop('noteA');self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')

    def test_independent_mode_confidence_sufficiency_and_knowledge_exact(self):
        self.task('fake',history=[self.pass_item(0,mode='提示后'),self.pass_item(1,confidence='low')]);self.task('wrong',body='B',history=[self.pass_item(0),self.pass_item(1)])
        goal={'conditions':[{'id':'k','kind':'independent-criterion','operator':'verified','knowledgeId':'A'}]}
        self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')
        goal['evidence']=[self.bind('k','cognitive-task',taskId='wrong',criterionIndex=1)];self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')
        self.task('real',body='noteA',history=[self.pass_item(0),self.pass_item(1)]);goal['evidence']=[];self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'met')
        self.context['bodies']['p']['archived']=True;self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')

    def test_personal_external_artifact_only_application_or_transfer_and_withdraw_no_fallback(self):
        self.task('project',history=[self.pass_item(0),self.pass_item(1)])
        cond={'id':'p','kind':'personal-artifact','operator':'verified','taskId':'project','criterionIndex':0,'knowledgeId':'A','personalScope':'implemented only own module'};goal={'conditions':[cond]}
        self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')
        cond['criterionIndex']=1;v=evidence.assess(self.db,self.context,goal);self.assertEqual(v['status'],'met');self.assertEqual(v['conditions'][0]['observations'][0]['provenance'],'external-personal-application-evidence');self.assertNotIn('implemented',json.dumps(v))
        cond['personalScope']='';self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending');cond['personalScope']='declared module'
        self.task('project',source='学习日志',history=[self.pass_item(0),self.pass_item(1)]);self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')
        self.task('project',history=[self.pass_item(0),self.pass_item(1)]);binding=self.bind('p','cognitive-task',taskId='project',criterionIndex=1);goal['evidence']=[binding];self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'met');binding.update(state='withdrawn',version=2);self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')

    def test_same_exam_and_same_attested_external_record_are_not_double_counted(self):
        self.mock('m',90)
        mock={'id':'m','kind':'mock-score','operator':'at-least','threshold':80,'scale':100}
        official={'id':'o','kind':'official-score','operator':'at-least','threshold':80,'scale':100}
        first=self.bind('o','official-record',result={'score':90,'maxScore':100},proofText='real receipt',source='external',attested=True)
        goal={'conditions':[mock,official],'evidence':[self.bind('m','exam-attempt',examId='m'),self.bind('m','exam-attempt',examId='m',id='duplicate'),first,{**first,'id':'second'}]}
        v=evidence.assess(self.db,self.context,goal);self.assertEqual(v['status'],'met');self.assertEqual(len(v['metrics']['mock']),1);self.assertEqual(len(v['metrics']['official']),1)

    def test_task_only_active_body_is_checked_but_true_standalone_allowed(self):
        self.task('t',body='A',history=[self.pass_item(0),self.pass_item(1)])
        goal={'conditions':[{'id':'k','kind':'independent-criterion','operator':'verified','taskId':'t','criterionIndex':1}]}
        self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'met')
        self.context['bodies']['p']['archived']=True;self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')
        self.task('t',body='noteA',history=[self.pass_item(0),self.pass_item(1)]);self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')
        self.task('t',body='',history=[self.pass_item(0),self.pass_item(1)]);self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'met')
        self.task('t',body='deleted-body',history=[self.pass_item(0),self.pass_item(1)]);self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')
        self.mock('m',82);self.assertEqual(evidence.mock_attempt(self.db,self.context,'m')['score'],82);self.assertIsNone(evidence.mock_attempt(self.db,self.context,'missing'))

    def test_later_binding_cannot_weaken_whole_frozen_task_or_knowledge_rule(self):
        self.task('t',history=[self.pass_item(0)])
        binding=self.bind('k','cognitive-task',taskId='t',criterionIndex=0)
        goal={'conditions':[{'id':'k','kind':'independent-criterion','operator':'verified','taskId':'t'}],'evidence':[binding]}
        self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')
        goal['conditions'][0].pop('taskId');goal['conditions'][0]['knowledgeId']='A';self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')
        binding.pop('criterionIndex');self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'pending')
        self.task('t',history=[self.pass_item(0),self.pass_item(1)]);self.assertEqual(evidence.assess(self.db,self.context,goal)['status'],'met')

    def test_legacy_checkbox_is_not_a_goal_outcome(self):
        before=self.snapshot();v=evidence.assess(self.db,self.context,{'stages':[{'node':'A','done':True}]});self.assertEqual(v['status'],'unconfigured');self.assertEqual(v['metrics'],{'mock':[],'official':[],'independent':[]});self.assertEqual(before,self.snapshot())


if __name__=='__main__':
    unittest.main()
