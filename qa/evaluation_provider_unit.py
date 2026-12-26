"""Real loopback HTTP/native results and actual #126 scope/meter guards, using
only independent synthetic fixture paths. No actual online credential/request.
"""
import json, tempfile, threading, unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from uuid import uuid4
from unittest.mock import patch

from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine,text
from sqlalchemy.pool import NullPool

import c3_changes as c3
import evaluation_protocol as p
import evaluation_provider as adapter
import guide_api, guide_scopes, library_api, s10_grants

class EvalProviderTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='e1-eval-provider-')
        self.home=Path(self.tmp.name)/'state';self.root=Path(self.tmp.name)/'workspace';(self.root/'knowledge').mkdir(parents=True);(self.root/'database').mkdir()
        self.path=str(self.root);self.workspace=str(uuid4());self.instance=str(uuid4());self.activation='first'
        (self.root/'universe.json').write_text(json.dumps(dict(id=self.workspace,profileInstanceId=self.instance)),'utf8')
        self.engine=create_engine('sqlite:///'+str(self.root/'database'/'unit.db'),poolclass=NullPool)
        self.criterion=dict(dimension='理解',standard='Synthetic exact criterion, no other task/private history')
        self.question='Synthetic current question';self.answer='Synthetic user answer, explicit submission'
        self.task=dict(body_id='',scope='Synthetic actual standalone',source='外部成果',evidence='PRIVATE-BACKGROUND-DO-NOT-SEND',output='PRIVATE-OUTPUT-DO-NOT-SEND',criteria=[self.criterion])
        with self.engine.begin() as db:
            db.exec_driver_sql('CREATE TABLE cognitive_tasks(id TEXT PRIMARY KEY,snapshot TEXT NOT NULL)')
            db.execute(text('INSERT INTO cognitive_tasks VALUES ("task",:data)'),dict(data=json.dumps(self.task)))
            db.exec_driver_sql('CREATE TABLE workspaces(id TEXT PRIMARY KEY)');db.execute(text('INSERT INTO workspaces VALUES (:id)'),dict(id=self.workspace))
            db.exec_driver_sql('CREATE TABLE unit_attempt(id TEXT PRIMARY KEY,state TEXT,revision INTEGER,digest TEXT,receipt TEXT)')
        self.requests=[];self.mode='valid';self.arrived=threading.Event();self.release=threading.Event()
        owner=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*_):pass
            def do_POST(self):
                data=json.loads(self.rfile.read(int(self.headers['Content-Length'])));owner.requests.append((self.path,data,self.headers.get('Authorization')));owner.arrived.set()
                if owner.mode=='slow':owner.release.wait(4)
                body=json.loads(data['messages'][-1]['content'])
                result={k:body[k] for k in ('requestBinding','attemptId','taskId','criterionIndex','expectedRevision','kind')}
                result['usedEvidence']=[v['ref'] for v in body['evidence']]
                if body['kind']=='question':result['question']='One exact synthetic question?'
                else:result.update(score=3,reason='Actual structured synthetic proof',confidence='high',criticalError=False,sufficient=True)
                if owner.mode=='mismatch':result['attemptId']='different-attempt'
                if owner.mode=='ungranted':result['usedEvidence'][0]['length']+=1
                if owner.mode=='plain':msg={'content':json.dumps(result)}
                else:msg={'content':None,'tool_calls':[{'id':'actual-call','type':'function','function':{'name':adapter.TOOL,'arguments':json.dumps(result,ensure_ascii=False)}}]}
                tokens=data['max_tokens']+1 if owner.mode=='overflow' else 17
                raw=json.dumps({'choices':[{'message':msg}],'usage':{'completion_tokens':tokens}},ensure_ascii=False).encode()
                try:self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
                except (OSError,ConnectionError):pass
        self.http=ThreadingHTTPServer(('127.0.0.1',0),Handler);self.http.daemon_threads=True
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start()
        self.identity=guide_api.profile_id(self.root)
        self.profile={**guide_api.default_profile(),'mode':'local','localModel':'synthetic-native','endpoint':f'http://127.0.0.1:{self.http.server_port}/v1','nativeTools':'supported','revision':1}
        guide_api.save_profile(self.home,self.identity,self.profile)
        def active(path):
            if path!=self.path:raise HTTPException(409,'wrong workspace')
            return self.root
        def authorize(x_session:str=Header()):
            if x_session!='unit':raise HTTPException(403)
        self.grants=s10_grants.Service(self.home,active,lambda _:self.engine,lambda:self.activation)
        self.service=adapter.Service(self.home,active,lambda _:self.engine,self.grants)
        app=FastAPI();app.include_router(self.grants.routes(authorize));self.client=TestClient(app)
        self.headers={'X-Session':'unit'};self.scope=self.new_scope(self.profile)

    def tearDown(self):
        self.release.set();self.http.shutdown();self.http.server_close();self.thread.join(1);self.client.close();self.engine.dispose()
        guide_scopes.SCOPES.pop(self.scope,None);self.tmp.cleanup()

    def new_scope(self,profile):
        with self.engine.begin() as db:
            ctx=library_api.context(self.home,self.root,db)
            return guide_scopes.create(guide_scopes.ScopeRequest(path=self.path,label='explicit synthetic evaluation',galaxyIds=[],noteIds=[],maxCalls=12,maxInputChars=500000),self.identity,profile,ctx)['id']

    def grant(self,*,allowPaid=False,maxInputChars=120000,maxCalls=2,maxOutputTokens=4096,maxFeeCents=0):
        r=self.client.post('/api/v2/agent/grants',headers=self.headers,json=dict(path=self.path,scopeId=self.scope,purpose='task',maxCalls=maxCalls,maxInputChars=maxInputChars,maxOutputTokens=maxOutputTokens,maxFeeCents=maxFeeCents,ttlSeconds=200,allowPaid=allowPaid,capabilities=['learning-eval']))
        self.assertEqual(r.status_code,200,r.text);return r.json()

    def request(self,grant,phase='grade',*,maxInputChars=120000,maxOutputTokens=2048,timeout=5,allowPaid=False):
        uid=str(uuid4());criterion=c3.canonical(self.criterion);sources=[];refs=[]
        def add(kind,source,content,version):
            sources.append(adapter.Source(kind,source,version,content));refs.append(dict(kind=kind,sourceId=source,sourceVersion=version,offset=0,length=len(content)))
        add('criterion','task:criterion:0',criterion,c3.digest(self.criterion))
        more={}
        if phase!='question':
            qver=c3.digest(self.question);aver=c3.digest(self.answer)
            add('question','question',self.question,qver);add('answer','answer',self.answer,aver)
            more=dict(questionId='question',questionDigest=qver,answerId='answer',answerDigest=aver,answerMode='独立')
        request=p.Request(workspaceId=self.workspace,profileInstanceId=self.instance,scopeId=self.scope,grantId=grant['id'],grantRevision=grant['version'],attemptId=uid,idempotencyKey=str(uuid4()),taskId='task',criterionIndex=0,expectedRevision=1,phase=phase,
                          provider=p.Provider(mode=self.profile['mode'],runnerId=adapter.RUNNER,model=guide_api.active_model(self.profile)),criterionDigest=c3.digest(self.criterion),evidence=[p.EvidenceRef(**r) for r in refs],
                          budget=p.Budget(maxCalls=1,maxInputChars=maxInputChars,maxOutputTokens=maxOutputTokens,timeoutSeconds=timeout,maxFeeCents=0 if not allowPaid else None,allowPaid=allowPaid),**more)
        with self.engine.begin() as db:db.execute(text('INSERT INTO unit_attempt VALUES (:id,"active",1,NULL,NULL)'),dict(id=uid))
        def loader(db,root,ctx,actual):
            row=db.execute(text('SELECT * FROM unit_attempt WHERE id=:id'),dict(id=uid)).mappings().one()
            live=p.LiveAttempt(workspaceId=self.workspace,profileInstanceId=self.instance,scopeId=self.scope,grantId=grant['id'],grantRevision=grant['version'],attemptId=uid,revision=row['revision'],requestBinding=request.binding(),state=row['state'],scopeActive=True,evidenceCurrent=True,acceptedDigest=row['digest'],acceptedReceiptId=row['receipt'])
            return live,sources
        return request,loader

    def counters(self,grant):return self.grants.rows[grant['id']]['calls']
    def business(self,request):
        with self.engine.connect() as db:return db.execute(text('SELECT state,revision FROM unit_attempt WHERE id=:id'),dict(id=request.attemptId)).first()

    def test_actual_native_result_metered_and_commit_only_current_attempt(self):
        grant=self.grant();request,loader=self.request(grant)
        outcome=self.service.evaluate(self.path,request,loader)
        self.assertEqual(outcome.decision.assessment['score'],3);self.assertEqual(outcome.usage.outputTokens,17);self.assertFalse(outcome.usage.outputEstimated);self.assertEqual(outcome.usage.feeCents,0)
        self.assertEqual(len(self.requests),1);path,payload,header=self.requests[0];self.assertEqual(path,'/v1/chat/completions');self.assertIsNone(header)
        wire=json.dumps(payload,ensure_ascii=False);self.assertEqual(outcome.usage.inputChars,len(wire));self.assertNotIn('PRIVATE-BACKGROUND',wire);self.assertNotIn(self.workspace,wire);self.assertNotIn(grant['id'],wire);self.assertEqual(self.counters(grant),1)
        self.assertEqual(self.business(request),('active',1))
        seen=[]
        def persist(db,decision,usage):
            changed=db.execute(text('UPDATE unit_attempt SET state="accepted", revision=2,digest=:digest,receipt=:receipt WHERE id=:id AND state="active" AND revision=1'),dict(id=request.attemptId,digest=decision.resultDigest,receipt=usage.receiptId));self.assertEqual(changed.rowcount,1);seen.append(1);return 'actual-fixture-commit'
        self.assertEqual(self.service.finalize(self.path,request,outcome,loader,persist),'actual-fixture-commit');self.assertEqual(self.business(request),('accepted',2))
        self.assertEqual(self.service.finalize(self.path,request,outcome,loader,persist).action,'duplicate');self.assertEqual(seen,[1])
        with self.assertRaises(HTTPException):self.service.evaluate(self.path,request,loader)
        self.assertEqual(len(self.requests),1)

    def test_plain_or_wrong_attempt_or_excess_output_never_grade(self):
        for mode in ('plain','mismatch','ungranted','overflow'):
            self.mode=mode;grant=self.grant();request,loader=self.request(grant)
            with self.assertRaises(adapter.EvaluationFailure) as caught:self.service.evaluate(self.path,request,loader)
            self.assertIsNotNone(caught.exception.usage);self.assertEqual(self.counters(grant),1);self.assertEqual(self.business(request),('active',1))
        self.assertEqual(len(self.requests),4)

    def test_budget_or_profile_native_or_scope_denial_zero_wire_calls(self):
        grant=self.grant(maxInputChars=100);request,loader=self.request(grant)
        with self.assertRaises(HTTPException):self.service.evaluate(self.path,request,loader)
        self.assertEqual(self.counters(grant),0)
        grant=self.grant();request,loader=self.request(grant,maxOutputTokens=1)
        with self.assertRaises(HTTPException):self.service.evaluate(self.path,request,loader)
        self.assertEqual(self.counters(grant),0)
        grant=self.grant();request,loader=self.request(grant)
        self.profile={**self.profile,'nativeTools':'unsupported'};guide_api.save_profile(self.home,self.identity,self.profile)
        with self.assertRaises(HTTPException):self.service.evaluate(self.path,request,loader)
        self.assertEqual(self.counters(grant),0);self.assertFalse(self.requests)

    def test_cancel_or_revoke_inflight_discards_and_charges(self):
        self.mode='slow';grant=self.grant();request,loader=self.request(grant);signal=threading.Event();errors=[]
        def invoke():
            try:self.service.evaluate(self.path,request,loader,cancelled=signal)
            except HTTPException as e:errors.append(e)
        t=threading.Thread(target=invoke);t.start();self.assertTrue(self.arrived.wait(2));signal.set();t.join(2);self.assertFalse(t.is_alive());self.release.set()
        self.assertEqual(len(errors),1);self.assertIsNotNone(errors[0].usage);self.assertEqual(self.business(request),('active',1));self.assertEqual(self.counters(grant),1)

    def test_late_source_revision_and_scope_change_no_accept(self):
        grant=self.grant();request,loader=self.request(grant);outcome=self.service.evaluate(self.path,request,loader)
        self.activation='second'
        with self.assertRaises(HTTPException):self.service.finalize(self.path,request,outcome,loader,lambda *_:self.fail('unexpected commit'))
        self.assertEqual(self.business(request),('active',1));self.assertEqual(self.counters(grant),1)

    def test_online_unapproved_and_unknown_finite_fee_never_network(self):
        # Synthetic profile only, never invoke the external endpoint.
        self.profile={**self.profile,'mode':'online','address':'https://example.invalid/v1','onlineModel':'synthetic-online','key':'synthetic-only-key','revision':2,'nativeTools':'supported'}
        guide_api.save_profile(self.home,self.identity,self.profile);guide_scopes.SCOPES.pop(self.scope,None);self.scope=self.new_scope(self.profile)
        with patch.dict('os.environ',{'COGNISPHERE_ONLINE_FEE':''}):
            rejected=self.client.post('/api/v2/agent/grants',headers=self.headers,json=dict(path=self.path,scopeId=self.scope,purpose='task',maxCalls=1,maxInputChars=120000,maxOutputTokens=2048,maxFeeCents=0,ttlSeconds=200,allowPaid=True,capabilities=['learning-eval']))
            self.assertEqual(rejected.status_code,429)
            grant=self.grant(maxCalls=1,maxOutputTokens=2048,maxFeeCents=None,allowPaid=True)
            request,loader=self.request(grant,allowPaid=False)
            with patch('evaluation_provider._send') as send:
                with self.assertRaises(HTTPException):self.service.evaluate(self.path,request,loader)
                send.assert_not_called()
            self.assertEqual(self.counters(grant),0)
        self.assertFalse(self.requests)

if __name__=='__main__':unittest.main(verbosity=2)
