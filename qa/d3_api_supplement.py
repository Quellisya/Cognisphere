"""Continue preserved owned R02 synthetic fixture after permissions were intentionally
changed (old rejected suggestion correctly expired). Same-version rejection
is independently re-recorded after current authorization settles."""
import argparse,json
from pathlib import Path
from hashlib import sha256
from b1_browser import ROOT,server,spare_port
from d34_cpu_guard import guard
from d1_browser_feedback import dist_fingerprint
from d34_snapshot import freeze,same_candidate
from d2_api_helpers import service_client,Maintenance
from d3_core_fixture import D3
from c3_browser import structural_tables,delta

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--prior",type=Path,required=True);ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/D3").resolve()) and dist_fingerprint()==a.index_sha256
    prior=a.prior.resolve();assert prior.is_relative_to((ROOT/"docs/v2r/evidence/D3").resolve())
    old=json.loads(prior.read_text("utf8"));assert old["status"]=="failed" and old["indexSHA256"]==a.index_sha256
    root=Path(old["retainedSyntheticRoot"]).resolve();assert root.name.startswith("d3-real-retained-") and root.is_relative_to((Path.home()/"AppData/Local/Temp").resolve())
    path=root/"volume"/"workspace";assert path.is_dir()
    out.mkdir(parents=True,exist_ok=False);frozen=freeze();(out/"candidate-inputs.json").write_text(json.dumps(frozen,indent=1,ensure_ascii=False),"utf8")
    report={"status":"failed","indexSHA256":a.index_sha256,"prior":prior.relative_to(ROOT).as_posix(),"priorSHA256":sha256(prior.read_bytes()).hexdigest(),"retainedSyntheticRoot":str(root)}
    port=spare_port();rid=old["withdrawRestore"]["restored"]["id"]
    try:
        with guard(out/"thermal.jsonl"):
            with server(root,port,2) as (_,volume),service_client(_) as c:
                d=D3(c,path);m=Maintenance(c,path)
                assert d.effective(rid) and not d.effective(old["authorityAndUndo"]["relationId"])
                # The old rejected revision was correctly invalidated by policy
                # changes, not automatically reopened as the same old version.
                previous=m.suggestion(old["ignored"]["id"])
                assert previous["id"]==old["ignored"]["id"] and previous["revision"]>old["ignored"]["revision"] and previous["status"]=="expired"
                report["previousRefusedScopeChanged"]=previous
                stable=structural_tables(path)
                job=m.start("full");report["actualFreshScan"]=m.wait(job["id"],lambda x:x["status"]=="completed",timeout=120)
                source,target=old["ignored"]["endpoints"];candidate=m.pair(source["id"],target["id"])
                assert candidate["status"]=="pending" and candidate["revision"]>old["ignored"]["revision"] and candidate["id"]==old["ignored"]["id"],candidate
                same=m.action(candidate,"ignore");assert same["status"]=="ignored"
                assert m.suggestion(same["id"])["status"]=="ignored"
                assert structural_tables(path)==stable,delta(stable,structural_tables(path))
                report["currentIgnored"]=same
            with server(root,port,3) as (url,volume),service_client(url) as c:
                d=D3(c,path);m=Maintenance(c,path)
                same_again=m.suggestion(same["id"]);assert same_again["id"]==same["id"] and same_again["revision"]==same["revision"] and same_again["status"]=="ignored"
                assert not any(x["id"]==same["id"] for x in m.query(status="pending",limit=100)["items"])
                assert d.effective(rid) and not d.effective(old["authorityAndUndo"]["relationId"])
                assert structural_tables(path)==stable
                report["trueRestart"]={"sameId":same_again["id"],"sameVersion":same_again["revision"],"stillIgnored":True,"priorScopedUndoRemains":True}
                aid=old["candidate"]["details"]["sourceNoteId"]
                source=d.get("/api/v2/library/note/"+aid)["note"]
                folder=path/"knowledge";files=[p for p in folder.rglob("*.md") if "node_id: "+aid in p.read_text("utf8")]
                assert len(files)==1 and files[0].resolve().is_relative_to(folder.resolve())
                before_delete=structural_tables(path);h=sha256(files[0].read_bytes()).hexdigest();assert h==source["expected_version"]
                files[0].unlink();after_delete=structural_tables(path);diff=delta(before_delete,after_delete)
                assert len(diff["files"])==1 and not diff["tables"] and not diff["database"]
                relation=d.relation(rid);assert relation["id"]==rid and relation["status"]=="pending" and not d.effective(rid)
                assert all(not e["valid"] and not e["excerpt"] for e in relation["evidence"] if e["noteId"]==aid)
                old_read=c.get("/api/v2/library/note/"+aid,params=d.q)
                assert old_read.status_code>=400
                assert structural_tables(path)==after_delete
                report["sourceDeletion"]={"actualDeletedSHA256":h,"formalDiff":diff,"originalReadStatus":old_read.status_code,"stableRelation":rid,"relationPending":True,"effectiveInferenceRemoved":True,"noRevivedExcerpt":True}
                report["usage"]=m.state()["usage"]
            same_candidate(frozen,freeze());report["status"]="passed";report["sameProductionHashes"]=True
    except BaseException as exc:report["failure"]=str(exc);raise
    finally:(out/"d3-api-supplement-result.json").write_text(json.dumps(report,indent=1,ensure_ascii=False),"utf8")
if __name__=="__main__":main()

