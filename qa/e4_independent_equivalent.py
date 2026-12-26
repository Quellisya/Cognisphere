"""Narrow actual E4 JR98 equivalent independent practice, same artifact project.
No user credentials or real paid CLI. Reuse already validated synthetic root."""
import argparse,json
from pathlib import Path
from uuid import uuid4
from contextlib import contextmanager
import time,threading,_thread
from d1_browser_guard import cpu_times,sample
from d34_cpu_guard import cpu_percent
from b1_browser import ROOT
from d34_cpu_guard import guard
from d2_api_helpers import service_client
from d4_fixture import D4
from e4_independent_fixture import Project,profile,EVAL
from e4_independent_api import cli_server,freeze,item_by,CONCLUSION,CONDITIONS

@contextmanager
def continuation_guard(log,previous):
    # Same exclusive window immediately after admitted browser. Preserve
    # actual dynamic watcher and equivalent thresholds; fail if evidence stale.
    assert previous.is_file() and time.time()-previous.stat().st_mtime<120
    snapshots=[json.loads(x) for x in previous.read_text("utf8").splitlines()]
    assert any(x.get("window")==2 and x.get("cpuPercent",100)<30 for x in snapshots)
    assert not any("stopped" in x for x in snapshots)
    prior=cpu_times();time.sleep(2);pct=cpu_percent(prior,cpu_times())
    assert pct<30 and all(x["celsius"]<=60 for x in sample())
    stop=threading.Event();fail=[]
    with log.open("x",encoding="utf8",buffering=1) as out:
        def observe():
            prior=cpu_times();busy=0
            while not stop.wait(1):
                try:
                    g=sample();now=cpu_times();pct=cpu_percent(prior,now);prior=now
                    out.write(json.dumps({"actualContinuation":True,"devices":g,"cpuPercent":pct})+"\n")
                    if any(x["celsius"]>=78 for x in g):raise RuntimeError("thermal pre-stop")
                    busy=busy+1 if pct>=45 else 0
                    if busy>=5:raise RuntimeError("sustained extra CPU load")
                except Exception as exc:fail.append(repr(exc));_thread.interrupt_main();return
        runner=threading.Thread(target=observe,daemon=True);runner.start()
        try:yield
        finally:
            stop.set();runner.join(6)
            if fail:raise RuntimeError(fail[0])

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--prior",type=Path,required=True);ap.add_argument("--manifest-sha256",required=True);ap.add_argument("--already-admitted",action="store_true");a=ap.parse_args()
    base=(ROOT/"docs/v2r/evidence/E4").resolve();out=a.output.resolve();prior=a.prior.resolve();assert out.is_relative_to(base) and prior.is_relative_to(base)
    raw=json.loads((prior/"e4-independent-api-result.json").read_text("utf8"));assert raw["status"]=="passed"
    root=Path(raw["retainedSyntheticRoot"]);assert root.name.startswith("e4-independent-")
    f=json.loads((prior/"fixture-identities.json").read_text("utf8"));out.mkdir(parents=True,exist_ok=False)
    original=freeze(a.manifest_sha256);report={"status":"failed","scope":"JR98 real synthetic equivalent-task narrow follow-up; not another real account"}
    try:
        attempt=max(int(x.stem.split("-")[-1]) for x in root.glob("server-*.log"))+1
        with (continuation_guard(out/"thermal.jsonl",base/"r01-independent-browser"/"thermal.jsonl") if a.already_admitted else guard(out/"thermal.jsonl")),cli_server(root,attempt) as (url,vol),service_client(url) as c:
            d=D4(c,vol/"workspace");p=Project(d);p.id=raw["projectId"]
            before=p.detail();v=next(x for x in before["versions"] if x["label"]=="new-v2")
            assert v["team"] and v["personalContribution"]
            proof=item_by(p,"Implement independent disjoint index test");assert proof["verification"]["status"]=="verified"
            ledger=d.get("/api/v1/contributions")
            spec=dict(knowledgeId=f["plots"]["validation"]["knowledgeId"],kind="practice",
                      criterion={"dimension":"应用","standard":"Complete a separate equivalent independent disjoint-index implementation"},
                      classification="new",conclusionKey=CONCLUSION,conditions=CONDITIONS,
                      claimIds=[],practiceMode="equivalent-task")
            pre=p.preview("/items/preview",versionId=v["id"],items=[spec]);p.mutate("/items/confirm",previewToken=pre["previewToken"],selectedIds=[pre["items"][0]["selectionId"]])
            item=item_by(p,spec["criterion"]["standard"]);assert item["verification"]["status"]=="pending" and item["practiceMode"]=="equivalent-task"
            assert d.get("/api/v1/contributions")==ledger
            route=EVAL+item["taskId"];state=d.get(route);assert state["provider"]["mode"]=="skip"
            cli={"provider":"codex","model":"fixture-model","galaxyIds":[f["galaxy"]],"allowPaid":True,"allowSubscriptionQuota":True}
            q=d.post(route+"/turn",revision=state["state"]["revision"],action="ask",requestKey=str(uuid4()),expectedProfileInstanceId=profile(d),cli=cli,includeArtifact=False)
            req=dict(revision=q["state"]["revision"],action="answer",requestKey=str(uuid4()),expectedProfileInstanceId=profile(d),cli=cli,includeArtifact=False,
                     answer="Owned synthetic independently implemented equivalent index test; no team artifact submitted.",mode="独立")
            result=d.post(route+"/turn",**req);assert result["state"]["history"][-1]["passed"]
            assert d.post(route+"/turn",**req)["replayed"]
            after=p.detail();actual=item_by(p,spec["criterion"]["standard"])
            assert actual["verification"]["status"]=="verified" and actual["verification"]["receiptId"]==result["receiptId"]
            assert before["id"]==after["id"] and before["versions"]==after["versions"] and before["artifacts"]==after["artifacts"] and before["claims"]==after["claims"]
            assert item_by(p,"Implement independent disjoint index test")==proof
            assert d.get("/api/v1/contributions")==ledger
            report.update(item=actual,originalPracticeProofUnchanged=True,projectVersionDeclarationUnchanged=True,noDuplicateContribution=True,
                          actualReceipt=result["receiptId"],usage=result["usage"])
        assert original==freeze(a.manifest_sha256);report["status"]="passed"
    except BaseException as exc:report["failure"]=repr(exc);raise
    finally:(out/"e4-jr98-equivalent-practice.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
if __name__=="__main__":main()

