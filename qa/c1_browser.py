"""C1/#91 production browser QA. Only disposable local users/workspaces.

No live commercial provider, external request, personal note, grading, or
business action from synthetic prompt output. The real local compatible server
probe is exercised against a loopback HTTP protocol double. Browser routes and
backend sockets remain restricted to loopback. Only one GPU run, authorized
and guarded. Historical verification fixture is clearly labeled (B3 helper).
"""
import argparse, base64, io, json, re, sqlite3, subprocess, zipfile
from contextlib import contextmanager
from hashlib import sha256
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from uuid import uuid4
from time import perf_counter
from datetime import datetime, timezone, timedelta
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from b1_browser import (Evidence,ROOT,DIST,server,spare_port,provenance,thermal_guard,
                        graphics,light,named_workspace,create,select,state,ok,
                        workspace_digest,button,wb,scene,draw,elapsed)
from b2_browser import no_flight_module_before_optin,camera_pose,TRACE,FLIGHT,FLIGHT_CANVAS,ready,keys,wait_pose
from b3_browser import (capture_note,place,surface,synthetic_historical_verification,
                        stable_plot_projection,local_notes,active_links,session_headers,
                        wire_path,table_snapshots,write_json,response_is,close_workbench_reader,
                        read_note_marker,strict_read_only,workspace_dump,relation,locate_plot,actual_mesh_pick,focus_read,read_pose)
from b4_browser import TRANSFER_TRACE,route_transition,snapshot_flight,back_world,NAV

SIZE={"width":1366,"height":768}
MOBILE={"width":390,"height":844}
G_NAME="C1 合成领域 星系"
P_NAME="C1 机械知识行星"
P2_NAME="C1 独立材料行星"
TITLE="C1 合成资料甲：局部性测试"
TITLE2="C1 合成资料乙：待核验"
PRIVATE_MARK="C1-PRIVATE-SYNTHETIC-NOTE-CONTENT-NEVER-SEND"
PRIVATE_MARK2="C1-UNVERIFIED-SYNTHETIC-NOTE-NEVER-SEND"
DRAFT="C1 草稿测试：不要发送我的个人笔记。"
PROMPT="C1 普通对话，请只回答测试问候。"
ANSWER="C1 回环模拟模型回复，未创建知识或笔记。"
AI_PROMPT="C1 请求解释合成概念，请保存独立 AI 笔记到待整理区，不建图。"
AI_REPLY="C1 回环合成解释：这是独立 AI 笔记候选，不代表学习掌握。"
AI_TOPIC="C1 合成来源候选：局部性回顾"
MODEL="c1-synthetic-local"
ONLINE_MODEL="c1-synthetic-online-unexecuted"
GUIDE="[data-v2r-guide]"
WORKBENCH="[data-v2r-workbench]"
MACRO="[data-v2r-macro-map]"
GROWTH="[data-v2r-growth]"
TODAY="[data-v2r-next-tasks]"
TOOL_PROBE="cognisphere_connection_probe"
CHALLENGE="cognisphere-c1-probe"


class C1Evidence(Evidence):
    def __init__(self,out,temp,secret):
        super().__init__(out,temp)
        self.secret=secret
    def clean(self,value):
        return super().clean(value).replace(self.secret,"[synthetic credential removed]")
    def shot(self,page,stem):
        # Mask local test directory and all secret UI inputs. No secret screenshots.
        masks=[page.get_by_text(re.compile(re.escape(str(self.root)),re.I)),page.locator('input[type=password]')]
        page.screenshot(path=self.output/f"{stem}.png",mask=masks,mask_color="#182334",timeout=20000,animations="disabled")
    def save(self,report):
        report.update(timeline=self.timeline,external_attempts=self.external,page_errors=self.errors,loopback_responses=len(self.network))
        raw=json.dumps(report,ensure_ascii=False,indent=2)
        assert self.secret not in raw,"credential unexpectedly present in evidence"
        (self.output/"c1-result.json").write_text(raw,"utf8")
        log="\n".join(json.dumps(x,ensure_ascii=False) for x in self.network)+"\n"
        assert self.secret not in log
        (self.output/"browser.log").write_text(log,"utf8")
        files=[p for p in self.output.iterdir() if p.is_file() and p.name!="SHA256SUMS.txt"]
        (self.output/"SHA256SUMS.txt").write_text("".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(files)),"utf8")


@contextmanager
def provider(secret):
    """Local protocol double; no commercial provider or real secret.
    Raw payload inspected in memory then discarded. Only safe observations
    (hash/shape/booleans, neutral exact probe flag) are archived.
    """
    control={"behavior":"fail","calls":[]}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            if self.path.endswith('/models'):
                self.respond(200,{"data":[{"id":MODEL}]})
            else:self.respond(404,{"error":"not found"})
        def respond(self,status,data):
            raw=json.dumps(data,ensure_ascii=False).encode('utf8')
            self.send_response(status); self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        def do_POST(self):
            raw=self.rfile.read(int(self.headers.get('Content-Length','0')))
            try: body=json.loads(raw)
            except ValueError: return self.respond(422,{"error":"invalid format"})
            if not self.path.endswith('/chat/completions'):return self.respond(404,{"error":"not found"})
            messages=body.get('messages',[])
            content='\n'.join(str(m.get('content','')) for m in messages if isinstance(m,dict))
            tool_names=[t.get('function',{}).get('name','') for t in body.get('tools',[]) if isinstance(t,dict)]
            primary=body.get('model')
            row={"path":urlsplit(self.path).path,"mode":control['behavior'],"model":primary,
                 "messageRoles":[m.get('role') for m in messages if isinstance(m,dict)],
                 "messageCount":len(messages),"toolNames":tool_names,
                 "toolChoice":body.get('tool_choice'),"payloadSha256":sha256(raw).hexdigest(),
                 "privateMarkerInPayload":PRIVATE_MARK.encode() in raw or PRIVATE_MARK2.encode() in raw,
                 "credentialInPayload":secret.encode() in raw,"credentialInAuthorization":secret in self.headers.get('Authorization',''),
                 "draftInPayload":DRAFT in content,"normalPrompt":PROMPT in content,"explicitAIPrompt":AI_PROMPT in content,
                 "replyPreferenceInPayload":"回复语言：中文。风格：详细。" in content,
                 "connectionPromptOnly":len(messages)==1 and content.strip()=="Reply OK",
                 "nativeProbeOnly":len(messages)==1 and content.strip()=="Return OK by calling only the supplied connection probe tool.",
                 "toolReceipts":[m.get('tool_call_id') for m in messages if isinstance(m,dict) and m.get('role')=='tool']}
            control['calls'].append(row)
            if row['privateMarkerInPayload'] or row['credentialInPayload']:
                return self.respond(400,{"error":"QA synthetic data leak rejected"})
            behavior=control['behavior']
            if behavior=='fail':return self.respond(503,{"error":"C1 deliberate local protocol fixture failure"})
            if behavior=='probe-text':
                message={"role":"assistant","content":json.dumps({"name":TOOL_PROBE,"arguments":{"challenge":CHALLENGE}})}
            elif TOOL_PROBE in tool_names:
                message={"role":"assistant","content":None,"tool_calls":[{"id":"c1-probe-call","type":"function","function":{"name":TOOL_PROBE,"arguments":json.dumps({"challenge":CHALLENGE})}}]}
            elif behavior=='plain-json':
                message={"role":"assistant","content":'{"name":"create_planet","arguments":{"name":"C1 未授权假星球"}}'}
            elif behavior=='skill-text':
                message={"role":"assistant","content":json.dumps({"name":tool_names[0] if tool_names else "create_planet","arguments":{}})}
            elif behavior in ('skill','skill-native'):
                # Actual registry contract will be supplied by implementation lane.
                message=control['skillResponder'](body,row)
            elif row['connectionPromptOnly']:message={"role":"assistant","content":"OK"}
            elif row['explicitAIPrompt']:message={"role":"assistant","content":AI_REPLY}
            else:message={"role":"assistant","content":ANSWER}
            self.respond(200,{"id":"c1-synthetic-reply","object":"chat.completion","model":primary,
                              "choices":[{"index":0,"message":message,"finish_reason":"tool_calls" if message.get('tool_calls') else "stop"}],
                              "usage":{"prompt_tokens":4,"completion_tokens":2,"total_tokens":6}})
    http=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=Thread(target=http.serve_forever,daemon=True);thread.start()
    control['endpoint']=f"http://127.0.0.1:{http.server_address[1]}/v1"
    try:yield control
    finally:http.shutdown();http.server_close();thread.join(timeout=4)


def scoped_path(page,url,path):
    return {"path":wire_path(page,url,path)}


def guide_api(page,url,path,resource):
    return ok(page.request.get(url+'/api/v2/guide/'+resource,params=scoped_path(page,url,path)))


def exact_core_data(page,url,path,planets):
    """Compare semantic data that restoring may legitimately change runtime prefs around."""
    return {"bodies":state(page,url)[1],"notes":local_notes(page,url),"links":active_links(page,url),
            "plots":{p['id']:[stable_plot_projection(x) | {"status":x['status'],"stage":x['stage']} for x in surface(page,url,path,p)['plots']] for p in planets}}


def no_overflow(page,scope=None):
    record=page.evaluate("""()=>({viewport:[innerWidth,innerHeight],documentWidth:document.documentElement.scrollWidth,
                                documentHeight:document.documentElement.scrollHeight,
                                bodyWidth:document.body.scrollWidth})""")
    assert max(record['documentWidth'],record['bodyWidth'])<=record['viewport'][0]+1,record
    if scope:
        geometry=scope.evaluate("e=>({scrollWidth:e.scrollWidth,clientWidth:e.clientWidth,rect:e.getBoundingClientRect().toJSON()})")
        assert geometry['scrollWidth']<=geometry['clientWidth']+1,geometry
        record['scope']=geometry
    return record


