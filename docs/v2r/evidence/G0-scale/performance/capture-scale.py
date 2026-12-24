"""G0 scale candidate: isolated actual CDP clicks and native GPU receipts.

This is a driver, not evidence of passing. Run only in root's exclusive GPU
window, with no other heavy tests. No user profiles, databases or remote APIs.
"""
from __future__ import annotations
import argparse
import base64
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
from datetime import datetime, timezone
from contextlib import contextmanager
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
SCALE = HERE.parent
A2_RUNTIME = SCALE.parent / "A2" / "runtime"
sys.path.insert(0, str(A2_RUNTIME))
# Reuse the proven lock, ephemeral genuine-Chrome CDP setup and watchdog close.
# No imports start a browser or server.
from capture import dedicated_chrome, emergency_stop, hardware, slot, stamp
from cdp import click_xy, viewport
from PIL import Image, ImageStat
try:
    import psutil
except ImportError:
    psutil = None

W, H = 2560, 1600
DEFAULT_CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
TIERS = (100, 1000, 10000)
PLANET = "P-ML-01"
CROSS_PLANET = "G0S:P-CSAPP"
CROSS_DISTRICT_ID = "G0S:k1003"
INDEX_ONLY_ID = "G0-IDX-000001"
ENTRY = "/docs/v2r/evidence/G0-scale/runtime/index.html"

def ensure(ok, message):
    if not ok:
        raise RuntimeError(message)

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8", newline="\n")

def checksum(data):
    return hashlib.sha256(data).hexdigest()

def load_candidate_server():
    source = SCALE / "runtime" / "serve.py"
    spec = importlib.util.spec_from_file_location("g0_scale_real_candidate_server", source)
    ensure(spec is not None and spec.loader is not None, "candidate server is not installed")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    ensure(module.ENTRY == ENTRY and callable(module.serving) and callable(module.allowed),
           "candidate server must expose expected isolated entry, serving and allowed")
    return module

def host_sample():
    row = hardware()
    if psutil is not None:
        row["hostCpuPercent"] = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()
        row["hostRamUsedMiB"] = round(mem.used/(1024*1024),2)
    return row

def initial_safe(row):
    ensure(row["tempC"] < 70 and row["util"] < 35,
           "wait until GPU temperature <70C and no unrelated heavy GPU load: "+str(row))

def abort_reason(row, previous=None):
    if row["tempC"] >= 82:
        return "hard-limit-observed"
    if row["tempC"] >= 78:
        return "pre-stop-temperature"
    # Optional more conservative early stop on a rapid rise near the 78C line.
    if previous and row["tempC"] >= 76 and row["tempC"]-previous["tempC"] >= 2:
        return "pre-stop-rapid-rise"
    return None

def successful_network_events(events, base):
    req=set();external=[];writes=[];errors=[];warnings=[];bad=[];failed=[]
    for typ,d in events:
        if typ == "Network.requestWillBeSent":
            q=d["request"]
            raw=q["url"].split("?",1)[0]
            if raw.startswith(base+"/"):
                path=urlsplit(raw).path
                req.add(path)
                desc=path
            elif raw.startswith(("blob:"+base+"/","data:","about:blank")):
                desc="local-non-file"
            else:
                desc=urlsplit(raw).netloc or raw[:80]
                external.append(desc)
            if q["method"] not in ("GET","HEAD"):
                writes.append([q["method"],desc])
        elif typ == "Network.responseReceived" and d["response"]["status"]>=400:
            bad.append([urlsplit(d["response"]["url"]).path,d["response"]["status"]])
        elif typ == "Network.loadingFailed":
            failed.append({"type":d.get("type"),"error":d.get("errorText"),"cancelled":d.get("canceled",False)})
        elif typ == "Runtime.exceptionThrown":
            e=d["exceptionDetails"]
            errors.append(str(e.get("exception",{}).get("description",e.get("text")))[:1000])
        elif typ == "Runtime.consoleAPICalled" and d.get("type") in ("error","warning","warn"):
            dest=errors if d["type"]=="error" else warnings
            dest.append(" ".join(str(a.get("value",a.get("description","")))[:1000] for a in d["args"]))
        elif typ == "Log.entryAdded" and d["entry"].get("level")=="error" and d["entry"].get("source")!="network":
            errors.append(str(d["entry"].get("text"))[:1000])
    return {"paths":sorted(req),"external":external,"writes":writes,"errors":errors,"warnings":warnings,"bad":bad,"failed":failed}

