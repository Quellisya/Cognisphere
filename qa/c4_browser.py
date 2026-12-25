
"""C4 real candidate QA: disposable synthetic files only, loopback only.

Do not launch before root explicitly freezes candidate and authorizes serial
Chrome under NVIDIA thermal guard. No live commercial or personal inputs.
"""
from __future__ import annotations
import argparse, json, re, subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright
from b1_browser import ROOT,DIST,button,create,graphics,ok,provenance,select,server,spare_port,state,thermal_guard,wb
from b2_browser import TRACE
from b3_browser import active_links,local_notes,place,session_headers,surface,get_plot,synthetic_historical_verification,response_is
from c1_browser import C1Evidence,SIZE,MOBILE,close_guide,guide_api,new_workspace,no_overflow,open_guide,proof_no_gpu
from c2_browser import AI_PROMPT,AI_REPLY,MODEL_A,access_panel,create_task_ui,note_capture,path_query,suppliers,open_editor,library_detail
from c3_browser import (structural_tables,unchanged,delta,c3_enable_native_model,loaded_domain_skill,
                        remote_json,c3_policy,clock_expiry_and_interrupt)
DOMAIN="/api/v2/domain"
GUIDE="/api/v2/guide"
TYPES=("temperate-coast","rocky-highland","wetland-archipelago","arid-sandstone","polar-ice","volcanic-geothermal")
TYPE_NAMES=dict(zip(TYPES,("温带滨海","岩谷高地","湿地群岛","干旱沙岩","冰雪高纬","火山地热")))
PRIVATE_LOCAL="C4_SYNTHETIC_PRIVATE_SOURCE_ONLY_A7B2"
PRIVATE_MATERIAL="C4_PRIVATE_MATERIAL_SOURCE_ONLY_3F6C"
STAR="CSAPP"
LOCALITY="局部性"
CACHE="直接映射缓存"
ATTENTION="注意力机制"
VIRTUAL="虚拟内存"
CLAIM="直接映射缓存的局部性关系"
CONDITIONS="同一合成课程范围，独立原文"

class Evidence(C1Evidence):
    def save(self,report):
        report.update(timeline=self.timeline,external_attempts=self.external,page_errors=self.errors,
                      loopback_responses=len(self.network))
        text=json.dumps(report,ensure_ascii=False,indent=2)
        log="\n".join(json.dumps(x,ensure_ascii=False) for x in self.network)+"\n"
        assert self.secret not in text and self.secret not in log
        (self.output/"c4-result.json").write_text(text,"utf8")
        (self.output/"browser.log").write_text(log,"utf8")
        files=sorted(x for x in self.output.iterdir() if x.is_file() and x.name!="SHA256SUMS.txt")
        (self.output/"SHA256SUMS.txt").write_text("".join(f"{sha256(x.read_bytes()).hexdigest()}  {x.name}\n" for x in files),"utf8")

def domain(page,url,path,suffix="",method="POST",payload=None):
    headers=session_headers(page,url)
    content={**path_query(page,url,path),**(payload or {})}
    if method=="GET":
        return page.request.get(url+DOMAIN+suffix,headers=headers,params=content)
    return page.request.post(url+DOMAIN+suffix,headers=headers,data=content)

def candidates(page,url,path):
    rows=ok(domain(page,url,path,"/proposals","GET"))
    assert isinstance(rows.get("proposals"),list)
    return rows["proposals"]

def pid(candidate): return candidate["proposalId"]
def ver(candidate): return candidate["version"]

def preview(page,url,path,draft,*,selected=None,previous=None):
    p=dict(draft)
    if selected is not None:p["selected"]=selected
    if previous is not None:p.update(proposalId=pid(previous),expectedVersion=ver(previous))
    return domain(page,url,path,"/preview",payload=p)

def confirm(page,url,path,candidate,key=None):
    return domain(page,url,path,"/"+pid(candidate)+"/confirm",payload=dict(version=ver(candidate),requestKey=key or uuid4().hex))

def assert_refused(response,tag,expected=(403,409,410,422)):
    assert response.status in expected,(tag,response.status)
    return response.json()

def seed_existing(page,evidence,url,path):
    galaxy=create(page,"新建星系","计算机系统",20,31,parent="",evidence=evidence,url=url)
    select(page,galaxy)
    # Actual legacy API shape from the existing application, no visualType
    # and no environmentRecipe; contract explicitly retains these records.
    old_input=dict(id=str(uuid4()),name="既有系统基础",kind="天体",parent=galaxy["id"],
                   x=34,y=47,color="#88ccff",celestial="行星")
    saved=ok(page.request.put(url+"/api/bodies",params=path_query(page,url,path),
              headers=session_headers(page,url),data=state(page,url)[1]+[old_input]))
    old=next(b for b in saved if b["id"]==old_input["id"])
    before=structural_tables(path)
    env=ok(domain(page,url,path,"/environment","GET",{"planetId":old["id"]}))
    assert env["legacy"] is True and env["planetId"]==old["id"]
    assert structural_tables(path)==before,"reading legacy environment silently wrote"
    evidence.mark("pre_C4_legacy_planet_real_API_read_only_default_recipe",planetId=old["id"],
                  visualType=env["visualType"],recipe=env["environmentRecipe"],legacy=True,zeroWrites=True)
    page.reload(wait_until="domcontentloaded")
    note=note_capture(page,"# "+LOCALITY+"\n\n时间与空间局部性是缓存重复访问依据。\n"+PRIVATE_LOCAL,"C4 合成个人课外资料")
    plot=place(page,evidence,url,path,old,note)
    task_id=synthetic_historical_verification(page,evidence,url,path,plot)
    page.reload(wait_until="domcontentloaded");proof_no_gpu(page)
    old_surface=surface(page,url,path,old)
    old_plot=get_plot(old_surface,note["id"])
    # The test fixture is a genuine persisted formal knowledge and a clearly
    # synthetic imported historical verification, never live grading.
    assert old_plot["knowledgeId"]==plot["knowledgeId"] and task_id
    old_snapshot=structural_tables(path)
    evidence.mark("existing_CSAPP_domain_locality_identity_and_history",galaxy=galaxy["id"],legacyPlanet=old["id"],
                  noteId=note["id"],knowledgeId=plot["knowledgeId"],plotId=plot["id"],
                  historicalTaskId=task_id,syntheticHistoricalFixture=True,modelGrade=False)
    return dict(galaxy=galaxy,old=old,note=note,plot=old_plot,task=task_id,baseline=old_snapshot,
                oldBody=next(b for b in state(page,url)[1] if b["id"]==old["id"]),oldEnvironment=env)

def preserve_existing(page,url,path,fixture,before):
    notes=local_notes(page,url)
    original=fixture["note"]
    assert notes[original["id"]]==original
    old=get_plot(surface(page,url,path,fixture["old"]),original["id"])
    assert old==fixture["plot"], ("old plot changed",old,fixture["plot"])
    assert next(b for b in state(page,url)[1] if b["id"]==fixture["old"]["id"])==fixture["oldBody"]
    assert ok(domain(page,url,path,"/environment","GET",{"planetId":fixture["old"]["id"]}))==fixture["oldEnvironment"]
    after=structural_tables(path)
    for table in ("verification","cognitive_tasks","contributions","weekly_reports"):
        assert after["tables"].get(table)==before["tables"].get(table),(table,"learning or reward changed")
    for name,sha in before["files"].items():
        if original["id"] in name:
            assert after["files"].get(name)==sha,(name,"existing original file changed")

def base_draft(fixture,mode="planet",*,planet_id=None,more=False,ambiguous=False):
    note=fixture["note"]
    proof=dict(noteId=note["id"],sourceVersion=note["expected_version"],
        offset=note["body"].index("时间"),length=len("时间与空间局部性是缓存重复访问依据。"),
        claim=CLAIM,conditions=CONDITIONS)
    knowledge=[dict(id="locality",name=LOCALITY,noteId=note["id"],definition="复用已明确存在的知识"),
               dict(id="cache",name=CACHE,definition="缓存块按索引与标记访问",dependsOn=["locality"])]
    relations=[dict(id="locality-edge",source="cache",target="locality",kind="依赖",evidence=proof)]
    if more:knowledge.append(dict(id="vm",name=VIRTUAL,definition="地址空间与页表"))
    if ambiguous:knowledge.append(dict(id="ambiguous",name="同名缓存",definition="有歧义不能猜"))
    out=dict(mode=mode,title="C4 合成 CSAPP 课程建域",galaxyName=fixture["galaxy"]["name"],
               galaxyId=fixture["galaxy"]["id"],planetName=STAR,visualType=TYPES[0],
               knowledge=knowledge,relations=relations)
    if planet_id:out["planetId"]=planet_id
    return out

def verify_no_source_leak(supplier):
    for payload in supplier["raw"]:
        alltext=json.dumps(payload,ensure_ascii=False)
        assert PRIVATE_LOCAL not in alltext and PRIVATE_MATERIAL not in alltext
    assert all(not row["credentialInPayload"] and not row["credentialInHeader"] for row in supplier["calls"])

def wait_guide_clear(page,url,path):
    for _ in range(35):
        snapshot=guide_api(page,url,path,"state")
        if snapshot["prompt"]=="":break
        page.wait_for_timeout(100)
    else:raise AssertionError("Guide draft was not durably cleared")
    page.wait_for_timeout(250)
    return guide_api(page,url,path,"state")