def proof_no_gpu(page):
    """Cold default including macro SVG: never load Three or probe GPU."""
    return light(page)


def new_workspace(page,evidence,url,volume,name):
    button(page,"创建工作区").click()
    page.get_by_label("主宇宙名称",exact=True).fill(name)
    hidden=page.locator('input[type="hidden"][name="path"]')
    expect(hidden).not_to_have_value('',timeout=12000)
    path=Path(hidden.input_value()).resolve()
    assert path.is_relative_to(volume.resolve()) and not path.exists()
    with page.expect_response(response_is('POST','/api/workspace')) as response:
        button(page,"创建并进入").click()
    ok(response.value)
    proof_no_gpu(page)
    page.reload(wait_until='domcontentloaded')  # real zoned startup before snapshots
    proof_no_gpu(page)
    current,bodies=state(page,url)
    assert current['name']==name and Path(current['path']).resolve()==path and not bodies
    return path


def capture_data(page,evidence,url,path):
    g=create(page,"新建星系",G_NAME,26,40,parent='',evidence=evidence,url=url)
    select(page,g)
    # Different actual radial bands so a same-system transfer still has
    # measurable endpoint displacement despite deterministic per-ID angular variation.
    p=create(page,"新建行星",P_NAME,43,0,parent=g['id'],evidence=evidence,url=url)
    p2=create(page,"新建行星",P2_NAME,66,100,parent=g['id'],evidence=evidence,url=url)
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    n1=capture_note(page,TITLE,PRIVATE_MARK,p['id'])
    n2=capture_note(page,TITLE2,PRIVATE_MARK2,p2['id'])
    plot1=place(page,evidence,url,path,p,n1);plot2=place(page,evidence,url,path,p2,n2)
    task=synthetic_historical_verification(page,evidence,url,path,plot1)
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    actual1=surface(page,url,path,p)['plots'][0];actual2=surface(page,url,path,p2)['plots'][0]
    assert (actual1['status'],actual1['stage'])==('unlocked',1)
    assert (actual2['status'],actual2['stage'])==('pending',0)
    edge=relation(page,n1,n2)
    actual_path=wire_path(page,url,path)
    h=session_headers(page,url)
    today=datetime.now(timezone.utc).date()
    goal=ok(page.request.post(url+'/api/v1/goals',params={'path':actual_path},headers=h,data={'types':['知识'],'scope':'C1 合成学习目标','deadline':(today+timedelta(days=6)).isoformat(),'budget':'20分钟','outcome':'QA 计划测试，不代表学习达标','stages':[{'node':actual1['knowledgeId'],'done':False,'skipped':''}]}))
    plan=ok(page.request.get(url+'/api/v1/planner',params={'path':actual_path}))
    planned={'title':'C1 合成今日任务','goal':goal['id'],'shared':[],'day':today.isoformat(),'minutes':15,'done':False}
    saved=ok(page.request.put(url+'/api/v1/planner',params={'path':actual_path},headers=h,data={**plan,'tasks':plan['tasks']+[planned]}))
    assert planned in saved['tasks']
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    evidence.mark('actual_personal_manual_capture_and_formal_placement',galaxy=g,planets=[p,p2],formalEdge=edge,actualGoalId=goal['id'],actualPlan=planned,
                  plots=[actual1,actual2],historicalSyntheticTask=task,liveGrading=False)
    return g,p,p2,n1,n2


def guide_panel(page):
    return page.get_by_role('complementary',name='工作台工具')


def open_guide(page):
    button(wb(page),"AI 向导").click()
    panel=guide_panel(page)
    expect(panel).to_be_visible(timeout=18000)
    expect(panel.get_by_role('heading',name='AI 向导',exact=True)).to_be_visible()
    return panel


def close_guide(page,panel=None):
    if panel is None:panel=guide_panel(page)
    button(panel,'收起向导').click()
    expect(panel).not_to_be_visible()
    expect(wb(page)).to_be_visible()


def settings_panel(page,panel):
    target=panel.get_by_test_id('v2r-guide-settings')
    if not target.is_visible():button(panel,'配置 AI').click()
    expect(target).to_be_visible(timeout=15000)
    return target


def save_mode(page,panel,url,path,mode,*,endpoint=None,model=None,key=None):
    config=settings_panel(page,panel)
    label={'skip':'跳过 / 仅离线','local':'本地兼容服务','online':'在线 API'}[mode]
    button(config,label).click()
    if mode!='skip':
        config.get_by_label('模型名称',exact=True).fill(model or MODEL)
        config.get_by_label('服务地址',exact=True).fill(endpoint)
        if key is not None:config.get_by_label('API 密钥',exact=True).fill(key)
    with page.expect_response(response_is('PUT','/api/v2/guide/settings')) as saved:
        button(config,'保存配置').click()
    row=ok(saved.value)
    assert row['mode']==mode
    actual=guide_api(page,url,path,'settings')
    assert actual['mode']==mode and ((not model) or actual['model']==model)
    return config,actual


def check_guidance_baseline(page,evidence,url,path):
    panel=open_guide(page)
    settings=settings_panel(page,panel)
    actual=guide_api(page,url,path,'settings')
    assert actual['mode']=='skip' and not actual.get('configured')
    # Draft saved and restored without ever contacting a model while offline.
    page.get_by_role('textbox',name='消息',exact=True).fill(DRAFT)
    expect(page.get_by_role('textbox',name='消息',exact=True)).to_have_value(DRAFT)
    page.wait_for_timeout(850)
    close_guide(page,panel)
    panel=open_guide(page)
    expect(panel.get_by_role('textbox',name='消息',exact=True)).to_have_value(DRAFT)
    evidence.shot(page,'offline-guide-draft-retained')
    close_guide(page,panel)
    proof_no_gpu(page)
    evidence.mark('offline_skip_manual_draft_unsubmitted',mode=actual['mode'])


def check_growth(page,evidence,*,expected_knowledge,expected_pending,expected_unlocked,tag):
    panel=page.locator(GROWTH)
    expect(panel).to_have_attribute('data-status','ready',timeout=18000)
    expect(panel.locator('.v2rw-growth-total strong')).to_have_text(str(expected_knowledge))
    expect(panel.locator('[data-growth-stage=pending] strong')).to_have_text(str(expected_pending))
    expect(panel.locator('[data-growth-stage=construction] strong')).to_have_text(str(expected_unlocked))
    expect(panel.locator('[data-growth-stage=complete] strong')).to_contain_text('尚未记录')
    evidence.mark('actual_building_counts_not_mature_growth',tag=tag,uniqueKnowledge=expected_knowledge,pending=expected_pending,construction=expected_unlocked,complete='not recorded')
    return panel


def macro_node(page,body):
    # Management star derives owner galaxy ID but is not another persisted body.
    role='galaxy' if body['kind']=='星系' else 'moon' if body.get('celestial')=='卫星' else 'planet'
    return page.locator(MACRO).locator(f'[data-macro-body-id="{body["id"]}"][data-role="{role}"]')


def macro_and_learning(page,evidence,url,path,g,p,p2,n1):
    macro=page.locator(MACRO)
    expect(macro).to_be_visible(timeout=18000)
    expect(macro.locator('[data-role=core]')).to_have_count(1)
    galaxy=macro_node(page,g)
    expect(galaxy).to_be_visible()
    base=galaxy.get_attribute('transform')
    assert base and g['id'] in galaxy.get_attribute('data-macro-body-id')
    assert not macro.locator('[data-role=planet]').count()
    evidence.shot(page,'personal-home-actual-data-desktop')
    proof_no_gpu(page)
    # Real accessible focus and Enter with an SVG node.
    galaxy.focus();galaxy.press('Enter')
    expect(wb(page)).to_have_attribute('data-scope-id',g['id'])
    expect(page.locator(MACRO)).to_have_attribute('data-scope-id',g['id'])
    expect(page.locator(MACRO).locator('[data-role=management-star]')).to_have_count(1)
    transforms={body['id']:macro_node(page,body).get_attribute('transform') for body in (p,p2)}
    assert len(set(transforms.values()))==2 and all(transforms.values()),transforms
    formal=next(l for l in active_links(page,url) if l['kind']=='依赖' and l['node']==n1['id'])
    route=page.locator(MACRO).locator(f'[data-route-id="{formal["id"]}"]')
    expect(route).to_have_attribute('data-edge-count','1',timeout=16000)
    assert p['name'] in route.locator('title').text_content() and p2['name'] in route.locator('title').text_content()
    assert route.locator('path[marker-end]').count()==1
    evidence.shot(page,'light-macro-galaxy-real-planet-ids')
    proof_no_gpu(page)
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    expect(macro_node(page,g)).to_have_attribute('transform',base)
    select(page,g)
    for body in (p,p2):expect(macro_node(page,body)).to_have_attribute('transform',transforms[body['id']])
    # Search from scoped galaxy directly finds original note and returns to scope.
    query=wb(page).get_by_role('searchbox',name='搜索知识、星系或天体')
    query.fill('局部性测试')
    match=wb(page).locator(f'[data-note-id="{n1["id"]}"]')
    expect(match).to_be_visible(timeout=12000);match.focus();match.press('Enter')
    reader=page.locator('[data-v2r-reader]')
    expect(reader).to_have_attribute('data-entity-id',n1['id'])
    expect(reader).to_contain_text(PRIVATE_MARK)
    evidence.shot(page,'global-search-direct-original-read')
    proof_no_gpu(page)
    close_workbench_reader(page)
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    today=page.locator(TODAY)
    expect(today).to_be_visible(timeout=12000)
    expect(today.locator('[data-due-reviews]')).to_be_visible(timeout=12000)
    expect(today).to_contain_text('C1 合成今日任务',timeout=18000)
    button(today,'今日安排').click()
    panel=guide_panel(page);expect(panel).to_contain_text('C1 合成今日任务',timeout=18000)
    evidence.shot(page,'today-actual-saved-planner-task')
    button(page.get_by_role('dialog'),'返回宇宙').click();expect(panel).not_to_be_visible();proof_no_gpu(page)
    button(today,'今日复习').click()
    expect(page.locator('[data-v2r-reviews]')).to_be_visible(timeout=16000)
    proof_no_gpu(page);evidence.shot(page,'today-review-no-renderer')
    button(page.locator('[data-v2r-reviews]'),'返回知识工作台').click()
    proof_no_gpu(page)
    evidence.mark('macro_is_2d_with_actual_stable_id_and_direct_read_review',galaxy=g['id'],galaxyPosition=base,planetPositions=transforms,graphics=graphics(page),geometry=no_overflow(page,wb(page)))


