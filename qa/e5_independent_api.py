"""Independent E5 exact weighted and exploration scenarios via product API."""
import argparse,json,tempfile
from pathlib import Path
from hashlib import sha256
from uuid import uuid4
from time import sleep,monotonic
from b1_browser import ROOT,spare_port,server
from d2_api_helpers import service_client
from d2_fixture import ok
from d34_cpu_guard import guard
from d1_browser_feedback import dist_fingerprint
from e5_independent_fixture import MASTERY,GUIDE,DOM,EVAL,setup,append_points,connect,issue,make_task,verify_task,seed_verified,profile,auth,owned_peer
from e3_independent_provider import MODEL,Expected
from e1_actual_api import protected,G,P
from s10_protocol_fixture import provider as map_provider,Exchange

MAP="/api/v2/knowledge-map";ANALYSIS="/api/v2/analysis"

def freeze(manifest_sha):
    raw=(ROOT/"docs/v2r/evidence/E5/r01-candidate.json").read_bytes();assert sha256(raw).hexdigest()==manifest_sha
    data=json.loads(raw);seen={}
    for group in ("productionInputs","dist"):
        for rel,digest in data[group].items():
            path=(ROOT/"frontend/dist" if group=="dist" else ROOT)/rel
            actual=sha256(path.read_bytes()).hexdigest();assert actual==digest,(rel,actual,digest)
            seen[group+"/"+rel]=actual
    return seen

def snapshot(d,sid):return d.get(MASTERY,scopeId=sid)
def rule_prepare(d,s):
    # Exact actual available criterion IDs, no scores submitted.
    rules=[];weights=[];rows={r["knowledgeId"]:r for r in snapshot(d,s["galaxy"])["knowledgeRows"]}
    for entry in s["verified"]:
        row=rows[entry["knowledgeId"]]
        assert row["value"] is None
        criteria=[]
        for c in row["availableCriteria"]:
            receipt=next(x for x in entry["proof"] if x["criterionIndex"]==c["criterionIndex"] and x["taskId"]==c["taskId"])
            assert c["score"]==receipt["score"] and c["receiptId"]==receipt["receiptId"]
            criteria.append(dict(criterionId=c["criterionId"],weight=entry["criterionWeights"][c["dimension"]],reason="Explicit synthetic rubric relative importance approved for test"))
        assert len(criteria)==len(entry["proof"])
        rules.append(dict(knowledgeId=entry["knowledgeId"],criteria=criteria))
        weights.append(dict(knowledgeId=entry["knowledgeId"],weight=entry["expectedWeight"],reason="Explicit synthetic aggregate importance approved for test"))
    r=snapshot(d,s["galaxy"]);args=dict(revision=r["ruleRevision"],expectedProfileInstanceId=r["profileInstanceId"],knowledgeRules=rules,memberWeights=weights)
    return args

def commit_rules(d,s):
    args=rule_prepare(d,s);prior=snapshot(d,s["galaxy"]);before=protected(d)
    # Malformed weight and caller-supplied grade cannot alter formal results.
    bad=dict(args);bad["memberWeights"]=[dict(args["memberWeights"][0],weight=0)]
    assert d.raw(MASTERY+"/rules/preview",**bad).status_code>=400
    bad=dict(args);bad["knowledgeRules"]=[dict(args["knowledgeRules"][0],score=100)]
    assert d.raw(MASTERY+"/rules/preview",**bad).status_code>=400
    pre=d.post(MASTERY+"/rules/preview",**args);assert snapshot(d,s["galaxy"])==prior
    request=dict(revision=args["revision"],expectedProfileInstanceId=args["expectedProfileInstanceId"],previewToken=pre["previewToken"],requestKey=str(uuid4()))
    receipt=d.post(MASTERY+"/rules/confirm",**request);assert d.post(MASTERY+"/rules/confirm",**request)==receipt
    assert d.raw(MASTERY+"/rules/confirm",**{**request,"requestKey":str(uuid4())}).status_code>=400
    after=protected(d);assert all(after[k]==before[k] for k in ("notes","tasks","relations","contributions"))
    for planet,rows in before["plots"].items():
        assert [(x["id"],x["knowledgeId"],x["x"],x["z"]) for x in rows]==[(x["id"],x["knowledgeId"],x["x"],x["z"]) for x in after["plots"][planet]]
    current=snapshot(d,s["galaxy"]);m=current["mastery"];assert m["value"]==90 and m["ordinary"]==92.5
    assert m["exact"]=={"numerator":90,"denominator":1}
    for entry in s["verified"]:
        row=next(x for x in current["knowledgeRows"] if x["knowledgeId"]==entry["knowledgeId"])
        assert row["value"]==entry["expectedScore"]
    assert snapshot(d,s["planet"])["mastery"]["value"]==100
    assert snapshot(d,s["secondPlanet"])["mastery"]["value"]==85
    return current

