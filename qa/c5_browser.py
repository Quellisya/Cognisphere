
"""C5/#95 actual production QA with real loopback model protocol.

Synthetic only: distinct private tails and explicitly approved fragments.
Chrome / Blender / GPU must not be started before root freezes and authorizes.
"""
from __future__ import annotations
import argparse,json,re,subprocess,threading,time
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from urllib.parse import urlsplit
from playwright.sync_api import expect,sync_playwright
from b1_browser import ROOT,DIST,button,create,graphics,ok,provenance,select,server,spare_port,state,thermal_guard,wb,scene,draw,positions
from b2_browser import TRACE,FLIGHT,FLIGHT_CANVAS,ready,wait_pose,camera_pose,compare_camera,pointer_drag
from b3_browser import active_links,local_notes,place,session_headers,surface,get_plot,response_is,synthetic_historical_verification
from b4_browser import nav_api,create_learning_route,stable_formal
from c1_browser import C1Evidence,SIZE,MOBILE,close_guide,guide_api,new_workspace,no_overflow,open_guide,proof_no_gpu
from c2_browser import MODEL_A,MODEL_B,access_panel,create_task_ui,note_capture,path_query,suppliers
from c3_browser import structural_tables,unchanged,c3_enable_native_model,loaded_domain_skill,remote_json,clock_expiry_and_interrupt
from c4_browser import domain as c4_api,c4_review,apply_real

ANALYSIS="/api/v2/analysis"
GUIDE="/api/v2/guide"
PRIVATE_A="C5_PRIVATE_CACHE_SOURCE_A_TAIL_NO_DISPATCH"
PRIVATE_B="C5_PRIVATE_CACHE_SOURCE_B_TAIL_NO_DISPATCH"
PRIVATE_T="C5_PRIVATE_ATTENTION_SOURCE_TAIL_NO_DISPATCH"
PRIVATE_M="C5_PRIVATE_MATRIX_SOURCE_TAIL_NO_DISPATCH"
PRIVATE_V="C5_PRIVATE_VM_SOURCE_TAIL_NO_DISPATCH"
FRAGMENT_A="C5_AUTH_CACHE_A：直接映射缓存以地址组索引定位。"
FRAGMENT_B="C5_AUTH_CACHE_B：软件对象缓存有不同适用边界。"
FRAGMENT_T="C5_AUTH_ATTENTION：Transformer 使用 Q、K、V 与矩阵乘法。"
FRAGMENT_M="C5_AUTH_MATRIX：线性代数矩阵乘法与点积的原始学习片段。"
FRAGMENT_V="C5_AUTH_VM：虚拟内存以地址映射和页表组织。"
PRIVATE_MARKERS=(PRIVATE_A,PRIVATE_B,PRIVATE_T,PRIVATE_M,PRIVATE_V)
FRAGMENTS=(FRAGMENT_A,FRAGMENT_B,FRAGMENT_T,FRAGMENT_M,FRAGMENT_V)
STYLE_TYPES=("temperate-coast","rocky-highland","wetland-archipelago","arid-sandstone","polar-ice","volcanic-geothermal")
WORKSPACE="C5 合成章节与宇宙验收"

class Evidence(C1Evidence):
    def save(self,report):
        report.update(timeline=self.timeline,external_attempts=self.external,page_errors=self.errors,loopback_responses=len(self.network))
        raw=json.dumps(report,ensure_ascii=False,indent=2)
        log="\n".join(json.dumps(x,ensure_ascii=False) for x in self.network)+"\n"
        assert self.secret not in raw and self.secret not in log
        (self.output/"c5-result.json").write_text(raw,"utf8")
        (self.output/"browser.log").write_text(log,"utf8")
        files=sorted(p for p in self.output.iterdir() if p.is_file() and p.name!="SHA256SUMS.txt")
        (self.output/"SHA256SUMS.txt").write_text("".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in files),"utf8")

def api(page,url,path,suffix="",method="POST",payload=None):
    h=session_headers(page,url);p={**path_query(page,url,path),**(payload or {})}
    if method=="GET":return page.request.get(url+ANALYSIS+suffix,headers=h,params=p)
    return page.request.post(url+ANALYSIS+suffix,headers=h,data=p)

def analysis_task(page,url,path,id):return ok(api(page,url,path,"/tasks/"+id,"GET"))
def assert_refused(response,tag,expected=(403,409,410,422,429)):
    assert response.status in expected,(tag,response.status)
    return response.json()

def wait_task(page,url,path,id,timeout=30000):
    end=time.monotonic()+timeout/1000
    while time.monotonic()<end:
        task=analysis_task(page,url,path,id)
        if task["status"] in {"ready","partial","failed","cancelled","invalidated"}:
            return task
        page.wait_for_timeout(100)
    raise AssertionError("actual analysis task not terminated "+repr(task))

def fragment(note,text):
    assert text in note["body"] and note["body"].count(text)==1
    return dict(noteId=note["id"],sourceVersion=note["expected_version"],offset=note["body"].index(text),length=len(text))

def note_title(note):return note["body"].splitlines()[0].lstrip("#").strip()

def fixture(page,evidence,url,path):
    # Empty real product is verified before this material fixture; no sample
    # universe or prototype positions imported into actual personal DB.
    specs=[
       ("计算机系统","CSAPP",24,40,42,60),
       ("人工智能","深度学习",68,25,54,42),
       ("数学","线性代数",82,75,48,55)
    ]
    domains=[]
    for i,(g,p,gx,gy,px,py) in enumerate(specs):
        # Three actual persisted business IDs with independent deterministic
        # galaxy families, not a visual fixture or a renderer-only fake ID.
        stable=("galaxy-test-0","galaxy-test-1","galaxy-test-4")[i]
        body=dict(id=stable,name=g,kind="星系",parent="",x=gx,y=gy,color="#88ccff")
        rows=ok(page.request.put(url+"/api/bodies",params=path_query(page,url,path),
                headers=session_headers(page,url),data=state(page,url)[1]+[body]))
        galaxy=next(b for b in rows if b["id"]==stable)
        # Replay the exact R06 true planet IDs and positions via the actual
        # authorized body endpoint in a fresh synthetic workspace. This
        # preserves the real target-parent projected clearance failure across
        # candidates; random new IDs could silently dodge that negative case.
        stable_planet=("a875588c-3c08-4280-ace2-83af284349c6","c745b569-d506-4c5f-9397-d0ff5cf10e54","583437cd-7dfe-425c-a764-c1de070af04e")[i]
        pb=dict(id=stable_planet,name=p,kind="天体",parent=galaxy["id"],x=px,y=py,color="#88ccff",form="自动",celestial="行星",visualType="temperate-coast")
        new=ok(page.request.put(url+"/api/bodies",params=path_query(page,url,path),headers=session_headers(page,url),data=rows+[pb]))
        planet=next(b for b in new if b["id"]==stable_planet)
        assert (planet["x"],planet["y"],planet["parent"])==(px,py,galaxy["id"])
        domains.append((galaxy,planet))
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
    notes={}
    for key,title,shared,private,idx in [
         ("a","缓存",FRAGMENT_A,PRIVATE_A,0),("b","缓存",FRAGMENT_B,PRIVATE_B,0),
         ("t","注意力机制",FRAGMENT_T,PRIVATE_T,1),("m","矩阵乘法",FRAGMENT_M,PRIVATE_M,2),
         ("v","地址空间",FRAGMENT_V,PRIVATE_V,0)]:
        note=note_capture(page,"# "+title+"\n\n"+shared+"\n\n"+private,"C5 synthetic distinct source "+key)
        notes[key]=dict(note=note,fragment=fragment(note,shared),text=shared,planet=domains[idx][1])
    plots={}
    for key in ("a","b","t","m","v"):
        plots[key]=place(page,evidence,url,path,notes[key]["planet"],notes[key]["note"])
    # Preserve stable prior historical learning and coordinate, not a live
    # score claim: synthetic imported verification identical to B3/C4.
    synthetic_historical_verification(page,evidence,url,path,plots["a"])
    page.reload(wait_until="domcontentloaded")
    plots["a"]=get_plot(surface(page,url,path,notes["a"]["planet"]),notes["a"]["note"]["id"])
    assert plots["a"]["status"]=="unlocked" and notes["a"]["note"]["id"]!=notes["b"]["note"]["id"]
    assert all(l["kind"]=="投影" for l in active_links(page,url))
    evidence.mark("real_C5_distinct_same_name_cache_precise_fragments_and_existing_history",
                  galaxies=[g["id"] for g,p in domains],planets=[p["id"] for g,p in domains],
                  noteIds={k:v["note"]["id"] for k,v in notes.items()},plotIds={k:v["id"] for k,v in plots.items()},
                  sharedFragmentHashes={k:sha256(v["text"].encode()).hexdigest() for k,v in notes.items()},
                  noFormalEdges=True,syntheticHistoricalFixture=True)
    return dict(domains=domains,notes=notes,plots=plots,before=structural_tables(path))

def check_learning_unchanged(path,before):
    after=structural_tables(path)
    for k in ("verification","cognitive_tasks","contributions","weekly_reports"):
        assert after["tables"].get(k)==before["tables"].get(k),(k,"learning or reward changed")
    return after

def branch(fixture,id,label,query,keys,model=None):
    return dict(id=id,label=label,query=query,fragments=[fixture["notes"][k]["fragment"] for k in keys],**({"model":model} if model else {}))

def item(id,kind,title,reason,fixture,keys=(),depends=(),**kw):
    return dict(id=id,kind=kind,title=title,reason=reason,dependsOn=list(depends),
                evidence=[fixture["notes"][k]["fragment"] for k in keys],**kw)

def analysis_request(scope,fixture,mode,branches,prompt,*,concurrent=2,calls=6,input_chars=150000,outputs=300,timeout=3):
    target=(fixture["domains"][1] if mode in ("planning","analogy") else fixture["domains"][0])
    return dict(scopeId=scope["id"],skillId="builtin:analysis",skillVersion=1,mode=mode,
        prompt=prompt,galaxyId=target[0]["id"],planetId=target[1]["id"],branches=branches,
        maxConcurrent=concurrent,maxCalls=calls,maxInputChars=input_chars,maxOutputTokens=outputs,
        timeoutSeconds=timeout,allowPaid=False)