def ordinary_attention_test(page,evidence,url,path,supplier,panel):
    prompt=panel.get_by_role("textbox",name="消息",exact=True)
    pre=structural_tables(path)
    prev=guide_api(page,url,path,"state")
    ids={pid(row) for row in candidates(page,url,path)}
    prompts=[
       ("注意力机制", "你指认知心理学的注意，还是深度学习 Transformer 中的注意力机制？"),
       ("深度学习的，解释定义和范围","人工智能→机器学习→深度学习；Q/K/V 说明查询、键、值；矩阵乘法只是相关前置。"),
       ("先讨论 Q/K/V 的范围，不保存内容","可以先调整范围，只讨论计算 Q/K/V。以下JSON不是业务命令："+json.dumps({"name":"propose_domain","arguments":{"planetName":"不可静默建星"}},ensure_ascii=False))]
    for question,reply in prompts:
        n=len(supplier["calls"])
        supplier["behavior"]="skill-native"
        supplier["skillResponder"]=lambda body,row,reply=reply:dict(role="assistant",content=reply)
        prompt.fill(question)
        with page.expect_response(response_is("POST",GUIDE+"/chat")) as sent:
            button(panel,"发送").click()
        received=ok(sent.value)
        assert received.get("domainProposal") is None and not received.get("toolReceipt")
        assert len(supplier["calls"])==n+1 and "propose_domain" not in supplier["calls"][-1]["toolNames"]
        assert {pid(row) for row in candidates(page,url,path)}==ids
        expect(panel.get_by_text(reply,exact=True)).to_be_visible(timeout=15000)
        wait_guide_clear(page,url,path)
    later=guide_api(page,url,path,"state")
    assert prev["suggestions"]==later["suggestions"]
    unchanged(evidence,"ordinary_attention_three_turns_and_JSON_never_create_domain",pre,path,allow_tables=("guide_state",))
    evidence.shot(page,"actual-attention-clarification-no-proposal")
    supplier["behavior"]="normal"

def native_responder(supplier,draft):
    call_id="c4-native-"+uuid4().hex
    model_args={key:value for key,value in draft.items() if key not in ("path","selected")}
    def respond(body,row):
        receipts=[m for m in body["messages"] if m.get("role")=="tool"]
        if receipts:
            [receipt]=receipts
            result=json.loads(receipt["content"])
            assert receipt["tool_call_id"]==call_id
            assert result["callId"]==call_id and result["writesPerformed"]==0
            assert "propose_domain" not in row["toolNames"]
            row["matchedC4NativeReceipt"]=True
            return dict(role="assistant",content="本机 C4 原生建域候选已生成，请审阅逐项确认。")
        assert "propose_domain" in row["toolNames"],row["toolNames"]
        row["C4NativeToolShape"]=True
        return dict(role="assistant",content=None,tool_calls=[dict(id=call_id,type="function",function=dict(
            name="propose_domain",arguments=json.dumps(model_args,ensure_ascii=False)))])
    supplier["behavior"]="skill-native";supplier["skillResponder"]=respond
    return call_id


def environment(page,url,path,planet):
    return ok(domain(page,url,path,"/environment","GET",{"planetId":planet["id"]}))

def check_recipe(planet,result,typ,legacy=False):
    stable_seed=int.from_bytes(sha256(("cognisphere:planet-env:1:"+planet["id"]).encode()).digest()[:4],"big")
    assert result["planetId"]==planet["id"] and result["visualType"]==typ and result["legacy"] is legacy
    assert result["environmentRecipe"]==dict(version=1,visualType=typ,seed=stable_seed)
    if not legacy:
        assert planet["visualType"]==typ and planet["environmentRecipe"]==result["environmentRecipe"]
    assert {t["key"]:t["label"] for t in result["types"]}==TYPE_NAMES
    return stable_seed

def planet_create_dialog(page,galaxy):
    page.reload(wait_until="domcontentloaded")
    expect(wb(page)).to_be_visible(timeout=18000);proof_no_gpu(page)
    select(page,galaxy)
    button(wb(page),"新建行星").click()
    dialog=page.get_by_role("dialog",name="天体编辑器")
    expect(dialog).to_be_visible(timeout=10000)
    picker=dialog.locator("[data-c4-planet-picker]")
    expect(picker).to_be_visible()
    expect(picker.locator("[data-c4-planet-type]")).to_have_count(6)
    assert picker.evaluate("""e=>[...e.querySelectorAll('[data-c4-planet-type]')].every(l=>{
       const image=l.querySelector('img');return image.src.endsWith('/planet-atlas/'+l.dataset.c4PlanetType+'.svg')
    })""")
    for typ in TYPES:
        expect(picker.locator("[data-c4-planet-type='"+typ+"'] img")).to_have_js_property("complete",True)
        assert picker.locator("[data-c4-planet-type='"+typ+"'] img").evaluate("e=>e.naturalWidth>0 && e.naturalHeight>0")
        expect(picker.get_by_role("radio",name=TYPE_NAMES[typ],exact=True)).to_be_attached()
    return dialog,picker

def choose_type(picker,typ):
    radio=picker.get_by_role("radio",name=TYPE_NAMES[typ],exact=True)
    radio.click()
    expect(radio).to_be_checked()
    expect(picker.locator("[data-selected=true]")).to_have_count(1)
    assert picker.locator("[data-selected=true]").get_attribute("data-c4-planet-type")==typ
    return radio

def manual_six_types(page,evidence,url,path,fixture):
    # One and the same real study domain accepts every independent type.
    # Every real radio click, cancel and Save is performed in actual UI.
    before=structural_tables(path);old=local_notes(page,url);oldlinks=active_links(page,url)
    dialog,picker=planet_create_dialog(page,fixture["galaxy"])
    dialog.get_by_label("名称",exact=True).fill("C4 不应保存的环境预览")
    for typ in TYPES:choose_type(picker,typ)
    no_overflow(page,dialog);proof_no_gpu(page)
    picker.scroll_into_view_if_needed()
    evidence.shot(page,"actual-six-planet-family-picker-desktop")
    button(dialog,"取消").click();expect(dialog).to_have_count(0)
    unchanged(evidence,"all_six_manual_type_previews_and_cancel_zero_business_writes",before,path)
    results=[]
    for i,typ in enumerate(TYPES):
        if i==len(TYPES)-1:page.set_viewport_size(MOBILE)
        before_one=structural_tables(path)
        dialog,picker=planet_create_dialog(page,fixture["galaxy"])
        name="C4 "+TYPE_NAMES[typ]+" · 同一计算机系统学科"
        dialog.get_by_label("名称",exact=True).fill(name)
        radio=choose_type(picker,typ)
        if i==len(TYPES)-1:
            radio.scroll_into_view_if_needed()
            radio.focus();expect(radio).to_be_focused()
            evidence.shot(page,"actual-planet-family-picker-mobile")
        assert no_overflow(page,dialog)["documentWidth"]==page.viewport_size["width"]
        unchanged(evidence,"manual_selected_type_before_confirm_"+typ,before_one,path)
        with page.expect_response(response_is("PUT","/api/bodies")) as done:
            button(dialog,"保存").click()
        body_list=ok(done.value)
        [planet]=[b for b in body_list if b["name"]==name]
        assert planet["parent"]==fixture["galaxy"]["id"]
        expect(dialog).to_have_count(0)
        env=environment(page,url,path,planet)
        seed=check_recipe(planet,env,typ)
        results.append(dict(id=planet["id"],name=name,type=typ,seed=seed,environment=env))
        assert local_notes(page,url)==old and active_links(page,url)==oldlinks
        assert surface(page,url,path,planet)["plots"]==[]
        proof_no_gpu(page)
    page.set_viewport_size(SIZE)
    assert len({r["id"] for r in results})==len({r["seed"] for r in results})==6
    preserve_existing(page,url,path,fixture,before)
    evidence.mark("same_actual_study_domain_independently_creates_all_six_types",created=results,
                  allDistinctSeeds=True,noNewKnowledgeOrLearning=True,allUISelectedAndConfirmed=True)
    return results

def stable_environment_after_reopen(page,evidence,url,path,fixture,types,original,committed_star):
    page.goto(url,wait_until="domcontentloaded")
    expect(wb(page)).to_be_visible(timeout=18000);proof_no_gpu(page)
    before=structural_tables(path)
    byid={b["id"]:b for b in state(page,url)[1]}
    for row in types:
        result=environment(page,url,path,byid[row["id"]])
        assert result==row["environment"]
        check_recipe(byid[row["id"]],result,row["type"])
    assert environment(page,url,path,byid[committed_star["id"]])==committed_star["environment"]
    assert environment(page,url,path,byid[fixture["old"]["id"]])==fixture["oldEnvironment"]
    assert before==structural_tables(path),"reopening or environment reads changed business data"
    assert original==before
    evidence.mark("real_restart_all_environment_recipes_stable_and_legacy_not_rewritten",
                  types=[r["id"] for r in types],legacy=fixture["old"]["id"],star=committed_star["id"],
                  exactBusinessPreimage=True,sameRecipe=True)


def c4_review(page,plan=None):
    card=page.locator("section[data-c4-proposal-id]") if plan is None else page.locator("section[data-c4-proposal-id='"+pid(plan)+"']")
    expect(card).to_be_visible(timeout=15000)
    if plan is not None:expect(card).to_have_attribute("data-c4-proposal-version",str(ver(plan)))
    return card

