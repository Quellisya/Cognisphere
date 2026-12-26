"""G3 focused real Chrome user experience: floating guide, true model setup,
actual warning, learning home, and separate knowledge/learning navigation.
AI global-map end-to-end is its own actual protocol-bound test."""
import argparse,json,tempfile,re,math
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
from b1_browser import ROOT,spare_port,button,wb,scene,ok
from b2_browser import TRACE,no_flight_module_before_optin
from b3_browser import response_is
from c1_browser import save_mode,guide_api
from c3_browser import structural_tables,delta
from d1_browser_guard import guard
from d1_browser_feedback import dist_fingerprint
from g3_rework_snapshot import freeze,same_candidate
from g3_rework_fixture import historical_server,seed
from g3_rework_provider import provider,MODEL,REPLY
from d2_api_helpers import Maintenance,service_client
from d4_fixture import D4
from g2_browser import Evidence

def core_data(d):
    return {"notes":d.get("/api/v1/notes"),"navigation":d.get("/api/v2/surface/navigation"),"relations":d.get("/api/v2/changes/relations"),
            "contributions":d.get("/api/v1/contributions"),"tasks":d.get("/api/v1/tasks"),"goals":d.get("/api/v1/goals")}
def launcher(p):
    x=p.get_by_test_id("v2r-c6-guide-launcher");expect(x).to_be_visible(timeout=15000);return x
def guide(p):
    launcher(p).click();panel=p.locator('[data-panel-kind="guide"]');expect(panel).to_be_visible(timeout=15000);return panel
def close_guide(p,panel):
    button(panel,"收起向导").click();expect(panel).not_to_be_visible();expect(launcher(p)).to_be_visible()
def tools(panel):
    t=button(panel,"工具与设置");expect(t).to_be_visible()
    if t.get_attribute("aria-expanded")!="true":t.click()
    return t
def screen_bounds(p,element):
    return element.evaluate("(el)=>{const r=el.getBoundingClientRect();return {top:r.top,left:r.left,right:r.right,bottom:r.bottom,width:r.width,height:r.height,iw:innerWidth,ih:innerHeight}}")
def fits(p,el):
    r=screen_bounds(p,el)
    assert r["left"]>=-1 and r["top"]>=-1 and r["right"]<=r["iw"]+1 and r["bottom"]<=r["ih"]+1,r
    return r

def check_home(p,e,f):
    work=wb(p);expect(work).to_have_attribute("data-workbench-section","workbench")
    expect(work.locator("[data-note-id]")).to_have_count(0)
    recent=work.locator("[data-g3-recent-learning]");growth=work.locator("[data-g3-prosperity]");radar=work.locator("[data-g3-review-board]")
    for n in (recent,growth,radar):expect(n).to_have_attribute("data-g3-source","ready",timeout=18000)
    expect(growth).to_contain_text("2 / 5")
    expect(radar.locator('[data-overdue="true"]')).to_have_count(2)
    rows=growth.locator("[data-g3-prosperity-knowledge]");expect(rows).to_have_count(5)
    bykid=lambda name:growth.locator('[data-g3-prosperity-knowledge="'+f["plots"][name]["knowledgeId"]+'"]')
    expect(bykid("cache")).to_contain_text("已核验")
    expect(bykid("matrix")).to_contain_text("逾期")
    expect(bykid("vm")).to_contain_text("待建")
    expect(bykid("io")).to_contain_text("无已记录复习计划")
    # Check precise existing one-of-two independent verification guidance,
    # then a no-task knowledge point. Clicking guidance cannot grant mastery.
    button(bykid("vm"),"查看建设进度").click()
    construction=work.locator("[data-g3-construction]");expect(construction).to_be_visible(timeout=12000)
    expect(construction).to_contain_text("CSAPP 虚拟内存")
    expect(construction).to_contain_text("1/2")
    expect(button(construction,"提交证明 / 继续核验")).to_be_visible()
    e.shot(p,"actual-partial-verification-guidance")
    button(bykid("io"),"查看建设进度").click()
    expect(construction).to_contain_text("CSAPP 输入输出")
    expect(button(construction,"发起核验")).to_be_visible()
    e.shot(p,"actual-no-task-guidance")
    # Core maintenance/archives must not appear as primary home sections.
    for selector in ('[data-testid="v2r-d2-open-home"]','[data-testid="v2r-d2-open-core"]','details[data-d1-planet-lifecycle]'):
        expect(work.locator(selector)).not_to_be_visible()
    e.shot(p,"actual-learning-first-workbench")
    return {"prosperity":growth.inner_text(),"recent":recent.inner_text(),"review":radar.inner_text()}

