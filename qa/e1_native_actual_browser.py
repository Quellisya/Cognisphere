"""Real E1 outcome/plan and S10 native browser acceptance for owned isolated fixture.
Reuse the passed real E1 API fixture after cold restart; never use user server.
"""
import argparse,json
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
from b1_browser import ROOT,spare_port,wb,button,ok
from b2_browser import TRACE,no_flight_module_before_optin
from b3_browser import response_is
from c1_browser import save_mode
from c2_browser import access_panel,create_task_ui
from c4_browser import c4_review,select_row
from d4_fixture import D4
from d2_api_helpers import service_client
from d1_browser_guard import guard
from d1_browser_feedback import dist_fingerprint
from e1_actual_api import G,P,protected
from g3_rework_fixture import historical_server
from g3_rework_snapshot import freeze,same_candidate
from g3_rework_browser import guide,tools,close_guide,fits
from g2_browser import Evidence
from s10_protocol_fixture import provider,Exchange

AG="/api/v2/agent";D="/api/v2/domain";M="/api/v2/knowledge-map";A="/api/v2/analysis"

def e1_ui(p,e,d,f):
    before=protected(d);gs=d.get(G)["goals"];a=next(g for g in gs if g["scope"]=="E1 shared cache exam")
    c=next(g for g in gs if g["scope"]=="E1 parked VM")
    plan=d.get(P);lock=next(t for t in plan["tasks"] if t["title"]=="locked independent proof")
    shared=next(t for t in plan["tasks"] if t.get("kind")=="review" and t["knowledgeId"]==f["actualPlots"]["A"]["knowledgeId"] and t.get("shared"))
    work=wb(p);button(work.locator("[data-g3-recent-learning]"),"计划与回响").click()
    planner=p.get_by_test_id("v2r-e1-planner");expect(planner).to_be_visible(timeout=15000)
    nav=planner.get_by_role("navigation",name="学习计划视图")
    for name in ("任务看板","日历"):
        button(nav,name).click();row=planner.locator('[data-e1-task-id="'+lock["id"]+'"]')
        expect(row).to_have_attribute("data-e1-task-locked","true",timeout=15000)
        expect(row).to_contain_text(lock["day"])
        expect(planner.locator('[data-e1-task-id="'+shared["id"]+'"]')).to_be_visible()
        e.shot(p,"actual-e1-"+("board" if name=="任务看板" else "calendar"))
    button(nav,"成果目标").click();goals=planner.get_by_test_id("v2r-e1-goals");expect(goals).to_be_visible(timeout=15000)
    card=goals.locator('[data-e1-goal-id="'+a["id"]+'"]');expect(card.locator("[data-e1-metrics]")).to_contain_text("78/100")
    expect(goals.locator('[data-e1-goal-id="'+c["id"]+'"]')).to_contain_text("暂停")
    e.shot(p,"actual-e1-mock-formal-independent-metrics")
    # Real goal lifecycle preview+discard no write, actual same IDs.
    button(card,"暂停目标").click()
    diff=goals.get_by_test_id("v2r-e1-goal-diff");expect(diff).to_be_visible()
    button(diff,"取消预览").click();expect(diff).not_to_be_visible()
    assert d.get(G)["goals"]==gs
    button(card,"查看成果路线").click();desk=p.get_by_test_id("v2r-navigation-desk");expect(desk).to_be_visible(timeout=15000)
    expect(desk).to_have_attribute("data-nav-area","learning")
    route=desk.get_by_role("img",name="真实编号学习路线")
    expect(route).to_be_visible(timeout=15000)
    assert route.locator("[data-stage-number]").evaluate_all("els=>els.map(el=>Number(el.dataset.stageNumber))")==[1,2]
    button(desk,"查看阶段 1").click()
    act=desk.get_by_role("button",name="查看学习成果与核验 · "+f["actualPlots"]["A"]["name"],exact=True)
    expect(act).to_be_visible();act.click()
    assessment=p.get_by_test_id("v2r-e1-assessment-route");expect(assessment).to_be_visible(timeout=15000)
    expect(assessment).to_contain_text(f["actualPlots"]["A"]["name"])
    e.shot(p,"actual-e1-evidence-first-route")
    button(assessment,"返回原入口").click();expect(desk).to_be_visible()
    expect(desk).to_have_attribute("data-nav-area","learning");no_flight_module_before_optin(p)
    assert protected(d)==before
    p.reload(wait_until="networkidle")
    return {"actualGoalId":a["id"],"sameTaskBoardCalendar":lock["id"],"sharedTaskId":shared["id"],"actualStageNumbers":[1,2],"formalUnchanged":True,"cancelNoWrite":True}

