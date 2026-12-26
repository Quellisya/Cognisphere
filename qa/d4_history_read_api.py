"""Actual D4 history visibility: revoke endpoints, restart and restore read."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import argparse,json
from b1_workspace_api import service,ok,status
from c3_approval_api import full

D4="/api/v2/reclassification"
DOMAIN="/api/v2/domain"
SURF="/api/v2/surface"
LIFE=SURF+"/lifecycle"


def main(output=None):
    tests=[]
    with TemporaryDirectory(prefix="d4-history-rights-") as tmp:
        tmp=Path(tmp);home,ws=tmp/"home",tmp/"workspace";q={"path":str(ws)}
        def post(c,url,**kw):return ok(c.post(url,json={**q,**kw}))
        def get(c,url,**kw):return ok(c.get(url,params={**q,**kw}))
        def actual_note(c,nid):return get(c,"/api/v2/library/note/"+nid)["note"]
        def capture(c,title):return ok(c.post("/api/v1/capture",params=q,headers={"Idempotency-Key":str(uuid4())},json=dict(body="# "+title+"\n独立合成证据，用户本地原文。",source="历史权限合成测试")))
        def create(c,title,typ,n):
            pr=post(c,DOMAIN+"/preview",mode="domain",galaxyName=title+"星系",planetName=title+"行星",visualType=typ,
                    knowledge=[dict(id="note",name=n["body"].splitlines()[0][2:],noteId=n["id"])])
            assert not pr["blocking"],pr
            re=post(c,DOMAIN+"/"+pr["proposalId"]+"/confirm",version=pr["version"],requestKey=str(uuid4()))
            pid=re["focusId"]
            galaxy=next(x["parent"] for x in ok(c.get("/api/session"))["bodies"] if x["id"]==pid)
            return pid,galaxy
        def policy(c,galaxy,value):
            old=get(c,"/api/v2/library/policies")
            return ok(c.put("/api/v2/library/policies",json={**q,"galaxyId":galaxy,"read":value,"send":value,"expectedRevision":old["revision"]}))
        def move(c,plot,target,reason):
            d={"mode":"move","reason":reason,"requestKey":str(uuid4()),"moves":[{"plotId":plot["id"],"targetPlanetId":target}]}
            p=post(c,D4+"/preview",**d);assert not p["blocking"],p
            post(c,D4+"/confirm",**d,previewToken=p["previewToken"])
            return next(x for x in get(c,SURF,planetId=target)["plots"] if x["id"]==plot["id"])
        def check_hidden(c,old,reason_markers):
            h=post(c,D4+"/history")
            assert h["ports"]==[] and h["restrictedPortCount"]==len(old),h
            for port in old:
                partial=post(c,D4+"/history",planetId=port["fromPlanetId"])
                assert partial["ports"]==[] and partial["restrictedPortCount"]==1
                encoded=json.dumps(partial,ensure_ascii=False)
                for secret in (port["id"],port["changeId"],port["noteId"],port["knowledgeId"],port["plotId"],port["toPlanetId"],*reason_markers):
                    assert secret not in encoded,secret
            # Existing owner-local knowledge remains available; only the
            # new old-address authorization route is filtered.
            nav=get(c,SURF+"/navigation")
            assert nav["migrationPorts"]==[]
            assert any(x["id"]==old[0]["plotId"] for x in nav["plots"])
            return h
        with service(home) as c:
            ok(c.post("/api/workspace",json={**q,"name":"D4 history permission synthetic"}))
            a,b,d=[capture(c,t) for t in ("A权限原文","B合成目标","C合成目标")]
            pa,ga=create(c,"源域","temperate-coast",a)
            pb,gb=create(c,"中转域","rocky-highland",b)
            pc,gc=create(c,"当前域","wetland-archipelago",d)
            plot=get(c,SURF,planetId=pa)["plots"][0]
            original=actual_note(c,a["id"])
            reasons=("D4_PRIVATE_REASON_ALPHA","D4_PRIVATE_REASON_BETA")
            dest=move(c,plot,pb,reasons[0])
            current=move(c,dest,pc,reasons[1])
            old=post(c,D4+"/history")["ports"]
            assert len(old)==2 and all(x["current"]["planetId"]==pc for x in old)
            assert len(get(c,SURF+"/navigation")["migrationPorts"])==2
            stable=full(ws)
            # Different relevant original/intermediate/current endpoint
            # denials have the same no-pointer behavior.
            policy(c,gb,"deny")
            denied=check_hidden(c,old,reasons)
            assert actual_note(c,a["id"])==original
            assert full(ws)==stable
            tests.append(dict(test="historical intermediate denied, no old ID/reason/note/current leaked; ordinary local note unchanged",hidden=denied["restrictedPortCount"]))
        with service(home) as c:
            # read policy is local instance configuration, not data wipe
            hidden=check_hidden(c,old,reasons);assert actual_note(c,a["id"])==original
            assert full(ws)==stable
            tests.append(dict(test="after actual backend restart still hidden, original workspace data unchanged",hidden=hidden["restrictedPortCount"]))
            policy(c,gb,"allow")
            assert post(c,D4+"/history")["ports"]==old
            policy(c,ga,"deny")
            check_hidden(c,old,reasons)
            assert actual_note(c,a["id"])==original
            policy(c,ga,"allow")
            assert post(c,D4+"/history")["ports"]==old
            policy(c,gc,"deny")
            check_hidden(c,old,reasons)
            assert actual_note(c,a["id"])==original
            policy(c,gc,"allow")
            after=post(c,D4+"/history")
            assert after["restrictedPortCount"]==0 and after["ports"]==old
            assert get(c,SURF+"/navigation")["migrationPorts"]==old
            assert full(ws)==stable
            tests.append(dict(test="actual origin and current destination denied in turn, re-grant exact same port records and no formal writes"))
            # Explicit D1 removal of the original now non-owning planet
            # retains the true receipt but cannot create a visitable old sky.
            req=dict(planetId=pa,operation="archive")
            pr=post(c,LIFE+"/preview",**req);assert not pr["blocking"]
            post(c,LIFE+"/confirm",**req,previewToken=pr["previewToken"])
            req=dict(planetId=pa,operation="delete")
            pr=post(c,LIFE+"/preview",**req);assert not pr["blocking"]
            post(c,LIFE+"/confirm",**req,previewToken=pr["previewToken"],confirmPermanent=True)
            restored=post(c,D4+"/history",planetId=pa)["ports"]
            assert len(restored)==1 and restored[0]["sourceGone"] and restored[0]["id"]==next(x["id"] for x in old if x["fromPlanetId"]==pa)
            assert not any(x["fromPlanetId"]==pa for x in get(c,SURF+"/navigation")["migrationPorts"])
            assert actual_note(c,a["id"])==original
            tests.append(dict(test="D1 permanent deletion actual old source marked gone; no visitable port; original retained"))
    result=dict(status="pass",boundary="actual production APIs on isolated synthetic workspace, no model/GPU",tests=tests)
    if output:Path(output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    print("D4 historical read checks passed:",len(tests))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output")
    main(p.parse_args().output)
