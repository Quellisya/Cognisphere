"""B2 #87 actual production personal-planet manual flight, not a sample scene.

Requires built frontend, Playwright, Chrome, and Pillow for silent animated WebP.
The two flights are driven by trusted pointer/keyboard events. Fixture volume only.
No rendering job should overlap this script; use --guard-nvidia on shared laptop.
"""
import argparse
import base64
from contextlib import contextmanager
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from b1_browser import (Evidence, server, spare_port, provenance, thermal_guard, graphics,
                        light, named_workspace, workspace_identity, create, select, state,
                        workspace_digest, button, wb, scene, draw, elapsed)

FLIGHT = "[data-v2r-flight-scene]"
FLIGHT_CANVAS = "canvas[data-flight-canvas]"
PLANET = "独立 B2 行星"
GALAXY = "航行验收星系"
TIME_LIMIT = 65
SIZE = {"width": 1366, "height": 768}
# Read-only observation of the application's actual rendered pose, not a setter.
TRACE = r"""
(() => {
  const out = window.__b2QA = {frames:[], input:[]};
  let lastKey = "";
  function observePose(el) {
    if (!(el instanceof HTMLCanvasElement) || !el.matches("canvas[data-flight-canvas]")) return;
    try {
      const p=JSON.parse(el.getAttribute("data-flight-pose") || "null");
      if (!p || !Number.isFinite(p.frame)) return;
      const key = JSON.stringify([p.planetId,p.frame]);
      if (key===lastKey) return;
      lastKey=key;
      out.frames.push({at:performance.now(), ...p,
        nativeDraws:window.__b1Graphics?.draws,
        domWorld:el.closest("[data-v2r-flight-scene]")?.getAttribute("data-world-id")});
    } catch {}
  }
  const observer=new MutationObserver(changes=>{
    for(const change of changes) {
      if(change.type==="attributes") observePose(change.target);
      for(const item of change.addedNodes || []) {
        if(item instanceof Element) {
          observePose(item);
          item.querySelectorAll("canvas[data-flight-canvas]").forEach(observePose);
        }
      }
    }
  });
  observer.observe(document,{subtree:true,childList:true,attributes:true,attributeFilter:["data-flight-pose"]});
  for(const type of ["keydown","keyup"]) addEventListener(type,e=>{
    if(document.querySelector("[data-v2r-flight-scene]") &&
      /^(?:Key[WASDQE]|Arrow(?:Left|Right|Up|Down)|Shift(?:Left|Right))$/.test(e.code))
      out.input.push({at:performance.now(),type,code:e.code,trusted:e.isTrusted});
  },true);
  for(const type of ["pointerdown","pointerup","pointermove"]) addEventListener(type,e=>{
    if(e.target instanceof Element && e.target.matches("canvas[data-flight-canvas]") &&
       (type!=="pointermove" || e.buttons))
      out.input.push({at:performance.now(),type,x:e.clientX,y:e.clientY,trusted:e.isTrusted});
  },true);
})();
"""

# Preserve real screenshot times; CPU-only encode after the Chrome session.
ENCODE = r"""
from PIL import Image
from pathlib import Path
import sys,json
src,out=Path(sys.argv[1]),Path(sys.argv[2])
meta=json.loads((src/"frames.json").read_text("utf8"))
frames=[]
for row in meta:
    im=Image.open(src/row["file"]).convert("RGB")
    im.load()
    frames.append(im)
assert len(frames)>=10 and len({im.size for im in frames})==1
durations=[max(1,round(b["ms"]-a["ms"])) for a,b in zip(meta,meta[1:])]+[250]
frames[0].save(out,save_all=True,append_images=frames[1:],duration=durations,loop=0,quality=76,method=1)
decoded=Image.open(out)
assert decoded.n_frames>=10
print(json.dumps({"encodedFrames":decoded.n_frames,"sourceFrames":len(frames),"durationMs":sum(durations),
                  "width":frames[0].width,"height":frames[0].height,"silent":True}))
"""


