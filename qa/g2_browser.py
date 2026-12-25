"""G2 #97 independent actual integrated fixed-response browser playback.
No external model or user workspace. Root-authorized thermal-guarded serial Chrome only.
Videos are continuous native CDP screencast frames, not screenshots animated in post.
"""
from __future__ import annotations
import argparse,base64,json,os,re,subprocess,time,zipfile,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from uuid import uuid4
from playwright.sync_api import expect,sync_playwright
from b1_browser import ROOT,DIST,button,create,select,state,graphics,provenance,server,spare_port,thermal_guard,wb,scene,draw,ok
from b2_browser import TRACE,camera_pose,compare_camera
from b3_browser import active_links,local_notes,surface,session_headers,get_plot,response_is
from c1_browser import SIZE,MOBILE,close_guide,guide_api,new_workspace,no_overflow,proof_no_gpu,open_guide
from c2_browser import suppliers
from c3_browser import structural_tables,unchanged
import c3_browser as c3,c4_browser as c4,c5_browser as c5,c6_browser as c6

STEPS_FILTER="""(()=>{let last=0;for(const kind of ['click','change','keydown','input','wheel'])document.addEventListener(kind,e=>{
 if(kind==='wheel'&&performance.now()-last<150)return;if(kind==='wheel')last=performance.now();
 const t=e.target instanceof Element?e.target:null;if(!t)return;
 const row={kind,trusted:e.isTrusted,relativeMs:performance.now(),tag:t.tagName.toLowerCase(),
   role:t.getAttribute('role'),testId:t.getAttribute('data-testid'),aria:t.getAttribute('aria-label')};
 if(kind==='click'||kind==='wheel'){row.x=e.clientX;row.y=e.clientY}
 if(kind==='click'&&t.closest('button')){const b=t.closest('button');row.button=(b.innerText||b.getAttribute('aria-label')||'').slice(0,90)}
 if(kind==='keydown'&&['Escape','Enter','Tab','ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(e.key))row.navigationKey=e.key;
 window.__g2UIEvent(row).catch(()=>{});
 },true)})()"""
class Recorder:
    def __init__(self,evidence,context,page,name):
        self.evidence=evidence;self.page=page;self.name=name;self.started=time.perf_counter()
        self.rows=[];self.finished=False;self.errors=[]
        self.path=evidence.video_dir/(name+'-raw-screencast.zip')
        self.z=zipfile.ZipFile(self.path,'w',compression=zipfile.ZIP_STORED)
        self.cdp=context.new_cdp_session(page)
        self.cdp.on('Page.screencastFrame',self.frame)
        self.cdp.send('Page.enable')
        self.cdp.send('Page.startScreencast',{'format':'jpeg','quality':75,'maxWidth':1120,'maxHeight':630,'everyNthFrame':3})
        page.on('close',lambda: self.finish())
    def frame(self,event):
        if self.finished:return
        try:
            raw=base64.b64decode(event['data'],validate=True)
            assert raw.startswith(b'\xff\xd8') and raw.endswith(b'\xff\xd9')
            meta=event.get('metadata') or {};name=f'frames/{len(self.rows):06d}.jpg'
            self.z.writestr(name,raw)
            self.rows.append(dict(file=name,sha256=sha256(raw).hexdigest(),bytes=len(raw),
                                  captureElapsedMs=round((time.perf_counter()-self.started)*1000,3),
                                  browserTimestamp=meta.get('timestamp'),deviceWidth=meta.get('deviceWidth'),deviceHeight=meta.get('deviceHeight'),pageScaleFactor=meta.get('pageScaleFactor')))
            self.cdp.send('Page.screencastFrameAck',{'sessionId':event['sessionId']})
        except Exception as e:
            if not self.page.is_closed() and 'Target closed' not in str(e):self.errors.append(str(e))
    def finish(self):
        if self.finished:return
        self.finished=True
        duration=round((time.perf_counter()-self.started)*1000,3)
        payload=dict(segment=self.name,frameSource='Chrome DevTools Page.screencastFrame actual browser video',captureCadence='every 3rd available frame, actual changes with timestamps',startGlobalMs=round((self.started-self.evidence.started)*1000,3),durationMs=duration,rawFrames=self.rows,errors=self.errors)
        self.z.writestr('frames.json',json.dumps(payload,ensure_ascii=False,indent=2))
        self.z.close();self.evidence.recordings.append(dict(name=self.name,frameCount=len(self.rows),durationMs=duration,archive=self.path.name,errors=self.errors))
    def stop(self):
        if not self.finished:
            try:self.cdp.send('Page.stopScreencast')
            except Exception as e:
                if not self.page.is_closed():self.errors.append(str(e))
            finally:self.finish()