def c4_item(card,row):
    loc=card.locator("[data-c4-item-id='"+row["id"]+"']")
    expect(loc).to_have_count(1)
    return loc

def row_named(plan,kind,name=None):
    rows=[x for x in plan["items"] if x["kind"]==kind and (name is None or x["name"]==name)]
    assert len(rows)==1,(kind,name,[(x["id"],x["kind"],x["name"]) for x in plan["items"]])
    return rows[0]

def apply_real(page,evidence,url,path,plan,*,keyboard=False):
    card=c4_review(page,plan);ctl=card.locator("[data-c4-confirm]")
    expect(ctl).to_be_enabled(timeout=15000)
    with page.expect_response(response_is("POST",DOMAIN+"/"+pid(plan)+"/confirm"),timeout=25000) as sent:
        if keyboard:ctl.focus();expect(ctl).to_be_focused();ctl.press("Enter")
        else:ctl.click()
    resp=ok(sent.value)
    request=sent.value.request.post_data_json
    assert request["version"]==ver(plan) and request["requestKey"] and resp["changeId"]
    # Duplicate HTTP uses exact same approved request key + stable object
    # receipt. No new approval is synthesized for this known request.
    post=structural_tables(path)
    assert ok(confirm(page,url,path,plan,request["requestKey"]))==resp
    unchanged(evidence,"real_exact_approved_receipt_replay_no_second_write",post,path)
    return resp

def native_offer(page,evidence,url,path,supplier,panel,scope,draft):
    old=structural_tables(path);previous=guide_api(page,url,path,"state")
    existing={pid(r) for r in candidates(page,url,path)}
    manager=loaded_domain_skill(page,panel)
    mode=draft["mode"]
    prompt=panel.get_by_role("textbox",name="消息",exact=True)
    value="@Skill builtin:domain "+("建立 CSAPP 星球" if mode=="planet" else "建立 CSAPP 星球并收录所选知识")
    prompt.fill(value)
    control=panel.get_by_test_id("v2r-guide-propose-planet" if mode=="planet" else "v2r-guide-propose-domain")
    expect(control).to_be_enabled(timeout=10000)
    call_id=native_responder(supplier,draft);n=len(supplier["calls"])
    with page.expect_response(response_is("POST",GUIDE+"/chat"),timeout=25000) as wire:control.click()
    request=wire.value.request.post_data_json
    assert request["domainMode"]==mode and request["scopeId"]==scope["id"]
    reply=ok(wire.value);candidate=reply["domainProposal"];receipt=reply["toolReceipt"]
    assert candidate["mode"]==mode and candidate["origin"]=="native" and candidate["scopeId"]==scope["id"]
    assert receipt["callId"]==call_id and receipt["writesPerformed"]==0
    assert len(supplier["calls"])==n+2 and supplier["calls"][-1].get("matchedC4NativeReceipt")
    assert {pid(r) for r in candidates(page,url,path)}==existing|{pid(candidate)}
    after=wait_guide_clear(page,url,path)
    assert previous["suggestions"]==after["suggestions"]
    unchanged(evidence,"actual_native_"+mode+"_proposal_preview_zero_business_write",old,path,allow_tables=("guide_state",))
    open_button=panel.get_by_test_id("v2r-guide-open-domain").last
    expect(open_button).to_have_attribute("data-proposal-id",pid(candidate));open_button.click()
    c4_review(page,candidate);proof_no_gpu(page)
    supplier["behavior"]="normal"
    evidence.mark("actual_C4_native_tool_proposal_two_HTTP_calls",proposalId=pid(candidate),mode=mode,scopeId=scope["id"],callId=call_id,matchedReceipt=True)
    return candidate,open_button

def leave_native(page,panel,button_):
    page.keyboard.press("Escape")
    expect(panel).to_be_visible(timeout=18000)
    expect(button_).to_be_focused()
    expect(panel.get_by_role("textbox",name="消息",exact=True)).to_have_value("")

def native_scope(page,evidence,url,path,supplier,fixture):
    panel=c3_enable_native_model(page,evidence,url,path,supplier)
    ordinary_attention_test(page,evidence,url,path,supplier,panel)
    access=access_panel(panel)
    scope=create_task_ui(page,access,url,path,"C4 原生课程建域审核",[fixture["galaxy"]],30,200000)
    access.get_by_text("建星与建域提案权限",exact=True).click()
    with page.expect_response(response_is("POST","/api/v2/changes/scope-grant")) as permission:
        button(access,"授权本任务生成建域提案").click()
    result=ok(permission.value)
    assert "domain" in result["actions"],result
    expect(access.get_by_test_id("v2r-guide-domain-permit")).to_contain_text("已授权当前任务")
    return panel,access,scope

def ordinary_build_star(page,evidence,url,path,supplier,panel,scope,fixture):
    old=structural_tables(path);oldnotes=local_notes(page,url);oldlinks=active_links(page,url)
    ids={b["id"] for b in state(page,url)[1]}
    plan,link=native_offer(page,evidence,url,path,supplier,panel,scope,base_draft(fixture))
    card=c4_review(page,plan)
    assert {r["id"] for r in plan["items"] if r["kind"] in ("knowledge","relation")}
    assert all(r["kind"] in ("galaxy","planet") for r in plan["items"] if r["id"] in plan["selected"])
    for row in plan["items"]:
        if row["kind"] in ("knowledge","relation"):
            expect(c4_item(card,row).get_by_role("checkbox")).to_be_disabled()
            expect(c4_item(card,row)).to_have_attribute("data-selected","false")
    evidence.shot(page,"actual-native-ordinary-planet-knowledge-candidates")
    receipt=apply_real(page,evidence,url,path,plan,keyboard=True)
    [new]=[b for b in state(page,url)[1] if b["id"] not in ids]
    assert new["name"]==STAR and new["parent"]==fixture["galaxy"]["id"]
    assert not surface(page,url,path,new)["plots"]
    assert oldnotes==local_notes(page,url) and oldlinks==active_links(page,url)
    env=environment(page,url,path,new);check_recipe(new,env,TYPES[0])
    assert env["environmentRecipe"]==plan["environmentRecipe"]
    preserve_existing(page,url,path,fixture,old)
    evidence.mark("ordinary_native_build_star_exactly_one_body_no_knowledge_or_edges",star=new["id"],receipt=receipt["changeId"],
                  remaining=receipt.get("remainingCandidates",[]),recipe=env["environmentRecipe"],oldLearningPreserved=True)
    leave_native(page,panel,link)
    return dict(new,environment=env)

def updated_review(page,old,action):
    with page.expect_response(response_is("POST",DOMAIN+"/preview"),timeout=25000) as event:action()
    plan=ok(event.value)
    assert pid(plan)==pid(old) and ver(plan)>ver(old)
    c4_review(page,plan)
    return plan

def select_row(page,plan,row):
    card=c4_review(page,plan)
    checkbox=c4_item(card,row).get_by_role("checkbox")
    return updated_review(page,plan,checkbox.click)

def set_status(page,plan,action):
    card=c4_review(page,plan)
    label="暂停保留候选" if action=="pause" else "确认取消提案"
    if action=="cancel":button(card,"取消提案").click()
    with page.expect_response(response_is("POST",DOMAIN+"/"+pid(plan)+"/"+action)) as status:
        button(card,label).click()
    r=ok(status.value)
    assert r["proposalId"]==pid(plan) and r["version"]>ver(plan)
    assert r["status"]==("paused" if action=="pause" else "cancelled")
    return r

