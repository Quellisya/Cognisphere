"""Actual project API and existing scoped native E3 loopback score."""
from uuid import uuid4
import json,unittest,threading
from http.server import BaseHTTPRequestHandler
import evaluation_provider
from fastapi import Header,HTTPException
from sqlalchemy import text
from qa.e3_evaluation_unit import E3Verification
import e4_projects as e4
import e3_evaluation as e3
import guide_scopes,library_api,surface_layout as surface

class Project(unittest.TestCase):
    def setUp(self):
        self.f=E3Verification("test_actual_native_pass_replay_and_single_history_credit");self.f.setUp()
        f=self.f
        def authorize(origin:str=Header(),x_session:str=Header()):
            if origin!="http://127.0.0.1:19293" or x_session!="unit":raise HTTPException(403)
        self.service=e4.Service(f.home,f.service.active_workspace,f.service.database,lambda:f.activation)
        f.client.app.include_router(self.service.routes(authorize))
        self.base="/api/v2/learning/projects"
        self.note=str(uuid4())
        (f.root/"knowledge"/"known.md").write_text(f'---\nnode_id: {self.note}\nsource: "synthetic"\n---\nPRIVATE-ORIGINAL-NOTE',"utf8")
        with f.engine.begin() as db:
            db.exec_driver_sql("CREATE TABLE sky(id INTEGER PRIMARY KEY,data TEXT)")
            db.execute(text("INSERT INTO sky VALUES (1,:d)"),dict(d=json.dumps([
                dict(id="g1",name="A",kind="星系"),dict(id="p1",name="Planet",kind="天体",celestial="行星",parent="g1")
            ],ensure_ascii=False)))
            surface.persist(db,dict(id="plot",knowledgeId="known",sourceNoteId=self.note,noteRefs=[self.note],planetId="p1",name="Known knowledge"))
            old=f.scope
            f.scope=guide_scopes.create(guide_scopes.ScopeRequest(path=f.path,label="project synthetic",galaxyIds=["g1"],
                noteIds=[],maxCalls=15,maxInputChars=160000),f.identity,f.profile,library_api.context(f.home,f.root,db))["id"]
        guide_scopes.SCOPES.pop(old,None);f.grant=f.new_grant()
        created=self.good(f.client.post(self.base,headers=f.headers,json=dict(path=f.path,requestKey=str(uuid4()),title="Outcome project")))
        self.p=created["project"];self.pid=self.p["id"]
    def tearDown(self):self.f.tearDown()
    def good(self,r):
        self.assertEqual(r.status_code,200,r.text);return r.json()
    def post(self,suffix,**fields):
        f=self.f;data=dict(path=f.path,revision=self.p["revision"],requestKey=str(uuid4()),expectedProfileInstanceId=f.instance,**fields)
        if suffix.endswith("-preview") or suffix.endswith("/preview"):data.pop("requestKey")
        return f.client.post(self.base+"/"+self.pid+suffix,headers=f.headers,json=data)
    def mutate(self,suffix,**fields):
        response=self.good(self.post(suffix,**fields));self.p=response["project"];return response["result"]
    def refresh(self):
        f=self.f;self.p=self.good(f.client.get(self.base+"/"+self.pid,headers=f.headers,params={"path":f.path}))["project"];return self.p
    def artifact(self,body):
        return self.mutate("/artifacts",artifact=dict(kind="text",title="Selected evidence",text=body))["artifactVersionId"]
    def version(self,ids,kind="outcome",classification="new",**extra):
        return self.mutate("/versions",label="Project version",purpose=kind,classification=classification,team=False,
            personalContribution=extra.pop("personalContribution",""),deltaDescription=extra.pop("deltaDescription",""),artifactVersionIds=ids,**extra)["versionId"]
    def claim(self,v,a,text):
        return self.mutate("/claims",versionId=v,claim=dict(conclusionKey="specific",conditions="condition X",statement="Same conclusion",
            artifactVersionId=a,locator=dict(part="text",offset=0,length=len(text)),method="original",originClaimIds=[],stance="support"))["claimId"]
    def draft(self,v,claims,**kw):
        i=dict(knowledgeId="known",kind="understanding",criterion=dict(dimension="理解",standard="Explain actual concept"),
               classification="new",conclusionKey="specific",conditions="condition X",claimIds=claims)
        i.update(kw)
        return self.good(self.post("/items/preview",versionId=v,items=[i]))
    def confirm(self,p):
        self.mutate("/items/confirm",previewToken=p["previewToken"],selectedIds=[i["selectionId"] for i in p["items"]])
        return self.p["items"][-1]
    def evaluate(self,i,action,rev,**kw):
        f=self.f;data=f.payload(action,rev,**kw)
        return f.client.post("/api/v2/learning/evaluation/tasks/"+i["taskId"]+"/turn",headers=f.headers,json=data)
    def withdraw(self,vid,status):
        p=self.good(self.post("/artifacts/"+vid+"/withdraw-preview",withdrawn=status))
        return self.mutate("/artifacts/"+vid+"/withdraw",withdrawn=status,previewToken=p["previewToken"])
    def test_project_real_native_selective_evidence_credit_and_withdraw(self):
        a=self.artifact("SELECTED A"+"PRIVATE-OUTSIDE");b=self.artifact("SELECTED B"+"PRIVATE-OTHER")
        v=self.version([a,b]);ca=self.claim(v,a,"SELECTED A");cb=self.claim(v,b,"SELECTED B")
        i=self.confirm(self.draft(v,[ca,cb]))
        self.assertEqual(i["verification"]["status"],"pending")
        with self.f.engine.connect() as db:self.assertTrue(e3.managed(db,i["taskId"]))
        self.good(self.evaluate(i,"ask",0,includeArtifact=True))
        grade=self.good(self.evaluate(i,"answer",1,answer="Actual independent answer",includeArtifact=True))
        actual=self.refresh()["items"][0]["verification"]
        self.assertEqual(actual["status"],"verified");self.assertTrue(actual["formalEligible"])
        self.assertEqual(actual["receiptId"],grade["receiptId"]);self.assertEqual(len(self.f.ledger()),1)
        for body,_ in self.f.calls:
            wire=json.dumps(body)
            self.assertIn("SELECTED A",wire);self.assertIn("SELECTED B",wire)
            self.assertNotIn("PRIVATE-OUTSIDE",wire);self.assertNotIn("PRIVATE-OTHER",wire);self.assertNotIn("PRIVATE-ORIGINAL-NOTE",wire)
        self.withdraw(a,True);self.assertEqual(self.p["items"][0]["verification"]["status"],"verified")
        self.withdraw(b,True);self.assertEqual(self.p["items"][0]["verification"]["status"],"needs-evidence")
        self.withdraw(b,False);restored=self.p["items"][0]["verification"]
        self.assertEqual(restored["status"],"verified");self.assertEqual(restored["receiptId"],grade["receiptId"])
        self.assertEqual(len(self.f.ledger()),1)
    def test_real_receipt_used_only_a_does_not_inherit_unused_b(self):
        f=self.f
        class Subset(BaseHTTPRequestHandler):
            def log_message(self,*_):pass
            def do_POST(self):
                body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                data=json.loads(body["messages"][-1]["content"])
                result={k:data[k] for k in ("requestBinding","attemptId","taskId","criterionIndex","expectedRevision","kind")}
                used=[]
                for e in data["evidence"]:
                    ref=dict(e["ref"])
                    if ref["kind"]=="artifact":
                        ref.update(offset=e["text"].index("SELECTED A"),length=len("SELECTED A"))
                    used.append(ref)
                result["usedEvidence"]=used
                if data["kind"]=="question":result["question"]="One scoped independent question"
                else:result.update(score=3,reason="Structured selective evidence",confidence="high",criticalError=False,sufficient=True)
                msg=dict(content=None,tool_calls=[dict(type="function",id="e4-selective",function=dict(
                    name=evaluation_provider.TOOL,arguments=json.dumps(result)))])
                raw=json.dumps(dict(choices=[dict(message=msg)],usage=dict(completion_tokens=22))).encode()
                self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
        f.http.RequestHandlerClass=Subset
        a=self.artifact("SELECTED A"+"PRIVATE-OUTSIDE");b=self.artifact("SELECTED B"+"PRIVATE-OTHER")
        v=self.version([a,b]);ca=self.claim(v,a,"SELECTED A");cb=self.claim(v,b,"SELECTED B")
        i=self.confirm(self.draft(v,[ca,cb]))
        self.good(self.evaluate(i,"ask",0,includeArtifact=True));self.good(self.evaluate(i,"answer",1,answer="actual independent answer",includeArtifact=True))
        self.assertEqual(self.refresh()["items"][0]["verification"]["status"],"verified")
        self.withdraw(a,True);actual=self.p["items"][0]["verification"]
        self.assertEqual(actual["status"],"needs-evidence")
        self.assertEqual(len(actual["currentEvidenceRoots"]),1)
        self.assertEqual(len(self.f.ledger()),1)
    def test_source_revocation_during_native_response_has_no_new_grade(self):
        a=self.artifact("Original current source");v=self.version([a]);ca=self.claim(v,a,"Original current source")
        i=self.confirm(self.draft(v,[ca]));self.good(self.evaluate(i,"ask",0,includeArtifact=True))
        self.f.mode="slow";self.f.arrived.clear();responses=[]
        worker=threading.Thread(target=lambda:responses.append(self.evaluate(i,"answer",1,answer="Actual answer",includeArtifact=True)))
        worker.start()
        try:
            self.assertTrue(self.f.arrived.wait(4))
            self.withdraw(a,True)
        finally:self.f.release.set()
        worker.join(6);self.assertFalse(worker.is_alive())
        self.assertIn(responses[0].status_code,(403,409))
        self.assertEqual(self.refresh()["items"][0]["verification"]["historyCount"],0)
        self.assertFalse(self.f.ledger())

    def test_material_and_unbound_historical_candidate(self):
        a=self.artifact("Historical selected portion")
        material=self.version([a],kind="material",classification="historical")
        self.assertEqual(self.post("/claims",versionId=material,claim=dict(conclusionKey="specific",conditions="condition X",statement="Same conclusion",
            artifactVersionId=a,locator=dict(part="text",offset=0,length=10),method="original")).status_code,409)
        v=self.version([a],classification="historical")
        ca=self.claim(v,a,"Historical selected portion")
        i=self.confirm(self.draft(v,[ca],knowledgeId=None,candidateTitle="Candidate knowledge",planetId="p1",classification="historical"))
        self.good(self.evaluate(i,"ask",0,includeArtifact=True));self.good(self.evaluate(i,"answer",1,answer="Actual historical answer",includeArtifact=True))
        x=self.refresh()["items"][-1]["verification"];self.assertEqual(x["status"],"verified");self.assertFalse(x["formalEligible"]);self.assertFalse(self.f.ledger())
        self.assertEqual(self.post("/items/"+i["id"]+"/attach-preview",knowledgeId="known").status_code,409)
        note=str(uuid4());(self.f.root/"knowledge"/"candidate.md").write_text(f'---\nnode_id: {note}\nsource: "synthetic"\n---\nCandidate knowledge',"utf8")
        with self.f.engine.begin() as db:
            surface.persist(db,dict(id="plot-c",knowledgeId="candidate",sourceNoteId=note,noteRefs=[note],planetId="p1",name="Candidate knowledge"))
        preview=self.good(self.post("/items/"+i["id"]+"/attach-preview",knowledgeId="candidate"))
        attached=self.mutate("/items/"+i["id"]+"/attach-confirm",previewToken=preview["previewToken"])
        self.assertTrue(attached["inherited"]);x=self.p["items"][-1]["verification"]
        self.assertTrue(x["formalEligible"]);self.assertFalse(self.f.ledger())
    def test_personal_work_requires_actual_artifact_and_note_not_project_proof(self):
        a=self.artifact("Personal implementation");v=self.version([a],personalContribution="I implemented mechanism A")
        c=self.claim(v,a,"Personal implementation")
        i=self.confirm(self.draft(v,[c],kind="practice",practiceMode="personal-work",criterion=dict(dimension="应用",standard="Implement mechanism")))
        self.good(self.evaluate(i,"ask",0))
        self.assertEqual(self.evaluate(i,"answer",1,answer="I explained it").status_code,403)
        self.assertFalse(self.f.ledger())
        self.good(self.evaluate(i,"answer",1,answer="Independent implementation result",includeArtifact=True))
        self.assertEqual(self.refresh()["items"][-1]["verification"]["status"],"verified")

if __name__=="__main__":unittest.main()