class Evidence(c6.Evidence):
    def __init__(self,out,temp,secret):
        super().__init__(out,temp,secret);self.top=out;self.video_dir=out/'videos';self.video_dir.mkdir()
        self.recordings=[];self.recorders=[];self.ui=[];self.segments=[];self.current='starting'
    def segment(self,name):
        self.current=name;self.output=self.top/name;self.output.mkdir(exist_ok=False)
        self.segments.append(dict(name=name,startMs=round((time.perf_counter()-self.started)*1000,3)))
        self.mark('G2_begin_actual_'+name)
    def page(self,browser,url,**kw):
        context,page=super().page(browser,url,**kw)
        def record(p):
            name=f'{self.current}-{len(self.recorders)+1:02d}'
            rec=Recorder(self,context,p,name);self.recorders.append(rec)
        def ui_event(source,value):
            row=dict(value);row['segment']=self.current;row['elapsedMs']=round((time.perf_counter()-self.started)*1000,3)
            self.ui.append(json.loads(self.clean(json.dumps(row,ensure_ascii=False))))
        context.expose_binding('__g2UIEvent',ui_event);context.add_init_script(STEPS_FILTER)
        record(page);context.on('page',record)
        return context,page
    def mark(self,step,**extras):
        super().mark(step,segment=self.current,**extras)
    def save(self,report):
        for r in self.recorders:r.stop()
        # Preserve synthetic backend logs before TemporaryDirectory teardown;
        # production error responses may intentionally abstract OSError.
        logdir=self.top/'backend-logs';logdir.mkdir(exist_ok=True)
        for src in sorted(self.root.rglob('server-*.log')):
            if src.is_file() and src.resolve().is_relative_to(self.root.resolve()):
                rel=src.relative_to(self.root).as_posix().replace('/','__')
                (logdir/rel).write_text(self.clean(src.read_text('utf8',errors='replace')),'utf8')
        report.update(timeline=self.timeline,external_attempts=self.external,page_errors=self.errors,loopback_responses=len(self.network),recordings=self.recordings,segments=self.segments,trustedUIEventCount=sum(x.get('trusted') is True for x in self.ui),allUIEventCount=len(self.ui))
        raw=json.dumps(report,ensure_ascii=False,indent=2);log='\n'.join(json.dumps(x,ensure_ascii=False) for x in self.network)+'\n'
        events='\n'.join(json.dumps(x,ensure_ascii=False) for x in self.ui)+'\n'
        assert self.secret not in raw and self.secret not in log and self.secret not in events
        (self.top/'g2-browser-result.json').write_text(raw,'utf8')
        (self.top/'browser.log').write_text(log,'utf8');(self.top/'trusted-browser-events.jsonl').write_text(events,'utf8')
        manifest(self.top)

def manifest(out):
    files=sorted(p for p in out.rglob('*') if p.is_file() and p.name!='SHA256SUMS.txt')
    (out/'SHA256SUMS.txt').write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out).as_posix()}\n' for p in files),'utf8')

def ready_page(browser,evidence,url,volume,name):
    c,p=evidence.page(browser,url)
    for trace in (TRACE,c5.ART_TRACE):c.add_init_script(trace)
    c.add_init_script("Object.defineProperty(window,'showSaveFilePicker',{value:undefined,configurable:true})")
    p.goto(url,wait_until='domcontentloaded');path=new_workspace(p,evidence,url,volume,name);proof_no_gpu(p)
    evidence.shot(p,'actual-G2-empty-lightweight-workbench')
    return c,p,path