def open_grants(panel):
    tools(panel);ctrl=panel.get_by_test_id("v2r-s10-agent-grants")
    if not ctrl.is_visible():panel.locator("summary").filter(has_text="会话与任务预算授权").click()
    expect(ctrl).to_be_visible();return ctrl

def authorize(p,panel,purpose,calls):
    ctrl=open_grants(panel)
    sel=ctrl.locator("select:has(option[value='task'])")
    sel.select_option(purpose)
    ctrl.get_by_label("最多调用",exact=True).fill(str(calls))
    ctrl.get_by_label("总输入字符",exact=True).fill("400000")
    ctrl.get_by_label("总输出 Token",exact=True).fill(str(calls*4000))
    with p.expect_response(response_is("POST",AG+"/grants")) as r:
        ctrl.get_by_test_id("v2r-s10-grant-create").click()
    grant=ok(r.value);assert grant["remaining"]["calls"]==calls
    expect(ctrl.locator("[data-s10-grant-id]")).to_have_attribute("data-s10-grant-id",grant["id"])
    return ctrl,grant

def guided_send(p,panel,query,path):
    field=panel.get_by_role("textbox",name="消息",exact=True);field.fill(query)
    with p.expect_response(response_is("POST",path),timeout=22000) as r:
        button(panel,"发送").click()
    return ok(r.value)

def get_grant(d,grant):return d.post(AG+"/grants/"+grant["id"]+"/query")

