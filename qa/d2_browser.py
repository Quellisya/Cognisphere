"""D2 actual multi-entry UI smoke with small isolated production dataset.

The 10,000-node backend scan is independently tested by d2_maintenance_api.
No duplicate 10k scan or real paid service here. Final star-map selectors
must be synchronized with integration before running.
"""
from __future__ import annotations
import argparse,json,tempfile,sqlite3
from pathlib import Path
from contextlib import closing
from urllib.parse import quote
from uuid import uuid4
from playwright.sync_api import expect,sync_playwright
from b1_browser import ROOT,server,spare_port,button,wb,scene,state,draw,ok
from b2_browser import camera_pose,compare_camera
from c1_browser import open_guide,close_guide,proof_no_gpu
from c3_browser import structural_tables,delta
from d2_snapshot import freeze,same_candidate
from d1_browser_feedback import dist_fingerprint
from d1_browser_guard import guard
from d2_api_helpers import Maintenance,service_client
from d2_provenance_fixture import create
from d2_provenance_api import canonical_for
from g2_browser import Evidence

def analogy_readiness(client,path):
    def tables():
        fp=path/"database"/"cognisphere.db"
        with closing(sqlite3.connect(fp.as_uri()+"?mode=ro",uri=True)) as db:
            return {name:{"schema":row[0] if (row:=db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?",(name,)).fetchone()) else None,
                          "rows":db.execute("SELECT * FROM "+name).fetchall() if row else []}
                    for name in ("analogies","analogy_reviews")}
    before=structural_tables(path);a=tables()
    response=client.get("/api/v1/analogies",headers={"X-Workspace":quote(str(path),safe="")})
    assert response.is_success and response.json()==[],response.text
    b=tables();after=structural_tables(path);diff=delta(before,after)
    expected=sorted(name for name in a if a[name]["schema"] is None)
    assert all(not row["rows"] and row["schema"] for row in b.values())
    assert diff=={"tables":expected,"files":[],"database":[]},diff
    return {"readEndpoint":"GET /api/v1/analogies","before":a,"after":b,"formalDiff":diff,"emptyResponse":True}

def center(page):
    panel=page.get_by_test_id("v2r-d2-maintenance")
    expect(panel).to_be_visible(timeout=20000);return panel

def detail(page,suggestion):
    card=center(page).locator('article[data-suggestion-id="'+suggestion["id"]+'"]')
    expect(card).to_be_visible(timeout=18000)
    expect(card).to_have_attribute("data-suggestion-revision",str(suggestion["revision"]))
    return card

def core_entry(page,suggestion,status=None):
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
    wb(page).locator("#v2rw-tab-core").click();wb(page).get_by_test_id("v2r-d2-open-core").click()
    panel=center(page)
    if status:panel.get_by_label("建议状态").select_option(status)
    row=panel.locator('li[data-suggestion-id="'+suggestion["id"]+'"]')
    expect(row).to_be_visible(timeout=15000);row.get_by_role("button").click()
    return detail(page,suggestion)

def guide_entry(page,suggestion):
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
    panel=open_guide(page)
    hint=panel.locator('[aria-label="巡检建议提示"]')
    expect(hint).to_have_attribute("data-suggestion-id",suggestion["id"],timeout=15000)
    expect(hint).to_have_attribute("data-suggestion-revision",str(suggestion["revision"]))
    button(hint,"查看建议详情").click()
    return detail(page,suggestion)

def lightweight_guide_forms(page,e):
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
    panel=open_guide(page)
    panel.get_by_role("button",name="工具与设置").click()
    visual=panel.locator('[data-c6-guide-identity]').first
    identity=visual.get_attribute('data-c6-guide-identity');assert identity
    expect(visual).to_have_attribute('data-c6-guide-form','icon')
    badge=visual.locator('[data-c6-guide-badge="icon"][data-c6-guide-icon-state="loaded"]')
    expect(badge).to_be_visible(timeout=15000)
    expect(badge.locator('image')).to_have_attribute('href','/d2-guide/guide-icon.svg')
    assert not any('/d2-guide/' in r and r.endswith('.glb') for r in page.evaluate("performance.getEntriesByType('resource').map(r=>r.name)"))
    e.shot(page,"same-identity-lightweight-icon")
    button(visual,"全息投影").click();expect(visual).to_have_attribute('data-c6-guide-form','hologram')
    assert visual.get_attribute('data-c6-guide-identity')==identity
    expect(button(visual,"实体向导")).to_be_disabled()
    e.shot(page,"same-identity-lightweight-hologram")
    proof_no_gpu(page);button(visual,"简化图标").click()
    return identity

def orbit_entry(page,url,suggestion,e,identity):
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
    galaxies=[b["id"] for b in state(page,url)[1] if b["kind"]=="星系"]
    button(wb(page),"查看三维宇宙").click();draw(page,"",galaxies)
    panel=scene(page);toggle=panel.get_by_test_id("v2r-orbit-candidate-toggle")
    expect(toggle).not_to_be_checked();toggle.check()
    candidate=panel.get_by_test_id("v2r-d2-orbit-candidates").locator('button[data-suggestion-id="'+suggestion["id"]+'"]')
    expect(candidate).to_be_visible(timeout=18000);before=camera_pose(page)
    e.shot(page,"actual-orbit-candidate-entry")
    candidate.click();card=detail(page,suggestion);e.shot(page,"actual-orbit-same-suggestion")
    page.keyboard.press("Escape");expect(scene(page)).to_be_visible(timeout=18000);expect(card).not_to_be_visible()
    after=camera_pose(page);assert compare_camera(before,after)<1e-5
    e.shot(page,"actual-orbit-return-same-camera")
    # Actual explicitly opened 3D guide visual; lightweight workbench has
    # already proven no GPU request. This does not create a knowledge object.
    page.get_by_role("button",name="AI 向导",exact=True).click()
    guide=page.get_by_role("complementary",name="工作台工具")
    tools=guide.get_by_role("button",name="工具与设置")
    if tools.get_attribute("aria-expanded")!="true":tools.click()
    visual=guide.locator('[data-c6-guide-identity]').first
    expect(visual).to_have_attribute('data-c6-guide-identity',identity)
    expect(button(visual,"实体向导")).to_be_enabled()
    button(visual,"实体向导").click()
    model=visual.locator('[data-c6-guide-model-state]')
    expect(model).to_have_attribute('data-c6-guide-model-state','loaded',timeout=25000)
    expect(model).to_have_attribute('data-c6-guide-model-drawn','true',timeout=25000)
    expect(visual).to_have_attribute('data-c6-guide-form','solid')
    expect(model).to_have_attribute('data-c6-guide-asset-url','/d2-guide/guide-solid.glb')
    e.shot(page,"actual-explicit-solid-guide")
    button(visual,"全息投影").click()
    expect(visual).to_have_attribute('data-c6-guide-form','hologram')
    expect(model).to_have_attribute('data-c6-guide-model-state','loaded',timeout=25000)
    expect(model).to_have_attribute('data-c6-guide-model-drawn','true',timeout=25000)
    expect(model).to_have_attribute('data-c6-guide-asset-url','/d2-guide/guide-hologram.glb')
    e.shot(page,"actual-explicit-3d-hologram")
    button(visual,"简化图标").click();button(guide,"收起向导").click();expect(scene(page)).to_be_visible()
    button(scene(page),"返回工作台").click()
    return {"id":suggestion["id"],"revision":suggestion["revision"],"sameCameraError":compare_camera(before,after),"guideIdentity":identity,"explicit3DForms":["solid","hologram"]}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--output",type=Path,required=True);ap.add_argument("--index-sha256",required=True);ap.add_argument("--supplement",action="store_true");a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/"docs/v2r/evidence/D2").resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="d2-ui-",dir=Path.home()/"AppData/Local/Temp") as td:
        root=Path(td);e=Evidence(out,root,'d2-ui-fixture-'+uuid4().hex);frozen=freeze()
        (out/"candidate-inputs.json").write_text(json.dumps(frozen,ensure_ascii=False,indent=1),"utf8")
        report={"status":"failed","scope":"Actual D2 UI guide/core/star-map inspection candidate shared identity. No user data or paid service.","indexSHA256":a.index_sha256,"cases":{}}
        try:
            with guard(out/"thermal.jsonl"),server(root,spare_port(),1) as (url,volume),service_client(url) as client,sync_playwright() as pw:
                path=volume/"workspace";fixture=create(client,path);api=Maintenance(client,path)
                report["analogyReadinessControl"]=analogy_readiness(client,path)
                browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
                try:
                    e.segment("desktop-scan-and-suggestion");ctx,p=e.page(browser,url)
                    try:
                        p.goto(url,wait_until="networkidle");proof_no_gpu(p)
                        original=structural_tables(path)
                        wb(p).get_by_test_id("v2r-d2-open-home").click();panel=center(p)
                        with p.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/api/v2/maintenance/scan/start"),timeout=20000) as started:
                            button(panel,"开始全图巡检").click()
                        job=ok(started.value)["job"]
                        finished=api.wait(job["id"],lambda v:v["status"]=="completed",timeout=120)
                        expect(panel.locator('[data-d2-job-id="'+job["id"]+'"]')).to_contain_text("任务结束",timeout=15000)
                        e.shot(p,"actual-job-processed-synthetic-small")
                        aid=canonical_for(client,path,fixture["originalA"]["id"]);rid=canonical_for(client,path,fixture["right"]["id"])
                        item=api.pair(aid,rid)
                        # For deterministic guide hint selection, explicitly
                        # ignore unrelated synthetic candidates through real
                        # API, not mock state. Never auto-ignore personal data.
                        pending=api.query(status="pending",limit=100)
                        assert not pending.get("nextCursor")
                        for candidate in pending["items"]:
                            if candidate["id"]!=item["id"]:api.action(candidate,"ignore")
                        item=api.suggestion(item["id"])
                        assert [v["id"] for v in api.query(status="pending",limit=100)["items"]]==[item["id"]]
                        report["candidate"]=item;report["actualJob"]=finished
                        c=core_entry(p,item);e.shot(p,"actual-core-suggestion-detail")
                        c=guide_entry(p,item);e.shot(p,"actual-guide-same-suggestion")
                        report["cases"]["coreGuide"]={"id":item["id"],"revision":item["revision"],"stableSame":True}
                        if not a.supplement:
                            identity=lightweight_guide_forms(p,e)
                            report["cases"]["starMap"]=orbit_entry(p,url,item,e,identity)
                        else:
                            report["priorVerifiedStarMap"]="browser-r01-attempt01 & browser-r01-attempt02; same frozen production"
                        c=core_entry(p,item)
                        with p.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/api/v2/maintenance/suggestions/"+item["id"]+"/state"),timeout=15000) as action:
                            button(c,"暂缓").click()
                        assert action.value.status==200
                        changed=api.suggestion(item["id"]);assert changed["status"]=="snoozed" and changed["revision"]>item["revision"]
                        c=core_entry(p,changed,status="snoozed");e.shot(p,"same-suggestion-snoozed")
                        with p.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/api/v2/maintenance/suggestions/"+item["id"]+"/state"),timeout=15000) as action:
                            button(c,"恢复待处理").click()
                        assert action.value.status==200
                        item=api.suggestion(item["id"]);assert item["status"]=="pending"
                        assert structural_tables(path)==original,delta(original,structural_tables(path))
                        report["cases"]["snoozeRestore"]={"sameId":item["id"],"revision":item["revision"],"zeroFormalWrite":True}
                    except Exception:e.shot(p,"d2-ui-failure");raise
                    finally:ctx.close()
                    # Explicit mobile-width smoke of the shared same identity,
                    # not a claim of physical mobile keyboard.
                    e.segment("390-suggestion");ctx,p=e.page(browser,url)
                    try:
                        p.set_viewport_size({"width":390,"height":844});p.goto(url,wait_until="domcontentloaded");proof_no_gpu(p)
                        card=guide_entry(p,item);e.shot(p,"390-guide-suggestion-detail")
                        assert p.evaluate("document.documentElement.scrollWidth-innerWidth")<=1
                        report["cases"]["390"]={"id":item["id"],"revision":item["revision"],"viewportOverflow":0}
                    finally:ctx.close()
                finally:browser.close()
            assert not e.errors and not e.external
            same_candidate(frozen,freeze());report["sameProductionHashes"]=True
            assert a.supplement or "starMap" in report["cases"],"Actual star map candidate entry not wired; two-entry only"
            report["status"]="passed"
        except BaseException as exc:report["failure"]=e.clean(str(exc));raise
        finally:e.save(report);(out/"g2-browser-result.json").rename(out/"d2-browser-result.json")
if __name__=="__main__":main()