PARALLAX_CHECK = r"""
from PIL import Image, ImageChops, ImageStat
import sys,json
a,b=(Image.open(path).convert("RGB") for path in sys.argv[1:3])
assert a.size==b.size
# Remove the top quarter of the canvas screenshot, including native HUD.
# Both maps use the same actual viewport and unmodified scene, no fake frame.
w,h=a.size
d=ImageChops.difference(a.crop((0,h//4,w,h)),b.crop((0,h//4,w,h)))
mean=sum(ImageStat.Stat(d).mean)/3
fraction=sum(1 for pix in d.getdata() if max(pix)>=4)/(d.width*d.height)
assert mean>=.35 and fraction>=.01,(mean,fraction,"near-ground scene lacked observable movement")
print(json.dumps({"meanAbsolutePixelDelta":mean,"pixelsWithChannelDeltaAtLeast4Fraction":fraction,
                  "comparedPixels":d.width*d.height,"excludedTopHudOnly":True}))
"""


def pose(page):
    val=page.locator(FLIGHT_CANVAS).get_attribute("data-flight-pose")
    return json.loads(val) if val else None


def ready(page, pid):
    root=page.locator(FLIGHT)
    expect(root).to_be_visible(timeout=25000)
    expect(root).to_have_attribute("data-world-id",pid)
    expect(root).to_have_attribute("data-renderer","webgl2",timeout=30000)
    page.wait_for_function("selector=>{const s=document.querySelector(selector)?.getAttribute('data-flight-pose');return s && JSON.parse(s).frame>=1}",arg=FLIGHT_CANVAS,timeout=25000)
    initial=pose(page)
    assert initial["planetId"]==pid and initial["drawCalls"]>0,initial
    assert any(c["success"] and c["kind"]=="webgl2" for c in graphics(page)["contexts"])
    return initial


def coord(a, key="position"):
    vals=a[key]
    assert isinstance(vals,list) and len(vals)==3 and all(math.isfinite(v) for v in vals)
    return vals


def distance(a,b,key="position"):
    return math.dist(coord(a,key),coord(b,key))


def wait_pose(page, condition, duration=8, recorder=None, name="pose condition"):
    started=perf_counter()
    last=pose(page)
    while not condition(last):
        if perf_counter()-started>duration:
            raise TimeoutError((name,last))
        if recorder:
            recorder.frame()
        page.wait_for_timeout(60)
        last=pose(page)
    return last


@contextmanager
def keys(page,*pressed):
    active=[]
    try:
        for key in pressed:
            page.keyboard.down(key)
            active.append(key)
        yield
    finally:
        for key in reversed(active):
            page.keyboard.up(key)


def pointer_drag(page, canvas, dx, dy):
    canvas.scroll_into_view_if_needed()
    rect=canvas.bounding_box()
    assert rect and rect["width"]>200 and rect["height"]>150,rect
    x,y=rect["x"]+.5*rect["width"],rect["y"]+.48*rect["height"]
    page.mouse.move(x,y)
    page.mouse.down()
    try:
        page.mouse.move(x+dx,y+dy,steps=12)
    finally:
        page.mouse.up()


class Recording:
    """Sample actual screenshots, while the real key remains held. Nothing is replayed."""
    def __init__(self,page,folder):
        self.page=page
        self.folder=folder
        self.folder.mkdir()
        self.rows=[]
        self.start=perf_counter()
        self.last=0
        self.cdp=page.context.new_cdp_session(page)

    def frame(self, force=False):
        now=perf_counter()
        if now-self.last<.32 and not force:
            return
        self.last=now
        data=self.cdp.send("Page.captureScreenshot",{"format":"jpeg","quality":70,
              "fromSurface":True,"captureBeyondViewport":False,
              "clip":{"x":0,"y":0,"width":SIZE["width"],"height":SIZE["height"],"scale":.65}})
        raw=base64.b64decode(data["data"])
        fname=f"frame-{len(self.rows):04}.jpg"
        (self.folder/fname).write_bytes(raw)
        p=pose(self.page)
        self.rows.append({"ms":round((now-self.start)*1000,2),"file":fname,"sha256":sha256(raw).hexdigest(),
                          "frame":p["frame"],"radialAltitude":p["altitude"],"clearance":p["clearance"],
                          "position":p["position"],"heading":p["heading"]})

    def finish(self):
        self.frame(force=True)
        self.cdp.detach()
        assert len(self.rows)>=10
        (self.folder/"frames.json").write_text(json.dumps(self.rows,ensure_ascii=False),encoding="utf8")
        return self.rows