def check_model_gui(page,evidence,url,path,stub,secret):
    panel=open_guide(page)
    draft=panel.get_by_role('textbox',name='消息',exact=True)
    expect(draft).to_have_value(DRAFT,timeout=12000)
    config,saved=save_mode(page,panel,url,path,'online',endpoint='https://c1-test.invalid/v1',model=ONLINE_MODEL,key=secret)
    assert saved['configured'] and secret not in json.dumps(saved)
    assert not stub['calls']
    expect(button(config,'测试连接')).to_be_disabled()
    expect(button(config,'测试工具调用')).to_be_disabled()
    assert secret not in page.content()
    denied=page.request.post(url+'/api/v2/guide/test',headers=session_headers(page,url),data={'path':wire_path(page,url,path),'kind':'connection'})
    assert denied.status==403 and not stub['calls']
    evidence.shot(page,'online-api-masked-config-not-tested')
    config,offline=save_mode(page,panel,url,path,'skip')
    assert offline['mode']=='skip' and not offline['configured'] and not stub['calls']
    expect(draft).to_have_value(DRAFT)
    # Only save online configuration. The unresolvable reserved host is never called.
    # Probe and dialogue below use actual isolated loopback local service.
    config,saved=save_mode(page,panel,url,path,'local',endpoint=stub['endpoint'],model=MODEL)
    assert saved['model']==MODEL and saved['mode']=='local' and not stub['calls']
    expect(draft).to_have_value(DRAFT)
    # A real explicit saved conversation preference and memory selection are
    # negative controls for the neutral connection probe. Probes must ignore
    # all of these, even though the draft and personal notes exist.
    panel.get_by_text(re.compile('^上下文 ·')).click()
    panel.get_by_text('个性化',exact=True).click()
    panel.locator('label').filter(has_text=re.compile('^回复语言')).locator('select').select_option('中文')
    panel.locator('label').filter(has_text=re.compile('^回复风格')).locator('select').select_option('详细')
    button(panel,'记住这条消息').click()
    panel.get_by_label('本次使用',exact=True).check()
    evidence.shot(page,'guide-personality-and-explicit-memory-probe-negative')
    # Actual API response may encode failure as 200 status state or non2xx.
    with page.expect_response(response_is('POST','/api/v2/guide/test')) as failed:
        button(config,'测试连接').click()
    response=failed.value
    state1=guide_api(page,url,path,'settings')
    assert state1['connection']=='failed' and len(stub['calls'])==1,(response.status,state1,stub['calls'])
    evidence.shot(page,'local-connection-failed-with-retry')
    stub['behavior']='normal'
    with page.expect_response(response_is('POST','/api/v2/guide/test')) as retry:
        button(config,'测试连接').click()
    assert guide_api(page,url,path,'settings')['connection']=='ok'
    assert len(stub['calls'])==2 and all(q['connectionPromptOnly'] for q in stub['calls'])
    assert not any(q['privateMarkerInPayload'] or q['credentialInPayload'] or q['draftInPayload'] for q in stub['calls'])
    # Connectivity must not silently imply ability to act.
    assert guide_api(page,url,path,'settings')['nativeTools']!='supported'
    stub['behavior']='probe-text'
    with page.expect_response(response_is('POST','/api/v2/guide/test')) as unsupported:
        button(config,'测试工具调用').click()
    assert guide_api(page,url,path,'settings')['nativeTools']=='unsupported'
    stub['behavior']='normal'
    with page.expect_response(response_is('POST','/api/v2/guide/test')) as supported:
        button(config,'测试工具调用').click()
    assert guide_api(page,url,path,'settings')['nativeTools']=='supported'
    assert len(stub['calls'])==4 and all(q['nativeProbeOnly'] and q['toolNames']==[TOOL_PROBE] for q in stub['calls'][2:4])
    assert not any(q['privateMarkerInPayload'] or q['credentialInPayload'] or q['draftInPayload'] for q in stub['calls'])
    expect(draft).to_have_value(DRAFT)
    evidence.shot(page,'local-connection-and-native-tools-distinct-pass')
    evidence.mark('actual_gui_modes_failure_retry_native_tools_probe',providerCalls=stub['calls'][:],onlineConfigSavedNotCalled=True,rawNoteOrCredentialSent=False)
    # Return to the conversation without losing the draft.
    close_guide(page,panel);panel=open_guide(page)
    expect(panel.get_by_role('textbox',name='消息',exact=True)).to_have_value(DRAFT)
    return panel


def chat_no_note(page,evidence,url,path,panel,stub):
    before=local_notes(page,url); links=active_links(page,url);bodies=state(page,url)[1]
    panel.get_by_role('textbox',name='消息',exact=True).fill(PROMPT)
    n=len(stub['calls'])
    with page.expect_response(response_is('POST','/api/v2/guide/chat')) as sent:
        button(panel,'发送').click()
    ok(sent.value)
    expect(panel).to_contain_text(ANSWER,timeout=18000)
    assert len(stub['calls'])==n+1 and stub['calls'][-1]['normalPrompt'] and stub['calls'][-1]['replyPreferenceInPayload']
    assert local_notes(page,url)==before and active_links(page,url)==links and state(page,url)[1]==bodies
    assert not any(q['privateMarkerInPayload'] or q['credentialInPayload'] for q in stub['calls'])
    evidence.mark('ordinary_guide_dialogue_no_automatic_note_or_graph',noteCount=len(before),providerCall=stub['calls'][-1])
    evidence.shot(page,'ordinary-guide-dialogue-no-automatic-ai-note')
    stub['behavior']='plain-json';n=len(stub['calls'])
    panel.get_by_role('textbox',name='消息',exact=True).fill('C1 普通文字协议负控。')
    with page.expect_response(response_is('POST','/api/v2/guide/chat')) as plain:
        button(panel,'发送').click()
    outcome=ok(plain.value)
    assert 'create_planet' in outcome['reply'] and not outcome.get('toolReceipt') and len(stub['calls'])==n+1 and not stub['calls'][-1]['toolNames']
    expect(panel).to_contain_text('C1 未授权假星球')
    assert local_notes(page,url)==before and active_links(page,url)==links and state(page,url)[1]==bodies
    evidence.mark('plain_json_chat_text_not_business_action',toolReceipt=False,domainWrites=0)
    stub['behavior']='normal'


def reopen_workspace(page,evidence,url,path):
    # Real managed workspace chooser. Opening a known fixture is not a fake
    # session or path rewrite and does not touch any real user volume.
    if wb(page).is_visible():
        if not button(wb(page),'关闭工作区').is_visible():wb(page).get_by_text('更多',exact=True).click()
        button(wb(page),'关闭工作区').click()
    with page.expect_response(response_is('POST','/api/workspace/browse')):
        button(page,'打开工作区').click()
    option=page.locator('button[title]').filter(has_text=re.compile(r'.+'))
    expect(option.first).to_be_visible(timeout=15000)
    actual=option.evaluate_all('nodes=>nodes.map(e=>({title:e.title,text:e.innerText}))')
    matches=[r for r in actual if r['title'] and Path(r['title']).resolve()==path.resolve()]
    assert len(matches)==1,('missing saved path in managed chooser',len(matches))
    with page.expect_navigation(wait_until='domcontentloaded',timeout=30000):
        page.get_by_test_id('v2r-entry').locator('button[title='+json.dumps(matches[0]['title'])+']').click()
    proof_no_gpu(page)
    expect(wb(page)).to_be_visible(timeout=16000)
    assert Path(state(page,url)[0]['path']).resolve()==path.resolve()
    evidence.mark('real_workspace_picker_open',matchingWorkspace=True)


def manage(page):
    # New user-facing settings header groups management controls.
    item=button(wb(page),'管理')
    if not item.is_visible():item=button(wb(page),'设置')
    item.click()
    panel=guide_panel(page)
    expect(panel).to_be_visible(timeout=18000)
    return panel


def close_manage(page,panel):
    button(panel,'返回工作台').click();expect(panel).not_to_be_visible()