def natural_skill(browser_page,evidence,url,path,supplier,f):
    from c2_browser import access_panel,create_task_ui
    page=browser_page;panel=c3.c3_enable_native_model(page,evidence,url,path,supplier)
    c4.ordinary_attention_test(page,evidence,url,path,supplier,panel)
    prompt=panel.get_by_role('textbox',name='消息',exact=True)
    base=structural_tables(path);n=len(supplier['calls']);old_ids={c4.pid(x) for x in c4.candidates(page,url,path)}
    command='建立CSAPP星球并收录高速缓存与虚拟内存';prompt.fill(command)
    rec=panel.locator('[data-v2r-skill-recommendation=domain]');expect(rec).to_be_visible()
    load=button(rec,'按需加载此 Skill');expect(load).to_be_enabled(timeout=10000)
    assert set(rec.locator('[data-v2r-recommended-capability]').evaluate_all("els=>els.map(e=>e.dataset.v2rRecommendedCapability)"))=={'inspect_scope','create_planet','create_knowledge'}
    button(panel,'发送').click();expect(panel.get_by_text('已按这次请求发现相关 Skill；请先审阅推荐、明确加载并建立当前任务范围，然后使用对应操作。未调用模型。',exact=True)).to_be_visible()
    assert len(supplier['calls'])==n and {c4.pid(x) for x in c4.candidates(page,url,path)}==old_ids
    load.click();expect(panel.get_by_test_id('v2r-loaded-skill')).to_be_visible();expect(prompt).to_have_value(re.compile(re.escape(command)))
    propose=panel.get_by_test_id('v2r-guide-propose-domain');expect(propose).to_be_disabled()
    assert panel.get_by_test_id('v2r-guide-propose-planet').count()==0
    button(panel,'发送').click();expect(panel.get_by_text('请先明确建立本次任务范围；未调用模型或生成提案。',exact=True)).to_be_visible()
    assert len(supplier['calls'])==n;unchanged(evidence,'AT05_natural_discovery_and_load_no_grant_zero_provider_or_writes',base,path,allow_tables=('guide_state',))
    evidence.shot(page,'actual-G2-AT05-natural-discovery-before-scope')
    access=access_panel(panel);scope=create_task_ui(page,access,url,path,'G2 AT05明确授权CSAPP',[f['galaxy']],40,300000)
    expect(propose).to_be_disabled();rec.get_by_text('当前真实资料任务可用工具',exact=True).click()
    expect(rec.locator('[data-v2r-scoped-discovered-tool=inspect_scope]')).to_be_visible()
    assert len(supplier['calls'])==n
    access.get_by_text('建星与建域提案权限',exact=True).click()
    with page.expect_response(response_is('POST','/api/v2/changes/scope-grant')) as grant:button(access,'授权本任务生成建域提案').click()
    assert 'domain' in ok(grant.value)['actions'];expect(propose).to_be_enabled(timeout=10000)
    expect(rec.locator('[data-v2r-scoped-discovered-tool=propose_domain]')).to_contain_text('当前范围已提供')
    draft=c4.base_draft(f,'domain',more=True)
    call_id=c4.native_responder(supplier,draft);n=len(supplier['calls']);base=structural_tables(path)
    with page.expect_response(response_is('POST',c4.GUIDE+'/chat'),timeout=25000) as wire:propose.click()
    raw=wire.value.request.post_data_json;reply=ok(wire.value);plan=reply['domainProposal'];receipt=reply['toolReceipt']
    assert raw['scopeId']==scope['id'] and raw['skillId']=='builtin:domain' and raw['domainMode']=='domain' and command in raw['prompt']
    assert raw['skillVersion']==receipt['skillVersion'] and receipt['callId']==call_id and receipt['writesPerformed']==0 and reply['followup'] is True
    assert len(supplier['calls'])==n+2 and supplier['calls'][-1].get('matchedC4NativeReceipt') and set(supplier['calls'][-2]['toolNames'])=={'propose_domain'}
    unchanged(evidence,'AT05_short_natural_loading_scoped_native_followup_preview_only',base,path,allow_tables=('guide_state',))
    link=panel.get_by_test_id('v2r-guide-open-domain').last;expect(link).to_have_attribute('data-proposal-id',c4.pid(plan));link.click()
    c4.c4_review(page,plan);evidence.shot(page,'actual-G2-AT05-native-domain-preview-short-command')
    c4.set_status(page,plan,'cancel');c4.leave_native(page,panel,link)
    # Same actual scope and the explicit @ path must authorize the same native contract.
    explicit,link=c4.native_offer(page,evidence,url,path,supplier,panel,scope,draft)
    assert explicit['scopeId']==plan['scopeId'] and explicit['mode']==plan['mode'] and c4.pid(explicit)!=c4.pid(plan)
    c4.set_status(page,explicit,'cancel');c4.leave_native(page,panel,link)
    # Switch natural intent after loading, no stale domain action can survive.
    prompt.fill(command);rec=panel.locator('[data-v2r-skill-recommendation=domain]');button(rec,'按需加载此 Skill').click()
    expect(panel.get_by_test_id('v2r-loaded-skill')).to_be_visible()
    prompt.fill('制定两周的 CSAPP 复习计划');expect(panel.get_by_test_id('v2r-loaded-skill')).to_have_count(0)
    expect(panel.get_by_test_id('v2r-guide-propose-domain')).to_have_count(0)
    study=panel.locator('[data-v2r-skill-recommendation=study]');expect(study).to_be_visible();button(study,'按需加载此 Skill').click()
    expect(panel.get_by_test_id('v2r-guide-study-boundary')).to_contain_text('后续 E1')
    summary=study.get_by_text('当前真实资料任务可用工具',exact=True)
    if study.locator('[data-v2r-scoped-discovered-tool=inspect_scope]').count()==0 or not study.locator('[data-v2r-scoped-discovered-tool=inspect_scope]').is_visible():summary.click()
    expect(study.locator('[data-v2r-scoped-discovered-tool=inspect_scope]')).to_be_visible()
    assert set(study.locator('[data-v2r-scoped-discovered-tool]').evaluate_all("els=>els.map(e=>e.dataset.v2rScopedDiscoveredTool)"))=={'inspect_scope'}
    inspect_id='g2-study-inspect-'+uuid4().hex
    def inspect(payload,row):
        receipts=[m for m in payload['messages'] if m.get('role')=='tool']
        if not receipts:
            assert row['toolNames']==['inspect_scope'],row['toolNames']
            return dict(role='assistant',content=None,tool_calls=[dict(id=inspect_id,type='function',function=dict(name='inspect_scope',arguments=json.dumps({'scope':'G2 study scope only'})))])
        [m]=receipts;assert m['tool_call_id']==inspect_id and json.loads(m['content'])['writesPerformed']==0 and not row['toolNames']
        row['matchedG2StudyReceipt']=True;return dict(role='assistant',content='G2 实际范围只读核对完毕，未生成或写入学习排程。')
    n=len(supplier['calls']);base=structural_tables(path);supplier['behavior']='skill-native';supplier['skillResponder']=inspect
    with page.expect_response(response_is('POST',c4.GUIDE+'/chat'),timeout=25000) as call:button(panel,'发送').click()
    returned=ok(call.value);assert returned['toolReceipt']['tool']=='inspect_scope' and returned['toolReceipt']['callId']==inspect_id and returned['followup'] is True
    assert len(supplier['calls'])==n+2 and supplier['calls'][-1]['matchedG2StudyReceipt']
    c4.wait_guide_clear(page,url,path);unchanged(evidence,'AT05_switch_to_study_scope_only_no_E1_write',base,path,allow_tables=('guide_state',))
    evidence.shot(page,'actual-G2-AT05-study-inspect-only-native-receipt')
    supplier['behavior']='normal';evidence.mark('AT05_actual_short_natural_and_manual_at_same_scope_matching_native_protocol',scopeId=scope['id'],shortProposal=c4.pid(plan),explicitProposal=c4.pid(explicit),matchedReceipt=True,studyOnlyInspect=True,allCancelled=True)
    return panel,access,scope


