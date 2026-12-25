"""Isolated B3 real HTTP and SQLite assertions.

Historical task assessments below are explicit synthetic fixture rows, not
claims of learning or model verification. No external services or rendering.
"""
from contextlib import closing
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from time import monotonic, sleep
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from uuid import uuid4

from b1_workspace_api import service, body, capture, ok, save, select, session, status, SWITCHED
from c3_test_helpers import fixture_relation


def dbpath(path):
    return path/"database"/"cognisphere.db"


def snapshot(path):
    with closing(sqlite3.connect(dbpath(path).as_uri()+"?mode=ro",uri=True)) as db:
        records=list(db.iterdump())
    notes=sorted((p.name,p.read_bytes()) for p in (path/"knowledge").glob("*.md"))
    return records,notes


def fixture_assessment(client, workspace, identity, mode):
    """Freeze actual task then import one clearly synthetic historical verdict."""
    task=ok(client.post("/api/v1/tasks",params={"path":str(workspace)},json={
        "source":"学习日志","body_id":identity,"scope":"B3 synthetic fixture scope",
        "evidence":"ISOLATED HISTORICAL TEST FIXTURE – NOT USER LEARNING",
        "output":"synthetic fixture answer","difficulty":"普通知识学习",
        "criteria":[{"dimension":"理解","standard":"isolated fixture criterion"}],
    }))
    state={"revision":2,"history":[{
        "index":0,"question":"synthetic fixture only","answer":"synthetic fixture only",
        "mode":mode,"passed":True,"confidence":"high","critical_error":False,"sufficient":True,
        "score":4,"reason":"HISTORICAL TEST FIXTURE, NOT AN ACTUAL LEARNING CLAIM",
        "at":"2026-01-01T01:00:00+00:00",
    }],"current":None,"count":0}
    with closing(sqlite3.connect(dbpath(workspace))) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS verification(task TEXT PRIMARY KEY, revision INTEGER, state TEXT)")
        db.execute("INSERT INTO verification VALUES(?,?,?)",(task["id"],2,json.dumps(state,ensure_ascii=False)))
    return task["id"]