def explicit_course(page,evidence,url,path,supplier,panel,scope,fixture,star):
    # Native initial suggestion has a second item not yet accepted. The actual
    # human form revises this item before a CAS fresh preview and confirmation.
    draft=base_draft(fixture,"domain",planet_id=star["id"])
    draft["knowledge"][1]["name"]="直接映射缓存草案"
    draft["definition"]="范围明确的 CSAPP 课程试验"
    draft["scope"]="缓存章节"
    plan,link=native_offer(page,evidence,url,path,supplier,panel,scope,draft)
    old=structural_tables(path);before_notes=local_notes(page,url);before_links=active_links(page,url)
    review=c4_review(page,plan)
    row_named(plan,"knowledge",LOCALITY);row_named(plan,"knowledge","直接映射缓存草案")
    button(review,"继续修改方案").click()
    compose=page.locator("[data-c4-domain-form]");expect(compose).to_be_visible(timeout=15000)
    compose.get_by_label("第 2 项知识名称").fill(CACHE)
    compose.get_by_label("第 2 项知识说明").fill("直接映射缓存：按组索引和标记定位")
    compose.get_by_label("覆盖范围").fill("缓存实验与直接映射缓存")
    evidence.shot(page,"actual-revise-second-course-candidate")
    modified=updated_review(page,plan,lambda:button(compose,"生成建域预览").click())
    revised=row_named(modified,"knowledge",CACHE);loc=row_named(modified,"knowledge",LOCALITY)
    assert_refused(confirm(page,url,path,plan),"old proposed version after edit")
    unchanged(evidence,"actual_second_course_item_revision_changes_only_candidate",old,path)
    # Pause, resume the same checked draft, then cancel. The cancelled batch
    # cannot later be replayed even when a fresh ordinary task is authorized.
    paused=set_status(page,modified,"pause");assert_refused(confirm(page,url,path,modified),"paused approval")
    restored=updated_review(page,paused,lambda:button(c4_review(page,paused),"恢复并重新预览").click())
    row_named(restored,"knowledge",CACHE)
    unchanged(evidence,"real_pause_resume_edited_second_item_zero_business_write",old,path)
    cancelled=set_status(page,restored,"cancel")
    assert_refused(confirm(page,url,path,restored),"cancelled actual proposal")
    unchanged(evidence,"actual_cancelled_edited_domain_never_writes",old,path)
    leave_native(page,panel,link)
    # Explicit request again for the same amended curriculum. Never silently
    # turn the cancelled approval back into a valid one.
    draft["knowledge"][1]["name"]=CACHE
    draft["knowledge"][1]["definition"]="直接映射缓存：按组索引和标记定位"
    draft["scope"]="缓存实验与直接映射缓存"
    edited,link=native_offer(page,evidence,url,path,supplier,panel,scope,draft)
    old=structural_tables(path)
    all_selected=updated_review(page,edited,lambda:button(c4_review(page,edited),"全选可确认项").click())
    loc=row_named(all_selected,"knowledge",LOCALITY);cache=row_named(all_selected,"knowledge",CACHE);edge=row_named(all_selected,"relation")
    assert loc["id"] in all_selected["selected"] and cache["id"] in all_selected["selected"]
    assert loc["id"] in cache["dependsOn"]
    assert loc["action"] in ("reuse","project"),loc
    # Deselect locality: the cache child and its dependent edge must leave the
    # selected subset; direct reselect of cache alone is refused.
    partial=select_row(page,all_selected,loc)
    assert loc["id"] not in partial["selected"] and cache["id"] not in partial["selected"] and edge["id"] not in partial["selected"]
    card=c4_review(page,partial)
    checkbox=c4_item(card,cache).get_by_role("checkbox")
    checkbox.click()
    expect(card.get_by_role("status")).to_contain_text("请先明确选择依赖",timeout=5000)
    expect(c4_item(card,cache)).to_have_attribute("data-selected","false")
    again=updated_review(page,partial,lambda:button(c4_review(page,partial),"全选可确认项").click())
    assert loc["id"] in again["selected"] and cache["id"] in again["selected"]
    edge=row_named(again,"relation")
    if edge["allowed"]:
        if edge["id"] not in again["selected"]:
            # An initially blocked edge becomes newly eligible only after
            # the dependency is reselected and the server recomputes preview.
            again=select_row(page,again,edge)
        assert edge["id"] in again["selected"],"actual relation was never selected"
        chosen=select_row(page,again,row_named(again,"relation"))
    else:
        # A missing authority/evidence cannot be accepted as a deselection
        # test; the reviewed real source provided in this fixture is required.
        raise AssertionError("real evidentiary same-domain relation unexpectedly disabled: "+repr(edge))
    assert loc["id"] in chosen["selected"] and cache["id"] in chosen["selected"] and edge["id"] not in chosen["selected"]
    unchanged(evidence,"real_dependency_closure_and_relation_deselect_zero_business_write",old,path)
    evidence.shot(page,"actual-course-selected-knowledge-unselected-relation-desktop")
    page.set_viewport_size(MOBILE);expect(c4_review(page,chosen)).to_be_visible()
    no_overflow(page,c4_review(page,chosen));proof_no_gpu(page)
    evidence.shot(page,"actual-course-selected-knowledge-unselected-relation-mobile")
    receipt=apply_real(page,evidence,url,path,chosen,keyboard=True)
    newnotes=local_notes(page,url)
    assert set(before_notes)<=set(newnotes) and all(newnotes[k]==before_notes[k] for k in before_notes)
    added=[n for k,n in newnotes.items() if k not in before_notes]
    assert len(added)==1 and CACHE in added[0]["body"],added
    entry=get_plot(surface(page,url,path,star),added[0]["id"])
    assert entry["status"]=="pending" and entry["stage"]==0
    [referenced]=[r for r in receipt["reusedKnowledge"] if r["noteId"]==fixture["note"]["id"]]
    assert referenced["knowledgeId"]==fixture["plot"]["knowledgeId"] and referenced["plotId"]==fixture["plot"]["id"]
    assert any(x["node"]==fixture["note"]["id"] and x["target"]==star["id"] and x["kind"]=="投影" for x in active_links(page,url))
    assert len([p for p in surface(page,url,path,star)["plots"] if p["noteId"]==fixture["note"]["id"]])==0, "same knowledge silently duplicated as new primary building"
    assert all(x in active_links(page,url) for x in before_links)
    assert all(x["kind"]=="投影" for x in active_links(page,url) if x not in before_links),"deselected relation got persisted"
    preserve_existing(page,url,path,fixture,old)
    evidence.mark("explicit_native_domain_once_applies_chosen_closure_and_reuses_locality",changeId=receipt["changeId"],
                  originalNote=fixture["note"]["id"],originalKnowledge=fixture["plot"]["knowledgeId"],
                  projectedPlot=referenced["plotId"],newNote=added[0]["id"],newKnowledge=entry["knowledgeId"],newPlot=entry["id"],
                  deselectedRelation=edge["id"],notMastery=True,cancelledOldProposal=pid(cancelled),
                  editOldVersion=ver(plan),editedVersion=ver(modified),selected=chosen["selected"],oneExactReceipt=True)
    page.set_viewport_size(SIZE);leave_native(page,panel,link)
    return dict(cacheNote=added[0],cachePlot=entry,localityProjection=referenced,receipt=receipt,draft=draft)


def incremental_course(page,evidence,url,path,supplier,panel,scope,fixture,star,course):
    # Exact same course, explicit new approval, no duplicate body/note/plot;
    # previous omitted edge stays omitted. Reuse is genuine, not replacement.
    draft=course["draft"]
    stale,link=native_offer(page,evidence,url,path,supplier,panel,scope,draft)
    # A parent scope created before the first course confirmation must not
    # silently inherit the new cache note. Explicit renewed scope is required.
    stale_cache=row_named(stale,"knowledge",CACHE)
    assert not stale_cache["allowed"] and stale["blocking"]
    before_refresh=structural_tables(path)
    expect(c4_review(page,stale).locator("[data-c4-confirm]")).to_be_disabled()
    assert_refused(confirm(page,url,path,stale),"stale parent scope cannot read new cache")
    evidence.shot(page,"actual-old-parent-scope-new-cache-not-inherited")
    set_status(page,stale,"cancel");leave_native(page,panel,link)
    access=access_panel(panel);button(access,"取消当前任务").click()
    expect(access.get_by_test_id("v2r-guide-current-scope")).to_have_count(0)
    scope=create_task_ui(page,access,url,path,"C4 重新授权已有缓存",[fixture["galaxy"]],30,200000)
    if not access.get_by_test_id("v2r-guide-domain-permit").is_visible():
        access.get_by_text("建星与建域提案权限",exact=True).click()
    with page.expect_response(response_is("POST","/api/v2/changes/scope-grant")) as granted:
        button(access,"授权本任务生成建域提案").click()
    assert "domain" in ok(granted.value)["actions"]
    unchanged(evidence,"old_task_cannot_inherit_new_note_then_real_refresh_reauthorizes",before_refresh,path)
    candidate,link=native_offer(page,evidence,url,path,supplier,panel,scope,draft)
    edge=row_named(candidate,"relation")
    if edge["id"] in candidate["selected"]:candidate=select_row(page,candidate,edge)
    baseline=structural_tables(path);oldnotes=local_notes(page,url);bodies=state(page,url)[1]
    oldlinks=active_links(page,url);plots=surface(page,url,path,star)["plots"]
    receipt=apply_real(page,evidence,url,path,candidate)
    assert not receipt["createdKnowledge"] and len(receipt["reusedKnowledge"])==2
    assert local_notes(page,url)==oldnotes and state(page,url)[1]==bodies
    assert surface(page,url,path,star)["plots"]==plots and active_links(page,url)==oldlinks
    unchanged(evidence,"same_course_explicit_reapproval_only_no_duplicates",baseline,path,allow_tables=("c4_commits","c4_blueprints"))
    leave_native(page,panel,link)
    # Two genuine distinct local sources with same title. No guessing which
    # should be used: only the unrelated new chapter may proceed.
    close_guide(page,panel)
    duplicate1=note_capture(page,"# 同名缓存\n\nC4 合成 A 范围","C4 同名来源 A")
    duplicate2=note_capture(page,"# 同名缓存\n\nC4 合成 B 范围","C4 同名来源 B")
    assert duplicate1["id"]!=duplicate2["id"]
    oldnote_ids=set(local_notes(page,url));oldplots=surface(page,url,path,star)["plots"]
    panel=open_guide(page)
    draft2=base_draft(fixture,"domain",planet_id=star["id"],more=True,ambiguous=True)
    draft2["knowledge"][1]=draft["knowledge"][1]
    # independent new chapter plus an ambiguous candidate and a dependent
    # branch, all from the same local synthetic provider tool shape.
    draft2["knowledge"].append(dict(id="ambiguous-child",name="需要先澄清的缓存扩展",dependsOn=["ambiguous"]))
    candidate,link=native_offer(page,evidence,url,path,supplier,panel,scope,draft2)
    ambiguity=row_named(candidate,"knowledge","同名缓存")
    assert not ambiguity["allowed"] and "同名" in ambiguity.get("issue",""),ambiguity
    child=row_named(candidate,"knowledge","需要先澄清的缓存扩展")
    assert ambiguity["id"] in child["dependsOn"]
    assert candidate["blocking"],candidate
    card=c4_review(page,candidate)
    expect(card.locator("[data-c4-confirm]")).to_be_disabled()
    actual_baseline=structural_tables(path)
    assert_refused(confirm(page,url,path,candidate),"ambiguous selected request")
    unchanged(evidence,"ambiguity_blocks_selected_branch_and_direct_API",actual_baseline,path)
    restricted=updated_review(page,candidate,lambda:button(c4_review(page,candidate),"全选可确认项").click())
    assert ambiguity["id"] not in restricted["selected"] and child["id"] not in restricted["selected"]
    vm=row_named(restricted,"knowledge",VIRTUAL)
    assert vm["id"] in restricted["selected"]
    edge=row_named(restricted,"relation")
    if edge["id"] in restricted["selected"]:restricted=select_row(page,restricted,edge)
    assert not restricted["blocking"]
    evidence.shot(page,"actual-incremental-ambiguous-branch-blocked-independent-chapter")
    unchanged(evidence,"incremental_independent_choice_preview_still_zero_write",actual_baseline,path)
    receipt=apply_real(page,evidence,url,path,restricted,keyboard=True)
    created=receipt["createdKnowledge"]
    assert len(created)==1 and created[0]["itemId"]=="vm",created
    after=local_notes(page,url);assert set(after)-oldnote_ids=={created[0]["noteId"]}
    assert after[duplicate1["id"]]==duplicate1 and after[duplicate2["id"]]==duplicate2
    vmplot=get_plot(surface(page,url,path,star),created[0]["noteId"])
    assert vmplot["status"]=="pending" and vmplot["stage"]==0
    assert all(x in surface(page,url,path,star)["plots"] for x in oldplots)
    preserve_existing(page,url,path,fixture,actual_baseline)
    evidence.mark("actual_incremental_reuses_course_only_independent_new_chapter_written",
                  changeId=receipt["changeId"],ambiguousIds=[duplicate1["id"],duplicate2["id"]],
                  retainedCandidates=receipt["remainingCandidates"],vm=created[0],sameCourseIdentity=star["id"],
                  oldCacheKnowledge=course["cachePlot"]["knowledgeId"],oldPlotUnchanged=True)
    leave_native(page,panel,link)
    return panel,scope

