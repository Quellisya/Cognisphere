"""Actual 10k D2 maintenance QA, using isolated product API and real restart.

Run only after root grants candidate freeze and CPU clearance. No browser or
paid provider is required for this CPU acceptance run; browser multi-entry
checks are separate. Do not use this against a personal workspace.
"""
from __future__ import annotations
import argparse,json,tempfile,time,sqlite3
from pathlib import Path
from contextlib import closing
from uuid import uuid4
from b1_browser import ROOT,server,spare_port
from d2_snapshot import freeze,same_candidate
from d1_browser_feedback import dist_fingerprint
from d1_browser_guard import guard
from c3_browser import structural_tables,delta
from d2_fixture import seed,ok
from d2_api_helpers import Maintenance,service_client,inspection_storage,observe_rows
from d2_inspection_assertions import exact_source_change

def write_log(out,event,**data):
    with (out/"actual-events.jsonl").open("a",encoding="utf8") as f:
        f.write(json.dumps({"event":event,**data},ensure_ascii=False)+"\n")

def checkpoint(row):
    return {k:row.get(k) for k in ('id','revision','generation','status','worksetRevision','cursor','total','processed','scanned','failed','skipped','pending','unvisited','modelCalls')}

def stop_stable(api,job):
    before=checkpoint(api.job(job["id"]));time.sleep(1.25);after=checkpoint(api.job(job["id"]))
    assert before==after,(before,after)
    return before

def edited_note(client,path,fixture):
    q={"path":str(path)}
    entry=fixture["entries"]["9999"]
    all_notes=ok(client.get("/api/v1/notes",params=q));n=next(v for v in all_notes if v["id"]==entry["noteId"])
    rev=ok(client.get("/api/v1/structure",params=q))["revision"]
    edit=ok(client.post("/api/v1/capture",params=q,headers={"Idempotency-Key":uuid4().hex,"X-Revision":str(rev)},
        json={"id":n["id"],"body":n["body"]+"\n\n合成更正：只改变本条来源版本，不修改任何关系。","source":n["source"],"expected_version":n["expected_version"]}))
    assert edit["id"]==n["id"] and edit["expected_version"]!=n["expected_version"]
    return edit