def display_preference(page,evidence,enabled,expected=None):
    panel=manage(page)
    label=panel.get_by_role('button',name='显示偏好 / Display',exact=True)
    expect(label).to_be_visible(timeout=18000)
    label.click()
    dialog=page.get_by_role('dialog',name='显示偏好 / Display')
    expect(dialog).to_be_visible()
    motion=dialog.get_by_label(re.compile('减少动态'))
    transparency=dialog.get_by_label(re.compile('降低透明度'))
    expect(motion).to_be_visible();expect(transparency).to_be_visible()
    if expected is not None:
        assert [motion.is_checked(),transparency.is_checked()]==[expected,expected]
    if enabled is not None:
        motion.set_checked(enabled);transparency.set_checked(enabled)
        assert [motion.is_checked(),transparency.is_checked()]==[enabled,enabled]
    evidence.shot(page,'display-preferences-'+('set' if enabled is not None else 'observed')+'-'+str(enabled if enabled is not None else expected))
    button(dialog,'关闭显示偏好').click();close_manage(page,panel)
    proof_no_gpu(page)


def create_backup(page,evidence,url,path,archive_path,secret):
    panel=manage(page)
    backup=panel.get_by_text('备份与迁移',exact=True)
    backup.click()
    # Explicit browser download branch used when native save picker is absent.
    # The product's own Blob/download mechanism executes; archive bytes genuine.
    before=workspace_digest(path)
    with page.expect_download(timeout=30000) as download:
        button(panel,'导出工作区备份').click()
    download.value.save_as(archive_path)
    assert archive_path.is_file() and archive_path.stat().st_size>100
    with zipfile.ZipFile(archive_path) as archive:
        names=archive.namelist()
        assert 'universe.json' in names and 'database/cognisphere.db' in names and 'manifest.json' in names
        for name in names:
            raw=archive.read(name)
            assert secret.encode() not in raw,'export copied credential'
            assert not re.search(r'provider|profile|settings|\.dpapi',name,re.I),name
    assert workspace_digest(path)==before
    evidence.mark('actual_browser_data_only_backup',sha256=sha256(archive_path.read_bytes()).hexdigest(),entries=names,credentialPresent=False)
    evidence.shot(page,'actual-export-data-only')
    return panel


def restore_copy(page,evidence,url,path,volume,archive_path,core,planets,stub,secret):
    before=workspace_digest(path);count=len(stub['calls'])
    old_session=ok(page.request.get(url+'/api/session'));old_id=old_session['workspaceId'];old_instance=old_session.get('profileInstanceId')
    panel=create_backup(page,evidence,url,path,archive_path,secret)
    page.get_by_label('备份文件').set_input_files(archive_path)
    with page.expect_navigation(wait_until='domcontentloaded',timeout=30000):
        with page.expect_response(response_is('POST','/api/v1/restore'),timeout=30000) as restored:
            button(panel,'恢复并打开新工作区').click()
    assert restored.value.ok,restored.value.status
    expect(wb(page)).to_be_visible(timeout=20000)
    page.wait_for_function("async(old)=>{const r=await fetch('/api/session');return r.ok&&(await r.json()).workspace?.path!==old}",arg=str(path))
    # Reached by real restore/reload. Independent data copy retains stable IDs.
    copy_path=Path(state(page,url)[0]['path']).resolve()
    assert copy_path!=path.resolve() and copy_path.is_relative_to(volume.resolve())
    fresh_session=ok(page.request.get(url+'/api/session'))
    assert fresh_session['workspaceId']==old_id and fresh_session.get('profileInstanceId') and fresh_session.get('profileInstanceId')!=old_instance
    proof_no_gpu(page)
    restored_settings=guide_api(page,url,copy_path,'settings')
    assert restored_settings['mode']=='skip' and not restored_settings['configured']
    assert not restored_settings.get('model') and not restored_settings.get('localModel') and not restored_settings.get('onlineModel')
    assert restored_settings['connection']==restored_settings['nativeTools']=='untested'
    assert exact_core_data(page,url,copy_path,planets)==core
    assert len(stub['calls'])==count and workspace_digest(path)==before
    display_preference(page,evidence,enabled=None,expected=False)
    # No call allowed from restored data before explicit settings/authorization.
    panel=open_guide(page);config=settings_panel(page,panel)
    expect(button(config,'跳过 / 仅离线')).to_have_attribute('aria-pressed','true')
    evidence.shot(page,'independent-copy-restored-offline-config')
    close_guide(page,panel)
    # Newly captured synthetic note changes only independent copy, not source.
    n=capture_note(page,'C1 restored copy only','C1 isolated copy marker',None)
    assert n['id'] in local_notes(page,url) and workspace_digest(path)==before
    evidence.mark('independent_same_host_restore_no_settings_inheritance',stableIds=True,newProfileInstance=True,copyChangedOnly=True,providerCalls=len(stub['calls'])-count,settings=restored_settings)
    return copy_path


# 3D sidebar shares the same native selects and arbitrary long knowledge
# titles as the guide. Audit actual container and select bounding boxes at
# both desktop and mobile width; root must contain all interactive controls.
SIDEBAR_JS="""(root)=>{const detail=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return {tag:e.tagName,cls:e.getAttribute('class')||'',label:e.getAttribute('aria-label')||'',left:r.left,right:r.right,width:r.width,clientWidth:e.clientWidth,scrollWidth:e.scrollWidth,scrollLeft:e.scrollLeft,minWidth:s.minWidth,maxWidth:s.maxWidth,display:s.display,gridTemplateColumns:s.gridTemplateColumns}};const rootBox=detail(root);return {root:rootBox,selects:[...root.querySelectorAll('select')].map(e=>({...detail(e),parent:detail(e.parentElement)})),controls:[...root.querySelectorAll('button,input,select,textarea,[role=button]')].map(detail).filter(e=>e.width>0),offenders:[...root.querySelectorAll('button,input,select,textarea,[role=button]')].map(detail).filter(e=>e.width>0&&(e.left<rootBox.left-1||e.right>rootBox.right+1))}}"""


def check_3d_sidebar_bounds(page,evidence,side,label,*,long_destination=False):
    expect(side).to_be_visible()
    data=side.evaluate(SIDEBAR_JS);root=data['root']
    evidence.mark('actual_3d_sidebar_horizontal_bounds',label=label,viewport=page.viewport_size,measurements=data)
    assert root['scrollWidth']<=root['clientWidth']+1 and abs(root['scrollLeft'])<=1,('actual 3D sidebar horizontal overflow',label,root)
    assert not data['offenders'],('actual 3D controls outside sidebar',label,data['offenders'])
    for item in data['selects']:
        if item['width']<=0:continue
        assert item['parent']['left']>=root['left']-1 and item['parent']['right']<=root['right']+1,('actual select label outside sidebar',label,item)
        assert item['parent']['scrollWidth']<=item['parent']['clientWidth']+1,('actual select grid track overflow',label,item)
    if long_destination:
        dest=side.get_by_label('自由目的地',exact=True);expect(dest).to_be_visible()
        choices=dest.locator('option').evaluate_all('els=>els.map(e=>({text:e.text,value:e.value}))')
        [long]=[v for v in choices if AI_REPLY in v['text']]
        dest.scroll_into_view_if_needed();dest.select_option(value=long['value'])
        assert dest.input_value()==long['value']
        chosen=side.evaluate(SIDEBAR_JS);box=chosen['root']
        assert box['scrollWidth']<=box['clientWidth']+1 and abs(box['scrollLeft'])<=1 and not chosen['offenders'],('actual long option selection overflows',label,chosen)
        evidence.mark('actual_3d_long_destination_retains_identity_without_overflow',label=label,option=long,geometry=chosen)
        evidence.shot(page,label+'-actual-selected-long-destination')
        dest.select_option(value='')
    else:evidence.shot(page,label+'-actual-sidebar-bounds')

