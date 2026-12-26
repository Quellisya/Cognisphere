"""D4 actual organization and history API. Isolated fixture only; no direct DB edits."""
import argparse,json,tempfile
from pathlib import Path
from uuid import uuid4
from b1_browser import ROOT,server,spare_port
from d1_browser_guard import guard
from d34_cpu_guard import guard as cpu_only_guard
from d1_browser_feedback import dist_fingerprint
from d34_snapshot import freeze,same_candidate
from d2_api_helpers import service_client
from c3_browser import structural_tables,delta
from d4_fixture import D4,prepare,RECLASS,LIFE

PRESERVED_FIELDS=("id","noteId","knowledgeId","stage","status","evidenceTaskIds","recipe","scale")
def key():
    return str(uuid4())
def same_plot(old,new):
    assert all(old.get(k)==new.get(k) for k in PRESERVED_FIELDS),{k:(old.get(k),new.get(k)) for k in PRESERVED_FIELDS if old.get(k)!=new.get(k)}

def business(d,path,f):
    return {"notes":d.get("/api/v1/notes"),"relations":d.get("/api/v2/changes/relations"),"contributions":d.get("/api/v1/contributions"),
            "goals":d.get("/api/v1/goals"),"tasks":d.get("/api/v1/tasks"),
            "verification":d.get("/api/v1/tasks/"+f["task"]["id"]+"/verification")}

def history(d,planet):
    data=d.post(RECLASS+"/history",planetId=planet)
    assert isinstance(data["ports"],list)
    return data["ports"]

def request(f,mode,moves,new=None):
    data={"mode":mode,"reason":"D4 explicit synthetic author preview","requestKey":key(),"moves":moves}
    if new is not None:data["newPlanet"]=new
    return data

