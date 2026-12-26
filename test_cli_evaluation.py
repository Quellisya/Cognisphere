"""Actual synthetic DB attempt + real subprocess MCP. No user accounts or fees."""
import json,os,sys,tempfile,threading,subprocess,time,unittest
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from typing import get_args
from fastapi import HTTPException
from sqlalchemy import create_engine,text
from sqlalchemy.pool import NullPool
import c3_changes as c3
import guide_api,guide_scopes,s10_grants
import evaluation_protocol as p
import evaluation_provider as native
import cli_evaluation_provider as cli
from cli_runner import CodexCliRunner

class TestEvalCLI(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='cli-eval-unit-')
        self.home=Path(self.tmp.name)/'state';self.root=Path(self.tmp.name)/'workspace';(self.root/'knowledge').mkdir(parents=True);(self.root/'database').mkdir()
        self.path=str(self.root);self.workspace=str(uuid4());self.instance=str(uuid4());self.activation='first'
        (self.root/'universe.json').write_text(json.dumps(dict(id=self.workspace,profileInstanceId=self.instance)),'utf8')
        self.engine=create_engine('sqlite:///'+str(self.root/'database'/'unit.db'),poolclass=NullPool)
        self.criterion=dict(dimension='test',standard='Synthetic exact criterion')
        self.question='Synthetic current question';self.answer='Synthetic submitted answer'
        task=dict(body_id='',scope='Synthetic standalone',evidence='PRIVATE-BACKGROUND-DO-NOT-SEND',criteria=[self.criterion])
        with self.engine.begin() as db:
            db.exec_driver_sql('CREATE TABLE cognitive_tasks(id TEXT PRIMARY KEY,snapshot TEXT NOT NULL)')
            db.execute(text('INSERT INTO cognitive_tasks VALUES ("task",:data)'),dict(data=json.dumps(task)))
            db.exec_driver_sql('CREATE TABLE workspaces(id TEXT PRIMARY KEY)');db.execute(text('INSERT INTO workspaces VALUES (:id)'),dict(id=self.workspace))
            db.exec_driver_sql('CREATE TABLE unit_attempt(id TEXT PRIMARY KEY,state TEXT,revision INTEGER,digest TEXT,receipt TEXT)')
        self.identity=guide_api.profile_id(self.root); self.profile=guide_api.default_profile()
        self.assertEqual(self.profile['mode'],'skip');self.assertFalse(self.profile['key'])
        self.mode='valid';self.started=threading.Event();self.launches=0
        def active(path):
            if path!=self.path:raise HTTPException(409,'wrong workspace')
            return self.root
        self.grants=s10_grants.Service(self.home,active,lambda _:self.engine,lambda:self.activation)
        self.service=cli.Service(self.home,active,lambda _:self.engine,self.grants)
        self.scopes=[]
        def prepared(provider,model):
            self.assertEqual((provider,model),('codex','fixture'))
            @contextmanager
            def launch(argv,cwd,env):
                self.launches+=1;self.started.set()
                if os.name=='nt':env['SYSTEMROOT']=os.environ['SYSTEMROOT']
                env['EVAL_FIXTURE_MODE']=self.mode
                with subprocess.Popen([sys.executable,'-I',str(Path(__file__).with_name('cli_evaluation_fixture.py')),*argv[1:]],cwd=cwd,env=env,
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
                    try:yield proc
                    finally:
                        if proc.poll() is None:proc.kill()
            return CodexCliRunner('fixture',isolation=launch),'fixture-version'
        self.prepared=patch.object(self.service.transport,'prepare',side_effect=prepared);self.prepared.start()
    def tearDown(self):
        self.prepared.stop();self.engine.dispose()
        for scope in self.scopes:guide_scopes.SCOPES.pop(scope,None)
        self.tmp.cleanup()
    def request(self,phase='grade',timeout=5):
        uid=str(uuid4());criterion=c3.canonical(self.criterion);sources=[];refs=[]
        def add(kind,source,content,version):
            sources.append(native.Source(kind,source,version,content));refs.append(p.EvidenceRef(kind=kind,sourceId=source,sourceVersion=version,offset=0,length=len(content)))
        add('criterion','task:criterion:0',criterion,c3.digest(self.criterion))
        more={}
        if phase!='question':
            qver=c3.digest(self.question);aver=c3.digest(self.answer)
            add('question','question',self.question,qver);add('answer','answer',self.answer,aver)
            more=dict(questionId='question',questionDigest=qver,answerId='answer',answerDigest=aver,answerMode=get_args(p.AnswerMode)[0])
        plan=cli.Plan(provider='codex',model='fixture',galaxyIds=[],attemptId=uid,idempotencyKey=str(uuid4()),taskId='task',criterionIndex=0,expectedRevision=1,
            phase=phase,criterionDigest=c3.digest(self.criterion),evidence=refs,budget=p.Budget(maxCalls=1,maxInputChars=50000,maxOutputTokens=2048,timeoutSeconds=timeout,allowPaid=True,allowSubscriptionQuota=True),**more)
        request=self.service.authorize(self.path,plan);self.scopes.append(request.scopeId)
        with self.engine.begin() as db:db.execute(text('INSERT INTO unit_attempt VALUES (:id,"active",1,NULL,NULL)'),dict(id=uid))
        def loader(db,root,ctx,actual):
            row=db.execute(text('SELECT * FROM unit_attempt WHERE id=:id'),dict(id=uid)).mappings().one()
            live=p.LiveAttempt(workspaceId=self.workspace,profileInstanceId=self.instance,scopeId=request.scopeId,grantId=request.grantId,grantRevision=request.grantRevision,
                attemptId=uid,revision=row['revision'],requestBinding=request.binding(),state=row['state'],scopeActive=True,evidenceCurrent=True,acceptedDigest=row['digest'],acceptedReceiptId=row['receipt'])
            return live,sources
        return request,loader
    def business(self,request):
        with self.engine.connect() as db:return tuple(db.execute(text('SELECT state,revision FROM unit_attempt WHERE id=:id'),dict(id=request.attemptId)).first())
    def test_actual_candidate_requires_trusted_cas_and_replay(self):
        req,loader=self.request();out=self.service.evaluate(self.path,req,loader)
        self.assertEqual(out.decision.assessment['score'],3);self.assertEqual(out.usage.outputTokens,17)
        self.assertEqual(out.usage.billing,'unknown');self.assertEqual(self.business(req),('active',1))
        seen=[]
        def persist(db,decision,usage):
            change=db.execute(text('UPDATE unit_attempt SET state="accepted",revision=2,digest=:d,receipt=:r WHERE id=:id AND revision=1 AND state="active"'),dict(id=req.attemptId,d=decision.resultDigest,r=usage.receiptId))
            self.assertEqual(change.rowcount,1);seen.append(1);return 'committed'
        self.assertEqual(self.service.finalize(self.path,req,out,loader,persist),'committed')
        self.assertEqual(self.service.finalize(self.path,req,out,loader,persist).action,'duplicate')
        self.assertEqual(seen,[1]);self.assertEqual(self.grants.rows[req.grantId]['calls'],1)
        with self.assertRaises(HTTPException):self.service.evaluate(self.path,req,loader)
        self.assertEqual(self.launches,1)
    def test_question_result_is_not_score_and_untrusted_provider_disabled(self):
        req,loader=self.request(phase='question')
        out=self.service.evaluate(self.path,req,loader)
        self.assertIsNone(out.decision.assessment)
        self.assertEqual(out.decision.question,'One actual fixture question?')
        self.assertEqual(self.business(req),('active',1))
        with self.assertRaises(HTTPException):self.service.evaluate(self.path,req,loader)
        self.assertEqual(self.launches,1)
        self.prepared.stop()
        try:
            unchecked=cli.Service(self.home,self.service.active_workspace,self.service.database,self.grants)
            with self.assertRaises(HTTPException):unchecked.evaluate(self.path,req,loader)
        finally:self.prepared.start()

    def test_generic_exam_transport_does_not_coerce_frozen_points_to_four(self):
        # Dynamic typed transport only; actual E3 exam grant/meter/CAS belongs
        # to the exam service, not the common 0..4 verification adapter.
        from typing import Literal
        from pydantic import Field
        class Item(p.Strict):
            index:int
            evidenceDigest:p.Digest
            score:int=Field(ge=0,le=15)
            basis:str
            cause:str
            advice:str
            confidence:Literal['high','medium','low']
            sufficient:bool
            criticalError:bool
        class Exam(p.Strict):
            requestBinding:p.Digest
            examId:str
            revision:int
            kind:Literal['grade']
            grades:list[Item]
        body=dict(requestBinding=c3.digest('exam'),examId='exam',revision=7,
                  items=[dict(points=15,evidenceDigest=c3.digest('item'))])
        self.mode='exam'
        result=self.service.transport.execute('codex','fixture',body,Exam,5,lambda:True)
        self.assertEqual(result.result['grades'][0]['score'],11)
        self.assertEqual(result.result['revision'],7)
        self.assertEqual(result.outputTokens,17)

    def test_no_plain_mismatch_ungranted_or_overflow_acceptance(self):
        for mode in ('plain','mismatch','ungranted','overflow'):
            self.mode=mode
            req,loader=self.request()
            with self.assertRaises(native.EvaluationFailure) as e:self.service.evaluate(self.path,req,loader)
            self.assertIsNotNone(e.exception.usage);self.assertEqual(self.business(req),('active',1));self.assertEqual(self.grants.rows[req.grantId]['calls'],1)
    def test_cancel_revoke_timeout_and_late_commit_blocked(self):
        for reason in ('cancel','revoke','timeout'):
            self.mode='slow';self.started.clear();signal=threading.Event();errors=[]
            req,loader=self.request(timeout=1 if reason=='timeout' else 5)
            def run():
                try:self.service.evaluate(self.path,req,loader,cancelled=signal)
                except HTTPException as exc:errors.append(exc)
            thread=threading.Thread(target=run);thread.start();self.assertTrue(self.started.wait(2))
            if reason=='cancel':signal.set()
            elif reason=='revoke':
                with self.grants.lock:self.grants.rows[req.grantId]['revoked']=True
            thread.join(4);self.assertFalse(thread.is_alive());self.assertEqual(len(errors),1)
            self.assertIsNotNone(errors[0].usage);self.assertEqual(self.business(req),('active',1))
        self.mode='valid';req,loader=self.request();out=self.service.evaluate(self.path,req,loader)
        self.activation='changed'
        with self.assertRaises(HTTPException):self.service.finalize(self.path,req,out,loader,lambda *_:self.fail('late commit'))
        self.assertEqual(self.business(req),('active',1))
