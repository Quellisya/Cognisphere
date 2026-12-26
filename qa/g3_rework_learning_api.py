"""G3 rework genuine local learning-state and model-profile API verification.
Synthetic workspace only; no real keys, no paid or external request."""
import argparse,json,tempfile
from pathlib import Path
from uuid import uuid4
from http.server import ThreadingHTTPServer
from threading import Thread
from b1_browser import ROOT,spare_port
from d1_browser_guard import guard
from d34_cpu_guard import guard as cpu_only_guard
from d1_browser_feedback import dist_fingerprint
from g3_rework_snapshot import freeze,same_candidate
from g3_rework_fixture import historical_server,seed
from d2_api_helpers import service_client,Maintenance
from d2_fixture import ok
from c3_browser import structural_tables,delta
from g2_manual import FixtureProvider

GUIDE="/api/v2/guide"

def verify_learning(c,path,f):
    q={"path":str(path)}
    def get(pid=None):
        params={**q,**({"plotId":pid} if pid else {})}
        return ok(c.get("/api/v2/learning-overview",params=params))
    before=structural_tables(path)
    a=get(f["plots"]["cache"]["id"]);m=get(f["plots"]["matrix"]["id"]);v=get(f["plots"]["vm"]["id"]);i=get(f["plots"]["io"]["id"])
    assert a["growth"]["knowledge"]==5 and a["growth"]["pending"]==3 and a["growth"]["construction"]==2
    assert a["growth"]["townThreshold"] is None and a["growth"]["resourceBalance"] is None
    assert a["prosperity"]["verifiedKnowledge"]==2 and a["prosperity"]["totalKnowledge"]==5 and a["prosperity"]["officialScore"] is None
    rows={r["knowledgeId"]:r for r in a["prosperity"]["knowledgeRows"]}
    assert len(rows)==a["prosperity"]["knowledgeRowsTotal"]==5 and all(r["officialScore"] is None for r in rows.values())
    actual=lambda name:rows[f["plots"][name]["knowledgeId"]]
    assert actual("matrix")["state"]=="unlocked" and actual("matrix")["overdue"] is True
    assert actual("cache")["state"]=="unlocked" and actual("cache")["overdue"] is False
    assert actual("vm")["state"]=="pending" and actual("vm")["remainingCriteria"]==1
    assert actual("io")["state"]=="pending" and actual("io")["review"]["knownUnits"]==0 and actual("io")["overdue"] is None
    assert a["learning"]["recentDays"]==7
    assert a["learning"]["recentCompletedVerifiedTasks"]==1
    assert a["learning"]["verificationAnswers"]==3 and a["learning"]["independentPassedAnswers"]==3
    assert a["learning"]["overdueReviewCount"]==2 and a["learning"]["reviewDueCount"]==2
    assert all(x["knowledgeId"]==f["plots"]["matrix"]["knowledgeId"] and x["overdue"] for x in a["learning"]["dueReviews"])
    assert a["target"]["state"]=="unlocked" and a["target"]["remainingIndependentTasks"]==0
    assert m["target"]["state"]=="unlocked"
    assert v["target"]["state"]=="pending" and v["target"]["qualifiedTaskCount"]==0 and v["target"]["remainingIndependentTasks"]==1
    assert v["target"]["nextAction"]=="open-verification"
    assert v["target"]["verificationTasks"][0]["id"]==f["partialTask"]["id"] and v["target"]["verificationTasks"][0]["qualifiedCriteria"]==1 and v["target"]["verificationTasks"][0]["remainingCriteria"]==1
    assert i["target"]["state"]=="pending" and i["target"]["nextAction"]=="create-verification" and i["target"]["remainingIndependentTasks"]==1
    stale=c.get("/api/v2/learning-overview",params={"path":str(path.parent/"not-our-workspace")});assert stale.status_code==409
    unknown=c.get("/api/v2/learning-overview",params={**q,"plotId":"missing-synthetic-plot"});assert unknown.status_code==404
    assert structural_tables(path)==before,delta(before,structural_tables(path))
    return {"recent":a,"old":m,"partial":v,"notStarted":i,"pathRejected":stale.status_code,"missingRejected":unknown.status_code,"zeroBusinessWrite":True}