def assert_readonly(d,path,call):
    before=structural_tables(path)
    result=call()
    assert structural_tables(path)==before,delta(before,structural_tables(path))
    return result

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--cpu-only",action="store_true");a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/D4").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False);frozen=freeze();(out/"candidate-inputs.json").write_text(json.dumps(frozen,indent=1,ensure_ascii=False),"utf8")
    report={"status":"failed","indexSHA256":a.index_sha256,"scope":"True isolated product API, four synthetic loopback verifier calls; no real personal or paid provider."}
    root=Path(tempfile.mkdtemp(prefix="d4-real-retained-",dir=Path.home()/"AppData/Local/Temp"));port=spare_port();report["retainedSyntheticRoot"]=str(root)
    try:
        with (cpu_only_guard if a.cpu_only else guard)(out/"thermal.jsonl"):
            with server(root,port,1) as (url,volume),service_client(url) as c:
                path=volume/"workspace";f=prepare(c,path);d=D4(c,path);pa,pb,pc=(f[k] for k in ("planetA","planetB","planetC"));origin=f["plot"]
                before=business(d,path,f);fingerprint=structural_tables(path)
                # The source note has real existing projection in the destination,
                # and original physical hand-move was applied using true API.
                shared=[e for e in d.get("/api/v1/links") if e["node"]==f["A"]["id"] and e["target"]==pb and e["kind"]=="投影"];assert shared
                payload=request(f,"move",[{"plotId":origin["id"],"targetPlanetId":pb}])
                first=assert_readonly(d,path,lambda:d.post(RECLASS+"/preview",**payload))
                assert not first["blocking"],first
                assert first["migrations"][0]["plotId"]==origin["id"] and first["migrations"][0]["oldPosition"]=={"x":origin["x"],"z":origin["z"]}
                impact=first["impact"]
                assert any(n["noteId"]==f["A"]["id"] and n["version"]==f["A"]["expected_version"] for n in impact["notes"])
                assert impact["references"] and impact["relationships"] and impact["plans"] and impact["projects"] and impact["evidence"] and impact["relationshipEvidence"]
                cancel=assert_readonly(d,path,lambda:d.post(RECLASS+"/cancel",requestKey=payload["requestKey"],previewToken=first["previewToken"]))
                assert d.raw(RECLASS+"/confirm",**payload,previewToken=first["previewToken"]).status_code==409
                report["cancelledPreview"]={"preview":first,"cancel":cancel,"blockedOldToken":True}
                # Cancellation means abandoning the uncommitted preview, no writes.
                assert d.plot(pa,f["A"]["id"])==origin and structural_tables(path)==fingerprint
                bad=d.raw(RECLASS+"/confirm",**payload,previewToken="0"*64)
                assert bad.status_code==409 and structural_tables(path)==fingerprint
                payload={**payload,"requestKey":key()}
                commit=assert_readonly(d,path,lambda:d.post(RECLASS+"/preview",**payload))
                assert not commit["blocking"]
                moved=d.post(RECLASS+"/confirm",**payload,previewToken=commit["previewToken"])
                assert moved["changeId"];a1=d.plot(pb,f["A"]["id"]);same_plot(origin,a1)
                assert not any(p["id"]==origin["id"] for p in d.plots(pa))
                # Chosen original coordinates are legal common inland dry location.
                assert (a1["x"],a1["z"])==(origin["x"],origin["z"])
                assert d.post(RECLASS+"/confirm",**payload,previewToken=commit["previewToken"])==moved
                port_a=next(h for h in history(d,pa) if h["plotId"]==origin["id"])
                assert port_a["fromPlanetId"]==pa and port_a["toPlanetId"]==pb
                assert port_a["from"]=={"x":origin["x"],"z":origin["z"]}
                assert port_a["current"]=={"planetId":pb,"x":a1["x"],"z":a1["z"]}
                report["move"]={"receipt":moved,"source":origin,"current":a1,"originalPort":port_a}
                assert business(d,path,f)==before
                # Explicit merge two actual plots from different old planets into C.
                payload2=request(f,"merge",[{"plotId":a1["id"],"targetPlanetId":pc},{"plotId":f["plotA2"]["id"],"targetPlanetId":pc}])
                preview2=assert_readonly(d,path,lambda:d.post(RECLASS+"/preview",**payload2));assert not preview2["blocking"],preview2
                merged=d.post(RECLASS+"/confirm",**payload2,previewToken=preview2["previewToken"])
                a2=d.plot(pc,f["A"]["id"]);b2=d.plot(pc,f["A2"]["id"]);same_plot(a1,a2);same_plot(f["plotA2"],b2)
                # Original A history now resolves current C, not intermediate B;
                # no extra formal edge or source copy.
                latest=next(h for h in history(d,pa) if h["id"]==port_a["id"])
                assert latest["current"]=={"planetId":pc,"x":a2["x"],"z":a2["z"]} and latest["toPlanetId"]==pb
                assert business(d,path,f)==before
                report["merge"]={"preview":preview2,"receipt":merged,"currentA":a2,"currentA2":b2,"originalPortUpdated":latest}
                # Destination occupied: a preview must reveal a new safe coordinate,
                # or return an explicit blocker, not silently change live state.
                clash=request(f,"split",[{"plotId":a2["id"],"targetPlanetId":pb,"targetX":f["plotB"]["x"],"targetZ":f["plotB"]["z"]}])
                cl=assert_readonly(d,path,lambda:d.post(RECLASS+"/preview",**clash));report["collisionPreview"]=cl
                assert cl["blocking"] or cl["migrations"][0]["position"]!={"x":f["plotB"]["x"],"z":f["plotB"]["z"]}
                assert d.plot(pc,f["A"]["id"])==a2
                # User explicitly creates a new typed split destination.
                sky={b["id"]:b for b in d.get("/api/session")["bodies"]}
                payload3=request(f,"split",[{"plotId":b2["id"],"targetPlanetId":"new"}],{"galaxyId":sky[pc]["parent"],"name":"D4 isolated split new planet","visualType":"temperate-coast"})
                pre3=assert_readonly(d,path,lambda:d.post(RECLASS+"/preview",**payload3));assert not pre3["blocking"],pre3
                split=d.post(RECLASS+"/confirm",**payload3,previewToken=pre3["previewToken"])
                new_planet=next(b["id"] for b in d.get("/api/session")["bodies"] if b["name"]=="D4 isolated split new planet")
                same_plot(b2,d.plot(new_planet,f["A2"]["id"]))
                assert d.recipe(new_planet)["environmentRecipe"]["visualType"]=="temperate-coast"
                assert business(d,path,f)==before
                report["split"]={"preview":pre3,"receipt":split,"newPlanet":new_planet}
                # Environment change only on explicit approval; before/after real
                # plot identity/coord/recipe unchanged, historical seed restored.
                original_recipe=d.recipe(pc)["environmentRecipe"];before_plots=d.plots(pc)
                env_req={"planetId":pc,"reason":"D4 explicit environment trial","requestKey":key(),"targetVisualType":"temperate-coast"}
                env_pre=assert_readonly(d,path,lambda:d.post(RECLASS+"/environment/preview",**env_req));assert not env_pre["blocking"],env_pre
                assert d.recipe(pc)["environmentRecipe"]==original_recipe
                assert env_pre["before"]["recipe"]==original_recipe and env_pre["preservesCoordinates"]
                env_cancel=assert_readonly(d,path,lambda:d.post(RECLASS+"/cancel",requestKey=env_req["requestKey"],previewToken=env_pre["previewToken"]))
                assert d.raw(RECLASS+"/environment/confirm",**env_req,previewToken=env_pre["previewToken"]).status_code==409
                env_req={**env_req,"requestKey":key()}
                env_pre=assert_readonly(d,path,lambda:d.post(RECLASS+"/environment/preview",**env_req));assert not env_pre["blocking"]
                report["environmentCancel"]=env_cancel
                env_change=d.post(RECLASS+"/environment/confirm",**env_req,previewToken=env_pre["previewToken"])
                assert d.recipe(pc)["environmentRecipe"]["visualType"]=="temperate-coast" and d.plots(pc)==before_plots
                restore_req={"planetId":pc,"reason":"D4 explicit old environment replay","requestKey":key(),"restoreChangeId":env_change["changeId"]}
                restore_pre=assert_readonly(d,path,lambda:d.post(RECLASS+"/environment/preview",**restore_req));assert not restore_pre["blocking"]
                restored=d.post(RECLASS+"/environment/confirm",**restore_req,previewToken=restore_pre["previewToken"])
                assert d.recipe(pc)["environmentRecipe"]==original_recipe and d.plots(pc)==before_plots
                assert business(d,path,f)==before
                report["environment"]={"before":original_recipe,"changed":env_change,"restored":restored}
                # Actual limited style/scale edit then historical authored replay
                # remains the same entity and exact coordinate.
                style=a2["recipe"]["style"];new_style=next(x for x in ("jade","copper","slate") if x!=style)
                art=dict(planetId=pc,plotId=a2["id"],style=new_style,scale=1.1)
                art_pre=assert_readonly(d,path,lambda:d.post("/api/v2/surface/appearance-preview",**art))
                d.post("/api/v2/surface/appearance",**art,previewToken=art_pre["previewToken"])
                changed_art=d.plot(pc,f["A"]["id"]);assert changed_art["recipe"]["style"]==new_style
                art_event=next(r for r in d.post(RECLASS+"/history",planetId=pc)["appearanceHistory"] if r["plotId"]==a2["id"])
                replay_req={"plotId":a2["id"],"historySeq":art_event["historySeq"],"version":"before","reason":"D4 explicit old appearance replay","requestKey":key()}
                replay_pre=assert_readonly(d,path,lambda:d.post(RECLASS+"/appearance/preview",**replay_req));assert replay_pre["preservesCoordinates"]
                art_restored=d.post(RECLASS+"/appearance/confirm",**replay_req,previewToken=replay_pre["previewToken"])
                same_plot(a2,d.plot(pc,f["A"]["id"]));assert d.plot(pc,f["A"]["id"])==a2
                assert business(d,path,f)==before
                report["appearanceReplay"]={"change":art_event,"restore":art_restored}
                stable=structural_tables(path)
                (out/"fixture-identities.json").write_text(json.dumps(f,indent=1,ensure_ascii=False),"utf8")
            with server(root,port,2) as (url,volume),service_client(url) as c:
                d=D4(c,path)
                assert cl["blocking"] or cl["migrations"][0]["position"]!={"x":f["plotB"]["x"],"z":f["plotB"]["z"]}
                assert d.plot(pc,f["A"]["id"])==a2 and d.plot(new_planet,f["A2"]["id"])["id"]==b2["id"]
                assert d.recipe(pc)["environmentRecipe"]==original_recipe
                assert next(h for h in history(d,pa) if h["id"]==port_a["id"])["current"]==latest["current"]
                assert business(d,path,f)==before and structural_tables(path)==stable
                report["trueRestart"]={"persistentOriginalPort":port_a["id"],"currentPlanet":pc,"splitPlanet":new_planet,"sameBusiness":True}
                # Actual lifecycle preview after reclassification, not stale
                # D1 receipts: C currently holds shared original A/one independent
                # C plot. Permanent deletion cannot silently cascade.
                pcarchive=assert_readonly(d,path,lambda:d.post(LIFE+"/preview",planetId=pc,operation="archive"))
                assert not pcarchive["blocking"]
                d.post(LIFE+"/confirm",planetId=pc,operation="archive",previewToken=pcarchive["previewToken"])
                denied_delete=assert_readonly(d,path,lambda:d.post(LIFE+"/preview",planetId=pc,operation="delete"))
                assert denied_delete["blocking"] and denied_delete["impact"]["primaryPlots"]
                assert any(p["knowledgeId"]==a2["knowledgeId"] and p["destinations"] for p in denied_delete["impact"]["primaryPlots"])
                pcrestore=d.post(LIFE+"/preview",planetId=pc,operation="restore");assert not pcrestore["blocking"]
                d.post(LIFE+"/confirm",planetId=pc,operation="restore",previewToken=pcrestore["previewToken"])
                archive=assert_readonly(d,path,lambda:d.post(LIFE+"/preview",planetId=pa,operation="archive"))
                assert not archive["blocking"]
                archived=d.post(LIFE+"/confirm",planetId=pa,operation="archive",previewToken=archive["previewToken"])
                ah=next(h for h in history(d,pa) if h["id"]==port_a["id"]);assert ah["sourceArchived"] and not ah["sourceGone"]
                recover=assert_readonly(d,path,lambda:d.post(LIFE+"/preview",planetId=pa,operation="restore"));assert not recover["blocking"]
                recovered=d.post(LIFE+"/confirm",planetId=pa,operation="restore",previewToken=recover["previewToken"])
                re=next(h for h in history(d,pa) if h["id"]==port_a["id"]);assert not re["sourceArchived"] and not re["sourceGone"]
                assert business(d,path,f)==before
                archive=d.post(LIFE+"/preview",planetId=pa,operation="archive")
                d.post(LIFE+"/confirm",planetId=pa,operation="archive",previewToken=archive["previewToken"])
                deletion=assert_readonly(d,path,lambda:d.post(LIFE+"/preview",planetId=pa,operation="delete"));assert not deletion["blocking"],deletion
                assert d.raw(LIFE+"/confirm",planetId=pa,operation="delete",previewToken=deletion["previewToken"]).status_code>=400
                removal=d.post(LIFE+"/confirm",planetId=pa,operation="delete",previewToken=deletion["previewToken"],confirmPermanent=True)
                final=next(h for h in history(d,pa) if h["id"]==port_a["id"])
                assert final["sourceGone"] and final["current"]==latest["current"]
                assert business(d,path,f)==before
                report["lifecycleAfterReclass"]={"blockedSharedDelete":denied_delete,"archived":archived,"restored":recovered,"deletedOnlyOldPortalPlanet":removal,"portHistory":final}
            same_candidate(frozen,freeze());report["status"]="passed";report["sameProductionHashes"]=True
    except BaseException as exc:report["failure"]=str(exc);raise
    finally:(out/"d4-api-result.json").write_text(json.dumps(report,indent=1,ensure_ascii=False),"utf8")
if __name__=="__main__":main()








