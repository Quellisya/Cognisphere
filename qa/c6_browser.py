"""C6/#96 actual browser & persistence QA with synthetic loopback only.
Do not launch Chrome/GPU before root authorizes a frozen candidate.
"""
from __future__ import annotations
import argparse,json,sqlite3,subprocess,re,time,zipfile,threading
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from uuid import uuid4
from datetime import datetime,timedelta,timezone
from playwright.sync_api import expect,sync_playwright
from b1_browser import ROOT,DIST,button,create,select,state,graphics,provenance,server,spare_port,thermal_guard,wb,scene,draw,ok
from b2_browser import TRACE,FLIGHT,FLIGHT_CANVAS,ready,wait_pose,camera_pose,compare_camera
from b3_browser import active_links,local_notes,place,session_headers,surface,get_plot,response_is,synthetic_historical_verification,actual_orbit,locate_plot,actual_mesh_pick,focus_read,stable_plot_projection,close_workbench_reader
from c1_browser import C1Evidence,SIZE,MOBILE,close_guide,guide_api,new_workspace,no_overflow,open_guide,proof_no_gpu,create_backup,reopen_workspace,manage,close_manage,workspace_digest
from c2_browser import MODEL_A,MODEL_B,access_panel,create_task_ui,note_capture,path_query,suppliers
from c3_browser import structural_tables,unchanged,c3_enable_native_model,relation_operation,source_operation,preview,c3_enable_native_model,open_changes,change_card,real_confirm,close_changes,relation_for,p_id,p_version,apply,stale_apply,remote_json
from c4_browser import domain as c4_api,pid as c4_id,ver as c4_ver,c4_review,apply_real
from c5_browser import BranchProtocol,branch,item,analysis_request,api as c5_api,wait_task,analysis_task,fragment,assert_fragment_budget

JOURNAL='/api/v2/journal';GUIDE='/api/v2/guide';CHANGES='/api/v2/changes';DOMAIN='/api/v2/domain';ANALYSIS='/api/v2/analysis'
RAW_A='C6_RECORDING_ALLOWED_TRANSFORMER_DISCUSSION_ORIGINAL_87a2'
RAW_REPLY_A='C6_RECORDING_ALLOWED_NATIVE_REPLY_91b3'
RAW_B='C6_SECOND_RECORDED_ORIGINAL_746f'
RAW_REPLY_B='C6_SECOND_RECORDED_NATIVE_REPLY_899c'
DENIED='C6_REJECTED_PRIVATE_EXPERIENCE_731a'
DENIED_REPLY='C6_EXCLUDED_CONVERSATION_REPLY_5adb'
RAW_THEN_EXCLUDE='C6_RECORDED_THEN_EXCLUDED_ORIGINAL_1fdc'
RAW_THEN_EXCLUDE_REPLY='C6_RECORDED_THEN_EXCLUDED_REPLY_b9e5'
RAW_LINKED_TASK='C6_PRIVATE_CONVERSATION_LINKED_UNCONFIRMED_CANDIDATE_2ac1'
MEM_DELETE='C6_USER_EXPLICIT_MEMORY_SELECTED_FOR_DELETION_7a8c'
MEM_KEEP='C6_USER_EXPLICIT_MEMORY_RETAINED_GOAL_f618'
MEM_DUE='C6_LONG_TERM_MEMORY_RETAINED_AFTER_PERIODIC_CLEAR_c5f4'
RAW_DUE='C6_PERIODIC_CLEAR_ORIGINAL_43c2'
RAW_DUE_REPLY='C6_PERIODIC_CLEAR_REPLY_709a'
DRAFT='C6_UNSENT_GUIDE_DRAFT_NOT_A_FORMAL_ACTION_d203'
DRAFT_KEEP='C6_OTHER_ALLOWED_CONVERSATION_DRAFT_50a8'
TEMP_FAIL='C6_EPHEMERAL_FAILED_SEND_UNSENT_0a6f'
ABA_SENT='C6_OLD_ALLOWED_EDIT_REVOKED_WHILE_CALL_RUNNING_918c'
ABA_NEW='C6_REAUTHORIZED_NORMAL_DRAFT_SURVIVES_LATE_REPLY_96d1'
ABA_OLD='C6_STALE_DRAFT_REINSERT_MUST_REJECT_abb9'
PROMPT_NEW='C6_LATER_RECALL_QUERY_NO_EXCLUDED_TEXT_7c1f'
UNKNOWN='C6_UNKNOWN_NEVER_RECORDED_FACT_701e'
C6_SOURCE='C6_ALLOWED_SOURCE_FRAGMENT_TRANSFORMER_QKV_88a3'
C6_OUTSIDE='C6_UNAUTHORIZED_NOTE_PRIVATE_TEXT_0a73'
KEEP_NOTE='C6_FORMAL_LEARNING_SOURCE_ORIGINAL_8be1'

class Evidence(C1Evidence):
    def save(self,report):
        report.update(timeline=self.timeline,external_attempts=self.external,page_errors=self.errors,loopback_responses=len(self.network))
        raw=json.dumps(report,ensure_ascii=False,indent=2);log='\n'.join(json.dumps(x,ensure_ascii=False) for x in self.network)+'\n'
        assert self.secret not in raw and self.secret not in log
        (self.output/'c6-result.json').write_text(raw,'utf8');(self.output/'browser.log').write_text(log,'utf8')
        files=sorted(p for p in self.output.iterdir() if p.is_file() and p.name!='SHA256SUMS.txt')
        (self.output/'SHA256SUMS.txt').write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p.name}\n' for p in files),'utf8')

def journal(page,url,path,route='',method='GET',payload=None):
    h=session_headers(page,url);body={**path_query(page,url,path),**(payload or {})};endpoint=url+JOURNAL+route
    if method=='GET':return page.request.get(endpoint,headers=h,params=body)
    if method=='PUT':return page.request.put(endpoint,headers=h,data=body)
    if method=='DELETE':return page.request.delete(endpoint,headers=h,data=body)
    return page.request.post(endpoint,headers=h,data=body)

def rejected(response,label,expected=(400,401,403,404,409,410,422,429)):
    assert response.status in expected,(label,response.status,response.text()[:300])
    return response.json()

def dump(x):return json.dumps(x,ensure_ascii=False,sort_keys=True)

def rows(x,key):
    if isinstance(x,list):return x
    assert key in x,(key,x.keys());return x[key]

def find_row(items,id):
    [row]=[x for x in items if x['id']==id];return row

def matches_marker(x,marker):return marker in dump(x)

def journal_state(page,url,path):return ok(journal(page,url,path,'/settings'))

def conversations(page,url,path):return rows(ok(journal(page,url,path,'/conversations')),'conversations')

def memories(page,url,path):return rows(ok(journal(page,url,path,'/memories')),'memories')

def task_list(page,url,path):return rows(ok(journal(page,url,path,'/tasks')),'tasks')

def task_row(page,url,path,id):return find_row(task_list(page,url,path),id)

def search(page,url,path,query):return ok(journal(page,url,path,'/search',payload={'q':query}))

def draft_state(page,url,path,conv):
    return ok(journal(page,url,path,'/conversations/'+conv['id']+'/draft'))

def await_draft(page,url,path,conv,value):
    until=time.monotonic()+6
    while time.monotonic()<until:
        result=draft_state(page,url,path,conv)
        if result['prompt']==value:return result
        page.wait_for_timeout(100)
    raise AssertionError(('actual durable conversation draft not saved',conv['id'],result))

def browser_private_storage_absent(page,markers):
    # Actual same-origin browser stores, not DOM or transient model transport.
    stores=page.evaluate('''async()=>{let out={local:Object.entries(localStorage),session:Object.entries(sessionStorage),idb:[],caches:[]};for(let d of await indexedDB.databases()){if(!d.name)continue;let x=await new Promise((r,j)=>{let q=indexedDB.open(d.name);q.onsuccess=()=>r(q.result);q.onerror=j});for(let n of x.objectStoreNames){let rows=await new Promise((r,j)=>{let q=x.transaction(n).objectStore(n).getAll();q.onsuccess=()=>r(q.result);q.onerror=j});out.idb.push([d.name,n,rows])}x.close()}for(let name of await caches.keys()){let c=await caches.open(name);for(let req of await c.keys()){let res=await c.match(req);out.caches.push([name,req.url,res?await res.clone().text():''])}}return out}''')
    assert all(m.casefold() not in dump(stores).casefold() for m in markers),'private marker in browser persistent/tab storage'
    return {k:len(v) for k,v in stores.items()}

def private_never_written(page,home,path,markers):
    scan=assert_absent_storage(home,path,markers)
    assert all(not v['raw'] for v in scan.values()),scan
    return dict(files=scan,browserStores=browser_private_storage_absent(page,markers))


def recall(page,url,path,query):return ok(journal(page,url,path,'/recall','POST',{'query':query}))

def business_snapshot(page,url,path):
    tables=structural_tables(path)
    # Include every business table except explicitly recognized journal or
    # guide UI state. New unknown table names remain in the snapshot.
    extra=('guide_state','c4_blueprints')
    ignored=lambda t:t in extra or t.startswith(('c6_journal','c6_conversation','c6_memory','c6_turn','c6_summary','c6_index','c6_task_checkpoint','c6_settings'))
    return dict(tables={k:v for k,v in tables['tables'].items() if not ignored(k)},
                files={k:v for k,v in tables['files'].items() if k.startswith(('knowledge/','resources/')) or k=='universe.json'},
                bodies=state(page,url)[1],notes=local_notes(page,url),links=active_links(page,url))

def no_business_change(page,evidence,url,path,before,tag):
    after=business_snapshot(page,url,path)
    if before!=after:
        delta={k:sorted(x for x in before[k].keys()|after[k].keys() if before[k].get(x)!=after[k].get(x)) if isinstance(before[k],dict) and isinstance(after[k],dict) else 'list-changed' for k in before if before[k]!=after[k]}
        (evidence.output/'business-delta.json').write_text(json.dumps({'tag':tag,'before':before,'after':after,'changed':delta},ensure_ascii=False,indent=2),'utf8')
        raise AssertionError((tag,delta))
    evidence.mark(tag,noBusinessWrite=True,businessTables=len(before['tables']),preservedNotes=len(before['notes']))

def snapshot_storage(home,path,markers):
    """Only inspect this QA's isolated actual settings/workspace. Logical SQL
    rows are inspected separately from raw byte remnants in database pages;
    do not promise forensic secure erase based on a vanished search index."""
    result={x:{'logical':[],'raw':[]} for x in markers}
    for label,root in [('instance-settings',home),('workspace',path)]:
        root=root.resolve()
        for f in sorted(root.rglob('*')):
            if not f.is_file() or not f.resolve().is_relative_to(root):continue
            # Test datasets are small; no live user folders or external data.
            rel=f'{label}/{f.relative_to(root).as_posix()}'
            if f.stat().st_size>64*1024*1024:raise AssertionError(('unexpected synthetic data size',rel))
            raw=f.read_bytes();is_db=raw.startswith(b'SQLite format 3\x00')
            for marker in markers:
                if marker.encode().lower() in raw.lower():result[marker]['raw'].append(rel)
            if is_db:
                with closing(sqlite3.connect(f.as_uri()+'?mode=ro',uri=True)) as db:
                    assert db.execute('PRAGMA quick_check').fetchone()[0]=='ok';tables=[t[0] for t in db.execute("SELECT name FROM sqlite_master WHERE type='table'") if not t[0].startswith('sqlite_')]
                    for tab in tables:
                        cur=db.execute('SELECT * FROM "'+tab.replace('"','""')+'"')
                        for n,row in enumerate(cur):
                            for i,value in enumerate(row):
                                if isinstance(value,(str,bytes)):
                                    s=value.decode('utf8','replace') if isinstance(value,bytes) else value
                                    for marker in markers:
                                        if marker.casefold() in s.casefold():result[marker]['logical'].append(f'{rel}:{tab}:{cur.description[i][0]}:{n}')
            elif not f.name.endswith(('-wal','-shm','-journal')):
                for marker in markers:
                    if marker.encode().lower() in raw.lower():result[marker]['logical'].append(rel)
    return result

def assert_absent_storage(home,path,markers):
    scan=snapshot_storage(home,path,markers)
    for marker,value in scan.items():assert not value['logical'],(marker,'retained logically',value)
    return scan