def coverage(s,verified,total):
    assert s["mastery"]["value"]==90 and s["coverage"]["verified"]==verified and s["coverage"]["pending"]==total-verified and s["coverage"]["total"]==total
    return s

def generate_candidates(d,s):
    labels=[f"E5 candidate uncollected topic {i:02d}" for i in range(1,51)]
    basis=dict(source="Owned synthetic candidate only",reason="Independent exploration candidate",uncertainty="待核验")
    expansion=dict(nodes=[dict(title=x,**basis) for x in labels],
                   edges=[dict(sourceTitle=labels[i],targetTitle=labels[i+1],kind="包含",**basis) for i in range(49)])
    with map_provider(Exchange("user",tool="cognisphere_connection_probe",args={"challenge":"cognisphere-c1-probe"}),
        Exchange("user",tool="analyze_candidates",args=expansion),Exchange("tool",reply="E5 synthetic candidate-only receipt",require_tool_result=True),model=MODEL) as (trace,endpoint):
        ok(d.c.put(GUIDE+"/settings",json={**d.q,"mode":"local","endpoint":endpoint,"model":MODEL}))
        assert d.post(GUIDE+"/test",kind="native-tools")["status"]=="supported"
        scope=d.post(GUIDE+"/scopes",label="E5 owned exploration candidate scope",galaxyIds=[s["galaxy"]],noteIds=[],maxCalls=20,maxInputChars=300000)
        preview=d.post(MAP+"/preview",scopeId=scope["id"],goal="E5 actual exploration candidate batch",version=0,focus=[],
                       maxInputChars=50000,maxOutputTokens=8000,timeoutSeconds=15)
        t=d.post(ANALYSIS+"/start",previewToken=preview["previewToken"])
        until=monotonic()+30
        while t["status"]=="running" and monotonic()<until:
            sleep(.05);t=d.get(ANALYSIS+"/tasks/"+t["id"])
        assert t["status"]=="ready",t
        graph=d.post(MAP+"/merge",taskId=t["id"],version=t["version"])
        assert len(graph["nodes"])==50 and len(graph["edges"])==49 and not trace.errors
        return graph,trace.calls

def stage_pre(d,sid,action,members=None,**extra):
    s=snapshot(d,sid)
    return d.post(MASTERY+"/stages/preview",scopeId=sid,revision=s["exploration"]["revision"],expectedProfileInstanceId=s["profileInstanceId"],
                  action=action,members=members or [],**extra)

def stage_commit(d,sid,p,revision,**extra):
    return d.post(MASTERY+"/stages/confirm",scopeId=sid,revision=revision,previewToken=p["previewToken"],requestKey=str(uuid4()),**extra)

def current(d,sid):return snapshot(d,sid)["exploration"]["current"]
def counts(stage,collected,planned,percent):
    assert stage["collectedCount"]==collected and stage["plannedCount"]==planned and stage["percent"]==percent,stage

