"""E3 actual loopback native examiner, task grants, PDF and history regressions."""
import base64
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import threading
import os
import subprocess
from contextlib import contextmanager
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import unittest
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI,Header,HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine,text
from sqlalchemy.pool import NullPool
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject,NameObject,DecodedStreamObject

import e3_exam_service as e3
import e1_evidence
import evaluation_provider
import guide_api,guide_scopes,library_api,s10_grants
from cli_evaluation_transport import StructuredCli
from cli_runner import CodexCliRunner


def pdf():
    writer=PdfWriter()
    page=writer.add_blank_page(width=300,height=200)
    font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),
        NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
    page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):font})})
    stream=DecodedStreamObject();stream.set_data(b"BT /F1 12 Tf 20 150 Td (Independent synthetic PDF answer) Tj ET")
    page[NameObject("/Contents")]=writer._add_object(stream)
    data=BytesIO();writer.write(data);return base64.b64encode(data.getvalue()).decode()


class ExamTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='e3-native-exam-')
        self.home=Path(self.tmp.name)/"state";self.root=Path(self.tmp.name)/"workspace"
        (self.root/"knowledge").mkdir(parents=True);(self.root/"database").mkdir()
        self.path=str(self.root);self.workspace=str(uuid4());self.instance=str(uuid4())
        (self.root/"universe.json").write_text(json.dumps(dict(id=self.workspace,profileInstanceId=self.instance)),"utf8")
        self.engine=create_engine("sqlite:///"+str(self.root/"database"/"exam.db"),poolclass=NullPool)
        with self.engine.begin() as db:
            db.exec_driver_sql("CREATE TABLE cognitive_tasks(id TEXT PRIMARY KEY,snapshot TEXT NOT NULL)")
            db.exec_driver_sql("CREATE TABLE workspaces(id TEXT PRIMARY KEY)")
            db.execute(text("INSERT INTO workspaces VALUES (:id)"),dict(id=self.workspace))
            db.exec_driver_sql("CREATE TABLE long_goals(id TEXT PRIMARY KEY,snapshot TEXT NOT NULL)")
        self.responses=[];self.mode="valid";self.arrived=threading.Event();self.release=threading.Event();owner=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*_):pass
            def do_POST(self):
                payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                body=json.loads(payload["messages"][-1]["content"]);owner.responses.append(body)
                if owner.mode=='slow':owner.arrived.set();owner.release.wait(4)
                reply={k:body[k] for k in ("examId","revision","kind","requestBinding")}
                if body["kind"]=="paper":
                    settings=body["sources"]["settings"]
                    n=settings["count"]
                    if settings["kind"]=="单选":
                        reply.update(questions=[f"Question {i} A.1 B.2 C.3 D.4" for i in range(n)],
                                     keys=["A"]*n,modules=["fixture"]*n,objectives=[])
                    else:reply.update(questions=[f"Explain $x_{i}$" for i in range(n)],keys=[],modules=["fixture"]*n,objectives=[])
                else:
                    reply["grades"]=[dict(index=x["index"],evidenceDigest=x["evidenceDigest"],
                        score=(6 if body["kind"]=="appeal" else 8 if x["answer"] or x["pdfText"] else 0),
                        basis="Actual submitted evidence",cause="Missing step",advice="Try independent verification",
                        confidence="high",sufficient=True,criticalError=False) for x in body["sources"]]
                if owner.mode=="wrong":reply["requestBinding"]="0"*64
                if owner.mode=="bad-grade" and body["kind"]!="paper":reply["grades"][0]["score"]=100
                if owner.mode=="plain":msg={"content":json.dumps(reply)}
                else:msg={"content":None,"tool_calls":[{"id":"actual","type":"function",
                    "function":{"name":evaluation_provider.TOOL,"arguments":json.dumps(reply)}}]}
                raw=json.dumps({"choices":[{"message":msg}],"usage":{"completion_tokens":30}}).encode()
                try:self.send_response(200);self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
                except OSError:pass
        self.http=ThreadingHTTPServer(("127.0.0.1",0),Handler);self.http.daemon_threads=True
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start()
        self.identity=guide_api.profile_id(self.root)
        self.profile={**guide_api.default_profile(),"mode":"local","localModel":"e3-mock-native",
            "endpoint":f"http://127.0.0.1:{self.http.server_port}/v1","nativeTools":"supported","revision":1}
        guide_api.save_profile(self.home,self.identity,self.profile)
        def active(path):
            if path!=self.path:raise HTTPException(409)
            return self.root
        def auth(x_session:str=Header(),origin:str|None=Header(None)):
            if x_session!="unit" or origin not in (None,"http://testserver"):raise HTTPException(403)
        self.grants=s10_grants.Service(self.home,active,lambda _:self.engine,lambda:"first")
        self.service=e3.Service(self.home,active,lambda _:self.engine,self.grants)
        app=FastAPI();app.include_router(self.grants.routes(auth));app.include_router(self.service.routes(auth))
        self.client=TestClient(app);self.headers={"X-Session":"unit"}
        with self.engine.begin() as db:
            ctx=library_api.context(self.home,self.root,db)
            self.scope=guide_scopes.create(guide_scopes.ScopeRequest(path=self.path,label="synthetic exam",
                galaxyIds=[],noteIds=[],maxCalls=40,maxInputChars=500000),self.identity,self.profile,ctx)["id"]
        self.grant=self.post("/api/v2/agent/grants",path=self.path,scopeId=self.scope,purpose="task",
            maxCalls=16,maxInputChars=480000,maxOutputTokens=64000,maxFeeCents=0,ttlSeconds=200,
            allowPaid=False,capabilities=["learning-eval"])

    def tearDown(self):
        self.release.set();self.http.shutdown();self.http.server_close();self.thread.join(1);self.client.close();self.engine.dispose()
        guide_scopes.SCOPES.pop(self.scope,None);self.tmp.cleanup()

    def post(self,url,expected=200,**data):
        r=self.client.post(url,json=data,headers=self.headers)
        self.assertEqual(r.status_code,expected,r.text);return r.json()

    def auth_data(self):
        grant=self.post(f"/api/v2/agent/grants/{self.grant['id']}/query",path=self.path)
        return dict(path=self.path,scopeId=self.scope,grantId=grant["id"],grantVersion=grant["version"],requestKey=uuid4().hex)

    def generate(self,kind="单选",n=2,points=10):
        data=self.auth_data()|dict(mode="模拟卷",scope="synthetic",kind=kind,
                                    difficulty="中等",minutes=30,points=points,count=n,materials=[],goal="")
        paper=self.post("/api/v2/exams/generate",**data)
        self.assertNotIn("keys",paper);return paper["id"]

    def update(self,uid,exam,answers,submit):
        data=dict(path=self.path,revision=exam["revision"],answers=answers,
                  marked=[False]*len(answers),submit=submit,requestKey=uuid4().hex)
        route=f"/api/v2/exams/{uid}"
        response=self.client.put(route,json=data,headers=self.headers)
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.client.put(route,json=data,headers=self.headers).json(),response.json())
        return response.json()

    def read(self,uid):return self.client.get(f"/api/v2/exams/{uid}",params={"path":self.path},headers=self.headers).json()

    def test_objective_recoverable_exact_and_expired_get_readonly(self):
        uid=self.generate()
        exam=self.post(f"/api/v2/exams/{uid}/start",path=self.path)
        self.assertFalse(exam["submitted"]);self.assertNotIn("grades",exam)
        draft=self.update(uid,exam,["A","C"],False)
        self.assertEqual(self.read(uid)["answers"],["A","C"])
        with self.engine.begin() as db:
            db.execute(text("UPDATE exams SET deadline=1 WHERE id=:id"),dict(id=uid))
        expired=self.read(uid);self.assertTrue(expired["expired"]);self.assertFalse(expired["submitted"])
        with self.engine.begin() as db:
            row=db.execute(text("SELECT submitted,revision FROM exams WHERE id=:id"),dict(id=uid)).first()
            self.assertEqual(tuple(row),(0,draft["revision"]))
        finished=self.update(uid,draft,["B","A"],True)
        self.assertTrue(finished["submitted"]);self.assertEqual(finished["answers"],["A","C"])
        self.assertEqual([g["score"] for g in finished["grades"]],[10,0])
        before=len(self.responses)
        self.post(f"/api/v2/exams/{uid}/assess",expected=409,revision=finished["revision"],index=0,**self.auth_data())
        self.assertEqual(len(self.responses),before)

    def test_pdf_native_grade_and_versioned_human_appeal_no_silent_plan(self):
        uid=self.generate("简答")
        exam=self.post(f"/api/v2/exams/{uid}/start",path=self.path)
        attached=self.post(f"/api/v2/exams/{uid}/pdf",path=self.path,revision=exam["revision"],index=1,filename="answer.pdf",data=pdf())
        self.assertEqual(attached["pdfAnswers"][0]["status"],"extracted")
        finished=self.update(uid,attached,["Code and formula: $x$",""],True)
        self.mode="wrong"
        self.post(f"/api/v2/exams/{uid}/assess",expected=502,revision=finished["revision"],**self.auth_data())
        self.assertNotIn("grades",self.read(uid));self.mode="valid"
        result=self.post(f"/api/v2/exams/{uid}/assess",revision=finished["revision"],**self.auth_data())
        self.assertEqual([g["score"] for g in result["grades"]],[8,8])
        self.assertIn("Independent synthetic PDF answer",str(self.responses[-1]))
        with self.engine.begin() as db:
            ctx=library_api.context(self.home,self.root,db)
            self.assertEqual(e1_evidence._Evidence(db,ctx).exam(uid)[0]["score"],16)
            goals_before=db.scalar(text("SELECT count(*) FROM long_goals"))
        preview=self.post(f"/api/v2/exams/{uid}/appeal/preview",revision=result["revision"],index=0,objection="Recheck missing step.",**self.auth_data())
        self.assertEqual(preview["proposed"]["score"],6)
        self.assertEqual(self.read(uid)["grades"][0]["score"],8)
        corrected=self.post(f"/api/v2/exams/{uid}/appeal/confirm",path=self.path,previewId=preview["previewId"],revision=result["revision"])
        self.assertEqual([v["score"] for v in corrected["gradeVersions"][0]],[8,6])
        self.assertEqual(corrected["grades"][1]["score"],8)
        diagnosed=self.post(f"/api/v2/exams/{uid}/diagnosis",path=self.path,revision=corrected["revision"],causes=["method","calculation"],confirm=True)
        self.assertIn("diagnosisAction",diagnosed);self.assertNotIn("planned",diagnosed)
        with self.engine.begin() as db:
            ctx=library_api.context(self.home,self.root,db)
            self.assertEqual(e1_evidence._Evidence(db,ctx).exam(uid)[0]["score"],14)
            self.assertEqual(db.scalar(text("SELECT count(*) FROM long_goals")),goals_before)
            self.assertFalse(db.dialect.has_table(db,"echo_history"))
            # Altering locally stored PDF bytes defeats the evidence digest.
            db.execute(text("UPDATE e3_exam_pdf SET body=:b WHERE exam_id=:id"),dict(b=b"forged",id=uid))
            self.assertIsNone(e1_evidence._Evidence(db,ctx).exam(uid))


    def test_unreadable_pdf_and_invalid_native_leave_pending(self):
        uid=self.generate("简答")
        exam=self.post(f"/api/v2/exams/{uid}/start",path=self.path)
        writer=PdfWriter();writer.add_blank_page(width=200,height=200);stream=BytesIO();writer.write(stream)
        encoded=base64.b64encode(stream.getvalue()).decode()
        attached=self.post(f"/api/v2/exams/{uid}/pdf",path=self.path,revision=exam["revision"],index=1,filename="scan.pdf",data=encoded)
        self.assertEqual(attached["pdfAnswers"][0]["status"],"needs-text")
        finished=self.update(uid,attached,["textual answer",""],True)
        self.mode="plain"
        self.post(f"/api/v2/exams/{uid}/assess",expected=502,revision=finished["revision"],**self.auth_data())
        self.assertNotIn("grades",self.read(uid))
        self.mode="bad-grade"
        self.post(f"/api/v2/exams/{uid}/assess",expected=502,revision=finished["revision"],**self.auth_data())
        self.assertNotIn("grades",self.read(uid))
        self.mode="valid"
        actual=self.post(f"/api/v2/exams/{uid}/assess",revision=finished["revision"],**self.auth_data())
        self.assertEqual(actual["grades"][0]["score"],8);self.assertIsNone(actual["grades"][1])
        self.assertEqual(len(self.responses[-1]["sources"]),1)
        with self.engine.begin() as db:
            self.assertIsNone(e1_evidence._Evidence(db,library_api.context(self.home,self.root,db)).exam(uid))

    def test_revocation_drops_actual_late_structured_grade(self):
        uid=self.generate("简答")
        exam=self.post(f"/api/v2/exams/{uid}/start",path=self.path)
        finished=self.update(uid,exam,["answer","answer two"],True)
        self.mode="slow";call=self.auth_data()|dict(revision=finished["revision"]);out=[]
        worker=threading.Thread(target=lambda:out.append(self.client.post(f"/api/v2/exams/{uid}/assess",headers=self.headers,json=call)))
        worker.start()
        self.assertTrue(self.arrived.wait(4))
        latest=self.post(f"/api/v2/agent/grants/{self.grant['id']}/query",path=self.path)
        self.post(f"/api/v2/agent/grants/{self.grant['id']}/revoke",path=self.path,version=latest["version"])
        self.release.set();worker.join(7)
        self.assertEqual(len(out),1);self.assertEqual(out[0].status_code,409,out[0].text)
        self.assertNotIn("grades",self.read(uid));self.assertEqual(self.read(uid)["revision"],finished["revision"])

    def test_material_without_authorization_is_not_sent(self):
        with self.engine.begin() as db:
            db.exec_driver_sql("CREATE TABLE resources(node TEXT,digest TEXT,source TEXT,body TEXT,original BLOB)")
            db.execute(text("INSERT INTO resources VALUES ('foreign-note','secret-digest','private','FORBIDDEN raw text',NULL)"))
        options=self.client.get("/api/v2/exams/options",params={"path":self.path},headers=self.headers).json()
        self.assertNotIn("secret-digest",options["materials"])
        data=self.auth_data()|dict(mode="模拟卷",scope="synthetic",kind="简答",difficulty="中等",minutes=30,points=10,count=1,materials=["secret-digest"],goal="")
        self.post("/api/v2/exams/generate",expected=403,**data)
        self.assertEqual(self.responses,[])

    def cli_enable(self):
        self.service.cli=StructuredCli({"codex":("unused",None,["fixture-model"])})
        self.cli_mode="valid";self.cli_launches=0;self.cli_started=threading.Event();self.cli_scopes=[]
        def prepare(provider,model):
            self.assertEqual((provider,model),("codex","fixture-model"))
            @contextmanager
            def launch(argv,cwd,env):
                self.cli_launches+=1;self.cli_started.set()
                if os.name=="nt":env["SYSTEMROOT"]=os.environ["SYSTEMROOT"]
                env["EXAM_FIXTURE_MODE"]=self.cli_mode
                with subprocess.Popen([sys.executable,"-I",str(Path(__file__).with_name("e3_exam_cli_child.py")),*argv[1:]],cwd=cwd,env=env,
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
                    try:yield proc
                    finally:
                        if proc.poll() is None:proc.kill()
            return CodexCliRunner("fixture",isolation=launch),"fixture-version"
        patched=patch.object(self.service.cli,"prepare",side_effect=prepare);patched.start();self.addCleanup(patched.stop)
        self.addCleanup(lambda:[guide_scopes.SCOPES.pop(s,None) for s in self.cli_scopes])

    def cli_auth(self,uid,revision,index=None,phase="grade",objection=""):
        requested=dict(path=self.path,expectedProfileInstanceId=self.instance,provider="codex",model="fixture-model",phase=phase,
            examId=uid,revision=revision,index=index,objection=objection,requestKey=uuid4().hex,galaxyIds=[],noteIds=[],
            allowPaid=True,allowSubscriptionQuota=True,maxInputChars=50000,maxOutputTokens=2000,ttlSeconds=90)
        out=self.post("/api/v2/exams/cli/authorize",**requested)
        self.cli_scopes.append(out["scopeId"]);self.assertTrue(out["feeUnknown"])
        return {k:out[k] for k in ("scopeId","grantId","grantVersion","requestKey")}|dict(path=self.path,expectedProfileInstanceId=self.instance,revision=revision,index=index)

    def test_actual_cli_grade_appeal_and_native_separation(self):
        uid=self.generate("简答",n=2,points=15);exam=self.post(f"/api/v2/exams/{uid}/start",path=self.path)
        finished=self.update(uid,exam,["actual answer one","actual answer two"],True)
        self.cli_enable(); native_calls=len(self.responses)
        options=self.client.get("/api/v2/exams/options",params={"path":self.path},headers=self.headers).json()
        self.assertEqual(options["cliProviders"][0],dict(provider="codex",models=["fixture-model"],canStart=True,status="probe_passed",version="fixture-version",actualMcp=None))
        self.assertFalse(options["cliProviders"][1]["canStart"])
        # No native endpoint or key is required for the CLI-scoped action.
        guide_api.save_profile(self.home,self.identity,guide_api.default_profile())
        data=self.cli_auth(uid,finished["revision"])
        self.post(f"/api/v2/exams/{uid}/assess",expected=409,**(data|dict(index=0)))
        self.assertEqual(self.cli_launches,0)
        result=self.post(f"/api/v2/exams/{uid}/assess",**data)
        self.assertEqual([g["score"] for g in result["grades"]],[11,11])
        receipt=result["gradeVersions"][0][0]["receipt"]
        self.assertEqual(receipt["provider"],dict(mode="cli",provider="codex",model="fixture-model",version="fixture-version"))
        self.assertEqual(receipt["outputTokens"],17);self.assertIsNone(receipt["feeCents"])
        self.assertEqual(self.post(f"/api/v2/exams/{uid}/assess",**data),result);self.assertEqual(self.cli_launches,1)
        with self.engine.begin() as db:self.assertEqual(e1_evidence._Evidence(db,library_api.context(self.home,self.root,db)).exam(uid)[0]["score"],22)
        appeal=self.cli_auth(uid,result["revision"],0,"appeal","Please revisit the original rubric.")
        self.post(f"/api/v2/exams/{uid}/appeal/preview",expected=409,**(appeal|dict(objection="different")))
        self.assertEqual(self.cli_launches,1)
        preview=self.post(f"/api/v2/exams/{uid}/appeal/preview",**(appeal|dict(objection="Please revisit the original rubric.")))
        self.assertEqual(preview["proposed"]["score"],7);self.assertEqual(self.read(uid)["grades"][0]["score"],11)
        corrected=self.post(f"/api/v2/exams/{uid}/appeal/confirm",path=self.path,revision=result["revision"],previewId=preview["previewId"])
        self.assertEqual([v["score"] for v in corrected["gradeVersions"][0]],[11,7]);self.assertEqual(corrected["grades"][1]["score"],11)
        self.assertEqual(self.cli_launches,2);self.assertEqual(len(self.responses),native_calls)
        with self.engine.begin() as db:self.assertEqual(e1_evidence._Evidence(db,library_api.context(self.home,self.root,db)).exam(uid)[0]["score"],18)

    def test_actual_cli_wrong_score_and_revocation_never_commit(self):
        uid=self.generate("简答",n=1,points=15);exam=self.post(f"/api/v2/exams/{uid}/start",path=self.path)
        finished=self.update(uid,exam,["actual answer"],True);self.cli_enable()
        self.cli_mode="overflow-score";a=self.cli_auth(uid,finished["revision"])
        self.post(f"/api/v2/exams/{uid}/assess",expected=409,**a)
        self.assertNotIn("grades",self.read(uid));self.assertEqual(self.cli_launches,1)
        self.cli_mode="slow";self.cli_started.clear();a=self.cli_auth(uid,finished["revision"]);out=[]
        worker=threading.Thread(target=lambda:out.append(self.client.post(f"/api/v2/exams/{uid}/assess",headers=self.headers,json=a)))
        worker.start();self.assertTrue(self.cli_started.wait(3))
        grant=self.post(f"/api/v2/agent/grants/{a['grantId']}/query",path=self.path)
        self.post(f"/api/v2/agent/grants/{a['grantId']}/revoke",path=self.path,version=grant["version"])
        worker.join(5);self.assertFalse(worker.is_alive());self.assertEqual(out[0].status_code,409,out[0].text)
        self.assertNotIn("grades",self.read(uid));self.assertEqual(self.read(uid)["revision"],finished["revision"])

    def test_profile_instance_and_same_origin_read_guard(self):
        url="/api/v2/exams/options"
        self.assertEqual(self.client.get(url,params={"path":self.path}).status_code,422)
        self.assertEqual(self.client.get(url,params={"path":self.path},headers={**self.headers,"Origin":"https://not-local.example"}).status_code,403)
        options=self.client.get(url,params={"path":self.path},headers=self.headers).json()
        self.assertEqual(options["profileInstanceId"],self.instance)
        self.assertTrue(all(not row["canStart"] and row["status"]=="isolation_required" for row in options["cliProviders"]))
        uid=self.generate("单选")
        self.post(f"/api/v2/exams/{uid}/start",path=self.path,expectedProfileInstanceId="stale",expected=409)
        self.post(f"/api/v2/exams/{uid}/start",path=self.path,expectedProfileInstanceId=self.instance)
        manifest=self.root/"universe.json";manifest.write_text(json.dumps(dict(id=self.workspace)),"utf8")
        self.assertIsNone(self.client.get(url,params={"path":self.path},headers=self.headers).json()["profileInstanceId"])
        self.post(f"/api/v2/exams/{uid}/start",path=self.path,expectedProfileInstanceId=self.instance,expected=409)

if __name__=="__main__":unittest.main(verbosity=2)
