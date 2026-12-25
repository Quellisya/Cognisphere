"""Bounded final-candidate B3 S07 native hybrid-world check.
Separate synthetic fixture, real UI, trusted flight controls, no pose injection.
"""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json,math,subprocess,sys
from playwright.sync_api import expect,sync_playwright
from b1_browser import ROOT,server,spare_port,named_workspace,create,select,thermal_guard,graphics,wb,scene,workspace_digest,provenance,button
from b2_browser import ready,keys,wait_pose,FLIGHT,FLIGHT_CANVAS,no_flight_module_before_optin
from b3_browser import (SettlementEvidence, capture_note, place, surface, synthetic_historical_verification,
                        actual_orbit, read_pose, strict_read_only, write_json, GALAXY,PLANET,TITLE_A,MARKER_A,
                        TITLE_B,MARKER_B)

A7="A7-tidal-walk-far-public"
G0="G0-art-revision-1-2"

def hybrid(p):
    return (p is not None and A7 in p["renderedAssetIds"] and G0 in p["renderedAssetIds"]
            and p["terrainDraws"]>0 and bool(p["renderedPlotIds"]) and p["landscapeDraws"]>0)

def check(browser,evidence,root):
    root.mkdir()
    with server(root,spare_port(),1) as (url,volume):
        context,page=evidence.observe(browser,url)
        try:
            page.goto(url,wait_until="domcontentloaded")
            uid,path=named_workspace(page,evidence,url,volume)
            galaxy=create(page,"新建星系",GALAXY,31,47,parent="",evidence=evidence,url=url)
            select(page,galaxy)
            planet=create(page,"新建行星",PLANET,64,55,parent=galaxy["id"],evidence=evidence,url=url)
            page.reload(wait_until="domcontentloaded")
            no_flight_module_before_optin(page)
            a=capture_note(page,TITLE_A,MARKER_A,planet["id"])
            b=capture_note(page,TITLE_B,MARKER_B,planet["id"])
            pa=place(page,evidence,url,path,planet,a)
            pb=place(page,evidence,url,path,planet,b)
            synthetic_historical_verification(page,evidence,url,path,pa)
            page.reload(wait_until="domcontentloaded")
            no_flight_module_before_optin(page)
            layout=surface(page,url,path,planet)
            assert len(layout["plots"])==2
            base=workspace_digest(path)
            net=len(evidence.network)
            orbit=actual_orbit(page,evidence,galaxy,planet)
            button(scene(page),"自由飞行").click()
            initial=ready(page,planet["id"])
            canvas=page.locator(FLIGHT_CANVAS)
            canvas.focus()
            # Downward view is a normal trusted flight input. Hold ordinary
            # descent from the chosen near-polar orbital view, no camera setter.
            with keys(page,"ArrowDown"):
                down=wait_pose(page,lambda p:p["pitch"]<math.radians(-85),8,name="look down toward personal city")
            with keys(page,"q"):
                near=wait_pose(page,lambda p:p["clearance"]<260,55,name="actual continuous descent")
            settled=wait_pose(page,lambda p:abs(p["input"]["lift"])<.01,6,name="idle descent")
            # A broad overhead shot includes the known actual public amenity on
            # the opposite bank (+Z) as well as existing formal parcels (-Z).
            if settled["clearance"]<175:
                with keys(page,"e"):
                    wait_pose(page,lambda p:p["clearance"]>230,8,name="actual higher overview")
                settled=wait_pose(page,lambda p:abs(p["input"]["lift"])<.01,5,name="settled higher overview")
            # Keep a bounded ordinary user camera steering attempt at most two
            # seconds per direction if frustum still excludes an asset.
            for move in ("ArrowLeft","ArrowRight","e","q"):
                if hybrid(read_pose(page)):break
                with keys(page,move):
                    ended=wait_pose(page,lambda p:hybrid(p) or
                                       (p["elapsed"]-settled["elapsed"]>.22),
                                       5,name="actual bounded framing control")
                settled=wait_pose(page,lambda p:not any(abs(v)>.01 for v in p["input"].values()),5,name="idle framing")
            current=read_pose(page)
            trace=page.evaluate("window.__b2QA")
            write_json(evidence.output/"hybrid-native-trace.json",trace)
            canvas.screenshot(path=evidence.output/"actual-hybrid-canvas.png",timeout=20000)
            evidence.shot(page,"actual-hybrid-product")
            assert hybrid(current),("no simultaneous native hybrid draw",current)
            assert current["worldGenerationId"]==initial["worldGenerationId"] and current["planetId"]==planet["id"]
            assert pa["id"] in current["renderedPlotIds"]
            assert any(x["type"]=="keydown" and x["code"]=="ArrowDown" and x["trusted"] for x in trace["input"])
            assert any(x["type"]=="keydown" and x["code"]=="KeyQ" and x["trusted"] for x in trace["input"])
            evidence.mark("final_candidate_real_same_world_hybrid",worldId=current["worldGenerationId"],actualPose=current,
                          originalAsset=A7,proceduralAsset=G0,actualScreenshot="actual-hybrid-canvas.png",
                          realUserControls=True)
            strict_read_only(evidence,path,base,net,"final candidate S07 same-world actual draws")
            assert not evidence.external and not evidence.errors
        finally:
            context.close()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--guard-nvidia",action="store_true")
    args=parser.parse_args()
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory(prefix="cog-b3-hybrid-") as tmp,sync_playwright() as pw:
        evidence=SettlementEvidence(out,Path(tmp))
        report={"status":"failed"}
        try:
            report.update(provenance())
            report["boundary"]="Supplemental final B3 S07 same-world native A7+G0 draw proof, not another complete B3 run."
            with thermal_guard(args.guard_nvidia,report):
                browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
                try:
                    cdp=browser.new_browser_cdp_session()
                    gpu=cdp.send("SystemInfo.getInfo")["gpu"]
                    report["runtime"]={"browser":browser.version,"gl_renderer":(gpu.get("auxAttributes") or {}).get("glRenderer")}
                    cdp.detach()
                    assert "swiftshader" not in (report["runtime"]["gl_renderer"] or "").lower()
                    check(browser,evidence,Path(tmp)/"data")
                finally:
                    browser.close()
            report["status"]="passed"
        except Exception as err:
            report["failure"]={"step":evidence.phase,"kind":type(err).__name__,"details":evidence.clean(str(err))}
            raise
        finally:
            evidence.save(report)

if __name__=="__main__":
    main()
