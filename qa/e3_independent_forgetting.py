"""Narrow JR95 contrast: synthetic clock advances 21 days, actual failed review
does not invalidate independently verified task or historical completed goal.
No DB mutations or new real providers. This is not full E6 scoring acceptance."""
from pathlib import Path
from uuid import uuid4
from datetime import date,timedelta
import argparse,json,time,threading,_thread
from contextlib import contextmanager
from d1_browser_guard import cpu_times,sample
from d34_cpu_guard import cpu_percent
from b1_browser import ROOT,spare_port
from d34_cpu_guard import guard
from d2_api_helpers import service_client
from d4_fixture import D4
from g3_rework_fixture import historical_server
from s10_protocol_fixture import provider,Exchange
from e1_actual_api import mutate,G,P
from e3_independent_api import freeze,same_candidate

@contextmanager
def recent_guard(log,proof):
    """Reuse the immediately completed independent browser admission windows.
    One narrow legacy CPU-only API check; no new browser or GPU rendering.
    """
    source=proof.resolve()
    assert source.is_relative_to((ROOT/"docs/v2r/evidence/E3").resolve())
    assert 0<=time.time()-source.stat().st_mtime<300,"Prior thermal release stale"
    rows=[json.loads(line) for line in source.read_text("utf8").splitlines()]
    windows={r["window"]:r["cpuPercent"] for r in rows if "window" in r and "cpuPercent" in r}
    assert set(windows)=={1,2} and max(windows.values())<30
    assert all(dev["celsius"]<=60 for r in rows for dev in r.get("devices",[]))
    admit=cpu_times();time.sleep(3);pct=cpu_percent(admit,cpu_times());devices=sample()
    assert pct<30 and all(d["celsius"]<=60 for d in devices)
    stop=threading.Event();failure=[];start=time.monotonic()
    with log.open("x",encoding="utf8",buffering=1) as out:
        def write(**kw):out.write(json.dumps(dict(elapsed=round(time.monotonic()-start,3),mode="CPU-only narrow sequential continuation",**kw))+"\n")
        write(priorThermalPath=source.relative_to(ROOT).as_posix(),priorWindows=windows,currentCpuPercent=pct,devices=devices)
        def watch():
            prior=cpu_times();busy=0
            while not stop.is_set():
                try:
                    gpu=sample();now=cpu_times();pct=cpu_percent(prior,now);prior=now
                    write(active=True,devices=gpu,cpuPercent=pct)
                    if any(g["celsius"]>=78 for g in gpu):raise RuntimeError("CPU-only thermal pre-stop")
                    busy=busy+1 if pct>=45 else 0
                    if busy>=5:raise RuntimeError("CPU-only sustained extra load pre-stop")
                except Exception as exc:
                    failure.append(str(exc));write(stopped=str(exc));_thread.interrupt_main();return
                stop.wait(1)
        worker=threading.Thread(target=watch,daemon=True);worker.start()
        try:yield
        finally:
            stop.set();worker.join(6)
            if failure:raise RuntimeError(failure[0])

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--prior",type=Path,required=True);ap.add_argument("--reuse-thermal",type=Path);a=ap.parse_args()
    out=a.output.resolve();prior=a.prior.resolve();base=(ROOT/"docs/v2r/evidence/E3").resolve();assert out.is_relative_to(base) and prior.is_relative_to(base)
    raw=json.loads((prior/"e3-independent-api-result.json").read_text("utf8"));assert raw["status"]=="passed"
    root=Path(raw["retainedSyntheticRoot"]);assert root.name.startswith("e3-independent-")
    f=json.loads((prior/"fixture-identities.json").read_text("utf8"));out.mkdir(parents=True,exist_ok=False)
    report={"status":"failed","scope":"ordinary failure contrast only; 21-day synthetic clock; no E6 certification"}
    cand=freeze()
    try:
        attempt=max(int(x.stem.split("-")[-1]) for x in root.glob("server-*.log"))+1
        with (recent_guard(out/"thermal.jsonl",a.reuse_thermal) if a.reuse_thermal else guard(out/"thermal.jsonl")),historical_server(root,spare_port(),attempt) as (url,vol,clock),service_client(url) as c:
            d=D4(c,vol/"workspace");kid=f["plots"]["cache"]["knowledgeId"];tid=f["priorTask"]["id"]
            goal=mutate(d,"create",draft={"types":["知识"],"scope":"E3 synthetic ordinary forgetting independent mastery","deadline":str(date.today()+timedelta(days=60)),
              "outcome":"Synthetic evidence condition remains historically valid","dayBudgetMinutes":30,"restDays":[],"conditionMode":"all",
              "conditions":[{"kind":"independent-criterion","label":"previously passed application criterion","operator":"verified","knowledgeId":kid,"taskId":tid,"criterionIndex":1}],
              "stageRecords":[{"title":f["plots"]["cache"]["name"],"knowledgeId":kid}]})
            done=mutate(d,"record-completion",goal)
            assert done["state"]=="completed" and done["currentStatus"]=="met"
            initial=d.get("/api/v1/tasks/"+tid+"/verification")
            plot=d.plot(f["plots"]["cache"]["planetId"],f["notes"]["cache"]["id"])
            clock.write_text("21","utf8")
            try:
                before_contrib=d.get("/api/v1/contributions");before_plan=d.get(P)
                due=d.get("/api/v1/echoes")["due"]
                unit=next(x for x in due if x.get("body_id")==kid and x["dimension"]=="应用")
                with provider(Exchange("user",reply={"score":0,"confidence":"high","critical_error":True,"sufficient":True,"reason":"Synthetic ordinary forgetting failure only"}),model="S10-owned-synthetic") as (trace,endpoint):
                    req={"cycle":unit["cycle"],"answer":"Synthetic ordinary forgotten answer","hinted":False,"endpoint":endpoint,"model":trace.expected_model}
                    result=d.post("/api/v1/echoes/"+unit["id"],**req)
                    assert result["event"]["result"]=="关键失败" and len(trace.calls)==1 and not trace.errors
                    assert d.raw("/api/v1/echoes/"+unit["id"],**req).status_code>=400 and len(trace.calls)==1
                after=next(x for x in d.get(G)["goals"] if x["id"]==done["id"])
                after_plot=d.plot(f["plots"]["cache"]["planetId"],f["notes"]["cache"]["id"])
                assert after["state"]=="completed" and after["currentStatus"]=="met" and after["history"]==done["history"]
                assert d.get("/api/v1/tasks/"+tid+"/verification")==initial and d.get("/api/v1/contributions")==before_contrib
                assert plot["stage"]==after_plot["stage"] and plot["status"]==after_plot["status"]
                assert d.get(P)==before_plan
                assert raw["cliIndependentTask"]["current"]["currentStatus"]=="needs-evidence"
                report.update(event=result["event"],actualHistoricalGoal=after,taskEvidenceUnchanged=True,contributionUnchanged=True,
                  actualCoreStageUnchanged=True,planUnchanged=True,correctionCurrentStatus=raw["cliIndependentTask"]["current"]["currentStatus"])
            finally:clock.write_text("0","utf8")
        same_candidate(cand,freeze());report["status"]="passed"
    except BaseException as exc:report["failure"]=repr(exc);raise
    finally:(out/"e3-ordinary-forgetting-contrast.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
if __name__=="__main__":main()

