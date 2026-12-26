"""E5 actual C4 and E3 accepted receipts, no direct DB grade injection."""
from uuid import uuid4
from d4_fixture import D4
from d2_fixture import ok
from e3_independent_provider import owned_peer,Expected,task_result,MODEL
from e3_independent_fixture import GUIDE,GRANTS
from e1_actual_api import protected,G,P

MASTERY="/api/v2/learning/mastery"
EVAL="/api/v2/learning/evaluation/tasks/"
DOM="/api/v2/domain"
WEIGHTS={"识别":5,"回忆":15,"理解":30,"关联":15,"应用":25,"迁移":10}
SCORE3={"识别","理解","应用"}

def profile(d):return d.get(MASTERY,scopeId="universe")["profileInstanceId"]
def setup(c,path):
    d=D4(c,path);assert not path.exists() and path.parent.parent.name.startswith("e5-independent-")
    d.post("/api/workspace",name="E5 actual isolated synthetic scoring")
    notes=[d.capture(f"E5 weighted knowledge {i:03d}",f"Synthetic distinct point {i}, exact independent criterion only.") for i in range(1,11)]
    planet,_,_=d.domain("E5 scoring domain","temperate-coast",notes[:5])
    bodies=d.get("/api/session")["bodies"];galaxy=next(x["parent"] for x in bodies if x["id"]==planet)
    galaxyName=next(x["name"] for x in bodies if x["id"]==galaxy)
    pre=d.post(DOM+"/preview",mode="domain",galaxyId=galaxy,galaxyName=galaxyName,planetName="E5 second scored planet",visualType="rocky-highland",knowledge=[{"id":"q"+str(i),"name":n.get("title") or n["body"].splitlines()[0].lstrip("# "),"noteId":n["id"]} for i,n in enumerate(notes[5:])])
    assert not pre["blocking"];receipt=d.post(DOM+"/"+pre["proposalId"]+"/confirm",version=pre["version"],requestKey=str(uuid4()));second=receipt["focusId"]
    # Separate stage/pending-only scopes do not contaminate 10/100 aggregate.
    stage_note=d.capture("E5 stage progression","Synthetic independent understanding and practice evidence.")
    stage_planet,_,_=d.domain("E5 stage domain","rocky-highland",[stage_note])
    pending_note=d.capture("E5 entirely pending","Synthetic unverified point, not a zero grade.")
    pending_planet,_,_=d.domain("E5 pending domain","wetland-archipelago",[pending_note])
    bodies=d.get("/api/session")["bodies"];stage_galaxy=next(x["parent"] for x in bodies if x["id"]==stage_planet)
    return d,dict(notes=notes,planet=planet,galaxy=galaxy,galaxyName=galaxyName,stageNote=stage_note,stagePlanet=stage_planet,stageGalaxy=stage_galaxy,
       stagePlot=d.plot(stage_planet,stage_note["id"]),pendingPlanet=pending_planet,weightedPlots=[d.plot(planet if i<5 else second,n["id"]) for i,n in enumerate(notes)],secondPlanet=second)

def append_points(d,f,start,count):
    notes=[d.capture(f"E5 weighted knowledge {i:03d}",f"Synthetic newly collected unverified knowledge {i}.") for i in range(start,start+count)]
    names={b["id"]:b["name"] for b in d.get("/api/session")["bodies"]}
    rows=[{"id":"n"+str(i),"name":n.get("title") or n["body"].splitlines()[0].lstrip("# "),"noteId":n["id"]} for i,n in enumerate(notes)]
    pre=d.post(DOM+"/preview",mode="domain",galaxyId=f["galaxy"],galaxyName=names[f["galaxy"]],planetId=f["planet"],planetName=names[f["planet"]],knowledge=rows,
              selected=["planet"]+[x["id"] for x in rows])
    assert not pre["blocking"],pre
    rec=d.post(DOM+"/"+pre["proposalId"]+"/confirm",version=pre["version"],requestKey=str(uuid4()))
    assert len(rec["createdKnowledge"])+len(rec["reusedKnowledge"])==count,rec
    plots={p["noteId"]:p for p in d.plots(f["planet"])}
    result=[plots[n["id"]] for n in notes];assert all(p["stage"]==0 and p["status"]=="pending" for p in result)
    return result

