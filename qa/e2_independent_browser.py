"""E2 browser acceptance: exact actual API fixture after cold restart, no WebGL.
Only owned localhost service, no external source visits in this test.
"""
import argparse,json
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
from b1_browser import ROOT,spare_port,server,wb,button,INSTRUMENT
from b2_browser import TRACE,no_flight_module_before_optin
from d1_browser_guard import guard
from d1_browser_feedback import dist_fingerprint
from d2_api_helpers import service_client
from d4_fixture import D4
from g2_browser import Evidence
from g3_rework_snapshot import freeze,same_candidate
from e2_independent_fixture import snapshot,R

def exercise(p,d,f,e,goal_name,key,stage):
    g=f["goals"][goal_name];plot=f["plots"][key]
    start=wb(p)
    button(start.locator("[data-g3-recent-learning]"),"计划与回响").click()
    planner=p.get_by_test_id("v2r-e1-planner")
    expect(planner).to_be_visible(timeout=15000)
    planner.get_by_role("navigation",name="学习计划视图").get_by_role("button",name="成果目标").click()
    goals=p.get_by_test_id("v2r-e1-goals")
    card=goals.locator('[data-e1-goal-id="'+g["id"]+'"]')
    expect(card).to_be_visible()
    button(card,"查看成果路线").click()
    desk=p.get_by_test_id("v2r-navigation-desk")
    expect(desk).to_be_visible(timeout=15000)
    button(desk,"查看阶段 "+str(stage)).click()
    desk.get_by_role("button",name="查看学习成果与核验 · "+plot["name"],exact=True).click()
    route=p.get_by_test_id("v2r-e1-assessment-route")
    expect(route).to_be_visible(timeout=15000)
    panel=p.get_by_test_id("e2-resource-panel")
    expect(panel).to_have_attribute("data-e2-knowledge",plot["knowledgeId"])
    assert not panel.evaluate("(x)=>x.open")
    panel.locator("summary").first.click()
    expect(panel.locator("article[data-resource-id]").first).to_be_visible(timeout=15000)
    no_flight_module_before_optin(p)
    assert p.evaluate("document.documentElement.scrollWidth-innerWidth")<=1
    assert p.evaluate("window.__b1Graphics.draws") == 0
    e.shot(p,"E2-"+goal_name+"-resources")
    select=panel.locator("fieldset select").first
    with p.expect_response(lambda r:r.url.endswith(R+"/recommend") and r.request.method=="POST") as rr:
        select.select_option("zh" if goal_name=="exam" else "en")
    assert rr.value.ok
    e.shot(p,"E2-"+goal_name+"-filtered")
    return {"goalId":g["id"],"knowledgeId":plot["knowledgeId"],"zeroWebGLDraws":True,"width":p.viewport_size["width"]}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--prior",type=Path,required=True);a=ap.parse_args()
    out=a.output.resolve();prior=a.prior.resolve();base=(ROOT/"docs/v2r/evidence/E2").resolve()
    assert out.is_relative_to(base) and prior.is_relative_to(base) and dist_fingerprint()==a.index_sha256
    raw=json.loads((prior/"e2-independent-api-result.json").read_text("utf8"));assert raw["status"]=="passed"
    root=Path(raw["retainedSyntheticRoot"]).resolve();assert root.name.startswith("e2-independent-") and root.parent==(Path.home()/"AppData/Local/Temp").resolve()
    f=json.loads((prior/"fixture-identities.json").read_text("utf8"));out.mkdir(parents=True,exist_ok=False)
    e=Evidence(out,root,"E2-"+uuid4().hex);candidate=freeze()
    report={"status":"failed","indexSHA256":a.index_sha256,"prior":str(prior)}
    try:
        with guard(out/"thermal.jsonl"),server(root,spare_port(),3) as (url,vol),service_client(url) as c,sync_playwright() as pw:
            d=D4(c,vol/"workspace");before=snapshot(d)
            browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
            try:
                for width,height,goal,key in [(1366,768,"exam","cache"),(390,844,"practice","practice")]:
                    e.segment("e2-"+goal);ctx,p=e.page(browser,url,disabled=True);ctx.add_init_script(TRACE)
                    try:
                        p.set_viewport_size({"width":width,"height":height});p.goto(url,wait_until="networkidle")
                        report[goal]=exercise(p,d,f,e,goal,key,2)
                    except BaseException:
                        e.shot(p,"failed-"+goal);raise
                    finally:ctx.close()
            finally:browser.close()
            assert snapshot(d)==before
        same_candidate(candidate,freeze());assert not e.external and not e.errors
        report["status"]="passed"
    except BaseException as exc:report["failure"]=e.clean(str(exc));raise
    finally:e.save(report);(out/"g2-browser-result.json").rename(out/"e2-independent-browser-result.json")
if __name__=="__main__":main()