def ninth_chapter(page,evidence,url,path,supplier,panel,scope,f,star,course):
    from c2_browser import access_panel,create_task_ui
    access=access_panel(panel);button(access,'取消当前任务').click();expect(access.get_by_test_id('v2r-guide-current-scope')).to_have_count(0)
    scope=create_task_ui(page,access,url,path,'G2 AT07原课程增量第九章',[f['galaxy']],20,200000)
    if not access.get_by_test_id('v2r-guide-domain-permit').is_visible():access.get_by_text('建星与建域提案权限',exact=True).click()
    with page.expect_response(response_is('POST','/api/v2/changes/scope-grant')) as g:button(access,'授权本任务生成建域提案').click()
    assert 'domain' in ok(g.value)['actions']
    notes=local_notes(page,url);plots=surface(page,url,path,star)['plots'];bodies=state(page,url)[1];links=active_links(page,url);base=structural_tables(path)
    draft=c4.base_draft(f,'domain',planet_id=star['id'],more=True);draft['knowledge'][1]=course['draft']['knowledge'][1]
    draft['knowledge'].append(dict(id='chapter-9',name='CSAPP 第九章：虚拟内存与地址转换增量',definition='保留既有前置、增加本章独立学习记录'))
    plan,link=c4.native_offer(page,evidence,url,path,supplier,panel,scope,draft)
    plan=c4.updated_review(page,plan,lambda:button(c4.c4_review(page,plan),'全选可确认项').click());edge=c4.row_named(plan,'relation')
    if edge['id'] in plan['selected']:plan=c4.select_row(page,plan,edge)
    chapter=c4.row_named(plan,'knowledge','CSAPP 第九章：虚拟内存与地址转换增量');assert chapter['id'] in plan['selected'] and not plan['blocking']
    unchanged(evidence,'AT07_ninth_chapter_preview_existing_truth_unchanged',base,path)
    evidence.shot(page,'actual-G2-AT07-ninth-chapter-incremental-difference')
    r=c4.apply_real(page,evidence,url,path,plan,keyboard=True);assert len(r['createdKnowledge'])==1 and r['createdKnowledge'][0]['itemId']=='chapter-9'
    nid=r['createdKnowledge'][0]['noteId'];post=local_notes(page,url);assert set(post)==set(notes)|{nid} and all(post[k]==v for k,v in notes.items())
    actual=surface(page,url,path,star)['plots'];now_links=active_links(page,url)
    assert all(p in actual for p in plots) and len(actual)==len(plots)+1 and state(page,url)[1]==bodies
    assert all(l in now_links for l in links) and len(now_links)==len(links)+1
    [new_link]=[l for l in now_links if l not in links];assert new_link['node']==nid and new_link['target']==star['id'] and new_link['kind']=='投影',new_link
    assert get_plot(surface(page,url,path,star),nid)['stage']==0;c4.preserve_existing(page,url,path,f,base)
    c4.leave_native(page,panel,link)
    evidence.mark('AT07_actual_same_process_ninth_chapter_only_new_formal_pending_and_all_old_versions_plots_tasks_verification_unchanged',changeId=r['changeId'],newNote=nid,oldNotes=len(notes),oldPlots=len(plots),stablePlanet=star['id'])
    return panel,scope


def review_and_domain(browser,evidence,temp,supplier):
    # Actual ordinary attention rounds, manual/native domain contract, change
    # second row, cancel and explicitly request again, AI note origin/edit/
    # migration, all six stable type choices. No GPU here.
    with server(temp,spare_port(),1) as (url,volume):
      c,p,path=ready_page(browser,evidence,url,volume,'G2 合成课程建域、资料与AI笔记')
      try:
        f=c4.seed_existing(p,evidence,url,path);panel,access,scope=natural_skill(p,evidence,url,path,supplier,f)
        star=c4.ordinary_build_star(p,evidence,url,path,supplier,panel,scope,f)
        course=c4.explicit_course(p,evidence,url,path,supplier,panel,scope,f,star)
        panel,scope=c4.incremental_course(p,evidence,url,path,supplier,panel,scope,f,star,course)
        panel,scope=ninth_chapter(p,evidence,url,path,supplier,panel,scope,f,star,course)
        c4.revoke_native_course(p,evidence,url,path,supplier,panel,scope,f,star)
        ai=c4.material_tests(p,evidence,url,path,supplier,f,star,course)
        # Same note now formally classified by explicit confirmation only.
        assert ai['id'] in local_notes(p,url) and get_plot(surface(p,url,path,star),ai['id'])['status']=='pending'
        if c6.guide_panel(p).is_visible():
            b=c6.guide_panel(p).get_by_role('button',name='返回工作台',exact=True)
            if b.is_visible():b.click()
        c6.close_dropdown(p)
        types=c4.manual_six_types(p,evidence,url,path,f)
        snap=structural_tables(path);c4.verify_no_source_leak(supplier);proof_no_gpu(p)
        evidence.mark('G2_review_domain_and_ai_concluded',stableTypeIds=[x['id'] for x in types],sameAI=ai['id'],noGPU=True)
      except Exception:
        evidence.shot(p,'failed-last-visible');raise
      finally:c.close()
    # Real server restart on exact workspace verifies persisted environment
    # recipes, and existing C6 run later covers same-instance history/restore.
    with server(temp,spare_port(),2) as (url,volume):
      c,p=evidence.page(browser,url)
      try:
        c4.stable_environment_after_reopen(p,evidence,url,path,f,types,snap,star)
        evidence.shot(p,'actual-G2-types-same-after-restart')
        initial=structural_tables(path);select(p,f["galaxy"]);select(p,types[0]);proof_no_gpu(p)
        evidence.shot(p,'actual-G2-restarted-stable-type-selected')
        assert structural_tables(path)==initial
        p.wait_for_timeout(400)
      finally:c.close()

