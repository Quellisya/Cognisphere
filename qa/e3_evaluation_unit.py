"""Focused E3 real owned loopback/native scorer + real task/ledger transaction.

No personal data, real account or paid request is accessed. Standalone test
uses true #126 grant admission and C2 parent scope, not a patched evaluator.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import tempfile
import threading
import unittest
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import URL, create_engine, text
from sqlalchemy.pool import NullPool

import contributions
import e3_evaluation as e3
import evaluation_provider
import guide_api, guide_scopes, library_api, s10_grants
import verification
import c3_changes as c3
import surface_layout as surface


class E3Verification(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="e3-verification-unit-")
        self.home=Path(self.tmp.name)/"app"
        self.root=Path(self.tmp.name)/"workspace"
        (self.root/"knowledge").mkdir(parents=True)
        (self.root/"database").mkdir()
        self.path=str(self.root);self.workspace=str(uuid4());self.instance=str(uuid4());self.activation="unit-A"
        (self.root/"universe.json").write_text(json.dumps(dict(id=self.workspace,profileInstanceId=self.instance)),"utf8")
        self.engine=create_engine(URL.create("sqlite",database=str(self.root/"database"/"unit.db")),poolclass=NullPool)
        self.task=dict(body_id="",scope="独立成果合成单元",source="外部成果",difficulty="普通知识学习",
            evidence="PRIVATE-BACKGROUND-ONLY-WHEN-EXPLICIT",output="PRIVATE-OUTPUT-DO-NOT-SEND",
            criteria=[dict(dimension="理解",standard="说明本次独立冻结标准")])
        with self.engine.begin() as db:
            db.exec_driver_sql("CREATE TABLE cognitive_tasks(id TEXT PRIMARY KEY,snapshot TEXT NOT NULL)")
            db.execute(text('INSERT INTO cognitive_tasks VALUES ("task",:data)'),dict(data=json.dumps(self.task,ensure_ascii=False)))
            db.exec_driver_sql("CREATE TABLE workspaces(id TEXT PRIMARY KEY)")
            db.execute(text("INSERT INTO workspaces VALUES (:id)"),dict(id=self.workspace))
        self.calls=[];self.mode="structured";self.score=3;self.arrived=threading.Event();self.release=threading.Event()
        owner=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*_):pass
            def do_POST(self):
                body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                owner.calls.append((body,self.headers.get("Authorization")))
                owner.arrived.set()
                if owner.mode=="slow":owner.release.wait(4)
                data=json.loads(body["messages"][-1]["content"])
                answer={k:data[k] for k in ("requestBinding","attemptId","taskId","criterionIndex","expectedRevision","kind")}
                answer["usedEvidence"]=[item["ref"] for item in data["evidence"]]
                if data["kind"]=="question":answer["question"]="请独立说明冻结标准？"
                else:answer.update(score=owner.score,reason="真实结构化合成评分依据",confidence="high",criticalError=False,sufficient=True)
                msg={"content":None,"tool_calls":[dict(type="function",id="unit-native-call",
                    function=dict(name=evaluation_provider.TOOL,arguments=json.dumps(answer,ensure_ascii=False)))]}
                if owner.mode=="plain":msg={"content":json.dumps(answer)}
                raw=json.dumps(dict(choices=[dict(message=msg)],usage=dict(completion_tokens=30)),ensure_ascii=False).encode()
                try:
                    self.send_response(200);self.send_header("Content-Type","application/json")
                    self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
                except OSError:pass
        self.http=ThreadingHTTPServer(("127.0.0.1",0),Handler);self.http.daemon_threads=True
        self.http_thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.http_thread.start()
        self.profile={**guide_api.default_profile(),"mode":"local","localModel":"native-unit",
            "endpoint":f"http://127.0.0.1:{self.http.server_port}/v1","revision":1,"nativeTools":"supported"}
        self.identity=guide_api.profile_id(self.root)
        guide_api.save_profile(self.home,self.identity,self.profile)
        def active(path):
            if path!=self.path:raise HTTPException(409,"wrong workspace")
            return self.root
        def authorize(origin:str=Header(),x_session:str=Header()):
            if origin!="http://127.0.0.1:19293" or x_session!="unit":raise HTTPException(403)
        self.grants=s10_grants.Service(self.home,active,lambda _:self.engine,lambda:self.activation)
        self.service=e3.Service(self.home,active,lambda _:self.engine,self.grants,lambda:self.activation)
        app=FastAPI();app.include_router(self.grants.routes(authorize));app.include_router(self.service.routes(authorize))
        self.client=TestClient(app)
        self.headers={"Origin":"http://127.0.0.1:19293","X-Session":"unit"}
        with self.engine.begin() as db:
            scope=guide_scopes.create(guide_scopes.ScopeRequest(path=self.path,label="明确合成核验任务",
                   galaxyIds=[],noteIds=[],maxCalls=15,maxInputChars=60000),self.identity,self.profile,
                   library_api.context(self.home,self.root,db))
        self.scope=scope["id"]
        self.grant=self.new_grant()

    def tearDown(self):
        self.release.set();self.http.shutdown();self.http.server_close();self.http_thread.join(1)
        self.client.close();self.engine.dispose();guide_scopes.SCOPES.pop(self.scope,None);self.tmp.cleanup()

    def good(self,r):
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def new_grant(self,**extra):
        data=dict(path=self.path,scopeId=self.scope,purpose="task",maxCalls=8,maxInputChars=150000,
             maxOutputTokens=32768,maxFeeCents=0,ttlSeconds=300,allowPaid=False,capabilities=["learning-eval"])
        data.update(extra)
        return self.good(self.client.post("/api/v2/agent/grants",headers=self.headers,json=data))

    def grant_view(self):
        return self.good(self.client.post("/api/v2/agent/grants/"+self.grant["id"]+"/query",
                                         headers=self.headers,json=dict(path=self.path)))

    def inspect(self):
        return self.good(self.client.get("/api/v2/learning/evaluation/tasks/task",headers=self.headers,params={"path":self.path}))

    def payload(self,action,revision,**extra):
        body=dict(path=self.path,expectedProfileInstanceId=self.instance,requestKey=str(uuid4()),
                  action=action,revision=revision,scopeId=self.scope,grantId=self.grant["id"],
                  grantVersion=self.grant_view()["version"])
        body.update(extra)
        return body

    def run_turn(self,payload):
        return self.client.post("/api/v2/learning/evaluation/tasks/task/turn",headers=self.headers,json=payload)

    def ledger(self):
        with self.engine.connect() as db:
            return list(db.execute(text("SELECT event FROM contributions ORDER BY rowid"))) if db.dialect.has_table(db,"contributions") else []

    def test_actual_native_pass_replay_and_single_history_credit(self):
        initial=self.inspect()
        self.assertFalse(initial["managed"])
        self.assertEqual(initial["state"]["revision"],0)
        self.assertEqual(initial["scopeTarget"]["galaxyIds"],[])
        ask_body=self.payload("ask",0)
        ask=self.good(self.run_turn(ask_body))
        self.assertEqual(ask["state"]["revision"],1)
        self.assertEqual(ask["state"]["current"]["question"],"请独立说明冻结标准？")
        self.assertEqual(ask["state"]["current"]["questionReceipt"]["id"],ask["receiptId"])
        self.assertTrue(self.inspect()["managed"])
        self.assertEqual(len(self.calls),1)
        replay=self.good(self.run_turn(ask_body))
        self.assertTrue(replay["replayed"]);self.assertEqual(replay["receiptId"],ask["receiptId"])
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.run_turn({**ask_body,"answer":"changed"}).status_code,409)
        response=self.payload("answer",1,answer="本次独立明确作答")
        actual=self.good(self.run_turn(response))
        self.assertEqual(actual["state"]["revision"],2)
        self.assertTrue(actual["state"]["history"][0]["passed"])
        self.assertEqual(actual["state"]["history"][0]["evaluationReceipt"]["id"],actual["receiptId"])
        self.assertEqual(len(self.ledger()),1)
        self.assertEqual(self.grant_view()["remaining"]["calls"],6)
        self.good(self.run_turn(response));self.assertEqual(len(self.calls),2)
        self.assertEqual(len(self.ledger()),1)
        self.assertEqual(self.inspect()["state"]["history"],actual["state"]["history"])
        for body,header in self.calls:
            self.assertIsNone(header)
            wire=json.dumps(body,ensure_ascii=False)
            for forbidden in ("PRIVATE-BACKGROUND","PRIVATE-OUTPUT",self.workspace,self.grant["id"],self.path):
                self.assertNotIn(forbidden,wire)

    def test_correction_preserves_prior_version_and_does_not_double_reward(self):
        self.good(self.run_turn(self.payload("ask",0)))
        before=self.good(self.run_turn(self.payload("answer",1,answer="原独立作答")))
        self.assertEqual(len(self.ledger()),1)
        self.score=0
        correction=self.payload("appeal",2,answer="补证：此前结论确实不成立",objection="有明确证据纠正历史误评",target=0)
        after=self.good(self.run_turn(correction))
        entry=after["state"]["history"][0]
        self.assertEqual(entry["score"],0)
        self.assertFalse(entry["passed"])
        self.assertEqual(entry["versions"][0]["score"],3)
        self.assertTrue(entry["versions"][0]["passed"])
        self.assertEqual(entry["versions"][0]["evaluationReceipt"]["id"],before["receiptId"])
        self.assertEqual(len(self.ledger()),2)
        latest=json.loads(self.ledger()[-1][0])
        self.assertEqual(latest["quality"],0)
        self.assertEqual(latest["correction"]["original"],"task")
        self.good(self.run_turn(correction));self.assertEqual(len(self.calls),3);self.assertEqual(len(self.ledger()),2)

    def test_grant_denial_plain_reply_and_old_or_duplicate_stale(self):
        self.assertEqual(self.run_turn(dict(path=self.path,revision=0,requestKey="missing",action="ask")).status_code,403)
        self.assertFalse(self.calls)
        self.assertEqual(self.run_turn({**self.payload("ask",0),"model":"fabricated"}).status_code,422)
        self.mode="plain"
        trial=self.payload("ask",0)
        self.assertEqual(self.run_turn(trial).status_code,502)
        self.assertEqual(self.inspect()["state"]["revision"],0)
        self.assertFalse(self.ledger())
        self.assertEqual(self.run_turn(trial).status_code,409)
        self.assertEqual(len(self.calls),1)
        self.mode="structured"
        self.good(self.run_turn(self.payload("ask",0,includeArtifact=True)))
        self.assertIn("PRIVATE-BACKGROUND-ONLY-WHEN-EXPLICIT",json.dumps(self.calls[-1][0]))
        self.assertEqual(self.run_turn(self.payload("answer",0,answer="stale")).status_code,409)
        self.assertEqual(len(self.calls),2)

    def test_cross_shared_note_requires_full_actual_domain_before_any_call(self):
        # A selected primary plot is not the same as owning only one galaxy
        # of a shared original source. No provider result can broaden the scope.
        source=str(uuid4())
        raw=f'---\nnode_id: {source}\nsource: "synthetic shared source"\n---\nPRIVATE_SHARED_BODY'
        (self.root/"knowledge"/"shared.md").write_text(raw,"utf8")
        with self.engine.begin() as db:
            db.exec_driver_sql("CREATE TABLE sky(id INTEGER PRIMARY KEY,data TEXT)")
            db.execute(text("INSERT INTO sky VALUES(1,:data)"),dict(data=json.dumps([
                dict(id="g1",name="A",kind="星系"), dict(id="g2",name="B",kind="星系"),
                dict(id="p1",name="Planet A",kind="天体",celestial="行星",parent="g1"),
                dict(id="p2",name="Planet B",kind="天体",celestial="行星",parent="g2")],ensure_ascii=False)))
            surface.persist(db,dict(id="plot-a",knowledgeId="knowledge-a",sourceNoteId=source,noteRefs=[source],planetId="p1",name="实际 A"))
            other=str(uuid4())
            (self.root/"knowledge"/"other.md").write_text(f'---\nnode_id: {other}\nsource: "other source"\n---\nOther',"utf8")
            surface.persist(db,dict(id="plot-b",knowledgeId="knowledge-b",sourceNoteId=other,noteRefs=[other,source],planetId="p2",name="实际 B"))
            self.task["body_id"]="knowledge-a"
            db.execute(text('UPDATE cognitive_tasks SET snapshot=:data WHERE id="task"'),
                       dict(data=json.dumps(self.task,ensure_ascii=False)))
            ctx=library_api.context(self.home,self.root,db)
            old_scope=self.scope
            self.scope=guide_scopes.create(guide_scopes.ScopeRequest(path=self.path,label="partial source scope",
                galaxyIds=["g1"],noteIds=[],maxCalls=8,maxInputChars=150000),self.identity,self.profile,ctx)["id"]
        self.grant=self.new_grant()
        self.assertEqual(set(self.inspect()["scopeTarget"]["galaxyIds"]),{"g1","g2"})
        self.assertEqual(self.run_turn(self.payload("ask",0)).status_code,403)
        self.assertEqual(len(self.calls),0)
        self.assertEqual(self.grant_view()["remaining"]["calls"],8)
        with self.engine.begin() as db:
            partial_scope=self.scope
            self.scope=guide_scopes.create(guide_scopes.ScopeRequest(path=self.path,label="full source scope",
                galaxyIds=["g1","g2"],noteIds=[],maxCalls=8,maxInputChars=150000),
                self.identity,self.profile,library_api.context(self.home,self.root,db))["id"]
        self.grant=self.new_grant()
        self.good(self.run_turn(self.payload("ask",0)))
        self.assertEqual(len(self.calls),1)
        self.assertNotIn("PRIVATE_SHARED_BODY",json.dumps(self.calls[0][0]))
        guide_scopes.SCOPES.pop(old_scope,None)
        guide_scopes.SCOPES.pop(partial_scope,None)

    def test_revoked_grant_late_result_does_not_create_score(self):
        self.mode="slow";body=self.payload("ask",0);answers=[]
        worker=threading.Thread(target=lambda:answers.append(self.run_turn(body)));worker.start()
        self.assertTrue(self.arrived.wait(3))
        current=self.grant_view()
        revoked=self.good(self.client.post("/api/v2/agent/grants/"+self.grant["id"]+"/revoke",
                     headers=self.headers,json=dict(path=self.path,version=current["version"])))
        self.assertEqual(revoked["state"],"revoked")
        self.release.set();worker.join(5)
        self.assertFalse(worker.is_alive())
        self.assertEqual(answers[0].status_code,409)
        self.assertEqual(self.inspect()["state"]["revision"],0)
        self.assertFalse(self.ledger())
        self.assertEqual(len(self.calls),1)

    def test_explicit_cancel_late_native_response_leaves_state_and_usage(self):
        self.mode="slow"
        body=self.payload("ask",0);answers=[]
        worker=threading.Thread(target=lambda:answers.append(self.run_turn(body)));worker.start()
        self.assertTrue(self.arrived.wait(3))
        cancelled=self.good(self.client.post("/api/v2/learning/evaluation/tasks/task/cancel",headers=self.headers,
            json=dict(path=self.path,requestKey=body["requestKey"])))
        self.assertEqual(cancelled["status"],"cancelled")
        self.release.set();worker.join(5);self.assertFalse(worker.is_alive())
        self.assertEqual(answers[0].status_code,409)
        self.assertEqual(self.inspect()["state"]["revision"],0)
        self.assertEqual(self.grant_view()["remaining"]["calls"],7)
        self.assertFalse(self.ledger())
        self.assertEqual(self.run_turn(body).status_code,409)
        self.assertEqual(len(self.calls),1)


if __name__=="__main__":
    unittest.main()