class BranchProtocol:
    """Actual supplier threads and HTTP timings, not inferred from status.
    Raw payload is inspected in memory; only hashes, scope and timing persist.
    """
    def __init__(self,supplier,fixture,outputs,behavior=None,barrier_parties=0,delay=0,probe_branch=None):
        self.supplier=supplier;self.fixture=fixture;self.outputs=outputs
        self.behavior=behavior or {};self.delay=delay;self.probe_branch=probe_branch
        self.lock=threading.Lock();self.active=0;self.peak=0;self.receipts=[];self.started=[];self.finished=[]
        self.calls_by_branch={};self.entered=threading.Event();self.released=threading.Event()
        self.barrier=threading.Barrier(barrier_parties) if barrier_parties else None
        self.origin=time.monotonic();self.call_prefix=uuid4().hex[:12]
    def attach(self):
        self.supplier["behavior"]="skill-native";self.supplier["skillResponder"]=self.respond
        return self
    def record(self):
        with self.lock:
            return dict(peakConcurrent=self.peak,started=list(self.started),finished=list(self.finished),
                        receiptIds=list(self.receipts),callsByBranch=dict(self.calls_by_branch))
    def content(self,body):
        for m in body["messages"]:
            if m.get("role")!="user":continue
            try:p=json.loads(m.get("content") or "")
            except (ValueError,TypeError):continue
            if isinstance(p,dict) and isinstance(p.get("branch"),dict):return p
        raise AssertionError("No structured branch request in actual provider input")
    def respond(self,body,row):
        if row["toolNames"]==["cognisphere_connection_probe"]:
            key=self.probe_branch
            assert key in self.outputs and body["model"]==MODEL_B
            raw=json.dumps(body,ensure_ascii=False)
            assert all(x not in raw for x in (*PRIVATE_MARKERS,*FRAGMENTS)),"alternate native capability check received source text"
            row["c5BranchId"]=key;row["c5ExactFragmentScope"]=[];row["c5Probe"]=True;row["c5Model"]=body["model"]
            with self.lock:
                self.active+=1;self.peak=max(self.peak,self.active);self.calls_by_branch[key]=self.calls_by_branch.get(key,0)+1
                self.started.append(dict(branch=key,stage="probe",model=body["model"],t=round(time.monotonic()-self.origin,4),active=self.active))
                self.active-=1;self.finished.append(dict(branch=key,stage="probe",t=round(time.monotonic()-self.origin,4),active=self.active))
            return dict(role="assistant",content=None,tool_calls=[dict(id="probe-"+self.call_prefix,type="function",function=dict(name="cognisphere_connection_probe",arguments=json.dumps({"challenge":"cognisphere-c1-probe"})))])
        payload=self.content(body);b=payload["branch"];key=b["id"]
        assert key in self.outputs,(key,self.outputs.keys())
        frag=payload["fragments"]
        exact=[]
        for f in frag:
            original=next(n for n in self.fixture["notes"].values() if n["note"]["id"]==f["noteId"])
            assert f["sourceVersion"]==original["fragment"]["sourceVersion"]
            assert f["offset"]==original["fragment"]["offset"] and f["length"]==original["fragment"]["length"]
            assert f["excerpt"]==original["text"] and f["title"]==note_title(original["note"])
            exact.append(dict(noteId=f["noteId"],sourceVersion=f["sourceVersion"],offset=f["offset"],length=f["length"],
                              fragmentSha=sha256(f["excerpt"].encode()).hexdigest()))
        raw=json.dumps(body,ensure_ascii=False)
        assert all(marker not in raw for marker in PRIVATE_MARKERS),"unapproved original raw note leaked"
        row["c5BranchId"]=key;row["c5ExactFragmentScope"]=exact;row["c5Model"]=body["model"]
        receipts=[m for m in body["messages"] if m.get("role")=="tool"]
        call_id="c5-"+self.call_prefix+"-"+key
        with self.lock:
            self.active+=1;self.peak=max(self.peak,self.active);self.calls_by_branch[key]=self.calls_by_branch.get(key,0)+1
            self.started.append(dict(branch=key,stage="followup" if receipts else "tool",model=body["model"],t=round(time.monotonic()-self.origin,4),active=self.active))
        self.entered.set()
        try:
            if receipts:
                [receipt]=receipts
                assert receipt["tool_call_id"]==call_id and "analyze_candidates" not in row["toolNames"]
                decoded=json.loads(receipt["content"])
                assert decoded.get("writesPerformed",0)==0
                with self.lock:self.receipts.append(call_id)
                row["c5MatchedNativeReceipt"]=True
                return dict(role="assistant",content="C5 本地合成分析完成。全部候选仍待父任务与用户审核。")
            assert row["toolNames"]==["analyze_candidates"],row["toolNames"]
            if self.barrier:self.barrier.wait(timeout=5)
            action=self.behavior.get(key)
            if action=="timeout":time.sleep(self.delay)
            if action=="hold":self.released.wait(10)
            return dict(role="assistant",content=None,tool_calls=[dict(id=call_id,type="function",function=dict(
                name="analyze_candidates",arguments=json.dumps({"items":self.outputs[key]},ensure_ascii=False)))])
        finally:
            with self.lock:
                self.active-=1;self.finished.append(dict(branch=key,stage="followup" if receipts else "tool",t=round(time.monotonic()-self.origin,4),active=self.active))
    def assert_scope(self,rows,requested):
        expect_by_branch={b["id"]:set(x["noteId"] for x in b["fragments"]) for b in requested}
        actual=[row for row in rows if row.get("c5BranchId") in expect_by_branch]
        assert actual
        for row in actual:
            if row.get("c5Probe"):
                assert not row["c5ExactFragmentScope"] and row["toolNames"]==["cognisphere_connection_probe"]
            else:assert {x["noteId"] for x in row["c5ExactFragmentScope"]}==expect_by_branch[row["c5BranchId"]]
        return actual


def actual_analysis_button(page,panel,scope,fixture,prompt="注意力机制：深度学习，明确范围、层次及跨域类比"):
    manager=panel.get_by_test_id("v2r-skill-editor")
    if not manager.is_visible():panel.get_by_text("Skill 工作流",exact=True).click()
    manager.locator('[data-skill-id="builtin:analysis"]').click();button(manager,"在对话中 @Skill").click()
    panel.get_by_role("textbox",name="消息",exact=True).fill("@Skill builtin:analysis "+prompt)
    n=panel.get_by_test_id("v2r-guide-open-analysis")
    expect(n).to_be_enabled(timeout=15000);n.click()
    drawer=page.get_by_test_id("v2r-analysis-drawer");expect(drawer).to_be_visible(timeout=15000)
    editor=drawer.locator("[data-c5-editor]");expect(editor).to_be_visible(timeout=15000)
    return drawer

def analysis_parent(page,evidence,url,path,supplier,fixture):
    panel=c3_enable_native_model(page,evidence,url,path,supplier)
    # The existing ordinary conversation semantics are real UI/HTTP no-write
    # and must not register any analysis run (nor a C4 proposal).
    from c4_browser import ordinary_attention_test
    n=ok(api(page,url,path,"/tasks","GET"))
    ordinary_attention_test(page,evidence,url,path,supplier,panel)
    assert ok(api(page,url,path,"/tasks","GET"))==n
    access=access_panel(panel)
    scope=create_task_ui(page,access,url,path,"C5 原生分支限定父任务",[g for g,p in fixture["domains"]],50,500000)
    access.get_by_text("建星与建域提案权限",exact=True).click()
    with page.expect_response(response_is("POST","/api/v2/changes/scope-grant")) as granted:
        button(access,"授权本任务生成建域提案").click()
    assert "domain" in ok(granted.value)["actions"]
    before=structural_tables(path);calls=len(supplier["calls"])
    drawer=actual_analysis_button(page,panel,scope,fixture)
    assert len(supplier["calls"])==calls
    unchanged(evidence,"manual_Skill_discovery_opens_analysis_without_calls_or_writes",before,path,allow_tables=("guide_state",))
    return panel,access,scope,drawer

def analysis_editor(drawer,scope=None):
    editor=drawer.locator("[data-c5-editor]")
    if not editor.is_visible():button(drawer,"新建分析任务").click()
    expect(editor).to_be_visible(timeout=15000)
    if scope:
        scope_label=editor.locator("[data-c5-scope-id]")
        try:expect(scope_label).to_have_attribute("data-c5-scope-id",scope["id"],timeout=2500)
        except AssertionError:
            editor.get_by_label("范围方式").select_option("use")
            editor.get_by_label("已有任务 ID").fill(scope["id"])
            button(editor,"核验已有范围").click()
        expect(scope_label).to_have_attribute("data-c5-scope-id",scope["id"],timeout=15000)
    return editor

def set_branch_ui(editor,row,idx,fixture):
    section=editor.locator("[data-c5-branch-draft='"+row["id"]+"']")
    expect(section).to_be_visible()
    section.get_by_label(f"第 {idx} 分支名称").fill(row["label"])
    section.get_by_label(f"第 {idx} 分支分析目标").fill(row["query"])
    if row.get("model"):
        section.get_by_label(f"第 {idx} 分支模型（留空使用当前模型）").fill(row["model"])
    if not row["fragments"]:return
    section.get_by_text("指定此分支的原始片段",exact=True).click()
    for f in row["fragments"]:
        choice=section.get_by_role("combobox",name=row["label"]+" 原始笔记",exact=True)
        choice.select_option(f["noteId"])
        start=section.get_by_label("片段起始字符");size=section.get_by_label("片段字符数")
        expect(start).to_be_visible(timeout=15000)
        start.fill(str(f["offset"]));size.fill(str(f["length"]))
        original=next(v for v in fixture["notes"].values() if v["note"]["id"]==f["noteId"])
        expect(section.locator(".c5-quote")).to_have_text(original["text"])
        button(section,"加入此片段").click()
    expect(section.locator(".c5-fragment-list li")).to_have_count(len(row["fragments"]))

def fill_analysis_ui(page,drawer,scope,fixture,req):
    editor=analysis_editor(drawer,scope)
    editor.get_by_label("分析任务类型").select_option(req["mode"])
    editor.get_by_label("主题 / 碎片说明").fill(req["prompt"])
    editor.get_by_label("分析 Skill").select_option(req["skillId"])
    editor.get_by_label("目标所在星系（可暂不指定）").select_option(req["galaxyId"])
    editor.get_by_label("已有目标星球（可暂不指定）").select_option(req["planetId"])
    for label,key in [("并发上限","maxConcurrent"),("总调用上限","maxCalls"),("总输入字符上限","maxInputChars"),
                      ("总输出 Token 上限","maxOutputTokens"),("每分支超时秒数","timeoutSeconds")]:
        editor.get_by_label(label).fill(str(req[key]))
    for i,row in enumerate(req["branches"],1):
        if i>1:button(editor,"添加分析分支").click()
        set_branch_ui(editor,row,i,fixture)
    return editor

def actual_preview_start(page,evidence,url,path,supplier,drawer,scope,fixture,req,protocol,*,label):
    editor=fill_analysis_ui(page,drawer,scope,fixture,req)
    before=structural_tables(path);calls=len(supplier["calls"])
    with page.expect_response(response_is("POST",ANALYSIS+"/preview"),timeout=25000) as wire:
        button(editor,"预览分析任务与发送片段").click()
    preview=ok(wire.value);request=wire.value.request.post_data_json
    assert request["scopeId"]==scope["id"] and request["skillId"]==req["skillId"]
    assert request["maxConcurrent"]==req["maxConcurrent"] and request["maxCalls"]==req["maxCalls"]
    assert request["timeoutSeconds"]==req["timeoutSeconds"] and not request["allowPaid"]
    assert [b["fragments"] for b in request["branches"]]==[b["fragments"] for b in req["branches"]]
    assert preview["previewToken"] and len(supplier["calls"])==calls
    unchanged(evidence,label+"_actual_branch_preview_zero_provider_and_business_writes",before,path)
    proof_no_gpu(page);evidence.shot(page,"actual-"+label+"-authorized-fragments-budget-preview")
    protocol.attach()
    with page.expect_response(response_is("POST",ANALYSIS+"/start"),timeout=25000) as started:
        button(drawer,"确认启动分析").click()
    task=ok(started.value)
    assert task["scopeId"]==scope["id"] and task["skillId"]==req["skillId"]
    expect(drawer.locator("[data-c5-task-id='"+task["id"]+"']")).to_be_visible(timeout=15000)
    evidence.mark(label+"_actual_explicit_start",taskId=task["id"],scopeId=scope["id"],previewNoProviderCalls=True,
                  branchIds=[b["id"] for b in task["branches"]],allowedCallLimit=req["maxCalls"],
                  allowedConcurrent=req["maxConcurrent"],allowedChars=req["maxInputChars"],allowedOutputTokens=req["maxOutputTokens"])
    return task,before,calls

def task_panel(drawer,task):
    view=drawer.locator("[data-c5-task-id='"+task["id"]+"']");expect(view).to_be_visible(timeout=15000)
    return view

def candidate(task,kind,title):
    rows=[r for r in task["items"] if r["kind"]==kind and r["title"]==title]
    assert len(rows)==1,(kind,title,[(r["kind"],r["title"],r["id"],r["status"]) for r in task["items"]])
    return rows[0]

def candidate_row(view,row):
    loc=view.locator("[data-c5-candidate-id='"+row["id"]+"']");expect(loc).to_have_count(1,timeout=15000)
    return loc

def scope_boundaries(page,evidence,url,path,supplier,scope,task,before):
    # Child scopes returned by actual coordinator are not fresh parent grant
    # credentials and cannot execute a tool to directly create a real domain.
    children=[b.get("scopeId") for b in task["branches"] if b.get("scopeId")]
    assert children and len(set(children))==len(children)
    n=len(supplier["calls"])
    for child in children:
        r=page.request.post(url+"/api/v2/changes/scope-grant",headers=session_headers(page,url),
                            data={**path_query(page,url,path),"scopeId":child,"actions":["domain"],"allowed":True})
        assert_refused(r,"child cannot grant domain")
        r=page.request.post(url+GUIDE+"/chat",headers=session_headers(page,url),
                            data={**path_query(page,url,path),"scopeId":child,"prompt":"child must not submit",
                                  "skillId":"builtin:domain","skillVersion":1,"domainMode":"domain"})
        assert_refused(r,"child cannot propose or submit")
    assert len(supplier["calls"])==n
    unchanged(evidence,"actual_child_scopes_cannot_grant_or_submit",before,path)
    evidence.mark("C5_child_scope_ids_real_no_provider_or_formal_action",childScopes=children,parentScope=scope["id"],extraCalls=0)

