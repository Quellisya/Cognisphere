"""Actual-input V01–V12 driver for the runtime-owned browser and GPU slot.

CLI only reads plans/artifacts. Import run() from the hardware scheduler to use
its already-running local browser, held lock, temperature guard and fresh page.
No Chrome launch, navigation, synthetic world mutations, audio, or release gate.
"""
import argparse
import base64
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import struct
import threading
import time
from urllib.request import ProxyHandler, build_opener

HERE = Path(__file__).resolve().parent
IDS = tuple(f"V{i:02}" for i in range(1, 13))
PLANET = "P-ML-01"
MATRIX_SITE = "P-ML-01|matrix"
ML = "A2-planet-718cz4"
LINEAR = "A2-knowledge-1nsk13n"
TREE = "A2-knowledge-1tsrg57"
AUTHORITY = ("realWorkspaceOpens", "realLearningWrites", "formalGraphWrites",
             "realRewardWrites", "modelCalls")


def need(ok, why):
    if not ok:
        raise RuntimeError(str(why))


def read_plan():
    p = json.loads((HERE / "walkthrough.json").read_text(encoding="utf-8"))
    need(tuple(v["id"] for v in p["shots"]) == IDS, "V01–V12 must be present in order")
    need(p["viewportMatrix"] == [[1366,768],[1920,1080],[960,620],[390,844]], "viewport matrix")
    need(p["nativeBenchmark"] == [2560,1600], "native benchmark separate")
    return p


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def png_size(raw):
    need(raw[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" and len(raw) > 33,
         "not an untransformed PNG screenshot")
    return list(struct.unpack(">II", raw[16:24]))


def verify(dir_path):
    p = Path(dir_path)
    data = json.loads((p / "walkthrough-evidence.json").read_text(encoding="utf-8"))
    need(data.get("complete") is True and data.get("status") == "technical-capture-only", "incomplete capture; not evidence")
    need(tuple(data["shots"]) == IDS, "missing, duplicated, or reordered shot")
    t = -1
    for name, d in data["shots"].items():
        need(d["browserTarget"] == data["browserTarget"] and d["ms"] > t,
             (name, "different browser or out of order"))
        need(d["file"] == name + ".png", (name, "unexpected image path"))
        raw = (p / d["file"]).read_bytes()
        need(d["pngSha256"] == sha256(raw).hexdigest() and png_size(raw) == d["viewport"],
             (name, "image changed, re-encoded or cropped"))
        t = d["ms"]
    ms = data["stream"]
    need(ms["firstMs"] <= data["shots"]["V01"]["ms"] and ms["lastMs"] >= data["shots"]["V12"]["ms"], "stream does not span V01–V12")
    path = p / "continuous" / "frames.json"
    f = json.loads(path.read_text(encoding="utf-8"))
    need(f["browserTarget"] == data["browserTarget"] and f["format"] == "jpeg", "different capture channel")
    need(len(f["frames"]) == ms["frames"] and len(f["frames"]) >= 24, "not continuous frame stream")
    last = -1
    gaps = []
    for idx, row in enumerate(f["frames"], 1):
        name = f"{idx:06}.jpg"
        need(row["file"] == name and row["ms"] >= last, ("reordered stream", idx))
        r = (path.parent / name).read_bytes()
        need(r[:2] == b"\xff\xd8" and row["sha256"] == sha256(r).hexdigest(), ("record modification", idx))
        if last >= 0:
            gaps.append(row["ms"] - last)
        last = row["ms"]
    need(ms["firstMs"] == f["frames"][0]["ms"] and ms["lastMs"] == last, "stream time mismatch")
    need(ms["largestGapMs"] == max(gaps), "incorrect recording gap")
    return {"verified":True, "shots":len(IDS), "recordedFrames":len(f["frames"]),
            "largestGapMs":max(gaps), "creatorDecision":None}


class Screencast:
    """Drain raw CDP composited frames independently of the action/screenshot client."""
    def __init__(self, target, endpoint, folder, elapsed):
        self.target, self.endpoint, self.folder, self.elapsed = target, endpoint, folder, elapsed
        self.frames, self.error = [], None
        self.stop_request, self.started = threading.Event(), threading.Event()
        self.worker = threading.Thread(target=self._record, daemon=True)
        self.folder.mkdir(exist_ok=False)

    @classmethod
    def existing_tab(cls, client, target, folder, elapsed):
        host,port,*_ = client.ws.socket.getpeername()
        need(host in ("127.0.0.1","::1"), "only existing local DevTools are permitted")
        authority = f"[{host}]" if ":" in host else host
        opener = build_opener(ProxyHandler({}))
        with opener.open(f"http://{authority}:{port}/json/list",timeout=4) as fh:
            entry = next(x for x in json.load(fh) if x["id"] == target and x["type"] == "page")
        endpoint = entry["webSocketDebuggerUrl"]
        need(endpoint.startswith(f"ws://{authority}:{port}/devtools/page/"), "unexpected endpoint")
        return cls(target, endpoint, folder, elapsed)

    def _record(self):
        try:
            from websockets.sync.client import connect
            with connect(self.endpoint, proxy=None, max_size=12*1024*1024) as sock:
                n = 1
                sock.send(json.dumps({"id":n,"method":"Page.startScreencast","params":
                    {"format":"jpeg","quality":76,"maxWidth":1280,"maxHeight":800,"everyNthFrame":5}}))
                while not self.stop_request.is_set():
                    try:
                        ev = json.loads(sock.recv(timeout=0.7))
                    except TimeoutError:
                        continue
                    if ev.get("id")==1 and ev.get("error"):
                        raise RuntimeError(ev["error"])
                    if ev.get("method")!="Page.screencastFrame":
                        continue
                    t = self.elapsed()
                    q = ev["params"]
                    n += 1
                    sock.send(json.dumps({"id":n,"method":"Page.screencastFrameAck","params":{"sessionId":q["sessionId"]}}))
                    raw = base64.b64decode(q["data"], validate=True)
                    need(raw[:2] == b"\xff\xd8", "unexpected screencast encoding")
                    name = f"{len(self.frames)+1:06}.jpg"
                    (self.folder / name).write_bytes(raw)
                    self.frames.append({"ms":t,"file":name,"sha256":sha256(raw).hexdigest(),
                                        "metadata":q.get("metadata",{})})
                    self.started.set()
                sock.send(json.dumps({"id":n+1,"method":"Page.stopScreencast"}))
        except Exception as e:
            self.error = str(e)
            self.started.set()

    def start(self):
        self.worker.start()
        need(self.started.wait(15) and not self.error and self.frames,
             self.error or "no actual screencast frames")

    def close(self):
        self.stop_request.set()
        if self.worker.is_alive():
            self.worker.join(5)
        need(not self.worker.is_alive(), "screen stream did not stop")
        dump(self.folder / "frames.json", {"browserTarget":self.target,"format":"jpeg","silent":True,
                                         "cap":[1280,800],"everyNthFrame":5,"frames":self.frames,"error":self.error})
        need(not self.error, self.error)
        gaps = [b["ms"]-a["ms"] for a,b in zip(self.frames,self.frames[1:])]
        return {"frames":len(self.frames),"firstMs":self.frames[0]["ms"] if self.frames else None,
                "lastMs":self.frames[-1]["ms"] if self.frames else None,
                "largestGapMs":max(gaps, default=0),"format":"CDP raw timed JPEG frames",
                "silent":True}


class Inputs:
    def __init__(self, client, thermal):
        self.c, self.thermal = client, thermal

    def js(self, expr):
        self.thermal()
        return self.c.js(expr)

    def state(self):
        d = self.js("window.a2?.describe()")
        need(not d or not d.get("fault"), d and d["fault"])
        return d

    def wait(self, check, why, timeout=13, tick=0.06):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            self.thermal()
            x = check()
            if x:
                return x
            time.sleep(tick)
        raise TimeoutError(why)

    def settled(self):
        self.js("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))")

    def scene(self, name, timeout=13):
        return self.wait(lambda: d if (d:=self.state()) and (d.get("nav") or {}).get("current",{}).get("layer")==name
                         and not d.get("transition") else None, f"scene {name} not observed", timeout)

    def point(self, x, y, kind="mouseMoved", **props):
        self.thermal()
        self.c.call("Input.dispatchMouseEvent",dict(type=kind,x=x,y=y,**props))

    def xy(self, x, y):
        self.point(x,y)
        self.point(x,y,"mousePressed",button="left",buttons=1,clickCount=1)
        self.point(x,y,"mouseReleased",button="left",buttons=0,clickCount=1)

    def receive(self, selector):
        return self.js("""(()=>{const e=document.querySelector(%s);
          if(!e||e.disabled||!e.getClientRects().length)return null;
          e.scrollIntoView({block:'nearest'});const r=e.getBoundingClientRect(),
          x=r.x+r.width/2,y=r.y+r.height/2,h=document.elementFromPoint(x,y);
          return h&&(h===e||e.contains(h))?[x,y]:null;})()""" % json.dumps(selector))

    def click(self, selector):
        xy = self.wait(lambda:self.receive(selector), "button unavailable: "+selector, timeout=6)
        self.xy(*xy)
        self.settled()

    def key(self, code, on, shift=False, select=False):
        special={"ShiftLeft":("Shift",16),"Home":("Home",36),"ArrowDown":("ArrowDown",40),
                 "Enter":("Enter",13),"Escape":("Escape",27),"Backspace":("Backspace",8)}
        if code.startswith("Key"):
            key,num=code[-1].lower(),ord(code[-1])
        else:
            key,num=special[code]
        self.c.call("Input.dispatchKeyEvent",
                    dict(type="keyDown" if on else "keyUp",key=key,code=code,
                         windowsVirtualKeyCode=num,nativeVirtualKeyCode=num,
                         modifiers=(8 if shift else 0)+(2 if select else 0)))

    def tap(self, code, select=False):
        self.key(code,True,select=select);self.key(code,False,select=select)

    def input(self, sel, value):
        self.click(sel);self.tap("KeyA", select=True)
        self.c.call("Input.insertText",{"text":value});self.settled()
        need(self.js("document.querySelector(%s).value" % json.dumps(sel))==value,"text input did not land")

    def drag(self, dx, dy, x=None, y=None):
        w,h=self.js("[innerWidth,innerHeight]")
        x=w*.52 if x is None else x;y=h*.53 if y is None else y
        self.point(x,y,"mousePressed",button="left",buttons=1,clickCount=1)
        for j in range(1,8):
            self.point(x+dx*j/7,y+dy*j/7,"mouseMoved",button="left",buttons=1)
            time.sleep(.022)
        self.point(x+dx,y+dy,"mouseReleased",button="left",buttons=0,clickCount=1)
        self.settled()

    def altitude(self):
        p=self.state().get("planet") or {}
        v=p.get("altitude")
        return v if isinstance(v,(int,float)) else (p.get("coordinate") or [None,None])[1]

    def speed(self, idx):
        self.click("#speed")
        self.tap("Home")
        for _ in range(idx):self.tap("ArrowDown")
        self.tap("Enter")
        self.settled()

    def guide(self):
        g=self.state().get("guide")
        need(isinstance(g,dict) and isinstance(g.get("graph"),dict), "runtime does not expose isolated guide graph")
        return g

    def say(self, value):
        self.input("#a2-guide-text",value);self.click("#a2-guide-send")

    def control(self, tab, action, value):
        if self.js("document.querySelector('#control-panel').hidden"):
            self.click("#control-toggle")
        self.click(f'[data-a2-tab="{tab}"]')
        self.click(f'[data-a2-intent="{action}"][data-a2-value="{value}"]')
        self.wait(lambda:self.js("document.querySelector('[data-a2-receipt]')?.dataset.state")== "ack",
                  f"runtime did not confirm {action}={value}",timeout=9)
        self.click('[data-a2-control="close"]')

    def object_pick(self, entity, layer):
        for name in ("anchor","center","origin"):
            for dx,dy in ((0,0),(0,-8),(8,0),(-10,0),(4,12),(-15,-12)):
                p=(self.js("window.a2.projectTargets()") or {}).get(entity,{}).get(name)
                if not p:continue
                x,y=p["xy"][0]+dx,p["xy"][1]+dy
                if not self.js("document.elementFromPoint(%s,%s)?.id==='stage'" % (x,y)):
                    continue
                self.xy(x,y);self.settled()
                d=self.state();cur=d["nav"]["current"]
                if cur["layer"]==layer and (cur.get("entityId")==entity or layer=="surface"):
                    return self.scene(layer)
        # Real DOM labels are permitted for celestial travel; never for verified first building hit.
        if layer in ("galaxy","surface"):
            selector=f'#labels button[data-entity-id="{entity}"],#labels button[data-id="{entity}"],#labels button[data-target="{entity}"]'
            if self.receive(selector):
                self.click(selector);return self.scene(layer)
        raise RuntimeError("no trusted selection of "+entity)

    def aim(self, degrees, pitch):
        for _ in range(4):
            p=self.state()["planet"]
            dx=((degrees-p["headingDeg"]+540)%360)-180
            dy=pitch-p["pitchDeg"]
            if abs(dx)<.4 and abs(dy)<.4:return
            w,h,ch=self.js("[innerWidth,innerHeight,document.querySelector('#stage').clientHeight]")
            sensitivity=.0035*1600/max(640,ch)
            self.drag(max(-.3*w,min(.3*w,-math.radians(dx)/sensitivity)),
                      max(-.32*h,min(.32*h,-math.radians(dy)/sensitivity)))

    def hold(self, code, seconds):
        self.key(code,True)
        try:
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                self.thermal()
                time.sleep(.045)
        finally:self.key(code,False)
        self.settled()


class Journey:
    def __init__(self, driver, output, elapsed, target, evidence):
        self.d,self.out,self.elapsed,self.target,self.report=driver,output,elapsed,target,evidence

    def shot(self,num,**proof):
        d=self.d.js("window.a2.saveFrame()")
        need(d and d["ready"] and not d.get("transition"), (num,"no settled real render"))
        need(tuple(self.report["shots"])==IDS[:IDS.index(num)], ("shot order",num))
        a=d["authority"]
        need(all(type(a.get(k)) is int and a[k]==0 for k in AUTHORITY), (num,"not isolated"))
        r=d["render"]
        need(r.get("kind") in ("webgpu","webgl2") and not r.get("errors") and not r.get("lost"),
             (num,"backend failure"))
        expected=read_plan()["shots"][IDS.index(num)]["layer"]
        need(d["nav"]["current"]["layer"]==expected,(num,"capture did not come from required scene"))
        vp=self.d.js("[innerWidth, innerHeight]")
        raw=base64.b64decode(self.d.c.call("Page.captureScreenshot",{"format":"png","fromSurface":True,
                              "captureBeyondViewport":False}, timeout=16)["data"],validate=True)
        need(png_size(raw)==vp,(num,"not viewport PNG"))
        img=self.out/(num+".png")
        img.write_bytes(raw)
        self.report["shots"][num]={"file":img.name,"ms":self.elapsed(),
            "browserTarget":self.target,"viewport":vp,"buffer":r.get("actualSize",d.get("viewport")),
            "pngSha256":sha256(raw).hexdigest(),"layer":d["nav"]["current"]["layer"],
            "entityId":d["nav"]["current"].get("entityId"),"camera":d.get("camera"),
            "backend":r.get("kind"),"noteId":d.get("noteId"),"proof":proof}
        print("Captured "+num,flush=True)
        return d

    def continuous(self):
        d=self.d
        d.scene("universe",30)
        initial=d.guide()
        need(initial["graph"]["revision"]==0 and not initial["graph"]["nodes"],"V01 not fresh isolated personal mode")
        self.shot("V01",revision=0,visible=(d.state().get("workspace") or {}).get("visibleGalaxies"))
        d.click("#guide-toggle")
        d.say("我想学人工智能，从注意力机制开始")
        need(d.guide()["graph"]==initial["graph"],"ordinary guide turn wrote graph")
        d.say("创建机器学习星球")
        p=d.guide()["activeProposal"]
        need(p and p["mode"]=="planet" and d.guide()["graph"]==initial["graph"],"preview authorized no write")
        d.click("#a2-guide-confirm")
        applied=d.wait(lambda:g if (g:=d.guide()).get("latestReceipt") else None,
                       "no user-confirmed planet receipt")
        receipt=applied["latestReceipt"]
        need(sorted(x["kind"] for x in receipt["created"])==["galaxy","planet","star"],
             "V01 proposal created more than planet and needed hierarchy")
        need(any(x["id"]==ML for x in receipt["created"]), "unexpected planet identity")
        self.report["checks"]["initialProposal"]={"receipt":receipt["id"],
             "created":[{"id":x["id"],"kind":x["kind"]} for x in receipt["created"]]}
        d.click("#a2-guide-close")
        g0=d.object_pick("G-AI","galaxy")
        d.drag(130,-102)
        g1=d.scene("galaxy")
        need(g0["camera"]!=g1["camera"],"galaxy did not orbit")
        self.shot("V02",orbited=True,approvedPlanet=ML)
        q=d.object_pick(PLANET,"surface")
        need(q.get("bridge",{}).get("terrainShared") is True and
             q["bridge"]["maxNdcError"]<1e-7 and d.altitude()>40000, "failed shared orbit handoff")
        self.shot("V03",bridge=q["bridge"],altitudeM=d.altitude())
        d.speed(3)
        # Fast orbital descent, then slower input within the cloud band to allow
        # evidence capture without teleportation. Key releases occur even on failure.
        d.key("ShiftLeft",True,True);d.key("KeyQ",True,True)
        try:d.wait(lambda:d.altitude()<=1550,"orbital descent did not reach atmosphere",timeout=48,tick=.02)
        finally:d.key("KeyQ",False);d.key("ShiftLeft",False)
        d.speed(0)
        d.key("KeyQ",True)
        try:
            d.wait(lambda: d.js("(()=>{const t=window.a2.readTrace().at(-1);return t?.phase==='cloud' && t.insideCloud>=.15?t:null;})()"),
                   "did not observe actual cloud density",timeout=24,tick=.045)
        finally:d.key("KeyQ",False)
        tr=d.js("window.a2.readTrace()")
        cloud=[t for t in tr if t.get("phase")=="cloud" and (t.get("insideCloud") or 0)>=.15]
        now=d.altitude()
        need(cloud and 430<=now<=1000,(now,"not a verified real cloud pass"))
        self.shot("V04",cloudWitness=cloud[-1],altitudeM=now)
        d.key("KeyQ",True)
        try:d.wait(lambda:d.altitude()<=172,"did not reach manual coastal altitude",timeout=24)
        finally:d.key("KeyQ",False)
        d.aim(22,-10)
        d.hold("KeyD",.7);d.hold("KeyW",1.3)
        q=d.scene("surface")
        need(q["planet"]["coordinate"][1]<200,"no manual below cloud")
        self.shot("V05",evidence="manual coastline before fixed comparisons",localCoordinate=q["planet"]["coordinate"])
        d.key("KeyQ",True)
        try:d.wait(lambda:d.altitude()<=85,"no actual low city approach",timeout=6)
        finally:d.key("KeyQ",False)
        d.hold("KeyW",1.45);d.aim(11,-7)
        self.shot("V06",evidence="real low route before calibration",altitudeM=d.altitude())

        def measured(pose, low, high, name):
            d.control("show","camera",pose)
            s=d.state()
            q=s.get("inspection") or s.get("planet",{}).get("inspection") or {}
            metres=q.get("actualMetres")
            need(isinstance(metres,(float,int)) and low<=metres<=high and q.get("face") is not None,
                 (name,"no verified visible face/distance",q))
            self.shot(name,inspection=q,calibrationOnly=True)
        d.click("#prepare-review")
        d.wait(lambda:(d.state().get("world",{}).get("workbench") or {}).get("mode")=="certified-synthetic-fixture",
               "fixture did not prepare the visible review buildings")
        measured("door",3,5,"V07")
        measured("landmark",.90,1.10,"V08")
        d.control("show","camera","door")
        first=d.object_pick(MATRIX_SITE,"building")
        need(first.get("room") is None and any(h.get("id")==MATRIX_SITE and h.get("verified") is True and
             h.get("trusted") is True and h.get("faceIndex") is not None for h in first["hits"]),
             "V09 requires a trusted real triangle hit first, before room")
        camera=first["camera"]
        d.click('[data-a10-action="enter-knowledge"]')
        room=d.scene("knowledge")
        need((room.get("room") or {}).get("knowledgeId")=="K-MATMUL","not independent matrix room")
        self.shot("V09",firstHitRetained=True,previousCamera=camera)
        d.click('[data-a10-action="reading"]')
        focus=d.scene("reading")
        need(focus.get("noteId") and d.guide().get("focused") is True and not d.guide().get("bubble"),
             "reading did not remain quiet")
        self.shot("V10",noteId=focus["noteId"],guideBubble=False)
        d.click('[data-a10-action="back"]');d.scene("knowledge")
        d.click('[data-a10-action="back"]')
        back=d.scene("building")
        need(back["selected"]==first["selected"] and back["camera"]==camera, "return did not restore real viewpoint")
        d.click("#guide-toggle")
        baseline=d.guide()["graph"]
        d.say("矩阵乘法为什么能用在机器学习？")
        need(d.guide()["graph"]==baseline,"ordinary guide discussion wrote")
        self.shot("V11",unchangedRevision=baseline["revision"],guideIndependent=True)
        d.say("创建机器学习星球并收录我选的知识")
        proposal=d.guide()["activeProposal"]
        def validate_pending(p):
            expected={x["id"] for x in baseline["nodes"]}
            need(len(expected)==3 and sorted(x["kind"] for x in baseline["nodes"])==["galaxy","planet","star"],
                 "V12 baseline is not the three authorized celestial entities")
            need(p and p["mode"] in ("admit","batch") and p["domain"]["id"]==ML,
                 "V12 did not propose a matching admission/batch")
            reuse=[x for x in p["items"] if x["kind"]=="reuse"]
            need(len(reuse)==3 and {x["id"] for x in reuse}==expected and
                 all(x["selected"] and x["required"] and (x.get("node") or {}).get("id")==x["id"] for x in reuse),
                 "V12 must reuse exactly the existing three celestial identities")
            candidates=[x for x in p["items"] if x["kind"]=="candidate"]
            candidate_ids={x["id"] for x in candidates}
            need({LINEAR,TREE}<=candidate_ids and len(candidate_ids)==len(candidates)
                 and all(not x["selected"] for x in p["items"] if x["kind"]!="reuse")
                 and all(x["kind"] in ("reuse","candidate","locked") for x in p["items"]),
                 "unsafe default knowledge selection or unapproved object")
            need(d.guide()["graph"]==baseline,"pre-confirmation graph changed")
            return expected
        expected=validate_pending(proposal)
        self.shot("V12",proposal=proposal["id"],version=proposal["version"],baseline=baseline["revision"])
        d.click("#a2-guide-cancel")
        need(d.guide()["graph"]==baseline,"cancel changed graph")
        d.click('[data-guide-action="review"][data-guide-suggestion="%s"]' % proposal["suggestionId"])
        latest=d.guide()["activeProposal"]
        need(latest["id"]==proposal["id"] and latest["version"]>proposal["version"],"reopened stale or different proposal")
        validate_pending(latest)
        linear=next(x["id"] for x in latest["items"] if (x.get("node") or {}).get("id")==LINEAR)
        d.click('[data-guide-check="%s"]' % linear)
        selected=d.guide()["activeProposal"]
        need({x["id"] for x in selected["items"] if x["selected"]}==expected|{LINEAR}
             and d.guide()["graph"]==baseline,"selected scope does not match only linear regression")
        d.click("#a2-guide-confirm")
        g=d.guide()
        r=g["latestReceipt"]
        need(r["proposalId"]==proposal["id"] and r["version"]==selected["version"]
             and len(r["created"])==1 and r["created"][0]["kind"]=="knowledge" and r["created"][0]["id"]==LINEAR
             and len(r["reused"])==3 and {x["id"] for x in r["reused"]}==expected
             and g["graph"]["nodes"]==baseline["nodes"]+r["created"] and g["graph"]["edges"]==baseline["edges"]
             and g["graph"]["revision"]==baseline["revision"]+1 and any(x["id"]==TREE for x in r["unselected"]),
             "partial admission or reuse failed")
        rows=d.wait(lambda: (s if (s:=(d.state().get("world",{}).get("workbench") or {}).get("approvedUnverifiedSurveySites")) else None),
                    "V12 graph receipt did not reach the real city")
        need(len(rows)==1 and rows[0]["id"]==LINEAR and rows[0]["status"]=="authorized-collected-unverified"
             and rows[0]["mastery"] is None and rows[0]["picking"] is False,"V12 urban survey promoted or included unapproved knowledge")
        self.report["checks"]["partialProposal"]={"proposal":r["proposalId"],"mode":proposal["mode"],"version":r["version"],
             "created":[x["id"] for x in r["created"]],"reused":sorted(expected),"remainingCandidates":r["unselected"],"survey":rows}
        d.settled();time.sleep(.65)


def run(browser, out, thermal, validate=True):
    """Run inside existing GPU ownership only. A failed run leaves partial proof."""
    need(callable(thermal), "runtime must provide its actual hardware safety guard")
    read_plan()
    output=Path(out);output.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    elapsed=lambda:int((time.monotonic()-start)*1000)
    target=browser.call("Target.getTargetInfo")["targetInfo"]["targetId"]
    d=Inputs(browser,thermal)
    data={"schema":"cognisphere.a2.walkthrough/1","browserTarget":target,"complete":False,
          "status":"technical-capture-only","shots":{},"checks":{},"creatorDecision":None}
    stream=None
    try:
        d.wait(lambda:(d.state() or {}).get("ready"),"not ready",45)
        stream=Screencast.existing_tab(browser,target,output/"continuous",elapsed)
        stream.start()
        Journey(d,output,elapsed,target,data).continuous()
        data["stream"]=stream.close()
        need(data["stream"]["lastMs"]>=data["shots"]["V12"]["ms"],"frame stream stopped before the end")
        data["complete"]=True
    except Exception as exc:
        data["error"]=str(exc)
        raise
    finally:
        if stream and stream.worker.is_alive():
            try:data["stream"]=stream.close()
            except Exception as err:data["streamError"]=str(err)
        dump(output/"walkthrough-evidence.json",data)
    if validate:
        return verify(output)
    # The full byte-by-byte digest scan should run after this GPU-owned page
    # has been closed. Returning this manifest summary does not imply validation.
    return {"captured":True,"verified":False,"shots":len(data["shots"]),
            "recordedFrames":data["stream"]["frames"],"largestGapMs":data["stream"]["largestGapMs"],
            "creatorDecision":None,"requiresPostCloseVerification":True}


def check_viewports(browser, thermal):
    """Optional same-entry click/drag smoke, after (not during) continuous capture.

    Real browser controls through CDP, emulated mobile viewport and touch. This
    does not attest to a physical device, nor is it graphics performance QA.
    Only the holder of the previously acquired GPU slot may use it.
    """
    d=Inputs(browser,thermal)
    d.wait(lambda:(d.state() or {}).get("ready"),"not ready",30)
    need(not d.state()["benchmarkBusy"],"viewport operability check cannot share benchmark")
    if d.js("!!document.querySelector('#a2-guide-close')?.getClientRects().length"):
        d.click("#a2-guide-close")
    # V12 finishes with a legitimate building detail surface. Return by the
    # visible history action before checking the free 3D management layout.
    # Otherwise the intended mobile detail sheet can cover all test sample
    # points even when management is correctly folded.
    for _ in range(3):
        if d.state()["nav"]["current"]["layer"] not in ("reading","note","knowledge","building"):
            break
        d.click("#back")
    need(d.state()["nav"]["current"]["layer"]=="surface","viewport test needs actual free surface")
    schedule=read_plan()["viewportMatrix"]
    result=[]
    def dims():
        return d.js("""(()=>{const p=document.querySelector('#control-panel'),
          c=document.querySelector('#stage'),b=document.querySelector('#control-toggle'),
          v=c.getBoundingClientRect(),r=p.getBoundingClientRect(),w=b.getBoundingClientRect();
          return {size:[innerWidth,innerHeight],buffer:[c.width,c.height],canvas:[v.left,v.top,v.right,v.bottom],
            panel:[r.left,r.top,r.right,r.bottom],toggle:[w.left,w.top,w.right,w.bottom],
            open:!p.hidden,scrollW:document.documentElement.scrollWidth,
            unblocked:[[.23,.32],[.48,.34],[.17,.49],[.60,.22]].filter(([x,y])=>document.elementFromPoint(x*innerWidth,y*innerHeight)===c).length};})()""")

    def tap_ui(sel, small):
        if not small:
            d.click(sel)
            return
        x,y=d.wait(lambda:d.receive(sel),"mobile button unavailable: "+sel,6)
        browser.call("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":[{"x":x,"y":y}]})
        browser.call("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]})
        d.settled()

    try:
        for w,h in schedule:
            small=w<=700
            browser.call("Emulation.setDeviceMetricsOverride",{
                "width":w,"height":h,"deviceScaleFactor":1,"screenWidth":w,"screenHeight":h,"mobile":small})
            browser.call("Emulation.setTouchEmulationEnabled",{"enabled":small,"maxTouchPoints":1})
            d.settled()
            closed=dims()
            need(closed["size"]==[w,h] and not closed["open"] and
                 closed["canvas"]==[0,0,w,h] and closed["scrollW"]<=w and closed["unblocked"]>0,closed)
            tap_ui("#control-toggle",small)
            tabs=[]
            for name in ("show","build","environment","render"):
                sel=f'[data-a2-tab="{name}"]'
                tap_ui(sel,small)
                selected=d.js("document.querySelector(%s).getAttribute('aria-selected')" % json.dumps(sel))
                need(selected=="true",(w,h,name))
                tabs.append(name)
            expanded=dims()
            a,b,c,e=expanded["panel"]
            need(expanded["open"] and a>=0 and b>=0 and c<=w and e<=h and expanded["unblocked"]>0
                 and expanded["buffer"]==closed["buffer"],("occluded or shrunk viewport",expanded))
            tap_ui('[data-a2-control="close"]',small)
            again=dims()
            need(not again["open"] and again["canvas"]==closed["canvas"] and again["size"]==[w,h],again)
            result.append({"viewport":[w,h],"input":"CDP emulated touch" if small else "CDP mouse",
                "tabs":tabs,"closed":closed,"expanded":expanded,"reclosed":again})
    finally:
        browser.call("Emulation.setTouchEmulationEnabled",{"enabled":False})
        browser.call("Emulation.clearDeviceMetricsOverride")
    return result


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verify",metavar="EVIDENCE_DIR")
    args=ap.parse_args()
    if args.verify:
        print(json.dumps(verify(args.verify),ensure_ascii=False))
    else:
        for row in read_plan()["shots"]:
            print(f'{row["id"]} {row["title"]}：{row["action"]}')
