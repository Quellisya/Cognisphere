"""D4 actual reclassification UI, original history spatial marker, current real
knowledge navigation and return. Real typed planets, actual signed product API
fixture with no external provider. Frozen candidate only."""
import argparse,json,tempfile,math
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
from b1_browser import ROOT,server,spare_port,button,wb,scene,state,draw,ok
from b2_browser import TRACE,FLIGHT,ready,wait_pose,no_flight_module_before_optin
from b3_browser import actual_orbit,locate_plot,read_pose,read_note_marker,stable_href,response_is,eye_pose,compare_eye
from b4_browser import TRANSFER_TRACE,route_frames,TRANSFER
from c3_browser import structural_tables,delta
from d1_browser_guard import guard
from d1_browser_feedback import dist_fingerprint
from d34_snapshot import freeze,same_candidate
from d2_api_helpers import service_client
from d4_fixture import D4,prepare,RECLASS
from d4_reclassification_api import same_plot,business,history
from g2_browser import Evidence

def panel(page):
    tab=wb(page).locator("#v2rw-tab-core");tab.click()
    wb(page).get_by_test_id("v2r-d4-open-core").click()
    root=page.get_by_test_id("v2r-d4-reclassification");expect(root).to_be_visible(timeout=20000);return root

def preview_move(page,root,e,f,target):
    root.get_by_label("操作类型").select_option("move")
    filter=root.get_by_label("来源星球筛选");filter.select_option(f["planetA"])
    row=root.locator('[data-d4-plot-id="'+f["plot"]["id"]+'"]')
    expect(row).to_be_visible(timeout=12000);row.locator('input[type="checkbox"]').check()
    root.get_by_label("目标星球").select_option(target)
    root.get_by_label("归类原因").fill("D4 用户现场选择真实合成知识重新归类")
    with page.expect_response(response_is("POST",RECLASS+"/preview"),timeout=20000) as wire:
        button(root,"预览重新归类").click()
    result=ok(wire.value);assert not result["blocking"]
    diff=root.locator('[data-d4-preview-kind="classification"]')
    expect(diff).to_be_visible();expect(diff.locator('[data-d4-migration-plot="'+f["plot"]["id"]+'"]')).to_be_visible()
    e.shot(page,"actual-reclassification-impact-preview");return result