def assert_fragment_budget(evidence,supplier,protocol,req,task,n,tag):
    rows=supplier["calls"][n:]
    actual=protocol.assert_scope(rows,req["branches"])
    proof=protocol.record()
    assert len(actual)<=req["maxCalls"] and proof["peakConcurrent"]<=req["maxConcurrent"]
    usage=task["usage"]
    assert usage["calls"]==len(actual) and usage["inputChars"]<=req["maxInputChars"]
    assert usage["outputTokens"]<=req["maxOutputTokens"]
    assert all(not c["credentialInPayload"] and not c["credentialInHeader"] for c in actual)
    for p in supplier["raw"][n:]:
        raw=json.dumps(p,ensure_ascii=False);assert all(x not in raw for x in PRIVATE_MARKERS)
    evidence.mark(tag+"_actual_supplier_parallel_budget_and_scope",actualCalls=len(actual),usage=usage,
                  actualPeak=proof["peakConcurrent"],provider=proof,onlyAuthorizedFragments=True,noPaidFallback=True)
    return proof

def planning_output(fixture):
    return [
      item("ai-galaxy","plan","人工智能","领域层级：本主题属于人工智能",fixture,("t",),level="cross-domain"),
      item("ml-planet","plan","机器学习 / 深度学习","星球主题：Transformer 置于深度学习",fixture,("t",),level="chapter"),
      item("attention","knowledge","注意力机制","现有主题，Q/K/V 需要解释",fixture,("t",),level="concept"),
      item("matrix","knowledge","矩阵乘法","独立数学前置，复用现有知识",fixture,("m",),level="cross-domain"),
      item("query-operation","knowledge","Query-Key 点积","运算层：由查询和键得到相关分数",fixture,("t",),depends=("attention",),level="operation"),
      item("position","knowledge","位置编码","当前目标之外的延伸候选，可忽略",fixture,("t",),level="concept"),
      item("analogy","analogy","注意力与矩阵乘法类比","操作相似但需独立核验，不能冒充正式边",fixture,("t","m"),
           depends=("attention","matrix"),sourceId="attention",targetId="matrix",level="cross-domain")
    ]

def chapters_output(fixture):
    return [
      item("amb-cache","knowledge","缓存","两个实际同名笔记的含义不同，必须明确稳定身份",fixture,("a","b"),level="concept"),
      item("cache-index","knowledge","缓存索引应用","需要先确定缓存的身份",fixture,("a",),depends=("amb-cache",),level="operation"),
      item("vm","knowledge","虚拟内存","独立地址转换和页表分支，不依赖两个缓存",fixture,("v",),level="chapter"),
      item("cache-edge","relation","缓存索引的依赖","端点需先消歧且需另审",fixture,("a",),depends=("cache-index","amb-cache"),
           sourceId="cache-index",targetId="amb-cache",level="operation")
    ]


def await_review(page,drawer,task):
    view=task_panel(drawer,task)
    for b in task["branches"]:
        row=view.locator("[data-c5-branch-id='"+b["id"]+"']")
        expect(row).to_be_visible(timeout=15000)
        if b["status"]=="timeout":expect(row).to_contain_text("超时",timeout=15000)
        elif b["status"]=="ready":expect(row).to_contain_text("候选已就绪",timeout=15000)
    return view

def reopen_task(page,drawer,task):
    button(drawer,"候选任务与检查点").click()
    row=drawer.locator("[data-c5-task-row='"+task["id"]+"']")
    expect(row).to_be_visible(timeout=15000);row.click()
    return task_panel(drawer,task)

def ignore_position(page,evidence,url,path,drawer,task):
    view=task_panel(drawer,task);pos=candidate(task,"knowledge","位置编码")
    row=candidate_row(view,pos)
    button(row,"忽略此候选").click()
    before=structural_tables(path)
    with page.expect_response(response_is("POST",ANALYSIS+"/tasks/"+task["id"]+"/ignore")) as done:
        button(row,"确认忽略候选").click()
    after=ok(done.value)
    assert after["version"]>task["version"]
    assert next(i for i in after["items"] if i["id"]==pos["id"])["status"]=="ignored"
    view=task_panel(drawer,after)
    expect(view.locator("[data-c5-candidate-id='"+pos["id"]+"']")).to_have_count(0)
    view.get_by_role("checkbox",name="显示已忽略候选").check()
    expect(candidate_row(view,pos)).to_have_attribute("data-c5-candidate-status","ignored")
    evidence.shot(page,"actual-position-encoding-ignored-visible-only-on-request")
    view.get_by_role("checkbox",name="显示已忽略候选").uncheck()
    expect(view.locator("[data-c5-candidate-id='"+pos["id"]+"']")).to_have_count(0)
    unchanged(evidence,"ignore_candidate_current_source_version_zero_formal_write",before,path)
    return after

def domain_from_analysis(page,evidence,url,path,drawer,task,selected,fixture,*,tag,confirm_now=True):
    view=task_panel(drawer,task);old=structural_tables(path);oldnotes=local_notes(page,url);oldlinks=active_links(page,url)
    for row in selected:
        box=candidate_row(view,row).get_by_role("checkbox",name="选择候选 "+row["title"],exact=True)
        expect(box).to_be_enabled();box.check();expect(box).to_be_checked()
    with page.expect_response(response_is("POST",ANALYSIS+"/tasks/"+task["id"]+"/domain-preview"),timeout=25000) as wire:
        button(view,"预览所选知识建域").click()
    actual=wire.value.request.post_data_json
    assert set(actual["selected"])=={x["id"] for x in selected}
    preview=ok(wire.value);c4_review(page,preview)
    unchanged(evidence,tag+"_parent_selected_C4_preview_zero_write",old,path)
    evidence.shot(page,"actual-"+tag+"-C4-approval-preview")
    if not confirm_now:return preview
    receipt=apply_real(page,evidence,url,path,preview,keyboard=True)
    assert all(local_notes(page,url)[k]==n for k,n in oldnotes.items())
    assert all(x in active_links(page,url) for x in oldlinks)
    assert all(x["kind"]=="投影" for x in active_links(page,url) if x not in oldlinks)
    check_learning_unchanged(path,old)
    page.keyboard.press("Escape")
    expect(drawer).to_be_visible(timeout=18000)
    # C4 native and C5 task surfaces retain actual candidate ID after return;
    # no temporary text or graph is converted into a real relationship.
    evidence.mark(tag+"_actual_user_confirmed_C4_closure",taskId=task["id"],changeId=receipt["changeId"],
                  candidateIds=actual["selected"],created=receipt["createdKnowledge"],reused=receipt["reusedKnowledge"],
                  noFormalRelationOrLearning=True)
    return receipt

def planning_and_ignore(page,evidence,url,path,supplier,panel,scope,drawer,fixture,*,business_only=False):
    branches=[branch(fixture,"branch-1","注意力的多层补齐","明确 Transformer 定义、领域、章节、运算及数学前置",("t","m"),MODEL_A)]
    req=analysis_request(scope,fixture,"planning",branches,"Transformer 注意力机制的真实多层规划；保留候选，不建正式知识",concurrent=1,calls=3,timeout=5)
    output=planning_output(fixture);protocol=BranchProtocol(supplier,fixture,{"branch-1":output})
    started,before,n=actual_preview_start(page,evidence,url,path,supplier,drawer,scope,fixture,req,protocol,label="attention-multilevel")
    task=wait_task(page,url,path,started["id"])
    assert task["status"]=="ready" and not task["missing"]
    view=await_review(page,drawer,task)
    assert {"plan","knowledge","analogy"} <= {i["kind"] for i in task["items"]}
    # Real local JR43 state: one historical verified cache knowledge ID,
    # the independently unverified prerequisite matrix, and one active goal.
    recommendation=task["recommendation"]
    assert recommendation["verifiedUnits"]==1 and recommendation["domainVerifiedUnits"]==0, recommendation
    assert recommendation["prerequisiteGaps"]==1 and recommendation["activeGoals"]==1 and recommendation["writesPerformed"]==0, recommendation
    panel_rec=view.locator("[data-c5-recommendation]");expect(panel_rec).to_be_visible(timeout=15000)
    expect(panel_rec).to_contain_text("本地学习状态建议")
    evidence.mark("actual_C5_JR43_canonical_knowledge_identity_and_live_local_recommendation",recommendation=recommendation)
    assert {"chapter","concept","operation","cross-domain"}<={i.get("level") for i in task["items"]}
    matrix=candidate(task,"knowledge","矩阵乘法")
    assert matrix["binding"]==fixture["notes"]["m"]["note"]["id"]
    analogy=candidate(task,"analogy","注意力与矩阵乘法类比");assert analogy.get("sourceId") and analogy.get("targetId")
    candidate_row(view,analogy).scroll_into_view_if_needed()
    expect(candidate_row(view,analogy)).to_contain_text("不是独立核验证据或正式知识依赖")
    evidence.shot(page,"actual-multilevel-plans-and-cross-domain-analogy")
    page.set_viewport_size(MOBILE);no_overflow(page,view)
    evidence.shot(page,"actual-C5-analysis-mobile-candidates")
    page.set_viewport_size(SIZE)
    # Candidate visibility is just a view setting; actual stable formal
    # coordinates stay unchanged. Ignoring is a separate persistent action.
    body_ids={b["id"] for b in state(page,url)[1]}
    anchors=view.locator("[data-c5-map-body]").evaluate_all("nodes=>nodes.map(n=>n.getAttribute('data-c5-map-body'))")
    assert set(anchors)==body_ids
    view.get_by_role("checkbox",name="显示探索候选").uncheck()
    expect(view.locator("[data-c5-candidate-id]")).to_have_count(0)
    assert view.locator("[data-c5-map-body]").evaluate_all("nodes=>nodes.map(n=>n.getAttribute('data-c5-map-body'))")==anchors
    view.get_by_role("checkbox",name="显示探索候选").check()
    expect(candidate_row(view,matrix)).to_be_visible()
    # Exact actual original fragment reader; returning does not convert it.
    row=candidate_row(view,matrix);row.get_by_text(re.compile(r"^原始证据")).click()
    button(row,"查看原始依据").click()
    reader=page.get_by_test_id("v2r-c3-evidence-reader");expect(reader).to_be_visible(timeout=15000)
    expect(reader).to_contain_text(FRAGMENT_M)
    evidence.shot(page,"actual-C5-candidate-original-canonical-evidence")
    page.keyboard.press("Escape");expect(drawer).to_be_visible(timeout=15000)
    unchanged(evidence,"ordinary_multilevel_plan_analogy_visibility_and_original_read_no_formal_write",before,path)
    actual=assert_fragment_budget(evidence,supplier,protocol,req,task,n,"attention")
    assert actual["peakConcurrent"]==1 and len(actual["receiptIds"])==1
    task=ignore_position(page,evidence,url,path,drawer,task)
    view=reopen_task(page,drawer,task)
    expect(view.locator("[data-c5-candidate-id='"+candidate(task,"knowledge","位置编码")["id"]+"']")).to_have_count(0)
    # Repeat same original source with actual provider, same ignore key.
    repeat_req={**req,"branches":[{**req["branches"][0],"model":MODEL_B}]}
    repeat=BranchProtocol(supplier,fixture,{"branch-1":output},probe_branch="branch-1")
    started2,pre2,n2=actual_preview_start(page,evidence,url,path,supplier,drawer,scope,fixture,repeat_req,repeat,label="same-source-repeat")
    again=wait_task(page,url,path,started2["id"]);assert again["status"]=="ready"
    ignored=candidate(again,"knowledge","位置编码")
    assert ignored["status"]=="ignored",ignored
    view=await_review(page,drawer,again)
    expect(view.locator("[data-c5-candidate-id='"+ignored["id"]+"']")).to_have_count(0)
    proof=assert_fragment_budget(evidence,supplier,repeat,repeat_req,again,n2,"same_source_repeat_alternate_model")
    assert proof["callsByBranch"]=={"branch-1":3} and any(x["stage"]=="probe" for x in proof["started"]) and len(proof["receiptIds"])==1
    unchanged(evidence,"same_source_ignored_candidate_does_not_reprompt_or_write",pre2,path)
    # Render real active candidate overlay before selected knowledge changes
    # the shared source binding. It may legitimately invalidate that advice.
    if business_only:
        # R08 same frozen candidate already executed native art, routes and
        # exact return. For a complementary run use actual reload to reopen
        # the exact checkpoint, without repeating the high-GPU test.
        page.reload(wait_until="domcontentloaded");expect(wb(page)).to_be_visible();proof_no_gpu(page)
    else:
        real_orbit_art(page,evidence,url,path,fixture,again)
        actual_ground_candidate(page,evidence,url,path,fixture)
        actual_cross_world_c5(page,evidence,url,path,fixture)
    # Re-open the same actual task from the workbench, not a replacement.
    wb(page).get_by_text("更多",exact=True).click()
    wb(page).get_by_test_id("v2r-open-analysis").click()
    drawer=page.get_by_test_id("v2r-analysis-drawer");expect(drawer).to_be_visible(timeout=15000)
    view=reopen_task(page,drawer,again)
    again=analysis_task(page,url,path,again["id"])
    matrix=candidate(again,"knowledge","矩阵乘法")
    original=fixture["notes"]["m"]["note"];oldplot=fixture["plots"]["m"]
    receipt=domain_from_analysis(page,evidence,url,path,drawer,again,[matrix],fixture,tag="selected-matrix")
    assert not receipt["createdKnowledge"] and any(r["noteId"]==original["id"] and r["knowledgeId"]==oldplot["knowledgeId"] for r in receipt["reusedKnowledge"])
    assert local_notes(page,url)[original["id"]]==original
    assert get_plot(surface(page,url,path,fixture["notes"]["m"]["planet"]),original["id"])==oldplot
    target=fixture["domains"][1][1]["id"]
    assert any(l["node"]==original["id"] and l["target"]==target and l["kind"]=="投影" for l in active_links(page,url))
    return again,drawer

