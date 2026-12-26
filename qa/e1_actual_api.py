"""Independent real E1 goal/plan/assessment API against frozen actual server.
No direct DB seeding; all data from actual visible product APIs; synthetic local only.
"""
import argparse,json,tempfile
from pathlib import Path
from uuid import uuid4
from datetime import date,timedelta
from b1_browser import ROOT,spare_port
from d1_browser_guard import guard
from d34_cpu_guard import guard as cpu_guard
from d1_browser_feedback import dist_fingerprint
from c3_browser import structural_tables,delta
from d2_fixture import ok
from d2_api_helpers import service_client
from d4_fixture import D4
from g3_rework_fixture import historical_server
from e1_fixture import seed_knowledge
from s10_protocol_fixture import provider,Exchange
from g3_rework_snapshot import freeze,same_candidate

G="/api/v2/learning/goals"
P="/api/v2/learning/plan"

def protected(d):
    # Exact unrelated formal records, independently of goal/planning side effects.
    return {key:d.get(route) for key,route in {"notes":"/api/v1/notes","navigation":"/api/v2/surface/navigation",
            "relations":"/api/v2/changes/relations","contributions":"/api/v1/contributions","tasks":"/api/v1/tasks"}.items() if key!="navigation"}|{"plots":{p["id"]:[v for v in d.plots(p["id"])] for p in d.get("/api/v2/surface/navigation")["planets"]}}

def draft(f,keys,name,days,budget,rules):
    return {"types":["学习","考试"] if False else ["知识","考试"],"scope":name,"deadline":str(date.today()+timedelta(days=days)),
            "outcome":"independent synthetic agreed learning outcome","dayBudgetMinutes":budget,"restDays":[],
            "conditionMode":"all","conditions":rules,"stageRecords":[{"title":f["actualPlots"][k]["name"],"knowledgeId":f["actualPlots"][k]["knowledgeId"]} for k in keys]}

def preview(d,op,goal=None,**kwargs):
    if goal:kwargs.update(goalId=goal["id"],expectedRevision=goal["revision"])
    return d.post(G+"/preview",operation=op,**kwargs)

def commit(d,p,key=None):
    return d.post(G+"/confirm",previewToken=p["previewToken"],requestKey=key or str(uuid4()))

def mutate(d,op,goal=None,**kwargs):return commit(d,preview(d,op,goal,**kwargs))["goal"]

def mock_actual(d,goal):
    questions=[f"Synthetic multiple choice item {i+1}: Select A for this protocol test. A. first B. second C. third D. fourth" for i in range(50)]
    with provider(Exchange("user",reply={"questions":questions,"keys":["A"]*50,"modules":["synthetic"]*50}),model="S10-owned-synthetic") as (trace,endpoint):
        paper=ok(d.c.post("/api/v1/papers",params=d.q,json={"mode":"模拟卷","scope":"E1 synthetic exam","kind":"单选","difficulty":"中等","minutes":15,"points":2,"count":50,"endpoint":endpoint,"model":trace.expected_model,"materials":[],"goal":goal["id"]}))
        assert len(trace.calls)==1 and not trace.errors
    exam=d.post("/api/v1/exams/"+paper["id"])
    exam=ok(d.c.put("/api/v1/exams/"+exam["id"],params=d.q,json={"answers":["A"]*39+["B"]*11,"marked":[False]*50,"submit":True,"revision":exam["revision"]}))
    assert exam["submitted"] and sum(x["score"] for x in exam["grades"])==78 and exam["paper"]["total"]==100
    return {"id":exam["id"],"score":78,"max":100,"actualSubmitted":True,"realSyntheticCalls":1}