def check_chat(p,e,d,f,supplier,endpoint):
    x=launcher(p);beforebox=fits(p,x);p.mouse.wheel(0,700);p.wait_for_timeout(150);afterbox=fits(p,x)
    assert math.dist((beforebox["left"],beforebox["top"]),(afterbox["left"],afterbox["top"]))<2,(beforebox,afterbox)
    panel=guide(p);rect=fits(p,panel);assert rect["width"]<rect["iw"]*.7
    expect(panel.get_by_role("textbox",name="消息",exact=True)).to_be_visible()
    t=button(panel,"工具与设置");expect(t).to_have_attribute("aria-expanded","false")
    assert not supplier.calls
    e.shot(p,"actual-floating-guide-chat-first")
    tools(panel);config,actual=save_mode(p,panel,p.url.split("/?")[0].rstrip("/"),d.path,"local",endpoint=endpoint,model=MODEL)
    assert actual["configured"] and not supplier.calls
    with p.expect_response(response_is("POST","/api/v2/guide/test"),timeout=18000) as tested:
        button(config,"测试连接").click()
    assert ok(tested.value)["status"]=="ok" and len(supplier.calls)==1
    with p.expect_response(response_is("POST","/api/v2/guide/test"),timeout=18000) as tested:
        button(config,"测试工具调用").click()
    assert ok(tested.value)["status"]=="supported" and len(supplier.calls)==2
    e.shot(p,"actual-user-configured-native-tool-probe")
    for tid in ("v2r-guide-analysis-hub","v2r-guide-approval-hub","v2r-guide-domain-hub"):
        expect(panel.get_by_test_id(tid)).to_be_visible()
    # One simple ordinary chat, no writes to formal knowledge.
    if t.get_attribute("aria-expanded")=="true":t.click()
    field=panel.get_by_role("textbox",name="消息",exact=True);field.fill("G3 合成学习体验：解释高速缓存的数据局部性。")
    b=core_data(d);n=len(supplier.calls)
    with p.expect_response(response_is("POST","/api/v2/guide/chat"),timeout=20000) as wire:
        button(panel,"发送").click()
    assert ok(wire.value)["reply"] and len(supplier.calls)==n+1
    expect(panel).to_contain_text(REPLY,timeout=15000)
    assert core_data(d)==b
    fits(p,field);e.shot(p,"actual-floating-long-reply-fixed-composer")
    # Draft retained across close/open, behavior intentionally verified.
    draft="G3 未发送草稿，仅本机临时"
    field.fill(draft);close_guide(p,panel);panel=guide(p)
    expect(panel.get_by_role("textbox",name="消息",exact=True)).to_have_value(draft)
    assert len(supplier.calls)==n+1
    close_guide(p,panel);return {"launcherFixed":True,"window":rect,"realLocalCalls":len(supplier.calls),"draftRestored":True,"formalUnchanged":True}

def check_warning(p,e,d,f):
    warn=p.locator('[aria-label="向导警示"][data-suggestion-id="'+f["warning"]["id"]+'"]');expect(warn).to_be_visible(timeout=15000)
    e.shot(p,"actual-floating-real-warning");warn.get_by_role("button").first.click()
    card=p.get_by_test_id("v2r-d2-maintenance").locator('article[data-suggestion-id="'+f["warning"]["id"]+'"]')
    expect(card).to_be_visible(timeout=16000);expect(card).to_have_attribute("data-suggestion-revision",str(f["warning"]["revision"]))
    e.shot(p,"actual-warning-opens-same-suggestion")
    p.keyboard.press("Escape");expect(card).not_to_be_visible()
    return {"id":f["warning"]["id"],"revision":f["warning"]["revision"]}