def parallel_chapters(page,evidence,url,path,supplier,drawer,scope,fixture):
    branches=[branch(fixture,"branch-1","缓存和独立虚拟内存","分析同名缓存、依赖项及独立虚拟内存",("a","b","v"),MODEL_A),
              branch(fixture,"branch-2","补充章节（受限故障）","仅分析另一章节有限片段",("t",),MODEL_B)]
    req=analysis_request(scope,fixture,"chapters",branches,"CSAPP 多章节候选分析",concurrent=2,calls=4,outputs=300,timeout=2)
    protocol=BranchProtocol(supplier,fixture,{"branch-1":chapters_output(fixture),
                 "branch-2":[item("late","knowledge","超时章节迟到候选不得进入",fixture["notes"]["t"]["text"],fixture,("t",))]},
                 behavior={"branch-2":"timeout"},barrier_parties=2,delay=3.4,probe_branch="branch-2")
    start,base,n=actual_preview_start(page,evidence,url,path,supplier,drawer,scope,fixture,req,protocol,label="parallel-chapters")
    task=wait_task(page,url,path,start["id"]);view=await_review(page,drawer,task)
    assert task["status"]=="partial" and task["missing"],task
    byid={b["id"]:b for b in task["branches"]}
    assert byid["branch-1"]["status"]=="ready" and byid["branch-2"]["status"]=="timeout"
    assert byid["branch-1"]["model"]==MODEL_A and byid["branch-2"]["model"]==MODEL_B
    amb=candidate(task,"knowledge","缓存");child=candidate(task,"knowledge","缓存索引应用")
    vm=candidate(task,"knowledge","虚拟内存");edge=candidate(task,"relation","缓存索引的依赖")
    assert amb["status"]=="ambiguous" and not amb.get("binding")
    assert {r["noteId"] for r in amb["matches"]}=={fixture["notes"]["a"]["note"]["id"],fixture["notes"]["b"]["note"]["id"]}
    assert child["status"]=="blocked" and amb["id"] in child["dependsOn"] and edge["status"]=="blocked"
    assert vm["status"]=="candidate" and not vm["dependsOn"]
    expect(candidate_row(view,amb).get_by_role("checkbox")).to_have_count(0)
    expect(candidate_row(view,child).get_by_role("checkbox")).to_have_count(0)
    assert all(x["title"]!="超时章节迟到候选不得进入" for x in task["items"])
    expect(view).to_contain_text("尚未覆盖的章节")
    evidence.shot(page,"actual-C5-parallel-timeout-missing-chapter-and-cache-ambiguity")
    # Root scope is the only possible approving caller. Actual timeout may
    # still have a socket worker alive, but no late candidate or followup.
    wait_until=time.monotonic()+4
    while protocol.record()["finished"] and protocol.active and time.monotonic()<wait_until:page.wait_for_timeout(100)
    again=analysis_task(page,url,path,task["id"])
    assert again["items"]==task["items"] and again["status"]==task["status"]
    proof=assert_fragment_budget(evidence,supplier,protocol,req,task,n,"parallel_two_real_chapters")
    assert proof["peakConcurrent"]==2 and proof["callsByBranch"]=={"branch-1":2,"branch-2":2} and len(proof["receiptIds"])==1
    scope_boundaries(page,evidence,url,path,supplier,scope,task,base)
    assert_refused(api(page,url,path,"/tasks/"+task["id"]+"/domain-preview",payload=dict(version=task["version"],selected=[amb["id"],child["id"]])),"ambiguous parent cannot preview")
    unchanged(evidence,"actual_ambiguity_and_transitive_branch_blocks_no_formal_write",base,path)
    old=get_plot(surface(page,url,path,fixture["notes"]["a"]["planet"]),fixture["notes"]["a"]["note"]["id"])
    receipt=domain_from_analysis(page,evidence,url,path,drawer,task,[vm],fixture,tag="independent-virtual-memory")
    assert len(receipt["createdKnowledge"])==1 and not receipt["reusedKnowledge"]
    new=receipt["createdKnowledge"][0];p=get_plot(surface(page,url,path,fixture["domains"][0][1]),new["noteId"])
    assert p["status"]=="pending" and p["stage"]==0
    assert get_plot(surface(page,url,path,fixture["notes"]["a"]["planet"]),fixture["notes"]["a"]["note"]["id"])==old
    # Resolve by actual stable identity, then require fresh C5 version and
    # another C4 approval. A different cache source remains untouched.
    latest=analysis_task(page,url,path,task["id"]);view=task_panel(drawer,latest)
    ambiguity=candidate(latest,"knowledge","缓存");row=candidate_row(view,ambiguity)
    row.get_by_label("已有知识绑定").select_option(fixture["notes"]["a"]["note"]["id"])
    before=structural_tables(path)
    with page.expect_response(response_is("POST",ANALYSIS+"/tasks/"+latest["id"]+"/resolve")) as done:
        button(row,"确认所选身份").click()
    resolved=ok(done.value)
    assert resolved["version"]>latest["version"]
    bound=candidate(resolved,"knowledge","缓存");dep=candidate(resolved,"knowledge","缓存索引应用")
    assert bound["binding"]==fixture["notes"]["a"]["note"]["id"] and dep["status"]=="candidate"
    assert_refused(api(page,url,path,"/tasks/"+latest["id"]+"/domain-preview",payload=dict(version=latest["version"],selected=[amb["id"],child["id"]])),"old ambiguity version")
    unchanged(evidence,"actual_explicit_same_name_identity_resolution_not_formal_write",before,path)
    evidence.shot(page,"actual-C5-same-name-explicit-stable-resolution")
    # Existing task scope was created before the new independent formal note.
    # Only reuse original cache and its still uncreated dependent; not silently
    # recapture or duplicate the already-completed virtual memory branch.
    receipt2=domain_from_analysis(page,evidence,url,path,drawer,resolved,[bound,dep],fixture,tag="resolved-cache-and-dependent")
    assert any(r["noteId"]==fixture["notes"]["a"]["note"]["id"] for r in receipt2["reusedKnowledge"])
    assert len(receipt2["createdKnowledge"])==1
    assert get_plot(surface(page,url,path,fixture["domains"][0][1]),new["noteId"])==p
    assert local_notes(page,url)[fixture["notes"]["b"]["note"]["id"]]==fixture["notes"]["b"]["note"]
    return task


def prepare_budget_and_cancel_tests(page,evidence,url,path,supplier,drawer,scope,fixture):
    # Restricted source not in the original parent task; an actual raw
    # analyst request may not use arbitrary note IDs to expand scope.
    page.keyboard.press("Escape")
    panel=page.get_by_role("complementary",name="工作台工具")
    if panel.is_visible():close_guide(page,panel)
    expect(wb(page)).to_be_visible(timeout=15000)
    dropdown=wb(page).locator("details.v2rw-global-menu[open]")
    if dropdown.count():dropdown.locator("summary").click();expect(dropdown).to_have_count(0)
    hidden=note_capture(page,"# C5 unapproved original\n\nC5_PRIVATE_UNAPPROVED_NOTE_NOT_SENT","C5 synthetic unapproved")
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
    top=wb(page).get_by_text("更多",exact=True);top.click()
    wb(page).get_by_test_id("v2r-open-analysis").click()
    drawer=page.get_by_test_id("v2r-analysis-drawer");expect(drawer).to_be_visible()
    base=structural_tables(path);n=len(supplier["calls"])
    b=branch(fixture,"branch-1","范围反例","不得读取未授权资料",("a",))
    b["fragments"].append(fragment(hidden,"C5_PRIVATE_UNAPPROVED_NOTE_NOT_SENT"))
    req=analysis_request(scope,fixture,"chapters",[b],"C5 实际范围拒绝",calls=2,timeout=2)
    assert_refused(api(page,url,path,"/preview",payload=req),"unapproved original outside scope")
    assert len(supplier["calls"])==n
    unchanged(evidence,"C5_unapproved_note_outside_parent_scope_refused_before_provider",base,path)
    # Budget too small for actual prompt plus tool schema. Both preview and
    # start can enforce but provider dispatch may never take place.
    b=branch(fixture,"branch-1","输入预算反例","真实完整输入字符预算",("a",))
    req=analysis_request(scope,fixture,"chapters",[b],"C5 API 完整预算，不能仅按人类提示计算",calls=2,input_chars=1,timeout=2)
    response=api(page,url,path,"/preview",payload=req)
    if response.ok:
        p=ok(response);started=api(page,url,path,"/start",payload={"previewToken":p["previewToken"]})
        if started.ok:
            terminal=wait_task(page,url,path,ok(started)["id"])
            assert terminal["status"]=="failed" and terminal["usage"]["calls"]==0 and not terminal["items"]
        else:assert_refused(started,"one-character input budget")
    else:assert_refused(response,"one-character input budget")
    assert len(supplier["calls"])==n
    unchanged(evidence,"actual_full_input_budget_refuses_before_dispatch",base,path)
    # Attempt one call where native protocol normally requires at least two.
    # An implementation may refuse it before dispatch or preserve a partial
    # candidate with explicit followup-missing reason. It may never overspend.
    req=analysis_request(scope,fixture,"chapters",[b],"C5 单次调用不能偷发第二次",concurrent=1,calls=1,outputs=100,timeout=3)
    protocol=BranchProtocol(supplier,fixture,{"branch-1":[item("one","knowledge","单次候选", "不能跳过审批",fixture,("a",))]})
    n=len(supplier["calls"]);protocol.attach()
    p=api(page,url,path,"/preview",payload=req)
    if p.ok:
        plan=ok(p);result=api(page,url,path,"/start",payload={"previewToken":plan["previewToken"]})
        if result.ok:
            task=wait_task(page,url,path,ok(result)["id"])
            assert task["usage"]["calls"]<=1 and task["status"] in ("partial","failed","ready")
            assert len(supplier["calls"])-n<=1
            assert not protocol.record()["receiptIds"],"followup executed despite one-call budget"
            evidence.mark("actual_one_call_budget_never_dispatches_second",actualCalls=len(supplier["calls"])-n,status=task["status"],missing=task["missing"])
        else:assert_refused(result,"single-call preflight")
    else:assert_refused(p,"single-call preview")
    assert len(supplier["calls"])-n<=1
    unchanged(evidence,"single_call_budget_no_formal_write",base,path)
    supplier["behavior"]="normal"
    return drawer

