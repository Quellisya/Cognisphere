"""Independent E4 product fixture, actual C4/E1/E3 state only; no DB seeding."""
from datetime import date,timedelta
from uuid import uuid4
from d4_fixture import D4
from e1_actual_api import G,P,mutate,protected
from e3_independent_api import local_pdf
from e4_independent_provider import MODEL,Expected,task_result
from e3_independent_fixture import GUIDE,GRANTS
import base64

PROJECTS="/api/v2/learning/projects"
EVAL="/api/v2/learning/evaluation/tasks/"
PRIVATE_MARKER="E4_OUTSIDE_AUTHORIZED_SPAN_DO_NOT_SEND"
UNRELATED="E4_UNRELATED_PRIVATE_NOTE_DO_NOT_SEND"

def seed(c,path):
    d=D4(c,path);assert not path.exists() and path.parent.parent.name.startswith("e4-independent-")
    d.post("/api/workspace",name="E4 independent synthetic portfolio")
    specs={
      "preprocessing":("TensorFlow data preprocessing","Synthetic personal implementation code and array transformations."),
      "loss":("TensorFlow loss selection","Synthetic user independently explained loss criterion."),
      "validation":("TensorFlow validation split","Synthetic validation data leakage check remains incomplete."),
      "other":("Separate CSAPP unrelated private note",UNRELATED)
    }
    notes={k:d.capture(*x) for k,x in specs.items()}
    planet,_,_=d.domain("E4 TensorFlow","temperate-coast",[notes[k] for k in ("preprocessing","loss","validation")])
    other,_,_=d.domain("E4 unrelated systems","rocky-highland",[notes["other"]])
    plots={k:d.plot(planet if k!="other" else other,n["id"]) for k,n in notes.items()}
    prior,verification=d.unlock(plots["loss"])
    bodies=d.get("/api/session")["bodies"]
    galaxy=next(x["parent"] for x in bodies if x["id"]==planet);otherGalaxy=next(x["parent"] for x in bodies if x["id"]==other)
    def goal(title,k):
        return mutate(d,"create",draft={"types":["实践"],"scope":title,"deadline":str(date.today()+timedelta(days=50)),
          "outcome":"Independent synthetic demonstration, not team artifact credit","dayBudgetMinutes":40,"restDays":[],"conditionMode":"all",
          "conditions":[{"kind":"independent-criterion","label":"Synthetic criterion","operator":"verified","knowledgeId":plots[k]["knowledgeId"]}],
          "stageRecords":[{"title":plots[k]["name"],"knowledgeId":plots[k]["knowledgeId"]}]})
    return d,{"notes":notes,"plots":plots,"planet":planet,"otherPlanet":other,"galaxy":galaxy,"otherGalaxy":otherGalaxy,
      "priorTask":prior,"priorVerification":verification,"personalGoal":goal("E4 synthetic implementation","validation"),
      "otherGoal":goal("E4 unrelated scope","other")}

def stable(d):
    return {"formal":protected(d),"goals":d.get(G),"plan":d.get(P),"contribution":d.get("/api/v1/contributions")}

def connect(d,peer,endpoint,galaxy,noteIds=None):
    # Explicit real product native profile and scoped grant, no actual user key.
    from d2_fixture import ok
    ok(d.c.put(GUIDE+"/settings",json={**d.q,"mode":"local","endpoint":endpoint,"model":MODEL}))
    peer.queue.append(Expected("probe",None))
    assert d.post(GUIDE+"/test",kind="native-tools")["status"]=="supported"
    scope=d.post(GUIDE+"/scopes",label="E4 owned actual project verification",galaxyIds=[galaxy],noteIds=noteIds or [],maxCalls=40,maxInputChars=500000)
    grant=d.post(GRANTS,scopeId=scope["id"],purpose="task",maxCalls=20,maxInputChars=500000,maxOutputTokens=80000,ttlSeconds=1200,allowPaid=False,capabilities=["learning-eval"])
    return scope,grant

def profile(d):return d.get(PROJECTS)["profileInstanceId"]
def auth(d,scope,grant):
    current=d.post(GRANTS+"/"+grant["id"]+"/query")
    return dict(scopeId=scope["id"],grantId=grant["id"],grantVersion=current["version"],expectedProfileInstanceId=profile(d))

class Project:
    def __init__(self,d):
        self.d=d;self.id=None
    def list(self):return self.d.get(PROJECTS)
    def create(self,title):
        out=self.d.post(PROJECTS,title=title,requestKey=str(uuid4()),expectedProfileInstanceId=profile(self.d))
        self.id=out.get("project",out)["id"];return out
    def detail(self):return self.d.get(PROJECTS+"/"+self.id)["project"]
    def body(self):return dict(revision=self.detail()["revision"],requestKey=str(uuid4()),expectedProfileInstanceId=profile(self.d))
    def mutate(self,suffix,**body):return self.d.post(PROJECTS+"/"+self.id+suffix,**{**self.body(),**body})
    def preview(self,suffix,**body):return self.d.post(PROJECTS+"/"+self.id+suffix,revision=self.detail()["revision"],expectedProfileInstanceId=profile(self.d),**body)
    def route(self,suffix):return PROJECTS+"/"+self.id+suffix
    def artifact(self, **data):return self.mutate("/artifacts",artifact=data)
    def version(self,**data):return self.mutate("/versions",**data)
    def claim(self,versionId,**claim):return self.mutate("/claims",versionId=versionId,claim=claim)
    def items(self,versionId,items):
        pr=self.preview("/items/preview",versionId=versionId,items=items)
        return pr,self.mutate("/items/confirm",previewToken=pr["previewToken"],selectedIds=[x["selectionId"] for x in pr["items"]])