def transfer_history(page,e,row,port,target):
    start=page.evaluate("window.__b4RouteQA.frames.length")
    row.locator('button[data-route-kind="history"][data-route-id="'+port["id"]+'"]').click()
    transfer=page.locator(TRANSFER);expect(transfer).to_be_visible(timeout=18000)
    expect(transfer).to_have_attribute("data-route-kind","history")
    expect(transfer).to_have_attribute("data-route-id",port["id"])
    expect(transfer).to_have_attribute("data-source-planet",port["fromPlanetId"])
    expect(transfer).to_have_attribute("data-target-planet",target["planetId"])
    page.wait_for_function("""s=>{const c=document.querySelector(s+' canvas');return c&&Number(c.dataset.routeProgress)>.25}""",arg=TRANSFER,timeout=18000)
    e.shot(page,"actual-history-jump-in-motion")
    expect(transfer).to_have_attribute("data-route-state","ready",timeout=30000)
    frames=route_frames(page,start);assert len(frames)>=8 and any(r["nativeDraws"]>0 and r["drawn"].get("jump") and not r["drawn"].get("relations") for r in frames)
    assert all(r["kind"]=="history" and r["routeId"]==port["id"] and not r["drawn"].get("relations") for r in frames)
    e.shot(page,"actual-history-jump-no-formal-route")
    button(transfer,"抵达目标星球").click();draw(page,target["planetId"],[target["planetId"]])
    button(scene(page),"自由飞行").click();ready(page,target["planetId"])
    current=wait_pose(page,lambda p:p["selectedPlotId"]==target["id"] and target["id"] in p["renderedPlotIds"],15,name="actual history arrived same plot")
    e.shot(page,"actual-history-arrived-current-building")
    return current,frames

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/D4").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="d4-browser-",dir=Path.home()/"AppData/Local/Temp") as tmp:
        root=Path(tmp);e=Evidence(out,root,"D4-Browser-"+uuid4().hex);frozen=freeze();(out/"candidate-inputs.json").write_text(json.dumps(frozen,indent=1,ensure_ascii=False),"utf8")
        report={"status":"failed","scope":"Actual UI reclassification and historical spatial return, isolated synthetic only","indexSHA256":a.index_sha256}
        try:
            with guard(out/"thermal.jsonl"),server(root,spare_port(),1) as (url,volume),service_client(url) as c,sync_playwright() as pw:
                path=volume/"workspace";f=prepare(c,path);d=D4(c,path);browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
                try:
                    e.segment("actual-ui-and-history");ctx,p=e.page(browser,url);ctx.add_init_script(TRACE);ctx.add_init_script(TRANSFER_TRACE)
                    try:
                        p.goto(url,wait_until="networkidle");no_flight_module_before_optin(p)
                        orig=business(d,path,f);baseline=structural_tables(path)
                        box=panel(p);cancelled=preview_move(p,box,e,f,f["planetB"])
                        with p.expect_response(response_is("POST",RECLASS+"/cancel"),timeout=20000) as reply:
                            button(box,"取消预览").click()
                        assert ok(reply.value)["cancelled"]
                        assert structural_tables(path)==baseline,delta(baseline,structural_tables(path))
                        report["cancel"]={"preview":cancelled,"actualCancel":True,"formalWrite":False}
                        # Re-use the still-selected actual UI state, or side panel
                        # if reset by the cancellation.
                        pre=preview_move(p,box,e,f,f["planetB"])
                        with p.expect_response(response_is("POST",RECLASS+"/confirm"),timeout=25000) as reply:
                            box.get_by_test_id("v2r-d4-confirm").click()
                        receipt=ok(reply.value);moved=d.plot(f["planetB"],f["A"]["id"]);same_plot(f["plot"],moved)
                        assert (moved["x"],moved["z"])==(f["plot"]["x"],f["plot"]["z"])
                        assert business(d,path,f)==orig
                        port=next(h for h in history(d,f["planetA"]) if h["plotId"]==moved["id"])
                        report["move"]={"receipt":receipt,"port":port,"preservedStablePlot":moved}
                        e.shot(p,"actual-migration-committed")
                        p.reload(wait_until="networkidle");no_flight_module_before_optin(p)
                        navbefore=d.get("/api/v2/surface/navigation");before_flight=structural_tables(path)
                        bodies={b["id"]:b for b in state(p,url)[1]};planet=bodies[f["planetA"]];galaxy=bodies[planet["parent"]]
                        actual_orbit(p,e,galaxy,planet);button(scene(p),"自由飞行").click();ready(p,planet["id"])
                        old=p.get_by_test_id("v2r-flight-migration-history");expect(old).to_be_visible(timeout=20000)
                        if old.get_attribute("open") is None:old.locator("summary").click()
                        row=old.locator('[data-history-receipt-id="'+port["id"]+'"]');expect(row).to_be_visible()
                        row.locator('[data-history-origin="'+port["id"]+'"]').click()
                        prior=wait_pose(p,lambda q:q.get("selectedHistoryId")==port["id"] and port["id"] in q.get("drawnHistoryMarkerIds",[]) and not q.get("selectedPlotId"),15,name="actual historical origin marker")
                        assert port["from"]=={"x":f["plot"]["x"],"z":f["plot"]["z"]}
                        e.shot(p,"actual-original-history-marker")
                        current,frames=transfer_history(p,e,row,port,moved)
                        # Actual current building data and source reader; same
                        # original link and no new knowledge/semantic relation.
                        report["history"]={"from":prior,"arrived":current,"samples":len(frames),"actualNonFormalJump":True}
                        (out/"history-native-transfer-frames.json").write_text(json.dumps(frames,ensure_ascii=False,indent=1),"utf8")
                        button(p.locator(FLIGHT),"返回上一星球").click()
                        resumed=wait_pose(p,lambda q:q.get("worldGenerationId")==prior["worldGenerationId"] and q.get("selectedHistoryId")==port["id"],25,name="back to exact historical origin")
                        error=compare_eye(eye_pose(prior),eye_pose(resumed));assert error<1e-5,error
                        e.shot(p,"actual-return-same-old-origin")
                        assert d.get("/api/v2/surface/navigation")==navbefore and structural_tables(path)==before_flight,delta(before_flight,structural_tables(path))
                        report["return"]={"cameraError":error,"historyId":port["id"],"formalWrite":False}
                    except Exception:e.shot(p,"failed-browser-state");raise
                    finally:ctx.close()
                finally:browser.close()
            assert not e.external and not e.errors
            same_candidate(frozen,freeze());report["sameProductionHashes"]=True;report["status"]="passed"
        except BaseException as exc:report["failure"]=e.clean(str(exc));raise
        finally:e.save(report);(out/"g2-browser-result.json").rename(out/"d4-browser-result.json")
if __name__=="__main__":main()



