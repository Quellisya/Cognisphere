"""Second native G0 run: true generated-city inspection cameras and 18s rain-night routes.

Use only under root's exclusive GPU authorization. UI clicks + passive CDP reads.
The fixed cameras and automatic pressure route are never called manual flight.
"""
from __future__ import annotations
import argparse
import importlib.util
import json
import math
from pathlib import Path
import sys
import threading
import time

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("g0_run1_driver",HERE/"capture-scale.py")
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
from capture import dedicated_chrome, emergency_stop, slot
from cdp import viewport
W,H=base.W,base.H
PLANET=base.PLANET
PATTERNS=(("G0S:k3","rotunda",3),("G0S:k32","terrace",4),("G0S:k35","arcade",3))
ROUTE_ID="g0-scale-dense-rain-night-v1"
def ensure(ok,msg):base.ensure(ok,msg)

def recompute_route(result,mode,backend,target_id):
    ensure(result["schema"]=="cognisphere-g0-scale-route-v1" and result["mode"]==mode and not result.get("error"),
           "invalid route result "+str(result.get("error")))
    f=result["fixture"];r=result["route"];actual=result["backend"]
    ensure(r["id"]==ROUTE_ID and r["durationMs"]==18000 and len(r["waypoints"])>=6 and
      f["planetId"]==PLANET and f["knowledgeId"]==target_id and f["recipeCount"]==10000
      and f["weather"]=="rain" and f["nightFraction"]>=.99 and f["originalProbes"]==0
      and f["native"]==[W,H],"actual generated rain-night fixture mismatch")
    ensure(actual["kind"]==backend and actual["actualSize"]==[W,H] and not actual["errors"] and not actual["lost"],
           "wrong native GPU draw path")
    frames=result["frames"];stamps=[x["rafMs"] for x in frames]
    ensure(len(stamps)>1 and all(math.isfinite(t) for t in stamps) and all(b>a for a,b in zip(stamps,stamps[1:])),
      "missing or invalid raw submitted timestamps")
    gaps=[b-a for a,b in zip(stamps,stamps[1:])];ordered=sorted(gaps)
    elapsed=stamps[-1]-stamps[0]
    full=int(elapsed//1000);bins=[0]*full
    for t in stamps[1:]:
        i=math.ceil((t-stamps[0])/1000)-1
        if 0<=i<full:bins[i]+=1
    pct=lambda q:ordered[math.ceil(len(ordered)*q)-1]
    stats={"frameCount":len(stamps),"intervalCount":len(gaps),"elapsedMs":elapsed,
           "p50Ms":pct(.50),"p95Ms":pct(.95),"p99Ms":pct(.99),"maxMs":max(gaps),
           "meanFps":len(gaps)*1000/elapsed,"fullSeconds":full,"perFullSecond":bins,
           "minimumFullSecondFps":min(bins),"over33_4":sum(g>33.4 for g in gaps)}
    ensure(elapsed>=18000 and full>=18,"route shorter than required 18 seconds")
    for k,v in stats.items():
        orig=result["stats"].get(k)
        if isinstance(v,list):ensure(orig==v,"per-second raw recompute differs")
        else:ensure(isinstance(orig,(int,float)) and math.isclose(v,orig,abs_tol=1e-6),"raw route "+k+" differs")
    observations=result["observations"]
    ensure(len(observations)>=18,"missing timed path observations")
    positions=[];lod_counts=[];gpu_draw=[]
    for sample in observations:
        d=sample["data"];s=d["stream"];w=d["world"];draw=d["draw"]
        ensure(d["probeCount"]==0 and w["weather"]=="rain" and w["nightFraction"]>=.99 and w["precipitation"]>0,
               "logical probe substituted or non-rain/night path")
        ensure(s["totalRecords"]==10000 and s["planetId"]==PLANET and s["planetRecords"]==6000,
               "planet/total recipe counts do not match real fixture")
        counts=s["visibleByLOD"]
        # Eligibility and actual graphics submission are two distinct observations.
        assembled=sum(x["assembledRecipes"] for x in counts.values())
        enabled=sum(x["structures"] for x in counts.values())
        ensure(assembled>0 and enabled>0 and draw["renderCalls"]>0 and draw["triangles"]>0,
               "route lacks procedural geometry / actual renderer submission")
        positions.append(tuple(d["actualCamera"]["position"]))
        lod_counts.append({"phaseSec":sample["poseTimeMs"]/1000,"sceneEligibleStructures":enabled,
             "near":counts["near"]["assembledRecipes"],"mid":counts["mid"]["assembledRecipes"],"far":counts["far"]["assembledRecipes"]})
        gpu_draw.append({"phaseSec":sample["poseTimeMs"]/1000,"actualDrawCalls":draw["renderCalls"],
                         "actualTriangles":draw["triangles"],"textureCount":draw["textureCount"]})
    ensure(len(set(positions))>6,"route only repeated a static camera")
    if mode=="locked":
        ensure(not result.get("qualityTransitions") and all(x["level"]==0 for x in frames),"locked quality changed")
    return {"route":r,"fixture":f,"mode":mode,"rawStats":stats,
            "extremeMinimum30TargetMet":stats["minimumFullSecondFps"]>=30,
            "observations":len(observations),"sceneEligibility":lod_counts,"wholeSceneGpuDraw":gpu_draw,
            "qualityChanges":result.get("qualityTransitions",[]),"proceduralWarmup":result.get("proceduralWarmup"),
            "boundary":"fixed programmatic rain/night route, not user-driven flight; eligible counts are not pixel visibility"}

class ArtJourney(base.Journey):
    def loc(self,id):
        self.open_learning("search")
        row=self.search(id,id)
        self.click(row+" [data-g0-action=locate]")
        g=self.wait_location(selected=id,planet=PLANET)
        return self.identity(g,id,PLANET)

    def inspect(self,mode,id):
        self.open_panel()
        self.click("#scale-"+mode)
        def ready():
            x=self.js("(() => {const p=a2.describe().inspection;return p&&p.name==="+json.dumps("scale-"+mode)+
                      "&&p.knowledgeId==="+json.dumps(id)+"&&p.manualFlight===false?p:null;})()")
            return x
        fixed=self.wait(ready,"actual fixed "+mode+" inspection",12)
        self.wait(lambda:self.js("(() => {const g=g0Scale.describe();return g.visible&&!!g.stream&&g.stream.visibleByLOD&&"
                                 "Object.values(g.stream.visibleByLOD).some(x=>x.structures>0)&&g.scopeReady;})()"),
                  "procedural city structures in inspection view",15)
        self.sleep(.42)  # settle geometry; outside any timed pressure window
        return fixed

    def verify_recipe(self,id,archetype,stage):
        g=self.scale()
        p=g["focused"]
        identity=self.identity(g,id,PLANET)
        ensure(p["recipe"]["archetype"]==archetype and p["stage"]==stage and p["recipe"]["version"]==1,
               "actual focused record recipe differs")
        return dict(identity,recipe=p["recipe"],stage=p["stage"])

    def hybrid_inspection(self):
        # S07, same live planet/scene, not a composited image or a separate sample.
        hybrid_id="G0S:k9762"
        pose=self.inspect("hybrid",hybrid_id)
        # The hybrid overview can be beyond the near LOD radius. Require exact
        # actual location/identity, but do not incorrectly demand near batches.
        g=self.wait(lambda:(lambda q:q if q and q.get("scopeReady") and q.get("focusedId")==hybrid_id
                    and q.get("projectionPlanet")==PLANET
                    and any(e.get("type")=="exact-plot-located" and e.get("id")==hybrid_id
                        and e.get("source")=="hybrid" for e in q.get("events",[])) else None)(self.scale()),
                    "exact hybrid location and retained same-planet identity",12)
        identity=self.identity(g,hybrid_id,PLANET)
        proof=self.js("g0Scale.describe().hybrid")
        ensure(proof is not None,"same-world hybrid receipt missing")
        d=self.shot("hybrid-legacy-procedural-overview")
        after=self.js("g0Scale.describe().hybrid")
        base.save(self.out/"hybrid-receipt.json",{"beforeScreenshot":proof,"afterScreenshot":after,
          "identity":identity,"inspection":pose,"actualCamera":d["camera"],
          "source":"native CDP click on #scale-hybrid, not a generated composite"})
        old=proof["legacy"];new=proof["procedural"]
        eligible=sum(v["structures"] for v in new["stream"]["visibleByLOD"].values())
        event=next((x for x in reversed(g["events"]) if x["type"]=="exact-plot-located"
                    and x.get("id")==hybrid_id and x.get("source")=="hybrid"),None)
        checks={"sameScene":proof.get("sameScene") is True,
            "originalLandmarkEligible":old.get("landmarkId")=="landmark.ai.core" and old.get("landmarkSceneEnabled") is True,
            "originalLandmarkInsideFrustum":(old.get("landmarkScreenProjection") or {}).get("insideFrustum") is True,
            "newRecipeEligible":new.get("sceneEnabled") is True and new.get("targetId")==hybrid_id and eligible>0,
            "newRecipeInsideFrustum":(new.get("screenProjection") or {}).get("insideFrustum") is True,
            "exactHybridLocate":event is not None,
            "sameWorldAfterScreenshot":bool(after and after.get("sameScene") and after["procedural"]["targetId"]==hybrid_id),
            "nativeRealDraw":proof["renderer"]["kind"]==self.backend and proof["renderer"]["actualSize"]==[W,H]
                 and proof["renderer"]["draw"]["renderCalls"]>0 and proof["renderer"]["draw"]["triangles"]>0}
        self.diag["hybrid"]={"checks":checks,"geometricReceiptPassed":all(checks.values()),
            "originalMatrixSceneEnabled":old.get("matrixSceneEnabled"),
            "sceneEligibleStructures":eligible,"currentTarget":identity,"actualCamera":d["camera"],
            "actualWholeSceneDraw":d["render"]["draw"],"event":event,
            "receipt":"hybrid-receipt.json","screenshot":"hybrid-legacy-procedural-overview.png",
            "manualScreenshotReview":"pending independent visual inspection; NDC/geometry do not prove rendered recognizability"}
        # Preserve ability to see the original precision art in the same world. A2's
        # mechanical landmark is intentionally not a knowledge entrance. Never invent
        # a trusted pick for it or treat a fixed camera as manual flight.
        self.diag["originalPrecisionViews"]={}
        self.click("#control-toggle");self.click("[data-a2-tab=show]")
        for mode,subject in (("door","math.matrix-multiplication.research-center"),("landmark","landmark.ai.core")):
            button="[data-a2-intent=camera][data-a2-value="+mode+"]"
            if not self.coordinates(button):
                self.diag["originalPrecisionViews"][mode]={"available":False,"reason":"original UI control not enabled/reachable in candidate"}
                continue
            self.click(button)
            def ready():
                q=self.js("a2.describe().inspection")
                return q if q and q.get("name")==mode and q.get("subject")==subject else None
            q=self.wait(ready,"original fixed "+mode+" inspection",8)
            self.click("[data-a2-control=close]")
            self.sleep(.35)
            d=self.shot("original-"+mode+"-close")
            raw=self.js("g0Scale.describe().hybrid")
            meters=q.get("actualMetres")
            self.diag["originalPrecisionViews"][mode]={"available":True,"inspection":q,
                "actualFixedRayTriangle":isinstance(q.get("face"),int) and isinstance(meters,(int,float)),
                "within3to5m":isinstance(q.get("face"),int) and isinstance(meters,(int,float)) and 3<=meters<=5,
                "sameWorldReceipt":raw,"camera":d["camera"],"screenshot":"original-"+mode+"-close.png",
                "notManualFlight":True,"notTrustedBuildingPick":True}
            self.click("#control-toggle");self.click("[data-a2-tab=show]")
        self.click("[data-a2-control=close]")
        self.loc(PATTERNS[0][0])

    def exercise_art(self):
        """Only actual fixture controls; explicit confirm, restore, and replay receipts."""
        id=PATTERNS[0][0]
        self.inspect("near",id)
        before=self.scale()["focused"]
        original=before["recipe"]
        target_style=next(style for style in ("jade","copper","slate") if style!=original["style"])
        target_rev=1 if original["artRevision"]==2 else 2
        result={"before":before,"events":{},"screenshotReview":"pending separate visual review"}
        self.diag["artExercise"]=result
        stable=("knowledgeId","buildingId","planetId","districtId","stage","plot")
        def same_identity(q):
            return all(q[k]==before[k] for k in stable)
        def preview(style,revision,tag):
            self.open_panel()
            self.select("#scale-style",style);self.select("#scale-art-revision",revision)
            present=self.scale()["focused"];self.click("#scale-recipe-preview")
            def ready():
                g=self.scale()
                draft=g["presentation"]["recipeDraft"]
                return g if draft and draft["knowledgeId"]==id and draft["to"]["style"]==style and draft["to"]["artRevision"]==revision else None
            g=self.wait(ready,"actual recipe preview "+tag,12)
            draft=g["presentation"]["recipeDraft"]
            ensure(draft["visual"] is True and g["focused"]==present,
                   "preview must have actual near geometry and leave committed record unchanged")
            result[tag]={"draft":draft,"committed":g["focused"],
                         "event":next(e for e in reversed(g["events"]) if e["type"]=="recipe-previewed" and e["id"]==id)}
            self.click("#scale-panel > summary");self.sleep(.25);self.shot("art-"+tag)
            self.open_panel()
        def confirmation(style,revision,tag):
            self.click("#scale-recipe-confirm")
            def ready():
                g=self.scale();r=g["focused"]
                return g if g["scopeReady"] and r["recipe"]["style"]==style and r["recipe"]["artRevision"]==revision and not g["presentation"]["recipeDraft"] else None
            g=self.wait(ready,"actual recipe confirmation "+tag,16)
            ensure(same_identity(g["focused"]) and g["authoritativeWrites"]==0,
                   "recipe update altered knowledge, plot or stage")
            ev=next(e for e in reversed(g["events"]) if e["type"]=="recipe-confirmed" and e["id"]==id
                    and e["recipe"]["style"]==style and e["recipe"]["artRevision"]==revision)
            ensure(ev["authoritativeWrites"]==0,"recipe confirmation has nonzero authority writes")
            result[tag]={"focused":g["focused"],"event":ev}
            if self.js("document.querySelector('#scale-panel').open"):self.click("#scale-panel > summary")
            self.inspect("near",id);self.shot("art-"+tag)
        self.shot("art-original")
        preview(target_style,target_rev,"preview-cancel")
        self.click("#scale-recipe-cancel")
        g=self.wait(lambda:(lambda q:q if not q["presentation"]["recipeDraft"] else None)(self.scale()),
                    "actual preview cancellation")
        ensure(g["focused"]==before,"cancel changed committed recipe")
        result["cancel"]={"focused":g["focused"],"event":next(e for e in reversed(g["events"])
                         if e["type"]=="recipe-preview-cancelled" and e["id"]==id)}
        preview(target_style,target_rev,"preview-confirm")
        confirmation(target_style,target_rev,"confirmed")
        preview(original["style"],original["artRevision"],"preview-restore")
        confirmation(original["style"],original["artRevision"],"restored")
        ensure(same_identity(self.scale()["focused"]),"restored record identity changed")
        self.open_panel();self.click("#scale-replay")
        def progress():
            g=self.scale();r=g["presentation"]["replay"]
            return g if r and r["knowledgeId"]==id and .12<=r["progress"]<.8 else None
        g=self.wait(progress,"genuine construction progression",4,pause=.15)
        result["replayProgress"]=g["presentation"]["replay"]
        result["replayStart"]=next(e for e in reversed(g["events"]) if e["type"]=="growth-replay-start" and e["id"]==id)
        self.click("#scale-panel > summary");self.shot("art-replay-in-progress")
        self.open_panel()
        # A slow screenshot may finish the five-second presentation. In that
        # case start another genuine replay then exercise Skip on it directly.
        if not self.scale()["presentation"]["replay"]:self.click("#scale-replay")
        self.click("#scale-skip")
        g=self.wait(lambda:(lambda q:q if not q["presentation"]["replay"] else None)(self.scale()),
                    "replay stopped by skip")
        skip=next(e for e in reversed(g["events"]) if e["type"]=="growth-replay-end" and e["id"]==id)
        ensure(skip["reason"]=="skip" and skip["realLearningWrites"]==0 and same_identity(g["focused"])
               and g["focused"]["recipe"]["style"]==original["style"] and g["focused"]["recipe"]["artRevision"]==original["artRevision"],
               "replay skip or identity/authority receipt differs")
        result["replaySkip"]=skip;result["final"]=g["focused"]
        self.click("#scale-panel > summary");self.shot("art-replay-skipped")
        result["completed"]=True
        base.save(self.out/"art-exercise-receipt.json",result)

    def inspections(self,hybrid_only=False,exercise_art=False):
        self.open_panel();self.select("#scale-count",10000)
        self.wait(lambda:(lambda g:g if g and g.get("selectedTier")==10000 and g.get("scopeReady") else None)(self.scale()),
                  "real 10000 recipe tier",35)
        self.select("#scale-planet",PLANET)
        self.click("#scale-locate");self.wait_location(selected=PATTERNS[0][0],planet=PLANET)
        self.hybrid_inspection()
        if hybrid_only:
            if exercise_art:self.exercise_art()
            return
        all_cameras=[]
        for i,(id,archetype,stage) in enumerate(PATTERNS):
            if i:self.loc(id)
            recipe=self.verify_recipe(id,archetype,stage)
            if i==0:
                pose=self.inspect("overview",id)
                d=self.shot("day-procedural-city-overview")
                stream=d["scale"]["stream"];eligible=sum(r["structures"] for r in stream["visibleByLOD"].values())
                ensure(eligible>1,"overview lacks multiple generated buildings")
                self.diag["overview"]={"inspection":pose,"actualCamera":d["camera"],"sceneEligibleStructures":eligible,
                    "lod":stream["visibleByLOD"],"actualWholeSceneDraw":d["render"]["draw"]}
                all_cameras.append(d["camera"]["position"])
            side_pose=self.inspect("side",id)
            side=self.shot(archetype+"-oblique")
            near_pose=self.inspect("near",id)
            near=self.shot(archetype+"-near")
            hit=self.near_pick(id,PLANET)
            self.diag["archetypes"].append({"identity":recipe,"sideInspection":side_pose,"nearInspection":near_pose,
                "sideCamera":side["camera"],"nearCamera":near["camera"],
                "sideWholeSceneDraw":side["render"]["draw"],"nearWholeSceneDraw":near["render"]["draw"],
                "nearTriangle":hit,"sideSceneEligible":side["scale"]["stream"]["visibleByLOD"],
                "nearSceneEligible":near["scale"]["stream"]["visibleByLOD"]})
            all_cameras.extend([side["camera"]["position"],near["camera"]["position"]])
            ensure(side["camera"]["position"]!=near["camera"]["position"],"near and side cameras were identical")
        ensure(len(set(tuple(x) for x in all_cameras))==len(all_cameras),"repeated camera used as multi-view evidence")
        # Restore one exact anchor to make locked/adaptive route directly comparable.
        self.loc(PATTERNS[0][0]);self.verify_recipe(*PATTERNS[0]);self.inspect("overview",PATTERNS[0][0])

    def cool_for_route(self):
        row=base.host_sample();self.diag["hardware"].append(row)
        if row["tempC"]<69:return
        self.open_learning("search")
        try:
            def safe():
                q=base.host_sample();self.diag["hardware"].append(q)
                return q if q["tempC"]<68 else None
            self.wait(safe,"temperature recovery below 68C before next route",30,pause=.8)
        finally:
            self.close_learning()
        row=base.host_sample();self.diag["hardware"].append(row)
        ensure(row["tempC"]<70,"refuse route start at or above 70C")

    def route(self,mode):
        self.cool_for_route()
        self.open_panel();self.select("#scale-pressure-mode",mode)
        before=base.host_sample();self.diag["hardware"].append(before)
        ensure(before["tempC"]<70,"route start temperature must be below 70C")
        self.click("#scale-pressure-start")
        # Internal warmup up to 4.9s + genuine 18s timed path + explicit drain.
        # DO NOT call any CDP eval, capture/screenshot, or raw export during this window.
        self.sleep(25.7)
        def got():
            q=self.js("g0Scale.pressureResult()")
            done=self.js("!a2.describe().benchmarkBusy")
            return q if q and q.get("mode")==mode and done else None
        result=self.wait(got,"complete procedural rain-night "+mode+" route",12,pause=1.0)
        base.save(self.out/(mode+"-programmatic-rain-night.json"),result)
        self.diag["pressure"][mode]=recompute_route(result,mode,self.backend,PATTERNS[0][0])
        print("PRESSURE",mode,self.diag["pressure"][mode]["rawStats"]["minimumFullSecondFps"],flush=True)

    def rain_screenshot(self,id):
        # Route intentionally restores settings. Use the existing real application controls,
        # then take the static rain-night illustration OUTSIDE both pressure samples.
        self.inspect("overview",id)
        self.click("#control-toggle");self.click("[data-a2-tab=environment]")
        lock="[data-a2-intent=lock]"
        if self.js("document.querySelector("+json.dumps(lock)+").checked"):self.click(lock)
        self.click("[data-a2-intent=preset][data-a2-value=night]")
        self.wait(lambda:self.js("a2.describe().world.environment.nightFraction")>=.99,"night preset applied",10)
        self.click("[data-a2-intent=weather][data-a2-value=rain]")
        self.wait(lambda:self.js("a2.describe().world.environment.weather")== "rain","rain weather applied",10)
        if not self.js("document.querySelector("+json.dumps(lock)+").checked"):self.click(lock)
        self.click("[data-a2-control=close]")
        self.sleep(.35)
        d=self.shot("rain-night-procedural-city-overview")
        self.diag["rainImage"]={"environment":self.js("a2.describe().world.environment"),"camera":d["camera"],
                       "inspection":self.js("a2.describe().inspection"),"outsideTiming":True,
                       "sceneEligible":d["scale"]["stream"]["visibleByLOD"],"actualGpuDraw":d["render"]["draw"]}

def run(args):
    out=Path(args.out).resolve()
    ensure(out.is_relative_to(HERE) and out!=HERE,"output must be a new directory in performance/")
    out.mkdir(parents=True,exist_ok=False)
    diag={"schema":"cognisphere-g0-scale-art-pressure-driver-v1","date":base.stamp(),"backend":args.backend,
          "images":{},"states":{},"archetypes":[],"pressure":{},"hardware":[],"ok":False,"captureComplete":False,
          "limitations":["Fixed cameras and programmed route are NOT natural manual flight.",
               "10k universe fixture, ML planet6000; no claim of 10k simultaneous high-quality models.",
               "Scene eligibility and whole-scene GPU counters independent, not exact covered pixels.",
               "No G0 creator approval implied."]}
    stopping=threading.Event();hot=threading.Event();owned={};prev=None;network=None
    deadline=time.monotonic()+args.max_seconds
    def abort(reason,row=None):
        diag["abort"]={"reason":reason,"preStopC":78,"hardLimitC":82,"observed":row,"at":base.stamp()}
        hot.set();emergency_stop(owned)
    def monitor():
        nonlocal prev
        while not stopping.wait(.40):
            try:
                x=base.host_sample();diag["hardware"].append(x)
                r=base.abort_reason(x,prev);prev=x
                if r:abort(r,x);return
                if time.monotonic()>deadline:abort("total-runtime-bound");return
            except Exception as e:abort("hardware-read-unavailable",{"detail":str(e)});return
    def thermal():
        if hot.is_set():raise RuntimeError("safety watchdog aborted: "+str(diag.get("abort")))
        if time.monotonic()>deadline:abort("total-runtime-bound");raise RuntimeError("runtime budget exhausted")
    monitor_thread=threading.Thread(target=monitor,daemon=True)
    try:
      server=base.load_candidate_server()
      with slot(),server.serving() as local:
        ensure(local.startswith("http://127.0.0.1:"),"not loopback")
        prev=base.host_sample();diag["hardware"].append(prev);base.initial_safe(prev);monitor_thread.start()
        with dedicated_chrome(args.chrome,hot,owned) as (c,version,devices,denied):
          d=ArtJourney(c,args.backend,out,diag,thermal)
          diag.update(chrome=version,devices=devices,viewport=[W,H],loopbackOnly=True)
          try:
            viewport(c,[W,H]);c.call("Page.navigate",{"url":local+base.ENTRY+"?backend="+args.backend})
            d.wait(lambda:d.js("!!(window.a2?.flags?.().ready && window.g0Scale?.describe?.())"),
                   "actual G0 start",110)
            d.snapshot("boot");print("BOOT",flush=True)
            d.wait(lambda:(lambda g:g if g and g["fixtureReady"] and g["scopeReady"] else None)(d.scale()),"real isolated fixture",40)
            d.inspections(hybrid_only=args.hybrid_only,exercise_art=args.exercise_art)
            if not args.hybrid_only:
                for mode in args.modes:d.route(mode)
                d.rain_screenshot(PATTERNS[0][0])
            d.snapshot("final")
            thermal();diag["captureComplete"]=True
          except Exception:
            if not hot.is_set():
                try:diag["failureState"]=d.compact()
                except Exception:pass
            raise
          finally:
            network=base.successful_network_events(c.events,local);diag["network"]=network
            diag["blockedProxyRequests"]=len(denied.denied)
        stopping.set();monitor_thread.join(timeout=3);thermal()
        base.check_image_artifacts(out,diag)
        network["assets"]={}
        for path in network.pop("paths"):
            f=server.allowed(path);ensure(f is not None,"unexpected candidate asset")
            network["assets"][path]=base.checksum(f.read_bytes())
        ensure(not any(network[k] for k in ("external","writes","bad","errors","failed")),"network or runtime failure")
        if not args.hybrid_only and len(args.modes)==2:
            a,b=[diag["pressure"][m] for m in args.modes]
            ensure(a["route"]==b["route"] and a["fixture"]==b["fixture"],"locked/adaptive route or fixture differed")
        diag["allRequestedPressureTargetsMet"]=None if args.hybrid_only else all(diag["pressure"][m]["extremeMinimum30TargetMet"] for m in args.modes)
        diag["threeArchetypeNearDistanceEvidence"]=None if args.hybrid_only else all(x["nearTriangle"]["within3to5m"] for x in diag["archetypes"])
        diag["hybridOnly"]=args.hybrid_only
        diag["artExerciseRequested"]=args.exercise_art
        diag["hybridGeometricReceiptPassed"]=diag["hybrid"]["geometricReceiptPassed"]
        diag["ok"]=True  # Complete authentic evidence. Target failures are distinct fields, never hidden.
    except Exception as e:
        diag["failure"]=str(e);print("FAILED",e,file=sys.stderr,flush=True);raise
    finally:
        stopping.set()
        if monitor_thread.is_alive():monitor_thread.join(timeout=4)
        base.save(out/"capture.json",diag)
    return diag

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True)
    p.add_argument("--backend",choices=("webgpu","webgl2"),default="webgpu")
    p.add_argument("--chrome",default=base.DEFAULT_CHROME)
    p.add_argument("--modes",nargs="+",choices=("locked","adaptive"),default=["locked","adaptive"])
    p.add_argument("--max-seconds",type=float,default=240)
    p.add_argument("--hybrid-only",action="store_true",help="short supplementary same-world hybrid/legacy view, no pressure route rerun")
    p.add_argument("--exercise-art",action="store_true",help="with --hybrid-only, actual visual variant preview/cancel/confirm/restore and construction replay/skip")
    a=p.parse_args();ensure(30<=a.max_seconds<=360 and len(a.modes)==len(set(a.modes)),"bounded unique pressure modes")
    ensure(not a.exercise_art or a.hybrid_only,"--exercise-art requires --hybrid-only")
    d=run(a)
    print("COMPLETE evidence",d["ok"],"minimum targets",d["allRequestedPressureTargetsMet"],
          "three near distances",d["threeArchetypeNearDistanceEvidence"],
          "hybrid geometric receipt",d["hybridGeometricReceiptPassed"],"hybrid visual review pending",flush=True)
if __name__=="__main__":main()