def strict_batch(browser,evidence,temp,supplier):
    with server(temp,spare_port(),1) as (url,volume):
      c,p,path=ready_page(browser,evidence,url,volume,'G2 两域批量授权与撤选关系')
      try:
        f=c3.fixture(p,evidence,url,path)
        panel=c3.c3_enable_native_model(p,evidence,url,path,supplier);close_guide(p,panel)
        c3.strict_cross_domain_and_task_permissions(p,evidence,url,path,f,supplier)
        # After the restrictive side is restored, one explicit fresh batch
        # contains two distinct actual cross-domain edge candidates. The user
        # deselects one and its evidence, and confirms exactly the other.
        accepted=c3.relation_operation('g2-cross-kept',f['a']['id'],f['c']['id'],kind='依赖')
        excluded=c3.relation_operation('g2-cross-excluded',f['b']['id'],f['c']['id'],kind='应用')
        pa=c3.source_operation('g2-proof-kept',accepted['id'],f['paper_a'],c3.CLAIM_X,c3.COND_X);pa['evidence']['length']=len(c3.BODY_X);pa['dependsOn']=[accepted['id']]
        pb=c3.source_operation('g2-proof-excluded',excluded['id'],f['paper_a'],c3.CLAIM_X,c3.COND_X);pb['evidence']['length']=len(c3.BODY_X);pb['dependsOn']=[excluded['id']]
        ops=[accepted,pa,excluded,pb];base=structural_tables(path)
        plan=ok(c3.preview(p,url,path,'G2 两域严格权限新批次',ops,[x['id'] for x in ops]));assert not plan['blocking']
        unchanged(evidence,'G2_cross_domain_preview_no_business_write',base,path)
        panel=c3.open_changes(p);c3.change_card(panel,plan).click();diff=panel.locator('[data-c3-diff]');expect(diff).to_be_visible()
        chk=diff.locator('[data-c3-diff-id="g2-cross-excluded"]').get_by_role('checkbox')
        evidence.shot(p,'actual-G2-two-cross-domain-edges-before-selection')
        with p.expect_response(response_is('POST',c3.CHANGES+'/preview')) as revised:chk.click()
        plan2=ok(revised.value);assert set(plan2['selected'])=={'g2-cross-kept','g2-proof-kept'} and c3.p_version(plan2)>c3.p_version(plan)
        expect(chk).not_to_be_checked()
        expect(diff.locator('[data-c3-diff-id="g2-proof-excluded"]').get_by_role('checkbox')).not_to_be_checked()
        c3.stale_apply(p,url,path,plan,'G2_cross_domain_stale_version_after_user_selection',evidence)
        p.set_viewport_size(MOBILE);no_overflow(p,panel);evidence.shot(p,'actual-G2-cross-domain-selected-closure-mobile');p.set_viewport_size(SIZE)
        receipt,wire=c3.real_confirm(p,panel,plan2,keyboard=True)
        kept=c3.relation_for(p,url,path,f['a']['id'],f['c']['id'])
        assert len(kept)==1 and not c3.relation_for(p,url,path,f['b']['id'],f['c']['id'])
        c3.close_changes(p,panel);proof_no_gpu(p)
        evidence.mark('G2_cross_domain_single_explicit_batch_only_selected_formal',receiptId=receipt['changeId'],selected=plan2['selected'],formalEdgeId=kept[0]['id'],excludedFormal=False,oldCASRejected=True)
        c3.grouped_dependencies_and_states(p,evidence,url,path)
        # Network-level idempotence and competing baseline are actual
        # production requests. They complement the keyboard UI case.
        c3.concurrent_batches(p,evidence,url,path)
        evidence.mark('G2_actual_strict_batch_and_conflict_complete')
      except Exception:
        evidence.shot(p,'failed-last-visible');raise
      finally:c.close()

