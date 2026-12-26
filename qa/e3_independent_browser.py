"""Actual E3 browser cold restart, objective expiry, answer/PDF and grade history."""
import argparse,json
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
from e3_independent_api import freeze,same_candidate
from e1_actual_api import protected
from e3_independent_api import EXAMS,exam_read

def open_archive(p,eid):
    work=wb(p);button(work.locator("[data-g3-recent-learning]"),"计划与回响").click()
    planner=p.get_by_test_id("v2r-e1-planner");expect(planner).to_be_visible(timeout=15000)
    button(planner,"配置试卷").click()
    dialog=p.get_by_test_id("e3-papers-dialog");expect(dialog).to_be_visible(timeout=15000)
    row=dialog.locator('[data-attempt-id="'+eid+'"]');expect(row).to_be_visible(timeout=15000)
    row.get_by_role("button").click()
    desk=dialog.get_by_test_id("e3-exam-desk");expect(desk).to_have_attribute("data-exam-id",eid)
    return dialog,desk

def expiry_ui(p,d,f,e):
    old=f["expiryDraft"];eid=old["id"];state=exam_read(d,eid)
    assert state["expired"] and not state["submitted"] and state["revision"]==old["revision"]
    _,desk=open_archive(p,eid)
    expect(desk.get_by_text("考试时限已到，等待实际交卷状态")).to_be_visible()
    expect(desk.get_by_label("第 1 题回答")).to_have_value("A")
    # No answer key reveal before real submission.
    assert "标准选项" not in desk.inner_text()
    before=protected(d)
    button(desk,"确认到期交卷").click()
    expect(desk.get_by_text("实际已交卷",exact=True)).to_be_visible(timeout=15000)
    committed=exam_read(d,eid)
    assert committed["submitted"] and committed["answers"]==old["answers"] and sum(x["score"] for x in committed["grades"])==78
    assert protected(d)==before
    e.shot(p,"E3-actual-expired-exam-submission")
    return {"expiredReadonly":True,"actualScore":78,"sameAnswers":True}

def history_ui(p,d,f,e):
    a=f["nativeExam"]["final"];eid=a["id"]
    _,desk=open_archive(p,eid)
    expect(desk.get_by_label("第 1 题回答")).to_have_value(a["answers"][0])
    expect(desk.get_by_label("第 2 题回答")).to_have_value(a["answers"][1])
    expect(desk.get_by_test_id("e3-pdf-receipt-2")).to_contain_text("已提取可核验文本")
    row=desk.locator('[data-question-index="0"]')
    row.get_by_text("历史评分版本（2）",exact=True).click()
    expect(row.get_by_text("历史版本 1 · 8/10 分",exact=True)).to_be_visible()
    expect(row.get_by_text("历史版本 2 · 6/10 分",exact=True)).to_be_visible()
    expect(desk.get_by_label("第 1 题错因")).to_have_value("遗漏推导")
    expect(desk.get_by_text("模拟评估（不是正式成绩或掌握度）",exact=False)).to_be_visible()
    button(desk,"查看专项学习建议").click()
    expect(desk.get_by_role("button",name="前往真实目标与评估入口")).to_be_visible(timeout=15000)
    no_flight_module_before_optin(p)
    assert p.evaluate("document.documentElement.scrollWidth-innerWidth")<=1
    assert p.evaluate("window.__b1Graphics.draws")==0
    e.shot(p,"E3-actual-PDF-and-score-history")
    button(desk,"前往真实目标与评估入口").click()
    assessment=p.get_by_test_id("v2r-e1-assessment-route");expect(assessment.get_by_role("heading",name="针对实际薄弱项继续评估")).to_be_visible(timeout=15000)
    expect(assessment.get_by_role("button",name="查看已保存学习目标 · E3 CSAPP examination")).to_be_visible(timeout=15000)
    e.shot(p,"E3-actual-diagnosis-target")
    return {"examId":eid,"historyVersions":2,"pdfExtracted":True,"width":p.viewport_size["width"],"zeroWebGLDraws":True}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--prior",type=Path,required=True);ap.add_argument("--focused",action="store_true");a=ap.parse_args()
    out=a.output.resolve();prior=a.prior.resolve();base=(ROOT/"docs/v2r/evidence/E3").resolve();assert out.is_relative_to(base) and prior.is_relative_to(base) and dist_fingerprint()==a.index_sha256
    raw=json.loads((prior/"e3-independent-api-result.json").read_text("utf8"));assert raw["status"]=="passed"
    root=Path(raw["retainedSyntheticRoot"]);assert root.name.startswith("e3-independent-")
    out.mkdir(parents=True,exist_ok=False);candidate=freeze();e=Evidence(out,root,"E3-"+uuid4().hex);report={"status":"failed","indexSHA256":a.index_sha256}
    try:
        attempt=max(int(x.stem.split("-")[-1]) for x in root.glob("server-*.log"))+1
        with guard(out/"thermal.jsonl"),server(root,spare_port(),attempt) as (url,vol),service_client(url) as c,sync_playwright() as pw:
            d=D4(c,vol/"workspace");before=protected(d)
            if a.focused:
                old=raw["expiryDraft"];state=exam_read(d,old["id"]);assert state["submitted"] and state["revision"]==old["revision"]+1 and state["answers"]==old["answers"] and sum(x["score"] for x in state["grades"])==78
                report["expiryAutoSubmit"]={"oneRevision":True,"actualScore":78,"sameSavedAnswers":True,"priorBrowserLog":"r01-independent-browser/browser.log"}
            browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
            try:
                for width,height,test in ([(390,844,history_ui)] if a.focused else [(1366,768,expiry_ui),(390,844,history_ui)]):
                    e.segment("E3-"+str(width));ctx,p=e.page(browser,url,disabled=True)
                    try:p.set_viewport_size({"width":width,"height":height});p.goto(url,wait_until="networkidle");report[str(width)]=test(p,d,raw,e)
                    except BaseException:e.shot(p,"failed-"+str(width));raise
                    finally:ctx.close()
            finally:browser.close()
            assert protected(d)==before
        same_candidate(candidate,freeze());assert not e.external and not e.errors;report["status"]="passed"
    except BaseException as exc:report["failure"]=e.clean(repr(exc));raise
    finally:e.save(report);(out/"g2-browser-result.json").rename(out/"e3-independent-browser-result.json")
if __name__=="__main__":main()



