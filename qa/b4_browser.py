"""B4 #89: actual personal cross-domain navigation and shared note references.

All data in real isolated product workspaces is synthetic. No real model, no
private/personal data, no fake route state, pose setter, preview player or
fabricated screenshot. Use one guarded Chrome process only after authorization.
"""
import argparse
from datetime import date,datetime,timezone,timedelta
from hashlib import sha256
import json,math
from pathlib import Path
import re,subprocess,sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import expect,sync_playwright
from b1_browser import (ROOT,server,spare_port,provenance,thermal_guard,graphics,light,
                        named_workspace,create,select,state,ok,workspace_digest,button,wb,scene,draw,elapsed)
from b2_browser import (TRACE,FLIGHT,FLIGHT_CANVAS,flight_button,pose,ready,keys,wait_pose,
                        no_flight_module_before_optin,camera_pose,compare_camera,pointer_drag)
from b3_browser import (SettlementEvidence,capture_note,place,surface,synthetic_historical_verification,
                        actual_orbit,locate_plot,actual_mesh_pick,focus_read,eye_pose,compare_eye,
                        read_pose,stable_plot_projection,local_notes,active_links,session_headers,
                        wire_path,table_snapshots,write_json,response_is,strict_read_only,close_workbench_reader,
                        read_note_marker,open_editor,close_note_editor,stable_href,migrate_note_file,rename_note,
                        test_draft_history,relation,DETAILS,INDEX,READER)

SIZE={"width":1366,"height":768}
LABELS=[("B4 机器学习","机器学习行星"),("B4 数学","线性代数行星"),("B4 概率论","概率论行星")]
TITLES=["矩阵乘法共享唯一原文","线性映射应用记录","概率分布应用记录"]
MARKERS=["B4QA-SHARED：矩阵乘法统一原文，不因建筑引用而复制。",
         "B4QA-LINEAR：真实独立领域应用笔记。",
         "B4QA-PROB：无正式航道目标，允许自由跃迁。"]


def nav_api(page,url,path):
    params={"path":wire_path(page,url,path)}
    response=page.request.get(url+"/api/v2/surface/navigation",params=params)
    assert response.ok,(response.status,response.json())
    data=response.json()
    assert all(k in data for k in ("workspaceId","revision","planets","plots","links","references","routes")),data
    return data


def create_three_domains(page,evidence,url):
    rows=[]
    coords=[(24,40,42,60),(68,25,54,42),(82,75,48,55)]
    for i,(g_name,p_name) in enumerate(LABELS):
        if i:
            page.reload(wait_until="domcontentloaded")
            no_flight_module_before_optin(page)
        gx,gy,px,py=coords[i]
        g=create(page,"新建星系",g_name,gx,gy,parent="",evidence=evidence,url=url)
        select(page,g)
        p=create(page,"新建行星",p_name,px,py,parent=g["id"],evidence=evidence,url=url)
        rows.append((g,p))
    page.reload(wait_until="domcontentloaded")
    no_flight_module_before_optin(page)
    assert state(page,url)[1]==[b for pair in rows for b in pair]
    return rows


def place_referencing(page,evidence,url,path,planet,note,original):
    reader=read_note_marker(page,note,note["body"].split("\n")[-1])
    actions=reader.get_by_test_id("v2r-note-plot-actions")
    expect(actions).to_be_visible(timeout=18000)
    actions.get_by_label("所属星球").select_option(planet["id"])
    actions.get_by_text("收录时可设置知识名称与引用",exact=True).click()
    actions.get_by_label("引用其他笔记").select_option([original["id"]])
    before=workspace_digest(path)
    with page.expect_response(response_is("POST","/api/v2/surface/place-preview")) as response:
        button(actions,"预览收录知识").click()
    preview=ok(response.value)
    assert original["id"] in preview["after"]["noteIds"]
    assert workspace_digest(path)==before
    with page.expect_response(response_is("POST","/api/v2/surface/place")) as confirmed:
        button(actions,"确认收录知识").click()
    result=ok(confirmed.value)
    [plot]=[p for p in result["plots"] if p["noteId"]==note["id"]]
    assert plot["noteIds"]==[note["id"],original["id"]] and plot["knowledgeId"]!=original["id"]
    assert plot["status"]=="pending"
    evidence.mark("authorized_shared_original_reference",plot=plot,originalNoteId=original["id"])
    close_workbench_reader(page)
    return plot


def create_learning_route(page,evidence,url,path,ordered_plots):
    actual_path=wire_path(page,url,path)
    headers={**session_headers(page,url),"Content-Type":"application/json"}
    today=datetime.now(timezone.utc).date()
    body={"types":["考试","知识"],"scope":"B4 实际合成备考路线",
          "deadline":(today+timedelta(days=7)).isoformat(),"budget":"20分钟",
          "outcome":"按实际批准的三知识目标复习（QA synthetic only）",
          "stages":[{"node":p["knowledgeId"],"done":False,"skipped":""} for p in ordered_plots]}
    r=page.request.post(url+"/api/v1/goals",params={"path":actual_path},headers=headers,data=body)
    assert r.ok,(r.status,r.json())
    goal=r.json()
    plan=ok(page.request.get(url+"/api/v1/planner",params={"path":actual_path}))
    task={"title":"B4 跨域备考合成任务","goal":goal["id"],"shared":[],"day":today.isoformat(),"minutes":20,"done":False}
    r=page.request.put(url+"/api/v1/planner",params={"path":actual_path},headers=headers,data={**plan,"tasks":plan["tasks"]+[task]})
    assert r.ok,(r.status,r.json())
    saved=r.json()
    assert task in saved["tasks"]
    nav=nav_api(page,url,path)
    [route]=[route for route in nav["routes"] if route["id"]==goal["id"]]
    assert route["scheduled"] and [s["knowledgeId"] for s in route["steps"]]==[p["knowledgeId"] for p in ordered_plots]
    assert [s["number"] for s in route["steps"]]==[1,2,3]
    evidence.mark("actual_goal_and_plan_created",goal=goal,plannedTask=task,navigationRoute=route)
    return goal,route,saved


def create_noncontiguous_route(page,evidence,url,path,plots,domains):
    """Actual saved goal with completed stages and an explicitly skipped
    preceding prerequisite. Current step 3 is eligible, not itself skipped.
    Omitted stages 1,2,4 must not renumber the remaining visible 3,5,6.
    """
    actual_path=wire_path(page,url,path)
    headers={**session_headers(page,url),"Content-Type":"application/json"}
    today=datetime.now(timezone.utc).date()
    body={"types":["考试"],"scope":"B4 合成备考先修跳过路线",
          "deadline":(today+timedelta(days=7)).isoformat(),"budget":"20分钟","outcome":"QA synthetic prerequisite-order evidence",
          "stages":[{"node":plots[0]["knowledgeId"],"done":True,"skipped":""},
                     {"node":plots[1]["knowledgeId"],"done":False,"skipped":""},
                     {"node":plots[2]["knowledgeId"],"done":False,"skipped":plots[1]["knowledgeId"]},
                     {"node":domains[0][1]["id"],"done":True,"skipped":""},
                     {"node":domains[1][1]["id"],"done":False,"skipped":""},
                     {"node":domains[2][1]["id"],"done":False,"skipped":""}]}
    response=page.request.post(url+"/api/v1/goals",params={"path":actual_path},headers=headers,data=body)
    assert response.ok,(response.status,response.json())
    goal=response.json()
    plan=ok(page.request.get(url+"/api/v1/planner",params={"path":actual_path}))
    task={"title":"B4 非连续编号合成任务","goal":goal["id"],"shared":[],"day":today.isoformat(),"minutes":20,"done":False}
    response=page.request.put(url+"/api/v1/planner",params={"path":actual_path},headers=headers,data={**plan,"tasks":plan["tasks"]+[task]})
    assert response.ok,(response.status,response.json())
    [route]=[r for r in nav_api(page,url,path)["routes"] if r["id"]==goal["id"]]
    assert route["scheduled"] and [r["number"] for r in route["steps"]]==[3,5,6],route
    assert route["steps"][0]["plotId"]==plots[2]["id"] and route["steps"][0]["skipped"]==plots[1]["knowledgeId"]
    assert [r["planetId"] for r in route["steps"]]==[domains[2][1]["id"],domains[1][1]["id"],domains[2][1]["id"]]
    evidence.mark("actual_noncontiguous_plan_created",goal=goal,route=route,scheduledTask=task)
    return route