def make_fixture(page,evidence,url,path):
    g=create(page,'新建星系','C6 人工智能',24,40,parent='',evidence=evidence,url=url);select(page,g)
    p=create(page,'新建行星','C6 深度学习',42,60,parent=g['id'],evidence=evidence,url=url)
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    note=note_capture(page,'# Transformer 实践\n\n'+C6_SOURCE+'\n'+KEEP_NOTE,'C6 synthetic canonical original')
    other=note_capture(page,'# 矩阵乘法\n\nC6 synthetic independent proof','C6 synthetic independent note')
    third=note_capture(page,'# 自注意力\n\nC6 synthetic third original','C6 synthetic third note')
    plots=[place(page,evidence,url,path,p,n) for n in (note,other,third)]
    synthetic_historical_verification(page,evidence,url,path,plots[0]);page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    plots[0]=get_plot(surface(page,url,path,p),note['id']);assert plots[0]['status']=='unlocked'
    from b4_browser import nav_api
    today=datetime.now(timezone.utc).date();params=path_query(page,url,path);headers=session_headers(page,url)
    goal=ok(page.request.post(url+'/api/v1/goals',params=params,headers=headers,data={'types':['知识'],'scope':'Transformer 实践目标','deadline':(today+timedelta(days=7)).isoformat(),'budget':'20分钟','outcome':'独立实现并解释注意力机制','stages':[dict(node=q['knowledgeId'],done=False,skipped='') for q in plots]}))
    planner=ok(page.request.get(url+'/api/v1/planner',params=params));task=dict(title='Transformer 实践学习',goal=goal['id'],shared=[],day=today.isoformat(),minutes=20,done=False)
    ok(page.request.put(url+'/api/v1/planner',params=params,headers=headers,data={**planner,'tasks':planner['tasks']+[task]}))
    [route]=[r for r in nav_api(page,url,path)['routes'] if r['id']==goal['id']];assert route['scheduled']
    operation=relation_operation('c6-actual-approved-formal',note['id'],other['id'],kind='依赖')
    basis=source_operation('c6-formal-basis',operation['id'],note,'C6 合成明确结论','C6 合成边界');basis['dependsOn']=[operation['id']]
    approved_before=structural_tables(path);plan=ok(preview(page,url,path,'C6 已确认真实正式联系',[operation,basis]));unchanged(evidence,'C6_formal_fixture_preview_zero_write',approved_before,path)
    panel=open_changes(page);change_card(panel,plan).click();receipt,confirm_request=real_confirm(page,panel,plan,keyboard=True);close_changes(page,panel)
    [edge]=relation_for(page,url,path,note['id'],other['id']);assert edge['id']
    op2=relation_operation('c6-unapproved-formal',note['id'],third['id'],kind='应用');b2=source_operation('c6-pending-basis',op2['id'],note,'C6 待审核建议不等于事实','C6 合成');b2['dependsOn']=[op2['id']]
    pre=structural_tables(path);pending=ok(preview(page,url,path,'C6 尚未批准的建议',[op2,b2]));unchanged(evidence,'C6_unapproved_candidate_fixture_no_write',pre,path)
    assert not relation_for(page,url,path,note['id'],third['id'])
    evidence.mark('C6_real_existing_goal_knowledge_verification_and_approved_vs_pending_relation',goalId=goal['id'],noteId=note['id'],knowledgeId=plots[0]['knowledgeId'],plotId=plots[0]['id'],approvedProposal=p_id(plan),approvedReceipt=receipt['changeId'],pendingProposal=p_id(pending),pendingNoFormal=True)
    # The actual read-only legacy analogies GET lazily initializes empty schema
    # on first Guide opening. Warm it before the strict all-table baseline.
    from urllib.parse import quote
    assert ok(page.request.get(url+'/api/v1/analogies',headers={**session_headers(page,url),'X-Workspace':quote(path_query(page,url,path)['path'],safe='')}))==[]
    with closing(sqlite3.connect((path/'database'/'cognisphere.db').as_uri()+'?mode=ro',uri=True)) as sql:
        assert all(sql.execute('SELECT count(*) FROM '+table).fetchone()[0]==0 for table in ('analogies','analogy_reviews'))
    evidence.mark('C6_fixture_readonly_legacy_analogy_schema_initialized_empty',tables=['analogies','analogy_reviews'],rows=0)
    return dict(galaxy=g,planet=p,note=note,other=other,third=third,plots=plots,goal=goal,route=route,approved=plan,approvedReceipt=receipt,edge=edge,pending=pending,operations=[op2,b2])

def ordinary_send(page,evidence,url,path,supplier,panel,conversation,question,reply,*,forbidden=(),required=(),grant=None):
    # Actual provider transport; exact ordinary guide response is controlled
    # synthetic data. Inspect source-minimization and never make a paid call.
    n=len(supplier['calls']);prompt=panel.get_by_role('textbox',name='消息',exact=True)
    def respond(payload,row):
        raw=dump(payload);assert all(x not in raw for x in forbidden),(forbidden,'old forbidden context dispatched')
        assert question in raw and all(v in raw for v in required);row['c6ExpectedQuestionHash']=sha256(question.encode()).hexdigest()
        row['c6NoForbiddenOldContext']=True
        return dict(role='assistant',content=reply)
    supplier['behavior']='skill-native';supplier['skillResponder']=respond
    if prompt.input_value()!=question:prompt.fill(question)
    with page.expect_response(response_is('POST',GUIDE+'/chat'),timeout=20000) as sent:button(panel,'发送').click()
    result=ok(sent.value);wire=sent.value.request.post_data_json
    assert wire.get('conversationId')==conversation['id'] and wire.get('conversationVersion')==conversation['version'],wire.keys()
    if grant:assert wire.get('memoryGrant')==grant
    else:assert not wire.get('memoryGrant')
    if conversation['recording']=='allow':assert result.get('conversationTurnId')
    else:assert not result.get('conversationTurnId')
    assert len(supplier['calls'])==n+1 and not result.get('toolReceipt') and not result.get('domainProposal')
    expect(panel.get_by_text(reply,exact=True)).to_be_visible(timeout=15000)
    supplier['behavior']='normal';evidence.mark('C6_actual_ordinary_guide_exchange_in_explicit_conversation',conversationId=conversation['id'],questionSha=sha256(question.encode()).hexdigest(),replySha=sha256(reply.encode()).hexdigest(),recording=conversation.get('recording'),realCalls=1)
    return result

MEM_PENDING='C6_USER_EXPLICIT_PENDING_SUGGESTION_01b7'
NAME_NEW='知穹测试向导·蓝环'
STYLE_NEW='简洁、先证据后结论；对权限保持原规则'

# Integration-owned common entry points; these selectors are stable actual
# UI elements, not injected DOM or direct state setters.
def guide_panel(page):return page.get_by_role('complementary',name='工作台工具')

def close_dropdown(page):
    menu=wb(page).locator('details.v2rw-global-menu[open]')
    if menu.count():menu.locator('summary').click();expect(menu).to_have_count(0)

def open_existing_guide(page):
    panel=guide_panel(page)
    # C5 resume is nested inside the unified task drawer. The actual visible
    # 返回向导 button returns to guide; do not click the inert workbench.
    hub=page.locator('[data-c6-memory-flow]')
    if hub.is_visible() and not panel.get_by_role('textbox',name='消息',exact=True).is_visible():
        back=page.get_by_role('button',name='返回向导',exact=True)
        if back.is_visible():back.click();expect(panel.get_by_role('textbox',name='消息',exact=True)).to_be_visible(timeout=15000);return panel
    if not panel.is_visible() or not panel.get_by_role('textbox',name='消息',exact=True).is_visible():
        if panel.is_visible():page.keyboard.press('Escape')
        if panel.get_by_role('textbox',name='消息',exact=True).is_visible():return panel
        expect(wb(page)).to_be_visible(timeout=15000)
        close_dropdown(page);button(wb(page),'AI 向导').click()
    expect(panel.get_by_role('textbox',name='消息',exact=True)).to_be_visible(timeout=15000)
    return panel

def open_component(page,kind,origin='guide'):
    tid={'tasks':'v2r-c6-open-tasks','memory':'v2r-c6-open-memory','persona':'v2r-c6-open-persona','conversations':'v2r-c6-open-memory'}[kind]
    target={'tasks':'[data-c6-tasks]','memory':'[data-c6-memories]','persona':'[data-c6-preferences]','conversations':'[data-c6-conversations]'}[kind]
    loc=page.locator(target);source=None
    if loc.is_visible():return loc
    hub=page.locator('[data-c6-memory-flow]')
    if hub.is_visible() and origin=='guide':
        label={'tasks':'统一任务','memory':'本地记忆','conversations':'本地记忆','persona':'向导表达与保留'}[kind]
        button(hub,label).click()
        if kind in ('memory','conversations'):
            label='回忆与长期记忆' if kind=='memory' else '会话历史'
            if not loc.is_visible():button(hub,label).click()
        expect(loc).to_be_visible(timeout=15000);return loc
    if origin=='core':
        if guide_panel(page).is_visible():page.keyboard.press('Escape')
        expect(wb(page)).to_be_visible(timeout=15000);close_dropdown(page)
        wb(page).get_by_role('tab',name='认知核心',exact=True).click()
        source=wb(page)
        if kind=='tasks':tid='v2r-c6-open-tasks-core'
    else:source=open_existing_guide(page)
    trigger=source.get_by_test_id(tid);expect(trigger).to_be_visible(timeout=15000);trigger.click()
    if not loc.is_visible():
        # Tabs of the shared local journal are real user-facing controls.
        expected={'conversations':'本地记忆','memory':'本地记忆','persona':'向导表达与保留','tasks':'统一任务'}[kind]
        hub=page.locator('[data-c6-memory-flow]');expect(hub).to_be_visible(timeout=15000)
        tab=hub.get_by_role('tab',name=expected,exact=True)
        if not tab.is_visible():tab=hub.get_by_role('button',name=expected,exact=True)
        if tab.is_visible():tab.click()
        if kind in ('memory','conversations') and not loc.is_visible():button(hub,'回忆与长期记忆' if kind=='memory' else '会话历史').click()
    expect(loc).to_be_visible(timeout=15000);return loc

def new_conversation_ui(page,evidence,url,path,title,recording):
    root=open_component(page,'conversations')
    back=root.get_by_role('button',name='返回会话目录',exact=True)
    if back.is_visible():back.click()
    button(root,'新建会话').click();root.get_by_label('会话名称').fill(title);root.get_by_label('会话记录方式').select_option(recording)
    with page.expect_response(response_is('POST',JOURNAL+'/conversations')) as created:
        button(root,'建立新会话').click()
    conv=ok(created.value);assert conv['recording']==recording and conv['title']==title
    detail=root.locator('[data-c6-conversation-id="'+conv['id']+'"]');expect(detail).to_be_visible(timeout=15000)
    button(detail,'打开同一向导会话').click()
    panel=guide_panel(page);expect(panel.get_by_role('textbox',name='消息',exact=True)).to_be_visible(timeout=15000)
    expect(panel.get_by_test_id('v2r-c6-active-conversation')).to_have_attribute('data-conversation-id',conv['id'],timeout=15000)
    return conv,panel

def select_conversation_ui(page,conv):
    panel=open_existing_guide(page);journal_panel=panel.get_by_test_id('v2r-c6-conversation')
    if journal_panel.get_attribute('open') is None:journal_panel.locator('summary').click()
    journal_panel.get_by_label('选择已有会话').select_option(conv['id'] if conv else '',timeout=15000)
    if conv:expect(journal_panel.get_by_test_id('v2r-c6-active-conversation')).to_have_attribute('data-conversation-id',conv['id'],timeout=15000)
    else:expect(journal_panel.get_by_test_id('v2r-c6-active-conversation')).to_have_count(0)
    return panel

def reopen_conversation_ui(page,conv,origin='guide'):
    root=open_component(page,'conversations',origin=origin)
    detail=root.locator('[data-c6-conversation-id="'+conv['id']+'"]')
    if not detail.is_visible():
        back=root.get_by_role('button',name='返回会话目录',exact=True)
        if back.is_visible():back.click()
        button_=root.locator('[data-c6-conversation-row="'+conv['id']+'"]');expect(button_).to_be_visible(timeout=15000);button_.click()
    expect(detail).to_be_visible(timeout=15000);return root,detail

def conv_detail(page,url,path,conv):return ok(journal(page,url,path,'/conversations/'+conv['id']))

def assert_real_record(detail,question,reply):
    assert len(detail['turns'])==len(detail['summary'])==len(detail['index'])==1,detail
    t=detail['turns'][0];s=detail['summary'][0];idx=detail['index'][0]
    assert t['prompt']==question and t['reply']==reply and t['kind']=='exchange'
    assert s['turnId']==t['id'] and s['classification']=='exchange' and question in s['text'] and reply in s['text']
    assert idx['turnId']==t['id'] and question.casefold() in idx['tokens']
    return t

def memory_from_turn_ui(page,evidence,url,path,detail,turn,kind,text):
    row=detail.locator('[data-c6-turn-id="'+turn['id']+'"]');expect(row).to_be_visible()
    button(row,'手动保留此轮记忆').click();form=detail.get_by_role('form',name='明确保留长期记忆');expect(form).to_be_visible()
    form.get_by_label('记忆分类').select_option(kind);form.get_by_label('记忆内容').fill(text)
    with page.expect_response(response_is('POST',JOURNAL+'/memories')) as saved:button(form,'确认保留记忆').click()
    val=ok(saved.value);assert val['kind']==kind and val['text']==text and val['turnId']==turn['id'] and val['sourceStatus']=='available'
    expect(form).to_have_count(0);evidence.mark('C6_actual_explicit_user_memory_confirmation',memoryId=val['id'],sourceTurn=turn['id'],kind=kind,notLearningProof=True)
    return val

def recall_local_ui(page,evidence,url,path,query,expect_found,*,must=(),forbidden=()):
    panel=open_existing_guide(page);journal_panel=panel.get_by_test_id('v2r-c6-conversation')
    if journal_panel.get_attribute('open') is None:journal_panel.locator('summary').click()
    journal_panel.get_by_label('本地回忆查询').fill(query)
    trigger=journal_panel.get_by_test_id('v2r-c6-recall');expect(trigger).to_be_visible(timeout=15000)
    with page.expect_response(response_is('POST',JOURNAL+'/recall')) as req:trigger.click()
    actual=ok(req.value);assert actual['found'] is expect_found and all(matches_marker(actual,x) for x in must) and all(not matches_marker(actual,x) for x in forbidden),actual
    expect(panel.get_by_text(actual['message'],exact=True)).to_be_visible(timeout=15000)
    evidence.mark('C6_actual_guide_local_recall_no_inference',query=query,found=expect_found,confirmedGoalIds=[r['id'] for r in actual['confirmedGoals']],pendingIds=[r['id'] for r in actual['pendingSuggestions']])
    return actual

