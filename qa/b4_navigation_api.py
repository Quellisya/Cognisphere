"""B4 production HTTP/API isolated workspace, no GPU or external/model calls.

All notes, explicit links, goal stages and references are created through real
APIs. One imported historical verification is explicitly a synthetic fixture;
it exercises shared original evidence without asserting actual learning.
"""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from uuid import uuid4

from b1_workspace_api import service,body,capture,ok,save,select,session,status,SWITCHED
from b3_layout_api import dbpath,fixture_assessment


def snapshot(workspace):
    with closing(sqlite3.connect(dbpath(workspace).as_uri()+"?mode=ro",uri=True)) as db:
        dump=list(db.iterdump())
    files=sorted((str(p.relative_to(workspace)),p.read_bytes()) for p in (workspace/"knowledge").rglob("*.md"))
    return dump,files


def tables(workspace):
    with closing(sqlite3.connect(dbpath(workspace).as_uri()+"?mode=ro",uri=True)) as db:
        names=[row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        return {name:list(db.execute('SELECT * FROM "'+name.replace('"','""')+'"')) for name in names}


def main():
    with TemporaryDirectory(prefix="cog-b4-navigation-") as tmp:
        root=Path(tmp).resolve(); home=root/"settings"; workspace=root/"真实隔离实验"; other=root/"另一隔离空间"
        params={"path":str(workspace)}
        def navigation(client):
            return ok(client.get("/api/v2/surface/navigation",params=params))
        def surface(client,planet):
            return ok(client.get("/api/v2/surface",params={**params,"planetId":planet["id"]}))
        def structure(client):
            return ok(client.get("/api/v1/structure",params=params))
        def detail(client,note_id):
            return ok(client.get("/api/v2/neighborhood",params={**params,"entityId":note_id}))
        def preview(client,data,action):
            return ok(client.post(f"/api/v2/surface/{action}-preview",json=data))
        def confirm(client,data,receipt,action):
            return client.post(f"/api/v2/surface/{action}",json={**data,"previewToken":receipt["previewToken"]})
        def place(client,planet,note,refs=()):
            req={**params,"planetId":planet["id"],"noteId":note["id"],"relatedNoteIds":list(refs)}
            return next(row for row in ok(confirm(client,req,preview(client,req,"place"),"place"))["plots"] if row["noteId"]==note["id"])
        def plot_index(view):
            return {p["id"]:p for p in view["plots"]}
        def shared(view,note):
            return next(ref for ref in view["references"] if ref["noteId"]==note["id"])
        with service(home) as c:
            status(c.get("/api/v2/surface/navigation",params=params),409)
            ok(c.post("/api/workspace",json={"name":"B4 隔离实验","path":str(workspace)}))
            ok(c.get("/api/session",params={"zone":"UTC"}))
            empty=snapshot(workspace)
            initial=navigation(c)
            assert initial["workspaceId"]==session(c)["workspaceId"]
            assert initial["planets"]==initial["plots"]==initial["links"]==initial["references"]==initial["routes"]==[]
            assert navigation(c)==initial and structure(c)["links"]==[]
            assert ok(c.get("/api/v1/links",params=params))==[]
            assert snapshot(workspace)==empty,"GET must not initialize layout, goals, planner or structure"
            a=ok(capture(c,workspace,"# CNN 原始笔记\n同一个共享原文；仅测试资料。"))
            after_capture=snapshot(workspace)
            assert detail(c,a["id"])["notes"][0]==a
            assert snapshot(workspace)==after_capture,"cold note read must not initialize structure"
            g=[body(name) for name in ("计算机","数学","物理")]
            p=[body(name,parent["id"],"天体",celestial="行星") for name,parent in zip(("CNN","线性代数","实验"),g)]
            moon=body("卫星",p[0]["id"],"天体",celestial="卫星")
            ok(save(c,workspace,[*g,*p,moon]))
            # Deliberate same-title originals in separate domains with
            # independent sources: navigation must not guess from the title.
            b=ok(c.post("/api/v1/capture",params=params,headers={"Idempotency-Key":str(uuid4())},
                        json={"body":"# CNN 原始笔记\n引用源笔记；另一个知识。","source":"B4 另一实际合成来源"}))
            d=ok(capture(c,workspace,"# 独立实验\n无正式航道。"))
            pa=place(c,p[0],a)
            pb=place(c,p[1],b,[a["id"]])
            pc=place(c,p[2],d)
            assert len({pa["knowledgeId"],pb["knowledgeId"],pc["knowledgeId"]})==3
            attach={**params,"planetId":p[2]["id"],"plotId":pc["id"],"noteId":a["id"],"action":"attach"}
            pre=snapshot(workspace)
            r=preview(c,attach,"reference")
            assert r["before"]==pc and r["after"]["noteIds"]==[d["id"],a["id"]]
            assert snapshot(workspace)==pre
            status(confirm(c,{**attach,"noteId":b["id"]},r,"reference"),409)
            assert snapshot(workspace)==pre
            pc=ok(confirm(c,attach,r,"reference"))["plots"][0]
            status(c.post("/api/v2/surface/reference-preview",json=attach),409)
            status(c.post("/api/v2/surface/reference-preview",json={**attach,"noteId":str(uuid4())}),404)
            status(c.post("/api/v2/surface/reference-preview",json={**attach,"planetId":p[1]["id"]}),404)
            status(c.post("/api/v2/surface/reference-preview",json={**attach,"action":"detach","noteId":d["id"]}),409)
            assert pc["stage"]==0 and pc["evidenceTaskIds"]==[]
            # Existing canonical historical proof is a synthetic isolated fixture,
            # not an AI or actual learning assertion. It must not transfer via refs.
            evidence_id=fixture_assessment(c,workspace,pa["knowledgeId"],"独立")
            state=structure(c)
            ok(c.put("/api/v1/links",params=params,headers={"X-Revision":str(state["revision"])},
                     json={"node":a["id"],"target":b["id"],"kind":"依赖"}))
            # A persisted celestial projection and plain note text are not edges.
            ok(c.put("/api/v1/links",params=params,headers={"X-Revision":str(structure(c)["revision"])},
                     json={"node":a["id"],"target":p[2]["id"],"kind":"投影"}))
            raw= snapshot(workspace)
            v=navigation(c); idx=plot_index(v)
            assert {planet["id"] for planet in v["planets"]}=={x["id"] for x in p}
            assert set(idx)=={pa["id"],pb["id"],pc["id"]}
            assert len(v["links"])==1
            edge=v["links"][0]
            assert edge==dict(id=edge["id"],node=pa["knowledgeId"],target=pb["knowledgeId"],kind="依赖",
                              sourceNoteId=a["id"],targetNoteId=b["id"])
            assert not surface(c,p[2])["links"] # free target genuinely has no formal edge
            assert surface(c,p[0])["links"]==surface(c,p[1])["links"]==[edge]
            ref=shared(v,a)
            assert ref["ownerKnowledgeId"]==pa["knowledgeId"] and set(ref["plotIds"])==set(idx)
            ref_b=shared(v,b)
            assert ref["name"]==ref_b["name"] and ref["source"]==a["source"] and ref_b["source"]==b["source"]
            assert ref["source"]!=ref_b["source"] and ref_b["ownerKnowledgeId"]==pb["knowledgeId"]
            assert idx[pa["id"]]["evidenceTaskIds"]==[evidence_id]
            assert idx[pb["id"]]["evidenceTaskIds"]==idx[pc["id"]]["evidenceTaskIds"]==[]
            for row in idx.values():
                assert a["id"] in row["noteIds"]
                record=detail(c,a["id"])
                assert next(note for note in record["notes"] if note["id"]==a["id"])==a
                assert [task["id"] for task in record["evidence"]]==[evidence_id]
            assert snapshot(workspace)==raw and navigation(c)==v
            # Real saved ordered stages, not a plan inferred from a relation or title.
            goal_data=dict(types=["考试"],scope="跨域复习",deadline="2030-12-25",budget="60分钟",outcome="独立作答",
                           stages=[dict(node=pa["knowledgeId"]),dict(node=b["id"]),dict(node=pc["knowledgeId"])])
            goal=ok(c.post("/api/v1/goals",params=params,json=goal_data))
            empty_goal=ok(c.post("/api/v1/goals",params=params,json={**goal_data,"scope":"没有知识阶段","stages":[]}))
            completed=ok(c.post("/api/v1/goals",params=params,json={**goal_data,"scope":"完成目标","stages":[dict(node=pa["knowledgeId"],done=True)]}))
            missing=str(uuid4())
            skip_goal=ok(c.post("/api/v1/goals",params=params,json={**goal_data,"scope":"计划中跳过先修","stages":[
                dict(node=pa["knowledgeId"],done=True),dict(node=pb["knowledgeId"]),
                dict(node=pc["knowledgeId"],skipped=pb["knowledgeId"]),dict(node=p[0]["id"]),
                dict(node=g[1]["id"]),dict(node=missing)]}))
            plan=ok(c.get("/api/v1/planner",params=params))
            ok(c.put("/api/v1/planner",params=params,json={**plan,"tasks":[
                dict(title="实际安排的复习",goal=goal["id"],shared=[],day="2030-12-24",minutes=25,done=False),
                dict(title="仅文字提及 CNN 不生成阶段",goal=empty_goal["id"],shared=[],day="2030-12-25",minutes=10,done=False),
                dict(title="已完成安排",goal=skip_goal["id"],shared=[],day="2030-12-25",minutes=15,done=True)]}))
            saved=snapshot(workspace); nav=navigation(c); routes={r["id"]:r for r in nav["routes"]}
            assert set(routes)=={goal["id"],skip_goal["id"]}
            steps=routes[goal["id"]]["steps"]
            assert routes[goal["id"]]["scheduled"] and not routes[skip_goal["id"]]["scheduled"]
            assert [s["number"] for s in steps]==[1,2,3] and [s["plotId"] for s in steps]==[pa["id"],pb["id"],pc["id"]]
            assert [s["nodeId"] for s in steps]==[pa["knowledgeId"],b["id"],pc["knowledgeId"]]
            assert [s["planetId"] for s in steps]==[x["id"] for x in p]
            s=routes[skip_goal["id"]]["steps"]
            assert [x["number"] for x in s]==[3,4,5,6] # completed and explicitly skipped prerequisite omitted
            assert s[0]["plotId"]==pc["id"] and s[1]["planetId"]==p[0]["id"] and s[1]["plotId"] is None
            assert s[2]["nodeId"]==g[1]["id"] and s[2]["planetId"] is None and not s[2]["missing"]
            assert s[3]["missing"] and s[3]["plotId"] is None and s[3]["planetId"] is None
            assert snapshot(workspace)==saved
            # Editing title and moving the exact file preserve all stable refs.
            rev=structure(c)["revision"]
            updated=ok(c.post("/api/v1/capture",params=params,headers={"X-Revision":str(rev),"Idempotency-Key":str(uuid4())},
                             json={"id":a["id"],"expected_version":a["expected_version"],"source":a["source"],"body":"# 新标题\n原文稳定 ID"}))
            target=workspace/"knowledge"/"renamed"/"迁移后的原文.md";target.parent.mkdir()
            (workspace/"knowledge"/(a["id"]+".md")).rename(target)
            current=navigation(c)
            assert shared(current,a)["name"]=="新标题" and shared(current,a)["plotIds"]==ref["plotIds"]
            assert shared(current,a)["source"]==a["source"] and shared(current,b)["source"]==b["source"]
            assert current["links"]==[edge] and current["routes"]==nav["routes"]
            assert detail(c,a["id"])["notes"][0]["id"] in {a["id"],b["id"]}
            assert any(note==updated for note in detail(c,a["id"])["notes"])
            # Cancel and explicit detach of a single secondary reference only.
            detach={**attach,"action":"detach"}
            frozen=snapshot(workspace); tbl=tables(workspace); rec=preview(c,detach,"reference")
            assert rec["after"]["noteIds"]==[d["id"]] and snapshot(workspace)==frozen
            status(c.post("/api/v2/surface/reference",json={**detach,"previewToken":"0"*64}),409)
            status(c.post("/api/v2/surface/reference",json={**detach,"previewToken":rec["previewToken"]},headers={"X-Session":"wrong"}),403)
            assert snapshot(workspace)==frozen
            after=ok(confirm(c,detach,rec,"reference"))["plots"][0]
            final=navigation(c)
            assert after==rec["after"]
            assert set(shared(final,a)["plotIds"])=={pa["id"],pb["id"]}
            assert final["links"]==[edge] and final["routes"]==current["routes"]
            for old,new in zip(current["plots"],final["plots"]):
                assert old["id"]==new["id"]
                if old["id"]!=pc["id"]: assert old==new
                else:
                    assert {k:v for k,v in old.items() if k not in ("noteIds","noteRefs")}=={k:v for k,v in new.items() if k not in ("noteIds","noteRefs")}
            tbl2=tables(workspace)
            assert set(tbl)==set(tbl2) and {k for k in tbl if tbl[k]!=tbl2[k]}=={"surface_knowledge_layout","surface_knowledge_history"}
            assert snapshot(workspace)[1]==frozen[1] and target.read_text("utf8").endswith("原文稳定 ID")
            # ABA replay cannot detach again after reattaching.
            ok(confirm(c,attach,preview(c,attach,"reference"),"reference"))
            history=snapshot(workspace)
            status(confirm(c,detach,rec,"reference"),409)
            assert snapshot(workspace)==history
            ok(confirm(c,detach,preview(c,detach,"reference"),"reference"))
            # Missing endpoint is no longer a navigable confirmed edge, but no
            # read-side cascade erases its identity, other relations or proof.
            original_b=workspace/"knowledge"/(b["id"]+".md"); held=root/"temporarily_removed.md"
            original_b.rename(held)
            missing_before=snapshot(workspace); broken=navigation(c)
            assert broken["links"]==[] and surface(c,p[0])["links"]==[]
            assert next(s for r in broken["routes"] if r["id"]==goal["id"] for s in r["steps"] if s["nodeId"]==b["id"])["missing"]
            status(c.get("/api/v2/neighborhood",params={**params,"entityId":b["id"]}),404)
            assert snapshot(workspace)==missing_before
            held.rename(original_b)
            expected=navigation(c); before_restart=snapshot(workspace)
            assert expected["links"]==[edge]
            ok(c.post("/api/workspace",json={"name":"其他空间","path":str(other)}))
            other_before=snapshot(other)
            status(c.get("/api/v2/surface/navigation",params=params),409,SWITCHED)
            status(c.post("/api/v2/surface/reference-preview",json=attach),409,SWITCHED)
            status(c.post("/api/v2/surface/reference",json={**detach,"previewToken":rec["previewToken"]}),409,SWITCHED)
            assert snapshot(other)==other_before and snapshot(workspace)==before_restart
            ok(select(c,workspace))
        with service(home) as c:
            ok(c.get("/api/session",params={"zone":"UTC"}))
            assert navigation(c)==expected and snapshot(workspace)==before_restart,"restart must preserve full database and original files"
            # Future status columns are not an implemented evidence lifecycle.
            # This isolated imported-schema fixture verifies the read projection
            # fails closed on pending/invalid marks if available in persisted data.
            with closing(sqlite3.connect(dbpath(workspace))) as db,db:
                db.execute("ALTER TABLE knowledge_links ADD COLUMN status TEXT")
                db.execute("UPDATE knowledge_links SET status='pending' WHERE id=?",(edge["id"],))
            marked=snapshot(workspace)
            assert navigation(c)["links"]==[] and surface(c,p[0])["links"]==[] and snapshot(workspace)==marked
            with closing(sqlite3.connect(dbpath(workspace))) as db,db:
                db.execute("UPDATE knowledge_links SET status='invalid' WHERE id=?",(edge["id"],))
            marked=snapshot(workspace)
            assert navigation(c)["links"]==[] and snapshot(workspace)==marked
        print("B4 real-loopback API PASS: read-only graph on empty workspace; three real buildings share one original; directed actual relation, no invented edges/routes; explicit goal order, planned tasks, skip/missing; canonical note and evidence; preview/reject/attach/detach and ABA protection; exact full restart DB+notes; stale workspace rejects; imported pending/invalid links excluded")


if __name__=="__main__":
    main()
