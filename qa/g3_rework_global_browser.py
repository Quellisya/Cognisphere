"""Independent actual UI-generated candidate graph, explicit import and review.
Synthetic loopback only: neither original Codex fixture nor user provider is called."""
import argparse,json,tempfile
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
from b1_browser import ROOT,spare_port,button,wb,ok
from b2_browser import TRACE,no_flight_module_before_optin
from b3_browser import response_is
from g3_rework_browser import guide,close_guide,tools,check_chat,core_data,check_nav,check_home,check_warning,verify_construction_action,fits
from g3_rework_provider import provider
from g3_rework_fixture import historical_server,seed
from g3_rework_snapshot import freeze,same_candidate
from d1_browser_feedback import dist_fingerprint
from d1_browser_guard import guard
from g2_browser import Evidence
from d2_api_helpers import service_client
from d2_fixture import ok as http_ok
from d4_fixture import D4
from c4_browser import c4_review

M="/api/v2/knowledge-map"
D="/api/v2/domain"
K="G3 cache hierarchy"
KINDS={"包含","先修","应用","类比","对比","相关"}

def graphs(d,scope):
    return http_ok(d.c.post(M+"/graphs",params={**d.q,"scopeId":scope}))

def expand(p,map,pv,supplier,d,scope,version,e):
    before=core_data(d);calls=len(supplier.calls)
    with p.expect_response(response_is("POST",M+"/preview"),timeout=20000) as w:
        map.get_by_test_id("v2r-g3-map-expand-preview").click()
    pre=ok(w.value);assert pre["version"]==version and pre["maxCalls"]==2 and len(supplier.calls)==calls
    expect(map.get_by_test_id("v2r-g3-map-preview")).to_be_visible()
    assert core_data(d)==before and pre["branches"][0]["fragments"]==[]
    e.shot(p,"actual-expansion-preview-v"+str(version))
    with p.expect_response(response_is("POST","/api/v2/analysis/start"),timeout=20000) as w:
        map.get_by_test_id("v2r-g3-map-start").click()
    task=ok(w.value);assert task["scopeId"]==scope
    expect(map.get_by_test_id("v2r-g3-map-merge")).to_be_enabled(timeout=30000)
    assert len(supplier.calls)==calls+2 and supplier.calls[-2]["tools"]==["analyze_candidates"]
    assert supplier.calls[-1]["tools"]==[]
    assert core_data(d)==before
    with p.expect_response(response_is("POST",M+"/merge"),timeout=20000) as w:
        map.get_by_test_id("v2r-g3-map-merge").click()
    g=ok(w.value);assert g["id"]==pre["graphId"] and g["version"]==version+1
    expect(map.locator("[data-g3-map-id]")).to_have_attribute("data-g3-map-id",g["id"],timeout=15000)
    assert graphs(d,scope)==[g] and core_data(d)==before
    return g

def choose(map,g,title,action):
    graph=map.get_by_test_id("v2r-global-graph")
    n=next(x for x in g["nodes"] if x["title"]==title)
    graph.locator('[data-candidate-node-id="'+n["id"]+'"]').click()
    button(graph,action).click()
    return n["id"]