def draft_race(page,evidence,url,path,supplier,home,other,old_other):
    # Two actual workbench tabs share only the authorized local workspace.
    # First starts real HTTP call; second performs explicit exclusion/reallow
    # and edits its new recording generation. Late old request and response
    # must not resurrect any raw text or clear the newly saved normal draft.
    conv,panel=new_conversation_ui(page,evidence,url,path,'C6 双窗口草稿记录版本测试','allow')
    panel.get_by_role('textbox',name='消息',exact=True).fill(ABA_SENT)
    old=await_draft(page,url,path,conv,ABA_SENT);assert old['editId']
    n=len(supplier['calls']);supplier['behavior']='hold';supplier['entered'].clear();supplier['release'].clear()
    p2=page.context.new_page();p2.set_default_timeout(9000);p2.on('pageerror',lambda err:evidence.errors.append({'step':evidence.phase,'error':evidence.clean(str(err))}))
    try:
        p2.goto(url,wait_until='domcontentloaded');expect(wb(p2)).to_be_visible(timeout=12000);proof_no_gpu(p2)
        # Prepare legitimate second-tab detail before holding provider.
        _,detail=reopen_conversation_ui(p2,conv)
        with page.expect_response(response_is('POST',GUIDE+'/chat'),timeout=25000) as old_result:
            button(panel,'发送').click();assert supplier['entered'].wait(8),'actual provider did not receive held call'
            with p2.expect_response(response_is('PUT',JOURNAL+'/conversations/'+conv['id'])) as ex:button(detail,'排除此会话').click()
            excluded=ok(ex.value);assert excluded['recording']=='exclude' and excluded['version']==conv['version']+1
            assert draft_state(p2,url,path,excluded)['prompt']==''
            rejected(journal(p2,url,path,'/conversations/'+conv['id']+'/draft','PUT',{'conversationVersion':conv['version'],'expectedRevision':old['revision'],'prompt':ABA_OLD,'editId':old['editId']}),'actual late old PUT while excluded',(403,))
            with p2.expect_response(response_is('PUT',JOURNAL+'/conversations/'+conv['id'])) as al:button(detail,'允许后续本地记录').click()
            new=ok(al.value);assert new['recording']=='allow' and new['version']==excluded['version']+1
            now=draft_state(p2,url,path,new);assert now['prompt']==''
            rejected(journal(p2,url,path,'/conversations/'+conv['id']+'/draft','PUT',{'conversationVersion':conv['version'],'expectedRevision':now['revision'],'prompt':ABA_OLD,'editId':old['editId']}),'old recording ABA with current draft revision still denied',(409,))
            stale=p2.request.post(url+GUIDE+'/chat',headers=session_headers(p2,url),data={**path_query(p2,url,path),'prompt':ABA_OLD,'conversationId':conv['id'],'conversationVersion':conv['version'],'draftEditId':old['editId']})
            rejected(stale,'old send ABA denied before provider',(409,));assert len(supplier['calls'])==n+1
            button(detail,'打开同一向导会话').click();p2_panel=guide_panel(p2)
            expect(p2_panel.get_by_test_id('v2r-c6-active-conversation')).to_have_attribute('data-conversation-id',new['id'])
            p2_panel.get_by_role('textbox',name='消息',exact=True).fill(ABA_NEW);newstate=await_draft(p2,url,path,new,ABA_NEW)
            assert newstate['editId']!=old['editId'] and draft_state(p2,url,path,other)['prompt']==DRAFT_KEEP
            evidence.shot(p2,'actual-C6-new-per-conversation-draft-before-old-provider-reply')
            supplier['release'].set()
        reply=ok(old_result.value);assert not reply.get('conversationTurnId') and not reply.get('draftState')
        assert len(supplier['calls'])==n+1 and not conv_detail(p2,url,path,new)['turns']
        assert draft_state(p2,url,path,new)==newstate and draft_state(p2,url,path,other)['prompt']==DRAFT_KEEP
        proof=private_never_written(p2,home,path,[ABA_SENT,ABA_OLD,DENIED,DENIED_REPLY,TEMP_FAIL])
        browser_private_storage_absent(page,[ABA_SENT,ABA_OLD,DENIED,DENIED_REPLY,TEMP_FAIL])
        expect(p2_panel.get_by_role('textbox',name='消息',exact=True)).to_have_value(ABA_NEW)
        evidence.shot(p2,'actual-C6-new-draft-unchanged-after-late-provider-reply')
        evidence.mark('C6_actual_two_tab_late_old_reply_aba_refused_new_draft_and_other_preserved',taskConversationId=conv['id'],oldVersion=conv['version'],newVersion=new['version'],oneActualHeldProviderCall=True,oldWriteAndOldSendRejected=True,proof=proof,newEditIdentityPreserved=True)
    finally:
        supplier['release'].set();supplier['behavior']='normal';p2.close()

def setup_journal(page,evidence,url,path,supplier,home,fixture):
    before=business_snapshot(page,url,path);panel=c3_enable_native_model(page,evidence,url,path,supplier)
    convA,panel=new_conversation_ui(page,evidence,url,path,'C6 获准保存 Transformer 讨论','allow')
    ordinary_send(page,evidence,url,path,supplier,panel,convA,RAW_A,RAW_REPLY_A)
    detailA=conv_detail(page,url,path,convA);turnA=assert_real_record(detailA,RAW_A,RAW_REPLY_A)
    root,detail=reopen_conversation_ui(page,convA)
    expect(detail).to_contain_text(RAW_A);expect(detail).to_contain_text(RAW_REPLY_A)
    detail.get_by_text(re.compile(r'^自动摘要')).click();expect(detail).to_contain_text('未确认对话')
    detail.get_by_text(re.compile(r'^检索索引')).click();expect(detail).to_contain_text(RAW_A.casefold())
    delete=memory_from_turn_ui(page,evidence,url,path,detail,turnA,'fact',MEM_DELETE)
    keep=memory_from_turn_ui(page,evidence,url,path,detail,turnA,'goal',MEM_KEEP+' Transformer 实践目标')
    suggest=memory_from_turn_ui(page,evidence,url,path,detail,turnA,'suggestion',MEM_PENDING+' 尚未批准自注意力建议')
    evidence.shot(page,'actual-C6-authorized-record-three-layers-and-explicit-memory')
    assert matches_marker(search(page,url,path,RAW_A),RAW_A) and matches_marker(search(page,url,path,MEM_KEEP),MEM_KEEP)
    scan=snapshot_storage(home,path,[RAW_A,RAW_REPLY_A,MEM_DELETE,MEM_KEEP,MEM_PENDING])
    # Logical SQL must contain all three persistent dialogue layers.
    assert all(any(':'+table+':' in x for x in scan[RAW_A]['logical']) for table in ('turns','summaries','search_index')),scan[RAW_A]
    assert scan[MEM_KEEP]['logical'];evidence.mark('C6_real_sqlite_raw_summary_persistent_index_and_explicit_memory',pathsByMarkerHash={sha256(k.encode()).hexdigest():v for k,v in scan.items()})
    # Explicitly permitted independent unsent draft never belongs to another conversation.
    kept_draft,panel=new_conversation_ui(page,evidence,url,path,'C6 独立允许会话草稿','allow')
    panel.get_by_role('textbox',name='消息',exact=True).fill(DRAFT_KEEP)
    old_draft=await_draft(page,url,path,kept_draft,DRAFT_KEEP);assert old_draft['editId']
    convX,panel=new_conversation_ui(page,evidence,url,path,'C6 明确拒存经历','exclude')
    network_at=len(evidence.network);panel.get_by_role('textbox',name='消息',exact=True).fill(DENIED);page.wait_for_timeout(700)
    assert not any(e.get('method')=='PUT' and '/draft' in e.get('path','') for e in evidence.network[network_at:]),evidence.network[network_at:]
    assert draft_state(page,url,path,convX)['prompt']==''
    pre=private_never_written(page,home,path,[DENIED,DENIED_REPLY]);assert draft_state(page,url,path,kept_draft)['prompt']==DRAFT_KEEP
    rejected(journal(page,url,path,'/conversations/'+convX['id']+'/draft','PUT',{'conversationVersion':convX['version'],'expectedRevision':0,'prompt':DENIED,'editId':uuid4().hex}),'excluded draft API refused',(403,))
    evidence.mark('C6_excluded_before_send_after_debounce_never_put_or_store',proof=pre,otherAllowedDraftIntact=True)
    ordinary_send(page,evidence,url,path,supplier,panel,convX,DENIED,DENIED_REPLY)
    x=conv_detail(page,url,path,convX);assert not x['turns'] and not x['summary'] and not x['index']
    rejected(journal(page,url,path,'/memories','POST',dict(conversationId=convX['id'],kind='fact',text=DENIED)),'excluded source cannot create long-term memory',(403,))
    assert not search(page,url,path,DENIED)['turns'] and not search(page,url,path,DENIED)['memories']
    expect(panel.get_by_role('textbox',name='消息',exact=True)).to_have_value('')
    post=private_never_written(page,home,path,[DENIED,DENIED_REPLY])
    assert draft_state(page,url,path,kept_draft)['prompt']==DRAFT_KEEP
    evidence.mark('C6_excluded_success_never_persists_legacy_or_conversation_draft',proof=post,otherAllowedDraftIntact=True)
    evidence.shot(page,'actual-C6-excluded-transient-conversation')
    # Actual temporary failed transport retains its unsent text only in memory.
    panel=select_conversation_ui(page,None);prompt=panel.get_by_role('textbox',name='消息',exact=True);prompt.fill(TEMP_FAIL);page.wait_for_timeout(500)
    supplier['behavior']='fail';n0=len(supplier['calls'])
    with page.expect_response(response_is('POST',GUIDE+'/chat'),timeout=15000) as failed:button(panel,'发送').click()
    assert not failed.value.ok and len(supplier['calls'])==n0+1
    expect(prompt).to_have_value(TEMP_FAIL);proof=private_never_written(page,home,path,[TEMP_FAIL]);supplier['behavior']='normal'
    assert draft_state(page,url,path,kept_draft)['prompt']==DRAFT_KEEP
    evidence.mark('C6_temporary_failed_send_keeps_only_memory',proof=proof,actualProviderCalls=1)
    evidence.shot(page,'actual-C6-temporary-failed-no-persistence')
    draft_race(page,evidence,url,path,supplier,home,kept_draft,old_draft)

    convOld,panel=new_conversation_ui(page,evidence,url,path,'C6 之后明确排除原本已记录的会话','allow')
    ordinary_send(page,evidence,url,path,supplier,panel,convOld,RAW_THEN_EXCLUDE,RAW_THEN_EXCLUDE_REPLY,forbidden=(DENIED,DENIED_REPLY))
    oldTurn=assert_real_record(conv_detail(page,url,path,convOld),RAW_THEN_EXCLUDE,RAW_THEN_EXCLUDE_REPLY)
    _,oldDetail=reopen_conversation_ui(page,convOld)
    with page.expect_response(response_is('PUT',JOURNAL+'/conversations/'+convOld['id'])) as toggled:button(oldDetail,'排除此会话').click()
    assert ok(toggled.value)['recording']=='exclude'
    excluded_old=conv_detail(page,url,path,convOld);assert len(excluded_old['turns'])==1 # retained only in local management until cleanup
    assert not search(page,url,path,RAW_THEN_EXCLUDE)['turns'] and not recall(page,url,path,RAW_THEN_EXCLUDE)['found']
    deniedGrant=journal(page,url,path,'/memory-grant-preview','POST',dict(purpose='C6 deny excluded original',memoryIds=[],turnIds=[oldTurn['id']]))
    rejected(deniedGrant,'excluded old source grant',expected=(403,))
    evidence.mark('C6_actual_record_then_exclude_hides_search_and_does_not_grant_or_delete_until_cleanup',conversationId=convOld['id'],turnId=oldTurn['id'])
    convB,panel=new_conversation_ui(page,evidence,url,path,'C6 新独立会话','allow')
    ordinary_send(page,evidence,url,path,supplier,panel,convB,RAW_B,RAW_REPLY_B,forbidden=(DENIED,DENIED_REPLY,RAW_THEN_EXCLUDE,RAW_THEN_EXCLUDE_REPLY,RAW_A,RAW_REPLY_A,MEM_KEEP,MEM_DELETE))
    turnB=assert_real_record(conv_detail(page,url,path,convB),RAW_B,RAW_REPLY_B)
    n=len(supplier['calls'])
    rec=recall_local_ui(page,evidence,url,path,'上次的目标还有什么没做',True,must=(MEM_KEEP,MEM_PENDING),forbidden=(DENIED,DENIED_REPLY,RAW_A))
    assert [r['id'] for r in rec['confirmedGoals']]==[keep['id']] and [r['id'] for r in rec['pendingSuggestions']]==[suggest['id']]
    unknown=recall_local_ui(page,evidence,url,path,UNKNOWN,False,forbidden=(DENIED,DENIED_REPLY));assert not unknown['turns'] and not unknown['memories']
    assert len(supplier['calls'])==n
    no_business_change(page,evidence,url,path,before,'C6_ordinary_history_memory_and_local_recall_no_business_change')
    return dict(conversationA=convA,turnA=turnA,conversationB=convB,turnB=turnB,excluded=convX,delete=delete,keep=keep,suggest=suggest,excludedOld=convOld,excludedOldTurn=oldTurn,baseline=before,keptDraft=kept_draft)