def revoke_native_course(page,evidence,url,path,supplier,panel,scope,fixture,star):
    access=access_panel(panel)
    draft=base_draft(fixture,"domain",planet_id=star["id"],more=True)
    draft["knowledge"].append(dict(id="must-not-write",name="撤权候选不得创建"))
    plan,link=native_offer(page,evidence,url,path,supplier,panel,scope,draft)
    before=structural_tables(path)
    leave_native(page,panel,link)
    with page.expect_response(response_is("POST","/api/v2/changes/scope-grant")) as resp:
        button(access,"撤销建域提案权限").click()
    assert "domain" not in ok(resp.value)["actions"]
    assert_refused(confirm(page,url,path,plan),"native domain revoked")
    unchanged(evidence,"actual_domain_scope_revocation_invalidates_old_confirm",before,path)
    with page.expect_response(response_is("POST","/api/v2/changes/scope-grant")) as resp:
        button(access,"授权本任务生成建域提案").click()
    assert "domain" in ok(resp.value)["actions"]
    assert_refused(confirm(page,url,path,plan),"regrant does not resurrect old domain")
    unchanged(evidence,"actual_domain_regrant_cannot_resurrect_prior_candidate",before,path)
    button(access,"取消当前任务").click()
    expect(access.get_by_test_id("v2r-guide-current-scope")).to_have_count(0)
    assert_refused(confirm(page,url,path,plan),"ended task old domain")
    unchanged(evidence,"actual_parent_task_end_old_domain_approval_refused",before,path)
    close_guide(page,panel);proof_no_gpu(page)

def material_flow(page):
    from c1_browser import manage
    m=manage(page)
    m.get_by_test_id("v2r-open-import-approval").click()
    drawer=page.get_by_test_id("v2r-domain-drawer");expect(drawer).to_be_visible()
    expect(drawer.locator("[data-c4-material-form]")).to_be_visible()
    return drawer

def material_form(drawer,purpose,body=None,source=None,existing=None,planet=None):
    form=drawer.locator("[data-c4-material-form]");expect(form).to_be_visible()
    form.get_by_label("导入用途").select_option(purpose)
    if existing:
        form.get_by_label("资料输入方式").select_option("existing")
        query=form.get_by_label("查找已有原件");query.fill(existing["id"])
        button(form,"检索本地笔记").click()
        selector=form.get_by_label("原始笔记")
        expect(selector.locator("option[value='"+existing["id"]+"']")).to_have_count(1,timeout=15000)
        selector.select_option(existing["id"])
    else:
        form.get_by_label("资料输入方式").select_option("local")
        form.get_by_label("原文来源").fill(source)
        form.get_by_label("资料原文").fill(body)
    if purpose=="inbox" and planet:form.get_by_label("归属目标星球（可先留待整理区）").select_option(planet["id"])
    return form

def material_preview(page,drawer,form):
    with page.expect_response(response_is("POST",DOMAIN+"/material-preview"),timeout=25000) as rsp:
        button(form,"预览资料处理").click()
    plan=ok(rsp.value);c4_review(page,plan)
    assert plan["mode"]=="material"
    return plan

def material_select(page,plan,row):
    card=c4_review(page,plan)
    with page.expect_response(response_is("POST",DOMAIN+"/material-preview"),timeout=25000) as rsp:
        c4_item(card,row).get_by_role("checkbox").click()
    result=ok(rsp.value)
    assert pid(result)==pid(plan) and ver(result)>ver(plan)
    c4_review(page,result)
    return result

def next_material(drawer):
    button(drawer,"资料与待整理").click()
    expect(drawer.locator("[data-c4-material-form]")).to_be_visible()

def unchanged_learning_and_sky(path,old,*,allow_tasks=False,allow_layout=False):
    after=structural_tables(path)
    for k in ("sky","verification","contributions","weekly_reports","knowledge_links","surface_knowledge_layout","cognitive_tasks"):
        if (allow_tasks and k=="cognitive_tasks") or (allow_layout and k=="surface_knowledge_layout"):continue
        assert after["tables"].get(k)==old["tables"].get(k),(k,"unexpected import changes")
    return after

