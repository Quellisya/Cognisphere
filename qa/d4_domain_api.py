"""D4 actual backend transaction, legacy source/port and recipe checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import argparse,json

from b1_workspace_api import service,ok,status
from c3_approval_api import full

DOMAIN="/api/v2/domain"
D4="/api/v2/reclassification"
SURF="/api/v2/surface"


def main(output=None):
    checks=[]
    with TemporaryDirectory(prefix="d4-api-") as tmp:
        root=Path(tmp);home,ws=root/"home",root/"workspace";q={"path":str(ws)}
        def post(c,url,**kw):return c.post(url,json={**q,**kw})
        def get(c,url,**kw):return ok(c.get(url,params={**q,**kw}))
        def capture(c,title):return ok(c.post("/api/v1/capture",params=q,headers={"Idempotency-Key":str(uuid4())},json={"body":"# "+title+"\n独立合成原文。","source":"D4 synthetic "+title}))
        def establish(c,name,typ,ns):
            draft=ok(post(c,DOMAIN+"/preview",mode="domain",galaxyName=name+" 星系",planetName=name+" 行星",visualType=typ,
                knowledge=[dict(id="n"+str(i),name=n["body"].splitlines()[0][2:],noteId=n["id"]) for i,n in enumerate(ns)]))
            assert not draft["blocking"],draft
            receipt=ok(post(c,DOMAIN+"/"+draft["proposalId"]+"/confirm",version=draft["version"],requestKey=str(uuid4())))
            return receipt["focusId"]
        def plot(c,planet,nid):return next(x for x in get(c,SURF,planetId=planet)["plots"] if x["noteId"]==nid)
        def data(mode,moves,**extra):return dict(mode=mode,reason="D4明确分类合成核验",requestKey=str(uuid4()),moves=moves,**extra)
        def move(p,target,**extra):return dict(plotId=p["id"],targetPlanetId=target,**extra)
        def commit(c,d):
            pre=ok(post(c,D4+"/preview",**d));assert not pre["blocking"],pre
            re=ok(post(c,D4+"/confirm",**d,previewToken=pre["previewToken"]))
            return pre,re
        def saved_note(c,n):return get(c,"/api/v2/library/note/"+n["id"])["note"]
        with service(home) as c:
            ok(c.post("/api/workspace",json={**q,"name":"D4 isolated core test"}))
            a,a2,b,dn=[capture(c,t) for t in ("原文A","原文A2","原文B","原文C")]
            pa=establish(c,"源湾岸","temperate-coast",[a,a2])
            pb=establish(c,"目标高地","rocky-highland",[b,a])
            pc=establish(c,"第三湿地","wetland-archipelago",[dn])
            aa=plot(c,pa,a["id"]);ab=plot(c,pa,a2["id"]);bb=plot(c,pb,b["id"]);cc=plot(c,pc,dn["id"])
            oldnotes=[saved_note(c,x) for x in (a,a2,b,dn)]
            # Manually move an actual lot to a safe and unoccupied coordinate.
            fields=dict(planetId=pa,plotId=aa["id"],x=60,z=-136)
            p=ok(post(c,SURF+"/move-preview",**fields))
            ok(post(c,SURF+"/move",**fields,previewToken=p["previewToken"]))
            aa=plot(c,pa,a["id"])
            before=full(ws)
            init=get(c,SURF+"/navigation")
            # Cancel a real split preview; the exact durable data is unchanged,
            # and the cancelled token cannot be submitted later.
            d=data("split",[move(aa,pb)])
            pre=ok(post(c,D4+"/preview",**d))
            assert not pre["blocking"] and pre["migrations"][0]["position"]=={"x":60,"z":-136}
            assert full(ws)==before
            ok(post(c,D4+"/cancel",requestKey=d["requestKey"],previewToken=pre["previewToken"]))
            status(post(c,D4+"/confirm",**d,previewToken=pre["previewToken"]),409)
            assert full(ws)==before
            d=data("split",[move(aa,pb)])
            pre,re=commit(c,d)
            repeat=ok(post(c,D4+"/confirm",**d,previewToken=pre["previewToken"]))
            assert repeat==re
            after=plot(c,pb,a["id"])
            assert after["id"]==aa["id"] and after["knowledgeId"]==aa["knowledgeId"] and after["stage"]==aa["stage"]
            assert (after["x"],after["z"])==(60,-136)
            assert plot(c,pa,a2["id"])==ab
            hist=ok(post(c,D4+"/history",planetId=pa))
            assert len(hist["ports"])==1
            harbor=hist["ports"][0]
            assert harbor["from"]=={"x":60,"z":-136} and harbor["current"]=={"planetId":pb,"x":60,"z":-136}
            nav=get(c,SURF+"/navigation")
            assert nav["links"]==init["links"] and len(nav["plots"])==len(init["plots"])
            assert harbor in nav["migrationPorts"]
            assert [saved_note(c,x) for x in (a,a2,b,dn)]==oldnotes
            checks.append(dict(test="real cancelled split, explicit retained placement, historical origin, repeated receipt",port=harbor))
            # An old address never becomes a new unrelated plot, even manually.
            fail=post(c,SURF+"/move-preview",planetId=pa,plotId=ab["id"],x=60,z=-136);status(fail,409)
            # Same spot as the existing B building or new river location fails
            # when explicitly requested; defaults may allocate real free space.
            blocked=data("move",[move(ab,pb,targetX=bb["x"],targetZ=bb["z"])])
            obs=ok(post(c,D4+"/preview",**blocked));assert obs["blocking"]
            status(post(c,D4+"/confirm",**blocked,previewToken=obs["previewToken"]),409)
            blocked=data("move",[move(ab,pb,targetX=445,targetZ=-260)])
            obs=ok(post(c,D4+"/preview",**blocked));assert obs["blocking"]
            status(post(c,D4+"/confirm",**blocked,previewToken=obs["previewToken"]),409)
            checks.append(dict(test="existing plot, historic harbor and new river explicit coordinates blocked"))
            # Explicit split into a new planet: no new formal knowledge and
            # stable old IDs; grouping may later merge into another target.
            sky=ok(c.get("/api/session"))["bodies"]
            galaxy=next(x["parent"] for x in sky if x["id"]==pa)
            request=data("split",[move(ab,"new")],newPlanet=dict(galaxyId=galaxy,name="新分类",visualType="wetland-archipelago"))
            pre,re=commit(c,request)
            new=pre["newPlanet"]["id"];real=plot(c,new,a2["id"]);assert real["id"]==ab["id"]
            assert len(get(c,SURF+"/navigation")["plots"])==len(init["plots"])
            merge=data("merge",[move(real,pb),move(cc,pb)])
            pre,re=commit(c,merge)
            assert len(pre["migrations"])==2
            for n,p in ((a2,ab),(dn,cc)):
                got=plot(c,pb,n["id"])
                assert (got["id"],got["knowledgeId"],got["noteId"],got["stage"])==(p["id"],p["knowledgeId"],p["noteId"],p["stage"])
            # Follow original A harbor after further explicit movement; historic
            # destination remains B, current destination resolves C.
            reclass=data("move",[move(after,pc)])
            pre,re=commit(c,reclass)
            newer=ok(post(c,D4+"/history",planetId=pa))["ports"][0]
            assert newer["id"]==harbor["id"] and newer["toPlanetId"]==pb and newer["current"]["planetId"]==pc
            assert [saved_note(c,x) for x in (a,a2,b,dn)]==oldnotes
            checks.append(dict(test="confirmed new classification planet; merged distinct group identities; chained history resolves actual current address",current=newer))
            # Empty new planet's previous recipe and exact seed restore. B3
            # ordinary editing must still refuse implicit visual changes.
            env1=get(c,DOMAIN+"/environment",planetId=new)["environmentRecipe"]
            e=dict(planetId=new,reason="D4显式配方测试",requestKey=str(uuid4()),targetVisualType="temperate-coast",seed=123456)
            epre=ok(post(c,D4+"/environment/preview",**e));assert not epre["blocking"],epre
            cancel_snapshot=full(ws)
            ok(post(c,D4+"/cancel",requestKey=e["requestKey"],previewToken=epre["previewToken"]))
            status(post(c,D4+"/environment/confirm",**e,previewToken=epre["previewToken"]),409)
            assert full(ws)==cancel_snapshot
            e["requestKey"]=str(uuid4())
            epre=ok(post(c,D4+"/environment/preview",**e));assert not epre["blocking"],epre
            re=ok(post(c,D4+"/environment/confirm",**e,previewToken=epre["previewToken"]))
            assert get(c,DOMAIN+"/environment",planetId=new)["environmentRecipe"]["seed"]==123456
            restore=dict(planetId=new,reason="精确恢复旧配方",requestKey=str(uuid4()),restoreChangeId=re["changeId"])
            epre=ok(post(c,D4+"/environment/preview",**restore));assert not epre["blocking"],epre
            ok(post(c,D4+"/environment/confirm",**restore,previewToken=epre["previewToken"]))
            assert get(c,DOMAIN+"/environment",planetId=new)["environmentRecipe"]==env1
            # D4 has no authority to silently change any existing location.
            unsafe=dict(planetId=pb,reason="未测新类型负控",requestKey=str(uuid4()),targetVisualType="polar-ice")
            epre=ok(post(c,D4+"/environment/preview",**unsafe))
            assert epre["blocking"] and epre["conflicts"]
            status(post(c,D4+"/environment/confirm",**unsafe,previewToken=epre["previewToken"]),409)
            checks.append(dict(test="explicit environment preview cancellation, stable previous recipe restore, unsafe existing plot blocking"))
            # Existing limited B3 style edit, then historical restore only.
            curr=plot(c,pc,a["id"])
            style=curr["recipe"]["style"];newstyle=next(s for s in ("jade","copper","slate") if s!=style)
            appearance=dict(planetId=pc,plotId=curr["id"],style=newstyle,scale=1.1)
            pp=ok(post(c,SURF+"/appearance-preview",**appearance))
            ok(post(c,SURF+"/appearance",**appearance,previewToken=pp["previewToken"]))
            hist=ok(post(c,D4+"/history",planetId=pc))
            h=next(x for x in hist["appearanceHistory"] if x["plotId"]==curr["id"])
            req=dict(plotId=curr["id"],historySeq=h["historySeq"],version="before",reason="历史外观恢复",requestKey=str(uuid4()))
            pp=ok(post(c,D4+"/appearance/preview",**req));assert pp["before"]["style"]==newstyle and pp["after"]["style"]==style
            ok(post(c,D4+"/appearance/confirm",**req,previewToken=pp["previewToken"]))
            final=plot(c,pc,a["id"]);assert final["recipe"]["style"]==style and final["scale"]==curr["scale"]
            for k in ("id","knowledgeId","noteId","x","z","stage","status"):assert final[k]==curr[k]
            checks.append(dict(test="limited historical appearance restore without identity/coord/stage change"))
            finalports=ok(post(c,D4+"/history"))["ports"]
            finalstate=full(ws)
        with service(home) as c:
            assert ok(post(c,D4+"/history"))["ports"]==finalports
            assert get(c,DOMAIN+"/environment",planetId=new)["environmentRecipe"]==env1
            assert full(ws)==finalstate
            checks.append(dict(test="actual backend restart persisted history and recipe, no writes on read"))
    result=dict(status="pass",boundary="actual isolated D4 core production API, no model/provider or GPU",checks=checks)
    if output:Path(output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    print("D4 core isolated checks passed:",len(checks))


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--output")
    main(parser.parse_args().output)