def manual_cleanup(page,evidence,url,path,supplier,home,j):
    before=business_snapshot(page,url,path);n=len(supplier['calls'])
    # Genuine authorization prepared before deletion; cannot be reused once
    # the selected explicit memory is deleted. Never dispatched to provider.
    grant_req=dict(conversationId=j['conversationB']['id'],purpose='C6 stale authorized memory after clear',memoryIds=[j['delete']['id']],turnIds=[])
    gp=ok(journal(page,url,path,'/memory-grant-preview','POST',grant_req));grant=ok(journal(page,url,path,'/memory-grant-confirm','POST',{**grant_req,'previewToken':gp['previewToken']}))['grantToken']
    root,detail=reopen_conversation_ui(page,j['conversationA']);button(detail,'分层清理此会话').click()
    panel=page.locator('[data-c6-cleanup]');expect(panel).to_be_visible(timeout=15000)
    with page.expect_response(response_is('POST',JOURNAL+'/cleanup-preview')) as planned:button(panel,'预览分层清理影响').click()
    p=ok(planned.value);assert p['turnCount']==p['summaryCount']==p['indexCount']==1 and p['conversationIds']==[j['conversationA']['id']]
    expected={j[k]['id'] for k in ('delete','keep','suggest')};assert {x['id'] for x in p['memories']}==expected
    assert matches_marker(search(page,url,path,RAW_A),RAW_A) and len(supplier['calls'])==n
    no_business_change(page,evidence,url,path,before,'C6_cleanup_actual_preview_zero_write')
    review=panel.locator('[data-c6-cleanup-preview]');expect(review).to_be_visible()
    for k in ('delete','keep','suggest'):expect(review.locator('[data-c6-clean-memory="'+j[k]['id']+'"]').get_by_role('checkbox')).not_to_be_checked()
    review.locator('[data-c6-clean-memory="'+j['delete']['id']+'"]').get_by_role('checkbox').check()
    evidence.shot(page,'actual-C6-cleanup-one-selected-two-retained-preview')
    page.set_viewport_size(MOBILE);no_overflow(page,panel);evidence.shot(page,'actual-C6-cleanup-mobile');page.set_viewport_size(SIZE)
    with page.expect_response(response_is('POST',JOURNAL+'/cleanup-confirm')) as applied:button(review,'确认分层清理').click()
    r=ok(applied.value);assert r['deletedTurns']==r['deletedSummaries']==r['deletedIndexes']==1
    assert r['deletedMemoryIds']==[j['delete']['id']] and set(r['retainedMemoryIds'])=={j[k]['id'] for k in ('keep','suggest')}
    expect(panel.locator('[data-c6-cleanup-receipt]')).to_be_visible();evidence.shot(page,'actual-C6-cleanup-actual-delete-receipt')
    clean=conv_detail(page,url,path,j['conversationA']);assert not clean['turns'] and not clean['summary'] and not clean['index']
    kept=memories(page,url,path);assert not any(m['id']==j['delete']['id'] for m in kept)
    for k in ('keep','suggest'):
        item=find_row(kept,j[k]['id']);assert item['sourceStatus']=='source-cleared' and item['text']==j[k]['text']
    for m in (RAW_A,RAW_REPLY_A,MEM_DELETE):assert not search(page,url,path,m)['turns'] and not search(page,url,path,m)['memories']
    assert matches_marker(search(page,url,path,RAW_B),RAW_B)
    response=page.request.post(url+GUIDE+'/chat',headers=session_headers(page,url),data={**path_query(page,url,path),'prompt':grant_req['purpose'],'conversationId':grant_req['conversationId'],'conversationVersion':j['conversationB']['version'],'memoryGrant':grant})
    rejected(response,'cleaned source stale memory grant',expected=(403,409))
    scan=assert_absent_storage(home,path,[RAW_A,RAW_REPLY_A,MEM_DELETE,DENIED,DENIED_REPLY]);evidence.mark('C6_actual_deleted_source_summary_index_and_one_memory_logically_absent',deletedMemoryId=j['delete']['id'],retainedMemoryIds=r['retainedMemoryIds'],sqlScan=scan,otherConversationRetained=True)
    assert len(supplier['calls'])==n;no_business_change(page,evidence,url,path,before,'C6_cleanup_never_deletes_knowledge_plan_or_verification')
    button(panel,'返回本地记忆管理').click()
    return r

def persona_and_due_setup(page,evidence,url,path,supplier,home,j):
    conv,panel=new_conversation_ui(page,evidence,url,path,'C6 周期清理实际历史','allow')
    ordinary_send(page,evidence,url,path,supplier,panel,conv,RAW_DUE,RAW_DUE_REPLY,forbidden=(DENIED,DENIED_REPLY,RAW_A,RAW_REPLY_A,MEM_DELETE))
    turn=assert_real_record(conv_detail(page,url,path,conv),RAW_DUE,RAW_DUE_REPLY)
    _,detail=reopen_conversation_ui(page,conv)
    due=memory_from_turn_ui(page,evidence,url,path,detail,turn,'fact',MEM_DUE)
    prefs=open_component(page,'persona');old=journal_state(page,url,path)
    prefs.get_by_label('到期清理周期（天，留空表示永久）').fill('1')
    before=business_snapshot(page,url,path);n=len(supplier['calls'])
    with page.expect_response(response_is('PUT',JOURNAL+'/settings')) as saved:button(prefs,'保存表达与保留设置').click()
    result=ok(saved.value);assert result['revision']==old['revision']+1 and result['name']==old['name'] and result['style']==old['style'] and result['retentionDays']==1
    assert len(supplier['calls'])==n;no_business_change(page,evidence,url,path,before,'C6_persona_retention_setting_not_authority_or_learning')
    evidence.shot(page,'actual-C6-persona-and-retention-explicit-settings')
    # Before advancing isolated clock a genuine due check must be a no-op.
    with page.expect_response(response_is('POST',JOURNAL+'/cleanup-due')) as due_check:button(prefs,'立即检查已到期原文').click()
    d=ok(due_check.value);assert d['deletedTurns']==d['deletedSummaries']==d['deletedIndexes']==0
    j.update(due=due,dueConv=conv,dueTurn=turn,retentionSettings=result)
    return j

def task_ui(page,id,kind,origin='guide'):
    root=open_component(page,'tasks',origin=origin)
    detail=root.locator('[data-c6-task-id="'+id+'"][data-c6-task-kind="'+kind+'"]')
    if not detail.is_visible():
        back=root.get_by_role('button',name='返回全部任务',exact=True)
        if back.is_visible():back.click()
        row=root.locator('[data-c6-task-row="'+id+'"][data-c6-task-kind="'+kind+'"]');expect(row).to_be_visible(timeout=15000);row.click()
    expect(detail).to_be_visible(timeout=15000);return root,detail

def task_detail(page,url,path,id,kind):
    val=ok(journal(page,url,path,'/tasks/'+kind+'/'+id));return val['task'] if 'task' in val else val

def pause_task_ui(page,evidence,url,path,id,kind,origin='core'):
    root,detail=task_ui(page,id,kind,origin)
    button(detail,'暂停任务').click()
    with page.expect_response(response_is('POST',JOURNAL+'/tasks/'+kind+'/'+id+'/pause')) as paused:button(detail,'确认暂停任务').click()
    v=ok(paused.value);row=v.get('task',v);assert row['id']==id and row['kind']==kind and row['status']=='paused'
    expect(detail).to_have_attribute('data-c6-task-status','paused',timeout=15000)
    evidence.shot(page,'actual-C6-paused-'+kind);return row

def task_fixture_and_pause(page,evidence,url,path,supplier,f):
    # Existing C3 approved fixture and unapproved draft already real. The C4
    # and running C5 analysis are actual server tasks, not synthetic rows in
    # the new directory. Future restart must retain identity and checkpoint.
    before=business_snapshot(page,url,path)
    pending=f['pending'];assert task_row(page,url,path,p_id(pending))['status']=='pending'
    c4draft=dict(mode='domain',title='C6 未批准课程域',galaxyName=f['galaxy']['name'],galaxyId=f['galaxy']['id'],planetName=f['planet']['name'],planetId=f['planet']['id'],visualType='temperate-coast',knowledge=[dict(id='local-c6-pending',name='仅候选课程知识',definition='C6 合成待审候选')],relations=[])
    c4plan=ok(c4_api(page,url,path,'/preview','POST',c4draft));assert not c4plan['blocking']
    no_business_change(page,evidence,url,path,before,'C6_actual_C4_unconfirmed_fixture_zero_write')
    approved=task_row(page,url,path,p_id(f['approved']));assert approved['status']=='committed' and f['approvedReceipt']['changeId'] in approved['receiptIds']
    # Open the actual same persisted pending task first in Guide, then Core.
    r,detail=task_ui(page,p_id(pending),'approval','guide');expect(detail).to_have_attribute('data-c6-task-status','pending')
    evidence.shot(page,'actual-C6-guide-pending-stable-task-id');page.keyboard.press('Escape')
    if guide_panel(page).is_visible():page.keyboard.press('Escape')
    r,detail=task_ui(page,p_id(pending),'approval','core');expect(detail).to_have_attribute('data-c6-task-status','pending')
    page.set_viewport_size(MOBILE);no_overflow(page,r);evidence.shot(page,'actual-C6-core-same-stable-task-id-mobile');page.set_viewport_size(SIZE)
    a_pause=pause_task_ui(page,evidence,url,path,p_id(pending),'approval','core')
    # Original approved receipt remains a real immutable recorded fact.
    c4pause=pause_task_ui(page,evidence,url,path,c4_id(c4plan),'domain','core')
    stale_apply(page,url,path,pending,'C6_old_C3_confirmation_after_pause',evidence)
    rejected(c4_api(page,url,path,'/'+c4_id(c4plan)+'/confirm','POST',{'version':c4_ver(c4plan),'requestKey':uuid4().hex}),'C6 old C4 approval after pause')
    panel=open_existing_guide(page);access=access_panel(panel);scope=create_task_ui(page,access,url,path,'C6父任务限定范围',[f['galaxy']],40,200000)
    source_fragment=fragment(f['note'],C6_SOURCE)
    af=dict(domains=[(f['galaxy'],f['planet']),(f['galaxy'],f['planet'])],notes={'a':dict(note=f['note'],fragment=source_fragment,text=C6_SOURCE,planet=f['planet'])})
    b1=branch(af,'branch-1','已完成章节','只分析已授权Transformer片段',('a',),MODEL_A)
    b2=branch(af,'branch-2','待完成章节','实际暂停后继续此章节',('a',),MODEL_A)
    req=analysis_request(scope,af,'chapters',[b1,b2],'C6 真实两章节任务等待暂停',concurrent=2,calls=6,outputs=300,timeout=15)
    out1=[item('chapter-ready','knowledge','已生成但未批准的知识','C6 合成只读候选',af,('a',),level='concept'),
          item('chapter-bound','knowledge','Transformer 实践','C6 已有绑定的测试候选',af,('a',),level='concept')]
    out2=[item('chapter-late','knowledge','暂停后的迟到项不应进入','本次暂停',af,('a',),level='concept')]
    proto=BranchProtocol(supplier,af,{'branch-1':out1,'branch-2':out2},behavior={'branch-2':'hold'},barrier_parties=2)
    n=len(supplier['calls']);p=ok(c5_api(page,url,path,'/preview',payload=req));assert len(supplier['calls'])==n
    proto.attach();started=ok(c5_api(page,url,path,'/start',payload={'previewToken':p['previewToken']}))
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
        live=analysis_task(page,url,path,started['id']);b={x['id']:x for x in live['branches']}
        if b['branch-1']['status']=='ready' and b['branch-2']['status']=='running':break
        page.wait_for_timeout(100)
    else:raise AssertionError(('actual first branch did not finish while second held',live))
    assert proto.active==1 and proto.peak==2
    assert len(live['items'])==2 and {i['title'] for i in live['items']}=={'已生成但未批准的知识','Transformer 实践'} and next(i for i in live['items'] if i['title']=='Transformer 实践')['binding']==f['note']['id']
    # Pause the genuine in-flight second branch using the unified task UI.
    ap=pause_task_ui(page,evidence,url,path,started['id'],'analysis','guide');proto.released.set()
    deadline=time.monotonic()+5
    while proto.active and time.monotonic()<deadline:page.wait_for_timeout(100)
    page.wait_for_timeout(300);late=analysis_task(page,url,path,started['id'])
    assert late['status']=='paused' and not any(x['title']=='暂停后的迟到项不应进入' for x in late['items'])
    assert not late['items'] and not matches_marker(late,'已生成但未批准的知识')
    assert {x['id'] for x in late['candidateStructure']}=={x['id'] for x in live['items']}
    assert late['candidateStructure']==live['candidateStructure'] and late['provenance']==live['provenance']
    assert late['checkpoint']['completedBranchIds']==['branch-1'] and late['checkpoint']['remainingBranchIds']==['branch-2']
    assert next(b for b in late['branches'] if b['id']=='branch-2')['candidateIds']==[]
    (evidence.output/'pause-safe-checkpoint.json').write_text(json.dumps({'readyIds':[x['id'] for x in live['items']],'checkpoint':late['checkpoint'],'candidateStructure':late['candidateStructure'],'provenance':late['provenance'],'lateItems':late['items']},ensure_ascii=False,indent=2),'utf8')
    assert len(supplier['calls'])-n==3 and len(proto.receipts)==1
    assert all(KEEP_NOTE not in dump(x) for x in supplier['raw'][n:])
    supplier['behavior']='normal';no_business_change(page,evidence,url,path,before,'C6_pause_all_three_real_tasks_and_late_reply_no_business_write')
    evidence.mark('C6_real_C5_pause_checkpoint_ready_branch_retained_late_branch_rejected',taskId=started['id'],actualProvider=proto.record(),savedCheckpoint=ap.get('checkpoint'),sameReadyCandidateIds=[x['id'] for x in late['candidateStructure']],rawModelProseNotRestored=True,oldScope=scope['id'])
    # Actual native C4 proposal recorded in an independently allowed
    # conversation; periodic cleanup later must remove its still-unapproved
    # private draft content, retaining only generic task provenance.
    linked_conv,guide=new_conversation_ui(page,evidence,url,path,'C6 周期清理关联实际候选','allow')
    grant=page.request.post(url+CHANGES+'/scope-grant',headers=session_headers(page,url),data={**path_query(page,url,path),'scopeId':scope['id'],'actions':['domain'],'allowed':True})
    assert grant.ok,grant.status
    from c4_browser import native_responder
    linked_draft=dict(mode='domain',title=RAW_LINKED_TASK,galaxyName=f['galaxy']['name'],galaxyId=f['galaxy']['id'],planetName=f['planet']['name'],planetId=f['planet']['id'],visualType='temperate-coast',knowledge=[dict(id='linked-pending',name='C6 未获批准的历史私人候选',definition=RAW_LINKED_TASK)],relations=[])
    call_id=native_responder(supplier,linked_draft);n0=len(supplier['calls'])
    result=ok(page.request.post(url+GUIDE+'/chat',headers=session_headers(page,url),data={**path_query(page,url,path),'prompt':RAW_LINKED_TASK,'conversationId':linked_conv['id'],'conversationVersion':linked_conv['version'],'scopeId':scope['id'],'skillId':'builtin:domain','skillVersion':1,'domainMode':'domain'}))
    assert len(supplier['calls'])==n0+2 and result.get('conversationTurnId') and result.get('domainProposal')
    linked=result['domainProposal'];lt=conv_detail(page,url,path,linked_conv)['turns']
    assert len(lt)==1 and lt[0]['kind']=='candidate' and lt[0]['proposalId']==c4_id(linked)
    assert task_row(page,url,path,c4_id(linked))['status']=='pending'
    evidence.mark('C6_actual_linked_native_candidate_recorded_not_formal',conversationId=linked_conv['id'],turnId=lt[0]['id'],candidateId=c4_id(linked),nativeReceipt=call_id)
    supplier['behavior']='normal';no_business_change(page,evidence,url,path,before,'C6_actual_linked_private_candidate_never_formal')
    # Real unsent draft, deliberately unrelated to journal memory; must stay
    # same-instance only and never become a formal task/exchange.
    panel=open_existing_guide(page);prompt=panel.get_by_role('textbox',name='消息',exact=True);prompt.fill(DRAFT)
    expect(prompt).to_have_value(DRAFT);n=len(supplier['calls'])
    # Real UI debounce persistence was already a previous gate; wait for the
    # actual server/local instance draft on the same workbench, not a setter.
    page.wait_for_timeout(700)
    # The test deliberately invoked a native C4 fixture through another
    # actual API caller, which can advance the conversation draft revision.
    # Honor the real CAS warning and explicitly confirm retry, as a user can.
    retry=panel.get_by_role('button',name='重试保存草稿',exact=True)
    if retry.is_visible():
        expect(panel).to_contain_text('草稿版本冲突');retry.click()
    assert len(supplier['calls'])==n and await_draft(page,url,path,linked_conv,DRAFT)['prompt']==DRAFT and guide_api(page,url,path,'state')['prompt']==''
    evidence.shot(page,'actual-C6-draft-before-same-instance-restart')
    return dict(approval=a_pause,domain=c4pause,analysis=ap,approved=approved,c4plan=c4plan,scope=scope,analysisFixture=af,analysisRequest=req,remainingBranch=b2,analysisId=started['id'],readyCandidate=next(i for i in late['candidateStructure'] if not i.get('binding')),boundCandidate=next(i for i in late['candidateStructure'] if i.get('binding')==f['note']['id']),oldC5=late,linkedConv=linked_conv,linkedPlan=linked)

