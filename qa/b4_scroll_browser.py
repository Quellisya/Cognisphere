"""Targeted B4 same-build cross-world scroll restoration repeatability.

Actual UI-built A/B source and destination, one real directed edge. Deliberate
trusted wheel before an auto-scrolled real click, then ordinary repeated route.
No fake camera state or injected scroll restoration; all capture is read-only.
"""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import expect,sync_playwright
from b1_browser import ROOT,server,spare_port,named_workspace,create,select,thermal_guard,button,wb,provenance,workspace_digest
from b2_browser import no_flight_module_before_optin,FLIGHT
from b3_browser import capture_note,place,synthetic_historical_verification,relation,surface,strict_read_only
from b4_browser import (NavigationEvidence,source_orbit_and_plot,nav_api,exact_nav_digest,snapshot_flight,
                        route_transition,back_world,NAV,write_json)

def run(browser,evidence,root):
    root.mkdir()
    with server(root,spare_port(),1) as (url,volume):
        context,page=evidence.observe(browser,url)
        try:
            page.goto(url,wait_until="domcontentloaded")
            uid,path=named_workspace(page,evidence,url,volume)
            domains=[]
            for i,name in enumerate(("Scroll A","Scroll B")):
                if i:
                    page.reload(wait_until="domcontentloaded")
                    no_flight_module_before_optin(page)
                g=create(page,"新建星系",name,22+40*i,45-15*i,parent="",evidence=evidence,url=url)
                select(page,g)
                p=create(page,"新建行星",name+" Planet",42,70,parent=g["id"],evidence=evidence,url=url)
                domains.append((g,p))
            page.reload(wait_until="domcontentloaded")
            no_flight_module_before_optin(page)
            notes=[capture_note(page,"B4 Scroll original "+str(i),"Actual synthetic fixture note "+str(i),domain[1]["id"])
                   for i,domain in enumerate(domains)]
            plots=[place(page,evidence,url,path,d[1],n) for d,n in zip(domains,notes)]
            edge=relation(page,notes[0],notes[1])
            for p in plots:synthetic_historical_verification(page,evidence,url,path,p)
            page.reload(wait_until="domcontentloaded")
            no_flight_module_before_optin(page)
            plots=[surface(page,url,path,d[1])["plots"][0] for d in domains]
            baseline=workspace_digest(path);net=len(evidence.network);actual_nav=nav_api(page,url,path)
            orbit,_=source_orbit_and_plot(page,evidence,domains[0],plots[0])
            for tag,auto in (("deliberate-auto-scroll",True),("normal-repeat",False)):
                trigger=button(page.locator(NAV),"沿正式关系前往 · "+plots[1]["name"])
                expect(trigger).to_be_visible(timeout=12000)
                if auto:
                    # Trusted mouse-wheel input, not a programmatic setter.
                    page.mouse.move(24,110)
                    for _ in range(3):page.mouse.wheel(0,-2200)
                    page.wait_for_timeout(250)
                    origin_before=snapshot_flight(page)
                    box=trigger.bounding_box()
                    assert box and box["y"]>page.viewport_size["height"]+20,("route target was not offscreen",box,origin_before["scrollY"])
                else:
                    trigger.scroll_into_view_if_needed()
                    page.wait_for_timeout(100)
                    origin_before=snapshot_flight(page)
                pre_scroll=origin_before["scrollY"]
                route_transition(page,evidence,trigger,"relation",plots[0],plots[1],edge["id"],tag,origin_snapshot=origin_before)
                actual_click_scroll=origin_before["scrollY"]
                if auto: assert abs(actual_click_scroll-pre_scroll)>100,(pre_scroll,actual_click_scroll)
                else: assert abs(actual_click_scroll-pre_scroll)<=2,(pre_scroll,actual_click_scroll)
                result=back_world(page,evidence,origin_before,tag+"-back")
                samples=[]
                for wait_ms in (0,200,400,800,1000):
                    if wait_ms: page.wait_for_timeout(wait_ms)
                    now=snapshot_flight(page)
                    samples.append({"delayMs":wait_ms,"actualScrollY":now["scrollY"],"plotListScroll":now["plotListScroll"]})
                    assert abs(now["scrollY"]-actual_click_scroll)<=2,(tag,actual_click_scroll,samples)
                    assert abs(now["plotListScroll"]-origin_before["plotListScroll"])<=2
                    assert now["plot"]==origin_before["plot"] and now["world"]==origin_before["world"]
                evidence.mark("repeatability_actual_click_and_delayed_stable_scroll",tag=tag,preLocatorScroll=pre_scroll,
                              actualClickScroll=actual_click_scroll,restoredCameraError=result["cameraError"],
                              delayedSamples=samples,actualClickThresholdPx=2)
                evidence.shot(page,tag+"-delayed-stable")
            assert exact_nav_digest(nav_api(page,url,path))==exact_nav_digest(actual_nav)
            strict_read_only(evidence,path,baseline,net,"repeated cross-world actual scroll and return")
            write_json(evidence.output/"scroll-actual-native-flight-trace.json",page.evaluate("window.__b2QA"))
            write_json(evidence.output/"scroll-trusted-clicks.json",page.evaluate("window.__b4RouteQA.clicks"))
        finally:
            context.close()
    assert not evidence.external and not evidence.errors

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--guard-nvidia",action="store_true")
    args=parser.parse_args()
    out=args.output.resolve(); out.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory(prefix="cog-b4-scroll-") as tmp,sync_playwright() as pw:
        evidence=NavigationEvidence(out,Path(tmp))
        report={"status":"failed"}
        try:
            report.update(provenance())
            report["boundary"]="Supplemental B4 same-final-candidate trusted-origin scroll repeatability, no personal data."
            with thermal_guard(args.guard_nvidia,report):
                browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
                try:
                    cdp=browser.new_browser_cdp_session()
                    gpu=cdp.send("SystemInfo.getInfo")["gpu"]
                    report["runtime"]={"browser":browser.version,"gl_renderer":(gpu.get("auxAttributes") or {}).get("glRenderer")}
                    cdp.detach()
                    assert "swiftshader" not in (report["runtime"]["gl_renderer"] or "").lower()
                    run(browser,evidence,Path(tmp)/"data")
                finally:
                    browser.close()
            report["status"]="passed"
        except Exception as failure:
            report["failure"]={"step":evidence.phase,"kind":type(failure).__name__,"details":evidence.clean(str(failure))}
            raise
        finally:
            evidence.save(report)
if __name__=="__main__":main()