def real_review(p,e,d,f,supplier,diagnostics=None):
    # The actual workspace profile was previously configured via Guide; poison
    # only this isolated browser legacy storage to prove it never supplies model.
    before=len(supplier.calls)
    p.evaluate("localStorage.setItem('ai-model','forbidden-legacy-qa');localStorage.setItem('ai-address','http://127.0.0.1:1/v1')")
    settings=[]
    p.on("response",lambda r: settings.append({k:r.json().get(k) for k in ('mode','configured','model','endpoint','revision')}) if r.request.method=='GET' and '/api/v2/guide/settings?' in r.url and r.status==200 else None)
    work=wb(p);work.locator('[data-g3-review-board]').get_by_role('button').click()
    unit=f['oldDue'][0]
    article=p.locator('article:has(textarea)').filter(has_text=unit['standard']).filter(has_text=unit['scope']+' \u00b7 '+unit['dimension'])
    expect(article).to_have_count(1,timeout=15000)
    field=article.locator("textarea")
    expect(field).to_be_visible(timeout=15000)
    field.click();field.press_sequentially("synthetic protocol review, independent QA answer",delay=15)
    ctl=article.get_by_role('button',name="\u786e\u8ba4\u590d\u4e60\u8bc4\u5206",exact=True);ctl.scroll_into_view_if_needed();p.wait_for_timeout(1000)
    if diagnostics is not None:
        diagnostics['settings']=settings
        diagnostics['apiProfile']={k:d.get('/api/v2/guide/settings').get(k) for k in ('mode','configured','model','endpoint','revision')}
        diagnostics['dom']={'text':article.inner_text(),'textarea':field.input_value(),'disabled':ctl.is_disabled(),'buttons':article.get_by_role('button').evaluate_all('els=>els.map(b=>({text:b.textContent,disabled:b.disabled}))'),'statuses':article.get_by_role('status').all_inner_texts()}
        e.shot(p,'actual-review-complete-dom')
    expect(field).to_have_value("synthetic protocol review, independent QA answer")
    expect(ctl).to_be_enabled(timeout=12000)
    paths={"/api/v1/echoes/"+unit["id"]}
    with p.expect_response(lambda r:r.request.method=='POST' and __import__('urllib.parse',fromlist=['urlsplit']).urlsplit(r.url).path in paths,timeout=20000) as result:ctl.click()
    event=ok(result.value)['event'];assert event['result']=="\u72ec\u7acb\u6b63\u786e" and len(supplier.calls)==before+1
    assert result.value.request.post_data_json['model']=='G3-rework-synthetic-local'
    assert result.value.request.post_data_json['endpoint']==supplier_endpoint(supplier)
    e.shot(p,'actual-scoped-local-review-receipt')
    p.keyboard.press('Escape');expect(field).not_to_be_visible(timeout=12000)
    return {"event":event,"actualRequestScoped":True,"providerCalls":1,"legacyStorageIgnored":True}

def supplier_endpoint(s):return 'http://127.0.0.1:'+str(s.server_port)+'/v1'

def global_graph(p,e,d,f,supplier,ep):
    panel=guide(p);tools(panel);panel.get_by_test_id("v2r-guide-knowledge-map").click()
    map=p.get_by_test_id("v2r-g3-map-panel");expect(map).to_be_visible(timeout=15000)
    map.get_by_role("checkbox",name="CSAPP 湾岸 星系",exact=True).check()
    with p.expect_response(response_is("POST","/api/v2/guide/scopes"),timeout=20000) as w:
        map.get_by_test_id("v2r-g3-map-scope").click()
    scope=ok(w.value)["id"];expect(map.locator("[data-g3-map-scope]")).to_have_attribute("data-g3-map-scope",scope,timeout=15000)
    map.get_by_label("学习目标",exact=True).fill("CSAPP cache exploration independent synthetic")
    assert graphs(d,scope)==[]
    g1=expand(p,map,None,supplier,d,scope,0,e)
    assert len(g1["nodes"])==6 and len(g1["edges"])==6 and {x["kind"] for x in g1["edges"]}==KINDS
    assert all(x["modelSuggested"] and x["uncertainty"]=="unverified" for x in g1["nodes"]+g1["edges"])
    gview=map.get_by_test_id("v2r-global-graph")
    expect(gview.locator("[data-candidate-edge-id]")).to_have_count(6)
    expect(gview.locator("[data-relation-id]")).to_have_count(0)
    gview.get_by_role("img").scroll_into_view_if_needed();e.shot(p,"actual-six-type-candidate-graph")
    focus=choose(map,g1,K,"设为拓展焦点")
    g2=expand(p,map,None,supplier,d,scope,1,e)
    assert g2["id"]==g1["id"] and len(g2["nodes"])==7 and len(g2["edges"])==7 and g2["history"][-1]["focus"]==[focus]
    new_by_id={x["id"]:x for x in g2["nodes"]+g2["edges"]}
    assert all(new_by_id[x["id"]]==x for x in g1["nodes"]+g1["edges"])
    expect(gview.locator("[data-g3-map-3d]")).to_have_count(0)
    button(gview,"三维候选图").click();expect(gview.locator("[data-g3-map-3d] canvas")).to_be_visible(timeout=18000)
    gview.locator("[data-g3-map-3d] canvas").scroll_into_view_if_needed();e.shot(p,"actual-opt-in-candidate-3d")
    canvas=gview.locator("[data-g3-map-3d] canvas")
    actual_draws=canvas.get_attribute("data-native-draw-calls")
    node_draws=canvas.get_attribute("data-drawn-candidate-node-ids")
    edge_draws=canvas.get_attribute("data-drawn-candidate-edge-ids")
    assert actual_draws and int(actual_draws)>0 and set(json.loads(node_draws))=={n["id"] for n in g2["nodes"]} and set(json.loads(edge_draws))=={x["id"] for x in g2["edges"]},(actual_draws,node_draws,edge_draws)
    button(gview,"\u8fd4\u56de\u4e8c\u7ef4\u5019\u9009\u56fe").click();expect(gview.locator("canvas")).to_have_count(0)
    return finish_import(p,e,d,f,supplier,map,scope,g1,g2,4,{"calls":actual_draws,"nodes":node_draws,"edges":edge_draws})

