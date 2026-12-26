"""E5 real native accepted score + versioned rule and stages, no fake grades."""
import json,unittest
from uuid import uuid4
from fastapi import Header,HTTPException
from sqlalchemy import text
import qa.e3_evaluation_unit as fixture
import e5_progress as e5
import guide_scopes,library_api,surface_layout as surface

class Progress(unittest.TestCase):
    def setUp(self):
        self.f=fixture.E3Verification("test_actual_native_pass_replay_and_single_history_credit");self.f.setUp();f=self.f
        def auth(origin:str=Header(),x_session:str=Header()):
            if origin!="http://127.0.0.1:19293" or x_session!="unit":raise HTTPException(403)
        self.service=e5.Service(f.home,f.service.active_workspace,f.service.database,lambda:f.activation)
        f.client.app.include_router(self.service.routes(auth))
        self.base="/api/v2/learning/mastery"
        self.ids=["ka","kb","kc"];self.tids=["task","tb","tc"];self.criteria={}
        with f.engine.begin() as db:
            db.exec_driver_sql("CREATE TABLE sky(id INTEGER PRIMARY KEY,data TEXT)")
            db.execute(text("INSERT INTO sky VALUES (1,:d)"),dict(d=json.dumps([
                dict(id="g1",name="Galaxy",kind="星系"),dict(id="p1",name="Planet",kind="天体",celestial="行星",parent="g1")
            ],ensure_ascii=False)))
            for i,(kid,tid) in enumerate(zip(self.ids,self.tids)):
                note=str(uuid4());(f.root/"knowledge"/(kid+".md")).write_text(f'---\nnode_id: {note}\nsource: "synthetic"\n---\n{kid}',"utf8")
                surface.persist(db,dict(id="plot-"+kid,knowledgeId=kid,sourceNoteId=note,noteRefs=[note],planetId="p1",name=kid))
                ds=list(e5.DEFAULT) if kid=="kb" else ["理解"]
                criteria=[dict(dimension=d,standard=f"Actual criterion {kid} {d}") for d in ds];self.criteria[tid]=criteria
                task=dict(f.task,body_id=kid,scope=kid,criteria=criteria,evidence="Synthetic only "+kid,output="Distinct outcome "+kid)
                if tid=="task":db.execute(text("UPDATE cognitive_tasks SET snapshot=:d WHERE id=:id"),dict(id=tid,d=json.dumps(task,ensure_ascii=False)))
                else:db.execute(text("INSERT INTO cognitive_tasks VALUES (:id,:d)"),dict(id=tid,d=json.dumps(task,ensure_ascii=False)))
            old=f.scope;f.scope=guide_scopes.create(guide_scopes.ScopeRequest(path=f.path,label="E5 actual scoped fixture",galaxyIds=["g1"],
                noteIds=[],maxCalls=35,maxInputChars=500000),f.identity,f.profile,library_api.context(f.home,f.root,db))["id"]
        guide_scopes.SCOPES.pop(old,None)
        f.grant=f.new_grant(maxCalls=30,maxInputChars=500000,maxOutputTokens=110000)
    def tearDown(self):self.f.tearDown()
    def good(self,r):self.assertEqual(r.status_code,200,r.text);return r.json()
    def get(self,scope="universe"):
        return self.good(self.f.client.get(self.base,headers=self.f.headers,params=dict(path=self.f.path,scopeId=scope)))
    def post(self,url,**fields):
        return self.f.client.post(self.base+url,headers=self.f.headers,json=dict(path=self.f.path,**fields))
    def turn(self,tid,action,rev,**kw):
        return self.good(self.f.client.post("/api/v2/learning/evaluation/tasks/"+tid+"/turn",headers=self.f.headers,json=self.f.payload(action,rev,**kw)))
    def assess(self,tid):
        rev=0
        for _ in self.criteria[tid]:
            ask=self.turn(tid,"ask",rev);rev=ask["state"]["revision"]
            index=ask["state"]["current"]["index"];dim=self.criteria[tid][index]["dimension"]
            self.f.score=3 if tid=="task" or (tid=="tb" and dim in ("识别","理解","应用")) else 4
            grade=self.turn(tid,"answer",rev,answer="Actual independently assessed answer "+dim);rev=grade["state"]["revision"]
        return rev
    def rules(self,previous,thresholds=None):
        rows=previous["knowledgeRows"]
        rules=[dict(knowledgeId=r["knowledgeId"],criteria=[dict(criterionId=c["criterionId"],weight=c["weight"],reason="Explicit fixture legacy proposal approved") for c in r["availableCriteria"]]) for r in rows]
        weights=[dict(knowledgeId=r["knowledgeId"],weight=2 if r["knowledgeId"]=="kb" else 1,reason="Actual fixture importance") for r in rows]
        body=dict(revision=previous["ruleRevision"],knowledgeRules=rules,memberWeights=weights)
        if thresholds is not None:body["stageThresholds"]=thresholds
        p=self.good(self.post("/rules/preview",**body))
        return self.good(self.post("/rules/confirm",revision=previous["ruleRevision"],previewToken=p["previewToken"],requestKey=str(uuid4())))
    def test_real_scores_weighted_and_approved_stages_correction(self):
        for tid in self.tids:self.assess(tid)
        unapproved=self.get()
        self.assertIsNone(unapproved["mastery"]["value"]);self.assertEqual(unapproved["coverage"]["verified"],0)
        self.assertEqual([r["stage"] for r in unapproved["knowledgeRows"]],[1,1,1]);self.assertEqual(unapproved["stageEvents"],[])
        approved=self.rules(unapproved,thresholds=[dict(stage=2,minimumMastery=60,reason="Approved fixture"),dict(stage=3,minimumMastery=85,reason="Approved fixture"),dict(stage=4,minimumMastery=100,reason="Approved fixture")])
        rows={r["knowledgeId"]:r for r in approved["knowledgeRows"]}
        self.assertEqual([rows[k]["value"] for k in self.ids],[75,85,100]);self.assertEqual([rows[k]["stage"] for k in self.ids],[2,3,4])
        self.assertEqual(approved["mastery"]["value"],86.25);self.assertEqual(approved["mastery"]["exact"],dict(numerator=345,denominator=4))
        self.assertEqual(approved["coverage"]["verified"],3)
        self.assertEqual(len(approved["stageEvents"]),3)
        self.assertEqual({e["toStage"] for e in approved["stageEvents"]},{2,3,4})
        again=self.get();self.assertEqual(again["stageEvents"],approved["stageEvents"])
        self.f.score=0
        self.turn("task","appeal",2,target=0,answer="Actual supplemental material",objection="Original scoring mistaken")
        after=self.get();a=next(r for r in after["knowledgeRows"] if r["knowledgeId"]=="ka")
        self.assertEqual(a["value"],0);self.assertEqual(a["stage"],0);self.assertEqual(a["historicalStage"],2)
        self.assertEqual(after["stageEvents"][0]["source"],"assessment-corrected");self.assertEqual(after["stageEvents"][0]["toStage"],0)
        self.assertEqual(a["historicalScore"],75)
        # Existing surface plot overlay is the same true state, no model call.
        with self.f.engine.connect() as db:
            view=surface.view(db,surface.load_context(db,self.f.root,"p1"),self.f.home)
        p=next(r for r in view["plots"] if r["knowledgeId"]=="ka")
        self.assertEqual(p["stage"],0);self.assertEqual(p["historicalStage"],2)
    def stage(self,action,rev,members=None,**kw):
        body=dict(scopeId="p1",revision=rev,action=action,members=members or [],**kw)
        p=self.good(self.post("/stages/preview",**body))
        return self.good(self.post("/stages/confirm",scopeId="p1",revision=rev,previewToken=p["previewToken"],requestKey=str(uuid4())))
    def test_confirmed_stage_intersection_and_new_stage_no_rebase(self):
        formal=[dict(kind="formal",knowledgeId=k) for k in self.ids]
        manuals=[dict(kind="manual",title="Future "+str(i),planetId="p1") for i in range(2)]
        p=self.good(self.post("/stages/preview",scopeId="p1",revision=0,action="new-stage",title="Stage",members=formal+manuals))
        self.assertEqual(p["after"]["percent"],60)
        self.assertIsNone(self.get("p1")["exploration"]["current"])
        confirmed=self.good(self.post("/stages/confirm",scopeId="p1",revision=0,previewToken=p["previewToken"],requestKey=str(uuid4())))
        old=confirmed["exploration"]["currentStageId"]
        first=confirmed["exploration"]["current"];self.assertEqual(first["percent"],60)
        extra=[dict(kind="manual",title="Later "+str(i),planetId="p1") for i in range(2)]
        other=self.stage("new-stage",1,extra,title="Other stage");self.assertEqual(other["exploration"]["currentStageId"],old)
        self.assertEqual(other["exploration"]["current"]["percent"],60)
        self.assertEqual(len(other["exploration"]["stages"]),2)
        appended=self.stage("add-current",2,extra,stageId=old)
        self.assertEqual(appended["exploration"]["current"]["collectedCount"],3)
        self.assertEqual(appended["exploration"]["current"]["plannedCount"],7)
        self.assertEqual(appended["exploration"]["current"]["exact"],dict(numerator=300,denominator=7))
        self.assertEqual(appended["exploration"]["stages"][0]["history"][-1]["before"]["percent"],60)

if __name__=="__main__":unittest.main()