def restore_tasks(page,evidence,url,path,supplier,f,t,session_before):
    session=ok(page.request.get(url+'/api/session'));assert session['workspaceId']==session_before['workspaceId'] and session['profileInstanceId']==session_before['profileInstanceId']
    before=business_snapshot(page,url,path);n=len(supplier['calls'])
    panel=select_conversation_ui(page,t['linkedConv']);expect(panel.get_by_role('textbox',name='消息',exact=True)).to_have_value(DRAFT,timeout=15000)
    assert draft_state(page,url,path,t['linkedConv'])['prompt']==DRAFT and guide_api(page,url,path,'state')['prompt']==''
    assert len(supplier['calls'])==n;proof_no_gpu(page);evidence.shot(page,'actual-C6-same-instance-server-restart-guide-draft-exact')
    # Same directory from independent entrances, no provider replay.
    approved=task_row(page,url,path,p_id(f['approved']));assert approved['status']=='committed' and approved['receiptIds']==t['approved']['receiptIds']
    for kind,key in (('approval','approval'),('domain','domain'),('analysis','analysis')):
        old=t[key];row=task_row(page,url,path,old['id']);assert row['status']=='paused' and row['id']==old['id'] and row['requiresReapproval'] and row['receiptIds']==old['receiptIds'],row
        assert row['checkpoint'] and row['candidateCount']==old['candidateCount']
        _,detail=task_ui(page,row['id'],kind,'guide');expect(detail).to_have_attribute('data-c6-task-status','paused');expect(detail).to_contain_text('须重新审批')
    proof_no_gpu(page);assert len(supplier['calls'])==n
    rejected(journal(page,url,path,'/tasks/approval/'+approved['id']+'/resume','POST',dict(version=approved['version'])),'already committed cannot resume',expected=(409,))
    no_business_change(page,evidence,url,path,before,'C6_same_instance_tasks_checkpoints_receipts_draft_and_no_replay')
    # Old C3/C4 approvals must be rejected; restoration presents new version
    # and selected closure without committing, independently of C5 resume.
    stale_apply(page,url,path,f['pending'],'C6_restart_old_C3_approval_rejected',evidence)
    rejected(c4_api(page,url,path,'/'+c4_id(t['c4plan'])+'/confirm','POST',{'version':c4_ver(t['c4plan']),'requestKey':uuid4().hex}),'C6 restart old C4 approval')
    for kind,tid in [('approval',t['approval']['id']),('domain',t['domain']['id'])]:
        row=task_row(page,url,path,tid);_,detail=task_ui(page,tid,kind,'guide')
        endpoint=JOURNAL+'/tasks/'+kind+'/'+tid+'/resume'
        with page.expect_response(response_is('POST',endpoint)) as resumed:button(detail,'恢复前重新校验').click()
        reply=ok(resumed.value);assert reply['task']['id']==tid and reply['task']['version']>row['version'] and reply['task']['status']=='pending'
        assert reply['task']['requiresReapproval'] and reply['preview']['proposalId']==tid
        central=page.get_by_test_id('v2r-approval-drawer' if kind=='approval' else 'v2r-domain-drawer');expect(central).to_be_visible(timeout=15000)
        evidence.shot(page,'actual-C6-resumed-'+kind+'-same-id-new-preview-no-confirm')
        page.keyboard.press('Escape');expect(central).not_to_be_visible(timeout=15000)
        assert len(supplier['calls'])==n
    no_business_change(page,evidence,url,path,before,'C6_revalidated_C3_C4_same_id_new_version_without_user_approval')
    # C5 evidence pointer is not a grant, even after restart. Actual new
    # scope must explicitly be established; it may resolve exact fragment.
    paused=task_row(page,url,path,t['analysisId']);refs=paused['sourceRefs'];assert refs
    ref=next(r for r in refs if r.get('itemId')==t['readyCandidate']['id'])
    fields={k:ref[k] for k in ('itemId','noteId','sourceVersion','offset','length')}
    old_response=c5_api(page,url,path,'/tasks/'+t['analysisId']+'/evidence',payload={**fields,'scopeId':t['scope']['id']})
    rejected(old_response,'old scope cannot resurrect raw evidence')
    rejected(c5_api(page,url,path,'/tasks/'+t['analysisId']+'/restore-structure',payload={'scopeId':t['scope']['id']}),'old scope cannot reopen historic candidate structure')
    rejected(journal(page,url,path,'/tasks/analysis/'+t['analysisId']+'/resume','POST',{'version':paused['version']}),'analysis resume needs fresh actual preview')
    panel=open_existing_guide(page);access=access_panel(panel);fresh=create_task_ui(page,access,url,path,'C6 重启后明确的新范围',[f['galaxy']],30,150000)
    context_read=ok(c5_api(page,url,path,'/tasks/'+t['analysisId']+'/evidence',payload={**fields,'scopeId':fresh['id']}));assert context_read['excerpt']==C6_SOURCE and all(context_read[k]==fields[k] for k in ('noteId','sourceVersion','offset','length'))
    assert len(supplier['calls'])==n and KEEP_NOTE not in context_read['excerpt']
    history=ok(c5_api(page,url,path,'/tasks/'+t['analysisId']+'/restore-structure',payload={'scopeId':fresh['id']}))
    safe_row=find_row(history['candidateStructure'],t['readyCandidate']['id'])
    assert history['taskId']==t['analysisId'] and history['requiresReapproval'] and safe_row['requiresReapproval']
    assert safe_row['availability']=='requires-reanalysis' and 'resolvedTitle' not in safe_row and 'title' not in safe_row and 'reason' not in safe_row
    assert safe_row['branchId']=='branch-1' and len(supplier['calls'])==n
    (evidence.output/'fresh-restored-safe-topology.json').write_text(json.dumps(history,ensure_ascii=False,indent=2),'utf8')
    evidence.mark('C6_history_pointer_requires_current_scope_real_exact_fragment',oldScopeDenied=True,newScope=fresh['id'],oldItem=ref['itemId'],excerptSha=sha256(context_read['excerpt'].encode()).hexdigest(),externalCalls=0)
    # Actual UI safe topology; old, narrow and valid fresh scopes.
    _,detail=task_ui(page,t['analysisId'],'analysis','guide')
    topology=detail.locator('[data-c6-candidate-structure]');topology.locator('summary').click()
    scope_input=topology.get_by_label('新明确授权的父任务范围 ID')
    verify=button(topology,'按当前新授权核对候选结构')
    scope_input.fill(t['scope']['id']);expect(verify).to_be_disabled()
    narrow=ok(page.request.post(url+'/api/v2/guide/scopes',headers=session_headers(page,url),data={**path_query(page,url,path),'label':'C6 合成受限另一原件','galaxyIds':[f['galaxy']['id']],'noteIds':[f['other']['id']],'maxCalls':2,'maxInputChars':12000}))
    assert narrow['noteIds']==[f['other']['id']]
    scope_input.fill(narrow['id'])
    endpoint=ANALYSIS+'/tasks/'+t['analysisId']+'/restore-structure'
    with page.expect_response(response_is('POST',endpoint)) as limited:verify.click()
    limited_rows=ok(limited.value)['candidateStructure']
    assert all(x['availability']=='source-unavailable' and x['status']=='invalidated' and not x.get('resolvedTitle') for x in limited_rows)
    for x in limited_rows:
        node=topology.locator('[data-c6-structure-id="'+x['id']+'"]');expect(node).to_have_attribute('data-c6-structure-availability','source-unavailable');expect(node).not_to_contain_text('Transformer 实践');expect(node).not_to_contain_text('已生成但未批准的知识')
    evidence.shot(page,'actual-C6-historical-structure-restricted-no-generated-title')
    scope_input.fill(fresh['id'])
    with page.expect_response(response_is('POST',endpoint)) as authorized:verify.click()
    authorized_rows=ok(authorized.value)['candidateStructure']
    bound=find_row(authorized_rows,t['boundCandidate']['id']);unbound=find_row(authorized_rows,t['readyCandidate']['id'])
    assert bound['availability']=='current-source' and bound['resolvedTitle']=='Transformer 实践' and bound['binding']==f['note']['id']
    assert unbound['availability']=='requires-reanalysis' and not unbound.get('resolvedTitle')
    x=topology.locator('[data-c6-structure-id="'+bound['id']+'"]');expect(x).to_have_attribute('data-c6-structure-availability','current-source');expect(x).to_contain_text('Transformer 实践')
    x=topology.locator('[data-c6-structure-id="'+unbound['id']+'"]');expect(x).to_have_attribute('data-c6-structure-availability','requires-reanalysis');expect(x).not_to_contain_text('已生成但未批准的知识')
    assert len(supplier['calls'])==n;no_business_change(page,evidence,url,path,before,'C6_actual_UI_fresh_structure_known_binding_only_no_write')
    evidence.shot(page,'actual-C6-historical-structure-authorized-real-title-unbound-needs-reanalysis')
    evidence.mark('C6_actual_historic_structure_new_scope_only',oldScopeDisabled=True,restrictedSourcesUnavailable=True,canonicalNoteId=f['note']['id'],knownCandidateId=bound['id'],unknownCandidateId=unbound['id'],noProvider=True,noOldGeneratedTitle=True)
    # Real journal task resume opens C5 restore editor, already-completed
    # branch is not submitted again; fresh exact preview then user confirms.
    _,detail=task_ui(page,t['analysisId'],'analysis','guide');button(detail,'恢复前重新校验').click()
    drawer=page.get_by_test_id('v2r-analysis-drawer');expect(drawer).to_be_visible(timeout=15000)
    editor=drawer.locator('[data-c5-editor]');expect(editor).to_be_visible(timeout=15000)
    scope_label=editor.locator('[data-c5-scope-id]')
    try:expect(scope_label).to_have_attribute('data-c5-scope-id',fresh['id'],timeout=2500)
    except AssertionError:
        if scope_label.is_visible():button(editor,'重新选择范围').click()
        editor.get_by_label('范围方式').select_option('use');editor.get_by_label('已有任务 ID').fill(fresh['id']);button(editor,'核验已有范围').click()
    expect(scope_label).to_have_attribute('data-c5-scope-id',fresh['id'],timeout=15000)
    remaining=t['remainingBranch'];expect(editor.locator('[data-c5-branch-draft]')).to_have_count(1);expect(editor.locator('[data-c5-branch-draft="'+remaining['id']+'"]')).to_be_visible()
    editor.get_by_label('主题 / 碎片说明').fill('C6 仅恢复未完成第二章节的新授权')
    from c5_browser import set_branch_ui
    set_branch_ui(editor,remaining,1,t['analysisFixture'])
    for label,value in (('并发上限',1),('总调用上限',2),('总输入字符上限',150000),('总输出 Token 上限',200),('每分支超时秒数',6)):
        editor.get_by_label(label).fill(str(value))
    with page.expect_response(response_is('POST',ANALYSIS+'/preview'),timeout=25000) as previewed:button(editor,'预览分析任务与发送片段').click()
    preview_=ok(previewed.value);req=previewed.value.request.post_data_json
    assert req['scopeId']==fresh['id'] and [x['id'] for x in req['branches']]==['branch-2'] and req['branches'][0]['fragments']==remaining['fragments']
    assert len(supplier['calls'])==n and preview_['previewToken'];no_business_change(page,evidence,url,path,before,'C6_resume_fresh_preview_zero_provider_and_business_write')
    lp=BranchProtocol(supplier,t['analysisFixture'],{'branch-2':[item('chapter-resumed','knowledge','新授权恢复后仍为候选','C6 第二章节只读',t['analysisFixture'],('a',),level='concept')]}).attach()
    with page.expect_response(response_is('POST',JOURNAL+'/tasks/analysis/'+t['analysisId']+'/resume'),timeout=25000) as started:button(drawer,'确认恢复剩余分支').click()
    result=ok(started.value);assert result['task']['id']==t['analysisId'] and result['task']['version']>paused['version']
    finished=wait_task(page,url,path,t['analysisId']);assert finished['status']=='ready' and finished['scopeId']==fresh['id']
    assert t['readyCandidate']['id'] in {r['id'] for r in finished['candidateStructure']} and t['readyCandidate']['id'] not in {r['id'] for r in finished['items']} and any(x['title']=='新授权恢复后仍为候选' for x in finished['items'])
    assert len(supplier['calls'])-n==2 and lp.record()['callsByBranch']=={'branch-2':2} and len(lp.receipts)==1
    assert all(KEEP_NOTE not in dump(x) for x in supplier['raw'][n:])
    supplier['behavior']='normal';no_business_change(page,evidence,url,path,before,'C6_resumed_analysis_only_remaining_branch_and_still_no_formal_write')
    evidence.shot(page,'actual-C6-resumed-analysis-same-id-ready-branch-retained');evidence.mark('C6_actual_new_scope_resume_remaining_only',taskId=t['analysisId'],newScope=fresh['id'],oldReadyId=t['readyCandidate']['id'],newNativeCalls=2,readyBranchNotReplayed=True)
    # Verify real nested return with actual request delayed, never substituted.
    held=[];pattern='**'+JOURNAL+'/tasks/analysis/'+t['analysisId']+'?*'
    page.route(pattern,lambda route:held.append(route))
    try:
        page.keyboard.press('Escape');expect(drawer).not_to_be_visible(timeout=15000)
        hub=page.locator('[data-c6-memory-flow]');expect(hub).to_be_visible(timeout=15000)
        current=hub.locator('[data-c6-task-id="'+t['analysisId']+'"]')
        expect(current).to_be_visible(timeout=15000)
        until=time.monotonic()+5
        while not held and time.monotonic()<until:page.wait_for_timeout(50)
        assert held,'nested Escape did not trigger current task reload'
        expect(current).to_have_attribute('aria-busy','true')
        old_resume=current.get_by_role('button',name='恢复前重新校验',exact=True)
        if old_resume.count():expect(old_resume).to_be_disabled()
        for label in ('打开同一任务与审阅','暂停任务','取消任务'):
            action=current.get_by_role('button',name=label,exact=True)
            if action.count():expect(action).to_be_disabled()
        evidence.shot(page,'actual-C6-nested-return-stale-actions-locked-before-real-GET')
    finally:
        # Continue a real request before removing its Playwright route. Some
        # browser focus changes can cancel an already-held earlier request.
        for r in held:
            try:r.continue_()
            except Exception as e:
                if 'Route is already handled' not in str(e):raise
        page.unroute(pattern)
    expected=task_row(page,url,path,t['analysisId']);assert expected['status']=='pending' and expected['version']==finished['version']
    expect(current).to_have_attribute('data-c6-task-version',str(expected['version']),timeout=15000);expect(current).to_have_attribute('data-c6-task-status','pending',timeout=15000);expect(current).to_have_attribute('aria-busy','false')
    expect(current.get_by_role('button',name='恢复前重新校验',exact=True)).to_have_count(0)
    evidence.shot(page,'actual-C6-nested-return-same-task-current-version-and-status')
    evidence.mark('C6_R08_same_nested_return_actual_latest_version_no_stale_actions',taskId=t['analysisId'],oldPausedVersion=paused['version'],newVersion=expected['version'],realGETHeldThenReleased=True,staleActionsDisabled=True,currentStatus='pending')
    t.update(freshScope=fresh,resumed=finished)
    return t

