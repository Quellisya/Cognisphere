"""Actual D4 isolated fixture: C4 signed approval, stable original, shared projection,
user placement, real C3 evidence and real loopback synthetic verification. Never
inserts DB records or touches a personal workspace."""
from pathlib import Path
from uuid import uuid4
from http.server import ThreadingHTTPServer
from threading import Thread
from d1_domain_api import SyntheticVerifier
from d2_fixture import ok
from c3_browser import structural_tables,delta

DOMAIN="/api/v2/domain"
RECLASS="/api/v2/reclassification"
LIFE="/api/v2/surface/lifecycle"

class D4:
    def __init__(self,c,path):
        self.c=c;self.path=Path(path).resolve();self.q={"path":str(self.path)}
        assert self.path.name=="workspace" and (self.path.is_relative_to((Path.home()/"AppData/Local/Temp").resolve()) or self.path.is_relative_to((Path.home()/"cog-v2r-dot-workspaces/qa-scratch").resolve()))
    def get(self,route,**q):return ok(self.c.get(route,params={**self.q,**q}))
    def raw(self,route,**body):return self.c.post(route,json={**self.q,**body})
    def post(self,route,**body):return ok(self.raw(route,**body))
    def capture(self,title,content):
        return ok(self.c.post("/api/v1/capture",params=self.q,headers={"Idempotency-Key":str(uuid4())},json={"body":"# "+title+"\n\n"+content,"source":"D4 independent synthetic "+title}))
    def plots(self,pid):return self.get("/api/v2/surface",planetId=pid)["plots"]
    def plot(self,pid,nid):return next(x for x in self.plots(pid) if x["noteId"]==nid)
    def recipe(self,pid):return self.get(DOMAIN+"/environment",planetId=pid)
    def domain(self,title,family,notes):
        plan=self.post(DOMAIN+"/preview",mode="domain",galaxyName=title+" 星系",planetName=title+" 行星",visualType=family,knowledge=[{"id":"n"+str(i),"name":n["title"] if "title" in n else n["body"].splitlines()[0].lstrip("# "),"noteId":n["id"]} for i,n in enumerate(notes)])
        assert not plan["blocking"],plan
        receipt=self.post(DOMAIN+"/"+plan["proposalId"]+"/confirm",version=plan["version"],requestKey=str(uuid4()))
        pid=receipt["focusId"]
        env=self.recipe(pid)
        assert not env["legacy"] and env["environmentRecipe"]["visualType"]==family
        return pid,receipt,env["environmentRecipe"]
    def confirmed_plot_move(self,pid,plot,preferred):
        selected=None
        for x,z in preferred:
            if (x,z)==(plot["x"],plot["z"]):continue
            fields=dict(planetId=pid,plotId=plot["id"],x=x,z=z)
            pre=self.raw("/api/v2/surface/move-preview",**fields)
            if pre.status_code in (409,422):continue
            pre=ok(pre);assert pre["after"]["x"]==x and pre["after"]["z"]==z
            self.post("/api/v2/surface/move",**fields,previewToken=pre["previewToken"])
            selected=self.plot(pid,plot["noteId"]);assert (selected["x"],selected["z"])==(x,z);break
        assert selected
        return selected
    def approve_relation(self,src,dst,fragment):
        ops=[dict(id="link",kind="relation",action="create",reason="explicit synthetic relation",relation=dict(node=src["id"],target=dst["id"],kind="应用")),
            dict(id="proof",kind="evidence",action="attach",group="proof",reason="original synthetic source",evidence=dict(relationId="link",noteId=src["id"],sourceVersion=src["expected_version"],offset=src["body"].index(fragment),length=len(fragment),claim="限定条件的独立合成结论",conditions="测试合成条件",method="original",originIds=[]))]
        pre=self.post("/api/v2/changes/preview",title="D4真实关系依据",operations=ops)
        assert not pre["blocking"]
        receipt=self.post("/api/v2/changes/"+pre["proposalId"]+"/confirm",version=pre["version"],requestKey=str(uuid4()))
        relation=next(x for x in self.get("/api/v2/changes/relations")["relations"] if x["node"]==src["id"] and x["target"]==dst["id"])
        assert relation["status"]=="confirmed" and relation["independentCount"]==1
        return relation,receipt
    def unlock(self,plot):
        task=ok(self.c.post("/api/v1/tasks",params=self.q,json={"body_id":plot["knowledgeId"],"source":"学习日志","evidence":"D4 synthetic explicitly verified","scope":"D4合成学习","difficulty":"普通知识学习","output":"合成回答","criteria":[{"dimension":"理解","standard":"明确说明"},{"dimension":"应用","standard":"独立应用"}]}))
        route="/api/v1/tasks/"+task["id"]+"/verification";status=self.get(route)
        with ThreadingHTTPServer(("127.0.0.1",0),SyntheticVerifier) as provider:
            provider.calls=[];worker=Thread(target=provider.serve_forever,daemon=True);worker.start()
            try:
                for i in range(2):
                    req={"endpoint":"http://127.0.0.1:"+str(provider.server_port)+"/v1","model":"D4-synthetic-only","mode":"独立"}
                    status=ok(self.c.post(route,params=self.q,json={**req,"revision":status["revision"],"action":"ask"}))
                    status=ok(self.c.post(route,params=self.q,json={**req,"revision":status["revision"],"action":"answer","answer":"合成独立回答"+str(i)}))
                    assert status["history"][-1]["passed"]
                assert provider.calls==["ask","answer","ask","answer"]
            finally:provider.shutdown();worker.join(5)
        return task,status