def calendar_state(path):
    fp=path.resolve()/"database"/"cognisphere.db"
    with closing(sqlite3.connect(fp.as_uri()+"?mode=ro",uri=True)) as db:
        schema=db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='calendar'").fetchone()
        return {"schema":schema[0] if schema else None,"rows":db.execute("SELECT * FROM calendar ORDER BY id").fetchall() if schema else []}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--output",type=Path,required=True);parser.add_argument("--index-sha256",required=True);args=parser.parse_args()
    out=args.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/D2").resolve())
    assert dist_fingerprint()==args.index_sha256;out.mkdir(parents=True,exist_ok=False)
    frozen=freeze();(out/"candidate-inputs.json").write_text(json.dumps(frozen,ensure_ascii=False,indent=1),"utf8")
    report={"status":"failed","scope":"Isolated actual 10k D2 backend, actual service restarts; not creator personal learning or final UI/3D acceptance.","candidateIndex":args.index_sha256}
    try:
        # Retain the owned synthetic workspace for exact repeat verification, never personal data.
        tmp=tempfile.mkdtemp(prefix="d2-real-retained-",dir=Path.home()/"AppData/Local/Temp")
        report["retainedSyntheticWorkspace"]=str(Path(tmp)/"volume"/"workspace")
        with guard(out/"thermal.jsonl"):
            root=Path(tmp).resolve();port=spare_port()
            with server(root,port,1) as (url,volume),service_client(url) as c:
                path=volume/"workspace";fixture=seed(c,path)
                (out/"fixture-expected.json").write_text(json.dumps(fixture,ensure_ascii=False,indent=1),"utf8")
                api=Maintenance(c,path)
                before_session=structural_tables(path)
                calendar_before=calendar_state(path)
                assert ok(c.get("/api/session"))["workspace"]["path"]==str(path)
                calendar_after=calendar_state(path);orig=structural_tables(path)
                session_delta=delta(before_session,orig)
                assert calendar_before=={"schema":None,"rows":[]} and calendar_after["rows"]==[] and calendar_after["schema"]
                assert session_delta=={"tables":["calendar"],"files":[],"database":[]}
                report["calendarInitializationControl"]={"before":calendar_before,"after":calendar_after,"delta":session_delta,"request":"GET /api/session without zone, before any D2 call"}
                write_log(out,"calendar-readiness-initialization-before-d2",**report["calendarInitializationControl"])
                state=api.state();assert not state.get("job") and not state.get("activeJob")
                api.settings(batch=32,cap=256,auto=False)
                job=api.start("full")
                paused=api.wait(job["id"],lambda row:row["status"]=="paused",timeout=360)
                assert paused["total"]==10_000 and paused["processed"]==256 and paused["unvisited"]==10_000-256
                cp=stop_stable(api,paused);write_log(out,"budget-paused-real",job=cp)
                report["pause"]=cp
                fp,_=inspection_storage(root/"settings")
                paused_work=observe_rows(fp,"d2_work_item",["job_id","ordinal","item_id","item_revision","status","reason"],where="job_id",args=(job["id"],))
                assert len(paused_work)==10000 and len({r["item_id"] for r in paused_work})==10000
                committed={r["item_id"]:r for r in paused_work if r["status"]!="pending"}
                assert len(committed)==256
                (out/"workset-paused-actual.json").write_text(json.dumps(paused_work,ensure_ascii=False),"utf8")
            # Actual owned backend terminated by real server context. Restart
            # same volume, new X-Session token, same durable job/cursor.
            with server(root,port,2) as (url,volume),service_client(url) as c:
                api=Maintenance(c,path);restored=checkpoint(api.job(job["id"]))
                assert restored["id"]==cp["id"] and restored["cursor"]==cp["cursor"] and restored["processed"]==cp["processed"] and restored["status"]=="paused"
                assert restored["worksetRevision"]==cp["worksetRevision"]
                fp,_=inspection_storage(root/"settings")
                resumed_work=observe_rows(fp,"d2_work_item",["job_id","ordinal","item_id","item_revision","status","reason"],where="job_id",args=(job["id"],))
                assert resumed_work==paused_work
                report["restart"]=restored;write_log(out,"cold-backend-resume-same-cursor",job=restored)
                api.settings(batch=128,cap=10000,auto=False)
                resumed=api.change(api.job(job["id"]),"resume");assert resumed["id"]==job["id"]
                complete=api.wait(job["id"],lambda row:row["status"]=="completed",timeout=600)
                assert complete["total"]==complete["processed"]==10000 and complete["scanned"]==9999 and complete["failed"]==1 and complete["skipped"]==0 and complete["unvisited"]==0
                full_work=observe_rows(fp,"d2_work_item",["job_id","ordinal","item_id","item_revision","status","reason"],where="job_id",args=(job["id"],))
                assert len(full_work)==10000 and len({r["item_id"] for r in full_work})==10000
                actual_ids={v["knowledgeId"] or v["noteId"] for v in fixture["entries"].values()}
                assert {r["item_id"] for r in full_work}==actual_ids
                byid={r["item_id"]:r for r in full_work}
                assert all(byid[k]==v for k,v in committed.items()),"already committed workset changed during resume"
                failed=[r for r in full_work if r["status"]=="failed"]
                assert len(failed)==1 and failed[0]["item_id"]==fixture["entries"]["10000"]["knowledgeId"],failed
                assert sum(r["status"]=="scanned" for r in full_work)==9999
                (out/"workset-complete-actual.json").write_text(json.dumps(full_work,ensure_ascii=False),"utf8")
                report["actualWorksetCoverage"]={"distinctIds":len(actual_ids),"stableCommitted":len(committed),"actualFailed":failed}
                report["complete"]=complete;write_log(out,"full-10000-canonical-actual",job=complete)
                ids=[fixture["entries"][str(i)]["knowledgeId"] or fixture["entries"][str(i)]["noteId"] for i in (201,9999)]
                pair=api.pair(*ids)
                expected_note=fixture["entries"]["201"]
                assert pair["status"]=="pending" and pair["kind"]=="cross-domain-reference" and pair["canPreview"]
                assert any(e["noteId"]==expected_note["noteId"] and e["sourceVersion"]==expected_note["sourceVersion"] for e in pair["evidence"])
                report["pair"]=pair;write_log(out,"explicit-201-9999-actual-relationship-candidate",suggestionId=pair["id"],endpoints=ids)
                # Suggestions are not official links, source changes or rewards.
                assert structural_tables(path)==orig,delta(orig,structural_tables(path))
                ignored=api.action(pair,"ignore")
                assert ignored["id"]==pair["id"] and ignored["status"]=="ignored"
                assert api.suggestion(pair["id"])["status"]=="ignored"
                report["ignore"]=ignored
                # Independent derived-store observation is read-only. It must
                # show real catalog/workset receipt schema. Exact per-item
                # worker fields are added once production scheduler contract freezes.
                fp,schema=inspection_storage(root/"settings")
                report["derivedStorageSchema"]=schema
                if "d2_catalog" in schema:
                    rows=observe_rows(fp,"d2_catalog",["id"])
                    assert len(rows)==10000 and len({r["id"] for r in rows})==10000
                    report["actualCatalogIds"]=len(rows)
                write_log(out,"actual-derived-catalog-observed",schema=schema)
            with server(root,port,3) as (url,volume),service_client(url) as c:
                api=Maintenance(c,path);assert api.suggestion(pair["id"])["status"]=="ignored"
                before=structural_tables(path)
                edit=edited_note(c,path,fixture);after_edit=structural_tables(path)
                report["explicitEditDiff"]=delta(before,after_edit)
                # Actual authored chain 203->202->201->9999. Changing the
                # final target requires transitive reverse dependent closure.
                expected={fixture["entries"]["9999"]["knowledgeId"],fixture["entries"]["201"]["knowledgeId"],fixture["entries"]["202"]["noteId"],fixture["entries"]["203"]["noteId"]}
                incremental=api.start("incremental")
                inc=api.wait(incremental["id"],lambda row:row["status"]=="completed",timeout=300)
                assert inc["total"]==inc["processed"]==len(expected),inc
                assert set(inc["affectedIds"])==expected,(expected,inc["affectedIds"])
                fp,_=inspection_storage(root/"settings")
                inc_rows=observe_rows(fp,"d2_work_item",["job_id","ordinal","item_id","item_revision","status","reason"],where="job_id",args=(incremental["id"],))
                assert {x["item_id"] for x in inc_rows}==expected and len(inc_rows)==len(expected)
                (out/"workset-incremental-actual.json").write_text(json.dumps(inc_rows,ensure_ascii=False),"utf8")
                report["incremental"]=inc;report["incrementalExpectedIds"]=sorted(expected)
                assert structural_tables(path)==after_edit,delta(after_edit,structural_tables(path))
                report["pairAfterSourceChange"]=api.suggestion(pair["id"])
                # Actual in-flight cancellation: use a small batch and bounded
                # workset. The worker may commit only prior batches before ack.
                api.settings(batch=16,cap=10000,auto=False)
                pending=api.start("full")
                pending=api.wait(pending["id"],lambda row:row["status"]=="running" and row["processed"]>0,timeout=180)
                cancelled=api.change(api.job(pending["id"]),"cancel")
                assert cancelled["status"]=="cancelled" and cancelled["processed"]<10000 and cancelled["unvisited"]>0
                report["cancel"]=stop_stable(api,cancelled)
                assert structural_tables(path)==after_edit
                write_log(out,"cancel-stopped-actual",job=report["cancel"])
                report["finalUsage"]=api.state()["usage"]
            # Record complete evidence without falsely claiming GUI results.
            report["sourceSnapshotsFormalDataUnchanged"]=True
        same_candidate(frozen,freeze());report["sameProductionHashes"]=True;report["status"]="passed"
    except BaseException as exc:report["failure"]=str(exc);raise
    finally:(out/"d2-api-result.json").write_text(json.dumps(report,ensure_ascii=False,indent=1),"utf8")
if __name__=="__main__":main()


