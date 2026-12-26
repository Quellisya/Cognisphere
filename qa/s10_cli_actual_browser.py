"""Real product browser with exact frozen integrated CLI candidate.
Default discovery is read-only; explicit synthetic peer only for trusted route.
"""
import argparse,json,re
from pathlib import Path
from uuid import uuid4
from time import monotonic,sleep
from playwright.sync_api import sync_playwright,expect
from b1_browser import ROOT,spare_port,server,button
from d2_api_helpers import service_client
from d4_fixture import D4
from d1_browser_guard import guard
from d1_browser_feedback import dist_fingerprint
from g3_rework_browser import guide,tools,close_guide,fits
from b2_browser import no_flight_module_before_optin
from g2_browser import Evidence
from e1_actual_api import protected
from s10_cli_actual_api import CLI,MODEL,case,EXPANSION,freeze,same_candidate,fixture_server,authorize,start_args,grant_query

def panel(p):
    g=guide(p);tools(g)
    section=g.get_by_test_id("v2r-s10-external-agent");expect(section).to_be_visible(timeout=15000)
    return g,section

def read_only(p,e):
    g,x=panel(p);field=g.get_by_role("textbox",name="消息",exact=True)
    expect(field).to_have_count(1)
    selector=x.get_by_label("工作执行器");expect(selector).to_have_value("builtin")
    selector.select_option("codex");button(x,"检测本机 CLI").click()
    expect(x.get_by_test_id("v2r-s10-cli-readiness")).to_contain_text("未配置可信隔离",timeout=25000)
    select=x.get_by_role("button",name="选择可信安装")
    if select.is_visible():select.click();expect(x.get_by_role("button",name="已选择可信安装")).to_be_visible()
    assert x.get_by_role("button",name="确认独立 CLI 任务授权").count()==0
    selector.select_option("builtin");expect(selector).to_have_value("builtin");expect(field).to_have_count(1)
    no_flight_module_before_optin(p);assert p.evaluate("document.documentElement.scrollWidth-innerWidth")<=1
    e.shot(p,"CLI-disabled-and-fallback")
    return {"default":"builtin","actualDisabled":True,"oneComposer":True,"width":p.viewport_size["width"]}