def shared_identity(nav,original,plots):
    [ref]=[r for r in nav["references"] if r["noteId"]==original["id"]]
    assert ref["ownerKnowledgeId"]==plots[0]["knowledgeId"] and not ref["missing"]
    assert set(ref["plotIds"])=={p["id"] for p in plots},ref
    return ref


def stable_formal(nav):
    return {"plots":{p["id"]:stable_plot_projection(p) for p in nav["plots"]},
            "links":nav["links"],"references":nav["references"],"routes":nav["routes"]}


def prepare(page,evidence,url,volume):
    page.goto(url,wait_until="domcontentloaded")
    uid,path=named_workspace(page,evidence,url,volume)
    no_flight_module_before_optin(page)
    domains=create_three_domains(page,evidence,url)
    notes=[]
    for i,(g,p) in enumerate(domains):
        notes.append(capture_note(page,TITLES[i],MARKERS[i],p["id"]))
    assert set(local_notes(page,url))=={n["id"] for n in notes}
    original=notes[0]
    a=place(page,evidence,url,path,domains[0][1],original)
    b=place_referencing(page,evidence,url,path,domains[1][1],notes[1],original)
    c=place_referencing(page,evidence,url,path,domains[2][1],notes[2],original)
    # Actual user-approved semantic edge is distinct from mere shared note
    # references; C is deliberately unconnected by any formal relationship.
    edge=relation(page,original,notes[1])
    synthetic_historical_verification(page,evidence,url,path,a)
    synthetic_historical_verification(page,evidence,url,path,b)
    synthetic_historical_verification(page,evidence,url,path,c)
    page.reload(wait_until="domcontentloaded")
    no_flight_module_before_optin(page)
    plots=[next(p for p in surface(page,url,path,d[1])["plots"] if p["noteId"]==n["id"]) for d,n in zip(domains,notes)]
    assert all(p["status"]=="unlocked" and p["stage"]==1 and len(p["evidenceTaskIds"])==1 for p in plots)
    assert len({p["evidenceTaskIds"][0] for p in plots})==3
    nav=nav_api(page,url,path)
    ref=shared_identity(nav,original,plots)
    [formal]=[l for l in nav["links"] if l["id"]==edge["id"]]
    assert formal["node"]==a["knowledgeId"] and formal["target"]==b["knowledgeId"]
    assert not any(c["knowledgeId"] in {l["node"],l["target"]} for l in nav["links"]),nav["links"]
    # Existing actual planner service, independent of spatial layout and of the
    # confirmed semantic edge. Intentionally non-database order C,A,B.
    goal,route,plan=create_learning_route(page,evidence,url,path,[plots[2],plots[0],plots[1]])
    sparse=create_noncontiguous_route(page,evidence,url,path,plots,domains)
    evidence.mark("actual_three_galaxies_and_single_shared_note",workspaceId=uid,
                  noteId=original["id"],plotIds=[p["id"] for p in plots],reference=ref,formalEdge=formal)
    return uid,path,domains,notes,plots,edge,goal,route,plan,sparse