def verify_construction_action(p,e,d,f,supplier):
    # The user explicitly targets the real partial verification, not simulated
    # status update. Existing provider configured through GUI by chat case.
    work=wb(p);row=work.locator('[data-g3-prosperity-knowledge="'+f["plots"]["vm"]["knowledgeId"]+'"]')
    button(row,"查看建设进度").click()
    construction=work.locator("[data-g3-construction]");expect(construction).to_contain_text("1/2")
    before=core_data(d);count=len(supplier.calls);task=f["partialTask"]["id"]
    button(construction,"提交证明 / 继续核验").click()
    route=p.get_by_test_id("v2r-g3-verification-route");expect(route).to_be_visible(timeout=20000)
    dialog=p.locator("dialog[open]");expect(dialog).to_be_visible(timeout=15000)
    assert len(supplier.calls)==count and d.plot(f["planets"]["cache"],f["notes"]["vm"]["id"])["stage"]==0
    e.shot(p,"actual-open-existing-partially-verified-task")
    taskroute="/api/v1/tasks/"+task+"/verification"
    ask=dialog.get_by_role("button",name=re.compile("^下一题$|^补证核验$"))
    with p.expect_response(response_is("POST",taskroute),timeout=20000) as result:ask.click()
    first=ok(result.value);assert first["current"] and len(supplier.calls)==count+1
    assert d.plot(f["planets"]["cache"],f["notes"]["vm"]["id"])["stage"]==0
    dialog.get_by_label("本题回答").fill("明确验证第二标准，仅真实本机合成协议回答。")
    with p.expect_response(response_is("POST",taskroute),timeout=20000) as result:
        button(dialog,"提交回答").click()
    graded=ok(result.value);assert graded["history"][-1]["passed"] and len(supplier.calls)==count+2
    actual=d.plot(f["planets"]["cache"],f["notes"]["vm"]["id"]);assert actual["stage"]==1 and actual["status"]=="unlocked"
    assert d.plot(f["planets"]["cache"],f["notes"]["io"]["id"])["stage"]==0
    button(dialog,"返回工作区").click()
    expect(dialog).not_to_be_visible()
    # Real event only after observed transition. The animation is a UI
    # acknowledgement of existing verification, not a new mastery action.
    event=work.locator("[data-g3-growth-event]");expect(event).to_be_visible(timeout=18000)
    expect(event).to_contain_text("CSAPP 虚拟内存");event.scroll_into_view_if_needed();e.shot(p,"actual-growth-animation-after-real-criterion")
    after=core_data(d);button(event,"跳过演出").click();expect(event).not_to_be_visible()
    assert core_data(d)==after
    p.reload(wait_until="networkidle");expect(work.locator("[data-g3-growth-event]")).to_have_count(0)
    assert d.plot(f["planets"]["cache"],f["notes"]["vm"]["id"])["stage"]==1
    return {"taskId":task,"actualKnowledge":actual["knowledgeId"],"beforeStage":0,"afterStage":1,"otherUnchanged":True,"syntheticVerifierCalls":2,"skipReadOnly":True,"noReplayByReload":True}