def material_tests(page,evidence,url,path,supplier,fixture,star,course):
    drawer=material_flow(page)
    before=structural_tables(path);old=local_notes(page,url)
    unknown=material_preview(page,drawer,material_form(drawer,"unknown",body="# C4 未确定用途\n\n"+PRIVATE_MATERIAL,source="未澄清本地来源"))
    assert unknown["blocking"];expect(c4_review(page,unknown).locator("[data-c4-confirm]")).to_be_disabled()
    assert_refused(confirm(page,url,path,unknown),"unknown material purpose",expected=(403,409,422))
    set_status(page,unknown,"cancel")
    unchanged(evidence,"unknown_material_must_clarify_no_write",before,path)
    next_material(drawer)
    ordinary_body="# C4 普通资料\n\n"+LOCALITY+" 与 "+CACHE+"。仅保留本地学习资料。"
    before=structural_tables(path);old=local_notes(page,url)
    ordinary=material_preview(page,drawer,material_form(drawer,"material",body=ordinary_body,source="C4 本地普通阅读"))
    wanted=row_named(ordinary,"reference",LOCALITY);other=row_named(ordinary,"reference",CACHE)
    assert other["id"] not in ordinary["selected"]
    choice=material_select(page,ordinary,wanted)
    assert wanted["id"] in choice["selected"] and other["id"] not in choice["selected"]
    unchanged(evidence,"ordinary_material_selective_preview_no_write",before,path)
    evidence.shot(page,"actual-material-selected-reference-unselected-other")
    receipt=apply_real(page,evidence,url,path,choice)
    nid=receipt["noteId"];notes=local_notes(page,url)
    assert set(notes)==set(old)|{nid} and notes[nid]["body"]==ordinary_body
    assert all(notes[k]==old[k] for k in old)
    oldplot=get_plot(surface(page,url,path,fixture["old"]),fixture["note"]["id"])
    cacheplot=get_plot(surface(page,url,path,star),course["cacheNote"]["id"])
    assert nid in oldplot["noteRefs"] and nid not in cacheplot["noteRefs"]
    assert {k:v for k,v in oldplot.items() if k not in ("noteRefs","noteIds")}=={k:v for k,v in fixture["plot"].items() if k not in ("noteRefs","noteIds")}
    fixture["plot"]=oldplot
    assert not library_detail(page,url,path,notes[nid])["note"].get("metadata",{}).get("kind")
    unchanged_learning_and_sky(path,before,allow_layout=True)
    evidence.mark("ordinary_material_only_archived_and_selected_existing_reference",noteId=nid,selectedPlot=oldplot["id"],
                  excludedPlot=cacheplot["id"],noNewKnowledgeOrRewards=True)
    next_material(drawer)
    historic_body="# C4 历史成果\n\n个人提交一段历史实验记录；未经独立核验。"
    before=structural_tables(path)
    historical=material_preview(page,drawer,material_form(drawer,"historical",body=historic_body,source="C4 本地历史成果"))
    archive=row_named(historical,"archive");pending=row_named(historical,"historical")
    assert archive["id"] in historical["selected"] and pending["id"] in historical["selected"]
    unchanged(evidence,"historic_achievement_pending_preview_zero_write",before,path)
    evidence.shot(page,"actual-historical-achievement-not-mastered")
    receipt=apply_real(page,evidence,url,path,historical)
    hnote=receipt["noteId"];task=receipt["taskId"]
    assert hnote and task and local_notes(page,url)[hnote]["body"]==historic_body
    after=unchanged_learning_and_sky(path,before,allow_tasks=True)
    assert after["tables"].get("cognitive_tasks")!=before["tables"].get("cognitive_tasks")
    evidence.mark("historical_achievement_creates_actual_pending_task_not_grade_or_building",noteId=hnote,taskId=task,noVerificationGrowth=True)
    next_material(drawer)
    before=structural_tables(path)
    inbox=material_preview(page,drawer,material_form(drawer,"inbox",body="# C4 待整理笔记\n\n"+PRIVATE_MATERIAL,source="C4 本地待整理来源"))
    unchanged(evidence,"explicit_inbox_preview_no_write",before,path)
    receipt=apply_real(page,evidence,url,path,inbox)
    inboxid=receipt["noteId"];n=local_notes(page,url)[inboxid]
    assert PRIVATE_MATERIAL in n["body"] and not library_detail(page,url,path,n)["references"]
    unchanged_learning_and_sky(path,before)
    evidence.mark("actual_unassigned_inbox_raw_note_no_graph",noteId=inboxid)
    page.keyboard.press("Escape")
    # The source is independent AI generated only on explicit request. C2's
    # existing actual edit/restore proves AI-origin metadata and history stay.
    from c1_browser import close_manage,guide_panel
    from c2_browser import ordinary_and_ai_generation,edit_and_restore_AI
    expect(drawer).not_to_be_visible()
    management=guide_panel(page)
    expect(management.get_by_test_id("v2r-open-import-approval")).to_be_visible(timeout=15000)
    close_manage(page,management)
    data={}
    ordinary_and_ai_generation(page,evidence,url,path,supplier,data)
    edit_and_restore_AI(page,evidence,url,path,data,supplier)
    ai=data["ai"]
    before=structural_tables(path);raw=local_notes(page,url)
    assert not library_detail(page,url,path,ai)["references"]
    drawer=material_flow(page);form=material_form(drawer,"inbox",existing=ai,planet=star)
    proposal=material_preview(page,drawer,form);classify=row_named(proposal,"classify")
    if classify["id"] not in proposal["selected"]:proposal=material_select(page,proposal,classify)
    unchanged(evidence,"AI_inbox_migration_preview_same_note_no_file_write",before,path)
    evidence.shot(page,"actual-AI-inbox-explicit-same-identity-classification")
    receipt=apply_real(page,evidence,url,path,proposal)
    assert receipt["noteId"]==ai["id"] and local_notes(page,url)==raw
    entry=get_plot(surface(page,url,path,star),ai["id"])
    assert entry["status"]=="pending" and entry["stage"]==0
    assert ai["metadata"]["kind"]=="ai" and not entry.get("evidenceTaskIds")
    for table in ("verification","cognitive_tasks","contributions","weekly_reports"):
        assert structural_tables(path)["tables"].get(table)==before["tables"].get(table)
    evidence.mark("explicit_AI_inbox_migration_preserves_ID_version_AI_origin_no_mastery",
                  noteId=ai["id"],version=ai["expected_version"],replyId=ai["metadata"]["replyId"],
                  plot=entry["id"],pending=True,exactPersonalAndAIRecords=True)
    page.keyboard.press("Escape")
    return ai


def public_v2_roundtrip(page,evidence,url,path,supplier,fixture,star,course):
    from c1_browser import close_manage,manage,guide_panel
    from c2_browser import attach_file
    # Ensure a genuinely private local original exists. The actual C2
    # consented export includes only an explicit safe alias + MIME category.
    if button(guide_panel(page),"返回工作台").is_visible():
        close_manage(page,guide_panel(page))
    attach_file(page,evidence,course["cacheNote"],"C4_PRIVATE_ATTACHMENT.md",PRIVATE_MATERIAL,url,path)
    baseline=structural_tables(path);private_notes=local_notes(page,url)
    beforelinks=active_links(page,url);n=len(supplier["calls"])
    page.evaluate("Object.defineProperty(window,'showSaveFilePicker',{value:undefined,configurable:true})")
    m=manage(page);button(m,"公开模板").click()
    dialog=page.get_by_role("dialog",name="公开模板");expect(dialog).to_be_visible()
    button(dialog,"制作模板").click()
    dialog.get_by_role("checkbox",name=fixture["galaxy"]["name"],exact=True).check()
    with page.expect_response(response_is("POST","/api/v2/public-template/preview-export")) as initial:
        button(dialog,"预览公开内容").click()
    p=ok(initial.value);root=dialog.get_by_test_id("v2r-public-preview")
    row=root.locator("[data-public-source-id='"+fixture["galaxy"]["id"]+"']")
    row.get_by_role("textbox").fill("C4 中性公开学习星系")
    candidate_name="公共课程资料目录"
    root.get_by_text("核对排除的附件",exact=True).click()
    item=root.locator("[data-excluded-attachment]").filter(has_text="C4_PRIVATE_ATTACHMENT.md")
    expect(item).to_have_count(1)
    item.get_by_label("公开附件名称 · C4_PRIVATE_ATTACHMENT.md").fill(candidate_name)
    item.get_by_label("附件公开归属 · C4_PRIVATE_ATTACHMENT.md").select_option(star["id"])
    button(item,"加入附件元数据（不含原件）").click()
    with page.expect_response(response_is("POST","/api/v2/public-template/preview-export")) as wire:
        button(dialog,"预览公开内容").click()
    receipt=ok(wire.value);package=receipt["package"]
    assert package["format"]=="cognisphere.public.v2" and len(package["attachments"])==1
    assert package["attachments"][0]["name"]==candidate_name and package["attachments"][0]["kind"]=="metadata-only"
    rawjson=json.dumps(package,ensure_ascii=False)
    assert all(v not in rawjson for v in (PRIVATE_MATERIAL,PRIVATE_LOCAL,"C4_PRIVATE_ATTACHMENT.md",fixture["galaxy"]["id"],evidence.secret))
    root.get_by_text("核对实际导出 JSON（名称、字段、路线和资源）",exact=True).click()
    visible=root.get_by_test_id("v2r-public-json").inner_text()
    assert json.loads(visible)==package
    evidence.shot(page,"actual-C2-v2-export-authorized-safe-metadata")
    with page.expect_response(response_is("POST","/api/v2/public-template/confirm-export")) as final:
        with page.expect_download(timeout=25000) as download:button(root,"确认并下载公开模板").click()
    actual=Path(download.value.path()).read_bytes()
    assert actual==visible.encode("utf8") and ok(final.value)==package
    public_file=evidence.output/"actual-C2-v2-safe-template.json";public_file.write_bytes(actual)
    unchanged(evidence,"actual_C2_v2_export_source_preserved_byte_exact",baseline,path)
    button(dialog,"导入模板").click()
    before=structural_tables(path)
    with page.expect_response(response_is("POST",DOMAIN+"/public-preview")) as read:
        dialog.get_by_label("模板文件").set_input_files(public_file)
    plan=ok(read.value);c4_review(page,plan)
    assert plan["mode"]=="public" and not plan["selected"]
    galaxy=row_named(plan,"public-node","C4 中性公开学习星系")
    planet=row_named(plan,"public-node",STAR)
    excluded=row_named(plan,"public-node",fixture["old"]["name"])
    metadata=row_named(plan,"public-metadata")
    assert galaxy["id"] in planet["dependsOn"] and planet["id"] in metadata["dependsOn"]
    # Actual user marks only root, selected child and the metadata row.
    for row in (galaxy,planet,metadata):
        card=c4_review(page,plan)
        with page.expect_response(response_is("POST",DOMAIN+"/public-preview")) as revise:
            c4_item(card,row).get_by_role("checkbox").click()
        old_plan=plan;plan=ok(revise.value);assert pid(plan)==pid(old_plan) and ver(plan)>ver(old_plan)
        c4_review(page,plan)
    assert set(plan["selected"])=={galaxy["id"],planet["id"],metadata["id"]} and excluded["id"] not in plan["selected"]
    unchanged(evidence,"actual_C4_public_import_selective_metadata_preview_no_write",before,path)
    evidence.shot(page,"actual-public-v2-import-metadata-not-raw-files")
    legacy=page.request.post(url+"/api/v1/public-template/import",
              headers={**session_headers(page,url),"X-Workspace":__import__("urllib.parse",fromlist=["quote"]).quote(path_query(page,url,path)["path"])},
              data=dict(template=package,selected=[galaxy["id"]]))
    assert legacy.status in (403,409,422)
    unchanged(evidence,"legacy_public_direct_import_cannot_bypass_C4_approval",before,path)
    receipt=apply_real(page,evidence,url,path,plan)
    assert receipt["publicMetadataCount"]==1 and not receipt["createdKnowledge"]
    after=structural_tables(path)
    assert local_notes(page,url)==private_notes and active_links(page,url)==beforelinks
    assert after["files"]==before["files"] and after["database"]==before["database"]
    for t in ("verification","contributions","weekly_reports","cognitive_tasks","surface_knowledge_layout","knowledge_links"):
        assert after["tables"].get(t)==before["tables"].get(t)
    newbod=state(page,url)[1]
    [imported_g]=[b for b in newbod if b["name"]=="C4 中性公开学习星系"]
    [imported_p]=[b for b in newbod if b["parent"]==imported_g["id"]]
    assert imported_p["name"]==STAR and imported_p["id"]!=star["id"]
    from contextlib import closing
    import sqlite3
    with closing(sqlite3.connect((path/"database/cognisphere.db").as_uri()+"?mode=ro",uri=True)) as sql:
        rows=sql.execute("SELECT node,name,media_type FROM public_attachment_metadata").fetchall()
        assert (imported_p["id"],candidate_name,"text/markdown") in rows
    assert len(supplier["calls"])==n
    evidence.mark("real_C2_v2_export_to_C4_selective_import_safe_metadata_only",
                  exportSha256=sha256(actual).hexdigest(),metadataCount=1,newGalaxy=imported_g["id"],
                  selectedPlanet=imported_p["id"],excludedPlanet=excluded["name"],noPrivateBytes=True,
                  noFormalRelationsOrMastery=True)
    # Actual Sharing's success may reload; normalize to workbench with cold
    # load, keeping all previously verified business data.
    page.reload(wait_until="domcontentloaded");expect(wb(page)).to_be_visible(timeout=18000);proof_no_gpu(page)