def safe_expr(selector):
    return json.dumps(selector,ensure_ascii=True)

class Journey:
    def __init__(self, c, backend, out, diag, thermal):
        self.c=c;self.backend=backend;self.out=out;self.diag=diag;self.thermal=thermal
        self.active=False
        self.captureName=None

    def js(self, expression):
        self.thermal()
        return self.c.js(expression)

    def wait(self, predicate, description, timeout=24, pause=.075):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            self.thermal()
            v=predicate()
            if v:return v
            time.sleep(pause)
        raise TimeoutError(description)

    def sleep(self, seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            self.thermal()
            time.sleep(min(.15,max(0,end-time.monotonic())))

    def scale(self):
        d=self.js("window.g0Scale?.describe?.()")
        if d and d.get("fixtureFault"):
            raise RuntimeError("candidate fixture failed: "+str(d["fixtureFault"]))
        return d

    def compact(self):
        d=self.js("""(()=>{const a=window.a2?.describe?.(),g=window.g0Scale?.describe?.();
          if(!a||!g)return null;
          return {ready:a.ready,fault:a.fault,frames:a.frames,display:a.display,transition:a.transition,
            current:a.nav?.current,camera:a.camera,render:a.render,quality:a.quality,
            authority:a.authority,scale:{fixtureReady:g.fixtureReady,scopeReady:g.scopeReady,
             selectedTier:g.selectedTier,availableRecipes:g.availableRecipes,selectedDistricts:g.selectedDistricts,
             projectionPlanet:g.projectionPlanet,stream:g.stream,roads:g.roads,focusedId:g.focusedId,
             visible:g.visible,renderPaused:g.renderPaused,position:g.position,learning:g.learning,
             authoritativeWrites:g.authoritativeWrites}};})()""")
        if d and d.get("fault"):
            raise RuntimeError("candidate graphics failed: "+str(d["fault"]))
        return d

    def verify_backend(self, d):
        b=d["render"]
        ensure(b["kind"]==self.backend and b["actualSize"]==[W,H] and not b["errors"] and not b["lost"],
               "real required backend/draw buffer not ready: "+str(b))
        if self.backend=="webgpu":
            ensure(b["first"]["commandBuffers"]>0 and b.get("device")=="GPUDevice"
                   and b.get("queue")=="GPUQueue" and b.get("context")=="GPUCanvasContext"
                   and [b["first"]["swapTexture"][x] for x in ("width","height")]==[W,H]
                   and not b.get("adapter",{}).get("isFallbackAdapter"),"genuine WebGPU receipt missing")
        else:
            ensure(b["first"]["drawingBuffer"]==[W,H] and "swiftshader" not in b["hardware"].lower(),
                   "genuine WebGL2 receipt missing")
        ensure(not any(v for v in d["authority"].values() if isinstance(v,(int,float))),
               "formal workspace or learning side effect")
        ensure(d["scale"]["authoritativeWrites"]==0,"scale wrote authoritative data")
        return d

    def coordinates(self, selector):
        return self.js("""(()=>{const e=document.querySelector("""+safe_expr(selector)+""");
          if(!e||e.disabled||!e.getClientRects().length)return null;
          e.scrollIntoView({block:'nearest'});const r=e.getBoundingClientRect();
          const x=r.x+r.width/2,y=r.y+r.height/2,t=document.elementFromPoint(x,y);
          return t&&(t===e||e.contains(t))&&r.width>0&&r.height>0?[x,y]:null;})()""")

    def click(self, selector, timeout=12):
        xy=self.wait(lambda:self.coordinates(selector),"clickable control "+selector,timeout)
        click_xy(self.c,*xy)
        self.thermal()

    def key(self, key, code, vk, modifiers=0):
        for kind in ("keyDown","keyUp"):
            self.thermal()
            self.c.call("Input.dispatchKeyEvent",{"type":kind,"key":key,"code":code,
                        "windowsVirtualKeyCode":vk,"nativeVirtualKeyCode":vk,"modifiers":modifiers})

    def open_panel(self):
        if not self.js("document.querySelector('#scale-panel')?.open===true"):
            self.click("#scale-panel > summary")
        ensure(self.js("document.querySelector('#scale-panel')?.open===true"),"scale workbench did not open")

    def select(self, selector, expected):
        expected=str(expected)
        values=self.js("Array.from(document.querySelector("+safe_expr(selector)+").options,o=>o.value)")
        ensure(expected in values,"requested option absent: "+selector+" "+expected)
        if self.js("document.querySelector("+safe_expr(selector)+").value")==expected:
            return
        self.click(selector)
        # Trusted native keyboard navigation. No value mutation/dispatchEvent via JS.
        self.key("Home","Home",36)
        for _ in range(values.index(expected)):
            self.key("ArrowDown","ArrowDown",40)
        self.key("Enter","Enter",13)
        self.wait(lambda:self.js("document.querySelector("+safe_expr(selector)+").value")==expected,
                  "native select changed "+selector,6)
        # Enter commits the native selection. Do not send Escape: the app uses it for Back.

    def field(self, selector, value):
        self.click(selector)
        self.key("a","KeyA",65,modifiers=2)
        self.c.call("Input.insertText",{"text":value})
        self.wait(lambda:self.js("document.querySelector("+safe_expr(selector)+").value")==value,"trusted search text committed",6)

    def begin(self, name):
        ensure(not self.active,"capture had an unclosed window")
        self.captureName=name
        receipt=self.js("g0Scale.startCapture("+json.dumps(name)+")")
        ensure(receipt is not False and receipt is not None,"capture not started")
        self.active=True

    def phase(self, key):
        if self.active:
            ensure(self.js("g0Scale.setCapturePhase("+json.dumps(key)+")") is not False,"phase not recorded")

    def stop(self):
        if not self.active:return None
        raw=self.js("g0Scale.stopCapture()")
        path=self.out/(self.captureName+".json")
        self.active=False
        ensure(raw and raw.get("schema")=="cognisphere-g0-scale-telemetry-v1","missing raw timing capture")
        save(path,raw)
        rec={"file":path.name,"integrity":raw.get("sampleIntegrityOk"),"invalid":raw.get("invalidReasons"),
             "summary":raw.get("summary"),"countSamples":len(raw.get("counts",[]))}
        self.diag["timings"][self.captureName]=rec
        print("TIMING",self.captureName,rec["integrity"],flush=True)
        return raw

    def snapshot(self, key):
        d=self.verify_backend(self.compact())
        self.diag["states"][key]=d
        return d

    def shot(self, name):
        ensure(not self.active,"screenshots forbidden during timed window")
        d=self.snapshot(name)
        q=self.c.call("Page.captureScreenshot",{"format":"png","fromSurface":True,
                      "captureBeyondViewport":False},timeout=18)
        raw=base64.b64decode(q["data"],validate=True)
        path=self.out/(name+".png")
        path.write_bytes(raw)
        # Actual image dimensions, hash and luma are checked after owned browser closes.
        self.diag["images"][name]={"path":path.name,"drawBuffer":d["render"]["actualSize"],
            "framesBefore":d["frames"],"display":d["display"],"focusedId":d["scale"]["focusedId"]}
        print("SHOT",name,flush=True)
        return d

    def cold_route(self):
        ensure(self.js("window.a2?.startup?.()") is not None,"old transfer instrument missing")
        self.click("#load-sample")
        self.wait(lambda:self.js("a2.projectTargets()?.['G-AI']?.origin?.xy"),"AI target displayed")
        def ray(id):
            xy=self.js("a2.projectTargets()["+json.dumps(id)+"]?.origin?.xy")
            ensure(xy and len(xy)==2,"actual target projection missing")
            click_xy(self.c,*xy)
        def layer(level, number):
            self.wait(lambda:(lambda f:f if f and f.get("layer")==level and not f.get("transition") else None)
                      (self.js("a2.flags()")), "actual destination "+level, 30)
            self.wait(lambda:self.js("a2.startup().transfers.filter(t=>t.status==='completed').length")>=number,
                      "destination submission "+level,10)
        self.begin("cold-transfers")
        ray("G-AI");layer("galaxy",1)
        self.phase("cold-return")
        self.click("#back");layer("universe",2)
        self.phase("warm-enter")
        ray("G-AI");layer("galaxy",3)
        self.stop()
        self.diag["candidateStartup"]=self.js("a2.startup()")
        self.snapshot("after-cold-route")

    def wait_location(self, selected=None, planet=None):
        def good():
            g=self.scale()
            if not g or not g.get("visible") or not g.get("focusedId") or not g.get("scopeReady"):
                return None
            if selected and g["focusedId"]!=selected:return None
            if planet and g["projectionPlanet"]!=planet:return None
            stream=g.get("stream") or {}
            lod=stream.get("visibleByLOD",{}).get("near",{})
            if not (lod.get("structures",0)>0 and lod.get("assembledRecipes",0)>0):
                return None
            last=next((r for r in reversed(g["events"]) if r.get("type")=="exact-plot-located"
                        and r.get("id")==g["focusedId"]),None)
            return g if last else None
        return self.wait(good,"actual near assembly after exact plot navigation",35)

    @staticmethod
    def last_loc(g):
        return next((e for e in reversed(g["events"]) if e["type"]=="exact-plot-located"),None)

    def identity(self,g,knowledge,planet):
        ensure(g["focusedId"]==knowledge and g["projectionPlanet"]==planet,
               "focused knowledge or planet differs from expected "+knowledge+" "+planet)
        last=self.last_loc(g)
        expected="building:"+knowledge
        # Compare actual current record with persisted identity, not merely a label.
        focus=g.get("focused")
        receipt=last.get("buildingId") if last else None
        ensure(receipt==expected,"located event building identity differs")
        if focus is not None:
            ensure(focus["knowledgeId"]==knowledge and focus["planetId"]==planet and focus["buildingId"]==expected,
                   "focused projection identity mismatch")
            receipt=focus["buildingId"]
        ensure(last and last["id"]==knowledge and last["planetId"]==planet and receipt==expected,
               "no independently reported building identity at exact location")
        return {"knowledgeId":knowledge,"buildingId":expected,"planetId":planet,
                "districtId":last["districtId"],"plot":last["plot"]}

    def near_pick(self,knowledge,planet):
        # Actual screen rays near the aimed center, through normal trusted mouse input.
        # We record measured triangle distance, never convert camera offset to distance.
        samples=[]
        before=self.scale()
        origin=next((e for e in reversed(before["events"]) if e["type"]=="actual-structure-picked"),None)
        old_time=origin["atMs"] if origin else -1
        for dx,dy in [(0,0),(0,-18),(18,-15),(-18,-15),(0,22)]:
            xy=self.js("""(()=>{const c=document.querySelector('#stage');if(!c)return null;
                const r=c.getBoundingClientRect(),x=r.x+r.width/2+"""+str(dx)+""",y=r.y+r.height/2+"""+str(dy)+""";
                return document.elementFromPoint(x,y)===c?[x,y]:null;})()""")
            if not xy:
                samples.append({"offset":[dx,dy],"unreachableCanvasPoint":True});continue
            click_xy(self.c,*xy)
            self.sleep(.15)
            g=self.scale()
            hit=next((e for e in reversed(g["events"]) if e["type"]=="actual-structure-picked" and e["atMs"]>old_time),None)
            samples.append({"offset":[dx,dy],"hit":hit})
            if hit:
                old_time=hit["atMs"]
                if hit.get("id")==knowledge and hit.get("buildingId")=="building:"+knowledge and hit.get("trusted") is True and isinstance(hit.get("tri"),int):
                    meters=hit.get("meters")
                    return {"target":knowledge,"planetId":planet,"samples":samples,
                            "matchingTrustedTriangle":True,"distanceMeters":meters,
                            "within3to5m":isinstance(meters,(int,float)) and 3<=meters<=5}
        return {"target":knowledge,"planetId":planet,"samples":samples,
                "matchingTrustedTriangle":False,"distanceMeters":None,"within3to5m":False}

    def select_scale_and_locate(self, tier, planet):
        self.open_panel()
        self.select("#scale-count",tier)
        self.wait(lambda:(lambda g:g if g and g.get("scopeReady") and g.get("selectedTier")==tier else None)(self.scale()),
                  "selected real recipe scale "+str(tier),30)
        self.select("#scale-planet",planet)
        self.click("#scale-locate")
        g=self.wait_location(selected="G0S:k3",planet=planet)
        identity=self.identity(g,"G0S:k3",planet)
        ensure(g["availableRecipes"]==10000 and g["selectedTier"]==tier,"recipe sample size changed")
        s= self.snapshot("tier-"+str(tier)+"-before")
        self.begin("tier-"+str(tier)+"-native")
        # Stable native dense view without CDP polling or screenshots while timing.
        self.sleep(3.25)
        raw=self.stop()
        ensure(raw.get("nativeSize")==[W,H] and raw["summary"]["frames"]["fullSeconds"]>=2,
               "incomplete native frame receipt")
        d=self.shot("tier-"+str(tier)+"-near")
        measured=self.near_pick(identity["knowledgeId"],planet)
        ensure(d["frames"]>s["frames"],"real render counter did not advance")
        self.diag["scaleCases"].append({"tier":tier,"planet":planet,"focus":g["focusedId"],"identity":identity,"nearTriangle":measured,
          "district":self.last_loc(g)["districtId"],"frameCounterBefore":s["frames"],"frameCounterAfter":d["frames"],
          "streamCountsSceneEnabled":d["scale"]["stream"],"actualGpuDraw":d["render"]["draw"],
          "nearShot":"tier-"+str(tier)+"-near.png","timingScope":"held near view, not A2 18s fixed rain-night pressure"})
        return d

    def learning_shown(self):
        return self.js("!!document.querySelector('.g0-learning:not([hidden])')")

    def open_learning(self, mode):
        self.click("[data-scale-learning="+mode+"]")
        self.wait(self.learning_shown,"learning dialog displayed",10)

    def close_learning(self):
        self.click(".g0-learning:not([hidden]) [data-g0-action=close]")
        self.wait(lambda:not self.learning_shown(),"actual modal close",10)

    def search(self, query, knowledge):
        self.field(".g0-learning:not([hidden]) [data-g0-field=query]",query)
        row=".g0-learning:not([hidden]) li[data-knowledge-id="+json.dumps(knowledge)+"]"
        self.wait(lambda:self.coordinates(row+" [data-g0-action=read]"),
                  "actual matching result + knowledge ID "+knowledge,15)
        return row

    def article_ready(self, knowledge, kind):
        sel=".g0-learning:not([hidden]) .g0l-detail[data-knowledge-id="+json.dumps(knowledge)+"] .g0l-article"
        # Actual DOM displays readable content, not just a mounted loading placeholder.
        return self.js("""(()=>{const e=document.querySelector("""+safe_expr(sel)+""");if(!e||!e.getClientRects().length)return false;
          const text=e.textContent||'';return text.includes("""+json.dumps(kind,ensure_ascii=True)+""")
              &&!text.includes('载入本地资料')&&!text.includes('本地资料读取失败');})()""")

    def learning_case(self):
        before=self.snapshot("learning-before")
        self.begin("lightweight-learning")
        self.open_learning("search")
        g=self.wait(lambda:(lambda g:g if g and g["learning"]["index"].get("done") and
                            g["learning"]["index"].get("records")==100000 else None)(self.scale()),
                     "trusted entry and complete 100k index",40)
        ensure(g["renderPaused"] and g["learning"]["index"].get("mapped")==10000,
               "index-only versus true building count differs")
        self.phase("warm-index-search")
        search_started=time.perf_counter()
        row=self.search("ＣＡＣＨＥ　ＳＥＴ　ＩＮＤＥＸ",INDEX_ONLY_ID)
        self.diag["learning"]["aliasSearchMsInclusive"]=(time.perf_counter()-search_started)*1000
        ensure(not self.js("document.querySelector("+safe_expr(row+" [data-g0-action=locate]")+")"),
               "non-mapped index entry claims building location")
        self.phase("warm-direct-read")
        started=time.perf_counter()
        self.click(row+" [data-g0-action=read]")
        self.wait(lambda:self.article_ready(INDEX_ONLY_ID,"条目摘要"),"actual readable indexed article",10)
        read_ms=(time.perf_counter()-started)*1000
        self.diag["learning"].update(warmReadMsInclusive=read_ms,readUnderOneSecond=read_ms<=1000,
                                    exactIndexOnlyId=INDEX_ONLY_ID,learningReadState=self.scale()["learning"])
        read_after=self.snapshot("lightweight-reading")
        self.stop()
        self.shot("lightweight-index-only-note")
        self.begin("lightweight-review")
        self.phase("return-from-reading")
        self.close_learning()
        returned=self.snapshot("learning-returned")
        ensure(before["camera"]==returned["camera"] and before["current"]==returned["current"],
               "actual A2 camera/navigation did not restore after direct read")
        self.phase("today-open")
        self.open_learning("today")
        g=self.scale(); queue=g["learning"]["queue"]["today"]
        ensure(len(queue)==10 and len(set(queue))==10,"actual due review queue not ten unique items")
        self.phase("today-start-first-prompt")
        started=time.perf_counter()
        self.click(".g0-learning:not([hidden]) [data-g0-action=start-today]")
        self.wait(lambda:self.article_ready(queue[0],"先回忆"),"first readable review prompt, not merely queue view",12)
        review_ms=(time.perf_counter()-started)*1000
        self.diag["learning"].update(firstReviewMsInclusive=review_ms,firstReviewUnderOneSecond=review_ms<=1000,
                                    queue=queue)
        visited=[];frame_gates=[]
        # Compare actual graphics frame counter during each real prompt/reveal.
        # The counter can advance when a UI overlay reopens but not while reviewing.
        for i,knowledge in enumerate(queue):
            if i>0:self.phase("review-item-"+str(i+1))
            self.wait(lambda:self.article_ready(knowledge,"先回忆"),"readable review item "+str(i+1),12)
            g=self.scale()
            ensure(g["renderPaused"] and g["learning"]["view"]=="review"
                   and g["learning"]["knowledgeId"]==knowledge and g["learning"]["queue"]["cursor"]==i,
                   "review identity, cursor, or paused render path mismatch")
            visited.append(knowledge)
            frame0=self.js("a2.describe().frames")
            self.click(".g0-learning:not([hidden]) [data-g0-action=reveal]")
            self.wait(lambda:self.article_ready(knowledge,"参考内容"),"actual answer reference",10)
            frame_gates.append([frame0,self.js("a2.describe().frames")])
            self.click(".g0-learning:not([hidden]) [data-g0-action=next-review]")
        self.wait(lambda:self.js("g0Scale.describe().learning.view")== "complete","review completion page",10)
        self.diag["learning"].update(reviewVisited=visited,renderCounterDuringItems=frame_gates,
            renderPausedThroughout=all(a==b for a,b in frame_gates),reviewCompleteState=self.scale()["learning"],
            directReadPaused=read_after["scale"]["renderPaused"])
        self.stop()
        self.shot("lightweight-review-complete")
        self.close_learning()
        after=self.snapshot("study-returned")
        ensure(returned["camera"]==after["camera"] and returned["current"]==after["current"],
               "actual camera or navigation changed after review")
        ensure(after["scale"]["learning"]["persistentWrites"]==0,"review wrote durable learning data")
        self.diag["learning"]["cameraHistoryRestored"]=True

    def locate_by_search(self, id, planet, name):
        old=self.scale();oldloc=self.last_loc(old)
        self.begin(name)
        self.open_learning("search")
        row=self.search(id,id)
        self.phase(name+"-click-locate")
        self.click(row+" [data-g0-action=locate]")
        g=self.wait_location(selected=id,planet=planet)
        identity=self.identity(g,id,planet)
        d=self.stop()
        state=self.shot(name)
        newloc=self.last_loc(g)
        self.diag["districtCases"].append({"name":name,"from":oldloc,"to":newloc,"identity":identity,
            "oldFrameBefore":old.get("stream",{}),"afterStreamSceneEnabled":state["scale"]["stream"],
            "afterActualGpuDraw":state["render"]["draw"],
            "kind":"explicit UI locate hop, not claimed free flight or new bespoke spherical terrain"})
        ensure(oldloc and oldloc["districtId"]!=newloc["districtId"],"cross district target actually stayed in old district")
        return state

    def cross_planet(self):
        old=self.scale()
        self.open_panel()
        self.select("#scale-planet",CROSS_PLANET)
        self.begin("cross-planet-explicit")
        self.click("#scale-locate")
        g=self.wait_location(selected="G0S:k7",planet=CROSS_PLANET)
        identity=self.identity(g,"G0S:k7",CROSS_PLANET)
        self.stop();state=self.shot("cross-planet-explicit-near")
        self.diag["districtCases"].append({"name":"cross-planet-explicit","from":self.last_loc(old),"to":self.last_loc(g),"identity":identity,
                "afterStreamSceneEnabled":state["scale"]["stream"],"afterActualGpuDraw":state["render"]["draw"],
                "kind":"explicit UI locate hop; same renderer/terrain pipeline with different fixture identity, not continuous exploration"})
        ensure(old["projectionPlanet"]!=g["projectionPlanet"],"planet identity unchanged")

def check_image_artifacts(out, diag):
    for shot in diag["images"].values():
        raw=(out/shot["path"]).read_bytes()
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            ensure(im.size==(W,H),"native screenshot dimensions differ")
            gray=im.convert("L");gray.thumbnail((200,150))
            std=ImageStat.Stat(gray).stddev[0]
        ensure(std>1.5,"image is empty or single color")
        shot.update(pixels=[W,H],sha256=checksum(raw),lumaStd=std)

def validate_audit(diag):
    ensure(len(diag["scaleCases"])==3 and [r["tier"] for r in diag["scaleCases"]]==list(TIERS),
           "missing actual three-scale receipts")
    l=diag["learning"]
    ensure(l.get("readUnderOneSecond") and l.get("firstReviewUnderOneSecond")
           and l.get("renderPausedThroughout") and l.get("cameraHistoryRestored")
           and l.get("reviewVisited")==l.get("queue") and len(l.get("reviewVisited",[]))==10,
           "learning target missed or evidence incomplete")
    ensure(len(diag["districtCases"])>=2,"cross district/planet receipt missing")
    ensure(all(t["integrity"] for t in diag["timings"].values()),"raw timing validity failed")
    ensure(not any(diag["network"][k] for k in ("external","writes","bad","errors")),
           "network boundary or runtime error")

def run(args):
    out=Path(args.out).resolve()
    ensure(out.is_relative_to(HERE) and out!=HERE, "output must be a fresh directory in performance/")
    out.mkdir(parents=True,exist_ok=False)
    diag={"schema":"cognisphere-g0-scale-actual-gpu-driver-v1","date":stamp(),"backend":args.backend,
          "images":{},"states":{},"timings":{},"scaleCases":[],"learning":{},"districtCases":[],
          "hardware":[],"captureComplete":False,"ok":False,
          "limitations":["3s near view only is not fixed 18s rain-night pressure; no claim of complete S06 or G0 pass.",
                         "Explicit hops are not natural uninterrupted free flight.",
                         "Scene-enabled records distinct from actual GPU draw calls; no pixel-visibility claim.",
                         "No generated 3–5m distance claim without genuine geometric measurement.",
                         "All data synthetic; actual learning workflow beyond preview is not asserted."]}
    stopping=threading.Event();hot=threading.Event()
    owned={};prev=None;verification=None;network=None;journey=None
    deadline=time.monotonic()+args.max_seconds
    def abort(kind,row=None):
        diag["abort"]={"reason":kind,"preStopC":78,"hardLimitC":82,"observed":row,"at":stamp()}
        hot.set()
        emergency_stop(owned)
    def monitor():
        nonlocal prev
        while not stopping.wait(.40):
            try:
                row=host_sample();diag["hardware"].append(row)
                reason=abort_reason(row,prev);prev=row
                if reason:abort(reason,row);return
                if time.monotonic()>deadline:abort("total-runtime-bound");return
            except Exception as e:
                abort("hardware-read-unavailable",{"detail":str(e)});return
    def thermal():
        if hot.is_set():raise RuntimeError("safety watchdog aborted: "+str(diag.get("abort")))
        if time.monotonic()>deadline:abort("total-runtime-bound");raise RuntimeError("runtime budget exhausted")
    watch=threading.Thread(target=monitor,daemon=True)
    try:
      server=load_candidate_server()
      with slot(),server.serving() as base:
        ensure(urlsplit(base).hostname=="127.0.0.1","candidate server is not loopback")
        prev=host_sample();diag["hardware"].append(prev);initial_safe(prev)
        watch.start()
        with dedicated_chrome(args.chrome,hot,owned) as (c,version,devices,denied):
          journey=Journey(c,args.backend,out,diag,thermal)
          diag.update(chrome=version,devices=devices,viewport=[W,H],loopbackOnly=True)
          try:
            viewport(c,[W,H]);c.call("Page.navigate",{"url":base+ENTRY+"?backend="+args.backend})
            journey.wait(lambda:journey.js("!!(window.a2?.flags?.().ready && window.g0Scale?.describe?.())"),
                         "real G0 candidate startup",110)
            journey.snapshot("boot")
            print("BOOT",args.backend,flush=True)
            journey.cold_route()
            journey.wait(lambda:(lambda g:g if g and g["fixtureReady"] and g["scopeReady"] else None)(journey.scale()),
                         "actual generated 10k fixture",30)
            for tier in TIERS:
                thermal();journey.select_scale_and_locate(tier,PLANET)
            journey.learning_case()
            journey.locate_by_search(CROSS_DISTRICT_ID,PLANET,"cross-district")
            journey.cross_planet()
            journey.snapshot("final")
            thermal()
            diag["captureComplete"]=True
          except Exception:
            if not hot.is_set():
                try:journey.stop();diag["failureState"]=journey.compact()
                except Exception:pass
            raise
          finally:
            network=successful_network_events(c.events,base)
            diag["network"]=network
            diag["blockedProxyRequests"]=len(denied.denied)
        stopping.set();watch.join(timeout=3)
        thermal()
        # Post-run disk hashing and image checks occur after the owned GPU process closes.
        check_image_artifacts(out,diag)
        assets={}
        for path in network.pop("paths"):
            f=server.allowed(path)
            ensure(f is not None,"unexpected candidate asset "+path)
            assets[path]=checksum(f.read_bytes())
        network["assets"]=assets
        validate_audit(diag)
        diag["ok"]=True
    except Exception as e:
        diag["failure"]=str(e)
        print("FAILED",e,file=sys.stderr,flush=True)
        raise
    finally:
        stopping.set()
        if watch.is_alive():watch.join(timeout=4)
        save(out/"capture.json",diag)
    return diag

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,help="fresh directory under this performance directory")
    p.add_argument("--backend",choices=("webgpu","webgl2"),default="webgpu")
    p.add_argument("--chrome",default=DEFAULT_CHROME)
    p.add_argument("--max-seconds",type=float,default=200)
    args=p.parse_args()
    ensure(25<=args.max_seconds<=360,"bounded total run budget 25–360 seconds")
    result=run(args)
    print("COMPLETE",result["ok"],len(result["images"]),flush=True)
if __name__=="__main__":
    main()