def camera_pose(page):
    canvas=scene(page).get_by_test_id("v2r-space-canvas")
    expect(canvas).to_have_attribute("data-camera-position",re.compile(r"\["),timeout=25000)
    return {"position":json.loads(canvas.get_attribute("data-camera-position")),
            "target":json.loads(canvas.get_attribute("data-camera-target"))}


def compare_camera(later, earlier):
    return max(math.dist(later[k],earlier[k]) for k in earlier)


def no_flight_module_before_optin(page):
    status=light(page)
    resources=page.evaluate("performance.getEntriesByType('resource').map(r=>new URL(r.name).pathname)")
    assert not any(re.search(r"V2RPlanetFlight|V2RFlight|PlanetTerrain|FlightScene",x,re.I) for x in resources),resources
    return status


def capture_scope(page,evidence,filename):
    evidence.shot(page,filename)


def flight_button(page):
    return button(scene(page),"自由飞行")


def open_orbit(page,evidence,galaxy,planet):
    select(page,galaxy)
    button(wb(page),"查看三维场景").click()
    draw(page,galaxy["id"],[planet["id"]])
    canvas=scene(page).get_by_test_id("v2r-space-canvas")
    p0=camera_pose(page)
    pointer_drag(page,canvas,95,-45)
    page.wait_for_timeout(180)
    p1=camera_pose(page)
    assert compare_camera(p1,p0)>0.05,("galaxy did not orbit",p0,p1)
    scene(page).locator(f'[data-body-id="{planet["id"]}"]').click()
    draw(page,planet["id"],[planet["id"]])
    origin=camera_pose(page)
    pointer_drag(page,scene(page).get_by_test_id("v2r-space-canvas"),-110,52)
    page.wait_for_timeout(180)
    user_pose=camera_pose(page)
    assert compare_camera(user_pose,origin)>.05,("personal orbit controls did not respond",origin,user_pose)
    # From the actual camera, inspect a polar approach where a below-cloud
    # clearance test is possible; use normal pointer input only.
    for _ in range(3):
        if user_pose["position"][1]/math.hypot(*user_pose["position"])>.99999:
            break
        pointer_drag(page,scene(page).get_by_test_id("v2r-space-canvas"),0,55)
        page.wait_for_timeout(160)
        user_pose=camera_pose(page)
    assert user_pose["position"][1]/math.hypot(*user_pose["position"]) >.99999,("pointer orbit could not face high latitude",user_pose)
    expect(flight_button(page)).to_be_enabled()
    evidence.mark("real_orbit_camera_changed",before=origin,after=user_pose,
                  galaxy_before=p0,galaxy_after=p1,planet_id=planet["id"])
    capture_scope(page,evidence,"01-personal-orbit")
    return user_pose



def inspect_trace(trace,pid,name):
    rows=trace["frames"]
    assert len(rows)>45,(name,"insufficient real sampled frames",len(rows))
    assert all(x["planetId"]==pid and x["domWorld"]==pid for x in rows),name
    assert len({x["worldGenerationId"] for x in rows})==1
    assert all(x["nativeDraws"]>0 for x in rows)
    assert all(all(math.isfinite(x[k]) for k in ("altitude","terrainHeight","clearance","elapsed","travelMeters")) for x in rows)
    assert all(x["clearance"]>=3.97 and x["meshClearance"]>=3.97 for x in rows),(
        name,"terrain penetration",min(x["clearance"] for x in rows),min(x["meshClearance"] for x in rows))
    assert all(abs(math.hypot(*x["position"])-x["radius"]-x["altitude"])<.01 for x in rows)
    assert all(abs(x["altitude"]-x["terrainHeight"]-x["clearance"])<.01 for x in rows)
    assert all(x["drawCalls"]>0 and x["triangles"]>0 for x in rows)
    assert all(b["frame"]>a["frame"] and b["elapsed"]+1e-9>=a["elapsed"] for a,b in zip(rows,rows[1:]))
    gaps=[]
    for a,b in zip(rows,rows[1:]):
        dt=b["elapsed"]-a["elapsed"]
        delta=distance(a,b)
        assert delta<=25000*max(0,dt)+80,(name,"teleport or discontinuity",dt,delta,a,b)
        gaps.append(delta)
    clouds=[x for x in rows if x["insideCloudBand"] and x["insideCloud"] and x["cloudInsideCount"]>0
            and x["cloudDensity"]>0 and x["cloudInstanceIds"]]
    near=[x for x in rows if x["clearance"]<12]
    assert rows[0]["altitude"]>44000 and rows[-1]["altitude"]>=44000, (name,"incomplete orbit loop")
    assert clouds and max(x["cloudDraws"] for x in clouds)>0,(name,"no cloud-band rendered geometry")
    assert near and min(x["altitude"] for x in rows)<430,(name,"did not descend below cloud layer")
    assert max(x["terrainDraws"] for x in near)>0,(name,"near-ground actual terrain draw missing")
    assert all(q["trusted"] for q in trace["input"]),name
    assert any(q["type"]=="keydown" and q["code"]=="KeyQ" for q in trace["input"])
    assert any(q["type"]=="keydown" and q["code"]=="KeyE" for q in trace["input"])
    assert any(q["type"]=="pointermove" for q in trace["input"])
    return {"sampledFrames":len(rows),"lastDrawFrame":rows[-1]["frame"],
            "minClearanceM":min(x["clearance"] for x in rows),"minAltitudeM":min(x["altitude"] for x in rows),
            "actualCloudSamples":len(clouds),"cloudInstanceIds":sorted({str(i) for row in clouds for i in row["cloudInstanceIds"]}),
            "peakCloudDensity":max(x["cloudDensity"] for x in clouds),
            "minMeshClearanceM":min(x["meshClearance"] for x in rows),"nearGroundSamples":len(near),
            "maxSampleDisplacementM":max(gaps),"radialStartM":rows[0]["altitude"],
            "radialEndM":rows[-1]["altitude"],"displayedDrawingBuffer":rows[-1]["drawingBuffer"]}


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def cross(a,b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]