def viewport_stability(page,evidence,url,path,g,p,p2):
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    select(page,g)
    before=workspace_digest(path)
    button(wb(page),'查看三维场景').click()
    draw(page,g['id'],[p['id']]);scope=scene(page)
    viewport=scope.get_by_test_id('v2r-orbit-viewport');side=scope.get_by_test_id('v2r-orbit-side')
    expect(viewport).to_be_visible();expect(side).to_be_visible()
    check_3d_sidebar_bounds(page,evidence,side,'desktop-orbit')
    # Real mobile-style constrained viewport: independent side scroll with the
    # camera stationary. Resize is normal browser/user window behavior.
    page.set_viewport_size(MOBILE)
    expect(viewport).to_be_visible(timeout=12000)
    page.wait_for_timeout(400)
    check_3d_sidebar_bounds(page,evidence,side,'mobile-orbit')
    # Expand genuine management detail to guarantee a meaningful real side
    # scroll even when this small fixture contains only two planets.
    scope.locator('[data-role=management-star]').click()
    expect(scope.get_by_test_id('v2r-management-details')).to_be_visible()
    side.focus();side.press('Home');page.wait_for_timeout(250)
    rect=viewport.bounding_box();cam=camera_pose(page);srect=side.bounding_box()
    assert rect and srect
    before_side=side.evaluate('e=>({top:e.scrollTop,scrollHeight:e.scrollHeight,clientHeight:e.clientHeight})')
    page.mouse.move(srect['x']+srect['width']/2,srect['y']+min(srect['height']/2,90));page.mouse.wheel(0,700)
    page.wait_for_timeout(400)
    after_side=side.evaluate('e=>({top:e.scrollTop,scrollHeight:e.scrollHeight,clientHeight:e.clientHeight})')
    if after_side['top']==before_side['top']:
        side.focus();side.press('PageDown');page.wait_for_timeout(250)
        after_side=side.evaluate('e=>({top:e.scrollTop,scrollHeight:e.scrollHeight,clientHeight:e.clientHeight})')
    assert after_side['top']>before_side['top'],('sidebar must independently scroll',before_side,after_side)
    after_rect=viewport.bounding_box();after_cam=camera_pose(page)
    assert max(abs(rect[k]-after_rect[k]) for k in rect)<=2,(rect,after_rect)
    assert cam==after_cam,(cam,after_cam)
    evidence.mark('fixed_actual_orbit_viewport_independent_side_scroll',sideBefore=before_side,sideAfter=after_side,viewportBefore=rect,viewportAfter=after_rect,cameraUnchanged=True,geometry=no_overflow(page,scope))
    evidence.shot(page,'fixed-3d-mobile-sidebar-scroll')
    # Actual scene selection from the new shell and focused 3D regression.
    scope.locator(f'[data-body-id="{p["id"]}"]').click()
    draw(page,p['id'],[p['id']])
    page.set_viewport_size(SIZE);page.wait_for_timeout(350)
    button(scope,'自由飞行').click()
    initial=ready(page,p['id'])
    assert initial['altitude']>=44000
    canvas=page.locator(FLIGHT_CANVAS);canvas.focus()
    with keys(page,'q'):
        down=wait_pose(page,lambda q:q['altitude']<initial['altitude']-500,10,name='C1 actual manual flight descent regression')
    assert down['worldGenerationId']==initial['worldGenerationId']
    plot=next(x for x in surface(page,url,path,p)['plots'] if x['name']==TITLE);other=next(x for x in surface(page,url,path,p2)['plots'] if x['name']==TITLE2)
    edge=next(l for l in active_links(page,url) if l['kind']=='依赖' and l['node']==plot['noteId'] and l['target']==other['noteId'])
    locate_plot(page,plot);actual_mesh_pick(page,evidence,plot,'c1-actual-mesh',True)
    flight_side=page.get_by_test_id('v2r-flight-side')
    expect(flight_side).to_be_visible()
    check_3d_sidebar_bounds(page,evidence,flight_side,'desktop-flight',long_destination=True)
    page.set_viewport_size(MOBILE);page.wait_for_timeout(400)
    check_3d_sidebar_bounds(page,evidence,flight_side,'mobile-flight',long_destination=True)
    page.set_viewport_size(SIZE);page.wait_for_timeout(400)
    rect2=canvas.bounding_box();pose2=read_pose(page);srect2=flight_side.bounding_box()
    assert rect2 and srect2
    sb=flight_side.evaluate('e=>e.scrollTop')
    page.mouse.move(srect2['x']+srect2['width']/2,srect2['y']+80);page.mouse.wheel(0,800)
    page.wait_for_timeout(250)
    sa=flight_side.evaluate('e=>e.scrollTop')
    if sa==sb:
        flight_side.focus();flight_side.press('PageDown');page.wait_for_timeout(250)
        sa=flight_side.evaluate('e=>e.scrollTop')
    if sa==sb:
        flight_side.focus();flight_side.press('Home');page.wait_for_timeout(250)
        sa=flight_side.evaluate('e=>e.scrollTop')
    assert sb!=sa and canvas.bounding_box()==rect2 and read_pose(page)['position']==pose2['position'],(sb,sa)
    evidence.mark('fixed_real_flight_viewport_independent_side_scroll',sideBefore=sb,sideAfter=sa,world=pose2['worldGenerationId'],cameraFixed=True,viewport=rect2)
    evidence.shot(page,'fixed-3d-flight-sidebar-scroll')
    focus_read(page,evidence,plot,PRIVATE_MARK)
    # C1 changed the scrolling shell, so specifically re-run real B4 cross-
    # world formal route and verify the actual independent sidebar scroll.
    trigger=button(page.locator(NAV),'沿正式关系前往 · '+other['name'])
    trigger.scroll_into_view_if_needed()
    page.wait_for_timeout(100)
    source=snapshot_flight(page)
    route_transition(page,evidence,trigger,'relation',plot,other,edge['id'],'c1-formal-regression',origin_snapshot=source)
    clicks=page.evaluate('window.__b4RouteQA.clicks')
    click=next(r for r in reversed(clicks) if r.get('kind')=='relation' and r.get('targetPlot')==other['id'] and r.get('trusted'))
    assert click.get('sidebarScroll') is not None
    back_world(page,evidence,source,'c1-formal-regression-back')
    restored=page.get_by_test_id('v2r-flight-side').evaluate('e=>e.scrollTop')
    assert abs(restored-click['sidebarScroll'])<=2,(click['sidebarScroll'],restored)
    evidence.mark('C1_B4_native_cross_world_sidebar_snapshot_restored',actualTrustedSidebarScroll=click['sidebarScroll'],restoredSidebarScroll=restored,formalEdge=edge['id'])
    button(page.locator(FLIGHT),'返回轨道视角').click()
    expect(scope).to_be_visible(timeout=25000)
    button(scope,'返回工作台').click();expect(scene(page)).to_have_count(0)
    expect(wb(page)).to_have_attribute('data-scope-id',g['id'])
    assert graphics(page)['canvases']==0
    draws=graphics(page)['draws'];page.wait_for_timeout(300)
    assert graphics(page)['draws']==draws and workspace_digest(path)==before
    evidence.shot(page,'return-from-real-3d-lightweight-stable')
    page.set_viewport_size(SIZE)


def reduced_motion_real_route(page,evidence,url,path,g,p,p2):
    # Actual reduced-motion preference from visible settings, not a fake
    # animation progress setter. One native completed frame, actual target,
    # then real navigation return without changing the official edge.
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    expect(page.locator('html')).to_have_attribute('data-cg-reduced-motion','true')
    baseline=workspace_digest(path)
    select(page,g);button(wb(page),'查看三维场景').click();draw(page,g['id'],[p['id']])
    scene(page).locator(f'[data-body-id="{p["id"]}"]').click();draw(page,p['id'],[p['id']])
    button(scene(page),'自由飞行').click();ready(page,p['id'])
    source=next(x for x in surface(page,url,path,p)['plots'] if x['name']==TITLE)
    target=next(x for x in surface(page,url,path,p2)['plots'] if x['name']==TITLE2)
    edge=next(x for x in active_links(page,url) if x['kind']=='依赖' and x['node']==source['noteId'] and x['target']==target['noteId'])
    locate_plot(page,source)
    start=page.evaluate('window.__b4RouteQA.frames.length')
    button(page.locator(NAV),'沿正式关系前往 · '+target['name']).click()
    transfer=page.get_by_test_id('v2r-space-transfer')
    expect(transfer).to_have_attribute('data-route-state','ready',timeout=25000)
    expect(transfer).to_have_attribute('data-target-planet',p2['id'])
    rows=page.evaluate('n=>window.__b4RouteQA.frames.slice(n)',start)
    assert rows and all(r['progress']>=.999 for r in rows) and any(edge['id'] in r['drawn']['relations'] for r in rows),rows[:3]
    evidence.shot(page,'reduced-motion-native-route-complete-no-auto-camera-animation')
    button(transfer,'抵达目标星球').click();draw(page,p2['id'],[p2['id']])
    button(scene(page),'返回上一处').click();ready(page,p['id'])
    button(page.locator(FLIGHT),'返回轨道视角').click();expect(scene(page)).to_be_visible(timeout=20000)
    button(scene(page),'返回工作台').click();expect(wb(page)).to_be_visible()
    assert workspace_digest(path)==baseline
    evidence.mark('actual_reduced_motion_route_native_immediate_completion',samples=len(rows),formalEdge=edge['id'],realTarget=p2['id'],noDataWrites=True)


def mobile_home(browser,evidence,url):
    c,page=evidence.page(browser,url,mode='reduce',disabled=True)
    try:
        page.set_viewport_size(MOBILE);page.goto(url,wait_until='domcontentloaded');proof_no_gpu(page)
        expect(page.locator(MACRO)).to_be_visible(timeout=12000)
        expect(page.locator(GROWTH)).to_have_attribute('data-status','ready',timeout=12000)
        geometry=no_overflow(page,wb(page));evidence.shot(page,'personal-home-mobile-390x844')
        page.locator(GROWTH).scroll_into_view_if_needed()
        evidence.shot(page,'personal-home-mobile-growth-cards')
        first_controls=page.evaluate("()=>Array.from(document.querySelectorAll('button,[role=tab]')).filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&r.top>=0&&r.bottom<=innerHeight}).map(e=>({name:(e.getAttribute('aria-label')||e.innerText).trim().slice(0,80),width:e.getBoundingClientRect().width,height:e.getBoundingClientRect().height}))")
        evidence.mark('mobile_current_view_control_geometry',visibleControls=first_controls)
        panel=open_guide(page);settings_panel(page,panel)
        evidence.shot(page,'mobile-standalone-guide-settings')
        offenders=panel.evaluate("root=>{const b=root.getBoundingClientRect();return [...root.querySelectorAll('*')].map(e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return {tag:e.tagName,cls:typeof e.className==='string'?e.className:e.getAttribute('class'),left:Math.round(r.left),right:Math.round(r.right),width:Math.round(r.width),scrollWidth:e.scrollWidth,clientWidth:e.clientWidth,minWidth:c.minWidth,display:c.display,overflowX:c.overflowX}}).filter(x=>x.width>0&&(x.right>b.right+1||x.left<b.left-1||x.scrollWidth>x.clientWidth+2)).sort((a,b)=>Math.max(b.right-b.clientWidth,b.scrollWidth-b.clientWidth)-Math.max(a.right-a.clientWidth,a.scrollWidth-a.clientWidth)).slice(0,25)}")
        evidence.mark('mobile_guide_actual_overflow_diagnostics',offenders=offenders)
        geometry_guide=no_overflow(page,panel)
        config=panel.get_by_test_id('v2r-guide-settings')
        control_rects={}
        for text in ('跳过 / 仅离线','本地兼容服务','在线 API','测试连接','测试工具调用'):
            control=button(config,text);expect(control).to_be_visible();box=control.bounding_box()
            assert box and box['x']>=0 and box['x']+box['width']<=MOBILE['width']+1,(text,box)
            control_rects[text]=box
        # Native long knowledge option must remain available rather than being
        # hidden or clipped out of the actual select's choice inventory.
        found=[]
        for select_box in panel.locator('select').all():
            if not select_box.is_visible():continue
            matching=select_box.locator('option').evaluate_all('nodes=>nodes.map(e=>({text:e.textContent,value:e.value}))')
            for choice in matching:
                if AI_REPLY in (choice['text'] or ''):
                    box=select_box.bounding_box();assert box and box['x']>=0 and box['x']+box['width']<=MOBILE['width']+1
                    select_box.select_option(value=choice['value']);assert select_box.input_value()==choice['value']
                    found.append({'value':choice['value'],'text':choice['text'],'rect':box})
                    evidence.shot(page,'mobile-native-long-knowledge-option-bounded')
                    break
        assert found,'actual long AI knowledge option missing from guide select'
        assert no_overflow(page,panel)['scope']['scrollWidth']<=geometry_guide['scope']['clientWidth']+1
        evidence.mark('mobile_actual_guide_controls_and_long_native_option',controlRects=control_rects,longOptions=found)
        close_guide(page,panel)
        proof_no_gpu(page)
        evidence.mark('mobile_real_controls_no_horizontal_overflow_no_3d',home=geometry,guide=geometry_guide,graphics=graphics(page))
        button(wb(page),'查看三维宇宙').click()
        expect(scene(page)).to_have_attribute('data-renderer','unavailable',timeout=20000)
        expect(scene(page).get_by_role('alert')).to_contain_text('无法显示')
        assert graphics(page)['draws']==0 and not any(q['success'] for q in graphics(page)['contexts'])
        button(scene(page),'返回工作台').click();expect(scene(page)).to_have_count(0);expect(wb(page)).to_be_visible()
        evidence.shot(page,'mobile-explicit-webgl-failure-safe-return')
    finally:c.close()