def exploration(d,s,plots60):
    sid=s["galaxy"];baseline=snapshot(d,sid)
    original=[dict(kind="formal",knowledgeId=x["knowledgeId"]) for x in plots60]+[dict(kind="manual",title=f"E5 planned not yet collected {i:03d}",planetId=s["planet"]) for i in range(40)]
    pre=stage_pre(d,sid,"new-stage",original,title="E5 confirmed current plan")
    assert snapshot(d,sid)==baseline
    stage_commit(d,sid,pre,baseline["exploration"]["revision"],expectedProfileInstanceId=baseline["profileInstanceId"])
    stage=current(d,sid);counts(stage,60,100,60)
    # Actual candidate graph comes from native model protocol; no formal write.
    graph,trace=generate_candidates(d,s)
    assert current(d,sid)==stage
    candidates=[dict(kind="candidate",graphId=graph["id"],graphVersion=graph["version"],candidateId=n["id"],planetId=s["planet"]) for n in graph["nodes"]]
    old=snapshot(d,sid);pr=stage_pre(d,sid,"new-stage",candidates,title="E5 other stage candidate plan")
    assert snapshot(d,sid)==old
    stage_commit(d,sid,pr,old["exploration"]["revision"],expectedProfileInstanceId=old["profileInstanceId"])
    assert current(d,sid)==stage
    newest=snapshot(d,sid);newstage=next(x for x in newest["exploration"]["stages"] if x["id"]!=stage["id"])
    assert newstage["plannedCount"]==50 and newstage["collectedCount"]==0
    pr=stage_pre(d,sid,"add-current",candidates,stageId=stage["id"])
    assert current(d,sid)==stage
    stage_commit(d,sid,pr,newest["exploration"]["revision"],expectedProfileInstanceId=newest["profileInstanceId"])
    final=current(d,sid);counts(final,60,150,40)
    assert final["id"]==stage["id"]
    stale=d.raw(MASTERY+"/stages/confirm",scopeId=sid,revision=newest["exploration"]["revision"],previewToken=pr["previewToken"],requestKey=str(uuid4()))
    assert stale.status_code>=400
    return {"initial":stage,"newStage":newstage,"expanded":final,"graph":graph,"actualCandidateCalls":trace}

def projection_duplicate(d,s,plot):
    baseline=snapshot(d,s["galaxy"]);names={b["id"]:b["name"] for b in d.get("/api/session")["bodies"]}
    note=s["notes"][0]
    pre=d.post(DOM+"/preview",mode="domain",galaxyId=s["galaxy"],galaxyName=names[s["galaxy"]],planetId=s["secondPlanet"],planetName=names[s["secondPlanet"]],
      knowledge=[dict(id="shared",name=note.get("title") or note["body"].splitlines()[0].lstrip("# "),noteId=note["id"])],selected=["planet","shared"])
    assert not pre["blocking"]
    rec=d.post(DOM+"/"+pre["proposalId"]+"/confirm",version=pre["version"],requestKey=str(uuid4()))
    assert not rec["createdKnowledge"] and rec["reusedKnowledge"][0]["knowledgeId"]==plot["knowledgeId"]
    a=snapshot(d,s["galaxy"]);assert a["mastery"]==baseline["mastery"] and a["coverage"]==baseline["coverage"]
    assert len([r for r in a["knowledgeRows"] if r["knowledgeId"]==plot["knowledgeId"]])==1
    return rec

def resource_guard(d):
    # No E7 resource writes from score/rule/planning queries. Resource API may
    # be unconnected; compare existing actual aggregate account if available.
    return d.get("/api/v1/contributions")

def score_one(d,sid,kid,weights=None,thresholds=None):
    r=snapshot(d,sid);row=next(x for x in r["knowledgeRows"] if x["knowledgeId"]==kid)
    criteria=[dict(criterionId=c["criterionId"],weight=(weights or {}).get(c["dimension"],1),reason="Explicit synthetic relative rule") for c in row["availableCriteria"]]
    before=protected(d)
    pre=d.post(MASTERY+"/rules/preview",revision=r["ruleRevision"],expectedProfileInstanceId=r["profileInstanceId"],
       knowledgeRules=[dict(knowledgeId=kid,criteria=criteria)],memberWeights=[dict(knowledgeId=kid,weight=1,reason="Explicit synthetic member weight")],**({"stageThresholds":thresholds} if thresholds else {}))
    d.post(MASTERY+"/rules/confirm",revision=r["ruleRevision"],expectedProfileInstanceId=r["profileInstanceId"],previewToken=pre["previewToken"],requestKey=str(uuid4()))
    # Formal scoring rule may drive display, not underlying task evidence.
    after=protected(d)
    assert after["tasks"]==before["tasks"] and after["relations"]==before["relations"] and after["contributions"]==before["contributions"]
    return next(x for x in snapshot(d,sid)["knowledgeRows"] if x["knowledgeId"]==kid)