def finish_import(p,e,d,f,supplier,map,scope,g1,g2,prior_calls,draw_receipt):
    before=core_data(d);beforeplots=d.plots(f["planets"]["cache"]);calls=len(supplier.calls)
    button(map,"\u5728\u5bfc\u822a\u4e2d\u67e5\u770b\u5168\u5c40\u56fe").click()
    desk=p.get_by_test_id("v2r-navigation-desk");expect(desk).to_be_visible(timeout=15000)
    shared=desk.get_by_test_id("v2r-global-graph");expect(shared).to_have_attribute("data-graph-id",g2["id"],timeout=15000)
    expect(shared).to_have_attribute("data-graph-version","2")
    expect(shared.locator("[data-relation-id]")).to_have_count(0)
    shared.get_by_role("img").scroll_into_view_if_needed();e.shot(p,"actual-navigation-shared-candidate-graph-v2")
    selected=choose(desk,g2,"G3 cache-line mapping","\u9009\u5165\u5bfc\u5165\u9884\u89c8")
    rejected=choose(desk,g2,"G3 reuse distance","\u9009\u5165\u5bfc\u5165\u9884\u89c8")
    choose(desk,g2,"G3 reuse distance","\u53d6\u6d88\u5bfc\u5165\u9009\u62e9")
    button(desk,"\u9884\u89c8\u5bfc\u5165\u6240\u9009\u77e5\u8bc6\uff081\uff09").click()
    expect(map).to_be_visible(timeout=15000)
    # Cross-entry deliberately requires revalidation of the same parent scope;
    # actual target scope id is prefilled by the navigation handoff.
    if not map.locator("[data-g3-map-scope]").is_visible():
        expect(map.get_by_role("textbox",name="\u5df2\u6709\u7236\u4efb\u52a1 ID",exact=True)).to_have_value(scope)
        map.get_by_test_id("v2r-g3-map-scope").click()
        expect(map.locator("[data-g3-map-scope]")).to_have_attribute("data-g3-map-scope",scope,timeout=15000)
    map.locator('select:has(option[value="'+f["planets"]["cache"]+'"])').select_option(f["planets"]["cache"])
    button(map,"明确授权本父任务生成收录预览").click()
    expect(map.get_by_test_id("v2r-g3-map-import-preview")).to_be_enabled(timeout=12000)
    with p.expect_response(response_is("POST",M+"/import-preview"),timeout=15000) as w:
        map.get_by_test_id("v2r-g3-map-import-preview").click()
    pre=ok(w.value);assert selected in pre["selected"] and rejected not in pre["selected"]
    assert core_data(d)==before and len(supplier.calls)==calls
    c4=c4_review(p,pre);c4.scroll_into_view_if_needed();e.shot(p,"actual-c4-selected-only-import-preview")
    with p.expect_response(response_is("POST",D+"/"+pre["proposalId"]+"/confirm"),timeout=20000) as w:
        c4.locator("[data-c4-confirm]").click()
    receipt=ok(w.value);assert receipt
    postplots=d.plots(f["planets"]["cache"]);added=[r for r in postplots if r["id"] not in {o["id"] for o in beforeplots}]
    assert len(added)==1 and added[0]["status"]=="pending" and added[0]["stage"]==0
    after=core_data(d)
    for key in ("relations","contributions","tasks","goals"):assert after[key]==before[key],key
    assert len(supplier.calls)==calls and graphs(d,scope)==[g2]
    e.shot(p,"actual-import-receipt-pending-only")
    # Candidate data remains in separate durable graph, no formal graph edge.
    return {"scopeId":scope,"first":g1,"second":g2,"selected":selected,"unselected":rejected,"actualImported":added[0],"receipt":receipt,"noFormalEdgesOrRewards":True,"providerExpansionCalls":prior_calls,"real3DDraws":draw_receipt}