def opaque_guide_material(panel):
    actual=panel.evaluate('''e=>{const c=getComputedStyle(e),p=e.querySelector('.guide-compose'),q=p&&getComputedStyle(p);return {panel:{image:c.backgroundImage,color:c.backgroundColor,backdrop:c.backdropFilter,opacity:c.opacity},composer:q?{image:q.backgroundImage,color:q.backgroundColor,backdrop:q.backdropFilter,opacity:q.opacity,position:q.position}:null}}''')
    for k in ('panel','composer'):
        a=actual[k];assert a and a['backdrop']=='none' and float(a['opacity'])==1,actual
        # Opaque gradient has fully opaque stops, plain low-transparency
        # surface has an opaque computed RGB base. No alpha through viewport.
        if a['image']!='none':
            assert 'gradient(' in a['image'] and 'rgba(' not in a['image'] and 'transparent' not in a['image'],actual
        else:assert a['color'].startswith('rgb('),actual
    return actual

def actionable_rect(btn,panel):
    btn.scroll_into_view_if_needed();expect(btn).to_be_in_viewport(ratio=1)
    real=btn.evaluate('''e=>{const r=e.getBoundingClientRect(),dock=e.closest('.v2r-panel').querySelector('.guide-compose'),d=dock.getBoundingClientRect(),dx=Math.min(8,r.width/4),dy=Math.min(8,r.height/4),p=[[r.x+r.width/2,r.y+r.height/2],[r.left+dx,r.top+dy],[r.right-dx,r.bottom-dy]];return {rect:{x:r.x,y:r.y,w:r.width,h:r.height},viewport:{w:innerWidth,h:innerHeight},hits:p.map(([x,y])=>{const t=document.elementFromPoint(x,y);return t===e||e.contains(t)}),composerOverlap:Math.max(0,Math.min(r.right,d.right)-Math.max(r.left,d.left))*Math.max(0,Math.min(r.bottom,d.bottom)-Math.max(r.top,d.top)),composerPosition:getComputedStyle(dock).position}}''')
    assert all(real['hits']) and real['composerOverlap']==0 and real['composerPosition']=='static',real
    return real

def persona_after_restart(page,evidence,url,path,supplier,home,j):
    # Name and expression are changed only after the actual same-instance
    # restart, then earlier refused/cleared experience still cannot return.
    before=business_snapshot(page,url,path);n=len(supplier['calls']);prefs=open_component(page,'persona');old=journal_state(page,url,path)
    prefs.get_by_label('向导名称').fill(NAME_NEW);prefs.get_by_label('交流风格').fill(STYLE_NEW)
    with page.expect_response(response_is('PUT',JOURNAL+'/settings')) as saved:button(prefs,'保存表达与保留设置').click()
    val=ok(saved.value);assert val['name']==NAME_NEW and val['style']==STYLE_NEW and val['revision']==old['revision']+1 and val['retentionDays']==1
    j['persona']=val
    # Same real workbench Guide and local history; recall neither guesses nor
    # sends unapproved material. Re-open the permitted original B conversation.
    _,detail=reopen_conversation_ui(page,j['conversationB']);button(detail,'打开同一向导会话').click()
    panel=guide_panel(page);expect(panel.get_by_test_id('v2r-c6-active-conversation')).to_have_attribute('data-conversation-id',j['conversationB']['id'])
    rec=recall_local_ui(page,evidence,url,path,'上次的目标还有什么没做',True,must=(MEM_KEEP,MEM_PENDING),forbidden=(DENIED,DENIED_REPLY,RAW_A,RAW_REPLY_A,MEM_DELETE,RAW_THEN_EXCLUDE))
    assert [x['id'] for x in rec['confirmedGoals']]==[j['keep']['id']]
    # Verify ordinary language from the actual composer is routed to local
    # recall, not to a provider or an invented old conversation.
    prompt=panel.get_by_role('textbox',name='消息',exact=True);prompt.fill('上次定了什么学习目标，还有什么没做')
    with page.expect_response(response_is('POST',JOURNAL+'/recall'),timeout=15000) as natural:button(panel,'发送').click()
    actual_natural=ok(natural.value);assert actual_natural['found'] and matches_marker(actual_natural,MEM_KEEP) and matches_marker(actual_natural,MEM_PENDING) and not matches_marker(actual_natural,DENIED)
    assert len(supplier['calls'])==n;expect(panel).to_contain_text('来源已清理')
    evidence.mark('C6_actual_natural_language_recall_routes_local_after_persona_change',zeroProviderCalls=True,sourceClearedLabel=True)
    for unknown in (DENIED,RAW_A,MEM_DELETE,RAW_THEN_EXCLUDE):
        result=recall_local_ui(page,evidence,url,path,unknown,False);assert not result['turns'] and not result['memories']
    assert len(supplier['calls'])==n
    # Raw unapproved memories are not accepted simply by changing persona.
    raw_bypass=page.request.post(url+GUIDE+'/chat',headers=session_headers(page,url),data={**path_query(page,url,path),'prompt':PROMPT_NEW,'conversationId':j['conversationB']['id'],'conversationVersion':j['conversationB']['version'],'memories':[DENIED]})
    rejected(raw_bypass,'persona does not allow raw historical memory injection',(403,))
    # Actual explicit one-use authorization for one selected *retained memory*.
    box=panel.get_by_role('textbox',name='消息',exact=True);box.fill(PROMPT_NEW)
    tab=panel.get_by_test_id('v2r-c6-conversation');tab.get_by_label('本地回忆查询').fill('上次的目标')
    with page.expect_response(response_is('POST',JOURNAL+'/recall')) as req:button(tab,'仅在本机查找回忆').click()
    ok(req.value);results=tab.get_by_test_id('v2r-c6-recall-results');expect(results).to_be_visible()
    selected=results.locator('.cg-c6-recall-item').filter(has_text=MEM_KEEP);expect(selected).to_have_count(1);selected.get_by_role('checkbox').check()
    assert results.get_by_role('checkbox').evaluate_all('a=>a.filter(e=>e.checked).length')==1
    with page.expect_response(response_is('POST',JOURNAL+'/memory-grant-preview')) as p:button(tab,'预览本次记忆外发').click()
    plan=ok(p.value);assert len(plan['items'])==1 and plan['items'][0]['id']==j['keep']['id'] and plan['items'][0]['text']==j['keep']['text'] and plan['purpose']==PROMPT_NEW
    preview_box=tab.get_by_test_id('v2r-c6-memory-grant-preview');expect(preview_box).to_be_visible()
    confirm_button=button(preview_box,'确认本次记忆授权');refuse_button=button(preview_box,'拒绝外发')
    desk=[actionable_rect(x,panel) for x in (confirm_button,refuse_button)]
    desk_material=opaque_guide_material(panel);evidence.shot(page,'actual-C6-desktop-memory-preview-buttons-clear-no-composer-overlap')
    page.set_viewport_size(MOBILE);no_overflow(page,panel)
    mobile=[actionable_rect(x,panel) for x in (confirm_button,refuse_button)]
    mobile_material=opaque_guide_material(panel);evidence.shot(page,'actual-C6-mobile-memory-preview-refusal-fully-reachable')
    refuse_button.click();expect(preview_box).to_have_count(0);assert len(supplier['calls'])==n and box.input_value()==PROMPT_NEW
    evidence.mark('C6_actual_desktop_and_mobile_consent_geometry_and_mobile_refusal',desktop=desk,mobile=mobile,normalMaterial=desk_material,mobileMaterial=mobile_material,noModelOnRefusal=True,unsentDraftPreserved=True)
    page.set_viewport_size(SIZE)
    # Actual user deliberately re-previews the same selected memory after
    # refusal, then confirms exact one-time scope; no reused token.
    with page.expect_response(response_is('POST',JOURNAL+'/memory-grant-preview')) as pp:button(tab,'预览本次记忆外发').click()
    plan2=ok(pp.value);assert plan2['previewToken']!=plan['previewToken'] and plan2['items']==plan['items'] and plan2['purpose']==PROMPT_NEW
    expect(preview_box).to_be_visible();actionable_rect(button(preview_box,'确认本次记忆授权'),panel);evidence.shot(page,'actual-C6-exact-one-memory-outbound-preview')
    with page.expect_response(response_is('POST',JOURNAL+'/memory-grant-confirm')) as confirmed:button(tab,'确认本次记忆授权').click()
    tok=ok(confirmed.value)['grantToken'];expect(tab.get_by_test_id('v2r-c6-memory-grant')).to_be_visible()
    assert len(supplier['calls'])==n
    invalid=page.request.post(url+GUIDE+'/chat',headers=session_headers(page,url),data={**path_query(page,url,path),'prompt':PROMPT_NEW+'篡改用途','conversationId':j['conversationB']['id'],'conversationVersion':j['conversationB']['version'],'memoryGrant':tok})
    rejected(invalid,'one-use permission is exact message-bound',(403,))
    assert len(supplier['calls'])==n
    reply='C6 实际只获准引用保留目标，不知道被排除经历。'
    ordinary_send(page,evidence,url,path,supplier,panel,j['conversationB'],PROMPT_NEW,reply,forbidden=(DENIED,DENIED_REPLY,RAW_A,RAW_REPLY_A,MEM_DELETE,MEM_PENDING,RAW_B,RAW_REPLY_B,RAW_THEN_EXCLUDE),required=(MEM_KEEP,NAME_NEW,STYLE_NEW),grant=tok)
    replay=page.request.post(url+GUIDE+'/chat',headers=session_headers(page,url),data={**path_query(page,url,path),'prompt':PROMPT_NEW,'conversationId':j['conversationB']['id'],'conversationVersion':j['conversationB']['version'],'memoryGrant':tok})
    rejected(replay,'memory grant single use replay',(403,));assert len(supplier['calls'])==n+1
    no_business_change(page,evidence,url,path,before,'C6_persona_change_and_exact_memory_grant_never_expand_business_authority')
    evidence.shot(page,'actual-C6-persona-after-real-restart-rejected-old-experience')
    return j

DRAFT_COPY='C6_FINAL_UNSENT_DRAFT_SAME_INSTANCE_NOT_BACKUP_565d'