def install_stable_orbit_checks(evidence):
    # The native draw diagnostic is updated on actual onAfterRender. R06
    # proved a transient false-empty UI during candidate refresh, so do not
    # just wait until any one frame happens to match. Observe visible UI and
    # actual native results repeatedly, retaining the transition samples.
    original=c5.assert_layers;overlay_baseline=None;guide_checked=False
    def actual_candidate_gets():return sum(r['method']=='GET' and r['path']=='/api/v2/analysis/tasks' for r in evidence.network)
    def observed(page,canvas,keys):
        nonlocal overlay_baseline,guide_checked
        samples=page.evaluate("""async keys=>{
          const observations=[];let streak=0;const start=performance.now();
          const delay=ms=>new Promise(r=>setTimeout(r,ms));
          while(performance.now()-start<15000){
            const c=document.querySelector('canvas[data-testid=v2r-space-canvas]');
            const toggle=document.querySelector('[data-testid=v2r-orbit-candidate-toggle]');
            const pane=document.querySelector('[data-testid=v2r-orbit-candidates]');
            let actual={};try{actual=JSON.parse(c?.dataset.orbitNavigationDrawn??'{}')}catch{}
            const expected=Object.entries(keys).every(([k,v])=>Array.isArray(actual[k])&&Boolean(actual[k].length)===v);
            const bodyText=pane?.innerText??'';const rowCount=pane?.querySelectorAll('[data-candidate-orbit-id]').length??0;
            const falseEmpty=keys.candidates===true&&toggle?.checked===true&&bodyText.includes('当前视角无可分辨的已绑定候选路径');
            observations.push({elapsedMs:Math.round(performance.now()-start),actual,rowCount,toggle:toggle?.checked??null,falseEmpty,
              candidateStatus:pane?.getAttribute('data-candidate-status')??null});
            streak=expected&&!falseEmpty?streak+1:0;
            if(streak>=3)break;
            await delay(100);
          }
          return observations;
        }""",keys)
        # Store real observed DOM/native draw transitions before judging, so
        # false-empty or timing failures remain reviewable. No selector retry
        # that silently removes a genuine false-empty observation.
        evidence.mark('G2_native_orbit_three_sample_visibility_observed',expected=keys,observations=samples)
        assert len(samples)>=3 and not any(x['falseEmpty'] for x in samples),samples
        stable=samples[-3:]
        assert all(all(isinstance(x['actual'].get(k),list) and bool(x['actual'][k])==v for k,v in keys.items()) for x in stable),samples
        if keys.get('candidates') is True:
            assert all(x['toggle'] is True and x['rowCount']>0 and x['candidateStatus']=='ready' for x in stable),stable
            ids=stable[-1]['actual']['candidates'];assert all(x['actual']['candidates']==ids for x in stable),stable
        if len(keys)==4 and all(keys.values()) and overlay_baseline is None:
            overlay_baseline=(actual_candidate_gets(),stable[-1]['actual']['candidates'])
        if keys==dict(relations=False,jump=False,learning=False,candidates=True) and not guide_checked:
            guide_checked=True;assert overlay_baseline and actual_candidate_gets()==overlay_baseline[0]
            assert stable[-1]['actual']['candidates']==overlay_baseline[1]
            pose=camera_pose(page);panel=page.get_by_test_id('v2r-orbit-candidates')
            page.evaluate("""()=>{window.__g2SuspendFrames=[];const o=new MutationObserver(rs=>{
                const p=document.querySelector('[data-testid=v2r-orbit-candidates]');
                if(p?.dataset.candidateStatus==='suspended'&&rs.some(r=>r.target.matches?.('canvas[data-testid=v2r-space-canvas]')&&r.attributeName==='data-orbit-navigation-drawn')){
                  const c=document.querySelector('canvas[data-testid=v2r-space-canvas]');window.__g2SuspendFrames.push({ms:performance.now(),drawn:JSON.parse(c.dataset.orbitNavigationDrawn??'{}')});}
              });o.observe(document,{subtree:true,attributes:true,attributeFilter:['data-orbit-navigation-drawn']});window.__g2SuspendObserver=o; }""")
            page.get_by_test_id('v2r-c6-guide-scene').click()
            expect(panel).to_have_attribute('data-candidate-status','suspended')
            expect(panel.locator('[data-candidate-orbit-id]')).to_have_count(0)
            page.wait_for_function("()=>JSON.parse(document.querySelector('canvas[data-testid=v2r-space-canvas]').dataset.orbitNavigationDrawn).candidates.length===0")
            before=graphics(page)['draws'];page.wait_for_timeout(600);after=graphics(page)['draws'];assert before==after,(before,after)
            erased=page.evaluate("()=>window.__g2SuspendFrames.slice()")
            assert len(erased)<=1 and all(not f['drawn']['candidates'] for f in erased),erased
            evidence.shot(page,'actual-G2-R07-suspended-candidate-erased-guide')
            pending=[];origin=page.url.split('/',3)[:3];origin='/'.join(origin)
            exact=re.compile(re.escape(origin)+r'/api/v2/analysis/tasks(?:\?.*)?$')
            def hold(route):pending.append(route)
            # Deliberately hold this one real same-origin GET until loading is
            # visible. There is no mocked payload or network substitution.
            page.route(exact,hold)
            gets=actual_candidate_gets()
            try:
                page.keyboard.press('Escape')
                expect(panel).to_have_attribute('data-candidate-status','loading',timeout=10000)
                expect(panel.locator('[data-candidate-orbit-id]')).to_have_count(0)
                expect(panel).to_have_attribute('aria-busy','true')
                assert not panel.get_by_text('当前视角无可分辨的已绑定候选路径',exact=False).is_visible()
                until=time.monotonic()+5
                while not pending and time.monotonic()<until:page.wait_for_timeout(100)
                assert len(pending)==1,pending
                evidence.shot(page,'actual-G2-R07-refresh-real-pending-no-false-empty')
                pending[0].continue_()
                expect(panel).to_have_attribute('data-candidate-status','ready',timeout=10000)
                assert panel.locator('[data-candidate-orbit-id]').count()>0
                resumed=page.evaluate("""async keys=>{for(let i=0;i<30;i++){const c=document.querySelector('canvas[data-testid=v2r-space-canvas]');let v=JSON.parse(c?.dataset.orbitNavigationDrawn??'{}');if(JSON.stringify(v.candidates)===JSON.stringify(keys))return v;await new Promise(r=>setTimeout(r,100))}return null}""",ids)
                assert resumed and resumed['candidates']==ids and actual_candidate_gets()==gets+1
                assert compare_camera(pose,camera_pose(page))<1e-5
                evidence.shot(page,'actual-G2-R07-restored-same-gray-candidate-ID')
                evidence.mark('G2_R07_pure_toggles_no_candidate_GET_and_guide_authority_actual_suspend_erase_reload',sameCandidateIds=ids,initialGetCount=overlay_baseline[0],toggleAdditionalGETs=0,guideFreshGETs=1,eraseFrames=erased,staticDrawCount=after,exactCamera=True)
            finally:
                for route in pending[1:]:route.continue_()
                page.unroute(exact,hold);page.evaluate("()=>window.__g2SuspendObserver?.disconnect()")
        return stable[-1]['actual']
    c5.assert_layers=observed
    return original