def main():
    with TemporaryDirectory(prefix="cog-b3-layout-") as tmp:
        root=Path(tmp).resolve()
        home=root/"settings"
        first=root/"个人空间"
        other=root/"隔离空间"
        with service(home) as c:
            ok(c.post("/api/workspace",json={"name":"知识地表 API 隔离实验","path":str(first)}))
            manifest=json.loads((first/"universe.json").read_text("utf8"))
            assert session(c)["workspaceId"]==manifest["id"]
            # Complete legitimate first zoned session initialization before the
            # restart no-mutation check, exactly like normal browser startup.
            ok(c.get("/api/session",params={"zone":"UTC"}))
            for endpoint in ("notes","planner","structure"):
                ok(c.get("/api/v1/"+endpoint,params={"path":str(first)}))
            g=body("计算机")
            p=body("CSAPP",g["id"],"天体",celestial="行星")
            p["parent"]=g["id"]
            p2=body("另一行星",g["id"],"天体",celestial="行星")
            ok(save(c,first,[g,p,p2]))
            # Restore actual canonical persisted body records.
            sky=session(c)["bodies"]
            def surface(planet=p):
                return ok(c.get("/api/v2/surface",params={"path":str(first),"planetId":planet["id"]}))
            def place(note, name=None, refs=None):
                data={"path":str(first),"planetId":p["id"],"noteId":note["id"]}
                if name is not None:
                    data["name"]=name
                if refs:
                    data["relatedNoteIds"]=refs
                return data
            def preview(data, operation="place"):
                return ok(c.post(f"/api/v2/surface/{operation}-preview",json=data))
            def confirm(data, receipt, operation="place"):
                return c.post(f"/api/v2/surface/{operation}",json={**data,"previewToken":receipt["previewToken"]})
            def index(view):
                return {row["knowledgeId"]:row for row in view["plots"]}
            def link(node,target,kind="投影", remove=False):
                revision=ok(c.get("/api/v1/structure",params={"path":str(first)}))["revision"]
                return c.put("/api/v1/links",params={"path":str(first),"remove":str(remove).lower()},
                             headers={"X-Revision":str(revision)},json={"node":node,"target":target,"kind":kind})
            empty=snapshot(first)
            assert surface()["plots"]==[] and surface()["unplaced"]==[]
            assert snapshot(first)==empty, "A read must not initialize placement"

            a=ok(capture(c,first,"# 高速缓存\n合成测试，不代表掌握。"))
            b=ok(capture(c,first,"# 虚拟地址\n合成测试。"))
            d=ok(capture(c,first,"# 新主笔记\n合成来源"))
            spare=ok(capture(c,first,"# 未整理记录\n不建图"))
            assert surface()["plots"]==[] and surface()["unplaced"]==[]
            ok(link(a["id"],p["id"]))
            assert surface()["plots"]==[]
            assert surface()["unplaced"]==[{"noteId":a["id"],"name":"高速缓存"}]
            raw=snapshot(first)
            input_a=place(a,"高速缓存知识",[b["id"]])
            pre=preview(input_a)
            assert pre["before"] is None and not pre["willLink"]
            assert pre["after"]["status"]=="pending" and pre["after"]["stage"]==0
            assert pre["after"]["knowledgeId"]!=a["id"]
            assert pre["after"]["noteId"]==a["id"] and pre["after"]["noteIds"]==[a["id"],b["id"]]
            assert snapshot(first)==raw, "Preview must not mutate"
            status(c.post("/api/v2/surface/place",json={**input_a,"previewToken":"0"*64}),409)
            status(c.post("/api/v2/surface/place-preview",json={**input_a,"stage":1}),422)
            assert snapshot(first)==raw
            placed=ok(confirm(input_a,pre))
            pa=placed["plots"][0]
            assert pa["id"]=="plot:"+pa["knowledgeId"] and pa["stage"]==0
            assert placed["unplaced"]==[] and surface(p2)["plots"]==[]
            assert pa["recipe"]["version"]==1 and pa["recipe"]["artRevision"]==2
            assert surface()["plots"][0]==pa
            current=snapshot(first)
            status(confirm(input_a,pre),409)
            status(c.post("/api/v2/surface/place-preview",json={**input_a,"planetId":p2["id"]}),409)
            assert snapshot(first)==current

            # References, rejected fake scores, independently valid old evidence.
            flagged=fixture_assessment(c,first,pa["knowledgeId"],"提示后")
            unrelated=fixture_assessment(c,first,b["id"],"独立")
            assert surface()["plots"][0]["stage"]==0 and surface()["plots"][0]["evidenceTaskIds"]==[]
            verified=fixture_assessment(c,first,pa["knowledgeId"],"独立")
            pa=index(surface())[pa["knowledgeId"]]
            assert pa["stage"]==1 and pa["status"]=="unlocked"
            assert pa["evidenceTaskIds"]==[verified]
            assert flagged not in pa["evidenceTaskIds"] and unrelated not in pa["evidenceTaskIds"]
            immutable=snapshot(first)
            detail=ok(c.get("/api/v2/neighborhood",params={"path":str(first),"entityId":a["id"]}))
            assert verified in {row["id"] for row in detail["evidence"]}
            assert unrelated not in {row["id"] for row in detail["evidence"]}
            assert any(row["body_id"]==pa["knowledgeId"] for row in detail["reviews"])
            assert snapshot(first)==immutable, "Note evidence projection must not initialize verification/review tables"
            assert ok(c.get("/api/v1/contributions",params={"path":str(first)}))==[]

            # Confirmed non-overlapping move, stale ABA receipt does not revive.
            movement=dict(path=str(first),planetId=p["id"],plotId=pa["id"],x=-120,z=-300)
            before_move=snapshot(first)
            m=preview(movement,"move")
            assert m["before"]==pa and (m["after"]["x"],m["after"]["z"])==(-120,-300)
            assert m["after"]["recipe"]==pa["recipe"]
            assert snapshot(first)==before_move
            moved=ok(confirm(movement,m,"move"))["plots"][0]
            assert moved==m["after"]
            # Move away then back, attempting reuse of an old confirmation must fail.
            back={**movement,"x":pa["x"],"z":pa["z"]}
            ok(confirm(back,preview(back,"move"),"move"))
            stable=snapshot(first)
            status(confirm(movement,m,"move"),409)
            assert snapshot(first)==stable
            moved=ok(confirm(movement,preview(movement,"move"),"move"))["plots"][0]

            # Appearance is a separate, explicit secondary action with bounded
            # size; no status, recipe seed, position or note mutation allowed.
            alternative=next(s for s in ("jade","copper","slate") if s!=moved["recipe"]["style"])
            style_request={"path":str(first),"planetId":p["id"],"plotId":moved["id"],
                           "style":alternative,"scale":1.2}
            frozen_state=snapshot(first)
            ap=preview(style_request,"appearance")
            assert ap["before"]==moved and ap["after"]["recipe"]["style"]==alternative
            assert ap["after"]["scale"]==1.2
            for field in ("id","knowledgeId","noteId","x","z","regionId","cityId","districtId",
                          "status","stage","evidenceTaskIds"):
                assert ap["after"][field]==moved[field]
            for field in ("seed","version","artRevision","archetype","components"):
                assert ap["after"]["recipe"][field]==moved["recipe"][field]
            assert snapshot(first)==frozen_state  # discard/cancel leaves no write
            status(confirm({**style_request,"scale":.8},ap,"appearance"),409)
            status(c.post("/api/v2/surface/appearance-preview",json={**style_request,"style":"invented"}),422)
            status(c.post("/api/v2/surface/appearance-preview",json={**style_request,"scale":1.201}),422)
            status(c.post("/api/v2/surface/appearance-preview",json={**style_request,"scale":True}),422)
            status(c.post("/api/v2/surface/appearance-preview",json={**style_request,"stage":4}),422)
            status(c.post("/api/v2/surface/appearance-preview",json={**style_request,"x":moved["x"]+24}),422)
            assert snapshot(first)==frozen_state
            altered=ok(confirm(style_request,ap,"appearance"))["plots"][0]
            assert altered==ap["after"]
            revert={**style_request,"style":moved["recipe"]["style"],"scale":1}
            back_style=preview(revert,"appearance")
            assert ok(confirm(revert,back_style,"appearance"))["plots"][0]==moved
            stable_style=snapshot(first)
            status(confirm(style_request,ap,"appearance"),409)
            assert snapshot(first)==stable_style
            moved=ok(confirm(style_request,preview(style_request,"appearance"),"appearance"))["plots"][0]

            pb_input=place(b,"虚拟地址知识")
            pb_preview=preview(pb_input)
            assert pb_preview["willLink"]
            pb=next(row for row in ok(confirm(pb_input,pb_preview))["plots"] if row["noteId"]==b["id"])
            assert pb["knowledgeId"]!=pa["knowledgeId"] and pb["evidenceTaskIds"]==[unrelated]
            assert index(surface())[pa["knowledgeId"]]==moved
            protected_edge=fixture_relation(c,first,a["id"],b["id"],"依赖",source_id=b["id"])
            assert {tuple((e["node"],e["target"],e["kind"])) for e in surface()["links"]}=={
                (pa["knowledgeId"],pb["knowledgeId"],"依赖")}
            bad={**movement,"x":pb["x"],"z":pb["z"]}
            untouched=snapshot(first)
            status(c.post("/api/v2/surface/move-preview",json=bad),409)
            status(c.post("/api/v2/surface/move-preview",json={**movement,"z":10}),422)
            assert snapshot(first)==untouched

            # Two distinct formal primary notes may not be silently merged.
            rev=ok(c.get("/api/v1/structure",params={"path":str(first)}))["revision"]
            status(c.post("/api/v1/merge",params={"path":str(first)},headers={"X-Revision":str(rev)},
                          json={"node":a["id"],"target":b["id"]}),409)
            assert snapshot(first)==untouched
            # Rename and then merge the original note into an otherwise unplaced source.
            renamed=ok(c.post("/api/v1/capture",params={"path":str(first)},
                headers={"Idempotency-Key":str(uuid4()),"X-Revision":str(rev)},
                json={"id":a["id"],"expected_version":a["expected_version"],
                      "source":a["source"],"body":"# 缓存新标题\n同一原文身份"}))
            assert renamed["id"]==a["id"]
            status(c.post("/api/v1/merge",params={"path":str(first)},headers={"X-Revision":str(rev)},
                          json={"node":a["id"],"target":d["id"]}),409)
            # Explicitly remove the existing relation under C3 before the
            # ordinary identity merge; the old editor may not retarget it.
            app="/api/v2/changes";route={"path":str(first)}
            choice=ok(c.post(app+"/preview",json={**route,"title":"解除合成正式关系",
                "operations":[dict(id="retire",kind="relation",action="remove",reason="保留原有合并边界",
                                   relation=protected_edge)]}))
            ok(c.post(app+"/"+choice["proposalId"]+"/confirm",json={**route,"version":choice["version"],"requestKey":str(uuid4())}))
            rev=ok(c.get("/api/v1/structure",params=route))["revision"]
            ok(c.post("/api/v1/merge",params=route,headers={"X-Revision":str(rev)},
                      json={"node":a["id"],"target":d["id"]}))
            after=index(surface())[pa["knowledgeId"]]
            assert after["sourceNoteId"]==a["id"] and after["noteId"]==d["id"]
            for field in ("knowledgeId","x","z","recipe","regionId","cityId","districtId","name"):
                assert after[field]==moved[field]
            status(c.post("/api/v2/surface/place-preview",json=place(d)),409)
            assert spare["id"] not in {row["noteId"] for row in surface()["plots"]}

            # Additional notes grow through real placement; never displace incumbents.
            cnote=ok(capture(c,first,"# 额外邻居"))
            input_c=place(cnote)
            pc=next(row for row in ok(confirm(input_c,preview(input_c)))["plots"] if row["noteId"]==cnote["id"])
            assert pc["stage"]==0
            pending_style=dict(path=str(first),planetId=p["id"],plotId=pc["id"],
                               style=pc["recipe"]["style"],scale=.8)
            changed_pending=index(ok(confirm(pending_style,preview(pending_style,"appearance"),"appearance")))[pc["knowledgeId"]]
            assert changed_pending["scale"]==.8 and changed_pending["stage"]==0 and changed_pending["status"]=="pending"
            assert changed_pending["evidenceTaskIds"]==[]
            assert index(surface())[pa["knowledgeId"]]==after
            assert index(surface())[pb["knowledgeId"]]==pb
            # Keep formal plot even when initial projection is removed. Generic celestial
            # deletion cannot orphan it (migration belongs to a later explicit operation).
            for node in (d["id"],b["id"],cnote["id"]):
                ok(link(node,p["id"],remove=True))
            status(save(c,first,[x for x in sky if x["id"]!=p["id"]]),409)
            assert session(c)["bodies"]==sky

            # Fill the initial 24-slot district through real confirmed API calls.
            # The allocator must add a neighbouring district, not shift old plots.
            incumbents=index(surface())
            for i in range(25):
                neighbour=ok(capture(c,first,f"# 自动扩张邻居 {i}"))
                request=place(neighbour)
                ok(confirm(request,preview(request)))
            expanded=index(surface())
            assert len(expanded)==28
            assert all(expanded[k]==v for k,v in incumbents.items())
            assert len({row["districtId"] for row in expanded.values()})>=3
            assert all(row["stage"]==0 for uid,row in expanded.items() if uid not in incumbents)
            assert not any(abs(a["x"]-b["x"])<24 and abs(a["z"]-b["z"])<24
                           for i,a in enumerate(expanded.values()) for b in list(expanded.values())[i+1:])

            prev=snapshot(first)
            expected=surface()
            assert surface()==expected and snapshot(first)==prev
            ok(c.post("/api/workspace",json={"name":"另一个空间","path":str(other)}))
            assert session(c)["workspaceId"]!=manifest["id"]
            status(c.get("/api/v2/surface",params={"path":str(first),"planetId":p["id"]}),409,SWITCHED)
            status(c.post("/api/v2/surface/place-preview",json=input_c),409,SWITCHED)
            status(c.post("/api/v2/surface/move",json={**movement,"previewToken":m["previewToken"]}),409,SWITCHED)
            assert snapshot(first)==prev

            # Undo of an earlier note merge must not silently merge identities
            # created after the creator restored those separate note sources.
            elsewhere=body("隔离星系")
            farplanet=body("隔离行星",elsewhere["id"],"天体",celestial="行星")
            ok(save(c,other,[elsewhere,farplanet]))
            xnote=ok(capture(c,other,"# 隔离主笔记一"))
            ynote=ok(capture(c,other,"# 隔离主笔记二"))
            def other_revision():
                return ok(c.get("/api/v1/structure",params={"path":str(other)}))["revision"]
            for note in (xnote,ynote):
                ok(c.put("/api/v1/links",params={"path":str(other)},headers={"X-Revision":str(other_revision())},
                         json={"node":note["id"],"target":farplanet["id"],"kind":"投影"}))
            ok(c.post("/api/v1/merge",params={"path":str(other)},headers={"X-Revision":str(other_revision())},
                      json={"node":xnote["id"],"target":ynote["id"]}))
            ok(c.post("/api/v1/undo",params={"path":str(other)},headers={"X-Revision":str(other_revision())}))
            for note in (xnote,ynote):
                request={"path":str(other),"planetId":farplanet["id"],"noteId":note["id"]}
                receipt=preview(request)
                assert not receipt["willLink"]
                ok(confirm(request,receipt))
            before_undo=snapshot(other)
            status(c.post("/api/v1/undo",params={"path":str(other)},headers={"X-Revision":str(other_revision())}),409)
            assert snapshot(other)==before_undo
            ok(select(c,first))
            assert surface()==expected
            before_restart=snapshot(first)
        with service(home) as c:
            assert session(c)["workspaceId"]==manifest["id"] and session(c)["bodies"]==sky
            actual=ok(c.get("/api/v2/surface",params={"path":str(first),"planetId":p["id"]}))
            assert actual==expected
            ok(c.get("/api/session",params={"zone":"UTC"}))
            for endpoint in ("notes","planner","structure"):
                ok(c.get("/api/v1/"+endpoint,params={"path":str(first)}))
            restarted=snapshot(first)
            from difflib import unified_diff
            assert restarted==before_restart, ("Full digest changed on ordinary restart",
                "\n".join(unified_diff(before_restart[0],restarted[0])))
            with closing(sqlite3.connect(dbpath(first))) as db:
                assert db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='maintenance'").fetchone() is None
            assert ok(c.get("/api/v1/contributions",params={"path":str(first)}))==[]
            assert actual["plots"] and (first/"knowledge"/f"{d['id']}.md").is_file()
            # Synthetic external removal: keep original plot ID and loss indication,
            # not a fabricated note body or identity.
            (first/"knowledge"/f"{d['id']}.md").unlink()
            updated=ok(c.get("/api/v2/surface",params={"path":str(first),"planetId":p["id"]}))
            missing=index(updated)[pa["knowledgeId"]]
            assert missing["sourceMissing"] and missing["x"]==after["x"] and missing["id"]==after["id"]
            with closing(sqlite3.connect(dbpath(first))) as db:
                assert db.execute("SELECT count(*) FROM surface_knowledge_layout").fetchone()[0]==28
                assert db.execute("SELECT count(*) FROM contributions").fetchone()[0]==0
    print("B3 real-loopback API: explicit formal identity, no implicit placement, readonly preview, verified fixture vs pending, persistent non-overlapping plots, aliases, stale preview and scope, restart PASS")