def actual_old_art_opt_in(page,evidence,url,path,fixture,star,types):
    from b1_browser import draw,scene,exit_scene,positions
    page.reload(wait_until="domcontentloaded");expect(wb(page)).to_be_visible(timeout=18000)
    proof=proof_no_gpu(page)
    before=structural_tables(path)
    evidence.mark("actual_C4_default_no_GPU_before_opt_in",probe=proof)
    select(page,fixture["galaxy"]);button(wb(page),"查看三维场景").click()
    expected=[fixture["old"]["id"],star["id"]]
    probes=draw(page,fixture["galaxy"]["id"],expected)
    live=scene(page);canvas=live.get_by_test_id("v2r-space-canvas")
    expect(live).to_have_attribute("data-asset-state","loaded",timeout=25000)
    names=["A10 star layer 0","A10 star layer 1","A10 star layer 2","A10 diffuse filaments","A2 distant dust"]
    for name in names:expect(canvas).to_have_attribute("data-deep-space-layers",re.compile(re.escape(name)),timeout=25000)
    drawn=json.loads(canvas.get_attribute("data-deep-space-layers"))
    assert set(names)<=set(drawn)
    management="management-star:"+fixture["galaxy"]["id"]
    for identity in [management,*expected]:
        expect(canvas).to_have_attribute("data-drawn-asset-ids",re.compile(re.escape(identity)),timeout=25000)
    rendered=json.loads(canvas.get_attribute("data-drawn-asset-ids"))
    assert {management,*expected}<=set(rendered)
    paths=page.evaluate("()=>performance.getEntriesByType('resource').map(e=>new URL(e.name).pathname)")
    receipt={}
    for filename in ("management-star","ml-planet"):
        sources=list((ROOT/"docs/v2r/evidence/A7/celestial").glob(filename+".glb"))
        assert len(sources)==1
        urls=[x for x in paths if re.search(filename+r"-[^/]+\.glb$",x)]
        assert len(set(urls))==1,urls
        wire=page.request.get(url+urls[0]);assert wire.ok
        raw=wire.body();local=(DIST/urls[0].lstrip("/")).read_bytes()
        original=sources[0].read_bytes()
        assert raw==local==original,(filename,"A7 production GLB bytes not exact")
        receipt[filename]=dict(url=urls[0],sha256=sha256(raw).hexdigest(),bytes=len(raw))
    evidence.shot(page,"actual-optin-A2-A10-deep-space-A7-celestials")
    evidence.mark("actual_old_shared_assets_render_and_exact_bytes",drawnAssetIds=rendered,deepSpaceLayers=drawn,
                  legacyAssetReceipt=receipt,graphics=probes,coordinateReceipts=positions(page,expected),
                  actualSourceA10="docs/v2r/evidence/A10/universe/universe.mjs",actualSourceA2="docs/v2r/evidence/A2/visual/visual.mjs")
    chosen=next(t for t in types if t["type"]=="wetland-archipelago")
    control=live.locator("[data-body-id='"+chosen["id"]+"']")
    while not control.is_visible():
        button(live,"下一页").click()
        expect(control).to_be_visible(timeout=15000)
    control.click();expect(live).to_have_attribute("data-scope-id",chosen["id"])
    typed=live.locator("[data-planet-visual-type='"+chosen["type"]+"']")
    expect(typed).to_be_visible()
    expect(typed).to_have_attribute("data-planet-environment-seed",str(chosen["seed"]))
    expect(typed).to_contain_text("不是该类型的最终实景")
    evidence.shot(page,"actual-typed-orbit-shows-stable-recipe-and-D1-boundary")
    expect(live).to_have_attribute("data-renderer","webgl2",timeout=25000)
    exit_scene(page,fixture["galaxy"]["id"])
    unchanged(evidence,"real_opt_in_assets_and_return_never_change_business",before,path)
    evidence.mark("C4_noncoastal_type_truthful_concept_only_no_final_D1_claim",planetId=chosen["id"],type=chosen["type"],
                  stableSeed=chosen["seed"],realGPUOptInOnly=True,priorA7AssetsRetained=True)

def run(browser,evidence,temp,supplier,secret):
    runtime=temp/"runtime";runtime.mkdir();context=None;page=None
    try:
      with server(runtime,spare_port(),1) as (url,volume):
        context,page=evidence.page(browser,url);context.add_init_script(TRACE)
        context.add_init_script("Object.defineProperty(window,'showSaveFilePicker',{value:undefined,configurable:true})")
        page.goto(url,wait_until="domcontentloaded")
        path=new_workspace(page,evidence,url,volume,"C4 合成知识建域验收")
        expect(wb(page)).to_be_visible();proof_no_gpu(page)
        evidence.shot(page,"actual-C4-lightweight-workbench")
        fixture=seed_existing(page,evidence,url,path)
        panel,access,scope=native_scope(page,evidence,url,path,supplier,fixture)
        star=ordinary_build_star(page,evidence,url,path,supplier,panel,scope,fixture)
        course=explicit_course(page,evidence,url,path,supplier,panel,scope,fixture,star)
        panel,scope=incremental_course(page,evidence,url,path,supplier,panel,scope,fixture,star,course)
        revoke_native_course(page,evidence,url,path,supplier,panel,scope,fixture,star)
        material_tests(page,evidence,url,path,supplier,fixture,star,course)
        public_v2_roundtrip(page,evidence,url,path,supplier,fixture,star,course)
        types=manual_six_types(page,evidence,url,path,fixture)
        original=structural_tables(path)
        actual_old_art_opt_in(page,evidence,url,path,fixture,star,types)
        assert structural_tables(path)==original
        verify_no_source_leak(supplier)
      context.close();context=None
      evidence.mark("start_real_C4_server_restart")
      with server(runtime,spare_port(),2) as (url,volume):
        context,page=evidence.page(browser,url);context.add_init_script(TRACE)
        stable_environment_after_reopen(page,evidence,url,path,fixture,types,original,star)
        assert not evidence.external and not evidence.errors
      context.close();context=None
      # Complete already-approved C3 critical scenarios with the same frozen
      # C4 runtime and a new isolated workspace. No historical screenshots
      # or prior run reports can act as C4 regressions.
      evidence.mark("start_C3_critical_actual_product_regression")
      from c3_browser import run as c3_run
      c3tmp=temp/"c3-regression";c3tmp.mkdir()
      c3_run(browser,evidence,c3tmp,supplier,secret)
      clock_expiry_and_interrupt(evidence,c3tmp,browser)
      evidence.mark("start_C4_real_new_mixed_file_SQL_interruptions")
      c4_real_crash_check(evidence,temp)
      verify_no_source_leak(supplier)
    except Exception:
      if page and not page.is_closed():
        try:
            evidence.shot(page,"failed-last-visible")
            (evidence.output/"failed-visible-text.txt").write_text(evidence.clean(page.locator("body").inner_text(timeout=1500))[:15000],"utf8")
        except Exception:pass
      raise
    finally:
      if context:context.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--guard-nvidia",action="store_true")
    args=parser.parse_args()
    assert args.guard_nvidia,"root authorizes only a thermal-guarded real run"
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    secret="c4-local-only-synthetic-password-"+uuid4().hex
    with TemporaryDirectory(prefix="cog-c4-") as directory,suppliers(secret) as supplier:
      temp=Path(directory);evidence=Evidence(out,temp,secret);report={"status":"failed"}
      try:
        report.update(provenance())
        report["boundary"]="C4 synthetic actual production HTTP/Chrome; only controlled loopback models. C3 regression separately isolated. C4 design family choice/old art initial integration does not prove D1 complete ground or G2/#124/final release."
        tracked=subprocess.check_output(["git","-c","core.quotepath=false","ls-files","--cached","--others","--exclude-standard","--","*.py","qa/c3_browser.py","qa/c4_browser.py","frontend/src","frontend/public/planet-atlas","frontend/package-lock.json"],cwd=ROOT,encoding="utf8").splitlines()
        report["source_inputs_sha256"].update({p:sha256((ROOT/p).read_bytes()).hexdigest() for p in sorted(set(tracked)) if (ROOT/p).is_file() and ("/" not in p or p.startswith(("frontend/src/","frontend/public/planet-atlas/")) or p in ("qa/c3_browser.py","qa/c4_browser.py","frontend/package-lock.json"))})
        for relative in ("docs/v2r/evidence/A10/universe/universe.mjs","docs/v2r/evidence/A2/visual/visual.mjs","docs/v2r/evidence/A7/celestial/management-star.glb","docs/v2r/evidence/A7/celestial/ml-planet.glb"):
            report["source_inputs_sha256"][relative]=sha256((ROOT/relative).read_bytes()).hexdigest()
        report["dist_sha256"].update({p.relative_to(DIST).as_posix():sha256(p.read_bytes()).hexdigest() for p in (DIST/"planet-atlas").glob("*.svg")})
        assert len([k for k in report["dist_sha256"] if k.startswith("planet-atlas/")])==6
        with sync_playwright() as playwright,thermal_guard(args.guard_nvidia,report):
            chrome=playwright.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-sync","--no-first-run"])
            try:
                cdp=chrome.new_browser_cdp_session();gpu=cdp.send("SystemInfo.getInfo")["gpu"];cdp.detach()
                report["runtime"]={"browser":chrome.version,"viewports":[SIZE,MOBILE],"gl_renderer":(gpu.get("auxAttributes") or {}).get("glRenderer")}
                run(chrome,evidence,temp,supplier,secret)
            finally:chrome.close()
        assert all(sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in report["source_inputs_sha256"].items())
        assert all(sha256((DIST/k).read_bytes()).hexdigest()==v for k,v in report["dist_sha256"].items())
        assert not evidence.external and not evidence.errors
        verify_no_source_leak(supplier)
        report["sameCandidateByteHashesVerified"]=True;report["status"]="passed"
        evidence.mark("completed_real_C4_candidate_and_C3_regression",loopbackProviderCalls=len(supplier["calls"]),externalRequests=0,pageErrors=0)
      except Exception as exc:
        report["failure"]={"step":evidence.phase,"kind":type(exc).__name__,"details":evidence.clean(str(exc))}
        raise
      finally:
        report["loopback_provider_protocol_calls"]=supplier["calls"];evidence.save(report)