def validate(d,f):
    env=d.get(G);assert not env["goals"]
    a=f["actualPlots"]["A"]["knowledgeId"];c=f["actualPlots"]["C"]["knowledgeId"];dkey=f["actualPlots"]["D"]["knowledgeId"]
    rules=[{"kind":"mock-score","label":"mock at least80","operator":"at-least","threshold":80,"scale":100},{"kind":"official-score","label":"formal at least80","operator":"at-least","threshold":80,"scale":100},{"kind":"independent-criterion","label":"actual cache independent","operator":"verified","knowledgeId":a}]
    before=protected(d);initial=structural_tables(d.path)
    cand=preview(d,"create",draft=draft(f,["A","B"],"E1 shared cache exam",8,40,rules))
    assert structural_tables(d.path)==initial
    d.post(G+"/cancel",previewToken=cand["previewToken"])
    assert d.raw(G+"/confirm",previewToken=cand["previewToken"],requestKey="cancelled-E1").status_code==409
    assert structural_tables(d.path)==initial
    cand=preview(d,"create",draft=draft(f,["A","B"],"E1 shared cache exam",8,40,rules))
    first=commit(d,cand,"e1-create-once");goalA=first["goal"]
    assert commit(d,cand,"e1-create-once")==first
    assert d.raw(G+"/confirm",previewToken=cand["previewToken"],requestKey="e1-wrong-replay").status_code==409
    goalB=mutate(d,"create",draft=draft(f,["A","D"],"E1 project goal",14,30,[{"kind":"official-score","label":"external proof80","operator":"at-least","threshold":80,"scale":100}]))
    goalC=mutate(d,"create",draft=draft(f,["C"],"E1 parked VM",20,20,[{"kind":"independent-criterion","label":"VM","operator":"verified","knowledgeId":c}]))
    goalD=mutate(d,"create",draft=draft(f,["D","E"],"E1 algorithm proof",11,20,[{"kind":"independent-criterion","label":"actual D","operator":"verified","knowledgeId":dkey}]))
    old=preview(d,"pause",goalC);goalC=mutate(d,"pause",goalC,reason="explicit synthetic parked")
    assert d.raw(G+"/confirm",previewToken=old["previewToken"],requestKey="stale-goal-pause").status_code==409
    assert not goalC["effectiveActive"] and goalC["state"]=="paused"
    assert goalA["assessment"]["metrics"]["official"]==[]
    # Genuine submitted objective mock; no fabricated exam ledger writes.
    mock=mock_actual(d,goalA);cid=next(r["id"] for r in goalA["conditions"] if r["kind"]=="mock-score")
    goalA=mutate(d,"bind-exam",goalA,conditionId=cid,examId=mock["id"])
    metrics=goalA["assessment"]["metrics"];assert metrics["mock"][0]["score"]==78 and metrics["official"]==[]
    results={r["id"]:r["status"] for r in goalA["assessment"]["conditions"]}
    assert results[cid]=="not-met" and goalA["currentStatus"]=="not-met"
    assert all(x.get("score") is None for x in metrics["independent"]) and metrics["independent"]
    assert d.raw(G+"/preview",operation="record-completion",goalId=goalA["id"],expectedRevision=goalA["revision"]).status_code==409
    # Actual plan preview and confirm, then desired budget/rest constraints.
    pl=d.get(P)
    def pp(**kw):return d.post(P+"/preview",version=d.get(P)["version"],**kw)
    def pc(p,key=None):return d.post(P+"/confirm",version=p["version"],previewToken=p["previewToken"],requestKey=key or str(uuid4()))
    rest=(date.today()+timedelta(days=1)).weekday()
    cfg=pp(action="configure",config={"budget":60,"rest":[rest],"startup":False,"autoReplan":True});assert cfg["canConfirm"]
    pc(cfg,"e1-actual-config");assert pc(cfg,"e1-actual-config")==pc(cfg,"e1-actual-config")
    # Manually locked actual task cannot move during automatic feedback/replan.
    manual=pp(action="upsert",task={"title":"locked independent proof","goal":goalD["id"],"shared":[],"day":str(date.today()),"minutes":15,"done":False,"locked":True})
    assert manual["canConfirm"];plan=pc(manual)["plan"];lockrow=next(x for x in plan["tasks"] if x["title"]=="locked independent proof")
    restbad=pp(action="upsert",task={"title":"rest conflict","goal":goalD["id"],"shared":[],"day":str(date.today()+timedelta(days=1)),"minutes":10,"locked":False})
    assert not restbad["canConfirm"] and d.raw(P+"/confirm",version=restbad["version"],previewToken=restbad["previewToken"],requestKey="rest-conflict").status_code==409
    bad=pp(action="upsert",task={"title":"budget conflict","goal":goalD["id"],"shared":[],"day":str(date.today()),"minutes":70,"locked":False})
    assert not bad["canConfirm"] and d.raw(P+"/confirm",version=bad["version"],previewToken=bad["previewToken"],requestKey="over-budget").status_code==409
    prestate=structural_tables(d.path)
    rep=pp(action="replan",startDay=str(date.today()),horizonDays=7)
    assert rep["canConfirm"],rep["conflicts"];assert structural_tables(d.path)==prestate
    result=pc(rep,"e1-replan-once");plan=result["plan"];assert pc(rep,"e1-replan-once")==result
    final=d.get(P);assert next(x for x in final["tasks"] if x["id"]==lockrow["id"])==lockrow
    rr=[x for x in final["tasks"] if x.get("kind")=="review"]
    oldA={u["cycle"] for u in f["due"]["A"]};oldC={u["cycle"] for u in f["due"]["C"]}
    observed=[x for x in rr if x["reviewCycle"] in oldA]
    assert {x["reviewCycle"] for x in observed}==oldA and len(observed)==len(oldA)
    assert all({x["goal"],*x["shared"]}=={goalA["id"],goalB["id"]} for x in observed)
    assert not any(x["reviewCycle"] in oldC for x in rr)
    assert len({x["reviewCycle"] for x in rr})==len(rr)
    assert all(date.fromisoformat(x["day"]).weekday()!=rest for x in rr)
    # User-attested external actual evidence is not a mock result; explicit completion,
    # withdraw evidence and preserve real historical receipt then explicit reopen.
    formalId=goalB["conditions"][0]["id"]
    goalB=mutate(d,"record-official",goalB,conditionId=formalId,result={"score":85,"maxScore":100},source="synthetic external evidence identity",proofText="synthetic proof, not user result",attested=True)
    ev=goalB["evidence"][0];assert goalB["currentStatus"]=="met" and goalB["assessment"]["metrics"]["mock"]==[]
    assert "synthetic proof, not user result" not in json.dumps(goalB)
    detail=d.post(G+"/evidence-detail",goalId=goalB["id"],evidenceId=ev["id"]);assert detail["proofText"]=="synthetic proof, not user result"
    goalB=mutate(d,"record-completion",goalB);historic=next(x for x in goalB["history"] if x["operation"]=="record-completion")
    goalB=mutate(d,"withdraw-evidence",goalB,evidenceId=ev["id"],reason="actual synthetic source correction")
    assert goalB["state"]=="completed" and goalB["currentStatus"]=="needs-evidence" and not goalB["effectiveActive"] and historic in goalB["history"]
    goalB=mutate(d,"reopen",goalB,reason="explicit owner synthetic reopen")
    assert goalB["state"]=="active" and historic in goalB["history"]
    # Managed v1 writer does not bypass sealed state/constraints.
    legacy=d.c.put("/api/v1/planner",params=d.q,json={"budget":1,"rest":[],"startup":False,"version":d.get(P)["version"],"tasks":[]})
    assert legacy.status_code==409
    assert protected(d)==before
    return {"goals":d.get(G),"plan":d.get(P),"mock":mock,"mockMetrics":metrics,"actualSharedReviewCycles":observed,"locked":lockrow,
            "restConflict":restbad["conflicts"],"budgetConflict":bad["conflicts"],"historicalCompletion":historic,
            "originalFormalUnchanged":True,"legacyForbidden":legacy.status_code}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--cpu-only",action="store_true");a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/E1").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False);root=Path(tempfile.mkdtemp(prefix="e1-independent-",dir=Path.home()/"AppData/Local/Temp"));candidate=freeze()
    report={"status":"failed","indexSHA256":a.index_sha256,"retainedSyntheticRoot":str(root)}
    try:
        with (cpu_guard if a.cpu_only else guard)(out/"thermal.jsonl"),historical_server(root,spare_port(),1) as (url,vol,clock),service_client(url) as c:
            f=seed_knowledge(c,vol/"workspace",clock);(out/"fixture-identities.json").write_text(json.dumps(f,ensure_ascii=False,indent=2),"utf8")
            d=D4(c,vol/"workspace");report["realE1"]=validate(d,f)
        same_candidate(candidate,freeze());report["status"]="passed";report["sameProductionHashes"]=True
    except BaseException as exc:report["failure"]=str(exc);raise
    finally:(out/"e1-api-result.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
if __name__=="__main__":main()