def exact_nav_digest(nav):
    return sha256(json.dumps(stable_formal(nav),ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def actual_note_version(page,url,note_id):
    return local_notes(page,url)[note_id]


def test_draft_reference(page,evidence,path,a,b):
    editor=open_editor(page,a)
    field=editor.get_by_label("Markdown 原文")
    draft=a["body"]+"\n\n"+"\n".join(f"B4 unsaved local QA draft line {i}" for i in range(40))
    field.fill(draft)
    field.press("Control+End")
    field.press("ArrowLeft")
    before=field.evaluate("el=>({value:el.value,start:el.selectionStart,end:el.selectionEnd,scroll:el.scrollTop})")
    digest=workspace_digest(path); net=len(evidence.network)
    editor.get_by_label("查阅已有笔记").select_option(b["id"])
    button(editor,"打开参考笔记").click()
    ref=page.get_by_test_id("v2r-draft-reference")
    expect(ref).to_contain_text(MARKERS[1])
    button(ref,"返回草稿").click()
    expect(ref).to_have_count(0)
    page.wait_for_function("v=>{const el=document.querySelector('dialog[open] textarea');return el&&el.value===v.value&&el.selectionStart===v.start&&el.selectionEnd===v.end&&el.scrollTop===v.scroll}",arg=before,timeout=10000)
    evidence.shot(page,"actual-draft-and-caret-restored")
    strict_read_only(evidence,path,digest,net,"JR102 existing unsaved draft reference return")
    evidence.mark("existing_draft_reference_exact_return",originalNoteId=a["id"],referenceId=b["id"],
                  draftSha256=sha256(draft.encode()).hexdigest(),caret=before["start"],scroll=before["scroll"])
    close_note_editor(page,editor)
    close_workbench_reader(page)


NAV="[data-v2r-flight-navigation]"
TRANSFER='[data-testid="v2r-space-transfer"]'
TRANSFER_CANVAS=TRANSFER+" canvas"

def snapshot_flight(page):
    p=read_pose(page)
    index=page.locator(INDEX)
    nav=page.locator(NAV)
    filters={}
    if index.is_visible():
        for label in ("地区","城市","街区","搜索地块"):
            field=index.get_by_label(label,exact=True)
            if field.is_visible():
                filters[label]=field.input_value()
    if nav.is_visible():
        for label in ("搜索自由目的地","自由目的地","学习计划"):
            field=nav.get_by_label(label,exact=True)
            if field.is_visible():filters[label]=field.input_value()
    return {"eye":eye_pose(p),"world":p["worldGenerationId"],"plot":p["selectedPlotId"],
            "filters":filters,"layers":p.get("navigationLayers"),"view":page.locator(FLIGHT).get_attribute("data-flight-view"),
            "route":p.get("learningRouteId"),"navigation":p.get("drawnNavigation"),"pose":p,
            "scrollY":page.evaluate("window.scrollY"),
            "plotListScroll":page.locator(".v2rf-live .v2rf-plot-list").evaluate("el=>el.scrollTop")}


def expect_snapshot(page,original,label):
    assert page.locator(FLIGHT).is_visible()
    # Wait actual native pose/plot/world from restored runtime, not just label.
    last=wait_pose(page,lambda p:p is not None and p["worldGenerationId"]==original["world"] and
                   p["selectedPlotId"]==original["plot"],16,name="actual restored source world/plot")
    expect(page.locator(NAV)).to_be_visible(timeout=12000)
    # Data, actual camera and scrolled origin controls are restored after
    # the accepted destination returns; don't race the next native RAF.
    page.wait_for_timeout(250)
    now=snapshot_flight(page)
    err=compare_eye(original["eye"],now["eye"],1e-5)
    assert now["filters"]==original["filters"] and now["layers"]==original["layers"],(label,original,now)
    assert now["view"]==original["view"] and now["route"]==original["route"]
    return {"cameraError":err,"worldId":now["world"],"plotId":now["plot"],"filters":now["filters"],
            "layers":now["layers"],"view":now["view"]}


def layer_check(page,label,value):
    nav=page.locator(NAV)
    input=nav.get_by_role("checkbox",name=label,exact=True)
    expect(input).to_be_visible(timeout=12000)
    if input.is_checked()!=value:
        input.set_checked(value)
    assert input.is_checked()==value


def stable_draws_during_panel(page,root):
    expect(root).to_be_visible()
    settled=graphics(page)["draws"]
    page.wait_for_timeout(400)
    after=graphics(page)["draws"]
    assert settled==after,("Native GPU draws continued in focused semantic panel",settled,after)
    return after


def view_modes(page,evidence,plot):
    nav=page.locator(NAV)
    expect(nav).to_be_visible(timeout=15000)
    before=snapshot_flight(page)
    for mode,text in (("tree","知识树"),("network","关系网络"),("list","列表")):
        button(nav,text).click()
        root=page.locator(FLIGHT)
        expect(root).to_have_attribute("data-flight-view",mode)
        panel=page.locator(f'[data-v2r-nav-view="{mode}"]')
        expect(panel).to_have_attribute("data-selected-plot-id",plot["id"])
        expect(panel).to_contain_text(plot["name"])
        p=read_pose(page)
        assert p["selectedPlotId"]==plot["id"]
        stable_draws_during_panel(page,panel)
        evidence.shot(page,"actual-view-"+mode)
    button(page.locator('[data-v2r-nav-view="list"]'),"返回建筑详情").click()
    wait_pose(page,lambda p:p["selectedPlotId"]==plot["id"] and p["frame"]>before["pose"]["frame"],12,name="same plot actual view return")
    result=expect_snapshot(page,before,"tree/network/list return")
    evidence.mark("actual_three_projections_same_focus",plotId=plot["id"],views=["知识树","关系网络","列表"],restored=result)
    return result


def source_orbit_and_plot(page,evidence,domain,plot):
    g,p=domain
    orbit=actual_orbit(page,evidence,g,p)
    button(scene(page),"自由飞行").click()
    ready(page,p["id"])
    near=locate_plot(page,plot)
    hit,real=actual_mesh_pick(page,evidence,plot,"b4-source",True)
    assert near["worldGenerationId"]==real["worldGenerationId"]
    return orbit,hit


def shared_note_in_building(page,evidence,plot,original,version,tag):
    """Open same canonical source from an actual selected building. The route
    context remains plot-specific while the note's stable identity is shared.
    """
    detail=page.locator(DETAILS)
    expect(detail).to_have_attribute("data-plot-id",plot["id"])
    before=read_pose(page)
    if plot["noteId"]==original["id"]:
        expect(detail).to_contain_text(MARKERS[0],timeout=12000)
        button(detail,"专注阅读").click()
        reader=page.locator(READER)
    else:
        # The product lists authorized references from the real plot, not a
        # search by title. Stable original ID is mandatory in the result.
        target=page.locator(NAV).locator(f'button[data-reference-note-id="{original["id"]}"]')
        expect(target).to_be_visible(timeout=12000)
        target.click()
        reader=page.locator(READER)
    expect(reader).to_be_visible(timeout=12000)
    expect(reader).to_have_attribute("data-note-id",original["id"])
    expect(reader).to_contain_text(MARKERS[0])
    stable_draws_during_panel(page,reader)
    evidence.shot(page,tag+"-same-original-reader")
    body=reader.locator("pre").inner_text()
    assert body==version["body"],(body,version["body"])
    button(reader,"返回建筑详情").click()
    expect(reader).to_have_count(0)
    after=wait_pose(page,lambda q:q["selectedPlotId"]==plot["id"] and q["frame"]>before["frame"],12,name="shared note same-plot return")
    assert compare_eye(before,after,1e-5)<1e-5
    evidence.mark("shared_note_from_actual_building",entryPlotId=plot["id"],entryKnowledgeId=plot["knowledgeId"],
                  actualNoteId=original["id"],source=version["source"],version=version["expected_version"],
                  rawBodySha256=sha256(body.encode()).hexdigest(),restoredCamera=True)
    return version["expected_version"]

def desk(page):
    return page.get_by_test_id("v2r-navigation-desk")


def open_desk(page):
    if not desk(page).is_visible():
        button(wb(page),"导航与路径").click()
    expect(desk(page)).to_be_visible(timeout=15000)
    return desk(page)


def desk_select(page,plot):
    root=open_desk(page)
    root.get_by_label("筛选知识").fill("")
    root.locator(f'[data-nav-plot-id="{plot["id"]}"]').click()
    expect(root).to_have_attribute("data-selected-plot",plot["id"])
    expect(root).to_have_attribute("data-selected-knowledge",plot["knowledgeId"])
    expect(root).to_have_attribute("data-selected-note",plot["noteId"])
    return root


def desk_snapshot(root):
    return {"plot":root.get_attribute("data-selected-plot"),"knowledge":root.get_attribute("data-selected-knowledge"),
            "note":root.get_attribute("data-selected-note"),"mode":root.get_attribute("data-nav-mode"),
            "query":root.get_by_label("筛选知识").input_value(),"activeRoute":root.get_by_label("活跃学习目标").input_value()}


def desk_shared_reader(page,evidence,plot,original,version,tag):
    root=desk_select(page,plot)
    selected=root.get_by_test_id("v2r-nav-selection")
    ref=selected.locator(f'[data-reference-id="{original["id"]}"]')
    expect(ref).to_be_visible()
    before=desk_snapshot(root)
    scroll=page.evaluate("window.scrollY")
    ref.get_by_role("button",name=re.compile("^打开原始笔记")).click()
    reader=page.locator("[data-v2r-reader]")
    expect(reader).to_have_attribute("data-entity-id",original["id"],timeout=15000)
    expect(reader).to_have_attribute("data-knowledge-plot-context",plot["id"])
    expect(reader).to_contain_text(MARKERS[0])
    assert reader.locator("pre").inner_text()==version["body"]
    evidence.shot(page,tag+"-same-canonical-note")
    # Return to actual prior desk context, with the original plot and mode.
    button(reader,"返回导航与路径").click()
    expect(root).to_be_visible(timeout=12000)
    assert desk_snapshot(root)==before,(before,desk_snapshot(root))
    evidence.mark("lightweight_same_original_entry",entryPlotId=plot["id"],entryKnowledgeId=plot["knowledgeId"],
                  noteId=original["id"],version=version["expected_version"],source=version["source"],
                  sameOriginalHash=sha256(version["body"].encode()).hexdigest(),deskRestored=before,originalScroll=scroll)
    return root


def check_desk(page,evidence,url,path,plots,original,route,edge,sparse):
    root=desk_select(page,plots[0])
    root.get_by_label("筛选知识").fill("矩阵")
    for mode,text in (("tree","知识树"),("network","关系网络"),("list","列表")):
        button(root,text).click()
        expect(root).to_have_attribute("data-nav-mode",mode)
        expect(root).to_have_attribute("data-selected-plot",plots[0]["id"])
        expect(root.get_by_label("筛选知识")).to_have_value("矩阵")
        expect(root.get_by_test_id("v2r-nav-selection")).to_contain_text(plots[0]["name"])
        if mode=="network":
            graph=root.get_by_role("img",name="正式知识关系网络")
            expect(graph).to_be_visible(timeout=10000)
            line=graph.locator(f'[data-relation-id="{edge["id"]}"]')
            expect(line).to_have_count(1)
            assert line.get_attribute("marker-end")
            expect(line).to_have_attribute("data-source-knowledge",plots[0]["knowledgeId"])
            expect(line).to_have_attribute("data-target-knowledge",plots[1]["knowledgeId"])
            node=graph.locator(f'[data-knowledge-id="{plots[0]["knowledgeId"]}"][data-plot-id="{plots[0]["id"]}"]')
            expect(node).to_have_count(1)
            expect(node).to_have_attribute("aria-pressed","true")
            target=graph.locator(f'[data-knowledge-id="{plots[1]["knowledgeId"]}"][data-plot-id="{plots[1]["id"]}"]')
            expect(target).to_have_attribute("data-context-only","true")
            target.click()
            expect(root).to_have_attribute("data-selected-plot",plots[1]["id"])
            button(root,"返回上一处").click()
            expect(root).to_have_attribute("data-selected-plot",plots[0]["id"])
            expect(root.get_by_label("筛选知识")).to_have_value("矩阵")
        evidence.shot(page,"light-"+mode)
    root.get_by_label("筛选知识").fill("")
    button(root,"关系网络").click()
    original_snapshot=desk_snapshot(root)
    button(root,"沿正式关系查看 · "+plots[1]["name"]).click()
    expect(root).to_have_attribute("data-selected-plot",plots[1]["id"])
    button(root,"返回上一处").click()
    assert desk_snapshot(root)==original_snapshot
    root.get_by_label("活跃学习目标").select_option(route["id"])
    section=root.get_by_role("region",name="学习顺序")
    # Some builds expose the literal aria-label on a section.
    expect(section).to_contain_text("已排入计划")
    for i,p in enumerate([plots[2],plots[0],plots[1]],1):
        expect(section.locator(f'li[value="{i}"]')).to_contain_text(p["name"])
    evidence.shot(page,"light-real-plan-ordered")
    button(section,"退出学习聚焦").click()
    expect(root.get_by_label("活跃学习目标")).to_have_value("")
    assert root.get_attribute("data-selected-plot")==plots[0]["id"]
    root.get_by_label("活跃学习目标").select_option(sparse["id"])
    sparse_steps=section.locator("li")
    assert sparse_steps.count()==3
    assert [sparse_steps.nth(i).get_attribute("value") for i in range(3)]==["3","5","6"]
    expect(sparse_steps.nth(0)).to_contain_text(plots[2]["name"])
    active_step=button(sparse_steps.nth(0),"查看阶段 3")
    expect(active_step).to_be_enabled()
    active_step.click()
    expect(root).to_have_attribute("data-selected-plot",plots[2]["id"])
    button(root,"返回上一处").click()
    expect(root).to_have_attribute("data-selected-plot",plots[0]["id"])
    evidence.shot(page,"light-sparse-original-ordinals")
    button(section,"退出学习聚焦").click()
    actual=actual_note_version(page,url,original["id"])
    for i,p in enumerate(plots):
        desk_shared_reader(page,evidence,p,original,actual,"light-entry-"+str(i+1))
    evidence.mark("lightweight_all_views_and_actual_learning_plan",graphics=no_flight_module_before_optin(page),
                  originalNoteId=original["id"],routeId=route["id"],routeOrder=[s["knowledgeId"] for s in route["steps"]])
    return root


def detach_single_reference(page,evidence,url,path,plots,original):
    root=desk_select(page,plots[2])
    selected=root.get_by_test_id("v2r-nav-selection")
    ref=selected.locator(f'[data-reference-id="{original["id"]}"]')
    expect(ref).to_be_visible()
    before=nav_api(page,url,path)
    note_before=local_notes(page,url)
    tables=table_snapshots(path)
    base=workspace_digest(path)
    # Preview-cancel proves no write; a separate explicit confirm removes
    # only this one authorized reference, preserving formal identity.
    for accept in (False,True):
        with page.expect_response(response_is("POST","/api/v2/surface/reference-preview")) as response:
            ref.get_by_role("button",name=re.compile("^预览解除引用")).click()
        receipt=ok(response.value)
        assert original["id"] in receipt["before"]["noteIds"] and original["id"] not in receipt["after"]["noteIds"]
        assert workspace_digest(path)==base
        preview=root.get_by_test_id("v2r-reference-preview")
        expect(preview).to_be_visible()
        evidence.shot(page,"detach-reference-preview-"+("confirm" if accept else "cancel"))
        if not accept:
            button(preview,"取消预览").click()
            expect(preview).to_have_count(0)
            assert workspace_digest(path)==base
        else:
            with page.expect_response(response_is("POST","/api/v2/surface/reference")) as confirmed:
                button(preview,"确认解除引用").click()
            ok(confirmed.value)
            expect(preview).to_have_count(0)
            expect(ref).to_have_count(0)
    after=nav_api(page,url,path)
    [remaining]=[r for r in after["references"] if r["noteId"]==original["id"]]
    assert set(remaining["plotIds"])=={plots[0]["id"],plots[1]["id"]}
    assert remaining["ownerKnowledgeId"]==plots[0]["knowledgeId"]
    assert local_notes(page,url)==note_before and after["links"]==before["links"] and after["routes"]==before["routes"]
    before_plots={p["id"]:p for p in before["plots"]}
    for p in after["plots"]:
        old=before_plots[p["id"]]
        if p["id"]==plots[2]["id"]:
            assert p["noteIds"]==[old["noteId"]]
            assert all(p[k]==v for k,v in old.items() if k not in {"noteIds","noteRefs"})
        else:
            assert p==old
    changed_tables={k for k,v in table_snapshots(path).items() if tables.get(k)!=v}
    assert changed_tables=={"surface_knowledge_layout","surface_knowledge_history"},changed_tables
    evidence.mark("single_reference_detached_original_and_learning_unchanged",note=original["id"],removedPlot=plots[2]["id"],
                  remaining=remaining,changedTables=sorted(changed_tables),originalVersion=note_before[original["id"]]["expected_version"])
    evidence.shot(page,"detached-one-only")
    # Confirm actual surviving entries show exactly same original and version.
    for i,plot in enumerate(plots[:2]):
        desk_shared_reader(page,evidence,plot,original,note_before[original["id"]],"after-detach-entry-"+str(i+1))
    return after

TRANSFER_TRACE=r"""
(() => {
  const out=window.__b4RouteQA={frames:[],clicks:[]};
  const ids=new WeakMap(); let next=1;
  function observe(el) {
    if(!(el instanceof HTMLCanvasElement))return;
    const root=el.closest('[data-testid="v2r-space-transfer"]');
    if(!root)return;
    const progress=Number(el.getAttribute('data-route-progress'));
    if(!el.hasAttribute('data-route-progress')||!Number.isFinite(progress))return;
    try {
      if(!ids.has(el))ids.set(el,next++);
      const row={runtime:ids.get(el),at:performance.now(),
        kind:root.dataset.routeKind,routeId:root.dataset.routeId,
        origin:root.dataset.sourcePlanet,destination:root.dataset.targetPlanet,
        source:JSON.parse(root.dataset.sourcePosition),
        target:JSON.parse(root.dataset.targetPosition),
        progress,position:JSON.parse(el.dataset.routePosition),camera:JSON.parse(el.dataset.cameraPosition),
        drawn:JSON.parse(el.dataset.routeDrawn),nativeDraws:window.__b1Graphics?.draws,
        buffer:[el.width,el.height]};
      const last=out.frames[out.frames.length-1];
      if(!last||last.runtime!==row.runtime||last.progress!==row.progress)out.frames.push(row);
    }catch{}
  }
  const o=new MutationObserver(rows=>{
    for(const change of rows){
      if(change.type==='attributes')observe(change.target);
      for(const el of change.addedNodes||[]){if(el instanceof Element){observe(el);el.querySelectorAll('canvas').forEach(observe)}}
    }
  });
  o.observe(document,{subtree:true,childList:true,attributes:true,attributeFilter:['data-route-progress','data-route-position','data-route-drawn','data-camera-position']});
  addEventListener('click',e=>{
    const el=e.target instanceof Element?e.target.closest('button'):null;
    if(el)out.clicks.push({at:performance.now(),trusted:e.isTrusted,label:el.textContent?.trim().slice(0,100),kind:el.dataset.routeKind,routeId:el.dataset.routeId,targetPlot:el.dataset.targetPlotId,scrollY:window.scrollY,plotListScroll:document.querySelector(".v2rf-live .v2rf-plot-list")?.scrollTop});
  },true);
})();
"""


class NavigationEvidence(SettlementEvidence):
    def observe(self,browser,url,**kwargs):
        context,page=super().observe(browser,url,**kwargs)
        context.add_init_script(TRANSFER_TRACE)
        return context,page

    def save(self,report):
        report.update(timeline=self.timeline,external_attempts=self.external,page_errors=self.errors,
                      loopback_responses=len(self.network))
        write_json(self.output/"b4-result.json",report)
        (self.output/"browser.log").write_text("\n".join(json.dumps(q,ensure_ascii=False) for q in self.network)+"\n","utf8")
        files=[p for p in self.output.iterdir() if p.is_file() and p.name!="SHA256SUMS.txt"]
        (self.output/"SHA256SUMS.txt").write_text("".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(files)),"utf8")


def route_frames(page,start):
    return page.evaluate("n=>window.__b4RouteQA.frames.slice(n)",start)


def route_transition(page,evidence,trigger,kind,source,target,route_id,tag,*,skip=False,step_number=1,origin_snapshot=None):
    start=page.evaluate("window.__b4RouteQA.frames.length")
    clicks_start=page.evaluate("window.__b4RouteQA.clicks.length")
    trigger.click()
    # Playwright may scroll an element between locator preparation and the
    # actual trusted user click. Use capture-phase *actual* origin scroll,
    # immediately before React handles the user action, not the earlier
    # estimated scroll position. Camera, scope and filters remain unchanged.
    clicks=page.evaluate("n=>window.__b4RouteQA.clicks.slice(n)",clicks_start)
    hit=[x for x in clicks if x.get("trusted") and x.get("kind")==kind and x.get("targetPlot")==target["id"]]
    assert len(hit)==1,(tag,clicks)
    if origin_snapshot is not None:
        prior_scroll=origin_snapshot["scrollY"]
        origin_snapshot["scrollY"]=hit[0]["scrollY"]
        origin_snapshot["plotListScroll"]=hit[0]["plotListScroll"]
        evidence.mark("actual_trusted_route_click_origin",tag=tag,preLocatorScroll=prior_scroll,
                      actualClickScroll=hit[0]["scrollY"],actualPlotListScroll=hit[0]["plotListScroll"],input=hit[0])
    root=page.locator(TRANSFER)
    expect(root).to_be_visible(timeout=18000)
    expect(root).to_have_attribute("data-route-kind",kind)
    expect(root).to_have_attribute("data-source-planet",source["planetId"])
    expect(root).to_have_attribute("data-target-planet",target["planetId"])
    expect(root).to_have_attribute("data-route-id",route_id or "")
    if skip:
        skip_button=root.get_by_role("button",name="跳过动画",exact=True)
        expect(skip_button).to_be_visible(timeout=12000)
        skip_button.click()
        assert any(x["trusted"] and x["label"]=="跳过动画" for x in page.evaluate("window.__b4RouteQA.clicks"))
    else:
        page.wait_for_function("""s=>{const el=document.querySelector(s+' canvas');return el && Number(el.dataset.routeProgress)>=.3}""",arg=TRANSFER,timeout=15000)
        # Actual halfway animation, not a re-render or generated mock.
        evidence.shot(page,tag+"-route-in-motion")
    expect(root).to_have_attribute("data-route-state","ready",timeout=25000)
    arrive=button(root,"抵达目标星球")
    expect(arrive).to_be_enabled()
    rows=route_frames(page,start)
    assert rows and all(r["kind"]==kind and r["origin"]==source["planetId"] and r["destination"]==target["planetId"] and r["routeId"]==(route_id or "") for r in rows),rows[-3:]
    # A real native draw of the correct layer is required. No merely
    # interpolated DOM icon, pre-recorded video or fake target selection.
    layer={"relation":"relations","free":"jump","learning":"learning"}[kind]
    assert any(r["nativeDraws"]>0 and r["drawn"].get(layer) for r in rows),rows[-3:]
    assert all(not r["drawn"].get(k) for r in rows for k in ("relations","jump","learning") if k!=layer)
    if kind=="learning":
        assert "学习阶段 "+str(step_number) in root.inner_text()
        assert any(any(str(x).startswith("learning:"+str(step_number)+":") for x in r["drawn"]["learning"]) for r in rows)
    if kind=="relation":
        assert any(route_id in r["drawn"]["relations"] for r in rows)
        assert all(r["drawn"]["relations"] in ([],[route_id]) for r in rows)
    assert rows[-1]["progress"]>=.999
    if not skip:
        assert len(rows)>=8 and len({tuple(r["position"]) for r in rows})>=5
        assert rows[0]["progress"]<.15 and math.dist(rows[0]["position"],rows[-1]["position"])>1
        assert all(b["progress"]>=a["progress"] for a,b in zip(rows,rows[1:]))
        assert math.dist(rows[0]["position"],rows[0]["source"])<3
    assert math.dist(rows[-1]["position"],rows[-1]["target"])<2
    evidence.shot(page,tag+"-route-complete")
    write_json(evidence.output/(tag+"-actual-route-trace.json"),rows)
    evidence.mark("actual_native_cross_world_route",tag=tag,kind=kind,sourcePlanet=source["planetId"],
                  destinationPlanet=target["planetId"],sourcePlot=source["id"],destinationPlot=target["id"],
                  actualRouteId=route_id,samples=len(rows),nativeLayer=layer,begin=rows[0],end=rows[-1],skipped=skip)
    arrive.click()
    expect(root).to_have_count(0)
    draw(page,target["planetId"],[target["planetId"]])
    expect(flight_button(page)).to_be_enabled()
    button(scene(page),"自由飞行").click()
    p=ready(page,target["planetId"])
    # The actual confirmed route carries the selected real plot through the
    # destination. A product action may explicitly locate if semantic target
    # hasn't focused until real flight is active (not test state injection).
    try:
        settled=wait_pose(page,lambda x:x["selectedPlotId"]==target["id"] and target["id"] in x["renderedPlotIds"],12,name="real route target selected")
    except TimeoutError:
        suggested=page.locator(INDEX).get_by_role("button",name="定位目标",exact=True)
        expect(suggested).to_be_visible(timeout=8000)
        suggested.click()
        settled=wait_pose(page,lambda x:x["selectedPlotId"]==target["id"] and target["id"] in x["renderedPlotIds"],12,name="user-located preserved route target")
    detail=page.locator(DETAILS)
    expect(detail).to_have_attribute("data-plot-id",target["id"])
    expect(detail).to_have_attribute("data-knowledge-id",target["knowledgeId"])
    assert settled["worldGenerationId"]=="sphere-a8-v2r:"+target["planetId"]
    evidence.mark("actual_arrived_world_and_plot",tag=tag,planetId=target["planetId"],selected=target["id"],
                  world=settled["worldGenerationId"],nativePlotDraw=True)
    evidence.shot(page,tag+"-arrived-target")
    return settled

def wait_layer(page,after,layer,visible,*,contains=None):
    return wait_pose(page,lambda p:p["frame"]>after and p["navigationLayers"][layer]==visible and
                       (contains is None or contains in p["drawnNavigation"][layer]) and
                       (visible or not p["drawnNavigation"][layer]),12,name="native layer "+layer)


def actual_layer_controls(page,evidence,plots,edge,route):
    root=page.locator(NAV)
    expect(root).to_be_visible(timeout=15000)
    source=plots[0]
    formal=button(root,"沿正式关系前往 · "+plots[1]["name"])
    expect(formal).to_have_attribute("data-route-id",edge["id"])
    expect(formal).to_have_attribute("data-target-plot-id",plots[1]["id"])
    expect(root.locator('button[data-route-kind="relation"]')).to_have_count(1)
    p=wait_pose(page,lambda q:edge["id"] in q.get("drawnNavigation",{}).get("relations",[]),12,name="actual directed layer native draw")
    layer_check(page,"正式关系",False)
    hidden=wait_layer(page,p["frame"],"relations",False)
    assert not hidden["drawnNavigation"]["relations"]
    layer_check(page,"正式关系",True)
    p=wait_layer(page,hidden["frame"],"relations",True,contains=edge["id"])
    # Service ordered stages C,A,B. Native overlay and numbered DOM steps
    # are separate from formal semantic edges.
    root.get_by_label("学习计划",exact=True).select_option(route["id"])
    p=wait_pose(page,lambda q:q.get("learningRouteId")==route["id"] and bool(q.get("drawnNavigation",{}).get("learning")),12,name="actual plan overlay draw")
    steps=root.get_by_role("region",name="学习路线").locator("li")
    assert steps.count()==3
    step_ids=[]
    for i,step in enumerate(route["steps"],1):
        locator=steps.nth(i-1)
        expect(locator).to_have_attribute("value",str(i))
        expect(locator).to_contain_text(step["name"])
        candidate=locator.locator('button[data-route-kind="learning"]')
        expect(candidate).to_have_attribute("data-route-number",str(i))
        expect(candidate).to_have_attribute("data-target-plot-id",step["plotId"])
        step_ids.append(step["plotId"])
    assert step_ids==[plots[2]["id"],plots[0]["id"],plots[1]["id"]]
    # Explicit unconnected C preview from A: independent short dashed layer;
    # no formal relation is fabricatably added.
    root.get_by_label("搜索自由目的地").fill(plots[2]["name"][:2])
    root.get_by_label("自由目的地",exact=True).select_option(plots[2]["id"])
    button(root,"预览自由跃迁").click()
    all_three=wait_pose(page,lambda q:bool(q["drawnNavigation"]["jump"]) and
                        bool(q["drawnNavigation"]["learning"]) and edge["id"] in q["drawnNavigation"]["relations"],
                        15,name="simultaneous native formal, jump and plan layers")
    evidence.shot(page,"three-independent-route-controls")
    page.locator(FLIGHT_CANVAS).screenshot(path=evidence.output/"three-native-route-layers.png",timeout=20000)
    # Distinct draw-group truth from frame callbacks, even without color.
    assert len(set(all_three["drawnNavigation"]["relations"])&set(all_three["drawnNavigation"]["jump"]))==0
    evidence.mark("three_independent_native_route_layers",actualPose=all_three,serviceOrder=route["steps"])
    layer_check(page,"临时跃迁",False)
    no_jump=wait_layer(page,all_three["frame"],"jump",False)
    assert no_jump["drawnNavigation"]["relations"] and no_jump["drawnNavigation"]["learning"]
    layer_check(page,"临时跃迁",True)
    jump_restored=wait_pose(page,lambda q:q["frame"]>no_jump["frame"] and q["navigationLayers"]["jump"] and bool(q["drawnNavigation"]["jump"]),10,name="temporary layer restored")
    layer_check(page,"学习路线",False)
    no_plan=wait_layer(page,jump_restored["frame"],"learning",False)
    assert no_plan["drawnNavigation"]["relations"] and no_plan["drawnNavigation"]["jump"]
    layer_check(page,"学习路线",True)
    final=wait_pose(page,lambda q:q["frame"]>no_plan["frame"] and q["navigationLayers"]["learning"] and bool(q["drawnNavigation"]["learning"]),10,name="learning layer restored")
    assert compare_eye(p,final,1e-5)<1e-5,"layer switch unexpectedly moved camera"
    evidence.mark("independent_layers_toggle_no_pose_or_semantics_change",relations=final["drawnNavigation"]["relations"],
                  temporary=final["drawnNavigation"]["jump"],learning=final["drawnNavigation"]["learning"])
    return formal


def back_world(page,evidence,original,tag):
    prior=page.locator(FLIGHT).get_attribute("data-world-id")
    button(page.locator(FLIGHT),"返回上一星球").click()
    page.wait_for_function("""p=>{const el=document.querySelector('[data-v2r-flight-scene]');return el&&el.dataset.worldId!==p}""",arg=prior,timeout=25000)
    result=expect_snapshot(page,original,tag)
    now=snapshot_flight(page)
    assert abs(now["scrollY"]-original["scrollY"])<=2 and abs(now["plotListScroll"]-original["plotListScroll"])<=2,(tag,original["scrollY"],now["scrollY"],original["plotListScroll"],now["plotListScroll"])
    evidence.mark("real_cross_world_back_exact",tag=tag,restored=result,originalScroll=original["scrollY"],restoredScroll=now["scrollY"])
    evidence.shot(page,tag+"-restored-world")
    return result


def overview_routes(page,evidence,url,path,domains,edge):
    """Actual aggregate formal route native draws at universe and galaxy scale."""
    before=workspace_digest(path); net=len(evidence.network)
    page.reload(wait_until="domcontentloaded")
    no_flight_module_before_optin(page)
    button(wb(page),"查看三维宇宙").click()
    draw(page,"",[g["id"] for g,_ in domains])
    for scope in ("universe","galaxy"):
        controls=scene(page).get_by_test_id("v2r-orbit-route-controls")
        expect(controls).to_be_visible(timeout=15000)
        toggle=controls.get_by_role("checkbox",name="显示正式航道")
        expect(toggle).to_be_checked()
        row=controls.locator("[data-orbit-route-id]")
        expect(row).to_have_count(1)
        route_id=row.get_attribute("data-orbit-route-id")
        raw=row.get_attribute("data-edge-ids")
        assert raw and json.loads(raw)==[edge["id"]],(raw,edge["id"])
        # Real native draw callback on this actual aggregate representation.
        canvas=scene(page).get_by_test_id("v2r-space-canvas")
        expect(canvas).to_have_attribute("data-orbit-route-drawn",re.compile(re.escape(route_id)),timeout=15000)
        native=json.loads(canvas.get_attribute("data-orbit-route-drawn"))
        assert route_id in native and len(native)==1
        assert "→" in row.inner_text()
        evidence.shot(page,scope+"-actual-formal-route-controls")
        canvas.screenshot(path=evidence.output/(scope+"-actual-formal-route.png"),timeout=20000)
        original=camera_pose(page)
        toggle.set_checked(False)
        expect(canvas).to_have_attribute("data-orbit-route-drawn","[]",timeout=12000)
        assert compare_camera(original,camera_pose(page))<1e-5
        evidence.shot(page,scope+"-formal-route-hidden")
        toggle.set_checked(True)
        expect(canvas).to_have_attribute("data-orbit-route-drawn",re.compile(re.escape(route_id)),timeout=12000)
        assert compare_camera(original,camera_pose(page))<1e-5
        evidence.mark("actual_aggregate_formal_route",scope=scope,aggregateId=route_id,underlyingEdge=edge["id"],
                      nativeDrawn=native,hideAndRestoreSameCamera=True,sourceTargetLabel=row.inner_text())
        if scope=="universe":
            scene(page).locator(f'[data-body-id="{domains[0][0]["id"]}"]').click()
            draw(page,domains[0][0]["id"],[domains[0][1]["id"]])
    button(scene(page),"返回工作台").click()
    expect(wb(page)).to_be_visible()
    page.reload(wait_until="domcontentloaded")
    no_flight_module_before_optin(page)
    strict_read_only(evidence,path,before,net,"formal aggregate universe/galaxy toggle")


def flight_navigation(page,evidence,url,path,domains,plots,notes,edge,route,sparse):
    a,b,c=plots
    shared=notes[0]
    version=actual_note_version(page,url,shared["id"])
    baseline=workspace_digest(path); net=len(evidence.network)
    before=nav_api(page,url,path)
    orbit,_=source_orbit_and_plot(page,evidence,domains[0],a)
    # Real source region/city/district/filter data, not a fake request frame.
    index=page.locator(INDEX)
    index.get_by_label("地区",exact=True).select_option(a["regionId"])
    index.get_by_label("城市",exact=True).select_option(a["cityId"])
    index.get_by_label("街区",exact=True).select_option(a["districtId"])
    index.get_by_label("搜索地块").fill(a["name"][:4])
    shared_note_in_building(page,evidence,a,shared,version,"source-A")
    actual_layer_controls(page,evidence,plots,edge,route)
    trigger=button(page.locator(NAV),"沿正式关系前往 · "+b["name"])
    trigger.scroll_into_view_if_needed()
    origin_a=snapshot_flight(page)
    evidence.mark("source_real_camera_and_filters",snapshot=origin_a)
    # Complete entire directed light route (no skip), then actual destination
    # orbit and actual formal plot from server-scoped target data.
    route_transition(page,evidence,trigger,"relation",a,b,edge["id"],"formal-A-to-B",origin_snapshot=origin_a)
    expect(page.locator(NAV).locator('button[data-route-kind="relation"]')).to_have_count(0)
    # Incoming edge remains visible as a directed relation, no reverse
    # formal route offered from target.
    shared_note_in_building(page,evidence,b,shared,version,"target-B")
    view_modes(page,evidence,b)
    root=page.locator(NAV)
    root.get_by_label("自由目的地",exact=True).select_option(c["id"])
    button(root,"预览自由跃迁").click()
    jump=wait_pose(page,lambda q:bool(q.get("drawnNavigation",{}).get("jump")),12,name="native free jump preview")
    assert jump["selectedPlotId"]==b["id"]
    trigger=button(root,"自由前往")
    trigger.scroll_into_view_if_needed()
    origin_b=snapshot_flight(page)
    expect(trigger).to_have_attribute("data-target-plot-id",c["id"])
    arrived=route_transition(page,evidence,trigger,"free",b,c,None,"free-B-to-C",origin_snapshot=origin_b)
    assert not arrived["drawnNavigation"]["jump"],"temporary flight route retained after arrival"
    expect(page.locator(NAV).locator('button[data-route-kind="relation"]')).to_have_count(0)
    shared_note_in_building(page,evidence,c,shared,version,"free-target-C")
    # Real nested return in reverse visit order.
    back_world(page,evidence,origin_b,"free-C-back-B")
    back_world(page,evidence,origin_a,"formal-B-back-A")
    assert exact_nav_digest(nav_api(page,url,path))==exact_nav_digest(before)
    strict_read_only(evidence,path,baseline,net,"directed and independent free routes; all same original reads")
    # A separate actual learning route to C, using step1 of saved goal order.
    # Exercise optional explicit animation skip, but the route and real end
    # position must still be drawn/identical to the selected target.
    nav=page.locator(NAV)
    nav.get_by_label("学习计划",exact=True).select_option(sparse["id"])
    sparse_pose=wait_pose(page,lambda q:q.get("learningRouteId")==sparse["id"] and bool(q["drawnNavigation"]["learning"]),
                         12,name="actual sparse original ordinal overlay")
    drawn=sparse_pose["drawnNavigation"]["learning"]
    assert any(x.startswith("learning:3:") for x in drawn),drawn
    assert all(int(x.split(":")[1]) in {3,5,6} for x in drawn),drawn
    rows=nav.get_by_role("region",name="学习路线").locator("li")
    assert rows.count()==3
    for j,n in enumerate((3,5,6)):
        item=rows.nth(j)
        expect(item).to_have_attribute("value",str(n))
        expect(item.locator('button[data-route-kind="learning"]')).to_have_attribute("data-route-number",str(n))
    learning=nav.locator(f'button[data-route-kind="learning"][data-route-id="{sparse["id"]}"][data-route-number="3"]')
    expect(learning).to_have_attribute("data-target-plot-id",c["id"])
    expect(learning).to_be_enabled()
    evidence.shot(page,"noncontiguous-original-learning-ordinals")
    evidence.mark("actual_sparse_ordinal_and_eligible_current_step",route=sparse,drawnNativeLearning=drawn,eligibleStep=3)
    learning.scroll_into_view_if_needed()
    before_skip=snapshot_flight(page)
    route_transition(page,evidence,learning,"learning",a,c,sparse["id"],"learning-A-to-C",skip=True,step_number=3,origin_snapshot=before_skip)
    back_world(page,evidence,before_skip,"learning-C-back-A")
    root=page.locator(NAV)
    root.get_by_label("学习计划",exact=True).select_option("")
    exited=wait_pose(page,lambda q:not q.get("learningRouteId") and not q["drawnNavigation"]["learning"],12,name="exit temporary focus")
    assert compare_eye(origin_a["eye"],eye_pose(exited),1e-5)<1e-5
    evidence.mark("exit_learning_focus_restores_actual_pose",current=eye_pose(exited),original=origin_a["eye"],goalId=route["id"])
    assert exact_nav_digest(nav_api(page,url,path))==exact_nav_digest(before)
    strict_read_only(evidence,path,baseline,net,"temporary numbered learning route and exit")
    trace=page.evaluate("window.__b2QA")
    write_json(evidence.output/"actual-personal-world-navigation-trace.json",trace)
    # Return original orbit then original lightweight state.
    button(page.locator(FLIGHT),"返回轨道视角").click()
    expect(page.locator(FLIGHT)).to_have_count(0)
    draw(page,domains[0][1]["id"],[domains[0][1]["id"]])
    restored_orbit=camera_pose(page)
    assert compare_camera(orbit,restored_orbit)<1e-5
    button(scene(page),"返回工作台").click()
    expect(wb(page)).to_be_visible()
    assert graphics(page)["canvases"]==0
    page.reload(wait_until="domcontentloaded")
    no_flight_module_before_optin(page)
    strict_read_only(evidence,path,baseline,net,"return original orbit and light workbench")

def finish_planned_task(page,evidence,url,path,goal):
    """Explicit synthetic plan completion is deliberately distinct from
    navigation, which never updates a goal, verifies mastery or grants reward.
    """
    root=desk(page)
    if root.is_visible():
        button(wb(page),"返回知识工作台").click()
    page.reload(wait_until="domcontentloaded")
    no_flight_module_before_optin(page)
    before=nav_api(page,url,path)
    tables=table_snapshots(path)
    button(wb(page),"今日安排").click()
    dialog=page.get_by_role("dialog")
    expect(dialog).to_be_visible(timeout=12000)
    task=dialog.locator("article").filter(has_text="B4 跨域备考合成任务")
    expect(task).to_be_visible()
    with page.expect_response(response_is("PUT","/api/v1/planner")) as done:
        button(task,"标为完成").click()
    result=ok(done.value)
    [saved]=[t for t in result["tasks"] if t["goal"]==goal["id"]]
    assert saved["done"] is True
    evidence.shot(page,"actual-synthetic-plan-task-completed")
    button(dialog,"返回宇宙").click()
    expect(dialog).to_have_count(0)
    after=nav_api(page,url,path)
    assert before["plots"]==after["plots"] and before["links"]==after["links"] and before["references"]==after["references"]
    changed={k for k,v in table_snapshots(path).items() if tables.get(k)!=v}
    assert changed=={"planner"},changed
    evidence.mark("explicit_planned_task_done_not_learning_score",goalId=goal["id"],done=saved["done"],
                  actualPlanVersion=result["version"],onlyPlannerChanged=True,noMasteryClaim=True)
    return result


def run(browser,evidence,temp):
    port=spare_port()
    root=temp/"data"
    root.mkdir()
    with server(root,port,1) as (url,volume):
        context,page=evidence.observe(browser,url)
        try:
            uid,path,domains,notes,plots,edge,goal,route,plan,sparse=prepare(page,evidence,url,volume)
            a,b,c=plots
            original=notes[0]
            test_draft_reference(page,evidence,path,original,notes[1])
            reader=read_note_marker(page,original,MARKERS[0])
            href=stable_href(reader)
            assert uid in href and original["id"] in href
            close_workbench_reader(page)
            before=nav_api(page,url,path)
            write_json(evidence.output/"initial-actual-navigation.json",before)
            overview_routes(page,evidence,url,path,domains,edge)
            # Whole personal 3D route, including three building references,
            # cross-world formal and free routes, real reverse history, all
            # independent native layers and the actual planned step order.
            flight_navigation(page,evidence,url,path,domains,plots,notes,edge,route,sparse)
            assert exact_nav_digest(nav_api(page,url,path))==exact_nav_digest(before)
            # Authorized actual edit of same original and a filesystem move
            # within only the isolated test workspace; don't clone the note.
            old_version=original["expected_version"]
            original=rename_note(page,original,TITLES[0]+"（改名更新）")
            migrated,note_hash=migrate_note_file(path,original)
            assert original["expected_version"]!=old_version
            assert actual_note_version(page,url,original["id"])==original
            page.goto(url+href,wait_until="domcontentloaded")
            reader=page.locator("[data-v2r-reader]")
            expect(reader).to_have_attribute("data-entity-id",original["id"],timeout=15000)
            expect(reader).to_contain_text("（改名更新）")
            expect(reader).to_contain_text(MARKERS[0])
            expect(button(reader,"返回知识工作台")).to_be_visible()
            expect(button(reader,"返回上一笔记")).to_have_count(0)
            no_flight_module_before_optin(page)
            evidence.shot(page,"cold-stable-link-after-rename-move")
            evidence.mark("stable_cold_link_after_rename_file_migration",noteId=original["id"],href=href,
                          originalVersion=old_version,updatedVersion=original["expected_version"],movedBytesSha256=note_hash)
            button(reader,"返回知识工作台").click()
            expect(reader).to_have_count(0)
            # Independent weak-device semantic route without ever loading a
            # renderer, plan overlay and shared current note version.
            baseline=workspace_digest(path); net=len(evidence.network)
            check_desk(page,evidence,url,path,plots,original,route,edge,sparse)
            strict_read_only(evidence,path,baseline,net,"same stable original via three lightweight building entries")
            finish_planned_task(page,evidence,url,path,goal)
            after_detach=detach_single_reference(page,evidence,url,path,plots,original)
            write_json(evidence.output/"after-single-reference-detach.json",after_detach)
            base_after_detach=workspace_digest(path)
            assert shared_identity(before,notes[0],plots)["noteId"]==original["id"]
            assert local_notes(page,url)[original["id"]]["expected_version"]==original["expected_version"]
        finally:
            context.close()
        # Cold independent browser context unable to allocate a graphics
        # context still has the same source body, relation and navigation data.
        fallback,page=evidence.observe(browser,url,disabled=True,mode="reduce")
        try:
            page.goto(url,wait_until="domcontentloaded")
            no_flight_module_before_optin(page)
            for i,p in enumerate(plots[:2]):
                desk_shared_reader(page,evidence,p,original,actual_note_version(page,url,original["id"]),"no-webgl-entry-"+str(i+1))
            root=desk_select(page,plots[0])
            button(root,"关系网络").click()
            expect(root).to_contain_text(plots[1]["name"])
            button(root,"沿正式关系查看 · "+plots[1]["name"]).click()
            expect(root).to_have_attribute("data-selected-plot",plots[1]["id"])
            no_flight_module_before_optin(page)
            evidence.shot(page,"no-webgl-actual-formal-relationship")
            button(root,"星图定位 · "+plots[1]["name"]).click()
            expect(scene(page)).to_have_attribute("data-renderer","unavailable",timeout=25000)
            expect(flight_button(page)).to_be_disabled()
            assert not any(c["success"] for c in graphics(page)["contexts"]) and not graphics(page)["draws"]
            evidence.shot(page,"no-webgl-explicit-3d-safe-fallback")
            button(scene(page),"返回工作台").click()
            expect(desk(page)).to_be_visible(timeout=12000)
            expect(desk(page)).to_have_attribute("data-selected-plot",plots[1]["id"])
            assert workspace_digest(path)==base_after_detach
            # Q113: actual responsive light navigation at phone size. No GPU
            # is introduced merely to inspect the semantic network on mobile.
            page.set_viewport_size({"width":390,"height":844})
            page.reload(wait_until="domcontentloaded")
            no_flight_module_before_optin(page)
            mobile=desk_select(page,plots[0])
            button(mobile,"关系网络").click()
            expect(mobile.get_by_role("img",name="正式知识关系网络")).to_be_visible()
            overflow=page.evaluate("Math.max(0,document.documentElement.scrollWidth-window.innerWidth)")
            assert overflow<=2,("mobile navigation horizontal overflow",overflow)
            evidence.shot(page,"mobile-390x844-light-network")
            desk_shared_reader(page,evidence,plots[0],original,actual_note_version(page,url,original["id"]),"mobile-shared-original")
            no_flight_module_before_optin(page)
            assert workspace_digest(path)==base_after_detach
            evidence.mark("small_viewport_actual_network_and_reader",viewport={"width":390,"height":844},horizontalOverflow=overflow)
            evidence.mark("no_webgl_semantic_navigation_preserved",sameOriginalId=original["id"],sameFormalTarget=plots[1]["id"],
                          realGPUContexts=0,nativeDraws=0,identityAndDataUnchanged=True)
        finally:
            fallback.close()
        cold,page=evidence.observe(browser,url)
        try:
            page.goto(url+href.replace(uid,"b4-wrong-workspace"),wait_until="domcontentloaded")
            denied=page.locator("[data-v2r-reader]")
            expect(denied.get_by_role("alert")).to_contain_text("不属于当前工作区",timeout=15000)
            assert MARKERS[0] not in denied.inner_text()
            evidence.shot(page,"wrong-workspace-stable-link-denied")
            # Separate explicit test fixture deletion after proving the single
            # reference removal did not delete this original or other entry.
            assert migrated.is_file() and migrated.resolve().is_relative_to((path/"knowledge").resolve())
            migrated.unlink()
            page.goto(url+href,wait_until="domcontentloaded")
            reader=page.locator("[data-v2r-reader]")
            expect(reader.get_by_role("alert")).to_contain_text("失效",timeout=15000)
            expect(button(reader,"返回上一笔记")).to_have_count(0)
            no_flight_module_before_optin(page)
            evidence.shot(page,"deleted-test-note-stable-link-warning")
            data=nav_api(page,url,path)
            ref=[r for r in data["references"] if r["noteId"]==original["id"]]
            assert len(ref)==1 and ref[0]["missing"] and set(ref[0]["plotIds"])=={a["id"],b["id"]}
            evidence.mark("explicit_deleted_fixture_original_link_invalid",original=original["id"],sharedEntriesStillIdentified=ref[0]["plotIds"],
                          noFakeNavigationHistory=True,noArbitraryNoteRedirect=True)
        finally:
            cold.close()
    assert not evidence.external and not evidence.errors,(evidence.external,evidence.errors)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--channel",default="chrome")
    parser.add_argument("--guard-nvidia",action="store_true")
    args=parser.parse_args()
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory(prefix="cognisphere-b4-") as tmp,sync_playwright() as pw:
        temp=Path(tmp)
        evidence=NavigationEvidence(out,temp)
        report={"status":"failed"}
        try:
            report.update(provenance())
            report["boundary"]="B4 personal route/semantic identity/reference/learning overlay in production isolated fixture. Synthetic historical verification is not real learning, score, reward or mastery. Not creator G1 acceptance."
            tracked=subprocess.check_output(["git","-c","core.quotepath=false","ls-files","--cached","--others","--exclude-standard","--",
              "surface_layout.py","verification.py","maintenance.py","qa/b4_browser.py","qa/b4_navigation_api.py","qa/b3_browser.py",
              "docs/v2r/evidence/G0-scale/generator","docs/v2r/evidence/A7/celestial/tidal-walk-far.glb"],cwd=ROOT,encoding="utf8").splitlines()
            report["source_inputs_sha256"].update({f:sha256((ROOT/f).read_bytes()).hexdigest() for f in sorted(set(tracked)) if (ROOT/f).is_file()})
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
                    run(chrome,evidence,temp)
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
