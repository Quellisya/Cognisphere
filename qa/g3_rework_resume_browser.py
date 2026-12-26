"""Resume an actual previous isolated graph, without generating it again.
This is continuation of R02 actual candidate, with cold server restart.
"""
import argparse,json
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
from b1_browser import ROOT,spare_port,ok,button
from b2_browser import TRACE,no_flight_module_before_optin
from b3_browser import response_is
from g3_rework_browser import check_chat,guide,tools,fits,close_guide
from g3_rework_global_browser import finish_import,graphs,verify_revocation,real_review
from g3_rework_fixture import historical_server
from g3_rework_provider import provider
from g3_rework_snapshot import freeze,same_candidate
from d1_browser_feedback import dist_fingerprint
from d1_browser_guard import guard
from g2_browser import Evidence
from d2_api_helpers import service_client
from d4_fixture import D4

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--prior",type=Path,required=True);ap.add_argument("--visual-review-only",action="store_true");a=ap.parse_args()
    out=a.output.resolve();prior=a.prior.resolve();base=(ROOT/"docs/v2r/evidence/G3").resolve()
    assert out.is_relative_to(base) and prior.is_relative_to(base) and dist_fingerprint()==a.index_sha256
    source=json.loads((prior/"g3-global-browser-result.json").read_text("utf8"));root=Path(source["retainedSyntheticRoot"]).resolve()
    assert root.name.startswith("g3-rework-global-") and root.parent==(Path.home()/"AppData/Local/Temp").resolve()
    f=json.loads((prior/"fixture-identities.json").read_text("utf8"))
    rawfile=next((root/"settings/knowledge-maps").glob("*.json"));rows=json.loads(rawfile.read_text("utf8"));g2=next(iter(rows.values()))
    assert g2["version"]==2 and len(g2["nodes"])==len(g2["edges"])==7
    g1={**g2,"version":1,"nodes":[n for n in g2["nodes"] if n["version"]==1],"edges":[n for n in g2["edges"] if n["version"]==1],"history":g2["history"][:1]}
    out.mkdir(parents=True,exist_ok=False);e=Evidence(out,root,"G3-resume-"+uuid4().hex);frozen=freeze()
    (out/"graph-before-cold-restart.json").write_text(json.dumps(g2,ensure_ascii=False,indent=1),"utf8")
    report={"status":"failed","indexSHA256":a.index_sha256,"retainedSyntheticRoot":str(root),"prior":str(prior),"coldRestart":True}
    try:
        with guard(out/"thermal.jsonl"),historical_server(root,spare_port(), max(int(p.stem.split("-")[-1]) for p in root.glob("server-*.log"))+1) as (url,vol,clock),service_client(url) as c,provider() as (supplier,ep),sync_playwright() as pw:
            path=vol/"workspace";d=D4(c,path);browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
            try:
                e.segment("g3-actual-resume-cold");ctx,p=e.page(browser,url);ctx.add_init_script(TRACE)
                try:
                    p.goto(url,wait_until="networkidle");no_flight_module_before_optin(p)
                    # Reconfigure only synthetic test provider in the actual GUI (old ephemeral endpoint stopped).
                    report["profile"]=check_chat(p,e,d,f,supplier,ep)
                    panel=guide(p);tools(panel);panel.get_by_test_id("v2r-guide-knowledge-map").click()
                    map=p.get_by_test_id("v2r-g3-map-panel");expect(map).to_be_visible(timeout=15000)
                    map.get_by_role("checkbox",name="CSAPP 湾岸 星系",exact=True).check()
                    with p.expect_response(response_is("POST","/api/v2/guide/scopes"),timeout=20000) as w:
                        map.get_by_test_id("v2r-g3-map-scope").click()
                    scope=ok(w.value)["id"];expect(map.locator("[data-g3-map-scope]")).to_have_attribute("data-g3-map-scope",scope,timeout=15000)
                    assert graphs(d,scope)==[g2];report["exactActualGraphAfterColdRestart"]=True
                    map.locator('select:has(option[value="'+g2["id"]+'"])').select_option(g2["id"])
                    expect(map.get_by_test_id("v2r-global-graph")).to_have_attribute("data-graph-version","2")
                    if a.visual_review_only:
                        graph=map.get_by_test_id("v2r-global-graph")
                        expect(graph.locator("canvas")).to_have_count(0)
                        button(graph,"\u4e09\u7ef4\u5019\u9009\u56fe").click()
                        canvas=graph.locator("[data-g3-map-3d] canvas");expect(canvas).to_be_visible(timeout=18000)
                        canvas.scroll_into_view_if_needed()
                        rows=[]
                        for _ in range(3):
                            rows.append(canvas.evaluate("el=>{const r=el.getBoundingClientRect(),h=el.parentElement.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,hostWidth:h.width,hostHeight:h.height,bufferWidth:el.width,bufferHeight:el.height,dpr:devicePixelRatio,viewportWidth:innerWidth,viewportHeight:innerHeight}}"))
                            p.wait_for_timeout(400)
                        assert all(abs(x['width']-rows[0]['width'])<1 and abs(x['height']-rows[0]['height'])<1 for x in rows),rows
                        assert rows[-1]['x']>=0 and rows[-1]['y']>=0 and rows[-1]['x']+rows[-1]['width']<=rows[-1]['viewportWidth']+1 and rows[-1]['y']+rows[-1]['height']<=rows[-1]['viewportHeight']+1,rows
                        nodes=json.loads(canvas.get_attribute("data-drawn-candidate-node-ids"));edges=json.loads(canvas.get_attribute("data-drawn-candidate-edge-ids"));calls=int(canvas.get_attribute("data-native-draw-calls"))
                        assert set(nodes)=={n['id'] for n in g2['nodes']} and set(edges)=={x['id'] for x in g2['edges']} and calls>0
                        e.shot(p,"actual-stable-3d-candidate-full-viewport")
                        canvas.screenshot(path=str(out/'actual-candidate-3d-canvas.png'))
                        button(graph,"\u8fd4\u56de\u4e8c\u7ef4\u5019\u9009\u56fe").click();expect(graph.locator("canvas")).to_have_count(0)
                        report['visual3D']={'stableBounds':rows,'drawnNodes':nodes,'drawnEdges':edges,'drawCalls':calls,'closed':True,'sameGraph':True}
                    else:
                        report["globalGraph"]=finish_import(p,e,d,f,supplier,map,scope,g1,g2,0,{"status":"not retried; original actual resize instability retained"})
                        report["revocation"]=verify_revocation(d,report["globalGraph"])
                    p.reload(wait_until="networkidle");report["reviewDiagnostics"]={}
                    report["review"]=real_review(p,e,d,f,supplier,report["reviewDiagnostics"])
                except Exception:e.shot(p,"failed-resume");raise
                finally:ctx.close()
                e.segment("g3-resume-390");ctx,p=e.page(browser,url);ctx.add_init_script(TRACE)
                try:
                    p.set_viewport_size({"width":390,"height":844});p.goto(url,wait_until="networkidle");no_flight_module_before_optin(p)
                    assert p.evaluate("document.documentElement.scrollWidth-innerWidth")<=1
                    panel=guide(p);rect=fits(p,panel);fits(p,panel.get_by_role("textbox",name="消息",exact=True));e.shot(p,"actual-final-390-guide")
                    close_guide(p,panel);report["mobile"]={"viewport":rect,"overflow":0}
                except Exception:e.shot(p,"failed-mobile");raise
                finally:ctx.close()
            finally:browser.close()
        same_candidate(frozen,freeze());report["sameProductionHashes"]=True;report["status"]="passed"
    except BaseException as exc:report["failure"]=e.clean(str(exc));raise
    finally:e.save(report);(out/"g2-browser-result.json").rename(out/"g3-resume-browser-result.json")
if __name__=="__main__":main()