def explicit_note_suggestion(page,evidence,url,path,panel,stub):
    # Deliberate explicit AI request and separate confirmation. Personal note
    # bytes, formal graph, proof records and contribution remain unchanged.
    previous=local_notes(page,url);links=active_links(page,url);bodies=state(page,url)[1]
    before=table_snapshots(path);n=len(stub['calls'])
    panel.get_by_role('textbox',name='消息',exact=True).fill(AI_PROMPT)
    with page.expect_response(response_is('POST','/api/v2/guide/chat')) as sent:
        button(panel,'发送').click()
    reply=ok(sent.value);expect(panel).to_contain_text(AI_REPLY,timeout=18000)
    assert reply.get('replyOrigin',{}).get('replyId') and reply['replyOrigin'].get('receipt')
    assert len(stub['calls'])==n+1 and stub['calls'][-1]['explicitAIPrompt']
    assert local_notes(page,url)==previous
    # Exact latest assistant response only, never the ordinary earlier reply.
    save=button(panel,'保存为 AI 笔记（待整理）').last
    save.click()
    assert local_notes(page,url)==previous and active_links(page,url)==links
    panel.get_by_label('候选主题（可选）',exact=True).fill(AI_TOPIC)
    with page.expect_response(response_is('POST','/api/v2/guide/ai-note')) as saved:
        button(panel,'确认保存 AI 笔记').click()
    added=ok(saved.value);notes=local_notes(page,url)
    assert set(notes)-set(previous)=={added['id']}
    metadata=added['metadata']
    assert all(notes[k]==v for k,v in previous.items()) and 'AI 笔记' in added['source']
    assert metadata['kind']=='ai' and metadata['origin']=='guide-reply' and metadata['replyId']==reply['replyOrigin']['replyId']
    assert metadata['replyDigest']==sha256(AI_REPLY.encode()).hexdigest() and metadata['promptDigest']==sha256(AI_PROMPT.encode()).hexdigest()
    assert metadata['candidateTopic']==AI_TOPIC and metadata['model']==MODEL and metadata['mode']=='local'
    assert added['expected_version']==notes[added['id']]['expected_version']
    assert AI_REPLY in added['body'] and all(l['node']!=added['id'] for l in active_links(page,url))
    assert active_links(page,url)==links and state(page,url)[1]==bodies
    after=table_snapshots(path)
    # Note save and draft history may write, but not learning evidence, rewards,
    # official bodies, placements, links or actual verification tables.
    protected={'sky','knowledge_links','surface_knowledge_layout','surface_knowledge_history','cognitive_tasks','verification','contributions','weekly_reports'}
    assert all(before.get(k)==after.get(k) for k in protected)
    evidence.mark('explicit_independent_ai_note_only_after_confirmation',noteId=added['id'],source=added['source'],metadata=metadata,previousPersonalUntouched=True,formalGraphUntouched=True)
    evidence.shot(page,'explicit-ai-note-confirmed-unplaced')
    # Actual user saves suggestion from a response, snoozes and ignores it.
    with page.expect_response(response_is('POST','/api/v2/guide/suggestions')) as suggestion:
        button(panel,'保存为建议').last.click()
    saved_state=ok(suggestion.value)
    [item]=[r for r in saved_state['suggestions'] if AI_REPLY in r['text']]
    close_guide(page,panel)
    wb(page).get_by_role('tab',name='认知核心',exact=True).click()
    button(wb(page),'查看建议').click()
    panel=guide_panel(page)
    suggestions=panel.get_by_test_id('v2r-guide-suggestions')
    expect(suggestions).to_be_visible(timeout=18000)
    # Scope status action to the visible real row.
    row=suggestions.locator(f'[data-suggestion-id="{item["id"]}"]')
    expect(row).to_be_visible(timeout=12000)
    with page.expect_response(response_is('PATCH','/api/v2/guide/suggestions/'+item['id'])) as snoozed:
        button(row,'暂缓').click()
    assert any(r['id']==item['id'] and r['status']=='snoozed' for r in ok(snoozed.value)['suggestions'])
    button(suggestions.get_by_role('navigation',name='建议状态'),'暂缓').click()
    expect(row).to_be_visible()
    with page.expect_response(response_is('PATCH','/api/v2/guide/suggestions/'+item['id'])):
        button(row,'恢复待处理').click()
    # Retrieve persisted suggestion after user chose to reopen it.
    button(suggestions.get_by_role('navigation',name='建议状态'),'待处理').click();expect(row).to_be_visible()
    with page.expect_response(response_is('PATCH','/api/v2/guide/suggestions/'+item['id'])) as ignored:
        button(row,'忽略').click()
    assert any(r['id']==item['id'] and r['status']=='ignored' for r in ok(ignored.value)['suggestions'])
    button(suggestions.get_by_role('navigation',name='建议状态'),'已忽略').click();expect(row).to_be_visible()
    evidence.mark('persisted_suggestion_retrieve_snooze_ignore',suggestionId=item['id'],finalStatus='ignored')
    evidence.shot(page,'actual-suggestion-ignore-state')
    button(panel,'返回工作台').click()
    return added


def ai_note_migration(page,evidence,url,path,added,planet):
    """Explicit user migration after previously confirmed unplaced AI note.
    Same raw original, stable canonical note ID, version and provenance.
    """
    wb(page).get_by_role('tab',name='认知核心',exact=True).click()
    inbox=wb(page).locator(f'[data-note-group=ai] [data-note-id="{added["id"]}"]')
    expect(inbox).to_have_attribute('data-note-mount','unmounted',timeout=16000)
    evidence.shot(page,'ai-note-in-distinct-core-inbox')
    reader=read_note_marker(page,added,AI_REPLY)
    expect(reader).to_have_attribute('data-note-kind','ai')
    expect(reader).to_have_attribute('data-note-mount','unmounted')
    origin=reader.locator('[data-ai-note-provenance]')
    expect(origin).to_contain_text(AI_TOPIC)
    expect(origin).to_contain_text(added['metadata']['replyId'])
    evidence.shot(page,'ai-original-unmounted-with-structured-provenance')
    close_workbench_reader(page)
    previous=local_notes(page,url)
    tables=table_snapshots(path)
    plot=place(page,evidence,url,path,planet,added)
    assert plot['noteId']==added['id'] and plot['status']=='pending' and plot['stage']==0
    assert local_notes(page,url)==previous and local_notes(page,url)[added['id']]==added
    now=table_snapshots(path)
    assert all(tables.get(k)==now.get(k) for k in ('verification','cognitive_tasks','contributions','weekly_reports','sky'))
    reader=read_note_marker(page,added,AI_REPLY)
    expect(reader).to_have_attribute('data-note-mount','owned',timeout=15000)
    expect(reader.locator('[data-ai-note-provenance]')).to_contain_text(AI_TOPIC)
    evidence.shot(page,'ai-original-after-user-confirmed-formal-placement-same-id')
    close_workbench_reader(page)
    wb(page).get_by_role('tab',name='认知核心',exact=True).click()
    expect(wb(page).locator(f'[data-note-group=ai] [data-note-id="{added["id"]}"]')).to_have_count(0,timeout=15000)
    evidence.mark('ai_note_explicit_migration_same_original',noteId=added['id'],version=added['expected_version'],plotId=plot['id'],knowledgeId=plot['knowledgeId'],pending=True,noDuplicateOrAward=True)
    return plot


