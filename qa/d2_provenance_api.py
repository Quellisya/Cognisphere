"""Actual D2/C3 source-version expiry and independent evidence API check.

Isolated small fixture; no model, no personal knowledge, no direct DB insert.
Run only after frozen candidate and root's CPU clearance.
"""
from __future__ import annotations
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import argparse,json
from b1_browser import ROOT,server,spare_port
from c3_browser import structural_tables,delta
from d2_snapshot import freeze,same_candidate
from d1_browser_feedback import dist_fingerprint
from d1_browser_guard import guard
from d2_provenance_fixture import create,withdraw_source,C3,CLAIM,X
from d2_api_helpers import Maintenance,service_client
from d2_fixture import ok

def canonical_for(client,path,note_id):
    snapshots=ok(client.get("/api/v2/surface/navigation",params={"path":str(path)}))
    return next(x["knowledgeId"] for x in snapshots["plots"] if x["noteId"]==note_id)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/D2").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False);frozen=freeze();(out/"candidate-inputs.json").write_text(json.dumps(frozen,ensure_ascii=False,indent=1),"utf8")
    report={"status":"failed","scope":"Actual local D2 source/C3 preview coupling, separate synthetic provenance fixture; no creator signoff.","indexSHA256":a.index_sha256}
    try:
        with TemporaryDirectory(prefix="d2-prov-",dir=Path.home()/"AppData/Local/Temp") as td,guard(out/"thermal.jsonl"):
            root=Path(td);port=spare_port()
            with server(root,port,1) as (url,volume),service_client(url) as c:
                path=volume/"workspace";fixture=create(c,path)
                api=Maintenance(c,path);original=structural_tables(path)
                api.settings(batch=8,cap=1000,auto=False)
                job=api.start("full");complete=api.wait(job["id"],lambda x:x["status"]=="completed",timeout=120)
                assert complete["total"]==15 and complete["processed"]==15,(complete,fixture["relation"])
                aid=canonical_for(c,path,fixture["originalA"]["id"]);cid=canonical_for(c,path,fixture["unknownC"]["id"]);rid=canonical_for(c,path,fixture["right"]["id"])
                active=api.pair(aid,rid);unknown=api.pair(cid,rid)
                assert unknown["evidence"] and all(x.get("independence")!="independent" for x in unknown["evidence"])
                denied=c.post("/api/v2/maintenance/suggestions/"+unknown["id"]+"/preview",json={"path":str(path),"expectedRevision":unknown["revision"],"relationKind":"应用"})
                assert denied.status_code==422
                assert structural_tables(path)==original,delta(original,structural_tables(path))
                # Verify D2 passes through the real C3 preview; approval never
                # happens here. Use an actual, precise original A fragment.
                a_note=fixture["originalA"];frag="原始 A 的独立合成观测 X：在明示条件 X 下数据得到复用。"
                old=api.post("/suggestions/"+active["id"]+"/preview",expectedRevision=active["revision"],relationKind="应用",
                    claim=CLAIM,conditions=X,noteId=a_note["id"],sourceVersion=a_note["expected_version"],
                    offset=a_note["body"].index(frag),length=len(frag),confirmOriginal=True)
                assert old["proposalId"] and old["suggestionId"]==active["id"]
                baseline=structural_tables(path)
                report["oldApproval"]={"proposalId":old["proposalId"],"version":old["version"],"suggestionId":active["id"]}
                report["beforeProof"]=fixture["before"]
                withdrawal=withdraw_source(c,path,fixture)
                report["withdrawal"]=withdrawal
                after=structural_tables(path);report["explicitSourceEditDiff"]=delta(baseline,after)
                stale=api.suggestion(active["id"]);assert stale["status"]=="expired" and not stale["canPreview"] and not stale["evidence"]
                approval=c.post(C3+"/"+old["proposalId"]+"/confirm",json={"path":str(path),"version":old["version"],"requestKey":str(uuid4())})
                assert approval.status_code in (409,422),approval.text
                assert structural_tables(path)==after
                report["staleSuggestion"]=stale;report["oldApprovalRejected"]={"status":approval.status_code,"detail":approval.json().get("detail")}
                inc=api.start("incremental");result=api.wait(inc["id"],lambda x:x["status"]=="completed",timeout=120)
                review=api.query(kind="evidence-review",endpointId=canonical_for(c,path,fixture["left"]["id"]),limit=100)["items"]
                assert any(x.get("relationId")==fixture["relation"] for x in review),review
                report["incremental"]=result;report["realReviewSuggestions"]=review
                assert structural_tables(path)==after,delta(after,structural_tables(path))
                report["usage"]=api.state()["usage"]
        same_candidate(frozen,freeze());report["sameProductionHashes"]=True;report["status"]="passed"
    except BaseException as exc:report["failure"]=str(exc);raise
    finally:(out/"d2-provenance-result.json").write_text(json.dumps(report,ensure_ascii=False,indent=1),"utf8")
if __name__=="__main__":main()

