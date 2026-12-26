"""D3 real API, source-specific evidence, both-sided authority and restart."""
import argparse,json,tempfile
from pathlib import Path
from hashlib import sha256
from uuid import uuid4
from b1_browser import ROOT,server,spare_port
from d1_browser_guard import guard
from d34_cpu_guard import guard as cpu_only_guard
from d1_browser_feedback import dist_fingerprint
from d34_snapshot import freeze,same_candidate
from d2_api_helpers import Maintenance,service_client
from d2_provenance_fixture import create,C3
from d2_provenance_api import canonical_for
from d2_fixture import ok
from d3_core_fixture import D3
from c3_browser import structural_tables,delta

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--cpu-only",action="store_true");a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/D3").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False);frozen=freeze();(out/"candidate-inputs.json").write_text(json.dumps(frozen,indent=1,ensure_ascii=False),"utf8")
    report={"status":"failed","indexSHA256":a.index_sha256,"scope":"Isolated true product API; no actual paid calls."}
    root=Path(tempfile.mkdtemp(prefix="d3-real-retained-",dir=Path.home()/"AppData/Local/Temp"));port=spare_port();report["retainedSyntheticRoot"]=str(root)
    try:
        with (cpu_only_guard if a.cpu_only else guard)(out/"thermal.jsonl"):
            with server(root,port,1) as (url,volume),service_client(url) as c:
                path=volume/"workspace";f=create(c,path);d=D3(c,path);m=Maintenance(c,path)
                ensure=ok(c.get("/api/session"));assert ensure["workspace"]["path"]==str(path)
                baseline=structural_tables(path)
                m.settings(batch=8,cap=500,auto=False)
                job=m.start("full");report["inspection"]=m.wait(job["id"],lambda x:x["status"]=="completed",timeout=120)
                aid=canonical_for(c,path,f["originalA"]["id"]);cid=canonical_for(c,path,f["unknownC"]["id"]);bid=canonical_for(c,path,f["right"]["id"])
                candidate=m.pair(aid,bid);rejected=m.pair(cid,bid)
                ignored=m.action(rejected,"ignore");assert ignored["status"]=="ignored"
                assert structural_tables(path)==baseline,delta(baseline,structural_tables(path))
                report["ignored"]=ignored;report["candidate"]=candidate
                report["authorityAndUndo"]=d.authority_and_undo(f)
                report["withdrawRestore"]=d.explicit_withdraw_restore(f)
                assert m.suggestion(rejected["id"])["status"]=="ignored"
                # Preserve actual stable same-version refusal across clean backend.
                assert d.effective(f["relation"])
                before_restart=structural_tables(path)
                (out/"fixture-identities.json").write_text(json.dumps({"fixture":f,"ignored":ignored},indent=1,ensure_ascii=False),"utf8")
            with server(root,port,2) as (url,volume),service_client(url) as c:
                d=D3(c,path);m=Maintenance(c,path)
                assert d.effective(f["relation"]) and not d.effective(report["authorityAndUndo"]["relationId"])
                same=m.suggestion(rejected["id"]);assert same["id"]==ignored["id"] and same["status"]=="ignored" and same["revision"]==ignored["revision"]
                assert structural_tables(path)==before_restart,delta(before_restart,structural_tables(path))
                report["trueRestart"]={"relation":d.relation(f["relation"])["id"],"ignoredId":same["id"],"ignoredRevision":same["revision"],"rollbackStillAbsent":True}
                # Actual external permanent removal of a synthetic source file.
                # This is confined to owned fixture directory, not personal files.
                a_note=f["originalA"];folder=path/"knowledge";sources=[p for p in folder.rglob("*.md") if "node_id: "+a_note["id"] in p.read_text("utf8")]
                assert len(sources)==1 and sources[0].resolve().is_relative_to(folder.resolve())
                before_delete=structural_tables(path);deleted_sha=sha256(sources[0].read_bytes()).hexdigest();assert deleted_sha==a_note["expected_version"]
                sources[0].unlink()
                after_delete=structural_tables(path);diff=delta(before_delete,after_delete)
                assert len(diff["files"])==1 and not diff["tables"] and not diff["database"],diff
                relation=d.relation(f["relation"]);assert relation["id"]==f["relation"] and relation["status"]=="pending" and not d.effective(f["relation"])
                assert all(not e["valid"] and not e["excerpt"] for e in relation["evidence"] if e["noteId"]==a_note["id"])
                old=c.get("/api/v2/library/note/"+a_note["id"],params=d.q)
                assert old.status_code>=400
                report["sourceRemoval"]={"deletedSHA256":deleted_sha,"diff":diff,"currentReadStatus":old.status_code,"stableRelationPending":True,"excerptEmpty":True}
                report["usage"]=m.state()["usage"];assert structural_tables(path)==after_delete
            same_candidate(frozen,freeze());report["sameProductionHashes"]=True;report["status"]="passed"
    except BaseException as exc:report["failure"]=str(exc);raise
    finally:(out/"d3-api-result.json").write_text(json.dumps(report,indent=1,ensure_ascii=False),"utf8")
if __name__=="__main__":main()