def skill_response(body,row):
    messages=body.get('messages',[])
    tool_rows=[m for m in messages if m.get('role')=='tool']
    if tool_rows:
        # Match supplier native receipt to the exact assistant call ID.
        assert len(tool_rows)==1 and tool_rows[0]['tool_call_id']=='c1-inspect-native-call'
        assert any(m.get('role')=='assistant' and any(c.get('id')=='c1-inspect-native-call' for c in m.get('tool_calls',[])) for m in messages)
        receipt=json.loads(tool_rows[0]['content'])
        row['matchingNativeReceipt']=True
        row['receiptShape']=sorted(receipt) if isinstance(receipt,dict) else type(receipt).__name__
        return {"role":"assistant","content":"C1 Native Skill 候选已完成检查，仅预览，不会提交知识。"}
    assert row['toolNames']==['inspect_scope'],row
    return {"role":"assistant","content":None,"tool_calls":[{"id":"c1-inspect-native-call","type":"function","function":{"name":"inspect_scope","arguments":json.dumps({"scope":"C1 合成验收领域"},ensure_ascii=False)}}]}


def skills_api(page,url,path):
    return ok(page.request.get(url+'/api/v2/guide/skills',params=scoped_path(page,url,path)))


def native_skill_gui(page,evidence,url,path,panel,stub):
    # Actual GUI copies and edits the built-in Skill, then explicitly selects
    # @Skill. Exact selectors aligned with implementation, no hidden setters.
    before_registry=skills_api(page,url,path)
    original=next(s for s in before_registry['skills'] if s['id']=='builtin:domain')
    original_bodies=state(page,url)[1];original_notes=local_notes(page,url);original_links=active_links(page,url)
    manager=panel.get_by_test_id('v2r-skill-editor')
    if not manager.is_visible():panel.get_by_text('Skill 工作流',exact=True).click()
    expect(manager).to_be_visible(timeout=18000)
    manager.locator('[data-skill-id="builtin:domain"]').click()
    button(manager,'复制为私有 Skill').click()
    manager.get_by_label('名称',exact=True).fill('C1 私有建域 Skill')
    with page.expect_response(response_is('POST','/api/v2/guide/skills/copy')) as copied:
        button(manager,'确认复制并编辑').click()
    private=ok(copied.value)
    assert not private['builtin'] and private['baseId']==original['id'] and private['version']==1
    editor=manager.get_by_test_id('v2r-skill-form');expect(editor).to_be_visible()
    editor.get_by_label('自然语言说明').fill('C1 QA 私有步骤：仅检查领域范围，禁止直接创建或写入。')
    # Use real UI structured capability control, not prompt-derived permission.
    for check in editor.locator('label.v2r-skill-cap').all():
        choice=check.locator('code').inner_text()
        check.locator('input[type=checkbox]').set_checked(choice=='inspect_scope')
    with page.expect_response(response_is('PUT','/api/v2/guide/skills/'+private['id'])) as edited:
        button(editor,'保存私有 Skill').click()
    updated=ok(edited.value)
    assert updated['id']==private['id'] and updated['version']>private['version']
    assert updated['instructions'].startswith('C1 QA') and updated['capabilities']==['inspect_scope']
    registry=skills_api(page,url,path)
    assert next(s for s in registry['skills'] if s['id']==original['id'])==original
    assert next(s for s in registry['skills'] if s['id']==private['id'])==updated
    # Direct real endpoint checks invalid capability rejected; GUI selector is
    # also bounded and cannot offer arbitrary shell/tools.
    response=page.request.put(url+'/api/v2/guide/skills/'+private['id'],headers=session_headers(page,url),data={
       'path':wire_path(page,url,path),'name':updated['name'],'instructions':updated['instructions'],
       'capabilities':['inspect_scope','arbitrary_shell'],'expectedVersion':updated['version']})
    assert response.status in (400,422,409) and skills_api(page,url,path)==registry
    evidence.shot(page,'private-skill-editor-structured-bounds')
    # The explicit selection must call the native path. JSON-text fixture fails
    # without domain write or a follow-up call. Then true native tool produces
    # matching tool receipt and follow-up in same isolated local protocol.
    button(manager,'在对话中 @Skill').click()
    prompt=panel.get_by_role('textbox',name='消息',exact=True)
    expect(prompt).to_have_value(re.compile(re.escape('@Skill '+private['id'])))
    prompt.fill('@Skill '+private['id']+' 请检查 C1 合成验收领域。')
    stub['behavior']='skill-text';n=len(stub['calls'])
    with page.expect_response(response_is('POST','/api/v2/guide/chat')) as text_response:
        button(panel,'发送').click()
    assert not text_response.value.ok and len(stub['calls'])==n+1
    assert stub['calls'][-1]['toolNames']==['inspect_scope'] and not stub['calls'][-1]['toolReceipts']
    assert state(page,url)[1]==original_bodies and local_notes(page,url)==original_notes and active_links(page,url)==original_links
    evidence.shot(page,'ordinary-json-not-native-tool-rejected')
    stub['skillResponder']=skill_response;stub['behavior']='skill-native'
    prompt.fill('@Skill '+private['id']+' 请检查 C1 合成验收领域，生成只读预览。');n=len(stub['calls'])
    with page.expect_response(response_is('POST','/api/v2/guide/chat'),timeout=24000) as native:
        button(panel,'发送').click()
    result=ok(native.value)
    receipt=result.get('toolReceipt',{})
    assert result['followup'] and receipt['status']=='preview-only' and receipt['writesPerformed']==0 and receipt['callId']=='c1-inspect-native-call'
    assert receipt['skillId']==private['id'] and receipt['skillVersion']==updated['version']
    assert len(stub['calls'])==n+2 and stub['calls'][n]['toolNames']==['inspect_scope']
    assert stub['calls'][n+1].get('matchingNativeReceipt') and stub['calls'][n+1]['toolReceipts']==['c1-inspect-native-call'] and not stub['calls'][n+1]['toolNames']
    assert state(page,url)[1]==original_bodies and local_notes(page,url)==original_notes and active_links(page,url)==original_links
    expect(panel).to_contain_text('C1 Native Skill 候选已完成检查',timeout=15000)
    evidence.shot(page,'actual-native-skill-receipt-and-followup')
    evidence.mark('T01_T02_T04_T05_actual_native_skill',builtinId=original['id'],privateId=updated['id'],version=updated['version'],nativeCalls=stub['calls'][n:],plainJSONRejected=True,forbiddenCapabilityRejected=True,domainWrites=0)
    stub['behavior']='normal'
    return updated