def angle_to_route(p,side):
    # Navigate to different directions along real polar terrain. This is QA
    # reading the same live pose a user can observe and sending key events;
    # no programmatic changes to the simulator or database.
    desired=[side*.7,0,-.7]
    n,h=p["normal"],p["heading"]
    d=[x-dot(desired,n)*y for x,y in zip(desired,n)]
    return math.atan2(dot(n,cross(h,d)),dot(h,d))


def steer_to_route(page,side,rec):
    for _ in range(16):
        delta=angle_to_route(pose(page),side)
        if abs(delta)<.12:
            return pose(page)
        with keys(page,"ArrowLeft" if delta>0 else "ArrowRight"):
            until=perf_counter()+min(.45,max(.08,abs(delta)/1.35))
            while perf_counter()<until:
                rec.frame()
                page.wait_for_timeout(55)
        page.wait_for_timeout(70)
    raise AssertionError(("user steering did not converge",angle_to_route(pose(page),side)))


def run_route(page,evidence,planet,original_orbit,name,turn,source_frames):
    # Reset only the QA observer, never product pose.
    page.evaluate("window.__b2QA.frames.length=0;window.__b2QA.input.length=0")
    evidence.mark("enter-"+name)
    flight_button(page).click()
    initial=ready(page,planet["id"])
    capture_scope(page,evidence,name+"-02-orbit")
    capture=Recording(page,source_frames)
    root=page.locator(FLIGHT)
    canvas=page.locator(FLIGHT_CANVAS)
    canvas.click()
    base=pose(page)
    capture.frame(force=True)
    page.wait_for_timeout(350)
    assert distance(base,pose(page))<.1,"Flight changed without user input"
    # Turn by actual keyboard and drag, not a requested angle setter.
    heading=pose(page)
    with keys(page,"ArrowLeft" if turn<0 else "ArrowRight"):
        wait_pose(page,lambda p:distance(p,heading,"heading")>.28,6,capture,"keyboard yaw")
    turned=pose(page)
    pointer_drag(page,canvas,turn*64,15)
    wait_pose(page,lambda p:distance(p,turned,"forward")>.03,8,capture,"pointer-look")
    page.wait_for_timeout(350)
    aimed=pose(page)
    assert distance(aimed,heading,"heading")>.22
    aimed=steer_to_route(page,turn,capture)
    # Pause is a real UI action: a held descent key must not move the paused camera.
    button(root,"暂停飞行").click()
    expect(button(root,"继续飞行")).to_be_visible()
    stopped=wait_pose(page,lambda p:p["paused"],3,capture,"pause")
    with keys(page,"q"):
        page.wait_for_timeout(350)
    assert distance(pose(page),stopped)<.1
    button(root,"继续飞行").click()
    canvas.click()
    # Straight manual descent from orbit to actual altitude within cloud band.
    with keys(page,"q"):
        band=wait_pose(page,lambda p:(p["insideCloud"] and p["insideCloudBand"]) or p["altitude"]<420,
                       TIME_LIMIT,capture,"descend into actual cloud")
    assert band["insideCloudBand"] and band["insideCloud"] and band["cloudDensity"]>0 and band["cloudInsideCount"]>0,band
    capture.frame(force=True)
    capture_scope(page,evidence,name+"-03-cloud-band")
    # User decides turn and direction part-way through descent. Distinct route A/B
    # controls are opposite, using independent tangent headings and lateral keys.
    cloud_start=pose(page)
    with keys(page,"q","w"):
        below=wait_pose(page,lambda p:p["altitude"]<410 or p["clearance"]<20,
                        TIME_LIMIT,capture,"manual oblique route below clouds")
    assert distance(cloud_start,below,"normal")>1e-4,"No actual lateral flight"
    # Deliberate near-terrain parallax: stay above terrain, look toward horizon,
    # and translate without changing pitch or heading input. Do not use
    # an overlapping HUD to pass image comparison.
    if pose(page)["clearance"]>145:
        with keys(page,"q"):
            wait_pose(page,lambda p:p["clearance"]<=145,20,capture,"near terrain")
    elif pose(page)["clearance"]<115:
        with keys(page,"e"):
            wait_pose(page,lambda p:p["clearance"]>=130,20,capture,"near terrain clearance")
    with keys(page,"ArrowUp" if pose(page)["pitch"]<-.23 else "ArrowDown"):
        wait_pose(page,lambda p:abs(p["pitch"]+.23)<.045,10,capture,"tilt to ground horizon")
    # Telemetry sampled during held input is not the settled camera. Await
    # the actual idle draw following keyup before each comparison screenshot.
    p0=wait_pose(page,lambda p:all(abs(v)<1e-8 for v in p["input"].values()),4,capture,"settled parallax before")
    canvas.screenshot(path=evidence.output/(name+"-parallax-before.png"))
    with keys(page,"w"):
        wait_pose(page,lambda p:distance(p,p0)>30,12,capture,"real near-ground parallax translation")
    p1=wait_pose(page,lambda p:all(abs(v)<1e-8 for v in p["input"].values()),4,capture,"settled parallax after")
    canvas.screenshot(path=evidence.output/(name+"-parallax-after.png"))
    assert p0["terrainDraws"]>0 and p1["terrainDraws"]>0 and distance(p0,p1)>30 and abs(p0["pitch"]-p1["pitch"])<.01,(
        "parallax pose changed unexpectedly",p0,p1)
    with keys(page,"q"):
        close=wait_pose(page,lambda p:p["clearance"]<4.4,TIME_LIMIT,capture,"terrain collision")
        capture.frame(force=True)
        page.wait_for_timeout(450)
        floor=pose(page)
    assert floor["clearance"]>=3.97 and floor["clearance"]<=4.5,floor
    assert close["terrainDraws"]>0
    near_before=pose(page)
    capture_scope(page,evidence,name+"-04-ground")
    with keys(page,"w","a" if turn<0 else "d"):
        moved=wait_pose(page,lambda p:distance(p,near_before)>5,8,capture,"surface translation")
    capture_scope(page,evidence,name+"-05-ground-moved")
    assert moved["terrainDraws"]>0 and moved["clearance"]>=3.97
    # Ascent is also continuous user input; never use return button to fake ascent.
    with keys(page,"e"):
        orbital=wait_pose(page,lambda p:p["altitude"]>=44500,TIME_LIMIT,capture,"manual ascent")
    capture_scope(page,evidence,name+"-06-returned-orbit")
    frame_meta=capture.finish()
    final=pose(page)
    trace=page.evaluate("window.__b2QA")
    stats=inspect_trace(trace,planet["id"],name)
    trace["captureFrames"]=frame_meta
    trace["checkpoints"]={"initial":initial,"pointerAim":aimed,"cloud":band,"below":below,
                          "collision":floor,"nearBefore":near_before,"nearAfter":moved,
                          "parallaxBefore":p0,"parallaxAfter":p1,
                          "ascended":orbital,"final":final}
    trace["results"]=stats
    (evidence.output/(name+"-trace.json")).write_text(json.dumps(trace,ensure_ascii=False,indent=2),"utf8")

    button(root,"返回轨道视角").click()
    expect(page.locator(FLIGHT)).to_have_count(0)
    expect(scene(page)).to_have_attribute("data-scope-id",planet["id"])
    draw(page,planet["id"],[planet["id"]])
    restored=camera_pose(page)
    error=compare_camera(restored,original_orbit)
    assert error<1e-5,(name,restored,original_orbit,error)
    capture_scope(page,evidence,name+"-07-restored-selection")
    evidence.mark("finished-"+name,**stats,physicalEndpoint=moved["position"],orbitalReturn=restored,
                  restoredCameraError=error)
    return trace