def verify_profiles(c,path):
    q={"path":str(path)}
    def current():return ok(c.get(GUIDE+"/settings",params=q))
    def save(**fields):return ok(c.put(GUIDE+"/settings",json={**q,"expectedRevision":current()["revision"],**fields}))
    initial=current();assert initial["mode"]=="skip" and not initial["configured"]
    before=structural_tables(path)
    # Demonstrate actual online profile can be configured with a dummy key;
    # no endpoint invocation. Deliberately not real provider or real paid call.
    marker="DUMMY-SYNTHETIC-NOT-A-REAL-KEY-"+uuid4().hex
    online=save(mode="online",address="https://example.invalid/v1",model="qa-unreachable",key=marker)
    assert online["mode"]=="online" and online["configured"] and online["onlineConfigured"] and marker not in json.dumps(online)
    denied=c.post(GUIDE+"/test",json={**q,"kind":"connection","allowPaid":False});assert denied.status_code==403
    assert marker not in denied.text and marker not in json.dumps(current())
    cleared=save(mode="skip",clearKey=True);assert not cleared["onlineConfigured"]
    # Real provider-compatible local HTTP protocol, actual connection tests and
    # user-triggered ordinary chat. Response is synthetic, not provider claims.
    with ThreadingHTTPServer(("127.0.0.1",0),FixtureProvider) as supplier:
        supplier.calls=0;worker=Thread(target=supplier.serve_forever,daemon=True);worker.start()
        try:
            endpoint="http://127.0.0.1:"+str(supplier.server_port)+"/v1"
            local=save(mode="local",endpoint=endpoint,model="G3-ACTUAL-SYNTHETIC")
            assert local["configured"] and local["endpoint"]==endpoint and supplier.calls==0
            connected=ok(c.post(GUIDE+"/test",json={**q,"kind":"connection","allowPaid":False}));assert connected["status"]=="ok" and supplier.calls==1
            tools=ok(c.post(GUIDE+"/test",json={**q,"kind":"native-tools","allowPaid":False}));assert tools["status"]=="supported" and supplier.calls==2
            reply=ok(c.post(GUIDE+"/chat",json={**q,"prompt":"请给出合成学习建议，不执行任何写入。","allowPaid":False}))
            assert reply["reply"] and supplier.calls==3 and not reply.get("toolReceipt")
            assert current()["mode"]=="local"
            save(mode="skip",clearKey=True)
            assert current()["mode"]=="skip" and not current()["configured"] and not current()["onlineConfigured"]
        finally:supplier.shutdown();worker.join(5)
    assert structural_tables(path)==before,delta(before,structural_tables(path))
    return {"onlineDummyConfigAccepted":True,"noKeyEcho":True,"paidWithoutConsentRejected":denied.status_code,
            "localConfiguration":local,"actualConnection":connected,"actualNativeTools":tools,"actualOrdinaryReply":reply["reply"],
            "localSyntheticCalls":3,"paidExternalCalls":0,"zeroBusinessWrite":True}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--cpu-only",action="store_true");a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/G3").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False);frozen=freeze();(out/"candidate-inputs.json").write_text(json.dumps(frozen,ensure_ascii=False,indent=1),"utf8")
    report={"status":"failed","indexSHA256":a.index_sha256,"scope":"Real API isolated synthetic state and profile, no real key, no external provider"}
    root=Path(tempfile.mkdtemp(prefix="g3-rework-retained-",dir=Path.home()/"AppData/Local/Temp"));port=spare_port();report["retainedSyntheticRoot"]=str(root)
    try:
        with (cpu_only_guard if a.cpu_only else guard)(out/"thermal.jsonl"),historical_server(root,port,1) as (url,vol,clock),service_client(url) as c:
            path=vol/"workspace";f=seed(c,path,clock);(out/"fixture-identities.json").write_text(json.dumps(f,ensure_ascii=False,indent=1),"utf8")
            # The old /session readiness lazily creates the calendar schema; do
            # this prior to all strict learning/profile no-write comparisons.
            assert ok(c.get("/api/session"))["workspace"]["path"]==str(path)
            report["learning"]=verify_learning(c,path,f);report["profiles"]=verify_profiles(c,path)
        same_candidate(frozen,freeze());report["status"]="passed";report["sameProductionHashes"]=True
    except BaseException as exc:report["failure"]=str(exc);raise
    finally:(out/"g3-learning-api-result.json").write_text(json.dumps(report,ensure_ascii=False,indent=1),"utf8")
if __name__=="__main__":main()