def run(browser,evidence,temp,stub,secret):
    data=temp/'runtime';data.mkdir()
    archive=temp/'only-synthetic-data.zip'
    port=spare_port()
    parent_context=None
    page=None
    try:
        with server(data,port,1) as (url,volume):
            context,page=evidence.page(browser,url)
            parent_context=context
            context.add_init_script(TRACE)
            context.add_init_script(TRANSFER_TRACE.replace('scrollY:window.scrollY,plotListScroll:', 'scrollY:window.scrollY,sidebarScroll:document.querySelector(".v2rf-sidebar")?.scrollTop,plotListScroll:'))
            # Exercise legitimate fallback when filesystem picker API is absent.
            # No fake provider/API/session/graph response injected in browser.
            context.add_init_script("Object.defineProperty(window,'showSaveFilePicker',{value:undefined,configurable:true})")
            page.goto(url,wait_until='domcontentloaded')
            path=new_workspace(page,evidence,url,volume,'C1 合成个人知识宇宙')
            evidence.mark('empty_real_workspace_default_no_gpu',graphics=proof_no_gpu(page),geometry=no_overflow(page,wb(page)))
            macro=page.locator(MACRO);expect(macro).to_be_visible();expect(macro.locator('[data-role=core]')).to_have_count(1)
            expect(macro.locator('[data-role=galaxy],[data-role=planet]')).to_have_count(0)
            check_growth(page,evidence,expected_knowledge=0,expected_pending=0,expected_unlocked=0,tag='blank')
            first=button(wb(page),'新建星系');expect(first).to_have_count(1)
            box=first.bounding_box();assert box and box['y']>=0 and box['y']+box['height']<=SIZE['height'],('blank first create not on initial desktop viewport',box)
            evidence.shot(page,'blank-personal-workbench-desktop')
            page.set_viewport_size(MOBILE);page.wait_for_timeout(250)
            mobile_box=first.bounding_box();assert mobile_box and mobile_box['y']>=0 and mobile_box['y']+mobile_box['height']<=MOBILE['height'],('blank first create not on initial mobile viewport',mobile_box)
            evidence.shot(page,'blank-personal-workbench-mobile-390x844')
            evidence.mark('blank_first_creation_direct_action_above_fold',desktop=box,mobile=mobile_box,geometry=no_overflow(page,wb(page)))
            page.set_viewport_size(SIZE);proof_no_gpu(page)
            evidence.mark('start_offline_draft')
            check_guidance_baseline(page,evidence,url,path)
            assert not stub['calls']
            evidence.mark('start_actual_notes_building_and_plan_fixture')
            g,p,p2,n1,n2=capture_data(page,evidence,url,path)
            check_growth(page,evidence,expected_knowledge=2,expected_pending=1,expected_unlocked=1,tag='real fixture')
            evidence.mark('start_macro_direct_read_review')
            macro_and_learning(page,evidence,url,path,g,p,p2,n1)
            # Manual source notes and plots already exist, so test payload
            # privacy checks a real negative control rather than empty workspace.
            evidence.mark('start_three_models_neutral_probes')
            panel=check_model_gui(page,evidence,url,path,stub,secret)
            chat_no_note(page,evidence,url,path,panel,stub)
            evidence.mark('start_private_skill_and_native_protocol')
            private=native_skill_gui(page,evidence,url,path,panel,stub)
            evidence.mark('start_explicit_ai_note_and_suggestion')
            explicit_ai=explicit_note_suggestion(page,evidence,url,path,panel,stub)
            ai_note_migration(page,evidence,url,path,explicit_ai,p)
            proof_no_gpu(page)
            display_preference(page,evidence,enabled=True)
            # Real durable draft, not merely React component state. Leave it
            # unsubmitted and verify ordinary server restart restores it.
            panel=open_guide(page)
            panel.get_by_role('textbox',name='消息',exact=True).fill(DRAFT)
            expect(panel.locator('.cg-draft-status')).to_contain_text('草稿已保存',timeout=15000)
            close_guide(page,panel)
            # Wait for actual server state, not a JS Promise's truthiness.
            # Confirm two stable persisted observations after the user blur.
            for attempt in range(100):
                first=guide_api(page,url,path,'state')
                if first['prompt']==DRAFT:
                    page.wait_for_timeout(180)
                    second=guide_api(page,url,path,'state')
                    if first==second:break
                page.wait_for_timeout(100)
            else:raise AssertionError('actual durable draft did not settle')
            assert second['prompt']==DRAFT and first==second
            original_guide=second
            original_settings=guide_api(page,url,path,'settings')
            assert guide_api(page,url,path,'state')==original_guide
            original_registry=skills_api(page,url,path)
            before_current=workspace_digest(path)
            restart_before_dump=workspace_dump(path)
            restart_profile_files={x.name:sha256(x.read_bytes()).hexdigest() for x in (data/'settings'/'guide-profiles').glob('*') if x.is_file()}
            evidence.mark('before_real_restart_exact_settings_and_draft',settings=original_settings,guideState=original_guide,profileFilesSha256=restart_profile_files,workspaceDigest=before_current)
            original_data=exact_core_data(page,url,path,(p,p2))
            # Chrome page is blank before actual service shutdown to prevent
            # background app requests. Context preserves same-device browser prefs.
            page.goto('about:blank')
        evidence.mark('start_real_ordinary_server_restart')
        with server(data,port,2) as (url,volume):
            page.goto(url,wait_until='domcontentloaded');proof_no_gpu(page)
            assert Path(state(page,url)[0]['path']).resolve()==path
            after_settings=guide_api(page,url,path,'settings');after_guide=guide_api(page,url,path,'state')
            after_profile_files={x.name:sha256(x.read_bytes()).hexdigest() for x in (data/'settings'/'guide-profiles').glob('*') if x.is_file()}
            evidence.mark('after_real_restart_exact_settings_and_draft',settings=after_settings,guideState=after_guide,profileFilesSha256=after_profile_files,workspaceDigest=workspace_digest(path),sameSettings=after_settings==original_settings,sameGuideState=after_guide==original_guide)
            if after_settings!=original_settings or after_guide!=original_guide or workspace_digest(path)!=before_current:
                from difflib import unified_diff
                diff='\n'.join(unified_diff(restart_before_dump,workspace_dump(path),fromfile='before',tofile='after',lineterm=''))
                (evidence.output/'restart-strict-db-diff.txt').write_text(evidence.clean(diff),'utf8')
            assert after_settings==original_settings and after_guide==original_guide,(after_settings,original_settings,after_guide,original_guide)
            assert skills_api(page,url,path)==original_registry and exact_core_data(page,url,path,(p,p2))==original_data
            assert workspace_digest(path)==before_current
            panel=open_guide(page);expect(panel.get_by_role('textbox',name='消息',exact=True)).to_have_value(DRAFT)
            config=settings_panel(page,panel);expect(button(config,'本地兼容服务')).to_have_attribute('aria-pressed','true')
            if not panel.get_by_test_id('v2r-skill-editor').is_visible():panel.get_by_text('Skill 工作流',exact=True).click()
            expect(panel.locator(f'[data-skill-id="{private["id"]}"]')).to_be_visible(timeout=12000)
            evidence.shot(page,'ordinary-service-restart-draft-and-private-skill-preserved')
            close_guide(page,panel);display_preference(page,evidence,enabled=None,expected=True)
            evidence.mark('ordinary_same_device_server_restart_preserves_scoped_settings_draft_and_skill',mode=original_settings['mode'],nativeTools=original_settings['nativeTools'],draftPersisted=True,privateSkillId=private['id'])
            # Distinct new workspace in same running profile: no shared settings
            # or notes. Then original opened by managed user chooser.
            more=wb(page).get_by_text('更多',exact=True);more.click();button(wb(page),'关闭工作区').click()
            evidence.mark('start_separate_workspace_isolation')
            other=new_workspace(page,evidence,url,volume,'C1 独立空白工作区')
            assert other!=path and guide_api(page,url,other,'settings')['mode']=='skip'
            assert not local_notes(page,url) and not guide_api(page,url,other,'state')['prompt']
            assert len(skills_api(page,url,other)['skills'])==len([s for s in original_registry['skills'] if s['builtin']])
            evidence.shot(page,'separate-new-workspace-no-inherited-settings')
            reopen_workspace(page,evidence,url,path)
            assert guide_api(page,url,path,'settings')==original_settings and workspace_digest(path)==before_current
            assert skills_api(page,url,path)==original_registry
            # Test same-browser independent copy, not a fresh context that
            # could accidentally hide global setting leakage.
            evidence.mark('start_data_only_backup_and_restore')
            copy_path=restore_copy(page,evidence,url,path,volume,archive,original_data,(p,p2),stub,secret)
            assert skills_api(page,url,copy_path)==original_registry
            reopen_workspace(page,evidence,url,path)
            assert guide_api(page,url,path,'settings')==original_settings and workspace_digest(path)==before_current
            display_preference(page,evidence,enabled=None,expected=True)
            # Fresh context/mobile before explicit 3D is a hard zero GPU gate.
            evidence.mark('start_mobile_cold_lightweight')
            mobile_home(browser,evidence,url)
            # Scoped S08 opt-in 3D and independent scroll, then real return.
            evidence.mark('start_fixed_3d_and_native_navigation_regression')
            display_preference(page,evidence,enabled=False)
            viewport_stability(page,evidence,url,path,g,p,p2)
            page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
            display_preference(page,evidence,enabled=True)
            reduced_motion_real_route(page,evidence,url,path,g,p,p2)
            assert exact_core_data(page,url,path,(p,p2))==original_data
            assert guide_api(page,url,path,'settings')==original_settings and skills_api(page,url,path)==original_registry
            assert local_notes(page,url)[explicit_ai['id']]==explicit_ai
            evidence.mark('original_data_preserved_after_independent_copy_and_opt_in_3d',copyIndependent=True,originalWorkspaceUnchanged=True)
            assert not any(q['privateMarkerInPayload'] or q['credentialInPayload'] or q['credentialInAuthorization'] for q in stub['calls'])
            assert not evidence.external and not evidence.errors,(evidence.external,evidence.errors)
    except Exception:
        if page and not page.is_closed():
            try:
                evidence.shot(page,'failed-last-visible')
                text=evidence.clean(page.locator('body').inner_text(timeout=1500))[:10000]
                (evidence.output/'failed-visible-text.txt').write_text(text,'utf8')
            except Exception:pass
        raise
    finally:
        if parent_context:parent_context.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--guard-nvidia',action='store_true')
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    secret='c1-fake-only-'+uuid4().hex
    with TemporaryDirectory(prefix='cog-c1-') as tmp,sync_playwright() as playwright,provider(secret) as stub:
        temp=Path(tmp);ev=C1Evidence(out,temp,secret);report={'status':'failed'}
        try:
            report.update(provenance())
            report['boundary']='C1 actual production workbench, isolated local compatible protocol fixture, GUI settings/Skill/draft/restore; historical verification explicitly synthetic, no actual grading, real account, external provider or creator G2/final art signoff.'
            tracked=subprocess.check_output(['git','-c','core.quotepath=false','ls-files','--cached','--others','--exclude-standard','--','guide_api.py','guide_skills.py','ai.py','provider_settings.py','portable.py','surface_layout.py','qa/c1_browser.py'],cwd=ROOT,encoding='utf8').splitlines()
            report['source_inputs_sha256'].update({p:sha256((ROOT/p).read_bytes()).hexdigest() for p in sorted(set(tracked)) if (ROOT/p).is_file()})
            with thermal_guard(args.guard_nvidia,report):
                chrome=playwright.chromium.launch(channel='chrome',args=['--disable-background-networking','--disable-sync','--no-first-run'])
                try:
                    cdp=chrome.new_browser_cdp_session();gpu=cdp.send('SystemInfo.getInfo')['gpu']
                    report['runtime']={'browser':chrome.version,'viewports':[SIZE,MOBILE],
                                       'gl_renderer':(gpu.get('auxAttributes') or {}).get('glRenderer')}
                    cdp.detach()
                    run(chrome,ev,temp,stub,secret)
                finally:chrome.close()
            assert all(sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in report['source_inputs_sha256'].items()),'candidate source changed during test'
            assert all(sha256((DIST/k).read_bytes()).hexdigest()==v for k,v in report['dist_sha256'].items()),'dist changed during test'
            report['sameCandidateByteHashesVerified']=True
            report['status']='passed'
        except Exception as failure:
            report['failure']={'step':ev.phase,'kind':type(failure).__name__,'details':ev.clean(str(failure))}
            raise
        finally:
            report['loopback_provider_protocol_calls']=stub['calls']
            ev.save(report)

if __name__=='__main__':main()