def existing_maintenance_resume():
    """A real restart still recovers an existing job; no external model or grading."""
    requests=[]
    class Stub(BaseHTTPRequestHandler):
        def do_POST(self):
            requests.append(self.path)
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"choices":[{"message":{"content":json.dumps({
                "keyword":"synthetic fixture","title":"test-only maintenance resume",
            })}}]}).encode())
        def log_message(self,*_):
            pass

    with TemporaryDirectory(prefix="cog-b3-maintenance-restart-") as temporary:
        area=Path(temporary).resolve(); workspace=area/"fixture"; home=area/"settings"
        with HTTPServer(("127.0.0.1",0),Stub) as local:
            Thread(target=local.serve_forever,daemon=True).start()
            try:
                with service(home) as c:
                    ok(c.post("/api/workspace",json={"name":"Maintenance fixture","path":str(workspace)}))
                    # Historical interrupted jobs from the legacy task schema;
                    # not placed in any user volume and no learning result.
                    local_id,online_id=str(uuid4()),str(uuid4())
                    with closing(sqlite3.connect(dbpath(workspace))) as db,db:
                        db.execute("CREATE TABLE maintenance(id TEXT PRIMARY KEY,data TEXT NOT NULL)")
                        for uid,mode in ((local_id,"local"),(online_id,"online")):
                            job=dict(id=uid,mode=mode,endpoint=f"http://127.0.0.1:{local.server_port}",
                                     model="fixture",raw="synthetic historical maintenance work",style="快速记录",
                                     auto=False,paid=False,state="处理中",attempt=1,log=["isolated test"])
                            db.execute("INSERT INTO maintenance VALUES (?,?)",(uid,json.dumps(job)))
                with service(home):
                    deadline=monotonic()+8
                    while monotonic()<deadline:
                        with closing(sqlite3.connect(dbpath(workspace))) as db:
                            jobs={uid:json.loads(raw) for uid,raw in db.execute("SELECT id,data FROM maintenance")}
                        if jobs[local_id]["state"]=="待确认" and jobs[online_id]["state"]=="暂停":
                            break
                        sleep(.05)
                    assert jobs[local_id]["suggestion"]["title"]=="test-only maintenance resume"
                    assert jobs[local_id]["state"]=="待确认" and jobs[online_id]["state"]=="暂停"
                    assert requests==["/chat/completions"], "Only authorized previous local pending job resumed"
            finally:
                local.shutdown()
    print("B3 startup regression: absent maintenance untouched; existing local pending job resumes, online pending pauses")


if __name__=="__main__":
    main()
    existing_maintenance_resume()

