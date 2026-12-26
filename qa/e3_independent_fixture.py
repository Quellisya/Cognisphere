"""Isolated actual E3 setup, C4/E1/verification APIs; no direct DB write."""
from datetime import date,timedelta
from uuid import uuid4
from d4_fixture import D4
from d2_fixture import ok
from e1_actual_api import mutate,protected,G,P
from g3_rework_fixture import partial_verification
from e3_independent_provider import MODEL,UNAUTHORIZED,Expected
GUIDE="/api/v2/guide"
GRANTS="/api/v2/agent/grants"
EXAMS="/api/v2/exams"
EVAL="/api/v2/learning/evaluation/tasks/"

def seed(c,path):
    d=D4(c,path);assert not path.exists() and path.parent.parent.name.startswith("e3-independent-")
    d.post("/api/workspace",name="E3 isolated synthetic evaluation")
    cache=d.capture("CSAPP cache practice","E3 fixture cache locality, array access and independent cache index calculation.")
    practice=d.capture("TensorFlow independent practice","E3 fixture team background is not personal verified contribution.")
    other=d.capture("E3 unrelated private notes",UNAUTHORIZED)
    pc,_,_=d.domain("CSAPP E3 exam","temperate-coast",[cache,practice])
    po,_,_=d.domain("E3 unrelated","rocky-highland",[other])
    plots={"cache":d.plot(pc,cache["id"]),"practice":d.plot(pc,practice["id"]),"other":d.plot(po,other["id"])}
    prior,old=d.unlock(plots["cache"])
    # Prepare an independent unfinished actual task (do not call a provider yet).
    p=plots["practice"]
    task=ok(c.post("/api/v1/tasks",params=d.q,json={"body_id":p["knowledgeId"],"source":"学习日志",
      "evidence":"Synthetic independent E3 observation; team background not proof.","scope":"E3 actual practice",
      "difficulty":"普通知识学习","output":"Synthetic answer","criteria":[{"dimension":"理解","standard":"明确说明"},
      {"dimension":"应用","standard":"独立应用"}]}))
    def goal(title,key,rule,types):
        return mutate(d,"create",draft={"types":types,"scope":title,"deadline":str(date.today()+timedelta(days=30)),
          "outcome":"Synthetic agreement: each metric differs","dayBudgetMinutes":40,"restDays":[],
          "conditionMode":"all","conditions":[rule],"stageRecords":[{"title":plots[key]["name"],"knowledgeId":plots[key]["knowledgeId"]}]})
    exam=goal("E3 CSAPP examination","cache",{"kind":"mock-score","label":"simulation >=80","operator":"at-least","threshold":80,"scale":100},["考试"])
    formal=goal("E3 actual external exam","cache",{"kind":"official-score","label":"formal >=80","operator":"at-least","threshold":80,"scale":100},["考试"])
    personal=goal("E3 independent practice","practice",{"kind":"independent-criterion","label":"personal practice criterion","operator":"verified",
      "knowledgeId":p["knowledgeId"],"taskId":task["id"],"criterionIndex":1},["实践"])
    bodies=d.get("/api/session")["bodies"]
    galaxy=next(b["parent"] for b in bodies if b["id"]==pc)
    outsider=next(b["parent"] for b in bodies if b["id"]==po)
    return d,{"plots":plots,"notes":{"cache":cache,"practice":practice,"other":other},"examGoal":exam,"formalGoal":formal,"personalGoal":personal,
      "priorTask":prior,"priorReceipt":old,"freshTask":task,"galaxy":galaxy,"outsiderGalaxy":outsider}

def connect(d,peer,endpoint,galaxy):
    ok(d.c.put(GUIDE+"/settings",json={**d.q,"mode":"local","endpoint":endpoint,"model":MODEL}))
    peer.queue.append(Expected("probe",None))
    assert d.post(GUIDE+"/test",kind="native-tools")["status"]=="supported"
    scope=d.post(GUIDE+"/scopes",label="E3 owned learning evaluation",galaxyIds=[galaxy],maxCalls=40,maxInputChars=500000)
    grant=d.post(GRANTS,scopeId=scope["id"],purpose="task",maxCalls=30,maxInputChars=500000,maxOutputTokens=120000,
      ttlSeconds=1200,allowPaid=False,capabilities=["learning-eval"])
    return scope,grant

def profile(d):return d.get(EXAMS+"/options")["profileInstanceId"]

def auth(d,scope,grant):
    current=d.post(GRANTS+"/"+grant["id"]+"/query")
    return {"scopeId":scope["id"],"grantId":grant["id"],"grantVersion":current["version"],"expectedProfileInstanceId":profile(d)}

def snapshot(d):
    return dict(protected=protected(d),goals=d.get(G),plan=d.get(P),contributions=d.get("/api/v1/contributions"))

