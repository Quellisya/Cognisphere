"""E2 real API fixture: synthetic actual C4 nodes, E1 goals, independent verification.
Never run on user's workspace. No public HTTP or paid calls.
"""
from pathlib import Path
from uuid import uuid4
from datetime import date, timedelta
from d4_fixture import D4
from e1_actual_api import mutate, protected, G, P
from g3_rework_fixture import partial_verification

R = "/api/v2/learning/resources"

def seed(c, path):
    d = D4(c, path)
    assert not path.exists() and path.parent.parent.name.startswith("e2-independent-")
    d.post("/api/workspace", name="E2 isolated exam and practice")
    specs = {
        "array": ("C arrays and indexing", "Synthetic prerequisite about C arrays, indexing and addresses."),
        "cache": ("CSAPP cache locality and blocked transpose", "Synthetic exam review on cache mapping, locality, transpose and memory hierarchy."),
        "data": ("TensorFlow data pipeline", "Synthetic practice on data, labels and train-validation split."),
        "practice": ("TensorFlow image classification and overfitting", "Synthetic practice on image classification, overfitting, keras and validation."),
        "other": ("Unrelated ancient literature", "Synthetic unrelated text. E2_NOT_AUTHORIZED_OTHER_NODE"),
    }
    notes = {k:d.capture(n,t) for k,(n,t) in specs.items()}
    pc,_,_=d.domain("E2 CSAPP", "temperate-coast", [notes[k] for k in ("array","cache")])
    pp,_,_=d.domain("E2 TensorFlow", "rocky-highland", [notes[k] for k in ("data","practice","other")])
    planets={k:pc if k in ("array","cache") else pp for k in notes}
    plots={k:d.plot(planets[k],n["id"]) for k,n in notes.items()}
    t1,v1=d.unlock(plots["array"])
    t2,v2=partial_verification(d,plots["data"])
    t3,v3=partial_verification(d,plots["cache"])
    t4,v4=partial_verification(d,plots["practice"])
    # Confirm directed prerequisite using real approved C3 proposal and original
    # evidence fragment. No synthetic graph insertion.
    def dependency(dependent,prerequisite):
        src,dst=notes[dependent],notes[prerequisite]
        fragment=specs[dependent][1]
        ops=[dict(id="link",kind="relation",action="create",reason="E2 synthetic prerequisite",
                  relation=dict(node=src["id"],target=dst["id"],kind="依赖")),
             dict(id="proof",kind="evidence",action="attach",group="proof",reason="E2 original synthetic fragment",
                  evidence=dict(relationId="link",noteId=src["id"],sourceVersion=src["expected_version"],
                      offset=src["body"].index(fragment),length=len(fragment),claim="synthetic prerequisite",
                      conditions="synthetic fixture",method="original",originIds=[]))]
        pre=d.post("/api/v2/changes/preview",title="E2 synthetic dependency",operations=ops)
        assert not pre["blocking"],pre
        d.post("/api/v2/changes/"+pre["proposalId"]+"/confirm",version=pre["version"],requestKey=str(uuid4()))
    dependency("cache","array")
    dependency("practice","data")
    def goal(title, keys, target, purpose):
        return mutate(d,"create",draft={"types":["知识","考试" if target=="cache" else "实践"],"scope":title,"deadline":str(date.today()+timedelta(days=30)),
           "outcome":purpose,"dayBudgetMinutes":30,"restDays":[],"conditionMode":"all",
           "conditions":[{"kind":"independent-criterion","label":"synthetic independent application","operator":"verified","knowledgeId":plots[target]["knowledgeId"],"taskId":(t3 if target=="cache" else t4)["id"],"criterionIndex":1}],
           "stageRecords":[{"title":plots[k]["name"],"knowledgeId":plots[k]["knowledgeId"]} for k in keys]})
    exam=goal("CSAPP final examination",["array","cache"],"cache","examination cache mapping")
    practice=goal("TensorFlow image classification practice",["data","practice"],"practice","implement train-validation workflow")
    return d, {"notes":notes,"plots":plots,"goals":{"exam":exam,"practice":practice},"tasks":{"array":t1,"data":t2,"cache":t3,"practice":t4}}