def cancel_and_revoke(page,evidence,url,path,supplier,drawer,scope,fixture):
    drawer=prepare_budget_and_cancel_tests(page,evidence,url,path,supplier,drawer,scope,fixture)
    # Actual in-flight HTTP request is intentionally held on controlled loopback.
    b=branch(fixture,"branch-1","等待取消的章节","发送获准小片段后等待用户取消",("a",),MODEL_A)
    req=analysis_request(scope,fixture,"chapters",[b],"C5 实际进行中的取消",concurrent=1,calls=2,outputs=100,timeout=8)
    p=BranchProtocol(supplier,fixture,{"branch-1":[item("late","knowledge","取消迟到项禁止收录","真实取消后迟到",fixture,("a",))]},behavior={"branch-1":"hold"})
    started,base,n=actual_preview_start(page,evidence,url,path,supplier,drawer,scope,fixture,req,p,label="cancel-inflight")
    assert p.entered.wait(5)
    view=task_panel(drawer,started);button(view,"取消分析任务").click()
    with page.expect_response(response_is("POST",ANALYSIS+"/tasks/"+started["id"]+"/cancel")) as done:
        button(view,"确认取消分析任务").click()
    cancelled=ok(done.value);assert cancelled["status"]=="cancelled"
    p.released.set()
    end=time.monotonic()+5
    while p.active and time.monotonic()<end:page.wait_for_timeout(100)
    page.wait_for_timeout(500)
    after=analysis_task(page,url,path,started["id"])
    assert after["status"]=="cancelled" and not after["items"]
    assert len(supplier["calls"])-n==1 and not p.record()["receiptIds"]
    unchanged(evidence,"real_user_cancel_ignores_late_provider_no_formal_write",base,path)
    evidence.shot(page,"actual-C5-inflight-cancel-and-late-discard")
    supplier["behavior"]="normal"
    # Separate actual new analysis; this time revoke/cancel the parent scope
    # while the child supplier transport is in flight. No downstream tool
    # result may become an eligible candidate, nor issue a paid followup.
    req["prompt"]="C5 实际撤销父任务权限"
    p=BranchProtocol(supplier,fixture,{"branch-1":[item("late-revoked","knowledge","撤权迟到不得登记","来自旧授权",fixture,("a",))]},behavior={"branch-1":"hold"})
    started,base,n=actual_preview_start(page,evidence,url,path,supplier,drawer,scope,fixture,req,p,label="revoke-inflight")
    assert p.entered.wait(5)
    # Revoke the exact parent via production guide scopes API. This is not a
    # mocked capability flag; it revokes precisely the current real task.
    response=page.request.post(url+GUIDE+"/scopes/"+scope["id"]+"/cancel",headers=session_headers(page,url),
                               data=path_query(page,url,path))
    assert response.ok
    p.released.set()
    final=wait_task(page,url,path,started["id"])
    assert final["status"] in ("invalidated","cancelled") and not final["items"],final
    page.wait_for_timeout(400)
    assert len(supplier["calls"])-n==1 and not p.record()["receiptIds"]
    assert_refused(api(page,url,path,"/tasks/"+started["id"]+"/domain-preview",payload=dict(version=final["version"],selected=["late-revoked"])),
                    "revoked parent cannot make approved candidate")
    unchanged(evidence,"real_revocation_of_parent_scope_discards_late_provider",base,path)
    evidence.shot(page,"actual-C5-inflight-parent-revoked")
    supplier["behavior"]="normal"


ART_TRACE=r"""
(() => {
 const rows=[];window.__c5Frames=rows;
 const observe=records=>{
   if(window.__c5FairFrameSample)return;
   const canvases=new Set();
   for(const r of records)if(r.type==='attributes'&&r.target.matches?.('canvas[data-testid=v2r-space-canvas]'))canvases.add(r.target);
   for(const c of canvases){
     if(c.dataset.cameraPosition&&c.dataset.c5ArtDrawn)
       rows.push({ms:performance.now(),scope:c.closest('[data-testid=v2r-universe-scene]')?.dataset.scopeId,
         camera:JSON.parse(c.dataset.cameraPosition),target:JSON.parse(c.dataset.cameraTarget),art:JSON.parse(c.dataset.c5ArtDrawn),draws:window.__b1Graphics?.draws||0});
   }
   if(rows.length>4000)rows.splice(0,rows.length-4000);
 };
 new MutationObserver(observe).observe(document,{subtree:true,attributes:true,attributeFilter:['data-camera-position']});
})();
"""