def verify_revocation(d,g):
    before=core_data(d);sid=g['scopeId'];graph=g['second']
    revoked=d.post('/api/v2/guide/scopes/'+sid+'/cancel')
    assert revoked['active'] is False
    denied=d.c.post(M+'/graphs',params={**d.q,'scopeId':sid})
    assert denied.status_code in (403,409),denied.status_code
    denied_import=d.raw(M+'/import-preview',scopeId=sid,graphId=graph['id'],version=graph['version'],selected=[g['unselected']],planetId=g['actualImported']['planetId'])
    assert denied_import.status_code in (403,409),denied_import.status_code
    fresh=d.post('/api/v2/guide/scopes',label='independent restartable same-scope graph',galaxyIds=graph['galaxyIds'],noteIds=[],maxCalls=4,maxInputChars=50000)
    assert graphs(d,fresh['id'])==[graph] and core_data(d)==before
    return {'oldReadRejected':denied.status_code,'oldImportRejected':denied_import.status_code,'freshScopeId':fresh['id'],'sameDurableGraph':True,'zeroBusinessWrite':True}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--global-only",action="store_true");a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/G3").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False)
    root=Path(tempfile.mkdtemp(prefix="g3-rework-global-",dir=Path.home()/"AppData/Local/Temp"));e=Evidence(out,root,"G3-Global-"+uuid4().hex);frozen=freeze()
    (out/"candidate-inputs.json").write_text(json.dumps(frozen,ensure_ascii=False,indent=1),"utf8")
    report={"status":"failed","indexSHA256":a.index_sha256,"retainedSyntheticRoot":str(root),"scope":"Actual independent synthetic browser graph"}
    try:
        with guard(out/"thermal.jsonl"),historical_server(root,spare_port(),1) as (url,vol,clock),service_client(url) as c,provider() as (supplier,ep),sync_playwright() as pw:
            path=vol/"workspace";f=seed(c,path,clock);d=D4(c,path);browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
            (out/"fixture-identities.json").write_text(json.dumps(f,ensure_ascii=False,indent=1),"utf8")
            try:
                e.segment("g3-global-actual");ctx,p=e.page(browser,url);ctx.add_init_script(TRACE)
                try:
                    p.goto(url,wait_until="networkidle");no_flight_module_before_optin(p)
                    if not a.global_only:
                        report["home"]=check_home(p,e,f)
                        report["warning"]=check_warning(p,e,d,f)
                    report["profile"]=check_chat(p,e,d,f,supplier,ep)
                    if not a.global_only:
                        report["construction"]=verify_construction_action(p,e,d,f,supplier)
                        report["navigation"]=check_nav(p,e,d,f)
                        p.reload(wait_until="networkidle")
                        report["review"]=real_review(p,e,d,f,supplier)
                    report["globalGraph"]=global_graph(p,e,d,f,supplier,ep)
                    report["revocation"]=verify_revocation(d,report["globalGraph"])
                    if a.global_only:
                        p.reload(wait_until="networkidle")
                        report['reviewDiagnostics']={}
                        report['review']=real_review(p,e,d,f,supplier,report['reviewDiagnostics'])
                except Exception:e.shot(p,"failed-global");raise
                finally:ctx.close()
                e.segment("g3-global-390");ctx,p=e.page(browser,url);ctx.add_init_script(TRACE)
                try:
                    p.set_viewport_size({"width":390,"height":844});p.goto(url,wait_until="networkidle");no_flight_module_before_optin(p)
                    assert p.evaluate("document.documentElement.scrollWidth-innerWidth")<=1
                    panel=guide(p);rect=fits(p,panel);fits(p,panel.get_by_role("textbox",name="\u6d88\u606f",exact=True));e.shot(p,"actual-final-390-guide")
                    close_guide(p,panel);report["mobile"]={"viewport":rect,"overflow":0}
                except Exception:e.shot(p,"failed-global-mobile");raise
                finally:ctx.close()
            finally:browser.close()
        assert not e.external and not e.errors
        same_candidate(frozen,freeze());report["sameProductionHashes"]=True;report["status"]="passed"
    except BaseException as exc:report["failure"]=e.clean(str(exc));raise
    finally:e.save(report);(out/"g2-browser-result.json").rename(out/"g3-global-browser-result.json")
if __name__=="__main__":main()

