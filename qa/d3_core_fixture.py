"""D3 independent actual API helpers for permissions, signed evidence withdrawal/
restore, durable rejection, and scoped rollback; no DB injection or personal reads."""
from uuid import uuid4
from pathlib import Path
from d2_fixture import ok
from d2_provenance_fixture import create,CLAIM,X,Y,C3
from c3_browser import structural_tables,delta

class D3:
    def __init__(self,c,path):
        self.c=c;self.path=Path(path).resolve();self.q={"path":str(self.path)}
        assert self.path.name=="workspace" and self.path.is_relative_to((Path.home()/"AppData/Local/Temp").resolve())
    def get(self,route,**q):return ok(self.c.get(route,params={**self.q,**q}))
    def raw(self,route,**body):return self.c.post(route,json={**self.q,**body})
    def post(self,route,**body):return ok(self.raw(route,**body))
    def preview(self,title,ops):return self.post(C3+"/preview",title=title,operations=ops)
    def confirm_raw(self,plan):return self.raw(C3+"/"+plan["proposalId"]+"/confirm",version=plan["version"],requestKey=str(uuid4()))
    def confirm(self,plan):
        assert not plan["blocking"],plan
        return ok(self.confirm_raw(plan))
    def relation(self,id):
        return next(r for r in self.get(C3+"/relations")["relations"] if r["id"]==id)
    def effective(self,id):return any(r["id"]==id for r in self.get("/api/v1/links"))
    def policy(self,write,galaxy=None,revision=None):
        data={**self.q,"write":write,"expectedRevision":self.get(C3+"/policy")["revision"] if revision is None else revision}
        if galaxy is not None:data["galaxyId"]=galaxy
        return ok(self.c.put(C3+"/policy",json=data))
    def read_policy(self,galaxy,value):
        revision=self.get("/api/v2/library/policies")["revision"]
        return ok(self.c.put("/api/v2/library/policies",json={**self.q,"galaxyId":galaxy,"read":value,"send":"deny","expectedRevision":revision}))
    def capture(self,title,body):
        return ok(self.c.post("/api/v1/capture",params=self.q,headers={"Idempotency-Key":str(uuid4())},json={"body":"# "+title+"\n\n"+body,"source":"D3 independent synthetic origin"}))
    def proof_action(self,id,ids,action):
        assert action in ("withdraw","restore")
        ops=[dict(id=action+str(index),kind="evidence",action=action,reason="D3 explicit independent synthetic authorization",evidence={"relationId":id,"id":eid}) for index,eid in enumerate(ids)]
        before=structural_tables(self.path)
        plan=self.preview("D3 explicit "+action,ops)
        assert structural_tables(self.path)==before,delta(before,structural_tables(self.path))
        return self.confirm(plan)
    def ownership(self,note):
        nav=self.get("/api/v2/surface/navigation")
        plot=next(p for p in nav["plots"] if p["noteId"]==note)
        bodies={b["id"]:b for b in self.get("/api/session")["bodies"]}
        planet=bodies[plot["planetId"]]
        return planet["id"],planet["parent"]
    def formal_op(self,node,target,source,fragment):
        return [dict(id="link",kind="relation",action="create",reason="D3 explicit independent candidate",relation=dict(node=node,target=target,kind="应用")),
                dict(id="proof",kind="evidence",action="attach",reason="D3 precise actual source",evidence=dict(relationId="link",noteId=source["id"],sourceVersion=source["expected_version"],offset=source["body"].index(fragment),length=len(fragment),claim="合成条件下明确关系",conditions="合成独立条件",method="original",originIds=[]))]
    def explicit_withdraw_restore(self,fixture):
        rid=fixture["relation"];initial=self.relation(rid)
        xa=next(e["id"] for e in initial["evidence"] if e["noteId"]==fixture["originalA"]["id"] and e["conditions"]==X)
        ya=next(e["id"] for e in initial["evidence"] if e["noteId"]==fixture["originalA"]["id"] and e["conditions"]==Y)
        xb=next(e["id"] for e in initial["evidence"] if e["noteId"]==fixture["originalB"]["id"] and e["conditions"]==X)
        first=self.proof_action(rid,[xa],"withdraw");after_one=self.relation(rid)
        assert after_one["id"]==rid and after_one["status"]=="confirmed" and self.effective(rid)
        assert any(e["id"]==xb and e["valid"] and e["independent"] for e in after_one["evidence"])
        second=self.proof_action(rid,[ya,xb],"withdraw");after_all=self.relation(rid)
        assert after_all["id"]==rid and after_all["status"]=="pending" and not self.effective(rid)
        assert after_all["independentCount"]==0
        _,target_galaxy=self.ownership(fixture["right"]["id"])
        pre_policy=structural_tables(self.path)
        self.read_policy(target_galaxy,"deny")
        denied=self.preview("D3 source reading revoked",[
            dict(id="r",kind="evidence",action="restore",reason="must reject denied relationship endpoint",evidence={"relationId":rid,"id":xa})])
        assert denied["blocking"] and self.confirm_raw(denied).status_code==422
        self.read_policy(target_galaxy,"allow")
        assert structural_tables(self.path)==pre_policy
        third=self.proof_action(rid,[xa,ya],"restore");restored=self.relation(rid)
        assert restored["id"]==rid and restored["status"]=="confirmed" and self.effective(rid)
        assert {e["id"] for e in restored["evidence"]}=={e["id"] for e in initial["evidence"]}
        assert len([r for r in self.get(C3+"/relations")["relations"] if r["id"]==rid])==1
        return {"one":after_one,"none":after_all,"restored":restored,"changes":[first["changeId"],second["changeId"],third["changeId"]]}
    def authority_and_undo(self,fixture):
        a,b=fixture["originalA"],fixture["right"]
        _,ga=self.ownership(a["id"]);_,gb=self.ownership(b["id"]);assert ga!=gb
        frag=next(line for line in a["body"].splitlines() if line.startswith("原始 A") and "X" in line)
        ops=self.formal_op(a["id"],b["id"],a,frag)
        proposal=self.preview("D3 authorized cross domain proposal",ops);assert not proposal["blocking"]
        before=structural_tables(self.path)
        self.policy("deny",gb)
        assert self.confirm_raw(proposal).status_code==409
        denied=self.preview("D3 blocked destination",ops);assert denied["blocking"]
        assert structural_tables(self.path)==before
        self.policy("allow",gb);self.policy("deny",ga)
        denied2=self.preview("D3 blocked source",ops);assert denied2["blocking"]
        self.policy("allow",ga)
        assert self.confirm_raw(proposal).status_code==409
        allowed=self.preview("D3 reauthorized strict both endpoints",ops)
        receipt=self.confirm(allowed)
        relation=next(r for r in self.get(C3+"/relations")["relations"] if r["node"]==a["id"] and r["target"]==b["id"])
        assert self.effective(relation["id"])
        later=self.capture("D3 independently added afterwards","撤销旧批准不能删除此独立新原文。")
        before_undo=structural_tables(self.path)
        undo=self.post(C3+"/"+receipt["changeId"]+"/undo-preview",reason="D3 specifically undo prior candidate approval")
        assert structural_tables(self.path)==before_undo
        rev=self.confirm(undo)
        assert not self.effective(relation["id"])
        assert self.get("/api/v2/library/note/"+later["id"])["note"]["expected_version"]==later["expected_version"]
        assert self.effective(fixture["relation"])
        return {"initialProposal":proposal["proposalId"],"actualAllowed":receipt["changeId"],"actualUndo":rev["changeId"],"relationId":relation["id"],"lateNote":later["id"]}