def prepare(c,path):
    d=D4(c,path);assert not path.exists();d.post("/api/workspace",name="D4 isolated synthetic reclassification")
    fragment="独立合成观察：此范围内矩阵分块提高数据复用。"
    a=d.capture("D4 合成原始知识 A",fragment)
    b=d.capture("D4 合成知识 B","另一独立真实合成原文。")
    a2=d.capture("D4 合成原始知识 A2","分组中的独立原文。这里仅提及 D4 合成知识 B，不把文字提及当证明。 [明确正文引用](note:"+b["id"]+")")
    c1=d.capture("D4 合成知识 C","第三星域独立原文。")
    pa,ra,ea=d.domain("D4 原始湾岸","temperate-coast",[a,a2])
    pb,rb,eb=d.domain("D4 目标高地","rocky-highland",[b,a])
    pc,rc,ec=d.domain("D4 另一区湿地","wetland-archipelago",[c1])
    assert rb["reusedKnowledge"] and d.plot(pa,a["id"])["id"]==next(r["plotId"] for r in ra["reusedKnowledge"] if r["noteId"]==a["id"])
    original=d.plot(pa,a["id"])
    preferred=[(60,-112),(36,-112),(12,-112),(-36,-112)]
    original=d.confirmed_plot_move(pa,original,preferred)
    task,verification=d.unlock(original)
    original=d.plot(pa,a["id"])
    assert original["stage"]==1 and original["status"]=="unlocked" and original["evidenceTaskIds"]==[task["id"]]
    relation,approval=d.approve_relation(a,b,fragment)
    goal=ok(d.c.post("/api/v1/goals",params=d.q,json={"types":["探索"],"scope":"D4 synthetic plan","deadline":"2031-01-01","budget":"一周","outcome":"正式原知识","stages":[{"node":original["knowledgeId"]}]}))
    contributions=d.get("/api/v1/contributions")
    assert contributions and any(x for x in contributions)
    # Initialize old read-side tables before taking strict formal fingerprints.
    assert d.get("/api/session")["workspace"]["path"]==str(path)
    return {"A":a,"B":b,"A2":a2,"C":c1,"planetA":pa,"planetB":pb,"planetC":pc,
            "recipes":{pa:ea,pb:eb,pc:ec},"plot":original,"plotA2":d.plot(pa,a2["id"]),"plotB":d.plot(pb,b["id"]),
            "task":task,"verification":verification,"goal":goal,"contributions":contributions,"relation":relation,"approval":approval}