def stage_proof(d,s,peer):
    sid=s["stagePlanet"];kid=s["stagePlot"]["knowledgeId"]
    def actual():return next(x for x in snapshot(d,sid)["knowledgeRows"] if x["knowledgeId"]==kid)
    first=actual();assert first["stage"]==0 and first["value"] is None
    scope,g=issue(d,s["stageGalaxy"]);pid=profile(d)
    # Existing approved rule determines subsequent display stages; do not
    # infer completion from a numeric score alone.
    task=make_task(d,s["stagePlot"],["理解"])
    from e3_independent_provider import task_result
    initial=verify_task(d,task,peer,scope,g,pid,{"理解":3})
    step1=actual();assert step1["stage"]==1 and step1["value"] is None
    # Explicit synthetic owner-approved thresholds, NOT default product rules.
    thresholds=[dict(stage=i,minimumMastery=v,reason="Explicit synthetic stage-rule experiment") for i,v in ((2,70),(3,85),(4,100))]
    step2=score_one(d,sid,kid,thresholds=thresholds);assert step2["stage"]==2 and step2["value"]==75
    practice=make_task(d,s["stagePlot"],["应用"])
    independent=verify_task(d,practice,peer,scope,g,pid,{"应用":4})
    after_practice=actual()
    approved=score_one(d,sid,kid);assert approved["stage"]==3 and approved["value"]==87.5
    def appeal(score):
        route=EVAL+task["id"];state=d.get(route)["state"]
        peer.queue.append(Expected("appeal",lambda b:task_result(b,score=score)))
        req=dict(**auth(d,scope,g,pid),revision=state["revision"],action="appeal",target=0,answer="Owned actual synthetic supplemental evidence",objection="Explicit independent correction for E5 stage proof",requestKey=str(uuid4()))
        value=d.post(route+"/turn",**req);count=len(peer.trace)
        assert d.post(route+"/turn",**req)["replayed"] and len(peer.trace)==count
        return value
    fourth=appeal(4);stage4=actual();assert stage4["stage"]==4 and stage4["value"]==100
    correction=appeal(0);declined=actual()
    assert declined["stage"]<4 and declined["historicalStage"]==4 and declined["value"]==50
    assert declined["plotId"]==first["plotId"] and declined["knowledgeId"]==kid
    events=[x for x in snapshot(d,sid)["stageEvents"] if x["knowledgeId"]==kid]
    assert {x["toStage"] for x in events}>={1,2,3,4} and len({x["id"] for x in events})==len(events),events
    return {"before":first,"afterIndependent":step1,"afterRuleConfirmation":step2,
            "afterPracticeReceipt":after_practice,"afterPracticeRule":approved,"afterActualAppeal":stage4,
            "afterHistoricalCorrection":declined,"stageEvents":events,"actualReceipts":initial+independent,"appeals":[fourth,correction]}