def visual_and_multilevel(browser,evidence,temp,supplier):
    with server(temp,spare_port(),1) as (url,volume):
      c,p,path=ready_page(browser,evidence,url,volume,'G2 多层候选、类比与真实宇宙')
      try:
        # Demand-driven visual recheck. No performance claim under screencast.
        c5.actual_empty_universe(p,evidence,url,path)
        f=c5.fixture(p,evidence,url,path);c5.formal_visual_fixture(p,evidence,url,path,f)
        panel,access,scope,drawer=c5.analysis_parent(p,evidence,url,path,supplier,f)
        branches=[c5.branch(f,'branch-1','注意力多层补齐','明确Transformer领域、章节、运算和跨域类比',('t','m'),c5.MODEL_A)]
        req=c5.analysis_request(scope,f,'planning',branches,'G2 真实多层规划，候选不自动正式',concurrent=1,calls=3,timeout=5)
        output=c5.planning_output(f);proto=c5.BranchProtocol(supplier,f,{'branch-1':output})
        started,before,n=c5.actual_preview_start(p,evidence,url,path,supplier,drawer,scope,f,req,proto,label='G2-attention-multilevel')
        task=c5.wait_task(p,url,path,started['id']);assert task['status']=='ready' and not task['missing']
        recommendation=task['recommendation'];assert recommendation['verifiedUnits']==1 and recommendation['domainVerifiedUnits']==0 and recommendation['prerequisiteGaps']==1 and recommendation['activeGoals']==1 and recommendation['writesPerformed']==0
        evidence.mark('G2_JR43_real_canonical_learning_state',recommendation=recommendation)
        view=c5.await_review(p,drawer,task)
        assert {'plan','knowledge','analogy'}<={i['kind'] for i in task['items']} and {'chapter','concept','operation','cross-domain'}<={i.get('level') for i in task['items']}
        analogy=c5.candidate(task,'analogy','注意力与矩阵乘法类比');row=c5.candidate_row(view,analogy);row.scroll_into_view_if_needed();expect(row).to_contain_text('不是独立核验证据或正式知识依赖')
        matrix=c5.candidate(task,'knowledge','矩阵乘法');assert matrix['binding']==f['notes']['m']['note']['id']
        evidence.shot(p,'actual-G2-multilevel-analogy-not-formal')
        p.set_viewport_size(MOBILE);no_overflow(p,view);evidence.shot(p,'actual-G2-multilevel-390');p.set_viewport_size(SIZE)
        anchors=view.locator('[data-c5-map-body]').evaluate_all("nodes=>nodes.map(n=>n.getAttribute('data-c5-map-body'))")
        assert set(anchors)=={b['id'] for b in state(p,url)[1]}
        view.get_by_role('checkbox',name='显示探索候选').uncheck();expect(view.locator('[data-c5-candidate-id]')).to_have_count(0)
        assert view.locator('[data-c5-map-body]').evaluate_all("nodes=>nodes.map(n=>n.getAttribute('data-c5-map-body'))")==anchors
        view.get_by_role('checkbox',name='显示探索候选').check();expect(c5.candidate_row(view,matrix)).to_be_visible()
        mr=c5.candidate_row(view,matrix);mr.get_by_text(re.compile(r'^原始证据')).click();button(mr,'查看原始依据').click()
        reader=p.get_by_test_id('v2r-c3-evidence-reader');expect(reader).to_contain_text(c5.FRAGMENT_M)
        evidence.shot(p,'actual-G2-original-source-fragment');p.keyboard.press('Escape');expect(drawer).to_be_visible()
        unchanged(evidence,'G2_actual_multilevel_analogy_and_original_read_no_formal_write',before,path)
        proof=c5.assert_fragment_budget(evidence,supplier,proto,req,task,n,'G2-attention');assert proof['peakConcurrent']==1 and len(proof['receiptIds'])==1
        task=c5.ignore_position(p,evidence,url,path,drawer,task)
        view=c5.reopen_task(p,drawer,task);ignored=c5.candidate(task,'knowledge','位置编码')
        expect(view.locator('[data-c5-candidate-id='+json.dumps(ignored['id'])+']')).to_have_count(0)
        req2={**req,'branches':[{**req['branches'][0],'model':c5.MODEL_B}]}
        repeat=c5.BranchProtocol(supplier,f,{'branch-1':output},probe_branch='branch-1')
        start2,pre2,n2=c5.actual_preview_start(p,evidence,url,path,supplier,drawer,scope,f,req2,repeat,label='G2-same-source-repeat')
        task=c5.wait_task(p,url,path,start2['id']);assert task['status']=='ready'
        ignored=c5.candidate(task,'knowledge','位置编码');assert ignored['status']=='ignored'
        view=c5.await_review(p,drawer,task);expect(view.locator('[data-c5-candidate-id='+json.dumps(ignored['id'])+']')).to_have_count(0)
        proof=c5.assert_fragment_budget(evidence,supplier,repeat,req2,task,n2,'G2-same-source-repeat-alternate');assert proof['callsByBranch']=={'branch-1':3} and any(x['stage']=='probe' for x in proof['started']) and len(proof['receiptIds'])==1
        unchanged(evidence,'G2_same_source_ignored_not_revived_and_no_formal_write',pre2,path)
        # Re-audit full four visual layers and A7 actual old physical assets.
        # Native capture adds load, so this is not a new FPS certification.
        old_assert_layers=install_stable_orbit_checks(evidence)
        try:c5.real_orbit_art(p,evidence,url,path,f,task)
        finally:c5.assert_layers=old_assert_layers
        wb(p).get_by_text('更多',exact=True).click();wb(p).get_by_test_id('v2r-open-analysis').click()
        drawer=p.get_by_test_id('v2r-analysis-drawer');expect(drawer).to_be_visible();c5.reopen_task(p,drawer,task)
        task=c5.analysis_task(p,url,path,task['id']);matrix=c5.candidate(task,'knowledge','矩阵乘法')
        receipt=c5.domain_from_analysis(p,evidence,url,path,drawer,task,[matrix],f,tag='G2-only-selected-matrix')
        assert not receipt['createdKnowledge'] and any(x['noteId']==f['notes']['m']['note']['id'] and x['knowledgeId']==f['plots']['m']['knowledgeId'] for x in receipt['reusedKnowledge'])
        original=f['notes']['m']['note'];assert local_notes(p,url)[original['id']]==original and get_plot(surface(p,url,path,f['notes']['m']['planet']),original['id'])==f['plots']['m']
        assert any(l['node']==original['id'] and l['target']==f['domains'][1][1]['id'] and l['kind']=='投影' for l in active_links(p,url))
        c5.parallel_chapters(p,evidence,url,path,supplier,drawer,scope,f)
        c5.cancel_and_revoke(p,evidence,url,path,supplier,drawer,scope,f)
        evidence.mark('G2_actual_multilevel_ambiguity_and_four_visual_layers_complete',noRepeatedGroundOrCrossWorldHeavyTest=True,performanceUnderCaptureNotCertification=True)
      except Exception:
        evidence.shot(p,'failed-last-visible');raise
      finally:c.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--guard-nvidia',action='store_true')
    args=parser.parse_args();assert args.guard_nvidia
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False);secret='g2-isolated-loopback-video-only-'+uuid4().hex
    # Windows production extended-path diagnosis is tested separately on the
    # real 260-character target. Use the conventional local Temp root
    # explicitly here so Python 3.10's own TemporaryDirectory cleanup does
    # not fail on the product's now-valid checkpoint files. Keep all new
    # workspace data isolated; no other Temp children are touched.
    configured=Path(r'C:\Users\JACK\AppData\Local\Temp')
    safe_temp=configured.resolve(strict=True)
    assert safe_temp==configured and safe_temp.is_dir()
    with TemporaryDirectory(prefix='cg2-',dir=safe_temp) as directory:
      temp=Path(directory).resolve(strict=True);assert temp.parent==safe_temp and temp.name.startswith('cg2-')
      evidence=Evidence(out,temp,secret);report={'status':'failed','boundary':'G2 fixed-response browser integrated replay only: actual product and continuous CDP frames, all provider calls synthetic loopback, no paid/external/private data. Dist bound to actual C6 source commit. True commercial model proof separate. D1 ground completeness and G3 user acceptance excluded.'}
      try:
        report.update(provenance());tracked=subprocess.check_output(['git','-c','core.quotepath=false','ls-files','--cached','--others','--exclude-standard','--','*.py','qa','frontend/src','frontend/public/planet-atlas','frontend/package-lock.json'],cwd=ROOT,encoding='utf8').splitlines()
        report['source_inputs_sha256'].update({p:sha256((ROOT/p).read_bytes()).hexdigest() for p in sorted(set(tracked)) if (ROOT/p).is_file() and ('/' not in p or p.startswith(('frontend/src/','frontend/public/planet-atlas/')) or p in ('frontend/package-lock.json','qa/g2_browser.py','qa/g2_encode_video.py',*[f'qa/{n}_browser.py' for n in ('b1','b2','b3','b4','c1','c2','c3','c4','c5','c6')]))})
        assets=['docs/v2r/evidence/A10/universe/universe.mjs','docs/v2r/evidence/A2/visual/visual.mjs',*[f'docs/v2r/evidence/A7/guide/guide-{x}.glb' for x in ('icon','solid','hologram')],*[f'docs/v2r/evidence/A7/celestial/{x}.glb' for x in ('management-star','ml-planet')]]
        for a in assets:report['source_inputs_sha256'][a]=sha256((ROOT/a).read_bytes()).hexdigest()
        report['dist_sha256'].update({p.relative_to(DIST).as_posix():sha256(p.read_bytes()).hexdigest() for p in DIST.rglob('*') if p.is_file()})
        report['provider_calls_by_segment']={}
        with sync_playwright() as playwright,thermal_guard(args.guard_nvidia,report):
          chrome=playwright.chromium.launch(channel='chrome',args=['--disable-background-networking','--disable-sync','--no-first-run'])
          try:
            cdp=chrome.new_browser_cdp_session();gpu=cdp.send('SystemInfo.getInfo')['gpu'];cdp.detach();report['runtime']={'browser':chrome.version,'viewports':[SIZE,MOBILE],'gl_renderer':(gpu.get('auxAttributes') or {}).get('glRenderer')}
            for name,work in [('01-course-and-AI',review_and_domain),('02-cross-domain',strict_batch),('03-candidates-and-space',visual_and_multilevel),('04-memory-and-restart',lambda b,e,t,s:c6.run(b,e,t,s,secret))]:
                evidence.segment(name);box=temp/name;box.mkdir()
                with suppliers(secret) as provider:
                    try:work(chrome,evidence,box,provider)
                    finally:report['provider_calls_by_segment'][name]=provider['calls']
                assert not evidence.external and not evidence.errors
          finally:chrome.close()
        for recorder in evidence.recorders:recorder.stop()
        assert evidence.recordings and all(x['frameCount']>=1 and not x['errors'] for x in evidence.recordings),evidence.recordings
        # A quick actual restart page may have only a few native updates. Each
        # major interactive segment still needs real rich capture, never
        # fabricated frames. Static/brief captures remain honestly labelled.
        assert all(any(x['name'].startswith(segment['name']+'-') and x['frameCount']>=10 for x in evidence.recordings) for segment in evidence.segments),evidence.recordings
        assert len([x for x in evidence.ui if x.get('trusted')])>20
        assert all(sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in report['source_inputs_sha256'].items())
        assert all(sha256((DIST/k).read_bytes()).hexdigest()==v for k,v in report['dist_sha256'].items())
        report['sameCandidateByteHashesVerified']=True;report['status']='passed'
        evidence.mark('G2_complete_fixed_response_integrated_actual_browser_replay',nativeSegments=len(evidence.recordings),providerCalls=sum(len(v) for v in report['provider_calls_by_segment'].values()),externalRequests=0,pageErrors=0)
      except Exception as exc:
        report['failure']={'step':evidence.phase,'kind':type(exc).__name__,'details':evidence.clean(str(exc))};raise
      finally:evidence.save(report)
if __name__=='__main__':main()