def frame_trace(page,tag,evidence,start):
    rows=page.evaluate("()=>window.__c5Frames.slice("+str(start)+")")
    # Observe actual render callback attribute, not fabricated FPS from GPU
    # calls. An on-demand viewer may idle at low cadence intentionally.
    assert len(rows)>=3,rows
    actual=[r for i,r in enumerate(rows) if i==0 or r["draws"]>rows[i-1]["draws"]]
    assert len(actual)>=3 and all(x["draws"]>0 for x in actual)
    frame_ms=[round(b["ms"]-a["ms"],3) for a,b in zip(actual,actual[1:])]
    assert frame_ms and all(x>=0 for x in frame_ms)
    order=sorted(frame_ms)
    rec=dict(count=len(actual),durationMs=round(actual[-1]["ms"]-actual[0]["ms"],3),
             p50Ms=order[len(order)//2],p95Ms=order[min(len(order)-1,int(len(order)*.95))],maxMs=max(order),
             over33ms=sum(x>33.4 for x in order),actualDrawDelta=actual[-1]["draws"]-actual[0]["draws"])
    (evidence.output/(tag+"-actual-render-frames.json")).write_text(json.dumps(actual,ensure_ascii=False,indent=2),"utf8")
    evidence.mark(tag+"_actual_native_render_intervals",samples=rec,onDemandViewer=True,notSLA=True)
    return rec

def fair_actual_raf(page,canvas,tag,evidence):
    # A single lightweight rAF sampler with only the actual draw-counter
    # read per frame; no DOM/MutationObserver serialization, screenshots,
    # or locator waits during the sampled period. Real trusted pointer drag
    # drives the product's demand-based native renderer, not an idle scene.
    box=canvas.bounding_box();assert box
    start_pose=camera_pose(page)
    page.wait_for_timeout(800)
    page.evaluate("""()=>{window.__c5FairFrameSample=true;window.__c5RafRows=[];window.__c5RafRunning=true;const sample=(t)=>{if(!window.__c5RafRunning)return;window.__c5RafRows.push([t,window.__b1Graphics.draws]);requestAnimationFrame(sample)};requestAnimationFrame(sample)}""")
    cx=box['x']+.5*box['width'];cy=box['y']+.5*box['height']
    page.mouse.move(cx,cy);page.mouse.down(button="right")
    start=time.monotonic();inputs=0
    from math import sin,cos
    try:
      while time.monotonic()-start<4:
        phase=(time.monotonic()-start)*2.1
        page.mouse.move(cx+55*sin(phase),cy+28*cos(phase));inputs+=1
    finally:page.mouse.up(button="right")
    rows=page.evaluate("()=>{window.__c5RafRunning=false;window.__c5FairFrameSample=false;return window.__c5RafRows}")
    assert len(rows)>12 and rows[-1][1]>rows[0][1] and inputs>12,(len(rows),inputs,rows[-3:])
    actual=[r for i,r in enumerate(rows) if i>0 and r[1]>rows[i-1][1]]
    assert len(actual)>10
    end_pose=camera_pose(page);assert compare_camera(start_pose,end_pose)>1e-3,(start_pose,end_pose,"trusted pan must actually move camera")
    def stats(frames):
      intervals=sorted(round(b[0]-a[0],3) for a,b in zip(frames,frames[1:]))
      return dict(frames=len(frames),durationMs=round(frames[-1][0]-frames[0][0],3),p50Ms=intervals[len(intervals)//2],p95Ms=intervals[min(len(intervals)-1,int(.95*len(intervals)))],maxMs=max(intervals),over33ms=sum(i>33.4 for i in intervals))
    rec=dict(allRAF=stats(rows),actualDrawRAF=stats(actual),nativeDrawCount=rows[-1][1]-rows[0][1],trustedPointerMoves=inputs,viewport=page.viewport_size,canvasPixels=canvas.evaluate('c=>[c.width,c.height]'),initialCamera=start_pose,finalCamera=end_pose,devicePixelRatio=page.evaluate('devicePixelRatio'))
    (evidence.output/(tag+'-fair-raf-raw.json')).write_text(json.dumps(rows), 'utf8')
    evidence.mark(tag+'_actual_fair_RAF_and_native_draw',**rec)
    # No camera injection; the path records the actual final camera.
    return rec

def actual_camera_zoom(page,canvas,delta,*,repeats=6):
    before=camera_pose(page);box=canvas.bounding_box();assert box
    page.mouse.move(box["x"]+box["width"]*.5,box["y"]+box["height"]*.5)
    for _ in range(repeats):
        page.mouse.wheel(0,delta);page.wait_for_timeout(85)
    page.wait_for_function("""old=>{let c=document.querySelector('canvas[data-testid=v2r-space-canvas]');return c&&JSON.stringify(JSON.parse(c.dataset.cameraPosition))!==JSON.stringify(old)}""",
        arg=before["position"],timeout=10000)
    after=camera_pose(page)
    assert compare_camera(before,after)>1e-3
    return before,after

def actual_empty_universe(page,evidence,url,path):
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
    before=structural_tables(path)
    assert state(page,url)[1]==[]
    button(wb(page),"查看三维宇宙").click()
    live=scene(page);expect(live).to_have_attribute("data-renderer","webgl2",timeout=25000)
    canvas=live.get_by_test_id("v2r-space-canvas")
    expect(canvas).to_have_attribute("data-c5-art-drawn",re.compile("cognition-core:cognition-instrument-v1"),timeout=25000)
    for name in ("A10 star layer 0","A10 star layer 1","A10 star layer 2","A10 diffuse filaments","A2 distant dust"):
        expect(canvas).to_have_attribute("data-deep-space-layers",re.compile(name),timeout=25000)
    start=page.evaluate("()=>window.__c5Frames.length")
    evidence.shot(page,"actual-empty-universe-new-instrument-far")
    camera0,camera1=actual_camera_zoom(page,canvas,-300,repeats=9)
    expect(canvas).to_have_attribute("data-c5-art-drawn",re.compile("cognition-core:cognition-instrument-v1"),timeout=15000)
    evidence.shot(page,"actual-empty-universe-new-instrument-near")
    expect(canvas).to_have_attribute("data-c5-art-drawn",re.compile("cognition-core:cognition-instrument-v1:near"),timeout=12000)
    actual_camera_zoom(page,canvas,300,repeats=14)
    import math
    if math.dist(camera_pose(page)["position"],camera_pose(page)["target"])<=35:
        actual_camera_zoom(page,canvas,300,repeats=5)
    expect(canvas).to_have_attribute("data-c5-art-drawn",re.compile("cognition-core:cognition-instrument-v1:far"),timeout=12000)
    frame_trace(page,"empty-core-interactive",evidence,start)
    fair_actual_raf(page,canvas,"empty-core",evidence)
    assert not state(page,url)[1]
    button(live,"返回工作台").click();expect(live).to_have_count(0)
    before_draw=graphics(page)["draws"];page.wait_for_timeout(400)
    assert graphics(page)["draws"]==before_draw and not graphics(page)["canvases"]
    unchanged(evidence,"empty_real_universe_C5_core_art_only_no_body_creation",before,path)
    evidence.mark("actual_empty_C5_cognition_core_and_original_deep_space",nativeDrawTag="cognition-core:cognition-instrument-v1",
                  farCamera=camera0,nearCamera=camera1,zeroRealBodies=True,noRenderAfterClose=True)
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)

def formal_visual_fixture(page,evidence,url,path,fixture):
    # Explicit real formal C3 relationship between two distinct authorised
    # stable originals; NOT inferred from AI suggestion or same name.
    from c3_browser import relation_operation,source_operation,preview,open_changes,change_card,real_confirm,close_changes,relation_for
    a=fixture["notes"]["a"]["note"];m=fixture["notes"]["m"]["note"]
    rel=relation_operation("c5-visual-formal",a["id"],m["id"],kind="依赖")
    proof=source_operation("c5-visual-proof",rel["id"],a,"在明确测试边界内的正式联系","C5 synthetic independent QA")
    proof["evidence"].update(offset=fixture["notes"]["a"]["fragment"]["offset"],length=fixture["notes"]["a"]["fragment"]["length"])
    proof["dependsOn"]=[rel["id"]]
    pre=structural_tables(path);plan=ok(preview(page,url,path,"C5 正式跨域视觉夹具",[rel,proof]))
    unchanged(evidence,"visual_formal_fixture_actual_C3_preview_no_write",pre,path)
    panel=open_changes(page);change_card(panel,plan).click();real_confirm(page,panel,plan,keyboard=True)
    [edge]=relation_for(page,url,path,a["id"],m["id"])
    close_changes(page,panel)
    goal,route,_=create_learning_route(page,evidence,url,path,[fixture["plots"]["t"],fixture["plots"]["a"],fixture["plots"]["m"]])
    evidence.mark("C5_actual_existing_formal_and_learning_route_fixture",edgeId=edge["id"],goalId=goal["id"],routeId=route["id"],
                  formalSource=a["id"],formalTarget=m["id"],notAI=True)
    fixture["edge"]=edge;fixture["route"]=route

def check_asset_bytes(page,url):
    paths=page.evaluate("()=>performance.getEntriesByType('resource').map(e=>new URL(e.name).pathname)")
    receipt={}
    for f in ("management-star","ml-planet"):
        source=ROOT/"docs/v2r/evidence/A7/celestial"/(f+".glb")
        match=[p for p in paths if re.search(f+r"-[^/]+\.glb$",p)]
        assert len(set(match))==1,match
        wire=page.request.get(url+match[0]);assert wire.ok
        raw=wire.body()
        assert raw==source.read_bytes()==(DIST/match[0].lstrip("/")).read_bytes()
        receipt[f]=dict(actualUrl=match[0],sha256=sha256(raw).hexdigest(),bytes=len(raw))
    return receipt

def route_drawn(canvas):return json.loads(canvas.get_attribute("data-orbit-navigation-drawn") or "{}")

def assert_layers(page,canvas,keys):
    page.wait_for_function("""names=>{let c=document.querySelector('canvas[data-testid=v2r-space-canvas]');if(!c?.dataset.orbitNavigationDrawn)return false;const v=JSON.parse(c.dataset.orbitNavigationDrawn);return Object.entries(names).every(([k,y])=>Array.isArray(v[k])&&Boolean(v[k].length)===y)}""",arg=keys,timeout=15000)
    v=route_drawn(canvas)
    assert all(bool(v[k])==val for k,val in keys.items())
    return v

def real_orbit_art(page,evidence,url,path,fixture,planning):
    # Call while C5 advice remains an active ready task; after the actual
    # selected matrix projection, its prior evidence scope may invalidate.
    before=structural_tables(path);nav_before=stable_formal(nav_api(page,url,path))
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
    evidence.shot(page,"actual-C5-nongpu-lightweight-overview")
    button(wb(page),"查看三维宇宙").click()
    ids=[g["id"] for g,p in fixture["domains"]]
    draw(page,"",ids);live=scene(page);canvas=live.get_by_test_id("v2r-space-canvas")
    expect(canvas).to_have_attribute("data-c5-art-drawn",re.compile("cognition-core:cognition-instrument-v1"))
    for uid in ids:expect(canvas).to_have_attribute("data-c5-art-drawn",re.compile(re.escape(uid)+":galaxy-archetypes-v1:"),timeout=15000)
    tags=json.loads(canvas.get_attribute("data-c5-art-drawn"))
    forms={x.split(":")[-2] for x in tags if ":galaxy-archetypes-v1:" in x}
    assert forms=={"spiral","elliptical","ring"},tags
    coords=positions(page,ids)
    assert {uid:v[:2] for uid,v in coords.items()}=={g["id"]:[str(g["x"]),str(g["y"])] for g,p in fixture["domains"]}
    native=canvas.bounding_box();assert native
    base_camera=camera_pose(page)
    evidence.shot(page,"actual-C5-universe-three-distinct-galaxy-forms-far")
    canvas.screenshot(path=evidence.output/"actual-C5-universe-far-native.png")
    controls=live.get_by_test_id("v2r-orbit-route-controls");expect(controls).to_be_visible()
    formal=controls.locator("[data-orbit-route-id]")
    expect(formal).to_have_count(1)
    fid=formal.get_attribute("data-orbit-route-id");assert json.loads(formal.get_attribute("data-edge-ids"))==[fixture["edge"]["id"]]
    assert "→" in formal.inner_text()
    jump=controls.get_by_role("checkbox",name="显示临时跃迁")
    if not jump.is_checked():jump.check()
    controls.get_by_label("预览起点").select_option(ids[0])
    controls.get_by_label("预览目的地").select_option(ids[1])
    learn=controls.get_by_role("checkbox",name="显示学习路线")
    if not learn.is_checked():learn.check()
    controls.get_by_label("聚焦实际学习计划").select_option(fixture["route"]["id"])
    candidate_toggle=controls.get_by_test_id("v2r-orbit-candidate-toggle")
    candidate_toggle.check()
    grey=controls.get_by_test_id("v2r-orbit-candidates");expect(grey).to_be_visible()
    grey_rows=grey.locator("[data-candidate-orbit-id]")
    expect(grey_rows.first).to_be_visible(timeout=15000)
    assert grey.locator("[data-candidate-orbit-id]").count()>0
    assert grey.locator("[data-candidate-orbit-id]").get_by_role("button").count()==0
    assert grey.get_by_role("button").all_text_contents()==["刷新候选"]
    all_layers=assert_layers(page,canvas,dict(relations=True,jump=True,learning=True,candidates=True))
    assert all_layers["relations"]==[fid]
    assert set(all_layers["relations"]).isdisjoint(all_layers["candidates"])
    assert all(id not in {edge["id"] for edge in nav_api(page,url,path)["links"]} for id in all_layers["candidates"])
    evidence.shot(page,"actual-C5-four-independent-orbit-overlays")
    canvas.screenshot(path=evidence.output/"actual-C5-four-orbit-overlays-native.png")
    # Actual visibility toggles are not graph edits, nor physical placement.
    toggle_camera=camera_pose(page)
    for name,ctl in [("candidates",candidate_toggle),("learning",learn),("jump",jump),
                     ("relations",controls.get_by_role("checkbox",name="显示正式航道"))]:
        ctl.uncheck();hidden=assert_layers(page,canvas,{name:False})
        assert compare_camera(toggle_camera,camera_pose(page))<1e-5
        ctl.check();restored=assert_layers(page,canvas,{name:True})
        assert compare_camera(toggle_camera,camera_pose(page))<1e-5
    assert {k:set(v) for k,v in route_drawn(canvas).items()}=={k:set(v) for k,v in all_layers.items()}
    # Visual proof in isolation as well as simultaneous: distinguish actual
    # formal, temporary, learning and candidate glyph styles without relying
    # on a semantic diagnostic tag or color alone.
    only_controls={"relations":controls.get_by_role("checkbox",name="显示正式航道"),"jump":jump,"learning":learn,"candidates":candidate_toggle}
    for chosen in only_controls:
      for layer,control in only_controls.items():
        if layer==chosen:control.check()
        else:control.uncheck()
      assert_layers(page,canvas,{k:k==chosen for k in only_controls})
      assert compare_camera(toggle_camera,camera_pose(page))<1e-5
      canvas.screenshot(path=evidence.output/("actual-C5-native-only-"+chosen+".png"))
    for control in only_controls.values():control.check()
    assert {k:set(v) for k,v in assert_layers(page,canvas,{k:True for k in only_controls}).items()}=={k:set(v) for k,v in all_layers.items()}
    start=page.evaluate("()=>window.__c5Frames.length")
    cam0,cam1=actual_camera_zoom(page,canvas,-180,repeats=4)
    expect(canvas).to_have_attribute("data-c5-art-drawn",re.compile("galaxy-archetypes-v1:(?:spiral|elliptical|ring):near"),timeout=12000)
    near_tags=json.loads(canvas.get_attribute("data-c5-art-drawn"))
    assert {t.split(":")[-2] for t in near_tags if ":galaxy-archetypes-v1:" in t}==forms
    evidence.shot(page,"actual-C5-universe-near-wheel")
    actual_camera_zoom(page,canvas,240,repeats=9)
    expect(canvas).to_have_attribute("data-c5-art-drawn",re.compile("galaxy-archetypes-v1:(?:spiral|elliptical|ring):far"),timeout=12000)
    far_tags=json.loads(canvas.get_attribute("data-c5-art-drawn"))
    evidence.shot(page,"actual-C5-universe-confirmed-far-LOD")
    frame_trace(page,"universe-interactive",evidence,start)
    fair_actual_raf(page,canvas,"three-galaxy-four-layer",evidence)
    # Real planet view with art from A7 and rail/tick rendering at actual
    # world anchors. Old models remain exact original byte-for-byte files.
    live.locator("[data-body-id='"+ids[0]+"']").click()
    planet_id=fixture["domains"][0][1]["id"]
    draw(page,ids[0],[planet_id]);expect(live).to_have_attribute("data-asset-state","loaded",timeout=25000)
    expect(canvas).to_have_attribute("data-orbit-rails-drawn",re.compile("orbit:"+re.escape(planet_id)),timeout=25000)
    expect(canvas).to_have_attribute("data-orbit-rails-drawn",re.compile("orbit-ticks:"+re.escape(planet_id)),timeout=25000)
    expect(canvas).to_have_attribute("data-drawn-asset-ids",re.compile(re.escape(planet_id)),timeout=25000)
    expect(canvas).to_have_attribute("data-drawn-asset-ids",re.compile("management-star:"+re.escape(ids[0])),timeout=25000)
    old_assets=check_asset_bytes(page,url)
    evidence.shot(page,"actual-C5-galaxy-original-star-planet-orbital-rails")
    canvas.screenshot(path=evidence.output/"actual-C5-galaxy-rails-native.png")
    actual_camera_zoom(page,canvas,-230,repeats=4)
    assert_layers(page,canvas,{"relations":True,"learning":True})
    scoped_camera=camera_pose(page)
    evidence.shot(page,"actual-C5-galaxy-rails-near")
    canvas.screenshot(path=evidence.output/"actual-C5-scope-CSAPP-native-near-both.png")
    scoped_controls=live.get_by_test_id("v2r-orbit-route-controls")
    rel_ctl=scoped_controls.get_by_role("checkbox",name="显示正式航道");learn_ctl=scoped_controls.get_by_role("checkbox",name="显示学习路线")
    learn_ctl.uncheck();assert_layers(page,canvas,{"relations":True,"learning":False})
    canvas.screenshot(path=evidence.output/"actual-C5-scope-CSAPP-native-formal-only.png")
    learn_ctl.check();rel_ctl.uncheck();assert_layers(page,canvas,{"relations":False,"learning":True})
    canvas.screenshot(path=evidence.output/"actual-C5-scope-CSAPP-native-learning-only.png")
    rel_ctl.check();assert_layers(page,canvas,{"relations":True,"learning":True})
    assert compare_camera(scoped_camera,camera_pose(page))<1e-5
    page.set_viewport_size(MOBILE);expect(live).to_be_visible(timeout=15000)
    no_overflow(page,live)
    evidence.shot(page,"actual-C5-mobile-vertical-orbit-controls")
    canvas.screenshot(path=evidence.output/"actual-C5-scope-CSAPP-mobile-native-both.png")
    learn_ctl.uncheck();assert_layers(page,canvas,{"relations":True,"learning":False})
    canvas.screenshot(path=evidence.output/"actual-C5-scope-CSAPP-mobile-native-formal-only.png")
    learn_ctl.check();assert_layers(page,canvas,{"relations":True,"learning":True})
    page.set_viewport_size(SIZE)
    button(live,"返回上一视角").click()
    draw(page,"",ids)
    assert route_drawn(canvas)["relations"]==[fid]
    # Math scope is an actual endpoint of the grey attention→matrix
    # candidate; unlike CSAPP it must show that real candidate, with no
    # invented temporary route to a non-local body.
    live.locator("[data-body-id='"+ids[2]+"']").click()
    draw(page,ids[2],[fixture["domains"][2][1]["id"]]);expect(live).to_have_attribute("data-asset-state","loaded",timeout=25000)
    math_ctl=live.get_by_test_id("v2r-orbit-route-controls")
    c_ctl=math_ctl.get_by_test_id("v2r-orbit-candidate-toggle");c_ctl.check()
    assert_layers(page,canvas,{"relations":True,"learning":True,"candidates":True})
    evidence.shot(page,"actual-C5-scope-math-all-available-layers")
    canvas.screenshot(path=evidence.output/"actual-C5-scope-math-native-all-available.png")
    mr=math_ctl.get_by_role("checkbox",name="显示正式航道");ml=math_ctl.get_by_role("checkbox",name="显示学习路线")
    mr.uncheck();ml.uncheck();assert_layers(page,canvas,{"relations":False,"learning":False,"candidates":True})
    canvas.screenshot(path=evidence.output/"actual-C5-scope-math-native-candidate-only.png")
    page.set_viewport_size(MOBILE);no_overflow(page,live)
    canvas.screenshot(path=evidence.output/"actual-C5-scope-math-mobile-native-candidate-only.png")
    mr.check();ml.check();assert_layers(page,canvas,{"relations":True,"learning":True,"candidates":True})
    canvas.screenshot(path=evidence.output/"actual-C5-scope-math-mobile-native-all-available.png")
    page.set_viewport_size(SIZE);button(live,"返回上一视角").click();draw(page,"",ids)
    button(live,"返回工作台").click();expect(live).to_have_count(0)
    last_draw=graphics(page)["draws"];page.wait_for_timeout(400)
    assert not graphics(page)["canvases"] and graphics(page)["draws"]==last_draw
    assert stable_formal(nav_api(page,url,path))==nav_before
    unchanged(evidence,"real_C5_four_route_toggles_zoom_return_no_formal_geometry_or_business_writes",before,path)
    evidence.mark("actual_C5_original_celestials_three_forms_orbital_rails_four_semantic_layers",
                  forms=sorted(forms),coreAndGalaxyDrawTags=tags,nearActualTags=near_tags,farActualTags=far_tags,rawGalaxyCoordinates=coords,
                  formalId=fid,actualLayerIDs=all_layers,actualCandidateNoNavigationButton=True,
                  oldA7Receipt=old_assets,nearCamera=cam1,farCamera=cam0,initialCamera=base_camera,canvasPx=native,
                  returnedNoGPUDraw=True)
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)


TRANSFER_ART_TRACE=r"""
(() => {
 const trace=[];window.__c5TransferFrames=trace;
 new MutationObserver(records=>{
   for(const r of records){
     const c=r.target;if(!(c instanceof HTMLCanvasElement))continue;
     if(!c.closest('[data-testid=v2r-space-transfer]')||!c.dataset.routeProgress||
       !c.dataset.c5ArtDrawn||!c.dataset.drawnActualPlanets)continue;
     const row={ms:performance.now(),progress:Number(c.dataset.routeProgress),art:JSON.parse(c.dataset.c5ArtDrawn),
                planets:JSON.parse(c.dataset.drawnActualPlanets),position:JSON.parse(c.dataset.routePosition),nativeDraws:window.__b1Graphics?.draws||0};
     const last=trace[trace.length-1];
     if(!last||row.progress!==last.progress||row.art.join()!==last.art.join())trace.push(row);
   }
 }).observe(document,{subtree:true,attributes:true,attributeFilter:['data-route-progress','data-c5-art-drawn','data-drawn-actual-planets']});
})();
"""

def actual_ground_candidate(page,evidence,url,path,fixture):
    from b3_browser import actual_orbit,locate_plot,actual_mesh_pick
    before=structural_tables(path);nav_before=stable_formal(nav_api(page,url,path))
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
    g,p=fixture["domains"][1];plot=fixture["plots"]["t"]
    actual_orbit(page,evidence,g,p);button(scene(page),"自由飞行").click();ready(page,p["id"])
    locate_plot(page,plot);actual_mesh_pick(page,evidence,plot,"C5-candidate-ground-pending",False)
    root=page.locator(FLIGHT)
    toggle=root.get_by_test_id("v2r-flight-candidate-toggle");expect(toggle).to_be_visible()
    toggle.check()
    state_on=wait_pose(page,lambda q:bool(q.get("drawnNavigation",{}).get("candidates")),15,name="C5 actual pending candidate native draw")
    grey=root.get_by_role("region",name="只读候选关系");expect(grey).to_be_visible()
    rows=grey.locator("[data-candidate-id]");expect(rows.first).to_be_visible();assert rows.get_by_role("button").count()==0
    assert grey.get_by_role("button").all_text_contents() in (["刷新候选"],[])
    assert set(state_on["drawnNavigation"]["candidates"]).isdisjoint(state_on["drawnNavigation"]["relations"])
    evidence.shot(page,"actual-C5-ground-grey-readonly-candidate")
    page.locator(FLIGHT_CANVAS).screenshot(path=evidence.output/"actual-C5-ground-grey-native.png")
    toggle.uncheck()
    state_off=wait_pose(page,lambda q:q["frame"]>state_on["frame"] and not q.get("drawnNavigation",{}).get("candidates"),15,name="C5 actual ground candidate hidden")
    assert state_on["selectedPlotId"]==state_off["selectedPlotId"]==plot["id"]
    assert state_on["drawnNavigation"]["relations"]==state_off["drawnNavigation"]["relations"]
    toggle.check();state_again=wait_pose(page,lambda q:q["frame"]>state_off["frame"] and bool(q.get("drawnNavigation",{}).get("candidates")),15,name="C5 actual ground candidate restored")
    assert set(state_on["drawnNavigation"]["candidates"])==set(state_again["drawnNavigation"]["candidates"])
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
    assert stable_formal(nav_api(page,url,path))==nav_before
    unchanged(evidence,"actual_C5_ground_candidate_not_navigable_or_formal",before,path)
    evidence.mark("actual_ground_selected_pending_plot_candidate_readonly",plotId=plot["id"],drawnCandidateIds=state_on["drawnNavigation"]["candidates"],noCandidateNavigation=True)

def actual_cross_world_c5(page,evidence,url,path,fixture):
    from b4_browser import source_orbit_and_plot,route_transition,snapshot_flight,actual_layer_controls,NAV,back_world
    before=structural_tables(path)
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
    source=fixture["plots"]["a"];target=fixture["plots"]["m"]
    source_orbit_and_plot(page,evidence,fixture["domains"][0],source)
    # Existing actual B4 navigation semantics still work on the new art.
    actual_layer_controls(page,evidence,[source,target,fixture["plots"]["t"]],fixture["edge"],fixture["route"])
    snap=snapshot_flight(page);nav=page.locator(NAV)
    go=button(nav,"沿正式关系前往 · "+target["name"])
    route_transition(page,evidence,go,"relation",source,target,fixture["edge"]["id"],"C5-cross-domain",origin_snapshot=snap)
    trace=page.evaluate("()=>window.__c5TransferFrames")
    # Actual replay of the original R06 failing source/target docking geometry.
    from math import dist
    transfer_rows=json.loads((evidence.output/"C5-cross-domain-actual-route-trace.json").read_text("utf8"))
    old_source=(-6.531083528237676,4.657844698195559,1.48832252317763)
    old_target=(5.488369833939427,-7.30903297153431,-2.3338832836286)
    assert dist(transfer_rows[0]["source"],old_source)<1e-6 and dist(transfer_rows[0]["target"],old_target)<1e-6,transfer_rows[0]
    assert len(trace)>=8,trace
    assert all(r["nativeDraws"]>0 for r in trace)
    assert any(r["progress"]>=.3 and r["progress"]<=.9 and "c5-transit-beacon" in r["art"] for r in trace)
    assert any({source["planetId"],target["planetId"]}<=set(r["planets"]) for r in trace),trace[-3:]
    (evidence.output/"actual-C5-transfer-native-art-trace.json").write_text(json.dumps(trace,ensure_ascii=False,indent=2),"utf8")
    evidence.mark("actual_C5_cross_world_transfer_new_art_and_original_planet_models_drawn",samples=len(trace),
                  progressRange=[trace[0]["progress"],trace[-1]["progress"]],
                  artTags=sorted({x for r in trace for x in r["art"]}),
                  actualOldPlanetIds=sorted({x for r in trace for x in r["planets"]}),
                  source=source["planetId"],target=target["planetId"])
    # A true directed formal relation grants no reverse-formal navigation on
    # the destination. Only genuine history-back may return.
    expect(page.locator(NAV).locator('button[data-route-kind="relation"][data-target-plot-id="'+source["id"]+'"]')).to_have_count(0)
    evidence.mark("actual_formal_direction_no_reverse_grant",source=source["id"],destination=target["id"])
    # True B4 back traversal returns previous actual selected plot and camera;
    # then finish the explicit viewer to verify no continuing draw.
    back_world(page,evidence,snap,"C5-transfer-return")
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
    unchanged(evidence,"actual_C5_cross_world_transfer_and_return_preserve_business",before,path)

def same_camera_B4_reference(browser,evidence,temp):
    # Exact historical synthetic B4 IDs and fixture coordinates taken from its
    # checked-in actual original report, not from a person's knowledge base.
    box=temp/"cmp";box.mkdir()
    context=None
    try:
      with server(box,spare_port(),1) as (url,volume):
        context,page=evidence.page(browser,url);context.add_init_script(TRACE);context.add_init_script(ART_TRACE)
        page.goto(url,wait_until="domcontentloaded")
        path=new_workspace(page,evidence,url,volume,"C5 synthetic exact G1 camera counterpart")
        raw=ROOT/"docs/v2r/evidence/B4/browser-run/initial-actual-navigation.json"
        old=json.loads(raw.read_text("utf8"))["planets"]
        original=ROOT/"docs/v2r/evidence/B4/browser-run/universe-actual-formal-route.png"
        import struct
        ow,oh=struct.unpack(">II",original.read_bytes()[16:24])
        # The actual prior B4 scenario fixed galaxy x,y before shooting.
        # Its default camera initialization is extracted from historical source
        # below; current model uses the same orientation and baseline scene
        # projection code, while the viewport shell has since changed.
        names=("B4 机器学习","B4 数学","B4 概率论");coords=((24,40),(68,25),(82,75))
        galaxies=[dict(id=p["parent"],name=n,kind="星系",parent="",x=x,y=y,color="#88ccff",form="自动") for p,n,(x,y) in zip(old,names,coords)]
        rows=ok(page.request.put(url+"/api/bodies",params=path_query(page,url,path),headers=session_headers(page,url),data=galaxies+old))
        assert {b["id"] for b in rows}=={b["id"] for b in galaxies+old}
        page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
        # Build an actual same-directed formal path in the real personal
        # universe. IDs and coordinates remain old fixture's actual values.
        a=note_capture(page,"# G1 synthetic counterpart A\n\nCompare C5 same camera.","C5 counterpart actual original A")
        b=note_capture(page,"# G1 synthetic counterpart B\n\nCompare C5 route.","C5 counterpart actual original B")
        place(page,evidence,url,path,old[0],a);place(page,evidence,url,path,old[1],b)
        from c3_browser import relation_operation,source_operation,preview,open_changes,change_card,real_confirm,close_changes
        rel=relation_operation("g1-compare-edge",a["id"],b["id"],kind="依赖")
        source=source_operation("g1-compare-proof",rel["id"],a,"actual counterpart verified claim","synthetic distinct")
        source["dependsOn"]=[rel["id"]]
        plan=ok(preview(page,url,path,"G1 synthetic same-direction comparison",[rel,source]))
        panel=open_changes(page);change_card(panel,plan).click();real_confirm(page,panel,plan,keyboard=True);close_changes(page,panel)
        page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
        before=structural_tables(path)
        button(wb(page),"查看三维宇宙").click()
        live=scene(page);canvas=live.get_by_test_id("v2r-space-canvas")
        draw(page,"",[g["id"] for g in galaxies])
        default_cam=camera_pose(page)
        oldcode=subprocess.check_output(["git","show","fc25b23c13d3ee5c9cb755df15e3d91edf56c227:frontend/src/V2RUniverseScene.tsx"],
                                       cwd=ROOT,encoding="utf8")
        assert "[0,0,30]" in oldcode and "cam.lookAt(0,0,0)" in oldcode and "PerspectiveCamera(46" in oldcode
        # The original B4 viewport was wide and already initialized to the
        # default camera. Make the actual C5 native canvas match its aspect
        # when possible via a real browser viewport resize; report actual
        # pixel dimensions and never rescale screenshot to fake camera parity.
        for _ in range(3):
            box=canvas.bounding_box()
            if abs(box["width"]-ow)<2 and abs(box["height"]-oh)<2:break
            viewport=page.viewport_size
            page.set_viewport_size(dict(width=max(1100,min(2200,round(viewport["width"]+ow-box["width"]))),
                                        height=max(430,min(1200,round(viewport["height"]+oh-box["height"])))))
            page.wait_for_timeout(200)
        # R05 intentionally changed initial framing to actual visible bounds.
        # Re-establish the old comparison camera by trusted wheel/pan, not
        # test hooks or a state setter. Wheel granularity gives a subpixel
        # approximate camera, recorded honestly instead of asserting exact.
        import math
        box=canvas.bounding_box();cx=box["x"]+box["width"]/2;cy=box["y"]+box["height"]/2
        page.mouse.move(cx,cy)
        for _ in range(3):
          pose=camera_pose(page);z=math.dist(pose["position"],pose["target"]);delta=round(math.log(30/z)/(-math.log(.95))*100)
          if not delta:break
          page.mouse.wheel(0,delta);page.wait_for_timeout(180)
        for _ in range(3):
          pose=camera_pose(page);z=math.dist(pose["position"],pose["target"]);unit=2*z*math.tan(math.radians(46)/2)/box["height"]
          dx=pose["target"][0]/unit;dy=-pose["target"][1]/unit
          if max(abs(dx),abs(dy))<.5:break
          page.mouse.move(cx,cy);page.mouse.down(button="right");page.mouse.move(cx+dx,cy+dy);page.mouse.up(button="right");page.wait_for_timeout(180)
        cam=camera_pose(page);historic={"position":[0,0,30],"target":[0,0,0]};pose_error=compare_camera(historic,cam)
        assert pose_error<.12,(cam,pose_error,"historical pose matching error")
        expect(canvas).to_have_attribute("data-orbit-route-drawn",re.compile(r"\[.+\]"),timeout=15000)
        out=evidence.output/"actual-C5-G1-same-camera-counterpart.png";canvas.screenshot(path=out)
        nw,nh=struct.unpack(">II",out.read_bytes()[16:24])
        coords_now=positions(page,[g["id"] for g in galaxies])
        evidence.mark("actual_G1_counterpart_same_historical_camera_pose_and_real_coordinates",
                      reference=str(original.relative_to(ROOT)),referenceSha=sha256(original.read_bytes()).hexdigest(),
                      sourceCommit="fc25b23c13d3ee5c9cb755df15e3d91edf56c227",referenceResolution=[ow,oh],
                      currentResolution=[nw,nh],historicalCamera=historic,actualMatchedCamera=cam,actualNewDefaultCamera=default_cam,poseError=pose_error,stableHistoricalFixtureCoordinates=coords_now,
                      fovDegrees=46,sameAspect=abs(ow/oh-nw/nh)<.01,
                      note="G1/B4 actual same normalized fixture, perspective and camera approximately matched by trusted input (see poseError); G0 prototype coordinates differed, not passed off as exact")
        button(live,"返回工作台").click();expect(live).to_have_count(0)
        unchanged(evidence,"same_camera_counterpart_art_no_new_business",before,path)
    finally:
      if context:context.close()

def c4_c3_regression(browser,evidence,temp,supplier,secret):
    # Targeted actual workflows may share one authored fixture workflow
    # script, but do not cite historical images or synthetic verdicts as new.
    evidence.mark("start_C4_actual_ordinary_explicit_and_C3_actual_safety_regression")
    from c4_browser import seed_existing,native_scope,ordinary_build_star,explicit_course
    from c3_browser import fixture as c3fixture,compose_manual_relation,undo_and_preserve_late_note,native_preview,strict_cross_domain_and_task_permissions,grouped_dependencies_and_states
    box=temp/"r4";box.mkdir();ctx=None
    try:
      with server(box,spare_port(),1) as (url,volume):
        ctx,page=evidence.page(browser,url);ctx.add_init_script(TRACE)
        page.goto(url,wait_until="domcontentloaded");path=new_workspace(page,evidence,url,volume,"C5 actual C4 regression")
        f=seed_existing(page,evidence,url,path);panel,access,scope=native_scope(page,evidence,url,path,supplier,f)
        star=ordinary_build_star(page,evidence,url,path,supplier,panel,scope,f)
        course=explicit_course(page,evidence,url,path,supplier,panel,scope,f,star)
        close_guide(page,panel);proof_no_gpu(page)
      ctx.close();ctx=None
      box=temp/"r3";box.mkdir()
      with server(box,spare_port(),1) as (url,volume):
        ctx,page=evidence.page(browser,url);ctx.add_init_script(TRACE)
        page.goto(url,wait_until="domcontentloaded");path=new_workspace(page,evidence,url,volume,"C5 actual C3 regression")
        data=c3fixture(page,evidence,url,path)
        panel=c3_enable_native_model(page,evidence,url,path,supplier);close_guide(page,panel)
        panel,manual,operations,applied,edge=compose_manual_relation(page,evidence,url,path,data)
        undo_and_preserve_late_note(page,evidence,url,path,data,panel,applied)
        native_preview(page,evidence,url,path,data,supplier,operations)
        strict_cross_domain_and_task_permissions(page,evidence,url,path,data,supplier)
        grouped_dependencies_and_states(page,evidence,url,path)
      ctx.close();ctx=None
      evidence.mark("start_real_C3_expiry_interruption_regression")
      fault=temp/"f3";fault.mkdir();clock_expiry_and_interrupt(evidence,fault,browser)
      evidence.mark("completed_actual_C4_C3_regression")
    finally:
      if ctx:ctx.close()


def run(browser,evidence,temp,supplier,secret,*,business_only=False):
    runtime=temp/'runtime';runtime.mkdir();context=None;page=None
    try:
      with server(runtime,spare_port(),1) as (url,volume):
        from b4_browser import TRANSFER_TRACE
        context,page=evidence.page(browser,url)
        for trace in (TRACE,ART_TRACE,TRANSFER_TRACE,TRANSFER_ART_TRACE):context.add_init_script(trace)
        page.goto(url,wait_until='domcontentloaded')
        path=new_workspace(page,evidence,url,volume,WORKSPACE)
        expect(wb(page)).to_be_visible();proof_no_gpu(page)
        evidence.shot(page,'actual-C5-default-lightweight-workbench')
        if not business_only:actual_empty_universe(page,evidence,url,path)
        data=fixture(page,evidence,url,path)
        formal_visual_fixture(page,evidence,url,path,data)
        panel,access,scope,drawer=analysis_parent(page,evidence,url,path,supplier,data)
        planning,drawer=planning_and_ignore(page,evidence,url,path,supplier,panel,scope,drawer,data,business_only=business_only)
        parallel_chapters(page,evidence,url,path,supplier,drawer,scope,data)
        cancel_and_revoke(page,evidence,url,path,supplier,drawer,scope,data)
        assert not evidence.external and not evidence.errors
      context.close();context=None
      same_camera_B4_reference(browser,evidence,temp)
      c4_c3_regression(browser,evidence,temp,supplier,secret)
      # Preserve original screenshot separately from explicitly derived audit.
      source=evidence.output/'actual-C5-four-orbit-overlays-native.png'
      if source.exists():
        subprocess.run([r"C:\Users\JACK\miniconda3\python.exe","-B","-c","from PIL import Image;import sys;Image.open(sys.argv[1]).convert('L').save(sys.argv[2])",str(source),str(evidence.output/'derived-C5-four-orbit-overlays-grayscale.png')],check=True)
        evidence.mark('derived_gray_audit_from_original_native_overlay',sourceSha=sha256(source.read_bytes()).hexdigest())
    except Exception:
      if page and not page.is_closed():
        try:
          evidence.shot(page,'failed-last-visible')
          (evidence.output/'failed-visible-text.txt').write_text(evidence.clean(page.locator('body').inner_text(timeout=1500))[:15000],'utf8')
        except Exception:pass
      raise
    finally:
      if context:context.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--guard-nvidia',action='store_true')
    parser.add_argument('--reuse-art-evidence',type=Path,help='Complement an already verified same-candidate actual art run; must verify production SHA and all native milestones')
    args=parser.parse_args();assert args.guard_nvidia,'thermal guard required'
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    secret='c5-local-only-synthetic-password-'+uuid4().hex
    with TemporaryDirectory(prefix='cog-c5-') as directory,suppliers(secret) as supplier:
      temp=Path(directory);evidence=Evidence(out,temp,secret);report={'status':'failed'}
      try:
        report.update(provenance())
        report['boundary']='C5 synthetic isolated actual production HTTP and native Chrome rendering; controlled loopback only, no user data or live paid provider. C5 art milestone is not D1/G2/#124/final release acceptance.'
        tracked=subprocess.check_output(['git','-c','core.quotepath=false','ls-files','--cached','--others','--exclude-standard','--','*.py','qa/c5_browser.py','qa/c5_route_audit.py','qa/c4_browser.py','qa/c3_browser.py','frontend/src','frontend/public/planet-atlas','frontend/package-lock.json'],cwd=ROOT,encoding='utf8').splitlines()
        report['source_inputs_sha256'].update({p:sha256((ROOT/p).read_bytes()).hexdigest() for p in sorted(set(tracked)) if (ROOT/p).is_file() and ('/' not in p or p.startswith(('frontend/src/','frontend/public/planet-atlas/')) or p in ('qa/c5_browser.py','qa/c5_route_audit.py','qa/c4_browser.py','qa/c3_browser.py','frontend/package-lock.json'))})
        for p in ('docs/v2r/evidence/A10/universe/universe.mjs','docs/v2r/evidence/A2/visual/visual.mjs','docs/v2r/evidence/A7/celestial/management-star.glb','docs/v2r/evidence/A7/celestial/ml-planet.glb','docs/v2r/evidence/B4/browser-run/initial-actual-navigation.json','docs/v2r/evidence/B4/browser-run/universe-actual-formal-route.png'):
          report['source_inputs_sha256'][p]=sha256((ROOT/p).read_bytes()).hexdigest()
        report['dist_sha256'].update({p.relative_to(DIST).as_posix():sha256(p.read_bytes()).hexdigest() for p in DIST.rglob('*') if p.is_file()})
        if args.reuse_art_evidence:
          prior_file=args.reuse_art_evidence.resolve();prior=json.loads(prior_file.read_text("utf8"))
          assert prior["failure"]["kind"]=="TimeoutError" and "捕获想法" in prior["failure"]["details"] and "intercepts pointer events" in prior["failure"]["details"]
          assert not prior["external_attempts"] and not prior["page_errors"]
          milestones={t["step"] for t in prior["timeline"]}
          required={"actual_empty_C5_cognition_core_and_original_deep_space","empty-core_actual_fair_RAF_and_native_draw","three-galaxy-four-layer_actual_fair_RAF_and_native_draw","actual_C5_original_celestials_three_forms_orbital_rails_four_semantic_layers","actual_ground_selected_pending_plot_candidate_readonly","actual_C5_cross_world_transfer_new_art_and_original_planet_models_drawn","actual_formal_direction_no_reverse_grant","real_cross_world_back_exact","actual_C5_cross_world_transfer_and_return_preserve_business"}
          assert required<=milestones,required-milestones
          assert prior["dist_sha256"]==report["dist_sha256"]
          prod=lambda data:{k:v for k,v in data.items() if not k.startswith("qa/")}
          assert prod(prior["source_inputs_sha256"])==prod(report["source_inputs_sha256"])
          for line in (prior_file.parent/"SHA256SUMS.txt").read_text("utf8").splitlines():
            digest,name=line.split("  ",1);assert sha256((prior_file.parent/name).read_bytes()).hexdigest()==digest
          report["complementaryArtRun"]={"priorArtifact":str(prior_file.relative_to(ROOT)),"priorReportSha":sha256(prior_file.read_bytes()).hexdigest(),"sameProductionSourceAndAllDist":True,"requiredArtMilestones":sorted(required),"priorOriginalManifestVerified":True}
          evidence.mark("verified_actual_same_candidate_art_receipt_no_redundant_gpu",**report["complementaryArtRun"])
        with sync_playwright() as playwright,thermal_guard(args.guard_nvidia,report):
          chrome=playwright.chromium.launch(channel='chrome',args=['--disable-background-networking','--disable-sync','--no-first-run'])
          try:
            cdp=chrome.new_browser_cdp_session();gpu=cdp.send('SystemInfo.getInfo')['gpu'];cdp.detach()
            report['runtime']={'browser':chrome.version,'viewports':[SIZE,MOBILE],'gl_renderer':(gpu.get('auxAttributes') or {}).get('glRenderer')}
            run(chrome,evidence,temp,supplier,secret,business_only=bool(args.reuse_art_evidence))
          finally:chrome.close()
        assert all(sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in report['source_inputs_sha256'].items())
        assert all(sha256((DIST/k).read_bytes()).hexdigest()==v for k,v in report['dist_sha256'].items())
        assert not evidence.external and not evidence.errors
        report['sameCandidateByteHashesVerified']=True;report['status']='passed'
        evidence.mark('completed_real_C5_candidate_and_C4_C3_regression',loopbackProviderCalls=len(supplier['calls']),externalRequests=0,pageErrors=0)
      except Exception as exc:
        report['failure']={'step':evidence.phase,'kind':type(exc).__name__,'details':evidence.clean(str(exc))}
        raise
      finally:
        report['loopback_provider_protocol_calls']=supplier['calls'];evidence.save(report)

if __name__=='__main__':main()