def periodic_after_real_restart(page,evidence,url,path,supplier,home,j,t,previous_scan,previous_session):
    # The isolated test server's journal clock is advanced 2 days (only
    # c6_journal.now), not a manual SQL edit or mocked cleanup response. All
    # ordinary production retention paths execute from the saved day policy.
    session=ok(page.request.get(url+'/api/session'));assert session['profileInstanceId']==previous_session['profileInstanceId'] and session['workspaceId']==previous_session['workspaceId']
    assert previous_scan[RAW_DUE]['logical'] and previous_scan[RAW_B]['logical'] and previous_scan[RAW_LINKED_TASK]['logical']
    before=business_snapshot(page,url,path);n=len(supplier['calls'])
    current=journal_state(page,url,path);assert current['retentionDays']==1 and current['name']==NAME_NEW and current['style']==STYLE_NEW
    for conv in (j['conversationA'],j['conversationB'],j['excluded'],j['excludedOld'],j['dueConv'],t['linkedConv']):
        d=conv_detail(page,url,path,conv);assert not d['turns'] and not d['summary'] and not d['index'],d
    entries=memories(page,url,path)
    assert {x['id'] for x in entries}=={j[k]['id'] for k in ('keep','suggest','due')}
    for k in ('keep','suggest','due'):
        item=find_row(entries,j[k]['id']);assert item['sourceStatus']=='source-cleared' and item['text']==j[k]['text']
    gone=(RAW_A,RAW_REPLY_A,RAW_B,RAW_REPLY_B,RAW_DUE,RAW_DUE_REPLY,RAW_THEN_EXCLUDE,RAW_THEN_EXCLUDE_REPLY,DENIED,DENIED_REPLY,MEM_DELETE,RAW_LINKED_TASK,PROMPT_NEW)
    for marker in gone:
        found=search(page,url,path,marker);assert not found['turns'] and not found['memories'],(marker,found)
    scan=assert_absent_storage(home,path,gone)
    # Historical tombstone records only task ID and generic status, never
    # purged native candidate title, prompt, contents or old executable approval.
    linked=task_row(page,url,path,c4_id(t['linkedPlan']));assert linked['status']=='invalidated' and '来源已清理' in linked['label'] and not linked['sourceRefs'] and not linked['checkpoint'] and RAW_LINKED_TASK not in dump(linked)
    rejected(journal(page,url,path,'/tasks/domain/'+linked['id']+'/resume','POST',dict(version=linked['version'])),'cleaned linked task cannot resume',(409,))
    rejected(c4_api(page,url,path,'/'+linked['id']+'/confirm','POST',dict(version=c4_ver(t['linkedPlan']),requestKey=uuid4().hex)),'old cleaned plan cannot submit')
    # Original formal relation, historical learning and approved goal remain.
    assert j['keep']['id'] in {x['id'] for x in entries}
    no_business_change(page,evidence,url,path,before,'C6_periodic_cleanup_not_formal_data_or_learning')
    panel=open_component(page,'memory');mem=panel.locator('[data-c6-memory-id="'+j['due']['id']+'"]');expect(mem).to_be_visible(timeout=15000);expect(mem).to_contain_text('原始对话已清理')
    evidence.shot(page,'actual-C6-periodic-cleaned-source-memory-kept-restart')
    assert len(supplier['calls'])==n;assert draft_state(page,url,path,j['conversationB'])['prompt']==DRAFT_COPY and guide_api(page,url,path,'state')['prompt']==''
    evidence.mark('C6_actual_periodic_cleanup_saved_retention_and_real_restart',testClockAdvanceDays=2,logicalStorageAfter=scan,allRawSummaryIndexesGone=True,retainedMemoryIds=[v['id'] for v in entries],cleanedTaskId=linked['id'],noReplay=True)
    return entries

def backup_and_cross_workspace(page,evidence,url,path,volume,temp,supplier,secret,j,t,f):
    # Export a real production backup after all cleanup. Independent copy
    # can retain formal business data only, not private app journal, live
    # provider config, grants or executable draft/checkpoint authority.
    if guide_panel(page).is_visible():page.keyboard.press('Escape')
    if guide_panel(page).is_visible():page.keyboard.press('Escape')
    expect(wb(page)).to_be_visible(timeout=15000);close_dropdown(page)
    before=business_snapshot(page,url,path);source_session=ok(page.request.get(url+'/api/session'));n=len(supplier['calls'])
    archive=temp/'c6-data-only.zip';panel=create_backup(page,evidence,url,path,archive,secret)
    forbidden=(RAW_A,RAW_REPLY_A,RAW_B,RAW_REPLY_B,RAW_DUE,RAW_DUE_REPLY,RAW_THEN_EXCLUDE,RAW_THEN_EXCLUDE_REPLY,DENIED,DENIED_REPLY,MEM_DELETE,MEM_KEEP,MEM_PENDING,MEM_DUE,DRAFT_COPY,DRAFT,DRAFT_KEEP,ABA_NEW,ABA_SENT,ABA_OLD,TEMP_FAIL,RAW_LINKED_TASK,NAME_NEW,STYLE_NEW)
    with zipfile.ZipFile(archive) as z:
        names=z.namelist();assert not any(re.search(r'journal|checkpoint|provider|profile|\.dpapi|settings',name,re.I) for name in names),names
        for name in names:
            data=z.read(name);assert all(marker.encode() not in data for marker in forbidden),(name,[m for m in forbidden if m.encode() in data])
    evidence.mark('C6_actual_data_only_backup_excludes_private_journal_checkpoint_persona_draft',archiveSha=sha256(archive.read_bytes()).hexdigest(),entries=names,noPrivateMarkersOrCredentials=True)
    page.get_by_label('备份文件').set_input_files(archive)
    with page.expect_navigation(wait_until='domcontentloaded',timeout=30000):
        with page.expect_response(response_is('POST','/api/v1/restore'),timeout=30000) as restored:button(panel,'恢复并打开新工作区').click()
    assert restored.value.ok;expect(wb(page)).to_be_visible(timeout=20000);proof_no_gpu(page)
    restored_path=Path(state(page,url)[0]['path']).resolve();new_session=ok(page.request.get(url+'/api/session'))
    assert restored_path!=path.resolve() and restored_path.is_relative_to(volume.resolve()) and new_session['workspaceId']==source_session['workspaceId'] and new_session['profileInstanceId']!=source_session['profileInstanceId']
    assert local_notes(page,url)==before['notes'] and active_links(page,url)==before['links'] and state(page,url)[1]==before['bodies']
    assert not conversations(page,url,restored_path) and not memories(page,url,restored_path)
    settings=journal_state(page,url,restored_path);assert settings['name']!=NAME_NEW and not settings['style'] and settings['retentionDays'] is None
    provider=guide_api(page,url,restored_path,'settings');assert provider['mode']=='skip' and not provider['configured']
    assert guide_api(page,url,restored_path,'state')['prompt']==''
    assert not recall(page,url,restored_path,MEM_KEEP)['found']
    old_ids={t[k]['id'] for k in ('approval','domain','analysis')};assert all(row['id'] not in old_ids or row['status'] in ('invalidated','committed') for row in task_list(page,url,restored_path))
    rejected(journal(page,url,restored_path,'/conversations/'+j['conversationA']['id']),'restored copy cannot read old conversation',(404,))
    rejected(journal(page,url,restored_path,'/tasks/analysis/'+t['analysisId']+'/resume','POST',{'version':t['resumed']['version']}),'restored copy cannot reuse old task authority')
    evidence.shot(page,'actual-C6-independent-restored-copy-no-journal-or-draft')
    assert len(supplier['calls'])==n
    # Separate fresh workspace, not another tab on the same original. Stale
    # path/IDs must not admit private records even with current app session.
    close_dropdown(page);wb(page).get_by_text('更多',exact=True).click();button(wb(page),'关闭工作区').click()
    other=new_workspace(page,evidence,url,volume,'C6 第二独立合成工作区')
    new=ok(page.request.get(url+'/api/session'))
    # New non-restored workspaces deliberately omit optional restore-instance
    # UUID. The actual journal/provider identity uses path + workspace UUID
    # (+ restore instance if present), not comparing two absent values.
    def physical_journal_key(root):
        manifest=json.loads((root/'universe.json').read_text('utf8'))
        identity=[str(root.resolve()),manifest['id']]
        if manifest.get('profileInstanceId'):identity.append(manifest['profileInstanceId'])
        return sha256(json.dumps(identity,ensure_ascii=False).encode()).hexdigest()
    assert new['workspaceId']!=source_session['workspaceId'] and other!=path and physical_journal_key(other)!=physical_journal_key(path)
    assert new.get('profileInstanceId') is None and source_session.get('profileInstanceId') is None
    assert guide_api(page,url,other,'settings')['mode']=='skip'
    journal_state(page,url,other) # Actual API creates the independent empty store.
    directory=temp/'runtime'/'settings'/'journal'
    files=[directory/(physical_journal_key(x)+'.sqlite3') for x in (path,other)]
    assert all(f.is_file() for f in files)
    with closing(sqlite3.connect(files[0].as_uri()+'?mode=ro',uri=True)) as sql:
        assert sql.execute('SELECT count(*) FROM memories').fetchone()[0]>=3
    with closing(sqlite3.connect(files[1].as_uri()+'?mode=ro',uri=True)) as sql:
        assert all(sql.execute('SELECT count(*) FROM '+table).fetchone()[0]==0 for table in ('memories','turns','conversation_drafts','conversations'))
    evidence.mark('C6_fresh_workspace_actual_identity_not_optional_restore_uuid',workspaceIdsDistinct=True,profileKeysDistinct=True,distinctPhysicalSqliteFiles=True,originalMemoriesRetained=True,newWorkspaceAllRowsEmpty=True,newOptionalRestoreUuidAbsent=True,originalOptionalRestoreUuidAbsent=True)
    assert not conversations(page,url,other) and not memories(page,url,other) and not task_list(page,url,other)
    rejected(journal(page,url,other,'/conversations/'+j['conversationA']['id']),'second workspace cannot read old ID',(404,))
    stale=page.request.get(url+JOURNAL+'/search',headers=session_headers(page,url),params={'path':str(path),'q':MEM_KEEP})
    rejected(stale,'active workspace path guard')
    assert not search(page,url,other,MEM_KEEP)['memories'] and not recall(page,url,other,MEM_KEEP)['found']
    evidence.shot(page,'actual-C6-second-workspace-no-shared-memory-or-task')
    reopen_workspace(page,evidence,url,path);session=ok(page.request.get(url+'/api/session'));assert session['profileInstanceId']==source_session['profileInstanceId']
    assert draft_state(page,url,path,j['conversationB'])['prompt']==DRAFT_COPY and guide_api(page,url,path,'state')['prompt']=='' and any(m['id']==j['keep']['id'] for m in memories(page,url,path))
    assert business_snapshot(page,url,path)==before and len(supplier['calls'])==n
    evidence.mark('C6_actual_copy_and_independent_workspace_isolation_original_still_intact',sameStableWorkspaceOnBackup=True,newInstanceOnRestore=True,otherWorkspaceNewId=True,oldDraftOriginalOnly=True,noInheritedProviderOrGrant=True,zeroProviderCalls=True)

# Real on-demand guide visual audit. All screenshots from production UI and
# actual A7 GLB HTTP responses; icon/holo SVG never claimed to be a native GLB.
def check_guide_asset(page,url,form):
    source=ROOT/'docs/v2r/evidence/A7/guide'/('guide-'+('solid' if form=='solid' else 'hologram')+'.glb')
    names=page.evaluate("()=>performance.getEntriesByType('resource').map(x=>new URL(x.name).pathname)")
    matches=sorted(set(p for p in names if re.search(r'guide-'+form+r'-[^/]+\.glb$',p)))
    assert len(matches)==1,matches
    wire=page.request.get(url+matches[0]);assert wire.ok and wire.body()==source.read_bytes()==(DIST/matches[0].lstrip('/')).read_bytes()
    return dict(form=form,url=matches[0],sha=sha256(wire.body()).hexdigest(),bytes=len(wire.body()))

