"""B3 #88: production personal knowledge settlement browser acceptance.

All workspace records are synthetic in an isolated managed volume. The
browser captures real notes via the shared note editor, genuine persisted
relationships, real GPU draws and trusted user events. A fixture supplies
historical verification only; no AI score or mastery is represented as
having been performed. Never touch the personal workspace or run without
an isolated server, nor overlap GPU jobs.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
from difflib import unified_diff
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright
from b1_browser import (Evidence, ROOT, server, spare_port, provenance, thermal_guard,
                        graphics, light, named_workspace, create, select, state, ok,
                        workspace_digest, button, wb, scene, elapsed, draw)
from b2_browser import (TRACE, FLIGHT, FLIGHT_CANVAS, flight_button, pose, ready,
                        keys, wait_pose, no_flight_module_before_optin, camera_pose,
                        compare_camera, pointer_drag, distance)

GALAXY = "B3 合成星系"
PLANET = "B3 知识聚落行星"
MOON = "B3 重复投影负控卫星"
TITLE_A = "矩阵乘法验收笔记"
TITLE_B = "线性映射验收笔记"
TITLE_PENDING = "未核验待建笔记"
TITLE_C = "新增邻居验收笔记"
SOURCE = "B3 合成测试材料（不是用户学习记录）"
MARKER_A = "B3QA-MATRIX-ORIGINAL：矩阵乘法表示线性映射的复合。"
MARKER_B = "B3QA-LINEAR-ORIGINAL：映射的作用域与值域决定可复合性。"
MARKER_PENDING = "B3QA-PENDING：只有材料，没有核验。"
MARKER_C = "B3QA-NEIGHBOR：新增知识不应移动既有配方。"
INDEX = "[data-v2r-settlement-index]"
DETAILS = "[data-v2r-plot-details]"
READER = "[data-v2r-flight-reader]"
SIZE = {"width": 1366, "height": 768}


def response_is(method, path):
    return lambda r: r.request.method == method and urlsplit(r.url).path == path


def tools_panel(page):
    return page.get_by_role("complementary", name="工作台工具")


def close_note_editor(page, editor):
    button(editor, "关闭").click()
    expect(editor).to_have_count(0)
    panel = tools_panel(page)
    if panel.is_visible():
        button(panel, "返回工作台").click()
    expect(wb(page)).to_be_visible()


def capture_note(page, title, marker, planet_id, *, extra_projection=None):
    """Actual UI writes original Markdown and explicit projections."""
    button(wb(page), "捕获想法").click()
    editor=page.get_by_role("dialog")
    expect(editor).to_be_visible(timeout=18000)
    editor.get_by_label("Markdown 原文").fill(title + "\n\n" + marker)
    editor.get_by_label("来源",exact=True).fill(SOURCE)
    with page.expect_response(response_is("POST","/api/v1/capture")) as saved:
        button(editor,"保存笔记").click()
    note=ok(saved.value)
    assert note["body"]==title+"\n\n"+marker and note["source"]==SOURCE
    expect(editor.get_by_role("status")).to_contain_text("已保存")
    if planet_id:
        editor.get_by_label("投影至").select_option(planet_id)
        with page.expect_response(response_is("PUT","/api/v1/links")) as linked:
            button(editor,"添加投影").click()
        result=ok(linked.value)
        assert any(l["node"]==note["id"] and l["target"]==planet_id and l["kind"]=="投影" for l in result["links"])
    if extra_projection:
        editor.get_by_label("投影至").select_option(extra_projection)
        with page.expect_response(response_is("PUT","/api/v1/links")) as linked:
            button(editor,"添加投影").click()
        result=ok(linked.value)["links"]
        assert any(l["node"]==note["id"] and l["target"]==extra_projection and l["kind"]=="投影" for l in result)
    close_note_editor(page,editor)
    return note


def open_editor(page,note):
    search=wb(page).get_by_role("searchbox",name="搜索知识、星系或天体")
    search.fill(note["id"])
    row=wb(page).locator(f'[data-note-id="{note["id"]}"]')
    expect(row).to_be_visible(timeout=18000)
    row.click()
    reader=page.locator("[data-v2r-reader]")
    expect(reader).to_contain_text(note["body"].split("\n",1)[-1].strip())
    button(reader,"编辑笔记").click()
    editor=page.get_by_role("dialog")
    expect(editor).to_be_visible(timeout=18000)
    assert editor.get_by_label("Markdown 原文").input_value()==note["body"]
    return editor


def relation(page, note, target):
    """Create the synthetic navigation precedent via actual C3 UI approval."""
    close_workbench_reader(page)
    entry=page.get_by_test_id("v2r-open-changes")
    if not entry.is_visible():wb(page).get_by_text("更多",exact=True).click()
    entry.click()
    panel=page.locator("[data-c3-approval]")
    expect(panel).to_be_visible(timeout=15000)
    button(panel,"起草关系变更").click()
    compose=panel.locator("[data-c3-compose]")
    compose.get_by_label("关系起点").select_option(note["id"],timeout=15000)
    compose.get_by_label("关系终点").select_option(target["id"])
    compose.get_by_label("关系类型").select_option("依赖")
    compose.get_by_label("证据原笔记").select_option(target["id"])
    source=compose.get_by_label("证据原文（选择片段）")
    expect(source).to_have_value(target["body"])
    source.focus();source.press("Control+Home");source.press("Shift+End")
    compose.get_by_label("对应结论").fill("合成样例中的正式导航关系")
    compose.get_by_label("适用条件").fill("仅限隔离浏览器回归，不是学习核验")
    compose.get_by_label("变更原因").fill("明示确认两个已有合成知识端点")
    api="/api/v2/changes"
    with page.expect_response(response_is("POST",api+"/preview")) as preview:
        button(compose,"生成变更预览").click()
    plan=ok(preview.value);assert not plan["blocking"],plan
    with page.expect_response(response_is("POST",api+"/"+plan["proposalId"]+"/confirm")) as applied:
        button(panel,"确认所选变更").click()
    [record]=[r for r in ok(applied.value)["relationStates"] if r["node"]==note["id"] and r["target"]==target["id"]]
    assert record["status"]=="confirmed"
    page.keyboard.press("Escape");expect(panel).not_to_be_visible(timeout=10000)
    return {k:record[k] for k in ("id","node","target","kind")}


def close_workbench_reader(page):
    reader=page.locator("[data-v2r-reader]")
    if reader.is_visible():
        button(reader,"返回笔记列表").click()
    search=wb(page).get_by_role("searchbox",name="搜索知识、星系或天体")
    if search.is_visible():
        search.fill("")


def local_notes(page,url):
    return {n["id"]:n for n in ok(page.request.get(url+"/api/v1/notes"))}


def active_links(page,url):
    return ok(page.request.get(url+"/api/v1/structure"))["links"]


def read_note_marker(page,note,marker):
    wb(page).get_by_role("searchbox",name="搜索知识、星系或天体").fill(note["id"])
    wb(page).locator(f'[data-note-id="{note["id"]}"]').click()
    reader=page.locator("[data-v2r-reader]")
    expect(reader).to_contain_text(marker)
    return reader


def actual_orbit(page,evidence,galaxy,planet):
    """B1 personal UI -> scene -> actual planet orbit, not a fixture route."""
    select(page,galaxy)
    button(wb(page),"查看三维场景").click()
    draw(page,galaxy["id"],[planet["id"]])
    scene(page).locator(f'[data-body-id="{planet["id"]}"]').click()
    draw(page,planet["id"],[planet["id"]])
    expect(flight_button(page)).to_be_enabled()
    cam=camera_pose(page)
    # The settlement's tangent chart is in the northern region. Use actual
    # orbit drag controls to choose a near-polar launch, never write the pose.
    canvas=scene(page).get_by_test_id("v2r-space-canvas")
    for _ in range(6):
        if cam["position"][1]/math.hypot(*cam["position"])>.9999: break
        pointer_drag(page,canvas,0,55)
        page.wait_for_timeout(180)
        cam=camera_pose(page)
    evidence.mark("actual_personal_orbit",planet=planet["id"],camera=cam)
    return cam


def begin_flight(page,evidence,planet,tag):
    # B2 controls: the actual camera descends continuously here before any
    # semantic locator is used. No script can set production pose/state.
    button(scene(page),"自由飞行").click()
    start=ready(page,planet["id"])
    assert start["altitude"]>=44000
    canvas=page.locator(FLIGHT_CANVAS)
    canvas.focus()
    with keys(page,"q"):
        near=wait_pose(page,lambda p: p is not None and p["clearance"]<150,55,name="real spherical descent")
    settled=wait_pose(page,lambda p: abs(p["input"]["lift"])<.01,8,name="real settled descent")
    trace=page.evaluate("window.__b2QA")
    samples=[x for x in trace["frames"] if x["planetId"]==planet["id"]]
    assert len(samples)>20
    assert near["terrainDraws"]>0 and min(x.get("meshClearance",x["clearance"]) for x in samples)>=3.97
    assert all(x["worldGenerationId"]==start["worldGenerationId"] for x in samples)
    assert max(x["altitude"] for x in samples)>44000 and min(x["clearance"] for x in samples)<150
    assert any(x["type"]=="keydown" and x["code"]=="KeyQ" and x["trusted"] for x in trace["input"])
    evidence.shot(page,tag+"-landed")
    evidence.mark("landed-by-trusted-continuous-input",tag=tag,planet=planet["id"],
                  initialAltitude=start["altitude"],finalClearance=settled["clearance"],
                  nativeFrames=settled["frame"],samples=len(samples),draws=settled["drawCalls"])
    return settled


def read_pose(page):
    p=pose(page)
    assert p is not None,p
    return p


def write_json(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),"utf8")


class SettlementEvidence(Evidence):
    def save(self,report):
        report.update(timeline=self.timeline,external_attempts=self.external,page_errors=self.errors,
                      loopback_responses=len(self.network))
        write_json(self.output/"b3-result.json",report)
        (self.output/"browser.log").write_text("\n".join(json.dumps(q,ensure_ascii=False) for q in self.network)+"\n","utf8")
        files=[p for p in self.output.iterdir() if p.is_file() and p.name!="SHA256SUMS.txt"]
        (self.output/"SHA256SUMS.txt").write_text("".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(files)),"utf8")

    def observe(self,browser,url,**kwargs):
        context,page=self.page(browser,url,**kwargs)
        context.add_init_script(TRACE)
        return context,page

def wire_path(page,url,path):
    # Use the active path exactly as the production client does. Windows
    # Path.resolve may normalize the filesystem path casing/short aliases.
    actual=state(page,url)[0]["path"]
    assert Path(actual).resolve()==path.resolve()
    return actual


def surface(page,url,path,planet):
    response=page.request.get(url+"/api/v2/surface",params={"path":wire_path(page,url,path),"planetId":planet["id"]})
    assert response.ok,(response.status,response.json())
    result=response.json()
    assert result["planetId"]==planet["id"] and isinstance(result["plots"],list)
    assert len({p["id"] for p in result["plots"]})==len(result["plots"])
    return result


def get_plot(snapshot,note_id):
    matches=[p for p in snapshot["plots"] if p["noteId"]==note_id]
    assert len(matches)==1,(note_id,snapshot["plots"])
    return matches[0]


def session_headers(page,url):
    return {"Origin":url,"X-Session":ok(page.request.get(url+"/api/session"))["token"]}


def commit_proposal(page,url,name,payload):
    # Explicit actual production preview/confirm commands, not DB placement or
    # a scene fixture. The exact input is synthetic and the approval is scoped
    # to this test-only workspace. Never persist the session or preview token.
    headers=session_headers(page,url)
    preview=ok(page.request.post(url+"/api/v2/surface/"+name+"-preview",data=payload,headers=headers))
    assert preview.get("previewToken")
    final=ok(page.request.post(url+"/api/v2/surface/"+name,
                     data={**payload,"previewToken":preview["previewToken"]},headers=headers))
    return final


def place(page,evidence,url,path,planet,note):
    before=surface(page,url,path,planet)
    reader=read_note_marker(page,note,note["body"].split("\n")[-1])
    actions=reader.get_by_test_id("v2r-note-plot-actions")
    expect(actions).to_be_visible(timeout=18000)
    actions.get_by_label("所属星球").select_option(planet["id"])
    # Preview and confirmation are real user actions; preview must not write.
    digest=workspace_digest(path)
    with page.expect_response(response_is("POST","/api/v2/surface/place-preview")) as preview:
        button(actions,"预览收录知识").click()
    result=ok(preview.value)
    assert result.get("previewToken")
    expect(button(actions,"确认收录知识")).to_be_visible()
    assert workspace_digest(path)==digest,"surface preview mutated data"
    with page.expect_response(response_is("POST","/api/v2/surface/place")) as saved:
        button(actions,"确认收录知识").click()
    ok(saved.value)
    after=surface(page,url,path,planet)
    p=get_plot(after,note["id"])
    assert p["status"]=="pending" and p["stage"]==0 and p["knowledgeId"]!=note["id"]
    assert p["id"] not in {r["id"] for r in before["plots"]}
    assert p["planetId"]==planet["id"]
    evidence.mark("explicit_formal_placement",plot=p,oldCount=len(before["plots"]),newCount=len(after["plots"]))
    close_workbench_reader(page)
    return p


def synthetic_historical_verification(page,evidence,url,path,plot):
    """Import *historical fixture evidence*, explicitly not a live verification.

    The task is created by the real domain API and attached to the actual stable
    formal knowledge identity. The existing verification record format holds a
    synthetic high-confidence independent pass. This models imported historic
    verified state only; we do not call or mock the model, award DP, or claim
    that fictitious learning occurred. No domain product code is bypassed for
    plot calculation, placement, editing, rendering, or state reads.
    """
    criterion={"dimension":"理解","standard":"能独立说明测试材料的机制"}
    request={"core":False,"body_id":plot["knowledgeId"],"source":"学习日志",
             "evidence":"B3 QA synthetic historical proof fixture; not a real graded result",
             "scope":plot["name"],"difficulty":"普通知识学习",
             "output":"B3 QA 合成核验历史","criteria":[criterion]}
    rsp=page.request.post(url+"/api/v1/tasks",params={"path":wire_path(page,url,path)},
                               data=request,headers={**session_headers(page,url),"Content-Type":"application/json"})
    assert rsp.ok,(rsp.status,rsp.json())
    task=rsp.json()
    assert task["body_id"]==plot["knowledgeId"],task
    historic={"revision":1,"count":0,"current":None,"history":[
        {"index":0,"question":"说明此合成材料标注的机制。","answer":"B3 QA synthetic historic answer",
         "mode":"独立","score":4,"reason":"B3 QA synthetic fixture only, no model called",
         "confidence":"high","critical_error":False,"sufficient":True,"passed":True,
         "at":"2026-12-01T00:00:00+00:00"}]}
    db_path=path/"database"/"cognisphere.db"
    # This is the actual temporary managed DB only. No skip of verification
    # logic is exposed to production; arbitrary test writes are not shipped.
    with sqlite3.connect(db_path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS verification (task TEXT PRIMARY KEY, revision INTEGER, state TEXT)")
        db.execute("INSERT INTO verification(task,revision,state) VALUES(?,?,?)",
                   (task["id"],historic["revision"],json.dumps(historic,ensure_ascii=False)))
    evidence.mark("explicit_synthetic_imported_historical_verification",task=task,verification=historic,
                  modelCalled=False,liveGradingClaim=False)
    return task["id"]


def workspace_dump(path):
    db_path=path/"database"/"cognisphere.db"
    with closing(sqlite3.connect(db_path.as_uri()+"?mode=ro",uri=True)) as db:
        sql=list(db.iterdump())
    notes=[f"{f.relative_to(path).as_posix()} {sha256(f.read_bytes()).hexdigest()}" for f in sorted((path/"knowledge").rglob("*.md"))]
    return sql+["-- original markdown SHA256 --"]+notes


def table_snapshots(path):
    # Compare every SQLite table independently, including learning, rewards,
    # settings and historical records. No hidden exclude list.
    db_path=path/"database"/"cognisphere.db"
    with closing(sqlite3.connect(db_path.as_uri()+"?mode=ro",uri=True)) as db:
        result={}
        for name,sql in db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' ORDER BY name"):
            ident='"'+name.replace('"','""')+'"'
            rows=db.execute("SELECT * FROM "+ident).fetchall()
            result[name]=sha256(repr((sql,rows)).encode("utf8")).hexdigest()
        return result


def stable_plot_projection(plot):
    """Everything defining object identity, placement and recipe, but not title."""
    return {k:plot.get(k) for k in ("id","knowledgeId","noteId","sourceNoteId","noteIds","planetId",
           "regionId","cityId","districtId","x","z","recipe","scale")}


def plot_layout(snapshot):
    return {p["id"]:stable_plot_projection(p) for p in snapshot["plots"]}


def strict_read_only(evidence,path,digest,start_net,tag):
    assert workspace_digest(path)==digest,("actual DB/Markdown changed during read-only phase",tag)
    attempts=[q for q in evidence.network[start_net:] if q["path"].startswith("/api/") and q["method"] not in {"GET","HEAD"}]
    assert not attempts,(tag,attempts)
    evidence.mark("read_only_storage_verified",tag=tag,workspaceDigest=digest,mutatingRequests=0)


def rename_note(page,note,new_title):
    editor=open_editor(page,note)
    updated=new_title+"\n"+note["body"].split("\n",1)[1]
    editor.get_by_label("Markdown 原文").fill(updated)
    with page.expect_response(response_is("POST","/api/v1/capture")) as saved:
        button(editor,"保存笔记").click()
    row=ok(saved.value)
    assert row["id"]==note["id"] and row["body"]==updated
    close_note_editor(page,editor)
    close_workbench_reader(page)
    return row


def migrate_note_file(path,note):
    # JR102 explicitly covers user-moved Markdown within the owned workspace.
    # We perform the equivalent manual move only inside the synthetic test
    # volume; preserve exact bytes and note_id, not another copy.
    source=[f for f in (path/"knowledge").rglob("*.md") if ("node_id: "+note["id"]) in f.read_text("utf8")]
    assert len(source)==1
    old=source[0]; folder=path/"knowledge"/"B3-migrated"
    folder.mkdir(exist_ok=True)
    target=folder/"renamed-note.md"
    assert target.resolve().is_relative_to((path/"knowledge").resolve()) and not target.exists()
    original=sha256(old.read_bytes()).hexdigest()
    old.rename(target)
    assert sha256(target.read_bytes()).hexdigest()==original and not old.exists()
    return target,original

def stable_href(reader):
    anchor=reader.get_by_role("link",name="稳定笔记链接",exact=True)
    expect(anchor).to_be_visible()
    href=anchor.get_attribute("href")
    assert href and href.startswith("/?") and "workspace=" in href and "note=" in href,href
    return href


def editor_position(editor):
    return editor.get_by_label("Markdown 原文").evaluate(
      "el=>({value:el.value,start:el.selectionStart,end:el.selectionEnd,scroll:el.scrollTop})")


def test_draft_history(page,evidence,path,a,b):
    editor=open_editor(page,a)
    field=editor.get_by_label("Markdown 原文")
    original=a["body"]
    draft=original+"\n\n"+ "\n".join("B3 QA unsaved line "+str(i) for i in range(36))
    field.fill(draft)
    field.press("Control+End")
    field.press("ArrowLeft")
    field.press("ArrowLeft")
    before=editor_position(editor)
    assert before["value"]==draft and before["start"]>100
    digest=workspace_digest(path)
    start_net=len(evidence.network)
    editor.get_by_label("查阅已有笔记").select_option(b["id"])
    button(editor,"打开参考笔记").click()
    reference=page.get_by_test_id("v2r-draft-reference")
    expect(reference).to_contain_text(MARKER_B)
    evidence.shot(page,"draft-opened-reference")
    button(reference,"返回草稿").click()
    expect(reference).to_have_count(0)
    expect(editor).to_be_visible()
    page.wait_for_function("v=>{const el=document.querySelector('dialog[open] textarea');return el&&el.value===v.value&&el.selectionStart===v.start&&el.selectionEnd===v.end&&el.scrollTop===v.scroll}",arg=before,timeout=10000)
    after=editor_position(editor)
    assert before==after,(before,after)
    evidence.shot(page,"restored-unsaved-draft")
    strict_read_only(evidence,path,digest,start_net,"JR102 draft reference navigation")
    evidence.mark("draft-restored",note=a["id"],reference=b["id"],
                  caret=after["start"],selectionEnd=after["end"],scrollTop=after["scroll"],
                  restoredDraftSha256=sha256(draft.encode()).hexdigest())
    close_note_editor(page,editor)
    close_workbench_reader(page)


def expect_cold_stable_link(page,evidence,url,href,note,marker):
    page.goto(url+href,wait_until="domcontentloaded")
    reader=page.locator("[data-v2r-reader]")
    expect(reader).to_have_attribute("data-entity-id",note["id"],timeout=18000)
    expect(reader).to_contain_text(marker)
    assert not reader.get_by_role("button",name="返回草稿",exact=True).is_visible()
    # Actual direct entry, without a fictitious earlier history.
    assert not reader.get_by_role("button",name="返回上一笔记",exact=True).is_visible()
    expect(button(reader,"返回知识工作台")).to_be_visible()
    evidence.mark("cold_link_opened_same_note",note=note["id"],href=href)
    evidence.shot(page,"stable-link-cold-read")
    return reader

def index_plot(page,plot):
    group=page.locator(INDEX)
    expect(group).to_be_visible(timeout=18000)
    locator=group.locator(f'button[data-plot-id="{plot["id"]}"]')
    expect(locator).to_be_visible(timeout=18000)
    return locator


def locate_plot(page,plot,revision=None):
    trigger=index_plot(page,plot)
    prior=read_pose(page)["frame"]
    trigger.click()
    focused=wait_pose(page,lambda p:p is not None and p["frame"]>prior and (revision is None or p.get("landscapeRevision")==revision) and p.get("selectedPlotId")==plot["id"] and
                      plot["id"] in p.get("renderedPlotIds",[]) and p["clearance"]<150,
                      15,name="near real plot locator")
    assert focused["landscapeDraws"]>0
    return focused


def points(page):
    data=page.locator(FLIGHT_CANVAS).get_attribute("data-plot-screen-points")
    return json.loads(data or "[]")


def actual_mesh_pick(page,evidence,plot,tag,unlocked):
    """Use actual projections from the currently rendered camera as a pointer
    coordinate, not an injected raycast result, selecting element or setter."""
    canvas=page.locator(FLIGHT_CANVAS)
    # An actual selected plot may already be focused from the explicit
    # navigation entry. The click below must nonetheless produce a new
    # real mesh intersection receipt; it does not rely on DOM button state.
    canvas.scroll_into_view_if_needed()
    rect=canvas.bounding_box()
    rows=[p for p in points(page) if p["plotId"]==plot["id"]]
    assert rect and len(rows)==1,(rect,rows,points(page))
    target=rows[0]
    assert 0<target["x"]<rect["width"] and 0<target["y"]<rect["height"]
    assert target["state"]==("building" if unlocked else "pending")
    x,y=rect["x"]+target["x"],rect["y"]+target["y"]
    report=None
    last=canvas.get_attribute("data-last-plot-pick")
    # Try the projected center first. Adjacent pixels are real separate
    # user clicks in case the center is a gap between physical components.
    attempts=[]
    for dx,dy in ((0,0),(0,-4),(3,0),(-3,0),(0,5),(0,-9),(7,-4)):
        if not (rect["x"]<x+dx<rect["x"]+rect["width"] and rect["y"]<y+dy<rect["y"]+rect["height"]):
            continue
        attempts.append({"x":x+dx,"y":y+dy})
        page.mouse.click(x+dx,y+dy)
        page.wait_for_timeout(180)
        raw=canvas.get_attribute("data-last-plot-pick")
        if not raw or raw==last: continue
        hit=json.loads(raw)
        if hit.get("plotId")!=plot["id"]: continue
        if unlocked and not (hit.get("buildingId") and hit.get("instanceId") is not None):
            # Prioritize a real instanced/merged architectural part rather
            # than the auxiliary plot boundary.
            continue
        report=hit
        break
    assert report and report["knowledgeId"]==plot["knowledgeId"],("no actual ray hit",plot,points(page),attempts,canvas.get_attribute("data-last-plot-pick"))
    assert report["state"]==("building" if unlocked else "pending")
    assert bool(report.get("buildingId"))==unlocked,report
    assert math.isfinite(report["distance"]) and report["distance"]>0
    assert len(report["point"])==3 and all(math.isfinite(v) for v in report["point"])
    assert report["mesh"] not in ("",None)
    details=page.locator(DETAILS)
    expect(details).to_be_visible()
    expect(details).to_have_attribute("data-selection-source","ray")
    expect(details).to_have_attribute("data-plot-id",plot["id"])
    actual=read_pose(page)
    assert actual["selectedPlotId"]==plot["id"] and actual["landscapeDraws"]>0
    assert plot["id"] in actual["renderedPlotIds"]
    trace=page.evaluate("window.__b2QA")
    assert any(t["type"]=="pointerup" and t["trusted"] for t in trace["input"])
    evidence.mark("actual_canvas_geometry_pick",tag=tag,hit=report,screenPoint=target,attempts=attempts,
                  actualPose=actual)
    canvas.screenshot(path=evidence.output/(tag+"-actual-mesh.png"),timeout=20000)
    details.scroll_into_view_if_needed()
    evidence.shot(page,tag+"-actual-mesh-pick")
    return report, actual


def eye_pose(p):
    return {k:p[k] for k in ("position","quaternion","forward","up","target","normal","heading","pitch","selectedPlotId")}


def compare_eye(a,b,tolerance=1e-6):
    error=0.
    for k in ("position","quaternion","forward","up","target","normal","heading"):
        error=max(error,math.dist(a[k],b[k]))
    error=max(error,abs(a["pitch"]-b["pitch"]))
    assert a["selectedPlotId"]==b["selectedPlotId"]
    assert error<=tolerance,(error,a,b)
    return error


def focus_read(page,evidence,plot,marker):
    details=page.locator(DETAILS)
    expect(details).to_contain_text(marker)
    pre=read_pose(page)
    button(details,"专注阅读").click()
    reader=page.locator(READER)
    expect(reader).to_be_visible()
    expect(reader).to_contain_text(marker)
    count=graphics(page)["draws"]
    page.wait_for_timeout(400)
    settled=graphics(page)["draws"]
    # Wait for UI layout effects then test true absence of idle/blocked motion
    # rendering, not just Frame callbacks that might still draw.
    page.keyboard.press("w")
    page.wait_for_timeout(800)
    assert graphics(page)["draws"]==settled==count,("GPU draws continued during focused reading",count,settled,graphics(page))
    evidence.shot(page,"focused-reader-paused-draws")
    button(reader,"返回建筑详情").click()
    expect(reader).to_have_count(0)
    expect(details).to_be_visible()
    restored=wait_pose(page,lambda p:p["selectedPlotId"]==plot["id"] and p["frame"]>pre["frame"],10,name="restored camera redraw")
    error=compare_eye(pre,restored)
    evidence.mark("focused_read_exact_return",restoredEyeError=error,pre=eye_pose(pre),restored=eye_pose(restored),drawsWhileReading=0)
    evidence.shot(page,"returned-exact-building-focus")


def move_plot(page,evidence,url,path,planet,plot,other):
    details=page.locator(DETAILS)
    # Secondary action, product labels finalized with stream.
    button(details,"调整地块位置").click()
    dialog=page.get_by_test_id("v2r-plot-move")
    expect(dialog).to_be_visible()
    x=dialog.get_by_label("横向位置 X (m)")
    z=dialog.get_by_label("纵向位置 Z (m)")
    assert float(x.input_value())==plot["x"] and float(z.input_value())==plot["z"]
    before=surface(page,url,path,planet)
    base=workspace_digest(path)
    # Negative: attempting occupied site must reject without mutation.
    x.fill(str(other["x"])); z.fill(str(other["z"]))
    with page.expect_response(response_is("POST","/api/v2/surface/move-preview")) as denied:
        button(dialog,"预览移动").click()
    assert denied.value.status>=400
    expect(dialog.get_by_role("alert")).to_be_visible()
    assert workspace_digest(path)==base and surface(page,url,path,planet)==before
    evidence.shot(page,"blocked-occupied-site")
    # Creator explicitly adjusts one landmark into a second real geographic
    # region/city. This exercises durable region/city expansion, not merely
    # relabeling two identical single-city viewports; neighbors remain fixed.
    valid=None
    for dx,dz in ((1360,-126),(-1360,-126),(1400,-140),(-1400,-140)):
        nx,nz=plot["x"]+dx,plot["z"]+dz
        if -1600<=nx<=1600 and -1600<=nz<=-40 and all(max(abs(nx-p["x"]),abs(nz-p["z"]))>=28
               for p in before["plots"] if p["id"]!=plot["id"]):
            valid=(nx,nz);break
    assert valid
    x.fill(str(valid[0]));z.fill(str(valid[1]))
    with page.expect_response(response_is("POST","/api/v2/surface/move-preview")) as preview:
        button(dialog,"预览移动").click()
    receipt=ok(preview.value)
    assert receipt["after"]["x"]==valid[0] and receipt["after"]["z"]==valid[1]
    assert workspace_digest(path)==base
    evidence.shot(page,"preview-manual-move")
    with page.expect_response(response_is("POST","/api/v2/surface/move")) as approved:
        button(dialog,"确认移动").click()
    ok(approved.value)
    expect(dialog).to_have_count(0)
    after=surface(page,url,path,planet)
    moved=get_plot(after,plot["noteId"])
    assert (moved["x"],moved["z"])==valid
    assert moved["regionId"]!=plot["regionId"] and moved["cityId"]!=plot["cityId"]
    assert len({p["regionId"] for p in after["plots"]})>=2 and len({p["cityId"] for p in after["plots"]})>=2
    allowed={"x","z","regionId","cityId","districtId"}
    assert all(v==stable_plot_projection(moved)[k] for k,v in stable_plot_projection(plot).items() if k not in allowed)
    assert all(p==get_plot(after,p["noteId"]) for p in before["plots"] if p["id"]!=plot["id"])
    evidence.mark("manual_placement_confirmed",old=stable_plot_projection(plot),new=stable_plot_projection(moved),
                  sameAllOtherPlots=True,negativeRejectedStatus=denied.value.status,regionCount=len({p["regionId"] for p in after["plots"]}),cityCount=len({p["cityId"] for p in after["plots"]}))
    evidence.shot(page,"moved-user-plot")
    return moved

def change_appearance(page,evidence,url,path,planet,plot,before_hit):
    """Secondary UI style/scale edit: cancel a real preview, then separately
    confirm the same intended limited style and scale, without granting learning.
    """
    details=page.locator(DETAILS)
    dialog=page.get_by_test_id("v2r-plot-move")
    old=surface(page,url,path,planet)
    baseline=workspace_digest(path)
    before_tables=table_snapshots(path)
    old_style=plot["recipe"]["style"]
    new_style=next(style for style in ("copper","jade","slate") if style!=old_style)
    new_scale=1.2 if abs(plot.get("scale",1)-1.2)>.001 else .8
    for accept in (False,True):
        button(details,"调整地块位置").click()
        expect(dialog).to_be_visible()
        dialog.get_by_text("外观调整（可选）",exact=True).click()
        dialog.get_by_label("外观风格").select_option(new_style)
        dialog.get_by_label("建筑比例").fill(str(new_scale))
        with page.expect_response(response_is("POST","/api/v2/surface/appearance-preview")) as preview:
            button(dialog,"预览外观").click()
        receipt=ok(preview.value)
        assert receipt["before"]["recipe"]["style"]==old_style
        assert receipt["after"]["recipe"]["style"]==new_style
        assert receipt["after"]["scale"]==new_scale
        assert workspace_digest(path)==baseline and surface(page,url,path,planet)==old
        evidence.shot(page,"appearance-preview-"+("confirm" if accept else "cancel"))
        if not accept:
            button(dialog,"取消").click()
            expect(dialog).to_have_count(0)
            assert workspace_digest(path)==baseline and surface(page,url,path,planet)==old
            evidence.mark("appearance_preview_cancel_no_write",plotId=plot["id"],style=old_style,scale=plot.get("scale",1))
        else:
            with page.expect_response(response_is("POST","/api/v2/surface/appearance")) as saved:
                button(dialog,"确认外观").click()
            ok(saved.value)
            expect(dialog).to_have_count(0)
    actual=surface(page,url,path,planet)
    after_tables=table_snapshots(path)
    changed_tables={k for k in before_tables.keys()|after_tables.keys() if before_tables.get(k)!=after_tables.get(k)}
    assert changed_tables=={"surface_knowledge_layout","surface_knowledge_history"},changed_tables
    saved=get_plot(actual,plot["noteId"])
    assert saved["recipe"]["style"]==new_style and saved["scale"]==new_scale
    allowed={"recipe","scale"}
    assert all(v==saved[k] for k,v in plot.items() if k not in allowed),(plot,saved)
    assert all(saved["recipe"][k]==v for k,v in plot["recipe"].items() if k!="style")
    assert old["links"]==actual["links"]
    assert all(p==get_plot(actual,p["noteId"]) for p in old["plots"] if p["id"]!=saved["id"])
    locate_plot(page,saved,actual["revision"])
    hit,real=actual_mesh_pick(page,evidence,saved,"appearance-confirmed-actual",True)
    assert hit["knowledgeId"]==before_hit["knowledgeId"] and hit["buildingId"]==before_hit["buildingId"]
    assert math.dist(hit["position"],before_hit["position"])<1e-6
    color={"jade":"396e75","copper":"af875d","slate":"38505a"}
    assert before_hit["visualStyle"]==old_style and hit["visualStyle"]==new_style
    assert color[old_style] in before_hit["geometryPalette"] and color[new_style] in hit["geometryPalette"]
    assert before_hit["geometryPalette"]!=hit["geometryPalette"]
    assert max(abs(v-plot.get("scale",1)) for v in before_hit["geometryWorldScale"])<1e-5
    assert max(abs(v-new_scale) for v in hit["geometryWorldScale"])<1e-5
    evidence.mark("secondary_appearance_confirmed",oldStyle=old_style,newStyle=new_style,
                  oldScale=plot.get("scale",1),newScale=new_scale,actualBefore=before_hit,actualAfter=hit,
                  sameEvidenceAndIdentity=True,changedTables=sorted(changed_tables))
    write_json(evidence.output/"after-appearance-confirm.json",actual)
    return saved,hit,actual


def check_duplicate_projection(page,evidence,url,path,planet,note):
    digest=workspace_digest(path)
    before=surface(page,url,path,planet)
    body={"path":wire_path(page,url,path),"planetId":planet["id"],"noteId":note["id"],"name":"禁止重复建房的负控"}
    rsp=page.request.post(url+"/api/v2/surface/place-preview",data=body,headers=session_headers(page,url))
    assert rsp.status==409,("duplicate formal placement did not return domain rejection",rsp.status,rsp.json())
    assert workspace_digest(path)==digest and surface(page,url,path,planet)==before
    evidence.mark("duplicate_formal_placement_negative",noteId=note["id"],http=rsp.status,plots=len(before["plots"]))


def check_group_and_related(page,evidence,main,related,unrelated,edge):
    index=page.locator(INDEX)
    expect(index).to_be_visible(timeout=15000)
    index.get_by_label("地区",exact=True).select_option(main["regionId"])
    before=read_pose(page)
    button(index,"定位地区").click()
    region=wait_pose(page,lambda p:p["frame"]>before["frame"],12,name="region camera")
    index.get_by_label("城市",exact=True).select_option(main["cityId"])
    button(index,"定位城市").click()
    city=wait_pose(page,lambda p:p["frame"]>region["frame"],12,name="city camera")
    assert city["planetId"]==main["planetId"] and city["worldGenerationId"]==before["worldGenerationId"]
    evidence.mark("real_region_city_navigation",region=main["regionId"],city=main["cityId"],
                  regionPose=eye_pose(region),cityPose=eye_pose(city))
    # Clear filter before selecting unrelated/pending control.
    index.get_by_label("地区",exact=True).select_option("")
    located=locate_plot(page,main)
    hit,actual=actual_mesh_pick(page,evidence,main,"unlocked-main",True)
    expect(page.locator(DETAILS)).to_contain_text(MARKER_A,timeout=12000)
    assert related["id"] in actual["relatedPlotIds"] and unrelated["id"] not in actual["relatedPlotIds"],actual
    assert actual["relatedPlotIds"]==[related["id"]]
    assert actual["relationshipDraws"]>0 and edge["id"] in actual["drawnRelationIds"],("no native relation draw",actual)
    assert "G0-art-revision-1-2" in actual["renderedAssetIds"],actual
    evidence.mark("one_hop_actual_relation",main=main["id"],related=actual["relatedPlotIds"],unrelatedExcluded=True,trace=actual)
    focus_read(page,evidence,main,MARKER_A)
    # Actual back history from ray pick to its previous locator state and then
    # separate pending locator; do not append fictitious home.
    pre_back=read_pose(page)
    button(page.locator(FLIGHT),"返回上一位置").click()
    prev=wait_pose(page,lambda p:p["frame"]>pre_back["frame"] and p["selectedPlotId"]==main["id"],10,name="return prior position")
    back_error=compare_eye(located,prev)
    evidence.mark("real_ray_navigation_back",restoredActualEyeError=back_error,old=eye_pose(located),restored=eye_pose(prev))
    locate_plot(page,unrelated)
    pending,near=actual_mesh_pick(page,evidence,unrelated,"pending-no-complete-building",False)
    assert pending["state"]=="pending" and not pending.get("buildingId")
    expect(page.locator(DETAILS)).to_contain_text(MARKER_PENDING,timeout=12000)
    expect(page.locator(DETAILS)).to_have_attribute("data-plot-state","pending")
    return hit


def leave_flight(page,planet,orbit):
    button(page.locator(FLIGHT),"返回轨道视角").click()
    expect(page.locator(FLIGHT)).to_have_count(0)
    draw(page,planet["id"],[planet["id"]])
    assert compare_camera(orbit,camera_pose(page))<1e-5
    button(scene(page),"返回工作台").click()
    expect(wb(page)).to_be_visible()
    expect(scene(page)).to_have_count(0)
    count=graphics(page)["draws"]
    page.wait_for_timeout(250)
    assert graphics(page)["draws"]==count and graphics(page)["canvases"]==0
    # If actual navigation restores previous scope, return to root via UI,
    # or direct reload on same data to check cold lightweight startup.
    page.reload(wait_until="domcontentloaded")
    no_flight_module_before_optin(page)


def prepare_and_run(browser,evidence,temp):
    port=spare_port()
    root=temp/"data"
    root.mkdir()
    with server(root,port,1) as (url,volume):
        context,page=evidence.observe(browser,url)
        try:
            page.goto(url,wait_until="domcontentloaded")
            uid,path=named_workspace(page,evidence,url,volume)
            evidence.mark("light_default_empty",graphics=no_flight_module_before_optin(page))
            galaxy=create(page,"新建星系",GALAXY,31,47,parent="",evidence=evidence,url=url)
            select(page,galaxy)
            planet=create(page,"新建行星",PLANET,64,55,parent=galaxy["id"],evidence=evidence,url=url)
            select(page,planet)
            moon=create(page,"添加卫星",MOON,27,46,parent=planet["id"],evidence=evidence,url=url)
            assert surface(page,url,path,planet)["plots"]==[]
            page.reload(wait_until="domcontentloaded")
            no_flight_module_before_optin(page)
            # Write actual original notes through the same lightweight UI;
            # A also has a second reading projection and must not duplicate.
            a=capture_note(page,TITLE_A,MARKER_A,planet["id"],extra_projection=moon["id"])
            b=capture_note(page,TITLE_B,MARKER_B,planet["id"])
            pending=capture_note(page,TITLE_PENDING,MARKER_PENDING,planet["id"])
            assert surface(page,url,path,planet)["plots"]==[],"merely capturing/linked notes created buildings"
            assert set(local_notes(page,url))=={a["id"],b["id"],pending["id"]}
            edge=relation(page,a,b)
            test_draft_history(page,evidence,path,a,b)
            evidence.mark("captured_three_original_notes_and_relation",ids=[a["id"],b["id"],pending["id"]],
                          edge=edge,graphics=no_flight_module_before_optin(page))
            place(page,evidence,url,path,planet,a)
            place(page,evidence,url,path,planet,b)
            place(page,evidence,url,path,planet,pending)
            snap=surface(page,url,path,planet)
            pa,pb,pp=[get_plot(snap,n["id"]) for n in (a,b,pending)]
            assert len(snap["plots"])==3 and all(p["stage"]==0 for p in snap["plots"])
            synthetic_historical_verification(page,evidence,url,path,pa)
            synthetic_historical_verification(page,evidence,url,path,pb)
            # A real reload initializes known existing read-side tables on
            # first zoned session, before strict no-mutation freeze.
            page.reload(wait_until="domcontentloaded")
            no_flight_module_before_optin(page)
            snap=surface(page,url,path,planet)
            pa,pb,pp=[get_plot(snap,n["id"]) for n in (a,b,pending)]
            assert pa["stage"]==pb["stage"]==1 and pa["status"]==pb["status"]=="unlocked"
            assert pp["stage"]==0 and pp["status"]=="pending"
            assert set(p["knowledgeId"] for p in snap["plots"])=={pa["knowledgeId"],pb["knowledgeId"],pp["knowledgeId"]}
            assert any({l["node"],l["target"]}=={pa["knowledgeId"],pb["knowledgeId"]} for l in snap["links"])
            assert len([l for l in active_links(page,url) if l["node"]==a["id"] and l["kind"]=="投影"])==2
            check_duplicate_projection(page,evidence,url,path,planet,a)
            # Actual stable link captured from user's visible reader entry.
            reader=read_note_marker(page,a,MARKER_A)
            href=stable_href(reader)
            assert uid in href and a["id"] in href
            evidence.shot(page,"lightweight-original-same-note")
            close_workbench_reader(page)
            no_flight_module_before_optin(page)
            write_json(evidence.output/"before-flight-surface.json",snap)
            before_db=workspace_digest(path)
            start_net=len(evidence.network)
            orbit=actual_orbit(page,evidence,galaxy,planet)
            begin_flight(page,evidence,planet,"first-personal")
            hit1=check_group_and_related(page,evidence,pa,pb,pp,edge)
            strict_read_only(evidence,path,before_db,start_net,"actual flight, relationship and focused reading")
            # Manually move the unlocked primary building after the read-only check.
            locate_plot(page,pa)
            moved=move_plot(page,evidence,url,path,planet,pa,pb)
            updated_snapshot=surface(page,url,path,planet)
            write_json(evidence.output/"after-manual-move.json",updated_snapshot)
            locate_plot(page,moved,updated_snapshot["revision"])
            moved_hit,_=actual_mesh_pick(page,evidence,moved,"manually-moved",True)
            assert moved_hit["plotId"]==hit1["plotId"]
            assert math.dist(moved_hit["position"],hit1["position"])>10
            styled,styled_hit,updated_snapshot=change_appearance(page,evidence,url,path,planet,moved,moved_hit)
            trace=page.evaluate("window.__b2QA")
            write_json(evidence.output/"flight-before-restart-trace.json",trace)
            leave_flight(page,planet,orbit)
            # Explicitly add the neighbor (same user-created planet).
            c=capture_note(page,TITLE_C,MARKER_C,planet["id"])
            nc=place(page,evidence,url,path,planet,c)
            synthetic_historical_verification(page,evidence,url,path,nc)
            # Stable note: rename the original in the genuine editor and move
            # same bytes within local Markdown storage. No copied note.
            a=rename_note(page,a,TITLE_A+"（改名）")
            moved_file,note_hash=migrate_note_file(path,a)
            assert local_notes(page,url)[a["id"]]["body"]==a["body"]
            expected=surface(page,url,path,planet)
            restored=get_plot(expected,a["id"])
            assert stable_plot_projection(restored)==stable_plot_projection(styled)
            assert len(expected["plots"])==4 and state(page,url)[1]==[galaxy,planet,moon]
            assert all(stable_plot_projection(get_plot(expected,p["noteId"]))==stable_plot_projection(p)
                       for p in updated_snapshot["plots"])
            evidence.mark("neighborAddedAndNoteMigrated",original=stable_plot_projection(styled),new=stable_plot_projection(nc),
                          stableHref=href,noteHash=note_hash,sourceFilename=moved_file.name,identitiesStable=True)
            write_json(evidence.output/"pre-restart-surface.json",expected)
            before_restart=workspace_digest(path)
            before_restart_dump=workspace_dump(path)
        finally:
            context.close()
    # Real backend restart, separate browser context, same managed volume.
    with server(root,port,2) as (url,volume):
        context,page=evidence.observe(browser,url)
        try:
            page.goto(url,wait_until="domcontentloaded")
            no_flight_module_before_optin(page)
            assert state(page,url)[1]==[galaxy,planet,moon]
            reopened=surface(page,url,path,planet)
            assert plot_layout(reopened)==plot_layout(expected)
            after_restart_digest=workspace_digest(path)
            if after_restart_digest!=before_restart:
                diff="\n".join(unified_diff(before_restart_dump,workspace_dump(path),fromfile="before",tofile="after"))
                (evidence.output/"restart-exact-sql-diff.txt").write_text(evidence.clean(diff),"utf8")
                assert after_restart_digest==before_restart,("actual restart changed full digest",evidence.clean(diff))
            write_json(evidence.output/"after-restart-surface.json",reopened)
            evidence.mark("real_server_restart_stable",plotLayoutSha256=sha256(json.dumps(plot_layout(reopened),sort_keys=True).encode()).hexdigest(),
                          plotIds=list(plot_layout(reopened)),allOriginalCelestialsUnchanged=True)
            # Cold stable URL must locate the same note with migrated bytes and
            # renamed title, not generate fake 'previous note' history.
            reader=expect_cold_stable_link(page,evidence,url,href,a,MARKER_A)
            expect(reader).to_contain_text(TITLE_A+"（改名）")
            no_flight_module_before_optin(page)
            pre_read=workspace_digest(path)
            start_net=len(evidence.network)
            # Real note -> actual associated plot (without typing an ID),
            # explicit 3D and then flight. The cold reader is a true source,
            # not a synthetic intermediate navigation waypoint.
            actions=reader.get_by_test_id("v2r-note-plot-actions")
            actions.get_by_label("所属星球").select_option(planet["id"])
            button(actions,"查看所属地块").click()
            link=actions.locator(f'[data-plot-id="{restored["id"]}"]')
            expect(link).to_be_visible(timeout=12000)
            button(link,"定位地块 · "+restored["name"]).click()
            draw(page,planet["id"],[planet["id"]])
            orbit=camera_pose(page)
            button(scene(page),"自由飞行").click()
            ready(page,planet["id"])
            index=page.locator(INDEX)
            index.get_by_label("地区",exact=True).select_option(restored["regionId"])
            index.get_by_label("城市",exact=True).select_option(restored["cityId"])
            expect(index.locator(f'button[data-plot-id="{restored["id"]}"]')).to_be_visible()
            expect(index.locator(f'button[data-plot-id="{pb["id"]}"]')).to_have_count(0)
            locate_plot(page,restored,reopened["revision"])
            hit2,_=actual_mesh_pick(page,evidence,restored,"restored-after-restart",True)
            assert hit2["knowledgeId"]==styled_hit["knowledgeId"] and hit2["plotId"]==styled_hit["plotId"]
            assert math.dist(hit2["position"],styled_hit["position"])<1e-6
            assert hit2["buildingId"]==styled_hit["buildingId"]
            assert hit2["visualStyle"]==styled_hit["visualStyle"] and hit2["geometryPalette"]==styled_hit["geometryPalette"]
            assert math.dist(hit2["geometryWorldScale"],styled_hit["geometryWorldScale"])<1e-6
            evidence.mark("actual_render_mesh_position_identical_after_restart",old=styled_hit["position"],new=hit2["position"],
                          meshPositionErrorM=math.dist(hit2["position"],styled_hit["position"]),sameKnowledgeAndBuilding=True,style=hit2["visualStyle"],geometryWorldScale=hit2["geometryWorldScale"],geometryPalette=hit2["geometryPalette"])
            write_json(evidence.output/"flight-after-restart-trace.json",page.evaluate("window.__b2QA"))
            leave_flight(page,planet,orbit)
            strict_read_only(evidence,path,pre_read,start_net,"restarted real geometry and stable navigation")
            # Stable link scope must never return unrelated private contents.
            page.goto(url+href.replace(uid,"b3-wrong-workspace"),wait_until="domcontentloaded")
            denied=page.locator("[data-v2r-reader]")
            expect(denied.get_by_role("alert")).to_contain_text("不属于当前工作区",timeout=18000)
            assert MARKER_A not in denied.inner_text()
            evidence.shot(page,"wrong-workspace-link-denied")
            page.goto(url,wait_until="domcontentloaded")
            no_flight_module_before_optin(page)
            before_fail=workspace_digest(path)
            actual_orbit(page,evidence,galaxy,planet)
            pattern=re.compile(r"/api/v2/surface(?:\?|$)")
            blocked=[]
            def fail_surface(route):
                if route.request.method=="GET":
                    blocked.append(route.request.method)
                    route.abort("failed")
                else:
                    route.fallback()
            page.route(pattern,fail_surface)
            try:
                button(scene(page),"自由飞行").click()
                ready(page,planet["id"])
                expect(page.get_by_text(re.compile("无法读取知识地块"))).to_be_visible(timeout=18000)
                expect(page.locator(INDEX).locator("[data-plot-id]")).to_have_count(0)
                assert blocked and not read_pose(page)["renderedPlotIds"]
                evidence.shot(page,"surface-read-failure-no-fake-buildings")
                button(page.locator(FLIGHT),"返回轨道视角").click()
                button(scene(page),"返回工作台").click()
                expect(wb(page)).to_be_visible()
            finally:
                page.unroute(pattern,fail_surface)
            assert workspace_digest(path)==before_fail
            evidence.mark("explicit_surface_fetch_failure_preserved_original_data_and_no_fabrication",blocked=len(blocked))
            # Delete the test-only migrated Markdown file to exercise JR102.
            # Not a knowledge placement or learning deletion, no real data.
            assert moved_file.is_file() and moved_file.resolve().is_relative_to((path/"knowledge").resolve())
            moved_file.unlink()
            page.goto(url+href,wait_until="domcontentloaded")
            expect(page.locator("[data-v2r-reader]").get_by_role("alert")).to_contain_text("失效",timeout=18000)
            evidence.shot(page,"deleted-stable-reference-warning")
            assert a["id"] not in local_notes(page,url)
            assert len(surface(page,url,path,planet)["plots"])==4
            evidence.mark("removed_test_fixture_file_invalid_link",deletedNoteId=a["id"],noRedirectToArbitraryNote=True)
        finally:
            context.close()
        fallback,page=evidence.observe(browser,url,disabled=True,mode="reduce")
        try:
            page.goto(url,wait_until="domcontentloaded")
            no_flight_module_before_optin(page)
            # The legitimate original note remains readable without WebGL.
            read_note_marker(page,b,MARKER_B)
            no_flight_module_before_optin(page)
            evidence.shot(page,"no-webgl-original-note")
            close_workbench_reader(page)
            select(page,galaxy)
            button(wb(page),"查看三维场景").click()
            expect(scene(page)).to_have_attribute("data-renderer","unavailable",timeout=25000)
            scene(page).locator(f'[data-body-id="{planet["id"]}"]').click()
            expect(flight_button(page)).to_be_disabled()
            assert not any(c["success"] for c in graphics(page)["contexts"]) and not graphics(page)["draws"]
            evidence.shot(page,"no-webgl-no-flight")
            button(scene(page),"返回工作台").click()
            expect(wb(page)).to_be_visible()
        finally:
            fallback.close()
    assert not evidence.external and not evidence.errors,(evidence.external,evidence.errors)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--channel",default="chrome")
    parser.add_argument("--guard-nvidia",action="store_true")
    args=parser.parse_args()
    output=args.output.resolve()
    output.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory(prefix="cognisphere-b3-") as tmp,sync_playwright() as pw:
        temp=Path(tmp)
        evidence=SettlementEvidence(output,temp)
        report={"status":"failed"}
        try:
            report.update(provenance())
            report["boundary"]="B3 actual local personal-workspace settlement/note/plot flows. Historical verification records are explicitly synthetic; no real grading, reward, all-scale performance, B4/G1 or creator approval claimed."
            # B1 source inventory is retained; expand exact source provenance
            # for B3 domain API and archived approved geometry reused at runtime.
            tracked=subprocess.check_output(["git","-c","core.quotepath=false","ls-files","--cached","--others","--exclude-standard","--",
                      "surface_layout.py","verification.py","maintenance.py","qa/b3_browser.py","docs/v2r/evidence/G0-scale/generator",
                      "docs/v2r/evidence/A7/celestial/tidal-walk-far.glb"],cwd=ROOT,encoding="utf8").splitlines()
            report["source_inputs_sha256"].update({f:sha256((ROOT/f).read_bytes()).hexdigest()
                                                        for f in sorted(set(tracked)) if (ROOT/f).is_file()})
            with thermal_guard(args.guard_nvidia,report):
                chrome=pw.chromium.launch(channel=args.channel,args=["--disable-background-networking","--disable-sync","--no-first-run"])
                try:
                    cdp=chrome.new_browser_cdp_session()
                    gpu=cdp.send("SystemInfo.getInfo")["gpu"]
                    report["runtime"]={"browser":chrome.version,"viewport":SIZE,
                        "gpu_devices":[{"device":d.get("deviceString"),"driver":d.get("driverVersion")} for d in gpu["devices"]],
                        "gl_renderer":(gpu.get("auxAttributes") or {}).get("glRenderer")}
                    cdp.detach()
                    assert "swiftshader" not in (report["runtime"]["gl_renderer"] or "").lower()
                    prepare_and_run(chrome,evidence,temp)
                finally:
                    chrome.close()
            report["status"]="passed"
        except Exception as failure:
            report["failure"]={"step":evidence.phase,"kind":type(failure).__name__,"details":evidence.clean(str(failure))}
            raise
        finally:
            evidence.save(report)


if __name__=="__main__":
    main()
