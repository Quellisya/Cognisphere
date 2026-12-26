"""E4 cold restart actual browser; source status, versions, actual E3 route."""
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
from e4_independent_fixture import Project,stable
from e4_independent_api import freeze

def open_project(page,pid):
    work=wb(page);button(work.locator("[data-g3-recent-learning]"),"计划与回响").click()
    planner=page.get_by_test_id("v2r-e1-planner");expect(planner).to_be_visible(timeout=15000)
    button(planner,"提交成果").click()
    dialog=page.get_by_test_id("e4-project-dialog");expect(dialog).to_be_visible(timeout=15000)
    button(dialog,"查看项目").click()
    panel=dialog.get_by_test_id("e4-project-detail");expect(panel).to_have_attribute("data-project-id",pid)
    return dialog,panel

def select_version(panel,version):
    panel.get_by_test_id("e4-project-versions").locator('[data-version-id="'+version["id"]+'"]').click()
    expect(panel.get_by_test_id("e4-version-detail")).to_contain_text(version["personalContribution"])

def presentation(page,d,project,e,mobile=False):
    dialog,panel=open_project(page,project["id"])
    versions=project["versions"]
    historical=next(v for v in versions if v["label"]=="historical-v1")
    latest=next(v for v in versions if v["label"]=="new-v2")
    select_version(panel,historical)
    expect(panel.get_by_test_id("e4-version-detail")).to_contain_text("团队成果")
    select_version(panel,latest)
    expect(panel.get_by_test_id("e4-version-detail")).to_contain_text("保留前一版本")
    sources=panel.get_by_test_id("e4-project-artifacts");expect(sources).to_be_visible()
    art={a["title"]:a for a in project["artifacts"]}
    def source(title):return sources.locator('[data-artifact-version-id="'+art[title]["versionId"]+'"]')
    expect(source("Historical implementation source")).to_contain_text("已撤回")
    expect(source("Local PDF report")).to_contain_text("已读取")
    expect(source("Image without readable proof")).to_contain_text("未")
    expect(source("Private resource pointer")).to_contain_text("引用")
    expect(source("Unreachable remote repository")).to_contain_text("引用")
    source("Local PDF report").get_by_text("来源版本与读取范围",exact=True).click()
    items=panel.get_by_test_id("e4-project-items");expect(items).to_be_visible()
    all_items=project["items"]
    def item(prefix):
        x=next(x for x in all_items if x["criterion"]["standard"].startswith(prefix));return x,items.locator('[data-item-id="'+(x.get("itemId") or x["id"])+'"]')
    verified,row=item("Explain disjoint train validation split")
    expect(row).to_have_attribute("data-verification-status","verified")
    expect(row).to_contain_text("实际核验回执")
    pending,unknown=item("Explain unknown augmentation")
    expect(unknown).to_have_attribute("data-verification-status","pending")
    before=stable(d);project_id=project["id"];p=Project(d);p.id=project_id;prior=p.detail()
    # Honest explicit preview: no source changes until confirmed. API already
    # independently tested actual withdrawal/restoration and stale previews.
    button(source("Historical implementation source"),"预览恢复来源").click()
    pre=panel.get_by_test_id("e4-source-preview");expect(pre).to_be_visible(timeout=15000)
    expect(pre).to_contain_text("尚未生效")
    button(pre,"取消预览").click()
    assert p.detail()==prior and stable(d)==before
    assert page.evaluate("document.documentElement.scrollWidth-innerWidth")<=1
    assert dialog.evaluate("(e)=>e.scrollWidth-e.clientWidth")<=2
    assert page.evaluate("window.__b1Graphics.draws")==0
    no_flight_module_before_optin(page)
    e.shot(page,"E4-actual-project-"+("390" if mobile else "1366"))
    if not mobile:
        button(row,"查看实际核验与补证").click()
        evaluation=page.get_by_test_id("e3-verification-panel")
        expect(evaluation).to_have_attribute("data-e3-task-id",verified["taskId"],timeout=15000)
        e.shot(page,"E4-actual-existing-evaluation")
    return {"projectId":project_id,"actualItemId":verified.get("itemId") or verified["id"],"width":page.viewport_size["width"],"claimSourcePreviewNoWrite":True,"zeroWebGLDraws":True}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--manifest-sha256",required=True);ap.add_argument("--prior",type=Path,required=True);a=ap.parse_args()
    out=a.output.resolve();prior=a.prior.resolve();base=(ROOT/"docs/v2r/evidence/E4").resolve();assert out.is_relative_to(base) and prior.is_relative_to(base) and dist_fingerprint()==a.index_sha256
    raw=json.loads((prior/"e4-independent-api-result.json").read_text("utf8"));assert raw["status"]=="passed"
    root=Path(raw["retainedSyntheticRoot"]);assert root.name.startswith("e4-independent-")
    out.mkdir(parents=True,exist_ok=False);candidate=freeze(a.manifest_sha256);e=Evidence(out,root,"E4-"+uuid4().hex)
    report={"status":"failed","indexSHA256":a.index_sha256,"manifestSHA256":a.manifest_sha256}
    try:
        attempt=max(int(p.stem.split("-")[-1]) for p in root.glob("server-*.log"))+1
        with guard(out/"thermal.jsonl"),server(root,spare_port(),attempt) as (url,vol),service_client(url) as c,sync_playwright() as pw:
            d=D4(c,vol/"workspace");p=Project(d);p.id=raw["projectId"];project=p.detail();before=stable(d)
            assert project==raw["finalProject"]
            browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
            try:
                for width,height in [(1366,768),(390,844)]:
                    e.segment("E4-"+str(width));ctx,page=e.page(browser,url,disabled=True)
                    try:
                        page.set_viewport_size({"width":width,"height":height});page.goto(url,wait_until="networkidle")
                        report[str(width)]=presentation(page,d,project,e,width==390)
                    except BaseException:e.shot(page,"failed-"+str(width));raise
                    finally:ctx.close()
            finally:browser.close()
            assert stable(d)==before
        assert candidate==freeze(a.manifest_sha256) and not e.errors and not e.external;report["status"]="passed"
    except BaseException as exc:report["failure"]=e.clean(repr(exc));raise
    finally:e.save(report);(out/"g2-browser-result.json").rename(out/"e4-independent-browser-result.json")
if __name__=="__main__":main()