def guide_visual(page,evidence,url,path,supplier,f,j):
    before=business_snapshot(page,url,path);n=len(supplier['calls']);page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    panel=select_conversation_ui(page,j['conversationB']);draft=panel.get_by_role('textbox',name='消息',exact=True);draft.fill(DRAFT_COPY);await_draft(page,url,path,j['conversationB'],DRAFT_COPY)
    visual=panel.locator('[data-c6-guide-identity="guide.workspace"]');expect(visual).to_be_visible()
    icon=button(visual,'简化图标');holo=button(visual,'全息投影');solid=button(visual,'实体向导')
    icon.click();expect(visual).to_have_attribute('data-c6-guide-form','icon');expect(visual).to_have_attribute('data-c6-guide-3d','off')
    expect(solid).to_be_disabled();proof_no_gpu(page);evidence.shot(page,'actual-C6-workbench-light-guide-icon')
    holo.click();expect(visual).to_have_attribute('data-c6-guide-form','hologram');expect(visual).to_have_attribute('data-c6-guide-3d','off');expect(draft).to_have_value(DRAFT_COPY);proof_no_gpu(page)
    page.set_viewport_size(MOBILE);no_overflow(page,panel);evidence.shot(page,'actual-C6-mobile-light-guide-hologram-not-3D')
    mobile_journal=panel.get_by_test_id('v2r-c6-conversation')
    if mobile_journal.get_attribute('open') is None:mobile_journal.locator('summary').click()
    mobile_query=mobile_journal.get_by_label('本地回忆查询');mobile_query.scroll_into_view_if_needed();mobile_query.fill(UNKNOWN)
    mobile_recall=mobile_journal.get_by_test_id('v2r-c6-recall');mobile_recall.scroll_into_view_if_needed();expect(mobile_recall).to_be_in_viewport()
    with page.expect_response(response_is('POST',JOURNAL+'/recall')) as mobile_wire:mobile_recall.click()
    assert ok(mobile_wire.value)['found'] is False and len(supplier['calls'])==n
    expect(draft).to_have_value(DRAFT_COPY);evidence.shot(page,'actual-C6-mobile-scroll-real-recall-control-not-covered')
    # A second actual control near the end of the entire scroll region must
    # also remain clickable, not only the top journal actions.
    skill=panel.get_by_text('Skill 工作流',exact=True);skill.scroll_into_view_if_needed();skill.click()
    mgr=panel.get_by_test_id('v2r-skill-editor');expect(mgr).to_be_visible()
    evidence.shot(page,'actual-C6-mobile-bottom-skill-real-open-control')
    skill.scroll_into_view_if_needed();skill.click();expect(mgr).not_to_be_visible()
    expect(draft).to_have_value(DRAFT_COPY)
    evidence.mark('C6_mobile_sticky_composer_does_not_block_actual_scrolled_recall',viewport=MOBILE,realClick=True,lastSkillControlOpenClose=True,providerCalls=0,unsentDraftPreserved=True)
    page.set_viewport_size(SIZE)
    icon.click();normal=opaque_guide_material(panel);close_guide(page,panel);proof_no_gpu(page)
    from c1_browser import display_preference
    display_preference(page,evidence,True)
    panel=open_existing_guide(page);low=opaque_guide_material(panel)
    assert low['panel']['image']=='none' and low['composer']['image']=='none'
    evidence.shot(page,'actual-C6-low-transparency-opaque-guide-material')
    close_guide(page,panel);display_preference(page,evidence,False,True)
    evidence.mark('C6_normal_and_low_transparency_actual_opaque_panel_composer',normal=normal,low=low)
    # Explicit ordinary light note reader, same stable ID/draft, no 3D or
    # popup unless requested. Escape restores the actual reader.
    searchbox=wb(page).get_by_role('searchbox',name='搜索知识、星系或天体');searchbox.fill(f['note']['id']);row=wb(page).locator('[data-note-id="'+f['note']['id']+'"]')
    expect(row).to_be_visible(timeout=15000);row.click();reader=page.locator('[data-v2r-reader]');expect(reader).to_have_attribute('data-entity-id',f['note']['id']);expect(reader).to_contain_text(KEEP_NOTE)
    expect(guide_panel(page)).not_to_be_visible();proof_no_gpu(page);reader_id=reader.get_attribute('data-entity-id');reader.get_by_test_id('v2r-c6-guide-reading').click()
    panel=guide_panel(page);expect(panel.get_by_role('textbox',name='消息',exact=True)).to_have_value(DRAFT_COPY)
    v=panel.locator('[data-c6-guide-identity="guide.workspace"]');expect(v).to_have_attribute('data-c6-guide-3d','off');proof_no_gpu(page);assert opaque_guide_material(panel);evidence.shot(page,'actual-C6-reader-requested-light-guide-same-draft')
    page.keyboard.press('Escape');expect(reader).to_have_attribute('data-entity-id',reader_id);expect(reader).to_contain_text(KEEP_NOTE);proof_no_gpu(page);close_workbench_reader(page)
    # Explicit star-map viewer followed by the actual Guide header and
    # selectable A7 model. In reduced-motion mode the trusted keyboard turn
    # changes real model pixels without animation alone explaining the change.
    page.emulate_media(reduced_motion='reduce');button(wb(page),'查看三维宇宙').click();draw(page,'',[f['galaxy']['id']])
    live=scene(page);orbit_pose=camera_pose(page);page.get_by_test_id('v2r-c6-guide-scene').click()
    panel=guide_panel(page);expect(panel.get_by_role('textbox',name='消息',exact=True)).to_have_value(DRAFT_COPY)
    v=panel.locator('[data-c6-guide-identity="guide.workspace"]');expect(v).to_be_visible();assets=[]
    for form,label in [('solid','实体向导'),('hologram','全息投影')]:
        button(v,label).click();expect(v).to_have_attribute('data-c6-guide-form',form);expect(v).to_have_attribute('data-c6-guide-3d','requested')
        model=v.locator('[data-c6-guide-model-form="'+form+'"]');expect(model).to_have_attribute('data-c6-guide-model-state','loaded',timeout=30000);expect(model).to_have_attribute('data-c6-guide-model-drawn','true',timeout=20000)
        canvas=model.locator('canvas');assert canvas.is_visible();assets.append(check_guide_asset(page,url,form))
        canvas.screenshot(path=evidence.output/('actual-C6-A7-'+form+'-native-before.png'))
        draw_before=graphics(page)['draws'];canvas.focus();canvas.press('ArrowLeft');page.wait_for_timeout(150);assert graphics(page)['draws']>draw_before
        canvas.screenshot(path=evidence.output/('actual-C6-A7-'+form+'-native-rotated.png'))
        assert (evidence.output/('actual-C6-A7-'+form+'-native-before.png')).read_bytes()!=(evidence.output/('actual-C6-A7-'+form+'-native-rotated.png')).read_bytes()
        assert compare_camera(orbit_pose,camera_pose(page))<1e-5
        expect(panel.get_by_role('textbox',name='消息',exact=True)).to_have_value(DRAFT_COPY)
        evidence.shot(page,'actual-C6-star-map-guide-'+form+'-same-identity')
    button(v,'简化图标').click();expect(v.locator('[data-c6-guide-model-form]')).to_have_count(0)
    page.keyboard.press('Escape');expect(live).to_be_visible(timeout=15000);assert compare_camera(orbit_pose,camera_pose(page))<1e-5
    # Real 3D surface focused reading, same note and no auto Guide/model; user
    # opts into a light reading guide. Preserve original view after closing.
    live.locator('[data-body-id="'+f['galaxy']['id']+'"]').click();draw(page,f['galaxy']['id'],[f['planet']['id']])
    live.locator('[data-body-id="'+f['planet']['id']+'"]').click();draw(page,f['planet']['id'],[f['planet']['id']]);button(live,'自由飞行').click();ready(page,f['planet']['id'])
    locate_plot(page,f['plots'][0]);actual_mesh_pick(page,evidence,f['plots'][0],'C6-real-reading-source',True)
    details=page.locator('[data-v2r-plot-details]');button(details,'专注阅读').click();flight_reader=page.locator('[data-v2r-flight-reader]');expect(flight_reader).to_be_visible(timeout=15000)
    expect(flight_reader).to_contain_text(KEEP_NOTE);flight_reader.get_by_test_id('v2r-c6-guide-flight-reader').click()
    panel=guide_panel(page);expect(panel.get_by_role('textbox',name='消息',exact=True)).to_have_value(DRAFT_COPY)
    v=panel.locator('[data-c6-guide-identity="guide.workspace"]');expect(v).to_have_attribute('data-c6-guide-3d','off');expect(v.locator('[data-c6-guide-model-form]')).to_have_count(0)
    assert opaque_guide_material(panel)
    evidence.shot(page,'actual-C6-actual-planet-focused-reader-light-guide')
    page.keyboard.press('Escape');expect(flight_reader).to_be_visible();expect(flight_reader).to_contain_text(KEEP_NOTE)
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page);page.emulate_media(reduced_motion='no-preference')
    assert len(supplier['calls'])==n;no_business_change(page,evidence,url,path,before,'C6_guide_same_identity_across_workbench_reader_star_map_and_no_reading_mutation')
    assert draft_state(page,url,path,j['conversationB'])['prompt']==DRAFT_COPY and guide_api(page,url,path,'state')['prompt']==''
    evidence.mark('C6_original_A7_explicit_models_and_lightweight_three_state_same_identity',identity='guide.workspace',oldAssets=assets,keyboardActualNativePixelsChange=True,orbitCameraExact=True,lightweightNoGPU=True,readingReturnsStableNote=True)

def run(browser,evidence,temp,supplier,secret):
    runtime=temp/'runtime';runtime.mkdir();context=None;page=None
    try:
      with server(runtime,spare_port(),1) as (url,volume):
        context,page=evidence.page(browser,url);context.add_init_script(TRACE)
        context.add_init_script("Object.defineProperty(window,'showSaveFilePicker',{value:undefined,configurable:true})")
        page.goto(url,wait_until='domcontentloaded');path=new_workspace(page,evidence,url,volume,'C6 合成历史、记忆与检查点')
        evidence.shot(page,'actual-C6-default-lightweight-workbench');home=runtime/'settings'
        fixture=make_fixture(page,evidence,url,path)
        journal_data=setup_journal(page,evidence,url,path,supplier,home,fixture)
        manual_cleanup(page,evidence,url,path,supplier,home,journal_data)
        persona_and_due_setup(page,evidence,url,path,supplier,home,journal_data)
        tasks=task_fixture_and_pause(page,evidence,url,path,supplier,fixture)
        original_session=ok(page.request.get(url+'/api/session'));initial_business=business_snapshot(page,url,path)
        assert draft_state(page,url,path,tasks['linkedConv'])['prompt']==DRAFT and guide_api(page,url,path,'state')['prompt']==''
      context.close();context=None;count=len(supplier['calls'])
      evidence.mark('C6_actually_stopped_original_server_then_restarted_same_instance')
      with server(runtime,spare_port(),2) as (url,volume):
        context,page=evidence.page(browser,url);context.add_init_script(TRACE)
        context.add_init_script("Object.defineProperty(window,'showSaveFilePicker',{value:undefined,configurable:true})")
        page.goto(url,wait_until='domcontentloaded');expect(wb(page)).to_be_visible();proof_no_gpu(page)
        assert business_snapshot(page,url,path)==initial_business and len(supplier['calls'])==count
        assert draft_state(page,url,path,journal_data['keptDraft'])['prompt']==DRAFT_KEEP
        pre=private_never_written(page,home,path,[DENIED,DENIED_REPLY,TEMP_FAIL,ABA_SENT,ABA_OLD]);evidence.mark('C6_real_server_restart_private_markers_absent_independent_draft_intact',proof=pre)
        restore_tasks(page,evidence,url,path,supplier,fixture,tasks,original_session)
        persona_after_restart(page,evidence,url,path,supplier,home,journal_data)
        guide_visual(page,evidence,url,path,supplier,fixture,journal_data)
        previous_scan=snapshot_storage(home,path,[RAW_B,RAW_DUE,RAW_LINKED_TASK,MEM_DUE,MEM_KEEP,DRAFT_COPY])
        assert all(previous_scan[m]['logical'] for m in (RAW_B,RAW_DUE,RAW_LINKED_TASK,MEM_DUE,MEM_KEEP,DRAFT_COPY)),previous_scan
        prior_business=business_snapshot(page,url,path)
        evidence.mark('C6_pre_periodic_cleanup_real_logical_store',markerHashPaths={sha256(k.encode()).hexdigest():v for k,v in previous_scan.items()})
      context.close();context=None
      # No real 2-day wait nor production data rewrite. Start a third healthy
      # process with journal's elapsed-time source advanced in isolated QA.
      # This drives the exact configured automatic production cleanup.
      import b1_browser
      serve_before=b1_browser.SERVE
      anchor='\nimport uvicorn\n';assert anchor in serve_before
      b1_browser.SERVE=serve_before.replace(anchor,'\nimport c6_journal as _c6_test,time as _c6_time\n_c6_test.now=lambda: int(_c6_time.time())+2*86400\nimport uvicorn\n',1)
      try:
        with server(runtime,spare_port(),3) as (url,volume):
            context,page=evidence.page(browser,url);context.add_init_script(TRACE)
            context.add_init_script("Object.defineProperty(window,'showSaveFilePicker',{value:undefined,configurable:true})")
            page.goto(url,wait_until='domcontentloaded');expect(wb(page)).to_be_visible();proof_no_gpu(page)
            assert business_snapshot(page,url,path)==prior_business,'periodic startup changed formal learning data'
            periodic_after_real_restart(page,evidence,url,path,supplier,home,journal_data,tasks,previous_scan,original_session)
            backup_and_cross_workspace(page,evidence,url,path,volume,temp,supplier,secret,journal_data,tasks,fixture)
      finally:b1_browser.SERVE=serve_before
      assert not evidence.external and not evidence.errors
    except Exception:
      if page and not page.is_closed():
        try:
          evidence.shot(page,'failed-last-visible');(evidence.output/'failed-visible-text.txt').write_text(evidence.clean(page.locator('body').inner_text(timeout=1500))[:20000],'utf8')
        except Exception:pass
      raise
    finally:
      if context:context.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--guard-nvidia',action='store_true')
    args=parser.parse_args();assert args.guard_nvidia,'root authorizes only serialized thermal-guarded real tests'
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False);secret='c6-synthetic-loopback-only-'+uuid4().hex
    with TemporaryDirectory(prefix='cog-c6-') as directory,suppliers(secret) as supplier:
      temp=Path(directory);evidence=Evidence(out,temp,secret);report={'status':'failed'}
      try:
        report.update(provenance());report['boundary']='C6 actual isolated synthetic workspaces, real app HTTP/user UI and real loopback model protocol; no personal data, paid external call, or final creator sign-off. Periodic retention is actual production cleanup with explicit synthetic test process journal clock advanced 2 days.'
        tracked=subprocess.check_output(['git','-c','core.quotepath=false','ls-files','--cached','--others','--exclude-standard','--','*.py','qa/c6_browser.py','qa/c5_browser.py','frontend/src','frontend/public/planet-atlas','frontend/package-lock.json'],cwd=ROOT,encoding='utf8').splitlines()
        report['source_inputs_sha256'].update({p:sha256((ROOT/p).read_bytes()).hexdigest() for p in sorted(set(tracked)) if (ROOT/p).is_file() and ('/' not in p or p.startswith(('frontend/src/','frontend/public/planet-atlas/')) or p in ('qa/c6_browser.py','qa/c5_browser.py','frontend/package-lock.json'))})
        for asset in ('guide-solid.glb','guide-hologram.glb','guide-icon.glb'):
            relative='docs/v2r/evidence/A7/guide/'+asset;report['source_inputs_sha256'][relative]=sha256((ROOT/relative).read_bytes()).hexdigest()
        report['dist_sha256'].update({p.relative_to(DIST).as_posix():sha256(p.read_bytes()).hexdigest() for p in DIST.rglob('*') if p.is_file()})
        with sync_playwright() as playwright,thermal_guard(args.guard_nvidia,report):
          chrome=playwright.chromium.launch(channel='chrome',args=['--disable-background-networking','--disable-sync','--no-first-run'])
          try:
            cdp=chrome.new_browser_cdp_session();gpu=cdp.send('SystemInfo.getInfo')['gpu'];cdp.detach();report['runtime']={'browser':chrome.version,'viewports':[SIZE,MOBILE],'gl_renderer':(gpu.get('auxAttributes') or {}).get('glRenderer')}
            run(chrome,evidence,temp,supplier,secret)
          finally:chrome.close()
        assert all(sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in report['source_inputs_sha256'].items())
        assert all(sha256((DIST/k).read_bytes()).hexdigest()==v for k,v in report['dist_sha256'].items())
        assert not evidence.external and not evidence.errors
        report['sameCandidateByteHashesVerified']=True;report['status']='passed';evidence.mark('completed_actual_C6_journal_task_visual_backup_isolation',actualLoopbackCalls=len(supplier['calls']),externalRequests=0,pageErrors=0)
      except Exception as exc:
        report['failure']={'step':evidence.phase,'kind':type(exc).__name__,'details':evidence.clean(str(exc))};raise
      finally:report['loopback_provider_protocol_calls']=supplier['calls'];evidence.save(report)

if __name__=='__main__':main()