def snapshot(d):
    return {"protected":protected(d),"goals":d.get(G),"plan":d.get(P)}

def exercise(d,f):
    kid=lambda k:f["plots"][k]["knowledgeId"]
    gid=lambda k:f["goals"][k]["id"]
    def recommend(k,goal=None,**kw):
        return d.post(R+"/recommend",knowledgeId=kid(k),**({"goalId":gid(goal)} if goal else {}),**kw)
    before=snapshot(d)
    exam=recommend("cache","exam"); practice=recommend("practice","practice")
    for data,key,goal in [(exam,"cache","exam"),(practice,"practice","practice")]:
        assert data["context"]["knowledgeId"]==kid(key) and data["context"]["goalId"]==gid(goal)
        assert data["context"]["noteId"]==f["notes"][key]["id"]
        gaps=data["context"]["gaps"];assert any(g.get("taskId")==f["tasks"][key]["id"] and g.get("criterionIndex")==1 for g in gaps),gaps
        cards=[x for x in data["items"] if x["kind"]=="catalog"]
        assert cards, data
        for card in cards:
            assert all(card.get(k) is not None for k in ("provider","title","chapter","url","language","fee","difficulty","reason","prerequisite")),card
            assert card["url"].startswith("https://") and card["linkCheck"]["status"]=="unchecked",card
        assert "E2_NOT_AUTHORIZED_OTHER_NODE" not in str(data)
    for data,key,state in [(exam,"array","met"),(practice,"data","gap")]:
        row=next(x for x in data["context"]["prerequisites"] if x["knowledgeId"]==kid(key))
        assert row["state"]==state,row
        assert {"continue","definition","resources","verify"} <= set(row["actions"]),row
    assert {i["id"] for i in exam["items"]}!={i["id"] for i in practice["items"]}
    unrelated=recommend("other")
    assert not any(i["kind"]=="catalog" for i in unrelated["items"]),unrelated
    filter_cases=0
    for key,goal,data in [("cache","exam",exam),("practice","practice",practice)]:
        for item in data["items"]:
            if item["kind"]!="catalog":continue
            # Each recorded metadata dimension remains testable in combination.
            vals={k:item[k] for k in ("language","fee","difficulty") if isinstance(item.get(k),str)}
            if isinstance(item.get("prerequisite"),dict):vals["prerequisite"]=item["prerequisite"]["state"]
            if vals:
                sub=recommend(key,goal,filters=vals)["items"]
                assert item["id"] in {x["id"] for x in sub},(item,vals,sub)
                assert all(all((i.get(k,{}).get("state") if k=="prerequisite" else i.get(k))==v for k,v in vals.items()) for i in sub if i["kind"]=="catalog")
                filter_cases+=1
    assert filter_cases>0
    assert d.raw(R+"/recommend",knowledgeId=kid("practice"),goalId=gid("exam")).status_code>=400
    assert d.raw(R+"/recommend",knowledgeId="not-a-real-plot").status_code>=400
    assert d.raw(R+"/recommend",knowledgeId=kid("cache"),expectedProfileInstanceId="wrong-profile").status_code>=400
    assert snapshot(d)==before
    # Saved-link source includes synthetic private query marker; checker may not transmit it.
    saved=d.post(R+"/save",knowledgeId=kid("cache"),privateLink={"title":"E2 owned synthetic private source","url":"https://example.com/e2?private=E2_PRIVATE_QUERY"},expectedRevision=0)
    read=recommend("cache","exam")
    items=read["items"]+read.get("saved",[])
    selected=next(i for i in items if i["title"]=="E2 owned synthetic private source")
    assert selected["saved"]
    other=recommend("practice","practice");assert not any(i.get("id")==selected["id"] for i in other["items"]+other["saved"])
    assert d.raw(R+"/remove",knowledgeId=kid("practice"),resourceId=selected["id"],expectedRevision=selected["revision"]).status_code>=400
    assert d.raw(R+"/save",knowledgeId=kid("cache"),resourceId=selected["id"],expectedRevision=-1).status_code>=400
    assert snapshot(d)==before
    return {"exam":exam,"practice":practice,"unrelated":unrelated,"filterCases":filter_cases,"privateLink":selected,"protectedUnchanged":True}