def connect(d,peer,endpoint):
    ok(d.c.put(GUIDE+"/settings",json={**d.q,"mode":"local","endpoint":endpoint,"model":MODEL}))
    peer.queue.append(Expected("probe",None))
    assert d.post(GUIDE+"/test",kind="native-tools")["status"]=="supported"

def issue(d,galaxy):
    scope=d.post(GUIDE+"/scopes",label="E5 actual synthetic assessment scope",galaxyIds=[galaxy],maxCalls=40,maxInputChars=500000)
    g=d.post(GRANTS,scopeId=scope["id"],purpose="task",maxCalls=30,maxInputChars=500000,maxOutputTokens=120000,ttlSeconds=2400,allowPaid=False,
      capabilities=["learning-eval"])
    return scope,g

def auth(d,scope,g,pid):
    current=d.post(GRANTS+"/"+g["id"]+"/query")
    return dict(scopeId=scope["id"],grantId=g["id"],grantVersion=current["version"],expectedProfileInstanceId=pid)

def make_task(d,plot,dimensions):
    return ok(d.c.post("/api/v1/tasks",params=d.q,json={"body_id":plot["knowledgeId"],"source":"学习日志",
      "scope":plot["name"],"difficulty":"普通知识学习","evidence":"Synthetic independent evaluation scope only","output":"Synthetic independent response",
      "criteria":[dict(dimension=i,standard=f"Independent synthetic {i} assessment of {plot['name']}") for i in dimensions]}))

def verify_task(d,task,peer,scope,g,pid,score_map,limit=None):
    route=EVAL+task["id"];results=[]
    for _ in range(limit or len(task["criteria"])):
        state=d.get(route)["state"]
        peer.queue.append(Expected("question",lambda b:task_result(b,question="State the actual synthetic independent criterion."))
        )
        q=d.post(route+"/turn",**auth(d,scope,g,pid),revision=state["revision"],action="ask",requestKey=str(uuid4()))
        idx=q["state"]["current"]["index"];dim=task["criteria"][idx]["dimension"];score=score_map[dim]
        peer.queue.append(Expected("grade",lambda b,s=score:task_result(b,score=s),contains=("E5 owned independent response",)))
        req=dict(**auth(d,scope,g,pid),revision=q["state"]["revision"],action="answer",answer="E5 owned independent response",mode="独立",requestKey=str(uuid4()))
        ans=d.post(route+"/turn",**req)
        h=ans["state"]["history"][-1];assert h["index"]==idx and h["score"]==score and h["passed"]
        results.append({"dimension":dim,"score":score,"taskId":task["id"],"criterionIndex":idx,"receiptId":ans["receiptId"],"usage":ans["usage"]})
    return results

def seed_verified(d,f,peer):
    pid=profile(d);out=[]
    scope,g=issue(d,f["galaxy"])
    for i,p in enumerate(f["weightedPlots"]):
        if i in (5,7,9):scope,g=issue(d,f["galaxy"])
        dims=["理解"] if i<5 else ["理解","应用"]
        scores={dim:(3 if i>=5 and dim=="理解" else 4) for dim in dims}
        task=make_task(d,p,dims);proof=verify_task(d,task,peer,scope,g,pid,scores)
        assert len(proof)==len(dims)
        out.append(dict(knowledgeId=p["knowledgeId"],taskId=task["id"],proof=proof,criterionWeights={"理解":1} if i<5 else {"理解":3,"应用":2},expectedScore=100 if i<5 else 85,expectedWeight=1 if i<5 else 2))
    return out