def check_nav(p,e,d,f):
    work=wb(p)
    # Real navigation is a distinct visual desk, not note content.
    work.get_by_role("tab",name="知识库",exact=True).click()
    button(work,"导航与路径").click()
    desk=p.get_by_test_id("v2r-navigation-desk");expect(desk).to_be_visible(timeout=15000)
    expect(desk).to_have_attribute("data-nav-area","knowledge")
    map=desk.get_by_role("img",name="正式知识关系网络");expect(map).to_be_visible(timeout=12000)
    node=map.locator('[data-plot-id="'+f["plots"]["cache"]["id"]+'"]');expect(node).to_be_visible()
    expect(map.locator('[data-relation-id="'+f["formal"]["id"]+'"]')).to_have_count(1)
    expect(map.locator('[data-pending-relation-id="'+f["pending"]["id"]+'"]')).to_have_count(1)
    expect(desk.locator("[data-v2r-reader]")).to_have_count(0)
    e.shot(p,"actual-personal-knowledge-graph")
    button(desk,"学习路线").click();expect(desk).to_have_attribute("data-nav-area","learning")
    route=desk.get_by_role("img",name="真实编号学习路线");expect(route).to_be_visible(timeout=12000)
    actual=route.locator("[data-stage-number]").evaluate_all("els=>els.map(el=>Number(el.dataset.stageNumber))")
    assert actual==[1,2,3],actual
    expect(desk.locator("[data-v2r-reader]")).to_have_count(0)
    e.shot(p,"actual-distinct-numbered-learning-route")
    button(desk,"知识查找").click();expect(desk).to_have_attribute("data-nav-area","knowledge")
    no_flight_module_before_optin(p)
    p.keyboard.press("Escape");expect(desk).not_to_be_visible()
    return {"actualStageNumbers":actual,"knowledgeAndLearningSeparated":True,"no3DDefault":True}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--navigation-only",action="store_true");a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/G3").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False)
    root=Path(tempfile.mkdtemp(prefix="g3-rework-browser-",dir=Path.home()/"AppData/Local/Temp"));e=Evidence(out,root,"G3-Rework-"+uuid4().hex);frozen=freeze()
    (out/"candidate-inputs.json").write_text(json.dumps(frozen,ensure_ascii=False,indent=1),"utf8")
    report={"status":"failed","indexSHA256":a.index_sha256,"scope":"Actual real product browser, isolated synthetic local provider only","retainedSyntheticRoot":str(root)}
    try:
        with guard(out/"thermal.jsonl"),historical_server(root,spare_port(),1) as (url,vol,clock),service_client(url) as c,provider() as (supplier,ep),sync_playwright() as pw:
            path=vol/"workspace";f=seed(c,path,clock);d=D4(c,path);browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
            (out/"fixture-identities.json").write_text(json.dumps(f,ensure_ascii=False,indent=1),"utf8")
            try:
                e.segment("g3-learning-first-desktop");ctx,p=e.page(browser,url);ctx.add_init_script(TRACE)
                try:
                    p.goto(url,wait_until="networkidle");no_flight_module_before_optin(p)
                    if not a.navigation_only:
                        report["home"]=check_home(p,e,f)
                        report["warning"]=check_warning(p,e,d,f)
                        report["floatingGuide"]=check_chat(p,e,d,f,supplier,ep)
                        report["constructionAction"]=verify_construction_action(p,e,d,f,supplier)
                        p.reload(wait_until="networkidle")
                    report["navigation"]=check_nav(p,e,d,f)
                except Exception:e.shot(p,"failed-desktop");raise
                finally:ctx.close()
                e.segment("g3-learning-first-390");ctx,p=e.page(browser,url);ctx.add_init_script(TRACE)
                try:
                    p.set_viewport_size({"width":390,"height":844});p.goto(url,wait_until="networkidle");no_flight_module_before_optin(p)
                    assert p.evaluate("document.documentElement.scrollWidth-innerWidth")<=1
                    panel=guide(p);rect=fits(p,panel);field=panel.get_by_role("textbox",name="消息",exact=True);fits(p,field);field.fill("窄屏未发送草稿")
                    e.shot(p,"actual-390-floating-guide")
                    close_guide(p,panel);report["mobile"]={"viewport":rect,"overflow":0}
                except Exception:e.shot(p,"failed-mobile");raise
                finally:ctx.close()
            finally:browser.close()
        assert not e.external and not e.errors
        same_candidate(frozen,freeze());report["sameProductionHashes"]=True;report["status"]="passed"
    except BaseException as exc:report["failure"]=e.clean(str(exc));raise
    finally:e.save(report);(out/"g2-browser-result.json").rename(out/"g3-rework-browser-result.json")
if __name__=="__main__":main()





