"""E5 real lightweight home/detail browser with frozen candidate and API seed."""
import argparse,json,re
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
from b1_browser import ROOT,spare_port,server,wb,button
from b2_browser import no_flight_module_before_optin
from d1_browser_guard import guard
from d1_browser_feedback import dist_fingerprint
from d2_api_helpers import service_client
from d4_fixture import D4
from g2_browser import Evidence
from e5_independent_api import freeze,snapshot
from e1_actual_api import protected

def open_scope(p,s):
    work=wb(p)
    target=work.get_by_role("button",name=re.compile(re.escape(s["galaxyName"])+".*星系"))
    expect(target.first).to_be_visible(timeout=15000);target.first.click()
    overview=p.get_by_test_id("e5-mastery-overview").filter(has=p.get_by_test_id("e5-weighted-mastery"))
    scoped=p.locator('[data-testid="e5-mastery-overview"][data-scope-id="'+s["galaxy"]+'"]')
    expect(scoped).to_be_visible(timeout=15000)
    expect(scoped.get_by_test_id("e5-weighted-mastery")).to_contain_text("90%")
    expect(scoped.get_by_test_id("e5-verification-coverage")).to_contain_text("10%")
    expect(scoped.get_by_test_id("e5-stage-exploration")).to_contain_text("40%")
    expect(scoped.get_by_test_id("e5-stage-exploration")).to_contain_text("60 / 150")
    return scoped

def exercise(p,d,s,raw,e,mobile=False):
    actual=snapshot(d,s["galaxy"]);before=protected(d)
    overview=open_scope(p,s)
    e.shot(p,"E5-scoped-real-mastery-"+("390" if mobile else "1366"))
    button(overview,"查看掌握与探索详情").click()
    dialog=p.get_by_test_id("e5-mastery-dialog");expect(dialog).to_be_visible(timeout=15000)
    button(dialog,"知识掌握明细").click()
    # Actual selected verified criterion with score85; open by stable identity.
    kid=raw["actualAcceptedReceipts"][5]["knowledgeId"]
    item=next(x for x in actual["knowledgeRows"] if x["knowledgeId"]==kid)
    archive=dialog.get_by_test_id("e5-knowledge-archive");archive.get_by_label("搜索知识点").fill(item["title"])
    archive.get_by_role("button",name=re.compile(re.escape(item["title"]))).click()
    detail=dialog.get_by_test_id("e5-knowledge-detail");expect(detail).to_have_attribute("data-knowledge-id",kid)
    expect(detail).to_contain_text("85%")
    for c in item["criteria"]:
        row=detail.locator('[data-criterion-id="'+c["criterionId"]+'"]');expect(row).to_contain_text(c["receiptId"])
    e.shot(p,"E5-real-weighted-criterion-"+("390" if mobile else "1366"))
    button(dialog,"阶段探索规划").click()
    stage=dialog.get_by_test_id("e5-stage-detail");expect(stage).to_contain_text("60")
    expect(stage).to_contain_text("150")
    expect(stage).to_contain_text("40%")
    assert p.evaluate("document.documentElement.scrollWidth-innerWidth")<=1
    assert dialog.evaluate("(e)=>e.scrollWidth-e.clientWidth")<=2
    assert p.evaluate("window.__b1Graphics.draws")==0
    no_flight_module_before_optin(p)
    e.shot(p,"E5-real-stage-plan-"+("390" if mobile else "1366"))
    assert protected(d)==before and snapshot(d,s["galaxy"])==actual
    if not mobile:
        button(dialog,"关闭").click();p.reload(wait_until="networkidle")
        work=wb(p);target=work.get_by_role("button",name=re.compile("E5 stage domain.*星系"));expect(target.first).to_be_visible(timeout=15000);target.first.click()
        scoped=p.locator('[data-testid="e5-mastery-overview"][data-scope-id="'+s["stageGalaxy"]+'"]');expect(scoped).to_be_visible(timeout=15000)
        events=scoped.get_by_test_id("e5-actual-stage-events");expect(events).to_be_visible(timeout=15000)
        grow=next(x for x in raw["stageProof"]["stageEvents"] if x["toStage"]==4);events.get_by_label("阶段变化记录").select_option(grow["id"])
        button(events,"播放实际成长反馈").click();replay=events.get_by_test_id("e5-stage-replay");expect(replay.locator('[data-e5-stage="4"]')).to_be_visible();expect(replay).to_contain_text(grow["id"])
        e.shot(p,"E5-actual-stage4-growth-replay");button(replay,"跳过回放").click();expect(replay).not_to_be_visible()
        assert protected(d)==before
    return {"scopeId":s["galaxy"],"knowledgeId":kid,"weighted":90,"coverage":10,"exploration":40,"width":p.viewport_size["width"],"zeroDraws":True}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--manifest-sha256",required=True);ap.add_argument("--prior",type=Path,required=True);a=ap.parse_args()
    out=a.output.resolve();prior=a.prior.resolve();base=(ROOT/"docs/v2r/evidence/E5").resolve();assert out.is_relative_to(base) and prior.is_relative_to(base) and dist_fingerprint()==a.index_sha256
    raw=json.loads((prior/"e5-independent-api-result.json").read_text("utf8"));assert raw["status"]=="passed"
    root=Path(raw["retainedSyntheticRoot"]);assert root.name.startswith("e5-independent-")
    f=json.loads((prior/"fixture-identities.json").read_text("utf8"));out.mkdir(parents=True,exist_ok=False);candidate=freeze(a.manifest_sha256)
    e=Evidence(out,root,"E5-"+uuid4().hex);report={"status":"failed","indexSHA256":a.index_sha256,"manifestSHA256":a.manifest_sha256}
    try:
        attempt=max(int(x.stem.split("-")[-1]) for x in root.glob("server-*.log"))+1
        with guard(out/"thermal.jsonl"),server(root,spare_port(),attempt) as (url,vol),service_client(url) as c,sync_playwright() as pw:
            d=D4(c,vol/"workspace")
            browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
            try:
                for width,height in [(1366,768),(390,844)]:
                    e.segment("E5-"+str(width));ctx,p=e.page(browser,url,disabled=True)
                    try:p.set_viewport_size({"width":width,"height":height});p.goto(url,wait_until="networkidle");report[str(width)]=exercise(p,d,f,raw,e,width==390)
                    except BaseException:e.shot(p,"failed-"+str(width));raise
                    finally:ctx.close()
            finally:browser.close()
        assert candidate==freeze(a.manifest_sha256) and not e.errors and not e.external
        report["status"]="passed"
    except BaseException as exc:report["failure"]=e.clean(repr(exc));raise
    finally:e.save(report);(out/"g2-browser-result.json").rename(out/"e5-independent-browser-result.json")
if __name__=="__main__":main()