def execute(p,d,e,f,root,graph1):
    g,x=panel(p);expect(g.get_by_role("textbox",name="消息",exact=True)).to_have_count(1)
    x.get_by_label("工作执行器").select_option("codex")
    button(x,"检测本机 CLI").click()
    expect(x.get_by_label("CLI 模型")).to_be_visible(timeout=25000)
    select=x.get_by_role("button",name="选择可信安装");expect(select).to_be_visible();select.click()
    expect(x.get_by_role("button",name="已选择可信安装")).to_be_visible()
    x.get_by_label("CLI 任务类型").select_option("expand");x.get_by_label("CLI 模型").select_option(MODEL)
    x.get_by_label(f["galaxyName"],exact=True).check()
    x.get_by_label(re.compile("理解外部使用量与计费")).check();x.get_by_label(re.compile("允许生成并预览候选域")).check()
    button(x,"确认独立 CLI 任务授权").click()
    expect(x.locator("[data-cli-grant-id]")).to_be_visible(timeout=15000)
    x.get_by_label(re.compile("明确允许向此 CLI 分享")).check()
    field=g.get_by_role("textbox",name="消息",exact=True);field.fill("拓展CSAPP知识")
    button(g,"发送").click()
    expect(g.get_by_text("已取得实际排队回执；可以查看任务状态。",exact=True)).to_be_visible(timeout=15000)
    tools(g)
    expect(x.locator("[data-cli-task-id]")).to_be_visible(timeout=15000)
    card=x.locator("[data-cli-graph-id]");expect(card).to_be_visible(timeout=35000)
    # Actual child uses graph.list + expand focused old node -> version2.
    expect(card).to_have_attribute("data-cli-graph-id",graph1["id"])
    expect(card).to_have_attribute("data-cli-graph-version","2")
    e.shot(p,"CLI-real-task-graph-v2")
    button(card,"发布至共享候选图（非正式收录）").click()
    expect(card.get_by_text(re.compile("已发布共享候选"))).to_be_visible()
    card.locator("summary").click()
    card.get_by_label("RAM 合成新增候选",exact=True).check()
    card.get_by_label("收录目标星球").select_option(f["planet"])
    button(card,"生成选点收录预览").click()
    pr=x.locator("[data-cli-proposal-id]");expect(pr).to_be_visible(timeout=15000)
    button(pr,"启用正式审批候选").click()
    expect(pr.get_by_text("已启用审批候选，尚未确认写入。")).to_be_visible()
    e.shot(p,"CLI-candidate-approval-not-committed")
    assert p.evaluate("document.documentElement.scrollWidth-innerWidth")<=1
    no_flight_module_before_optin(p)
    button(x,"撤销 CLI 授权").click()
    expect(card).not_to_be_visible()
    return {"graphId":graph1["id"],"version":2,"oneComposer":True,"cancelledCandidate":True}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--prior",type=Path,required=True);ap.add_argument("--focused",action="store_true");a=ap.parse_args()
    out=a.output.resolve();prior=a.prior.resolve();base=(ROOT/"docs/v2r/evidence/S10-CLI").resolve()
    assert out.is_relative_to(base) and prior.is_relative_to(base) and dist_fingerprint()==a.index_sha256
    existing=json.loads((prior/"cli-independent-api-result.json").read_text("utf8"));assert existing["status"]=="passed"
    root=Path(existing["retainedSyntheticRoot"]);assert root.name.startswith("cli-independent-")
    f=json.loads((prior/"fixture-identities.json").read_text("utf8"));graph=existing["syntheticTransport"]["codexGraph"]
    out.mkdir(parents=True,exist_ok=False);e=Evidence(out,root,"CLI-"+uuid4().hex);cand=freeze();report={"status":"failed","indexSHA256":a.index_sha256}
    try:
        with guard(out/"thermal.jsonl"),sync_playwright() as pw:
            browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
            try:
                attempt=max(int(x.stem.split("-")[-1]) for x in root.glob("server-*.log"))+1
                if not a.focused:
                    with server(root,spare_port(),attempt) as (url,vol):
                        for width,height in [(1366,768),(390,844)]:
                            e.segment("default-"+str(width));ctx,p=e.page(browser,url,disabled=True)
                            try:p.set_viewport_size({"width":width,"height":height});p.goto(url,wait_until="networkidle");report["default"+str(width)]=read_only(p,e)
                            except BaseException:e.shot(p,"failed-default-"+str(width));raise
                            finally:ctx.close()
                # Existing graph v1 persists across process restart. Test child
                # expands the actual selected ID into v2 through MCP graph.list.
                case(root,"codex","expand",f)
                cfg=root/"settings"/"owned-cli-case.json";data=json.loads(cfg.read_text("utf8"))
                step=data["calls"][-1];step["incremental"]=True
                step["args"]["expansion"]["nodes"][1]["title"]="RAM 合成新增候选"
                step["args"]["expansion"]["edges"][0]["targetTitle"]="RAM 合成新增候选"
                cfg.write_text(json.dumps(data,ensure_ascii=False),"utf8")
                with fixture_server(root,attempt if a.focused else attempt+1) as (url,vol),service_client(url) as c:
                    d=D4(c,vol/"workspace");before=protected(d)
                    expiry=authorize(d,f,"codex","expand",ttlSeconds=30);deadline=monotonic()+33
                    e.segment("synthetic-browser");ctx,p=e.page(browser,url,disabled=True)
                    try:p.set_viewport_size({"width":1366,"height":768});p.goto(url,wait_until="networkidle");report["trustedSynthetic"]=execute(p,d,e,f,root,graph)
                    except BaseException:e.shot(p,"failed-synthetic");raise
                    finally:ctx.close()
                    assert protected(d)==before
                    while monotonic()<deadline:sleep(.25)
                    expired=grant_query(d,expiry);assert expired["state"]=="expired",expired
                    assert d.raw(CLI+"/start",**start_args(expiry,"codex","expand")).status_code>=400;report["actualExpiryRejected"]=True
            finally:browser.close()
        same_candidate(cand,freeze());assert not e.errors and not e.external;report["status"]="passed"
    except BaseException as exc:report["failure"]=e.clean(repr(exc));raise
    finally:e.save(report);(out/"g2-browser-result.json").rename(out/"cli-independent-browser-result.json")
if __name__=="__main__":main()