def run(browser,evidence,temp):
    port=spare_port()
    root=temp/"data"
    root.mkdir()
    with server(root,port,1) as (url,volume):
        context,page=evidence.page(browser,url)
        context.add_init_script(TRACE)
        try:
            page.goto(url,wait_until="domcontentloaded")
            evidence.mark("blank_workspace")
            uid,path=named_workspace(page,evidence,url,volume)
            evidence.mark("s08_default",graphics=no_flight_module_before_optin(page))
            galaxy=create(page,"新建星系",GALAXY,31,47,parent="",evidence=evidence,url=url)
            select(page,galaxy)
            planet=create(page,"新建行星",PLANET,64,55,parent=galaxy["id"],evidence=evidence,url=url)
            assert state(page,url)[1]==[galaxy,planet]
            # Select same actual galaxy from home; the orbit helper does not seed
            # scene fixtures or navigate a synthetic path.
            # Re-opening the real product initializes its normal calendar,
            # which happens once on first GET session with browser timezone.
            # Freeze pre-flight evidence only after this application setup.
            page.reload(wait_until="domcontentloaded")
            no_flight_module_before_optin(page)
            assert state(page,url)[1]==[galaxy,planet]
            before_db=workspace_digest(path)
            original_orbit=open_orbit(page,evidence,galaxy,planet)
            # Freeze the product data, not the real-flight data. The two routes
            # both start from exactly the user's own orbit selection.
            start_net=len(evidence.network)
            path_a=temp/"frames-a"
            path_b=temp/"frames-b"
            a=run_route(page,evidence,planet,original_orbit,"approach-a",-1,path_a)
            b=run_route(page,evidence,planet,original_orbit,"approach-b",1,path_b)
            assert a["checkpoints"]["initial"]["worldGenerationId"] == b["checkpoints"]["initial"]["worldGenerationId"]
            assert distance(a["checkpoints"]["initial"],b["checkpoints"]["initial"])<.1,"same orbit did not launch same world position"
            assert distance(a["checkpoints"]["pointerAim"],b["checkpoints"]["pointerAim"],"heading")>.25,"same scripted heading"
            end_a=a["checkpoints"]["nearAfter"]
            end_b=b["checkpoints"]["nearAfter"]
            sep=distance(end_a,end_b)
            assert sep>30,("approaches converged on same preset",sep)
            assert workspace_digest(path)==before_db
            assert state(page,url)[1]==[galaxy,planet]
            writes=[r for r in evidence.network[start_net:] if r["path"].startswith("/api/") and r["method"] not in {"GET","HEAD"}]
            assert not writes,writes
            evidence.mark("independent_routes_and_data_isolation",endpointSeparationM=sep,
                          world_id=planet["id"],universe_id=uid,noWrites=True)
            button(scene(page),"返回上一视角").click()
            expect(scene(page)).to_have_attribute("data-scope-id",galaxy["id"])
            button(scene(page),"返回工作台").click()
            expect(wb(page)).to_be_visible()
            expect(scene(page)).to_have_count(0)
            before=graphics(page)["draws"]
            page.wait_for_timeout(200)
            assert graphics(page)["draws"]==before and graphics(page)["canvases"]==0
            capture_scope(page,evidence,"08-returned-workbench")
        finally:
            context.close()
        fallback,page=evidence.page(browser,url,disabled=True,mode="reduce")
        try:
            page.goto(url,wait_until="domcontentloaded")
            evidence.mark("default_without_webgl",graphics=no_flight_module_before_optin(page))
            select(page,galaxy)
            button(wb(page),"查看三维场景").click()
            expect(scene(page)).to_have_attribute("data-renderer","unavailable",timeout=25000)
            scene(page).locator(f'[data-body-id="{planet["id"]}"]').click()
            expect(scene(page)).to_have_attribute("data-scope-id",planet["id"])
            expect(flight_button(page)).to_be_disabled()
            expect(page.locator(FLIGHT)).to_have_count(0)
            assert not any(c["success"] for c in graphics(page)["contexts"]) and not graphics(page)["draws"]
            capture_scope(page,evidence,"09-no-webgl-no-flight")
            button(scene(page),"返回工作台").click()
            expect(wb(page)).to_be_visible()
            assert workspace_digest(path)==before_db
        finally:
            fallback.close()
    assert not evidence.external and not evidence.errors,(evidence.external,evidence.errors)
    return [path_a,path_b]