# C4's own new multi-file journal/SQL transaction: QA-only fault injection in
# isolated process. One deliberately interrupted before actual DB commit,
# another only after independent read observes committed receipt and pending
# stage. No shipping code or network is replaced.
C4_CRASH_DRIVER = __import__("b1_browser").SERVE.split("\nimport uvicorn\n",1)[0]+r"""
import re,uvicorn,notes
from sqlalchemy import event,text
from sqlalchemy.engine import Engine
mode=os.environ["C3_QA_MODE"]
if mode=="interrupt-c4-pre":
  @event.listens_for(Engine,"begin")
  def reset(conn):conn.info["c4_qa_tables"]=set()
  @event.listens_for(Engine,"after_cursor_execute")
  def observe(conn,cursor,statement,*args):
    sql=" ".join(statement.lower().split())
    seen=conn.info.setdefault("c4_qa_tables",set())
    for name in ("sky","knowledge_links","surface_knowledge_layout","note_operations","note_versions"):
      if re.match(r"^(?:insert(?: or replace)? into|update|delete from) "+name+r"\b",sql):seen.add(name)
    if re.match(r"^insert into c4_commits\b",sql):
      assert conn.in_transaction()
      assert {"sky","knowledge_links","surface_knowledge_layout","note_operations","note_versions"}<=seen,seen
      print("C4_PRE_COMMIT_STOP_AFTER_REAL_SKY_NOTE_PLOT_LINK_AND_RECEIPT",flush=True)
      os._exit(73)
if mode=="interrupt-c4-post":
  real=notes.recover
  def observe_recover(folder,engine):
    with engine.connect() as read:
      if read.dialect.has_table(read,"c4_commits") and read.scalar(text("SELECT COUNT(*) FROM c4_commits")):
        assert read.scalar(text("SELECT COUNT(*) FROM note_operations WHERE done=0"))>0
        print("C4_POST_COMMIT_STOP_BEFORE_ACTUAL_NOTE_RECOVERY",flush=True)
        os._exit(74)
    return real(folder,engine)
  notes.recover=observe_recover
uvicorn.run("server:app",host="127.0.0.1",port=int(os.environ["COGNISPHERE_PORT"]),proxy_headers=False,access_log=False)
"""

def c4_real_crash_check(evidence,temp):
    import c3_browser
    from c3_browser import instrumented_server,wire_headers,wire_workspace,wire_note
    saved_driver=c3_browser.CRASH_DRIVER
    c3_browser.CRASH_DRIVER=C4_CRASH_DRIVER
    try:
      for mode,code_expected in (("interrupt-c4-pre",73),("interrupt-c4-post",74)):
        box=temp/("p" if code_expected==73 else "q");box.mkdir()
        with instrumented_server(box/"crash",spare_port(),mode) as (url,volume,proc,launch,stop,log):
            headers=wire_headers(url);path,active=wire_workspace(url,headers,volume,"C4 synthetic journal interruption")
            code,original=remote_json(url,{**headers,"Idempotency-Key":uuid4().hex},"/api/v1/capture","POST",dict(body="# C4 synthetic original\n\nKnown preimage.",source="C4 synthetic local existing original"))
            assert code in (200,201) and original.get("id"),(mode,code,original,log.read_text("utf8",errors="replace")[-3500:])
            before=structural_tables(path)
            draft=dict(path=active,mode="domain",title="C4 synthetic atomic batch",
                       galaxyName="C4 隔离原子星系",planetName="C4 隔离原子星球",
                       visualType=TYPES[3],knowledge=[dict(id="item1",name="C4 原子知识新笔记")],relations=[])
            status,plan=remote_json(url,headers,DOMAIN+"/preview","POST",draft)
            assert status==200 and not plan["blocking"] and before==structural_tables(path)
            key=uuid4().hex;payload=dict(path=active,version=ver(plan),requestKey=key)
            try:unexpected=remote_json(url,headers,DOMAIN+"/"+pid(plan)+"/confirm","POST",payload)
            except OSError:pass
            else:raise AssertionError("C4 process was not interrupted: "+repr(unexpected)+" log="+log.read_text("utf8",errors="replace")[-3500:])
            assert proc.wait(timeout=15)==code_expected
            after=structural_tables(path)
            # Both phases preserve every existing original; until recovery
            # the staged suffix is not a visible Markdown note.
            assert all(after["files"].get(k)==v for k,v in before["files"].items())
            extra=set(after["files"])-set(before["files"])
            assert extra and all(k.startswith("knowledge/") and k.endswith(".tmp") for k in extra),extra
            if code_expected==73:
                assert before["tables"]==after["tables"] and before["database"]==after["database"]
                assert "C4_PRE_COMMIT_STOP_AFTER_REAL_SKY_NOTE_PLOT_LINK_AND_RECEIPT" in log.read_text("utf8")
            else:
                assert "C4_POST_COMMIT_STOP_BEFORE_ACTUAL_NOTE_RECOVERY" in log.read_text("utf8")
                assert after["tables"].get("c4_commits")!=before["tables"].get("c4_commits")
                assert after["tables"].get("surface_knowledge_layout")!=before["tables"].get("surface_knowledge_layout")
            port=spare_port();healthy=launch("healthy",port)
            try:
                restarted="http://127.0.0.1:"+str(port);fresh=wire_headers(restarted)
                result_code,receipt=remote_json(restarted,fresh,DOMAIN+"/"+pid(plan)+"/confirm","POST",payload)
                if code_expected==73:
                    assert result_code in (403,404,409,410),result_code
                    recovered=structural_tables(path)
                    assert recovered["tables"]==before["tables"]
                    assert set(recovered["files"])-set(before["files"])<=extra
                    assert all(recovered["files"].get(k)==v for k,v in before["files"].items())
                    _,session=remote_json(restarted,fresh,"/api/session")
                    assert not session["bodies"]
                    evidence.mark("C4_real_precommit_process_exit_no_formal_partial_data",exitCode=73,
                         exactDBVisibleFiles=True,oldApprovalRejected=True,
                         internalUncommittedStageCount=len(extra),internalOrphanCount=len(set(recovered["files"])-set(before["files"])),notVisibleNote=True)
                else:
                    assert result_code==200 and len(receipt["createdKnowledge"])==1
                    new_note=receipt["createdKnowledge"][0]["noteId"]
                    recovered=structural_tables(path)
                    assert any(x.endswith(new_note+".md") for x in recovered["files"]),recovered["files"].keys()
                    assert not any(x in recovered["files"] for x in extra)
                    _,session=remote_json(restarted,fresh,"/api/session")
                    assert len(session["bodies"])==2
                    code2,repeat=remote_json(restarted,fresh,DOMAIN+"/"+pid(plan)+"/confirm","POST",payload)
                    assert code2==200 and repeat==receipt and structural_tables(path)==recovered
                    evidence.mark("C4_real_postcommit_process_exit_actual_recovery_exact_idempotent",exitCode=74,
                         noteId=new_note,changeId=receipt["changeId"],stagedFileRecovered=True,oldOriginalRetained=True,
                         exactlyOneStableReceipt=True)
            finally:stop(healthy)
    finally:c3_browser.CRASH_DRIVER=saved_driver



if __name__=="__main__":main()

