"""E1 independent fixture proposal, real C4/C3/verification API only.

No direct DB insertion. Clock override is only the owned synthetic service's
seed process; restore to current time before any product scheduling check.
Do not execute until E1 candidate frozen and parent authorizes serial QA.
"""
from datetime import date,timedelta,datetime,timezone
from pathlib import Path
from d4_fixture import D4
from g3_rework_fixture import historical_server
from d2_fixture import ok

def seed_knowledge(c,path,clock):
    d=D4(c,path)
    assert not path.exists() and clock.parent.parent.name.startswith("e1-independent-")
    d.post("/api/workspace",name="E1 independent synthetic goals")
    actual={
        "A":d.capture("E1 Cache locality","Synthetic original: reuse can lower repeated access cost in a cache; example conditions are local to this synthetic test."),
        "B":d.capture("E1 Matrix blocking","Synthetic original: matrix tiling reuses independent entries in a bounded working set."),
        "C":d.capture("E1 VM paused-only","Synthetic original: virtual page mapping separates translation and physical page storage."),
        "D":d.capture("E1 Algorithm proof","Synthetic pending knowledge: algorithm invariant needs a separately demonstrated proof."),
        "E":d.capture("E1 Unverified data topic","Synthetic pending topic without a verification task."),
    }
    pc,_,_=d.domain("E1 Computer systems","temperate-coast",[actual["A"],actual["C"]])
    pm,_,_=d.domain("E1 Mathematics","wetland-archipelago",[actual["B"]])
    pn,_,_=d.domain("E1 Algorithms","rocky-highland",[actual["D"],actual["E"]])
    planets={"A":pc,"B":pm,"C":pc,"D":pn,"E":pn}
    plots={name:d.plot(planets[name],n["id"]) for name,n in actual.items()}
    clock.write_text("-21","utf8")
    try:
        oldA,oldAv=d.unlock(plots["A"])
        oldC,oldCv=d.unlock(plots["C"])
    finally:
        clock.write_text("0","utf8")
    freshB,freshBv=d.unlock(plots["B"])
    plots={name:d.plot(planets[name],n["id"]) for name,n in actual.items()}
    assert all(plots[x]["stage"]==1 and plots[x]["status"]=="unlocked" for x in "ABC")
    assert all(plots[x]["stage"]==0 and plots[x]["status"]=="pending" for x in "DE")
    relation,_=d.approve_relation(actual["A"],actual["B"],"reuse can lower repeated access cost in a cache")
    assert relation["status"]=="confirmed"
    queue=d.get("/api/v1/echoes")
    due={name:[u for u in queue["due"] if u.get("body_id")==plots[name]["knowledgeId"]] for name in "AC"}
    assert due["A"] and due["C"] and len({u["id"] for u in due["A"]+due["C"]})==len(due["A"])+len(due["C"])
    assert int(clock.read_text("utf8"))==0
    # Initialize legacy read-side schemas *before* comparing business snapshots.
    assert d.get("/api/session")["workspace"]["path"]==str(path)
    baseline={"notes":d.get("/api/v1/notes"),"navigation":d.get("/api/v2/surface/navigation"),"relations":d.get("/api/v2/changes/relations"),
              "contributions":d.get("/api/v1/contributions"),"tasks":d.get("/api/v1/tasks"),"goals":d.get("/api/v1/goals"),"planner":d.get("/api/v1/planner")}
    # Avoid hardcoding dates or mutable known IDs; everything below is an actual
    # create-input plan proposal to be applied via the final E1 API contract.
    today=date.today();rest=today+timedelta(days=1)
    def plan(name,keys,deadline,budget,condition):
        return {"name":name,"knowledgeIds":[plots[k]["knowledgeId"] for k in keys],
                "deadline":str(today+timedelta(days=deadline)),"budgetMinutes":budget,"condition":condition}
    scenario={
        "today":str(today),"restDate":str(rest),"restWeekdayPython":rest.weekday(),"workspaceDailyMinutes":60,
        "goals":[plan("Computer systems examination",["A","B"],8,40,{"metric":"simulation","minimum":80,"maximum":100}),
                 plan("Independent implementation project",["A","D"],14,30,{"metric":"formal","minimum":80,"maximum":100}),
                 plan("Parked VM topic",["C"],20,20,{"metric":"knowledge","knowledgeId":plots["C"]["knowledgeId"]}),
                 plan("Independent algorithm proof",["D","E"],11,20,{"metric":"knowledge","knowledgeId":plots["D"]["knowledgeId"]})],
        "mockCounterexample":{"value":78,"maximum":100,"minimum":80,"mustNeverCountAsFormal":True},
        "sharedKnowledge":"A","pausedOnlyKnowledge":"C","lockedMinutes":25,"proposedExcessMinutes":70}
    return {"actualNotes":actual,"actualPlots":plots,"planetIds":planets,"formalRelation":relation,"due":due,
            "oldVerifications":{"A":oldAv,"C":oldCv},"freshVerification":{"B":freshBv},
            "verificationTasks":{"A":oldA,"B":freshB,"C":oldC},"baseline":baseline,
            "scenarioInputs":scenario,"explicitSyntheticClock":{"offsetDays":-21,"restored":0,"seeded":datetime.now(timezone.utc).isoformat()},
            "actualLoopbackOnlyVerificationCalls":12,"paidModelCalls":0}