class FlightEvidence(Evidence):
    def save(self,report):
        report.update(timeline=self.timeline,external_attempts=self.external,page_errors=self.errors,
                      loopback_responses=len(self.network))
        (self.output/"b2-result.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
        (self.output/"browser.log").write_text("\n".join(json.dumps(q,ensure_ascii=False) for q in self.network)+"\n","utf8")
        files=[p for p in self.output.iterdir() if p.is_file() and p.name!="SHA256SUMS.txt"]
        (self.output/"SHA256SUMS.txt").write_text("".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(files)),"utf8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--channel",default="chrome")
    parser.add_argument("--guard-nvidia",action="store_true")
    parser.add_argument("--encoder-python",default=sys.executable,help="Python with Pillow available for CPU-only WebP encoding.")
    args=parser.parse_args()
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory(prefix="cognisphere-b2-") as tmp,sync_playwright() as pw:
        temp=Path(tmp)
        evidence=FlightEvidence(out,temp)
        report={"status":"failed"}
        try:
            # Test the encoder dependency *before* launching the GPU browser.
            subprocess.run([args.encoder_python,"-B","-c","import PIL"],check=True,stdout=subprocess.DEVNULL)
            report.update(provenance())
            report["boundary"]="B2 manual orbit/free-flight test; not G1, B3/B4, full-scale performance or real-user data."
            with thermal_guard(args.guard_nvidia,report):
                chrome=pw.chromium.launch(channel=args.channel,args=["--disable-background-networking","--disable-sync","--no-first-run"])
                report["runtime"]={"browser":chrome.version,"viewport":SIZE}
                try:
                    cdp=chrome.new_browser_cdp_session()
                    gpu=cdp.send("SystemInfo.getInfo")["gpu"]
                    report["runtime"]["gpu_devices"]=[{"device":d.get("deviceString"),"driver":d.get("driverVersion")} for d in gpu["devices"]]
                    report["runtime"]["gl_renderer"]=(gpu.get("auxAttributes") or {}).get("glRenderer")
                    cdp.detach()
                    assert "swiftshader" not in (report["runtime"]["gl_renderer"] or "").lower()
                    sources=run(chrome,evidence,temp)
                finally:
                    chrome.close()
            report["recordings"]=[]
            report["visualParallax"]=[]
            for name,folder in zip(("approach-a","approach-b"),sources):
                delta=subprocess.run([args.encoder_python,"-B","-X","utf8","-c",PARALLAX_CHECK,
                                      str(out/(name+"-parallax-before.png")),str(out/(name+"-parallax-after.png"))],
                                     capture_output=True,text=True,timeout=30)
                if delta.returncode:
                    raise AssertionError("Actual near-ground pixel parallax failed: "+delta.stderr)
                report["visualParallax"].append({"route":name,**json.loads(delta.stdout)})
                artifact=out/(name+"-continuous.webp")
                meta=json.loads((folder/"frames.json").read_text("utf8"))
                assert all(sha256((folder/f["file"]).read_bytes()).hexdigest()==f["sha256"] for f in meta)
                process=subprocess.run([args.encoder_python,"-B","-X","utf8","-c",ENCODE,str(folder),str(artifact)],
                                       capture_output=True,text=True,check=True,timeout=100)
                encoded=json.loads(process.stdout)
                report["recordings"].append({"file":artifact.name,"sha256":sha256(artifact.read_bytes()).hexdigest(),**encoded})
            report["status"]="passed"
        except Exception as failure:
            report["failure"]={"step":evidence.phase,"kind":type(failure).__name__,"details":evidence.clean(str(failure))}
            raise
        finally:
            evidence.save(report)


if __name__=="__main__":
    main()