def e4_copy_fixture(out):
    from e4_independent_fixture import seed,connect as connect4
    from e4_independent_provider import owned_peer as peer4
    from e4_independent_api import setup_project,item_by,native_verify,source_preview,source_confirm,CONCLUSION,CONDITIONS
    root=Path(tempfile.mkdtemp(prefix="e4-independent-",dir=Path.home()/"cog-v2r-dot-workspaces/qa-scratch"))
    with server(root,spare_port(),1) as (url,vol),service_client(url) as c,peer4() as (peer,endpoint):
        d,f=seed(c,vol/"workspace");p,x=setup_project(d,f)
        k=f["plots"]["validation"]["knowledgeId"]
        p.items(x["v2"]["id"],[dict(knowledgeId=k,kind="understanding",criterion=dict(dimension="理解",standard="Explain disjoint train validation split"),classification="new",conclusionKey=CONCLUSION,conditions=CONDITIONS,claimIds=[x["claimA"]["claimId"],x["claimCopy"]["claimId"],x["claimDerivative"]["claimId"],x["claimB"]["claimId"]])])
        scope,grant=connect4(d,peer,endpoint,f["galaxy"])
        item=item_by(p,"Explain disjoint train validation split")
        receipt=native_verify(d,f,p,item,scope,grant,peer)
        kid=f["plots"]["validation"]["knowledgeId"];sid=f["planet"]
        # Only the independently examined criterion is applicable at this stage.
        before=score_one(d,sid,kid);assert before["value"] is not None
        ledger=d.get("/api/v1/contributions")
        for a in (x["a"],x["copy"]):source_confirm(p,a,"withdraw",source_preview(p,a,"withdraw"))
        partial=next(z for z in snapshot(d,sid)["knowledgeRows"] if z["knowledgeId"]==kid)
        assert partial["value"]==before["value"]
        source=x["b"]
        source_confirm(p,source,"withdraw",source_preview(p,source,"withdraw"))
        missing=next(z for z in snapshot(d,sid)["knowledgeRows"] if z["knowledgeId"]==kid)
        assert missing["value"] is None and missing["historicalStage"]>=1
        source_confirm(p,source,"restore",source_preview(p,source,"restore"))
        recovered=next(z for z in snapshot(d,sid)["knowledgeRows"] if z["knowledgeId"]==kid)
        assert recovered["value"]==before["value"] and d.get("/api/v1/contributions")==ledger
        assert not peer.errors and not peer.queue
        return {"freshActualE4Workspace":str(root),"actualReceipt":receipt,"before":before,"partial":partial,"withdrawn":missing,"restored":recovered,"noDuplicateContribution":True}
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--manifest-sha256",required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/E5").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False);root=Path(tempfile.mkdtemp(prefix="e5-independent-",dir=Path.home()/"cog-v2r-dot-workspaces/qa-scratch"));cand=freeze(a.manifest_sha256)
    report={"status":"failed","indexSHA256":a.index_sha256,"manifestSHA256":a.manifest_sha256,"retainedSyntheticRoot":str(root),"scope":"Actual product owned native HTTP model, no user account/fees, no fake DB grades"}
    try:
        with guard(out/"thermal.jsonl"),owned_peer() as (peer,endpoint):
            with server(root,spare_port(),1) as (url,vol),service_client(url) as c:
                d,s=setup(c,vol/"workspace");(out/"fixture-identities.json").write_text(json.dumps(s,ensure_ascii=False,indent=2),"utf8")
                empty=snapshot(d,s["pendingPlanet"]);assert empty["mastery"]["value"] is None and empty["coverage"]["verified"]==0
                connect(d,peer,endpoint)
                s["verified"]=seed_verified(d,s,peer);report["actualAcceptedReceipts"]=s["verified"]
                # Before approval, accepted actual test results remain unscored.
                survey=snapshot(d,s["galaxy"]);assert survey["mastery"]["value"] is None
                report["weighted10"]=commit_rules(d,s);coverage(report["weighted10"],10,10)
                # Real stages and practice are independent from weighted scope.
                report["stageProof"]=stage_proof(d,s,peer)
                report["actualNativeCalls"]=peer.trace;assert not peer.errors and not peer.queue,peer.errors
                plots60=s["weightedPlots"]+append_points(d,s,11,50)
                report["weighted60"]=coverage(snapshot(d,s["galaxy"]),10,60)
                report["exploration"]=exploration(d,s,plots60)
                off=append_points(d,s,61,40)
                report["weighted100"]=coverage(snapshot(d,s["galaxy"]),10,100)
                finalStage=current(d,s["galaxy"]);counts(finalStage,60,150,40)
                report["projection"]=projection_duplicate(d,s,s["weightedPlots"][0])
                final=coverage(snapshot(d,s["galaxy"]),10,100);counts(final["exploration"]["current"],60,150,40)
                report["finalWeighted"]=final;report["pendingOnly"]=snapshot(d,s["pendingPlanet"]);assert report["pendingOnly"]["mastery"]["value"] is None
                # No account/resource mutation from the final read.
                before=resource_guard(d);snapshot(d,s["galaxy"]);assert resource_guard(d)==before
            with server(root,spare_port(),2) as (url,vol),service_client(url) as c:
                from d4_fixture import D4
                d=D4(c,vol/"workspace");final=snapshot(d,s["galaxy"])
                assert final["mastery"]==report["finalWeighted"]["mastery"] and final["coverage"]==report["finalWeighted"]["coverage"] and final["exploration"]==report["finalWeighted"]["exploration"]
                report["coldRestart"]=True
            report["actualE4Provenance"]=e4_copy_fixture(out)
        assert cand==freeze(a.manifest_sha256);report["sameProductionHashes"]=True;report["status"]="passed"
    except BaseException as exc:report["failure"]=repr(exc);raise
    finally:(out/"e5-independent-api-result.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
if __name__=="__main__":main()