def native_ui(p,e,d,f,trace,endpoint,galaxy,tools_only=False,expansion_only=False):
    panel=guide(p);tools(panel)
    config,_=save_mode(p,panel,p.url.split("/?")[0].rstrip("/"),d.path,"local",endpoint=endpoint,model=trace.expected_model)
    trace.append(Exchange("user",tool="cognisphere_connection_probe",args={"challenge":"cognisphere-c1-probe"}))
    with p.expect_response(response_is("POST","/api/v2/guide/test"),timeout=20000) as r:button(config,"测试工具调用").click()
    assert ok(r.value)["status"]=="supported"
    before=protected(d);latest=None
    if not tools_only:
        ctrl,g=authorize(p,panel,"conversation",2)
        trace.append(Exchange("user",reply="S10 synthetic ordinary one"),Exchange("user",reply="S10 synthetic ordinary two"))
        before=protected(d);n=len(trace.calls)
        for i,query in enumerate(("Say a synthetic greeting one","Say a synthetic greeting two")):
            response=guided_send(p,panel,query,"/api/v2/guide/chat");assert response["reply"].startswith("S10 synthetic ordinary")
        latest=get_grant(d,g);assert latest["remaining"]["calls"]==0 and len(trace.calls)==n+2
        assert protected(d)==before
        e.shot(p,"actual-single-conversation-grant-two-messages")
    # Explicit task scope, permitted C4 preview and new task grant, no ordinary
    # grant silently widened. Actual UI scope/permit controls.
    tools(panel);access=access_panel(panel)
    scope=create_task_ui(p,access,p.url.split("/?")[0].rstrip("/"),d.path,"S10 actual synthetic scope",[galaxy],30,400000)
    access.get_by_text("建星与建域提案权限",exact=True).click()
    with p.expect_response(response_is("POST","/api/v2/changes/scope-grant")) as r:button(access,"授权本任务生成建域提案").click()
    assert "domain" in ok(r.value)["actions"]
    ctrl,g=authorize(p,panel,"task",8)
    pre=committed=None;plots=[]
    if not expansion_only:
        # Full scoped native draft, 6 nodes, C4-supported candidate relation kinds.
        topics=[("conv","CNN convolution"),("kernel","CNN kernel and channels"),("stride","CNN stride and padding"),("pool","CNN pooling"),("rf","CNN receptive field"),("train","CNN training and inference")]
        nodes=[{"id":i,"name":name,"definition":"Synthetic explain "+name,"dependsOn":[]} for i,name in topics]
        rel=[{"id":"r1","source":"kernel","target":"conv","kind":"依赖"},{"id":"r2","source":"conv","target":"rf","kind":"应用"},{"id":"r3","source":"stride","target":"pool","kind":"对比"}]
        native={"kind":"draft-domain","domain":{"mode":"domain","galaxyId":galaxy["id"],"galaxyName":galaxy["name"],"planetName":"CNN synthetic fixture","definition":"Convolutional neural networks","scope":"Six actual proposed concepts, external learning evidence required","route":"1 kernel 2 convolution 3 stride 4 pooling 5 receptive field 6 training","knowledge":nodes,"relations":rel}}
        trace.append(Exchange("user",tool="choose_agent_action",args=native,require_contains=("CNN",)))
        result=guided_send(p,panel,"帮我创建 CNN 学习领域","/api/v2/agent/actions/preview")
        pre=result["domainProposal"];assert result["toolReceipt"]["writesPerformed"]==0 and len(pre["draft"]["knowledge"])==6 and len(pre["draft"]["relations"])==3
        assert protected(d)==before
        card=c4_review(p,pre);e.shot(p,"actual-CNN-full-native-draft")
        train=next(x for x in pre["items"] if x["id"]=="train")
        if train["id"] in pre["selected"]:pre=select_row(p,pre,train)
        assert train["id"] not in pre["selected"]
        card=c4_review(p,pre)
        with p.expect_response(response_is("POST",D+"/"+pre["proposalId"]+"/confirm"),timeout=20000) as r:card.locator("[data-c4-confirm]").click()
        committed=ok(r.value);plots=d.plots(committed["focusId"])
        assert plots and all(x["stage"]==0 and x["status"]=="pending" for x in plots) and not any(x["name"]=="CNN training and inference" for x in plots)
        assert d.get("/api/v2/changes/relations")==before["relations"]
        e.shot(p,"actual-CNN-selected-only-pending")
        # Return to same Guide task grant; use actual expansion preview and C5 merge.
        button(p.locator('[data-panel-kind="domain"]'),"返回向导").click()
        panel=p.locator('[data-panel-kind="guide"]');expect(panel).to_be_visible(timeout=12000)
    kinds=["包含","先修","应用","类比","对比","相关"]
    names=["CSAPP cache candidate "+str(i) for i in range(1,7)];basis=dict(source="Synthetic protocol only",reason="candidate exploration",uncertainty="unverified")
    expansion=dict(nodes=[dict(title=x,**basis) for x in names],edges=[dict(sourceTitle=names[i],targetTitle=names[(i+1)%6],kind=k,**basis) for i,k in enumerate(kinds)])
    trace.append(Exchange("user",tool="choose_agent_action",args={"kind":"expand-knowledge","expansion":{"goal":"CSAPP unknown cache exploration","version":0,"focus":[]}},require_contains=("CSAPP",)),
                 Exchange("user",tool="analyze_candidates",args=expansion),
                 Exchange("tool",reply="S10 synthetic candidate receipt",require_tool_result=True))
    response=guided_send(p,panel,"请帮助我拓展 CSAPP 缓存知识图",AG+"/actions/preview")
    assert response["kind"]=="knowledge-expansion-preview" and response["toolReceipt"]["writesPerformed"]==0
    mapping=p.get_by_test_id("v2r-g3-map-panel");expect(mapping).to_be_visible(timeout=18000)
    try:expect(mapping.get_by_test_id("v2r-g3-map-preview")).to_be_visible(timeout=20000)
    except Exception:
        (e.top/"actual-map-rendered-dom.txt").write_text(mapping.inner_text(),encoding="utf-8")
        (e.top/"actual-agent-action-response.json").write_text(json.dumps(response,ensure_ascii=False,indent=2),encoding="utf-8")
        raise
    mapping.get_by_test_id("v2r-g3-map-start").click()
    expect(mapping.get_by_test_id("v2r-g3-map-merge")).to_be_enabled(timeout=25000)
    with p.expect_response(response_is("POST",M+"/merge"),timeout=20000) as r:mapping.get_by_test_id("v2r-g3-map-merge").click()
    graph=ok(r.value);assert len(graph["nodes"])==len(graph["edges"])==6 and {x["kind"] for x in graph["edges"]}==set(kinds)
    assert d.get("/api/v2/changes/relations")==before["relations"]
    expect(mapping.get_by_test_id("v2r-global-graph")).to_have_attribute("data-graph-id",graph["id"])
    e.shot(p,"actual-CSAPP-real-six-edge-candidate-graph")
    return {"conversationGrant":latest,"taskGrant":get_grant(d,g),"CNNProposal":pre,"CNNReceipt":committed,"CNNPendingPlots":plots,"actualCSAPPGraph":graph,"paidExternalCalls":0,"supplierCalls":trace.calls}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--prior",type=Path,required=True);ap.add_argument("--tools-only",action="store_true");ap.add_argument("--expansion-only",action="store_true");a=ap.parse_args()
    out=a.output.resolve();prior=a.prior.resolve();base=(ROOT/"docs/v2r/evidence/E1").resolve()
    assert out.is_relative_to(base) and prior.is_relative_to(base) and dist_fingerprint()==a.index_sha256
    raw=json.loads((prior/"e1-api-result.json").read_text("utf8"));assert raw["status"]=="passed"
    root=Path(raw["retainedSyntheticRoot"]).resolve();assert root.name.startswith("e1-independent-") and root.parent==(Path.home()/"AppData/Local/Temp").resolve()
    f=json.loads((prior/"fixture-identities.json").read_text("utf8"));out.mkdir(parents=True,exist_ok=False)
    e=Evidence(out,root,"E1-native-"+uuid4().hex);candidate=freeze();report={"status":"failed","indexSHA256":a.index_sha256,"retainedSyntheticRoot":str(root),"prior":str(prior)}
    try:
        with guard(out/"thermal.jsonl"),historical_server(root,spare_port(),max(int(p.stem.split("-")[-1]) for p in root.glob("server-*.log"))+1) as (url,vol,clock),service_client(url) as c,provider() as (trace,endpoint),sync_playwright() as pw:
            d=D4(c,vol/"workspace");bodies=d.get("/api/session")["bodies"];planet=next(b for b in bodies if b["id"]==f["planetIds"]["A"]);galaxy=next(b for b in bodies if b["id"]==planet["parent"])
            browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
            try:
                e.segment("e1-native-actual");ctx,p=e.page(browser,url);ctx.add_init_script(TRACE)
                try:
                    p.goto(url,wait_until="networkidle");no_flight_module_before_optin(p)
                    if not (a.tools_only or a.expansion_only):report["E1"]=e1_ui(p,e,d,f)
                    report["S10"]=native_ui(p,e,d,f,trace,endpoint,galaxy,a.tools_only or a.expansion_only,a.expansion_only)
                except Exception:e.shot(p,"failed-e1-native");report["fixtureProtocolErrors"]=trace.errors;report["actualFixtureCalls"]=trace.calls;raise
                finally:ctx.close()
                e.segment("e1-native-390");ctx,p=e.page(browser,url)
                try:
                    p.set_viewport_size({"width":390,"height":844});p.goto(url,wait_until="networkidle");assert p.evaluate("document.documentElement.scrollWidth-innerWidth")<=1
                    panel=guide(p);rect=fits(p,panel);close_guide(p,panel);report["390"]=rect
                finally:ctx.close()
            finally:browser.close()
        same_candidate(candidate,freeze());report["sameProductionHashes"]=True;assert not e.external and not e.errors;report["status"]="passed"
    except BaseException as exc:report["failure"]=e.clean(str(exc));raise
    finally:e.save(report);(out/"g2-browser-result.json").rename(out/"e1-native-browser-result.json")
if __name__=="__main__":main()


