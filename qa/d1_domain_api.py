"""D1 real API run from blank isolated workspaces. No real model or user data.

The only model traffic is four actual loopback assessment requests on
synthetic criteria; lifecycle and read-only paths never call it. This is not
browser, GPU, final UI, or E-stage qualification.
"""
from contextlib import closing
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from uuid import uuid4
import argparse
import json
import sqlite3

from b1_workspace_api import body, capture, ok, save, select, service, status
from c3_approval_api import full

DOMAIN = "/api/v2/domain"
LIFE = "/api/v2/surface/lifecycle"
TYPES = ("temperate-coast", "rocky-highland", "wetland-archipelago", "arid-sandstone", "polar-ice", "volcanic-geothermal")


class SyntheticVerifier(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        assert self.path == "/v1/chat/completions" and not self.headers.get("Authorization")
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = data["messages"][-1]["content"]
        self.server.calls.append("ask" if "只返回 JSON {\"question\"" in prompt else "answer")
        result = (dict(question="解释合成实例并给出独立例证") if self.server.calls[-1] == "ask" else
                  dict(score=4, confidence="high", sufficient=True, critical_error=False, reason="隔离合成证据"))
        raw = json.dumps({"choices":[{"message":{"content":json.dumps(result)}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def main(output=None):
    with TemporaryDirectory(prefix="d1-domain-api-") as tmp, ThreadingHTTPServer(("127.0.0.1", 0), SyntheticVerifier) as model:
        root=Path(tmp).resolve()
        home, ws, foreign=root/"home", root/"synthetic-owned", root/"synthetic-other"
        query={"path":str(ws)}
        model.calls=[]
        worker=Thread(target=model.serve_forever,daemon=True)
        worker.start()
        events=[]
        def event(name, **fields):
            events.append(dict(name=name, **fields))
        def post(c, url, **fields):
            return c.post(url,json={**query, **fields})
        def get(c,url,**fields):
            return ok(c.get(url,params={**query, **fields}))
        def preview(c, **data):
            return ok(post(c,DOMAIN+"/preview",**data))
        def confirm(c, row):
            return post(c, DOMAIN+"/"+row["proposalId"]+"/confirm", version=row["version"], requestKey=str(uuid4()))
        def life(c, planet, action, **extra):
            return dict(planetId=planet,operation=action,**extra)
        def life_pre(c, data):
            return ok(post(c,LIFE+"/preview",**data))
        def life_cfm(c, data, report, permanent=False):
            return post(c,LIFE+"/confirm",**data,previewToken=report["previewToken"],
                        **({"confirmPermanent":True} if permanent else {}))
        def plots(c,bid):
            return get(c,"/api/v2/surface",planetId=bid)["plots"]
        def note(c,nid):
            return get(c,"/api/v2/library/note/"+nid)["note"]
        def table(cwd,name):
            # Read-only receipt observation, not fixture injection.
            allowed={"contributions","first_claims","verification","long_goals","cognitive_tasks",
                     "planet_lifecycle_changes","retired_planet_ids"}
            assert name in allowed
            fp=cwd/"database"/"cognisphere.db"
            with closing(sqlite3.connect(fp.as_uri()+"?mode=ro",uri=True)) as db:
                present=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(name,)).fetchone()
                return db.execute(f"SELECT * FROM {name} ORDER BY rowid").fetchall() if present else []
        try:
            with service(home) as c:
                ok(c.post("/api/workspace",json={**query,"name":"D1 合成空白个人宇宙"}))
                assert get(c,"/api/v2/surface/navigation")["plots"]==[]
                original=ok(capture(c,ws,"# 合成共享原始知识\n此原文用于独立可追溯借阅。"))
                note_id=original["id"]
                empty=full(ws)
                input_a=dict(mode="domain",galaxyName="合成主域",planetName="合成滨海",visualType=TYPES[0],
                            knowledge=[{"id":"chosen","name":"合成共享原始知识","noteId":note_id},
                                       {"id":"unchecked","name":"合成拒绝新知识"}])
                cancelled=preview(c,**input_a,selected=["galaxy","planet","chosen"])
                assert not cancelled["blocking"] and full(ws)==empty
                ok(post(c,DOMAIN+"/"+cancelled["proposalId"]+"/cancel",version=cancelled["version"]))
                assert full(ws)==empty
                chosen=preview(c,**input_a,selected=["galaxy","planet","chosen"])
                created=ok(confirm(c,chosen))
                assert created["proposalId"]==chosen["proposalId"] and created["createdKnowledge"]==[]
                assert created["remainingCandidates"]==["unchecked"]
                selected=created["reusedKnowledge"][0]
                planet_a, plot_id, knowledge_id=selected["planetId"],selected["plotId"],selected["knowledgeId"]
                assert selected["noteId"]==note_id
                a=plots(c,planet_a)[0]
                assert a["status"]=="pending" and a["stage"]==0 and a["noteId"]==note_id
                assert note(c,note_id)==original
                assert len(get(c,"/api/v1/notes"))==1
                event("selective_explicit_domain_from_empty",proposalId=chosen["proposalId"],
                      knowledgeId=knowledge_id,plotId=plot_id,noteId=note_id,unselectedFormalCount=0,
                      priorCancelledWrites=0,status=a["status"],position=[a["x"],a["z"]])

                # All six types truly persist. In each other planet, a distinct
                # selected knowledge is placed by the same actual C4 batch.
                recipes={}
                for index,typ in enumerate(TYPES):
                    if index==0:
                        bid=planet_a
                    else:
                        knowledge=[{"id":"new","name":f"合成独有知识{index}"}]
                        if index==1:
                            knowledge.append({"id":"shared","name":"合成共享原始知识","noteId":note_id})
                        draft=preview(c,mode="domain",galaxyName=f"合成域{index}",planetName=f"合成行星{index}",
                                      visualType=typ,knowledge=knowledge)
                        assert not draft["blocking"]
                        out=ok(confirm(c,draft));bid=out["focusId"]
                        assert len(out["createdKnowledge"])==1 and len(plots(c,bid))==1
                        if index==1:
                            planet_b=bid
                            assert out["reusedKnowledge"][0]["plotId"]==plot_id
                    env=get(c,DOMAIN+"/environment",planetId=bid)
                    expected=int.from_bytes(sha256(("cognisphere:planet-env:1:"+bid).encode()).digest()[:4],"big")
                    assert not env["legacy"] and env["environmentRecipe"]==dict(version=1,visualType=typ,seed=expected)
                    recipes[bid]=env["environmentRecipe"]
                assert len(set(tuple(r.items()) for r in recipes.values()))==6
                legacy=body("合成兼容星",kind="天体")
                existing=get(c,"/api/session")["bodies"]
                ok(save(c,ws,[*existing,legacy]))
                prior=full(ws)
                assert get(c,DOMAIN+"/environment",planetId=legacy["id"])["legacy"]
                assert full(ws)==prior
                projection_b=next(e for e in get(c,"/api/v1/links")
                                  if (e["kind"],e["node"],e["target"])==("投影",note_id,planet_b))
                assert note(c,note_id)==original and get(c,"/api/v2/neighborhood",entityId=note_id,
                                                         projectionId=projection_b["id"])["entityId"]==note_id
                event("stable_6_recipes_and_legacy",recipes=recipes,legacyReadOnly=True,
                      sharedExistingProjection=projection_b["id"],distinctFormalPlotCount=6)

                # One real two-criterion assessment at this exact knowledge
                # ID—a single correct answer still does not unlock a plot.
                assessed=ok(c.post("/api/v1/tasks",params=query,json={
                    "source":"学习日志","body_id":knowledge_id,"evidence":"合成案例","scope":"合成共享原始知识",
                    "difficulty":"普通知识学习","output":"合成独立说明",
                    "criteria":[{"dimension":"理解","standard":"解释与区分案例"},
                                {"dimension":"应用","standard":"说明独立应用"}]}))
                verification_url="/api/v1/tasks/"+assessed["id"]+"/verification"
                endpoint=f"http://127.0.0.1:{model.server_port}/v1"
                state=get(c,verification_url)
                for i in range(2):
                    prompt=dict(endpoint=endpoint,model="synthetic-D1",mode="独立")
                    state=ok(c.post(verification_url,params=query,json={**prompt,"revision":state["revision"],"action":"ask"}))
                    state=ok(c.post(verification_url,params=query,json={**prompt,"revision":state["revision"],
                                                                        "action":"answer","answer":f"合成独立应用 {i}"}))
                    assert state["history"][-1]["passed"]
                    current=plots(c,planet_a)[0]
                    assert current["stage"]==i and current["status"]==("unlocked" if i else "pending")
                assert model.calls==["ask","answer","ask","answer"]
                assert current["evidenceTaskIds"]==[assessed["id"]]
                event("genuine_criterion_complete_unlock",taskId=assessed["id"],stageBefore=0,after=1,
                      passed=2, modelCalls=len(model.calls), completedBuildingNotAsserted=True)

                stock={table_name:table(ws,table_name) for table_name in ("contributions","first_claims","verification")}
                plan=ok(c.post("/api/v1/goals",params=query,json={"types":["探索"],"scope":"合成计划","deadline":"2031-01-01",
                     "budget":"监测","outcome":"正式保留原知识",
                     "stages":[{"node":knowledge_id}]}))
                archive=life(c,planet_a,"archive")
                untouched=full(ws)
                arc=life_pre(c,archive)
                assert not arc["blocking"] and full(ws)==untouched
                assert arc["impact"]["primaryPlots"][0]["noteId"]==note_id
                assert arc["impact"]["plans"][0]["id"]==plan["id"]
                assert arc["impact"]["evidence"]==[dict(taskId=assessed["id"],entityId=knowledge_id,hasVerification=True)]
                # Unauthorized client and stale receipt never mutate.
                x=c.headers.pop("X-Session")
                status(life_cfm(c,archive,arc),422)
                c.headers["X-Session"]=x
                status(life_cfm(c,archive,dict(previewToken="1"*64)),409)
                assert full(ws)==untouched
                arc_receipt=ok(life_cfm(c,archive,arc))
                assert next(b for b in arc_receipt["bodies"] if b["id"]==planet_a)["archived"]
                assert plots(c,planet_a)[0]["id"]==plot_id  # Explicit historical surface still reads.
                archive_nav=get(c,"/api/v2/surface/navigation")
                assert planet_a not in {p["id"] for p in archive_nav["planets"]}
                assert plot_id not in {p["id"] for p in archive_nav["plots"]}
                assert all(route["id"]!=plan["id"] for route in archive_nav["routes"])
                assert planet_b in {p["id"] for p in archive_nav["planets"]}
                assert note(c,note_id)==original  # Another planet's projection remains readable.
                bad_shape=[{**b,"name":"错误改名"} if b["id"]==planet_a else b for b in arc_receipt["bodies"]]
                status(save(c,ws,bad_shape),409)
                status(save(c,ws,[b for b in arc_receipt["bodies"] if b["id"]!=planet_a]),409)
                status(save(c,ws,[b for b in arc_receipt["bodies"] if b["id"]!=legacy["id"]]),409)
                moon=body("合成非法新增卫星",planet_a,"天体",celestial="卫星")
                status(save(c,ws,[*arc_receipt["bodies"],moon]),409)
                with_archive=preview(c,**input_a,selected=["galaxy","planet","chosen"])
                assert with_archive["blocking"]
                status(confirm(c,with_archive),422)

                restore=life(c,planet_a,"restore")
                restored=ok(life_cfm(c,restore,life_pre(c,restore)))
                assert "archived" not in next(b for b in restored["bodies"] if b["id"]==planet_a)
                assert any(row["id"]==plot_id for row in get(c,"/api/v2/surface/navigation")["plots"])
                assert any(route["id"]==plan["id"] for route in get(c,"/api/v2/surface/navigation")["routes"])
                status(life_cfm(c,archive,arc),409)  # Old archive token cannot replay after ABA.
                ok(life_cfm(c,archive,life_pre(c,archive)))
                empty_delete=life(c,planet_a,"delete")
                untouched=full(ws)
                no_dest=life_pre(c,empty_delete)
                assert no_dest["blocking"] and full(ws)==untouched
                status(life_cfm(c,empty_delete,no_dest,True),409)
                assert full(ws)==untouched
                deletion=life(c,planet_a,"delete",destinationByKnowledge={knowledge_id:planet_b})
                candidate=life_pre(c,deletion)
                # Deliberate cancel = no confirm call, no operation row.
                assert not candidate["blocking"] and full(ws)==untouched
                assert candidate["migrations"][0]["plotId"]==plot_id
                # B owns an unrelated nearby plot. Its coordinates must not change.
                before_b=plots(c,planet_b)[0]
                assert candidate["migrations"][0]["position"] != candidate["migrations"][0]["oldPosition"]

                # True target-plot ABA through the product's signed move
                # preview/confirm. The candidate's rendered positions end up
                # byte-for-byte equal again, but the mutation epoch must
                # make its former deletion acknowledgement unusable.
                def move_plot(x,z):
                    data=dict(planetId=planet_b,plotId=before_b["id"],x=x,z=z)
                    pre=ok(post(c,"/api/v2/surface/move-preview",**data))
                    return ok(post(c,"/api/v2/surface/move",**data,previewToken=pre["previewToken"]))
                move_plot(before_b["x"],before_b["z"]-24)
                assert plots(c,planet_b)[0]!=before_b
                move_plot(before_b["x"],before_b["z"])
                assert plots(c,planet_b)[0]==before_b and note(c,note_id)==original
                post_move=life_pre(c,deletion)
                assert post_move["migrations"]==candidate["migrations"]
                assert post_move["previewToken"]!=candidate["previewToken"]
                untouched=full(ws)
                status(life_cfm(c,deletion,candidate,True),409)
                assert full(ws)==untouched
                candidate=post_move

                # An intervening policy denial invalidates previous permission
                # even though every document and planet byte is identical.
                policy=get(c,"/api/v2/changes/policy")
                bid_parent=next(b["parent"] for b in arc_receipt["bodies"] if b["id"]==planet_b)
                deny=ok(c.put("/api/v2/changes/policy",json={**query,"galaxyId":bid_parent,
                       "write":"deny","expectedRevision":policy["revision"]}))
                status(life_cfm(c,deletion,candidate,True),409)
                assert life_pre(c,deletion)["blocking"] and full(ws)==untouched
                ok(c.put("/api/v2/changes/policy",json={**query,"galaxyId":bid_parent,
                       "write":"allow","expectedRevision":deny["revision"]}))
                fresh=life_pre(c,deletion)
                assert not fresh["blocking"] and fresh["previewToken"]!=candidate["previewToken"]
                status(life_cfm(c,deletion,fresh),422)  # Irreversible action has a separate affirmative flag.
                assert full(ws)==untouched

                # Use the actual workspace switch. Foreign receipts are
                # rejected and neither workspace changes.
                ok(c.post("/api/workspace",json={"path":str(foreign),"name":"D1 合成另一区"}))
                other_before=full(foreign)
                status(life_cfm(c,deletion,fresh,True),409)
                assert full(foreign)==other_before and full(ws)==untouched
                ok(select(c,ws))

                receipt=ok(life_cfm(c,deletion,fresh,True))
                assert planet_a not in {b["id"] for b in receipt["bodies"]}
                after_b=plots(c,planet_b)
                assert before_b in after_b
                moved=next(v for v in after_b if v["id"]==plot_id)
                assert (moved["knowledgeId"],moved["noteId"],moved["recipe"],moved["status"])==(
                    knowledge_id,note_id,a["recipe"],"unlocked")
                assert moved["evidenceTaskIds"]==current["evidenceTaskIds"]
                assert note(c,note_id)==original
                assert projection_b in get(c,"/api/v1/links")
                assert all(e["target"]!=planet_a for e in get(c,"/api/v1/links"))
                assert plan in get(c,"/api/v1/goals")
                assert stock=={k:table(ws,k) for k in stock}
                status(c.get("/api/v2/surface",params={**query,"planetId":planet_a}),404)
                status(life_cfm(c,deletion,fresh,True),404)
                resurrect=next(b for b in arc_receipt["bodies"] if b["id"]==planet_a)
                status(save(c,ws,[*receipt["bodies"],resurrect]),409)
                event("archive_restore_delete_shared_explicit",archiveChange=arc_receipt["changeId"],
                      archiveRestoreABARejected=True, archivedHiddenFromActiveNavigation=True,
                      targetPlotMoveAwayAndBackStatus=409, targetPlotMoveAwayAndBackSameVisibleMigration=True,
                      staleConfirmationAddedNoBusinessWrites=True, cancelWrites=0, missingExplicitFlagStatus=422,
                      stalePolicyStatus=409, crossWorkspaceStatus=409,
                      migrated=receipt["migrations"][0], permanentChange=receipt["changeId"],
                      originalSha=original["expected_version"], preservedTaskId=assessed["id"],
                      evidenceAndContributionRowsUnchanged=True, unrelatedPlotUnchanged=True,
                      originalProjectionRetained=True)

                # A note can be renamed/edited without breaking its ID, and the
                # exact historical bytes are reachable by their prior version.
                revision=get(c,"/api/v1/structure")["revision"]
                renamed=ok(c.post("/api/v1/capture",params=query,headers={
                    "Idempotency-Key":str(uuid4()),"X-Revision":str(revision)},json={"id":note_id,
                    "expected_version":original["expected_version"],
                    "source":original["source"],"body":"# 合成改名\n保持同一个原文身份。"}))
                assert renamed["id"]==note_id and note(c,note_id)["body"]==renamed["body"]
                raw=c.get("/api/v2/library/note/"+note_id+"/version/"+original["expected_version"],params=query)
                assert raw.is_success
                if raw.headers["content-type"].startswith("application/json"):
                    assert original["body"] in json.dumps(raw.json(), ensure_ascii=False).replace("\\n","\n")
                else:
                    assert sha256(raw.content).hexdigest()==original["expected_version"]
                removed_identity=next(b for b in receipt["bodies"] if b.get("visualType")==TYPES[-1])
                removed_note=plots(c,removed_identity["id"])[0]["noteId"]
                exactly=ws/"knowledge"/(removed_note+".md")
                assert exactly.resolve().parent==ws.resolve()/"knowledge" and exactly.is_file()
                exactly.unlink()  # Deliberately remove this one test-only external Markdown source.
                status(c.get("/api/v2/library/note/"+removed_note,params=query),404)
                assert plots(c,removed_identity["id"])[0]["sourceMissing"]

            with service(home) as c:
                assert note(c,note_id)==renamed
                assert plots(c,planet_b)==after_b
                assert all(get(c,DOMAIN+"/environment",planetId=bid)["environmentRecipe"]==expected
                           for bid,expected in recipes.items() if bid!=planet_a)
                status(c.get(DOMAIN+"/environment",params={**query,"planetId":planet_a}),404)
                assert get(c,DOMAIN+"/environment",planetId=legacy["id"])["legacy"]
                assert plots(c,removed_identity["id"])[0]["sourceMissing"]
                assert stock=={k:table(ws,k) for k in stock}
                event("restarted_stable_note_environment_lifecycle",sameNoteId=note_id,samePlotId=plot_id,
                      oldOriginalVersion=original["expected_version"],newVersion=renamed["expected_version"],
                      lostSourceStatus=404, preservedEnvironmentCount=5, deletedPlanetStatus=404)
                payload=dict(success=True,mode="real isolated loopback HTTP, no browser",
                             paidModelCalls=0, externalRequests=0, syntheticVerifierCalls=model.calls, events=events)
                if output:
                    with output.open("x",encoding="utf8",newline="\n") as handle:
                        json.dump(payload,handle,ensure_ascii=False,indent=2)
                        handle.write("\n")
                print(json.dumps(payload,ensure_ascii=False))
        finally:
            model.shutdown()
            worker.join(timeout=5)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path)
    main(parser.parse_args().output)

