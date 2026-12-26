"""Actual isolated S10 conversation grant API + owned synthetic provider.
No real accounts/fees/user data. Retain exact failures and successful receipts.
"""
from pathlib import Path
from tempfile import mkdtemp
from threading import Thread
from unittest.mock import patch
from uuid import uuid4
import json,os,sys
from b1_workspace_api import service,ok,status,select,body,save
from c3_approval_api import full
from s10_protocol_fixture import provider,Exchange

G="/api/v2/agent/grants"; C="/api/v2/guide"
def run(output):
    root=Path(mkdtemp(prefix="s10-grants-")).resolve();home=root/"home";ws=root/"workspace";other=root/"other"
    out={"status":"failed","syntheticOnly":True,"paidExternalCalls":0,"checks":[]}
    def check(name,**kw):out["checks"].append(dict(name=name,**kw))
    try:
        with patch.dict(os.environ,{"COGNISPHERE_LOCAL_FEE":"0.03","COGNISPHERE_ONLINE_FEE":"","COGNISPHERE_DAY_LIMIT":"100","COGNISPHERE_MONTH_LIMIT":"100"}), provider() as (model,endpoint):
            with service(home) as client:
                q={"path":str(ws)}
                ok(client.post("/api/workspace",json={**q,"name":"S10 isolated grant"}))
                ok(client.put(C+"/settings",json={**q,"mode":"local","endpoint":endpoint,"model":model.expected_model}))
                def grant(**kw):
                    return client.post(G,json={**q,**dict(purpose="conversation",capabilities=["chat"],maxCalls=2,maxInputChars=50000,maxOutputTokens=256,maxFeeCents=6,ttlSeconds=600,allowPaid=False),**kw})
                def send(g,prompt="synthetic scoped conversation"):return client.post(C+"/chat",json={**q,"prompt":prompt,"grantId":g["id"]})
                def read(g):return ok(client.post(G+"/"+g["id"]+"/query",json=q))
                def revoke(g):return ok(client.post(G+"/"+g["id"]+"/revoke",json={**q,"version":g["version"]}))
                before=full(ws)
                g=ok(grant())
                assert g["remaining"]==dict(calls=2,inputChars=50000,outputTokens=256,feeCents=6)
                assert g["outputPerCall"]==128 and not model.calls
                model.append(Exchange("user",reply="first owned response"),Exchange("user",reply="second owned response"))
                a=ok(send(g));assert a["reply"]=="first owned response" and a["agentGrant"]["remaining"]["calls"]==1
                b=ok(send(g));assert b["reply"]=="second owned response" and b["agentGrant"]["remaining"]["calls"]==0
                assert b["agentGrant"]["remaining"]["outputTokens"]==0 and b["agentGrant"]["remaining"]["feeCents"]==0
                status(send(g),429);assert len(model.calls)==2 and full(ws)==before
                check("multi-turn exact task budget, no repeated paid flag, no business writes",calls=2,remaining=b["agentGrant"]["remaining"])
                g=ok(grant(maxCalls=1,maxFeeCents=3)); status(client.post(G+"/"+g["id"]+"/revoke",json={**q,"version":999}),409)
                assert revoke(g)["state"]=="revoked";status(send(g),409);assert len(model.calls)==2
                check("CAS revoke, no request after revoke")
                g=ok(grant(maxCalls=1,maxFeeCents=3))
                model.append(Exchange("user",reply="must discard after revoke",delay=True));response=[]
                def work():response.append(send(g))
                worker=Thread(target=work);worker.start();assert model.started.wait(5)
                mid=read(g);assert mid["remaining"]["calls"]==0
                revoke(mid);model.release.set();worker.join(8);assert not worker.is_alive()
                status(response[0],409);assert len(model.calls)==3 and full(ws)==before
                check("actual in-flight admitted cost retained, later revoked response discarded")
                g=ok(grant()); ok(client.post("/api/workspace",json={"path":str(other),"name":"S10 other"}));ok(select(client,ws))
                assert read(g)["state"]=="scope-changed";status(send(g),409);assert len(model.calls)==3
                check("workspace activation ABA invalidates grant")
                g=ok(grant());ok(client.put(C+"/settings",json={**q,"mode":"local","endpoint":endpoint,"model":"S10-profile-changed"}))
                assert read(g)["state"]=="scope-changed";status(send(g),409);assert len(model.calls)==3
                check("profile revision invalidates grant")
                def new_scope(gids):
                    return ok(client.post(C+"/scopes",json={**q,"label":"owned scope", "galaxyIds":gids,"noteIds":[],"maxCalls":4,"maxInputChars":50000}))["id"]
                sid=new_scope([]);g=ok(grant(scopeId=sid));assert read(g)["state"]=="active"
                ok(client.post(C+"/scopes/"+sid+"/cancel",json=q));assert read(g)["state"]=="scope-changed"
                status(client.post(C+"/chat",json={**q,"prompt":"synthetic revoked parent","scopeId":sid,"grantId":g["id"]}),409)
                assert len(model.calls)==3;check("actual parent scope cancel changes grant state and denies send")
                star=body("Disposable S10 scope");ok(save(client,ws,[star]))
                sid=new_scope([star["id"]]);g=ok(grant(scopeId=sid));assert read(g)["state"]=="active"
                ok(save(client,ws,[]));assert read(g)["state"]=="scope-changed"
                status(client.post(C+"/chat",json={**q,"prompt":"synthetic removed galaxy","scopeId":sid,"grantId":g["id"]}),409)
                assert len(model.calls)==3;check("actual removed galaxy grants cannot send or report active")
                ok(client.put(C+"/settings",json={**q,"mode":"online","address":"https://example.invalid/v1","model":"unreachable","key":"fictional-not-a-key-"+uuid4().hex}))
                status(grant(),403);status(grant(allowPaid=True),429)
                assert len(model.calls)==3
                check("online no consent and unknown finite fee denied before any external request")
                ok(client.put(C+"/settings",json={**q,"mode":"skip","clearKey":True}))
                assert not model.errors
            out["status"]="pass";out["providerCalls"]=len(model.calls)
    finally:
        output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n","utf8")
    return out
if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),ensure_ascii=False))
