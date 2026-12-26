"""Real E3 route + actual isolated synthetic CLI/MCP subprocess.

No account, API key, network other than fixture loopback, or user's data.
Only executable isolation is replaced by a deliberately synthetic child.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from uuid import uuid4
from unittest.mock import patch

from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import URL, create_engine, text
from sqlalchemy.pool import NullPool

import cli_evaluation_provider as cli
from cli_runner import CodexCliRunner
import e3_evaluation as e3
import guide_api
import guide_scopes
import s10_grants
import surface_layout as surface


class E3CliRoute(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="e3-cli-route-")
        self.home=Path(self.tmp.name)/"app"; self.root=Path(self.tmp.name)/"workspace"
        (self.root/"knowledge").mkdir(parents=True); (self.root/"database").mkdir()
        self.path=str(self.root);self.workspace=str(uuid4());self.instance=str(uuid4());self.activation="initial"
        (self.root/"universe.json").write_text(json.dumps(dict(id=self.workspace,profileInstanceId=self.instance)),"utf8")
        self.engine=create_engine(URL.create("sqlite",database=str(self.root/"database"/"unit.db")),poolclass=NullPool)
        self.task=dict(body_id="",scope="Standalone outcome",source="外部成果",difficulty="普通知识学习",
            evidence="PRIVATE-BACKGROUND-DONT-SEND",output="PRIVATE-OUTPUT-DONT-SEND",
            criteria=[dict(dimension="理解",standard="Explain an exact assessed concept")])
        with self.engine.begin() as db:
            db.exec_driver_sql("CREATE TABLE cognitive_tasks(id TEXT PRIMARY KEY,snapshot TEXT NOT NULL)")
            db.execute(text("INSERT INTO cognitive_tasks VALUES ('task',:data)"),dict(data=json.dumps(self.task,ensure_ascii=False)))
            db.exec_driver_sql("CREATE TABLE workspaces(id TEXT PRIMARY KEY)")
            db.execute(text("INSERT INTO workspaces VALUES (:id)"),dict(id=self.workspace))
        self.identity=guide_api.profile_id(self.root)
        profile=guide_api.load_profile(self.home,self.identity)
        self.assertEqual(profile["mode"],"skip");self.assertFalse(profile["key"])
        self.mode="valid";self.arrived=threading.Event();self.launches=0;self.existing_scopes=set(guide_scopes.SCOPES)
        def active(path):
            if path!=self.path:raise HTTPException(409,"wrong workspace")
            return self.root
        def auth(origin:str=Header(),x_session:str=Header()):
            if (origin,x_session)!=("http://127.0.0.1:19297","unit"):raise HTTPException(403)
        self.grants=s10_grants.Service(self.home,active,lambda _:self.engine,lambda:self.activation)
        self.cli=cli.Service(self.home,active,lambda _:self.engine,self.grants,
                             providers={"codex":("fixture",None,["fixture-model"])})
        self.service=e3.Service(self.home,active,lambda _:self.engine,self.grants,lambda:self.activation,self.cli)
        def prepared(provider,model):
            self.assertEqual((provider,model),("codex","fixture-model"))
            @contextmanager
            def launch(argv,cwd,env):
                self.launches+=1;self.arrived.set()
                if os.name=="nt":env["SYSTEMROOT"]=os.environ["SYSTEMROOT"]
                env["EVAL_FIXTURE_MODE"]=self.mode
                fixture=Path(__file__).resolve().parent.parent/"cli_evaluation_fixture.py"
                with subprocess.Popen([sys.executable,"-I",str(fixture),*argv[1:]],cwd=cwd,env=env,
                      stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
                    try:yield proc
                    finally:
                        if proc.poll() is None:proc.kill()
            return CodexCliRunner("fixture",isolation=launch),"fixture-version"
        self.prepared=patch.object(self.cli.transport,"prepare",side_effect=prepared);self.prepared.start()
        app=FastAPI();app.include_router(self.grants.routes(auth));app.include_router(self.service.routes(auth))
        self.client=TestClient(app);self.headers={"Origin":"http://127.0.0.1:19297","X-Session":"unit"}

    def tearDown(self):
        self.client.close();self.prepared.stop();self.engine.dispose()
        for key in set(guide_scopes.SCOPES)-self.existing_scopes:guide_scopes.SCOPES.pop(key,None)
        self.tmp.cleanup()

    def good(self,response):
        self.assertEqual(response.status_code,200,response.text);return response.json()

    def inspect(self):
        return self.good(self.client.get("/api/v2/learning/evaluation/tasks/task",headers=self.headers,params={"path":self.path}))

    def body(self,action,revision,**extra):
        data=dict(path=self.path,expectedProfileInstanceId=self.instance,requestKey=str(uuid4()),action=action,revision=revision,
                  cli=dict(provider="codex",model="fixture-model",galaxyIds=[],allowPaid=True,allowSubscriptionQuota=True))
        data.update(extra);return data

    def turn(self,body,headers=None):
        return self.client.post("/api/v2/learning/evaluation/tasks/task/turn",headers=self.headers if headers is None else headers,json=body)

    def ledger(self):
        with self.engine.connect() as db:
            return list(db.execute(text("SELECT event FROM contributions ORDER BY rowid"))) if surface.has(db,"contributions") else []

    def test_actual_cli_route_with_skip_profile_one_use_receipts_and_replay(self):
        before=self.inspect()
        self.assertEqual(before["provider"]["mode"],"skip")
        self.assertEqual(before["cliProviders"],[dict(provider="codex",configured=True,models=["fixture-model"]),
                                                  dict(provider="claude",configured=False,models=[])])
        body=self.body("ask",0)
        result=self.good(self.turn(body))
        self.assertEqual(result["state"]["current"]["question"],"One actual fixture question?")
        self.assertEqual(result["state"]["current"]["questionReceipt"]["id"],result["receiptId"])
        self.assertEqual(result["usage"]["provider"]["mode"],"cli")
        self.assertEqual(result["usage"]["billing"],"unknown");self.assertIsNone(result["usage"]["feeCents"])
        self.assertEqual(result["authorization"]["grantVersion"],2)
        grant=self.grants.rows[result["authorization"]["grantId"]]
        self.assertEqual((grant["calls"],grant["cliGoal"],grant["transport"]),(1,"evaluation","codex-cli"))
        self.assertTrue(self.good(self.turn(body))["replayed"]);self.assertEqual(self.launches,1)
        grade=self.body("answer",1,answer="My actual response")
        evaluated=self.good(self.turn(grade))
        self.assertTrue(evaluated["state"]["history"][0]["passed"])
        self.assertEqual(evaluated["state"]["history"][0]["evaluationReceipt"]["id"],evaluated["receiptId"])
        self.assertEqual(len(self.ledger()),1);self.assertEqual(self.launches,2)
        self.assertEqual(self.good(self.turn(grade))["receiptId"],evaluated["receiptId"])
        self.assertEqual(self.turn({**grade,"answer":"Different"}).status_code,409)
        self.assertEqual(len(self.ledger()),1);self.assertEqual(self.launches,2)

    def test_actual_cli_route_unconfigured_wrong_domain_or_consent_rejected(self):
        data=self.body("ask",0); good=data["cli"]
        for cli_fields,status in ((dict(good,provider="claude"),409),(dict(good,model="invented"),409),
                                  (dict(good,galaxyIds=["outside"]),409),(dict(good,allowPaid=False),422),
                                  (dict(good,allowSubscriptionQuota=False),422),(dict(good,allowPaid=1),422)):
            self.assertEqual(self.turn({**data,"cli":cli_fields}).status_code,status)
        self.assertEqual(self.turn({**data,"grantId":"invented"}).status_code,422)
        self.assertEqual(self.turn(data,headers={"Origin":self.headers["Origin"],"X-Session":"invalid"}).status_code,403)
        self.assertEqual(self.turn({"path":self.path,"requestKey":"no-cli","revision":0,"action":"ask"}).status_code,409)
        self.assertEqual(self.launches,0);self.assertEqual(self.inspect()["state"]["revision"],0)
        self.assertFalse(self.grants.rows)

    def test_cancel_during_authorization_before_cli_launch(self):
        original=self.cli.transport.prepare
        entered=threading.Event();resume=threading.Event()
        def slow(*args,**kwargs):
            entered.set();resume.wait(4);return original(*args,**kwargs)
        body=self.body("ask",0);answers=[]
        with patch.object(self.cli.transport,"prepare",side_effect=slow):
            worker=threading.Thread(target=lambda:answers.append(self.turn(body)));worker.start()
            self.assertTrue(entered.wait(3))
            try:
                cancelled=self.good(self.client.post("/api/v2/learning/evaluation/tasks/task/cancel",
                    headers=self.headers,json=dict(path=self.path,requestKey=body["requestKey"])))
                self.assertEqual(cancelled["status"],"cancelled")
            finally:resume.set()
            worker.join(5);self.assertFalse(worker.is_alive())
        self.assertEqual(answers[0].status_code,409)
        self.assertEqual(self.launches,0);self.assertEqual(self.inspect()["state"]["revision"],0)
        self.assertTrue(self.grants.rows)
        self.assertTrue(all(row["revoked"] and row["calls"]==0 for row in self.grants.rows.values()))

    def test_structured_failure_and_cancellation_no_business_writes(self):
        for mode in ("plain","mismatch","ungranted","overflow"):
            self.mode=mode;result=self.turn(self.body("ask",0))
            self.assertEqual(result.status_code,409 if mode not in ("overflow",) else 429,result.text)
            self.assertIn("usage",result.json()["detail"])
            self.assertEqual(self.inspect()["state"]["revision"],0)
        self.mode="slow";self.arrived.clear();body=self.body("ask",0)
        answers=[];worker=threading.Thread(target=lambda:answers.append(self.turn(body)));worker.start()
        self.assertTrue(self.arrived.wait(4))
        cancelled=self.good(self.client.post("/api/v2/learning/evaluation/tasks/task/cancel",
            headers=self.headers,json=dict(path=self.path,requestKey=body["requestKey"])))
        self.assertEqual(cancelled["status"],"cancelled")
        worker.join(5);self.assertFalse(worker.is_alive())
        self.assertEqual(answers[0].status_code,409)
        self.assertEqual(self.inspect()["state"]["revision"],0);self.assertFalse(self.ledger())
        self.assertEqual(self.turn(body).status_code,409)
        self.assertEqual(self.launches,5)

    def test_real_cli_grant_revoke_or_activation_change_blocks_late_result(self):
        for reason in ("revoke","activation"):
            self.mode="slow";self.arrived.clear();body=self.body("ask",0)
            errors=[];worker=threading.Thread(target=lambda:errors.append(self.turn(body)));worker.start()
            self.assertTrue(self.arrived.wait(4))
            with self.engine.connect() as db:
                row=json.loads(db.scalar(text("SELECT record FROM e3_evaluation_attempts WHERE request_key=:key"),dict(key=body["requestKey"])))
            auth=row["authorization"];gid=auth["grantId"]
            if reason=="revoke":
                current=self.good(self.client.post("/api/v2/agent/grants/"+gid+"/query",
                                     headers=self.headers,json=dict(path=self.path)))
                revoke=self.good(self.client.post("/api/v2/agent/grants/"+gid+"/revoke",
                                     headers=self.headers,json=dict(path=self.path,version=current["version"])))
                self.assertEqual(revoke["state"],"revoked")
            else:self.activation="different"
            worker.join(5);self.assertFalse(worker.is_alive());self.assertEqual(errors[0].status_code,409)
            self.assertEqual(self.inspect()["state"]["revision"],0)
        self.assertFalse(self.ledger());self.assertEqual(self.launches,2)

    def test_formal_knowledge_actual_shared_scope_and_no_raw_direct_note(self):
        note=str(uuid4())
        (self.root/"knowledge"/"shared.md").write_text(f"---\nnode_id: {note}\nsource: \"synthetic\"\n---\nPRIVATE-BACKGROUND-RAW-NOTE","utf8")
        with self.engine.begin() as db:
            db.exec_driver_sql("CREATE TABLE sky(id INTEGER PRIMARY KEY,data TEXT)")
            db.execute(text("INSERT INTO sky VALUES (1,:data)"),dict(data=json.dumps([
                dict(id="g1",name="A",kind="星系"),dict(id="g2",name="B",kind="星系"),
                dict(id="p1",name="Planet A",kind="天体",celestial="行星",parent="g1"),
                dict(id="p2",name="Planet B",kind="天体",celestial="行星",parent="g2")],ensure_ascii=False)))
            surface.persist(db,dict(id="plot-a",knowledgeId="a",sourceNoteId=note,noteRefs=[note],planetId="p1",name="Synthetic A"))
            other=str(uuid4())
            (self.root/"knowledge"/"other.md").write_text(f"---\nnode_id: {other}\nsource: \"synthetic\"\n---\nOther","utf8")
            surface.persist(db,dict(id="plot-b",knowledgeId="b",sourceNoteId=other,noteRefs=[other,note],planetId="p2",name="Synthetic B"))
            self.task["body_id"]="a"
            db.execute(text("UPDATE cognitive_tasks SET snapshot=:data WHERE id='task'"),dict(data=json.dumps(self.task,ensure_ascii=False)))
        actual=self.inspect()["scopeTarget"];self.assertEqual(set(actual["galaxyIds"]),{"g1","g2"})
        body=self.body("ask",0)
        self.assertEqual(self.turn({**body,"cli":dict(body["cli"],galaxyIds=["g1"])}).status_code,409)
        self.assertEqual(self.launches,0)
        # Direct legacy note target is not a grant to send its raw content.
        with self.engine.begin() as db:
            self.task["body_id"]=note
            db.execute(text("UPDATE cognitive_tasks SET snapshot=:data WHERE id='task'"),dict(data=json.dumps(self.task,ensure_ascii=False)))
        actual=self.inspect()["scopeTarget"];self.assertEqual(actual["noteIds"],[note])
        self.assertEqual(self.turn({**body,"cli":dict(body["cli"],galaxyIds=actual["galaxyIds"])}).status_code,403)
        self.assertEqual(self.launches,0)
        with self.engine.begin() as db:
            self.task["body_id"]="a"
            db.execute(text("UPDATE cognitive_tasks SET snapshot=:data WHERE id='task'"),dict(data=json.dumps(self.task,ensure_ascii=False)))
        result=self.good(self.turn({**body,"cli":dict(body["cli"],galaxyIds=["g1","g2"])}))
        scope=guide_scopes.SCOPES[result["authorization"]["scopeId"]]
        self.assertEqual(scope["noteIds"],[]);self.assertEqual(set(scope["galaxyIds"]),{"g1","g2"})


if __name__=="__main__":unittest.main()
