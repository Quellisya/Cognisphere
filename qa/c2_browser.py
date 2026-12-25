"""C2/#92 actual production Chrome acceptance. Synthetic local workspace only.

Real notes and references, local Markdown/document resources, reading/search,
version history, scoped supplier authorization and public export. Two loopback
protocol doubles stand in for configured models; no real external provider or
personal content. Explicit GPU/Chrome authorization required by orchestrator.
"""
import argparse,base64,io,json,re,subprocess,zipfile
from contextlib import contextmanager
from hashlib import sha256
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event,Thread
from uuid import uuid4
from time import perf_counter
from urllib.parse import urlsplit
from playwright.sync_api import expect,sync_playwright

from b1_browser import ROOT,DIST,server,spare_port,provenance,thermal_guard,graphics,create,select,state,ok,button,wb,workspace_digest,draw,scene
from b2_browser import TRACE,FLIGHT,FLIGHT_CANVAS,ready
from b3_browser import (capture_note,place,surface,local_notes,active_links,session_headers,wire_path,table_snapshots,write_json,response_is,close_workbench_reader,read_note_marker,close_note_editor,workspace_dump,synthetic_historical_verification,locate_plot,actual_mesh_pick,read_pose)
from b4_browser import place_referencing,nav_api,shared_identity,desk_select,desk_snapshot,open_desk
from c1_browser import (C1Evidence,SIZE,MOBILE,proof_no_gpu,new_workspace,open_guide,close_guide,settings_panel,save_mode,guide_api,guide_panel,manage,close_manage,no_overflow,create_backup,reopen_workspace,check_3d_sidebar_bounds)

CONCEPT='# C2 同名概念：缓存'
SOURCE_A='C2-SYNTH-REF-A · 操作系统章节'
SOURCE_B='C2-SYNTH-REF-B · 算法章节'
SOURCE_C='C2-SYNTH-REF-C · 仅本机'
# Intraword underscore identifiers must render literally in technical notes
# as in the frozen R01 fixture, not silently turn token substrings italic.
MARK_A='C2_SYNTHETIC_AUTHORIZED_EXACT_EXCERPT_A'
MARK_A_TAIL='C2_SYNTHETIC_NOT_AUTHORIZED_TAIL_A'
MARK_B='C2_SYNTHETIC_DENY_CROSS_GALAXY_B'
MARK_C='C2_SYNTHETIC_STRICT_LOCAL_C_NEVER_SEND'
MOVE_MARK='C2_SYNTHETIC_SCOPE_MEMBERSHIP_MOVED_SOURCE'
DEEP_MARK='C2_DEEP_EXACT_BODY_MATCH_12789'
PUBLIC_MARK='C2_EXPORT_PRIVATE_TITLE_9F'
REMOVE_MARK='C2_EXPORT_PRIVATE_REMOVED_NODE_R7'
ATTACH_MARK='C2_EXPORT_PRIVATE_ATTACHMENT_71'
KEEP_MARK='C2_EXPLICIT_PUBLIC_KEEP_ATTACHMENT_15'
STRICT_ATTACH_MARK='C2_STRICT_ORIGINAL_ATTACHMENT_NEVER_EXPORT'
TAG_MARK='C2_EXPORT_PRIVATE_TAG_X9'
FORMULA=r'$$T = \sum_{i=0}^{n-1} a_i^2$$'
CODE='very_long_symbol_'+'0123456789abcdef'*38
BODY_A=CONCEPT+'\n\n'+MARK_A+'\n\n'+FORMULA+'\n\n```python\n'+CODE+'\n```\n\n| 样本 | 值 |\n| --- | --- |\n| A | 42 |\n\n```chart\nlabel,value\nA,42\nB,17\n```\n\n标签：#'+TAG_MARK+'\n\n![禁止远端图像](https://c2-example.invalid/c2-remote.png)\n\n<script>window.__C2_SCRIPT_EXECUTED=true</script>\n\n<img src="https://c2-example.invalid/c2-html.png" onerror="window.__C2_SCRIPT_EXECUTED=true">\n\n'+'\n'.join(f'C2 synthetic long note paragraph {i:03d}: '+('ordinary local reference content '*6) for i in range(70))+'\n\n'+DEEP_MARK+'\n\n'+MARK_A_TAIL
BODY_B=CONCEPT+'\n\n'+MARK_B+'\n\n不同领域不等于同一知识。'
BODY_C='# C2 严格本地合成记录\n\n'+MARK_C
AI_PROMPT='C2 合成请求：请解释缓存，仅生成独立 AI 笔记候选。'
AI_REPLY='C2 独立 AI 笔记候选：这里是本机协议夹具回答，不是个人原文也不代表掌握。'
AI_UPDATED='C2 独立 AI 笔记候选更新：新版本的合成解释。'
PROMPT_NORMAL='C2 合成普通问候，仅回答 OK，请不要自动保存或改图。'
PROMPT_MATERIAL='C2 章节A：仅在获准片段范围内解释测试概念。'
PROMPT_TASK_B='C2 章节B：尝试处理同一受限资料。'
MODEL_A='c2-synthetic-alpha'
MODEL_B='c2-synthetic-beta'
SELECTORS={'author_panel':'[data-testid=v2r-guide-access]','notes':'[data-v2r-notes]'}
MARKERS=(MARK_A,MARK_A_TAIL,MARK_B,MARK_C,PUBLIC_MARK,ATTACH_MARK,TAG_MARK,REMOVE_MARK,KEEP_MARK,AI_REPLY,MOVE_MARK,STRICT_ATTACH_MARK,DEEP_MARK)


class Evidence(C1Evidence):
    def save(self,report):
        report.update(timeline=self.timeline,external_attempts=self.external,page_errors=self.errors,loopback_responses=len(self.network))
        raw=json.dumps(report,ensure_ascii=False,indent=2)
        assert self.secret not in raw,'synthetic provider credential in evidence'
        (self.output/'c2-result.json').write_text(raw,'utf8')
        log='\n'.join(json.dumps(x,ensure_ascii=False) for x in self.network)+'\n'
        assert self.secret not in log
        (self.output/'browser.log').write_text(log,'utf8')
        files=[p for p in self.output.iterdir() if p.is_file() and p.name!='SHA256SUMS.txt']
        (self.output/'SHA256SUMS.txt').write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p.name}\n' for p in sorted(files)),'utf8')


@contextmanager
def suppliers(secret):
    """Two actual loopback HTTP ports, no live endpoints.

    Raw transmitted payload held transiently for exact fragment comparison;
    persisted evidence contains only message roles, hashes, token visibility,
    endpoint aliases, synthetic markers and tool receipts, never credentials.
    """
    control={'calls':[],'raw':[],'behavior':'normal','entered':Event(),'release':Event(),'skillResponder':None}
    def make(alias):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def respond(self,status,data):
                raw=json.dumps(data,ensure_ascii=False).encode('utf8')
                try:
                    self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
                except (BrokenPipeError,ConnectionAbortedError,ConnectionResetError):pass
            def do_GET(self):
                if self.path.endswith('/models'):self.respond(200,{'data':[{'id':MODEL_A},{'id':MODEL_B}]})
                else:self.respond(404,{'error':'synthetic not found'})
            def do_POST(self):
                raw=self.rfile.read(int(self.headers.get('Content-Length','0')))
                try:body=json.loads(raw)
                except ValueError:return self.respond(422,{'error':'synthetic invalid JSON'})
                if not self.path.endswith('/chat/completions'):return self.respond(404,{'error':'synthetic not found'})
                messages=body.get('messages',[])
                text='\n'.join(str(m.get('content','')) for m in messages if isinstance(m,dict))
                tools=[t.get('function',{}).get('name','') for t in body.get('tools',[]) if isinstance(t,dict)]
                row={'endpointAlias':alias,'path':urlsplit(self.path).path,'model':body.get('model'),'mode':control['behavior'],
                     'messageRoles':[m.get('role') for m in messages], 'messageCount':len(messages),'toolNames':tools,
                     'payloadSha256':sha256(raw).hexdigest(),'presentMarkers':[m for m in MARKERS if m in text],
                     'credentialInPayload':secret in text or secret.encode() in raw,
                     'credentialInHeader':secret in self.headers.get('Authorization',''),
                     'toolReceiptIds':[m.get('tool_call_id') for m in messages if m.get('role')=='tool'],
                     'neutralConnection':len(messages)==1 and text.strip()=='Reply OK'}
                control['calls'].append(row);control['raw'].append(body)
                if secret in text or secret.encode() in raw:return self.respond(400,{'error':'synthetic credential leaked into prompt'})
                if MARK_C in text:return self.respond(400,{'error':'strict local test source illegally dispatched'})
                behavior=control['behavior']
                if behavior=='fail':return self.respond(503,{'error':'synthetic controlled failure'})
                if behavior=='hold':control['entered'].set();control['release'].wait(20)
                if behavior=='skill-text':message={'role':'assistant','content':json.dumps({'name':'inspect_scope','arguments':{'scope':'C2 测试'}})}
                elif behavior=='skill-native' and callable(control['skillResponder']):message=control['skillResponder'](body,row)
                elif 'cognisphere_connection_probe' in tools:
                    tool='cognisphere_connection_probe'
                    message={'role':'assistant','content':None,'tool_calls':[{'id':'c2-native-probe','type':'function','function':{'name':tool,'arguments':json.dumps({'challenge':'cognisphere-c1-probe'})}}]}
                elif AI_PROMPT in text:message={'role':'assistant','content':AI_REPLY}
                elif 'C2 生成更新版本' in text:message={'role':'assistant','content':AI_UPDATED}
                else:message={'role':'assistant','content':'C2 本机协议服务 '+alias+' 合成回复：OK'}
                self.respond(200,{'id':'c2-'+alias+'-synthetic','object':'chat.completion','choices':[{'index':0,'message':message,'finish_reason':'tool_calls' if message.get('tool_calls') else 'stop'}], 'usage':{'prompt_tokens':16,'completion_tokens':8,'total_tokens':24}})
        h=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        Thread(target=h.serve_forever,daemon=True).start()
        return h
    a,b=make('alpha'),make('beta')
    control['endpoints']={MODEL_A:f'http://127.0.0.1:{a.server_port}/v1',MODEL_B:f'http://127.0.0.1:{b.server_port}/v1'}
    try:yield control
    finally:
        control['release'].set()
        for h in (a,b):h.shutdown();h.server_close()


def note_capture(page,body,source):
    """Real manual capture, without projecting by mentioning a concept."""
    button(wb(page),'捕获想法').click();editor=page.get_by_role('dialog',name='笔记编辑')
    if not editor.is_visible():editor=page.get_by_role('dialog')
    expect(editor).to_be_visible(timeout=18000)
    editor.get_by_label('Markdown 原文').fill(body);editor.get_by_label('来源',exact=True).fill(source)
    with page.expect_response(response_is('POST','/api/v1/capture')) as saved:button(editor,'保存笔记').click()
    note=ok(saved.value);assert note['body']==body and note['source']==source and note['id']
    expect(editor.get_by_role('status')).to_contain_text('已保存')
    close_note_editor(page,editor)
    return note


def open_editor(page,note):
    # C2 renders Markdown, so do not require an entire raw fenced string to
    # appear in the default reader's innerText. Stable identity and real editor
    # input bytes are the correct contract.
    search=wb(page).get_by_role('searchbox',name='搜索知识、星系或天体')
    search.fill(note['id']);row=wb(page).locator(f'[data-note-id="{note["id"]}"]')
    expect(row).to_be_visible(timeout=18000);row.click()
    reader=page.locator('[data-v2r-reader]');expect(reader).to_have_attribute('data-entity-id',note['id'])
    button(reader,'编辑笔记').click();editor=page.get_by_role('dialog',name='笔记编辑')
    expect(editor).to_be_visible(timeout=18000)
    assert editor.get_by_label('Markdown 原文').input_value()==note['body']
    return editor


def relation_ui(page,note,target):
    editor=open_editor(page,note)
    editor.get_by_text('联系与合并',exact=True).click()
    editor.get_by_label('联系类型').select_option('依赖');editor.get_by_label('目标笔记').select_option(target['id'])
    with page.expect_response(response_is('PUT','/api/v1/links')) as linked:button(editor,'建立联系').click()
    value=ok(linked.value)
    [edge]=[l for l in value['links'] if l['node']==note['id'] and l['target']==target['id'] and l['kind']=='依赖']
    close_note_editor(page,editor);close_workbench_reader(page)
    return edge


def attach_file(page,evidence,note,name,content,url=None,path=None):
    """Actual user import and separate association; no implicit candidate."""
    before=table_snapshots(path) if path else {};editor=open_editor(page,note)
    editor.get_by_text('资料与附件',exact=True).click()
    field=editor.get_by_label('资料文件')
    expect(field).to_be_enabled(timeout=15000)
    field.set_input_files(dict(name=name,mimeType='text/markdown',buffer=content.encode('utf8')))
    expect(editor).to_contain_text(content,timeout=16000)
    with page.expect_response(lambda r:r.request.method=='POST' and '/api/v1/resources/' in r.url and 'save=true' in r.url) as saved:
        button(editor,'关联资料').click()
    result=ok(saved.value)
    expect(editor.locator('summary').filter(has_text=name)).to_be_visible(timeout=15000)
    if path:
        after=table_snapshots(path)
        for table in ('sky','knowledge_links','surface_knowledge_layout','verification','cognitive_tasks','contributions','weekly_reports'):
            assert before.get(table)==after.get(table),('ordinary attachment imported into formal graph',table)
    evidence.mark('actual_resource_import_association',noteId=note['id'],name=name,bodyDigest=sha256(content.encode()).hexdigest(),receiptFields=sorted(result))
    close_note_editor(page,editor);close_workbench_reader(page)


def fixture(page,evidence,url,path):
    # Names deliberately include synthetic private codes for JR101; two
    # independent domains contain same title, distinct note IDs and sources.
    g1=create(page,'新建星系','C2 计算机系统 '+PUBLIC_MARK,18,36,parent='',evidence=evidence,url=url)
    select(page,g1);p1=create(page,'新建行星','C2 系统缓存行星',42,0,parent=g1['id'],evidence=evidence,url=url)
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    g2=create(page,'新建星系','C2 算法领域',73,67,parent='',evidence=evidence,url=url)
    select(page,g2);p2=create(page,'新建行星','C2 算法缓存行星',67,100,parent=g2['id'],evidence=evidence,url=url)
    p3=create(page,'新建行星','C2 不公开测试 '+REMOVE_MARK,18,55,parent=g2['id'],evidence=evidence,url=url)
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    a=note_capture(page,BODY_A,SOURCE_A)
    b=note_capture(page,BODY_B.replace('不同领域不等于同一知识。','[共享原文](note:'+a['id']+')\n\n不同领域不等于同一知识。'),SOURCE_B)
    c=note_capture(page,BODY_C,SOURCE_C)
    assert len({a['id'],b['id'],c['id']})==3
    assert len(active_links(page,url))==0,'ordinary manual import automatically built graph'
    ap=place(page,evidence,url,path,p1,a);bp=place_referencing(page,evidence,url,path,p2,b,a);cp=place(page,evidence,url,path,p1,c)
    # Synthetic explicitly imported historical verification ONLY to obtain two
    # physical native buildings; not model grading or a claimed C2 learning.
    synthetic_historical_verification(page,evidence,url,path,ap)
    synthetic_historical_verification(page,evidence,url,path,bp)
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    ap=next(x for x in surface(page,url,path,p1)['plots'] if x['id']==ap['id'])
    bp=next(x for x in surface(page,url,path,p2)['plots'] if x['id']==bp['id'])
    assert ap['status']==bp['status']=='unlocked' and ap['stage']==bp['stage']==1
    edge=relation_ui(page,a,b)
    old=path/'knowledge'/f"{c['id']}.md"
    strict=path/'knowledge'/'严格本地';strict.mkdir(exist_ok=True)
    assert old.is_file() and old.resolve().is_relative_to(path.resolve())
    raw=old.read_bytes();old.rename(strict/old.name)
    assert (strict/old.name).read_bytes()==raw and local_notes(page,url)[c['id']]==c
    evidence.mark('explicit_fixture_filesystem_strict_local_move',noteId=c['id'],originalBytesDigest=sha256(raw).hexdigest(),historicalNoteIdUnchanged=True)
    identity=shared_identity(nav_api(page,url,path),a,[ap,bp])
    attach_file(page,evidence,a,ATTACH_MARK+'.md','C2 synthetic attachment private content '+ATTACH_MARK,url,path)
    attach_file(page,evidence,a,KEEP_MARK+'.md','C2 synthetic explicitly public attachment text '+KEEP_MARK,url,path)
    attach_file(page,evidence,c,STRICT_ATTACH_MARK+'.md','C2 strict synthetic attachment '+STRICT_ATTACH_MARK,url,path)
    assert set(local_notes(page,url))=={a['id'],b['id'],c['id']}
    evidence.mark('actual_two_galaxies_same_title_shared_original',galaxyIds=[g1['id'],g2['id']],planetIds=[p1['id'],p2['id']],noteIds=[a['id'],b['id'],c['id']],plotIds=[ap['id'],bp['id'],cp['id']],sameOriginal=identity,edge=edge['id'])
    return dict(g1=g1,g2=g2,p1=p1,p2=p2,p3=p3,a=a,b=b,c=c,ap=ap,bp=bp,cp=cp,edge=edge)


def original_from_two_buildings(page,evidence,url,path,data):
    """Actual stable original and ref from both real formal knowledge plots.
    Record selection history and no GPU, no inferred/pseudonymous copies.
    """
    before=workspace_digest(path);a=local_notes(page,url)[data['a']['id']]
    for plot in (data['ap'],data['bp']):
        root=desk_select(page,plot)
        selected=root.get_by_test_id('v2r-nav-selection')
        ref=selected.locator(f'[data-reference-id="{a["id"]}"]')
        expect(ref).to_be_visible()
        snapshot=desk_snapshot(root)
        ref.get_by_role('button',name=re.compile('^打开原始笔记')).click()
        reader=page.locator('[data-v2r-reader]');expect(reader).to_have_attribute('data-entity-id',a['id'],timeout=18000)
        expect(reader).to_have_attribute('data-knowledge-plot-context',plot['id'])
        expect(reader).to_contain_text(MARK_A)
        assert local_notes(page,url)[a['id']]==a
        expect(reader).to_contain_text(SOURCE_A)
        proof_no_gpu(page);evidence.shot(page,'actual-original-'+plot['id'].split(':')[-1])
        button(reader,'返回导航与路径').click();expect(root).to_be_visible(timeout=15000)
        assert desk_snapshot(root)==snapshot
        evidence.mark('actual_shared_original_read_return',plotId=plot['id'],noteId=a['id'],bodySha256=sha256(a['body'].encode()).hexdigest(),version=a['expected_version'],restored=snapshot)
    assert workspace_digest(path)==before
    proof_no_gpu(page)
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)


def ordinary_and_ai_generation(page,evidence,url,path,supplier,data):
    panel=open_guide(page)
    current=guide_api(page,url,path,'settings')
    if current['mode']!='local' or current['model']!=MODEL_A:save_mode(page,panel,url,path,'local',endpoint=supplier['endpoints'][MODEL_A],model=MODEL_A)
    original=local_notes(page,url);graph=active_links(page,url);before=table_snapshots(path)
    prompt=panel.get_by_role('textbox',name='消息',exact=True)
    n=len(supplier['calls']);prompt.fill(PROMPT_NORMAL)
    with page.expect_response(response_is('POST','/api/v2/guide/chat')) as response:button(panel,'发送').click()
    ok(response.value);assert len(supplier['calls'])==n+1 and not supplier['calls'][-1]['presentMarkers']
    assert local_notes(page,url)==original and active_links(page,url)==graph
    evidence.mark('ordinary_guide_no_original_or_write',supplierCall=supplier['calls'][-1],exactNotes=True,exactGraph=True)
    prompt.fill(AI_PROMPT)
    with page.expect_response(response_is('POST','/api/v2/guide/chat')) as response:button(panel,'发送').click()
    r=ok(response.value);assert r.get('replyOrigin',{}).get('receipt')
    assert local_notes(page,url)==original
    button(panel,'保存为 AI 笔记（待整理）').last.click()
    panel.get_by_label('候选主题（可选）',exact=True).fill('C2 合成候选，非学习掌握')
    assert local_notes(page,url)==original
    with page.expect_response(response_is('POST','/api/v2/guide/ai-note')) as response:button(panel,'确认保存 AI 笔记').click()
    ai=ok(response.value)
    assert ai['metadata']['kind']=='ai' and ai['metadata']['replyId']==r['replyOrigin']['replyId'] and ai['body']==AI_REPLY
    assert set(local_notes(page,url))==set(original)|{ai['id']}
    assert all(local_notes(page,url)[k]==v for k,v in original.items()) and active_links(page,url)==graph
    after=table_snapshots(path)
    for table in ('sky','knowledge_links','surface_knowledge_layout','verification','cognitive_tasks','contributions','weekly_reports'):
        assert before.get(table)==after.get(table),('AI note affected formal domain',table)
    close_guide(page,panel);proof_no_gpu(page)
    evidence.mark('explicit_AI_note_separate_pending',noteId=ai['id'],replyId=ai['metadata']['replyId'],noteVersion=ai['expected_version'],originalsAndFormalGraphUnchanged=True)
    data['ai']=ai
    return ai


def path_query(page,url,path,extra=None):
    return {'path':wire_path(page,url,path),**(extra or {})}


def post(page,url,path,endpoint,**body):
    return page.request.post(url+endpoint,headers=session_headers(page,url),data={**path_query(page,url,path),**body})


def library_detail(page,url,path,note,plot=None):
    response=page.request.get(url+'/api/v2/library/note/'+note['id'],params=path_query(page,url,path,{'plotId':plot['id']} if plot else None))
    result=ok(response);assert result['note']['id']==note['id'] and result['resolvedId']==note['id']
    return result


def library_search(page,url,path,query,scope=None,kind='all'):
    body={'query':query,'kind':kind}
    if scope:body['scopeId']=scope['id']
    result=ok(post(page,url,path,'/api/v2/library/search',**body))
    assert isinstance(result['results'],list)
    return result


def open_archive(page):
    wb(page).get_by_role('tab',name='知识库',exact=True).click()
    button(wb(page),'打开笔记档案').click()
    root=page.locator(SELECTORS['notes']);expect(root).to_be_visible(timeout=18000)
    return root


def measure_archive_accessibility(page,evidence,root,note_id,view,theme,size_tag):
    # Actual computed browser colors/compositing, selected title/source
    # contrast and fully opaque archive surface; not screenshot-only.
    selected=root.locator(f'button.v2r-note-result[aria-pressed=true][data-note-id="{note_id}"]')
    expect(selected).to_have_count(1);expect(selected).to_be_visible();selected.scroll_into_view_if_needed()
    measured=selected.evaluate("""e=>{
      const panel=e.closest('.v2r-panel'), sc=getComputedStyle(e), pc=getComputedStyle(panel), header=panel.querySelector(':scope > header');
      const desc=e.querySelector('small'), title=e.querySelector('strong');
      const chain=[];for(let node=panel;node;node=node.parentElement)chain.push(getComputedStyle(node).opacity);
      return {title:title.textContent,source:desc.textContent,fg:getComputedStyle(title).color,sourceFg:getComputedStyle(desc).color,rowBg:sc.backgroundColor,rowBorder:sc.borderLeftColor,rowShadow:sc.boxShadow,drawerBg:pc.backgroundColor,drawerImage:pc.backgroundImage,drawerFilter:pc.backdropFilter,headerBg:header?getComputedStyle(header).backgroundColor:null,ancestorOpacity:chain};
    }""")
    def rgba(text):
        values=re.findall(r'[0-9.]+',text);assert len(values) in (3,4),text
        parts=[float(x) for x in values];return parts[:3],parts[3] if len(parts)==4 else 1.
    def luma(rgb):
        def lin(v):
            v=v/255;return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
        r,g,b=map(lin,rgb);return .2126*r+.7152*g+.0722*b
    def contrast(a,b):
        x,y=sorted([luma(a),luma(b)]);return (y+.05)/(x+.05)
    fg,fa=rgba(measured['fg']);source,sa=rgba(measured['sourceFg']);bg,ba=rgba(measured['rowBg'])
    ratios=[contrast(fg,bg),contrast(source,bg)]
    assert min(ratios)>=4.5 and fa==sa==ba==1,('selected title/source contrast',measured,ratios)
    assert all(float(x)==1 for x in measured['ancestorOpacity']) and measured['drawerFilter']=='none',measured
    if theme=='lower-transparency':
        assert measured['drawerImage']=='none' and rgba(measured['drawerBg'])[1]==1,measured
    else:
        stops=re.findall(r'rgba?\([^)]*\)',measured['drawerImage'])
        assert 'linear-gradient' in measured['drawerImage'] and len(stops)>=2 and all(rgba(x)[1]==1 for x in stops),measured
    assert measured['headerBg'] and rgba(measured['headerBg'])[1]==1 and 'inset' in measured['rowShadow'],measured
    assert SOURCE_A in measured['source'] and 'C2 同名概念：缓存' in measured['title']
    panel=page.locator('.v2r-panel').filter(has=root);expect(panel).to_have_count(1)
    geometry=no_overflow(page,panel)
    evidence.shot(page,'actual-archive-readable-'+theme+'-'+size_tag+'-'+view)
    evidence.mark('actual_archive_selected_text_contrast_and_opaque_drawer',view=view,theme=theme,viewport=size_tag,noteId=note_id,titleContrast=ratios[0],sourceContrast=ratios[1],colors=measured,geometry=geometry)


def set_archive_low_transparency(page,enabled):
    # Real user preference only; do not toggle animation or fake CSS with JS.
    panel=manage(page);button(panel,'显示偏好 / Display').click()
    dialog=page.get_by_role('dialog',name='显示偏好 / Display');expect(dialog).to_be_visible()
    transparency=dialog.get_by_label(re.compile('降低透明度'));motion=dialog.get_by_label(re.compile('减少动态'))
    prior=motion.is_checked();transparency.set_checked(enabled);assert transparency.is_checked()==enabled and motion.is_checked()==prior
    button(dialog,'关闭显示偏好').click();close_manage(page,panel);proof_no_gpu(page)


def note_rendering_search(page,evidence,url,path,data,supplier):
    # UI draft debounce may legally complete a PREVIOUS explicit guide request
    # after its dialog closes. Wait for real server-persisted empty prompt and
    # two identical observations before freezing read-only baseline. Record
    # early state and digest rather than dropping any table from comparison.
    early=guide_api(page,url,path,'state');early_digest=workspace_digest(path)
    for _ in range(100):
        first=guide_api(page,url,path,'state')
        if first['prompt']=='':
            a_digest=workspace_digest(path);page.wait_for_timeout(200)
            second=guide_api(page,url,path,'state');b_digest=workspace_digest(path)
            if first==second and a_digest==b_digest:break
        page.wait_for_timeout(100)
    else:raise AssertionError('actual previously submitted guide prompt did not settle to durable empty state')
    before=workspace_digest(path);n=len(supplier['calls']);baseline_dump=workspace_dump(path);baseline_tables=table_snapshots(path)
    baseline_files={f.relative_to(path).as_posix():sha256(f.read_bytes()).hexdigest() for f in sorted(path.rglob('*')) if f.is_file() and f.suffix.lower() not in ('.db','.sqlite','.sqlite3','-wal','-shm') and not f.name.endswith(('-wal','-shm'))}
    baseline_state=guide_api(page,url,path,'state');baseline_settings=guide_api(page,url,path,'settings')
    evidence.mark('strict_read_only_baseline_durable_guide',earlyGuide=early,earlyDigest=early_digest,settledGuide=baseline_state,settledDigest=before,allMarkdownHashes={k:v for k,v in baseline_files.items() if k.endswith('.md')},tables=baseline_tables)
    checkpoints=[];last_digest=before
    def checkpoint(tag):
        nonlocal last_digest
        digest=workspace_digest(path);tables=table_snapshots(path);guide=guide_api(page,url,path,'state')
        changed=sorted(k for k in set(tables)|set(baseline_tables) if tables.get(k)!=baseline_tables.get(k))
        row=dict(tag=tag,digest=digest,changedSinceBaseline=changed,guide=guide,sameAsBaseline=digest==before)
        checkpoints.append(row)
        if digest!=last_digest:
            from difflib import unified_diff
            delta='\n'.join(unified_diff(baseline_dump,workspace_dump(path),fromfile='baseline',tofile=tag,lineterm=''))
            (evidence.output/('read-diff-'+tag+'.txt')).write_text(evidence.clean(delta),'utf8')
        last_digest=digest
    a,b,c,ai=(local_notes(page,url)[data[k]['id']] for k in ('a','b','c','ai'))
    hits=library_search(page,url,path,'C2 同名概念：缓存')['results']
    exact={h['noteId']:h for h in hits}
    assert {a['id'],b['id']}<=set(exact)
    assert exact[a['id']]['source']==SOURCE_A and exact[b['id']]['source']==SOURCE_B
    assert exact[a['id']]['galaxyIds']==[data['g1']['id']] or data['g1']['id'] in exact[a['id']]['galaxyIds']
    assert data['g2']['id'] in exact[b['id']]['galaxyIds']
    strict=library_detail(page,url,path,c)
    assert strict['strict'] and not strict['shareEligible']
    own=library_detail(page,url,path,a,data['ap']);other=library_detail(page,url,path,a,data['bp'])
    assert own['note']==other['note']==a
    assert {r['plotId'] for r in own['references']}=={data['ap']['id'],data['bp']['id']}
    assert [r['plotId'] for r in own['references'] if r['primary']]==[data['ap']['id']]
    assert len(own['attachments'])==2
    for item in own['attachments']:
        raw=page.request.get(url+'/api/v2/library/note/'+a['id']+'/attachment/'+item['id'],params=path_query(page,url,path))
        assert raw.ok and sha256(raw.body()).hexdigest()==item['digest'] and len(raw.body())==item['size']
    checkpoint('library-API-reads')
    original_from_two_buildings(page,evidence,url,path,data)
    checkpoint('two-building-read-and-reopen')
    # Read-only note shelf in the production knowledge tab, not the editor.
    # Real same-title search returns both stable IDs and disambiguating sources.
    root=open_archive(page)
    checkpoint('archive-open')
    with page.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/v2/library/search' and (r.request.post_data_json or {}).get('query')=='C2 同名概念：缓存') as response:
        root.get_by_label('搜索知识',exact=True).fill('C2 同名概念：缓存')
    rows=ok(response.value)
    assert {a['id'],b['id']}<={r['noteId'] for r in rows['results']}
    hit=root.locator(f'[data-note-id="{a["id"]}"]').first
    expect(hit).to_be_visible(timeout=15000)
    expect(root.locator(f'[data-note-id="{b["id"]}"]').first).to_be_visible(timeout=15000)
    expect(root).to_contain_text(SOURCE_A);expect(root).to_contain_text(SOURCE_B)
    hit.click();reader=page.get_by_role('dialog',name='笔记阅读');expect(reader).to_be_visible(timeout=15000)
    # Rendered Markdown must be actual formula, semantic code/table/chart and
    # not merely a screenshot or raw fenced text in a giant form.
    expect(reader.locator('[data-math=block] .katex')).to_be_visible()
    expect(reader.locator('[data-reader-code=python] code')).to_contain_text(CODE)
    expect(reader).to_contain_text(MARK_A)
    expect(reader).to_contain_text(MARK_A_TAIL)
    expect(reader.locator('table')).to_contain_text('42')
    expect(reader.locator('[data-reader-chart]')).to_contain_text('42')
    expect(reader).to_contain_text(SOURCE_A)
    expect(reader).to_contain_text('禁止远端图像')
    assert page.evaluate('window.__C2_SCRIPT_EXECUTED!==true')
    assert reader.locator('img[src*="c2-example.invalid"],script').count()==0
    assert not evidence.external
    evidence.mark('untrusted_markdown_html_and_remote_image_safe_text_only',noScriptExecution=True,noRemoteImageElement=True,externalAttempts=0)
    reader.locator('[data-math=block]').scroll_into_view_if_needed()
    evidence.shot(page,'actual-rendered-math-code-desktop')
    reader.locator('[data-reader-chart]').scroll_into_view_if_needed()
    evidence.shot(page,'actual-rendered-semantic-chart-desktop')
    # Actual UI attachment entry, native download bytes match local service
    # original checksum, not a substitute generated from a display caption.
    detail=reader.locator('.v2r-reader-attachments details').filter(has_text=ATTACH_MARK+'.md')
    expect(detail).to_be_visible();detail.locator('summary').click()
    with page.expect_download(timeout=20000) as dl:button(detail,'打开附件').click()
    saved=dl.value.path();raw=Path(saved).read_bytes()
    item=next(a for a in own['attachments'] if a['name']==ATTACH_MARK+'.md')
    assert sha256(raw).hexdigest()==item['digest']
    evidence.mark('actual_reader_attachment_download_exact_original',attachmentId=item['id'],bytes=len(raw),sha256=item['digest'])
    checkpoint('rendered-reader-attachment-download')
    proof_no_gpu(page);evidence.shot(page,'actual-rendered-math-code-table-chart-desktop')
    page.set_viewport_size(MOBILE);page.wait_for_timeout(450)
    expect(reader).to_be_visible()
    mobile=no_overflow(page,reader)
    pre=reader.locator('[data-reader-code=python] pre');pre.scroll_into_view_if_needed()
    box=pre.evaluate('e=>({clientWidth:e.clientWidth,scrollWidth:e.scrollWidth,rect:e.getBoundingClientRect().toJSON()})')
    assert box['scrollWidth']>box['clientWidth'] and box['rect']['left']>=0 and box['rect']['right']<=MOBILE['width']+1,('long code must scroll locally',box)
    evidence.shot(page,'actual-reader-mobile-long-code-scroll-contained')
    # Gesture actually changes horizontal position of fenced code only.
    # The document and enclosing modal retain zero horizontal overflow.
    original_scroll=pre.evaluate('e=>e.scrollLeft');rect=pre.bounding_box();assert rect
    page.mouse.move(rect['x']+rect['width']/2,rect['y']+rect['height']/2);page.mouse.wheel(420,0);page.wait_for_timeout(300)
    after_scroll=pre.evaluate('e=>e.scrollLeft')
    if after_scroll<=original_scroll:
        pre.focus();pre.press('ArrowRight');page.wait_for_timeout(200);after_scroll=pre.evaluate('e=>e.scrollLeft')
    assert after_scroll>original_scroll,('real local horizontal input must scroll long code',original_scroll,after_scroll,box)
    assert no_overflow(page,reader)['documentWidth']<=MOBILE['width']+1
    evidence.mark('actual_mobile_fenced_code_local_scroll_gesture',clientWidth=box['clientWidth'],scrollWidth=box['scrollWidth'],scrollBefore=original_scroll,scrollAfter=after_scroll,wholePageNoHorizontalOverflow=True)
    evidence.shot(page,'actual-reader-mobile-code-after-local-horizontal-gesture')
    button(reader,'查看原文').click()
    raw=reader.locator('[data-note-markdown-original]');expect(raw).to_be_visible()
    assert raw.inner_text()==a['body']
    evidence.shot(page,'actual-reader-mobile-raw-markdown')
    page.set_viewport_size(SIZE);page.wait_for_timeout(350)
    button(reader,'返回笔记列表').click();expect(reader).not_to_be_visible()
    expect(root).to_have_attribute('data-selected-note-id',a['id'])
    # Same selected stable ID preserved despite changing view or filtering;
    # actual relation graph should expose the A→B link, not a flat list.
    for kind in ('知识树','关系网络','列表'):
        button(root,kind).click();expect(root).to_have_attribute('data-selected-note-id',a['id'])
        assert root.get_by_label('搜索知识',exact=True).input_value()=='C2 同名概念：缓存'
        view={'知识树':'tree','关系网络':'network','列表':'list'}[kind]
        evidence.shot(page,'actual-note-archive-'+view)
        if view in ('network','list'):
            measure_archive_accessibility(page,evidence,root,a['id'],view,'standard','desktop')
            page.set_viewport_size(MOBILE);page.wait_for_timeout(300)
            expect(root).to_have_attribute('data-selected-note-id',a['id'])
            measure_archive_accessibility(page,evidence,root,a['id'],view,'standard','mobile')
            page.set_viewport_size(SIZE);page.wait_for_timeout(300)
    checkpoint('view-switches')
    root.get_by_label('搜索知识',exact=True).fill('')
    root.get_by_role('button',name=re.compile('^AI 笔记')).click()
    expect(root.locator(f'[data-note-id="{ai["id"]}"]').first).to_be_visible(timeout=15000)
    expect(root.locator(f'[data-note-id="{a["id"]}"]')).to_have_count(0)
    root.get_by_role('button',name=re.compile('^个人笔记')).click()
    expect(root.locator(f'[data-note-id="{a["id"]}"]').first).to_be_visible(timeout=15000)
    expect(root.locator(f'[data-note-id="{ai["id"]}"]')).to_have_count(0)
    evidence.shot(page,'actual-separate-personal-AI-note-archive')
    checkpoint('note-category-switches')
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    checkpoint('ordinary-page-reload')
    set_archive_low_transparency(page,True)
    root=open_archive(page)
    with page.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/v2/library/search' and (r.request.post_data_json or {}).get('query')=='C2 同名概念：缓存') as low_search:
        root.get_by_label('搜索知识',exact=True).fill('C2 同名概念：缓存')
    assert {a['id'],b['id']}<={r['noteId'] for r in ok(low_search.value)['results']}
    root.locator(f'[data-note-id="{a["id"]}"]').first.click();focused_archive=page.get_by_role('dialog',name='笔记阅读');expect(focused_archive).to_be_visible()
    expect(focused_archive).to_contain_text(SOURCE_A);button(focused_archive,'返回笔记列表').click();expect(focused_archive).not_to_be_visible()
    for kind,view in (('关系网络','network'),('列表','list')):
        button(root,kind).click();expect(root).to_have_attribute('data-selected-note-id',a['id'])
        measure_archive_accessibility(page,evidence,root,a['id'],view,'lower-transparency','desktop')
        page.set_viewport_size(MOBILE);page.wait_for_timeout(300)
        expect(root).to_have_attribute('data-selected-note-id',a['id'])
        measure_archive_accessibility(page,evidence,root,a['id'],view,'lower-transparency','mobile')
        page.set_viewport_size(SIZE);page.wait_for_timeout(300)
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    set_archive_low_transparency(page,False);checkpoint('archive-low-transparency-visual-read-only')
    # Deep exact hit is beyond 10k, not satisfied by a first-page search.
    # UI result must display the actual authoritative offset and exact match;
    # opening the result positions the real source, not only a keyword badge.
    off=a['body'].index(DEEP_MARK);assert off>10000
    with page.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/v2/library/search' and (r.request.post_data_json or {}).get('query')==DEEP_MARK) as response:
        wb(page).get_by_role('searchbox',name='搜索知识、星系或天体').fill(DEEP_MARK)
    rows=ok(response.value);[hit]=[r for r in rows['results'] if r['noteId']==a['id']]
    assert hit['matchOffset']==off and DEEP_MARK in hit['excerpt']
    result=wb(page).locator(f'[data-note-id="{a["id"]}"]');expect(result).to_be_visible(timeout=15000)
    expect(result.locator('[data-library-match-offset]')).to_have_attribute('data-library-match-offset',str(off),timeout=15000)
    result.click();focused=page.locator('[data-v2r-reader]');expect(focused).to_have_attribute('data-entity-id',a['id'])
    mark=focused.locator('[data-note-match-offset]');expect(mark).to_have_attribute('data-note-match-offset',str(off),timeout=15000);expect(mark).to_have_text(DEEP_MARK)
    evidence.shot(page,'actual-deep-search-open-exact-source-offset')
    close_workbench_reader(page)
    evidence.mark('actual_deep_exact_body_match_open_same_note',noteId=a['id'],offset=off,match=DEEP_MARK,excerptVerified=True,zeroProviderCalls=True)
    checkpoint('deep-exact-locator-close')
    after_dump=workspace_dump(path);after_files={f.relative_to(path).as_posix():sha256(f.read_bytes()).hexdigest() for f in sorted(path.rglob('*')) if f.is_file() and f.suffix.lower() not in ('.db','.sqlite','.sqlite3','-wal','-shm') and not f.name.endswith(('-wal','-shm'))}
    from difflib import unified_diff
    (evidence.output/'read-strict-full-before-after-sql-md.diff').write_text(evidence.clean('\n'.join(unified_diff(baseline_dump,after_dump,fromfile='before',tofile='after',lineterm=''))),'utf8')
    write_json(evidence.output/'read-strict-diagnostic.json',dict(before=before,after=workspace_digest(path),beforeTables=baseline_tables,afterTables=table_snapshots(path),beforeFiles=baseline_files,afterFiles=after_files,beforeGuide=baseline_state,afterGuide=guide_api(page,url,path,'state'),beforeSettings=baseline_settings,afterSettings=guide_api(page,url,path,'settings'),checkpoints=checkpoints))
    evidence.mark('read_strict_full_SQL_and_MD_comparison',sameDigest=workspace_digest(path)==before,changedTables=checkpoints[-1]['changedSinceBaseline'],sameOtherFiles=baseline_files==after_files,guideStateUnchanged=guide_api(page,url,path,'state')==baseline_state,checkpoints=checkpoints)
    assert len(supplier['calls'])==n,'strict local read/search or attachment called provider'
    assert workspace_digest(path)==before,'local read/search mutated workspace content'
    assert baseline_files==after_files and guide_api(page,url,path,'state')==baseline_state and guide_api(page,url,path,'settings')==baseline_settings
    evidence.mark('real_same_name_search_markdown_resources_and_local_only',notes=[a['id'],b['id']],sources=[SOURCE_A,SOURCE_B],strictNoteId=c['id'],aiId=ai['id'],originalsEqual=True,attachmentDigests=[item['digest'] for item in own['attachments']],codeGeometry=box,mobileGeometry=mobile,providerCalls=0,dbAndMarkdownUnchanged=True,zero3d=proof_no_gpu(page))


def edit_and_restore_personal(page,evidence,url,path,data):
    original=local_notes(page,url)[data['a']['id']]
    editor=open_editor(page,original)
    field=editor.get_by_label('Markdown 原文');field.fill(original['body']+'\n\nC2 explicit personal edit v2')
    expect(field).to_have_value(original['body']+'\n\nC2 explicit personal edit v2')
    with page.expect_response(response_is('POST','/api/v1/capture')) as saved:button(editor,'保存笔记').click()
    updated=ok(saved.value);assert updated['id']==original['id'] and updated['expected_version']!=original['expected_version']
    close_note_editor(page,editor);close_workbench_reader(page)
    reader=read_note_marker(page,updated,'C2 explicit personal edit v2')
    history=reader.locator('[data-v2r-note-history]');expect(history).to_be_visible(timeout=15000)
    history.get_by_text('版本历史',exact=True).click()
    row=history.locator(f'[data-note-version="{original["expected_version"]}"]');expect(row).to_be_visible(timeout=15000)
    before=workspace_digest(path);button(row,'预览版本').click()
    preview=history.locator('[data-v2r-history-preview]');expect(preview).to_be_visible(timeout=15000)
    assert preview.locator('[data-version-original]').inner_text()==original['body'] and workspace_digest(path)==before
    button(preview,'取消版本预览').click();assert workspace_digest(path)==before
    button(row,'预览版本').click();expect(preview).to_be_visible()
    evidence.shot(page,'actual-personal-note-version-preview')
    with page.expect_response(response_is('POST','/api/v2/library/note/'+original['id']+'/restore')) as restored:
        button(preview,'确认恢复此版本').click()
    record=ok(restored.value);record=record.get('note',record)
    assert record['id']==original['id'] and record['body']==original['body'] and record['source']==original['source']
    assert local_notes(page,url)[original['id']]==record
    detail=library_detail(page,url,path,record)
    assert updated['expected_version'] in {r['version'] for r in detail['versions']}
    assert {r['plotId'] for r in detail['references']}=={data['ap']['id'],data['bp']['id']}
    close_workbench_reader(page);proof_no_gpu(page)
    evidence.mark('actual_personal_history_cancel_confirm_same_identity',noteId=record['id'],originalVersion=original['expected_version'],editedVersion=updated['expected_version'],restoredVersion=record['expected_version'],exactOriginalBody=True,retainedHistory=True,unchangedReferences=True)
    data['a']=record


def edit_and_restore_AI(page,evidence,url,path,data,supplier):
    # AI-generated note exists only because the user explicitly requested the
    # signed reply and separate save. Deliberate human edits/restore retain its
    # AI-origin metadata, not a falsely claimed independent personal note.
    original=local_notes(page,url)[data['ai']['id']];calls=len(supplier['calls'])
    before=table_snapshots(path);editor=open_editor(page,original)
    new_body=original['body']+'\n\nC2 用户手工补充：测试 AI 笔记版本记录。'
    editor.get_by_label('Markdown 原文').fill(new_body)
    with page.expect_response(response_is('POST','/api/v1/capture')) as saved:button(editor,'保存笔记').click()
    updated=ok(saved.value);assert updated['id']==original['id'] and updated['body']==new_body
    assert updated['metadata']==original['metadata'] and updated['source']==original['source']
    close_note_editor(page,editor);close_workbench_reader(page)
    reader=read_note_marker(page,updated,'C2 用户手工补充')
    history=reader.locator('[data-v2r-note-history]');expect(history).to_be_visible(timeout=15000)
    history.get_by_text('版本历史',exact=True).click()
    row=history.locator(f'[data-note-version="{original["expected_version"]}"]');expect(row).to_be_visible(timeout=15000)
    snap=workspace_digest(path);button(row,'预览版本').click();preview=history.locator('[data-v2r-history-preview]');expect(preview).to_be_visible()
    assert preview.locator('[data-version-original]').inner_text()==original['body'] and workspace_digest(path)==snap
    evidence.shot(page,'actual-AI-origin-note-history-preview')
    with page.expect_response(response_is('POST','/api/v2/library/note/'+original['id']+'/restore')) as saved:button(preview,'确认恢复此版本').click()
    record=ok(saved.value);record=record.get('note',record)
    assert record['id']==original['id'] and record['body']==original['body'] and record['metadata']==original['metadata']
    assert updated['expected_version'] in {x['version'] for x in library_detail(page,url,path,record)['versions']}
    assert not library_detail(page,url,path,record)['references']
    after=table_snapshots(path)
    for table in ('sky','knowledge_links','surface_knowledge_layout','verification','cognitive_tasks','contributions','weekly_reports'):
        assert before.get(table)==after.get(table)
    assert len(supplier['calls'])==calls
    close_workbench_reader(page);proof_no_gpu(page)
    evidence.mark('actual_AI_note_explicit_human_edit_restore_immutable_origin',noteId=record['id'],originalVersion=original['expected_version'],editedVersion=updated['expected_version'],restoredVersion=record['expected_version'],originUnchanged=True,formalGraphUnchanged=True,providerCalls=0)
    data['ai']=record


def explicit_AI_placement(page,evidence,url,path,data):
    before=local_notes(page,url);ai=data['ai'];graph=active_links(page,url)
    plot=place(page,evidence,url,path,data['p1'],ai)
    assert plot['noteId']==ai['id'] and plot['status']=='pending' and plot['stage']==0
    assert local_notes(page,url)==before and ai==before[ai['id']]
    detail=library_detail(page,url,path,ai)
    assert [r['plotId'] for r in detail['references'] if r['primary']]==[plot['id']]
    assert not plot.get('evidenceTaskIds')
    # Formal explicit placement may add a projection link but must keep all
    # pre-existing actual relations and raw personal/AI note identities.
    assert all(link in active_links(page,url) for link in graph)
    data['aiPlot']=plot
    evidence.mark('explicit_AI_note_formal_migration_same_ID_not_mastery',noteId=ai['id'],plotId=plot['id'],version=ai['expected_version'],origin=ai['metadata']['replyId'],pending=True,evidenceCount=0)


def draft_reference_return(page,evidence,url,path,data):
    original=local_notes(page,url)[data['b']['id']]
    editor=open_editor(page,original);field=editor.get_by_label('Markdown 原文')
    draft=original['body']+'\n\n'+'\n'.join(f'C2 unsaved synthetic draft line {i}' for i in range(36))
    field.fill(draft);field.press('Control+End');field.press('ArrowLeft')
    snapshot=field.evaluate('e=>({value:e.value,start:e.selectionStart,end:e.selectionEnd,scroll:e.scrollTop})')
    before=workspace_digest(path)
    # The visible label contains a nested native select, whose computed
    # accessible name can include choice text. Scope to the actual label and
    # its actual select, preserving the stable ID rather than using index.
    choice=editor.locator('label').filter(has_text=re.compile('^查阅已有笔记')).locator('select')
    expect(choice).to_be_visible();choice.select_option(data['a']['id']);assert choice.input_value()==data['a']['id']
    button(editor,'打开参考笔记').click()
    ref=editor.get_by_test_id('v2r-draft-reference');expect(ref).to_be_visible(timeout=15000)
    expect(ref).to_contain_text(MARK_A);proof_no_gpu(page)
    evidence.shot(page,'actual-draft-reference-to-shared-source')
    button(ref,'返回草稿').click();expect(field).to_be_visible();page.wait_for_timeout(250)
    assert field.evaluate('e=>({value:e.value,start:e.selectionStart,end:e.selectionEnd,scroll:e.scrollTop})')==snapshot
    assert workspace_digest(path)==before
    evidence.mark('actual_unsaved_draft_reference_return_identity_position',noteId=original['id'],targetId=data['a']['id'],draftSha256=sha256(draft.encode()).hexdigest(),caret=snapshot['start'],scroll=snapshot['scroll'],noWrite=True)
    close_note_editor(page,editor);close_workbench_reader(page)
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    editor=open_editor(page,original)
    recoverable=editor.locator('[data-v2r-recoverable-draft]');expect(recoverable).to_be_visible(timeout=15000)
    button(recoverable,'恢复草稿').click();expect(editor.get_by_label('Markdown 原文')).to_have_value(draft)
    assert workspace_digest(path)==before
    evidence.shot(page,'actual-restored-unsaved-draft-after-reopen')
    evidence.mark('actual_durable_unsaved_draft_recovery',noteId=original['id'],draftSha256=sha256(draft.encode()).hexdigest(),originalUnchanged=True)
    close_note_editor(page,editor);close_workbench_reader(page)


def access_panel(panel):
    access=panel.locator(SELECTORS['author_panel']);expect(access).to_be_visible()
    if access.get_attribute('open') is None:access.get_by_text('资料、权限与预算',exact=True).click()
    expect(access.get_by_text('当前任务与预算',exact=True)).to_be_visible(timeout=15000)
    return access


def scope_read(page,url,path,scope):
    return ok(page.request.get(url+'/api/v2/guide/scopes/'+scope['id'],params=path_query(page,url,path)))


def materials_read(page,url,path,scope):
    return ok(page.request.get(url+'/api/v2/guide/materials',params=path_query(page,url,path,{'scopeId':scope['id']})))


def create_task_ui(page,access,url,path,name,galaxies,max_calls=2,max_chars=20000,parent=None):
    if parent:button(access,'创建子任务').click()
    access.get_by_label('任务名称').fill(name)
    names={g['id']:g['name'] for g in galaxies}
    for g in galaxies:access.get_by_role('checkbox',name=names[g['id']],exact=True).check()
    access.get_by_label('调用预算（次）').fill(str(max_calls))
    access.get_by_label('输入预算（字符）').fill(str(max_chars))
    endpoint='/api/v2/guide/scopes/'+parent['id']+'/fork' if parent else '/api/v2/guide/scopes'
    with page.expect_response(response_is('POST',endpoint)) as response:
        button(access,'确认建立子任务' if parent else '建立资料任务').click()
    scope=ok(response.value)
    assert scope['label']==name and set(scope['galaxyIds'])==set(names)
    assert scope['remainingCalls']==max_calls and scope['remainingInputChars']==max_chars
    if parent:assert scope['parentId']==parent['id']
    expect(access.get_by_test_id('v2r-guide-current-scope')).to_have_attribute('data-scope-id',scope['id'])
    return scope


def return_parent(page,access,parent):
    button(access,'返回父任务').click()
    expect(access.get_by_test_id('v2r-guide-current-scope')).to_have_attribute('data-scope-id',parent['id'])


def pick_material(page,access,url,path,scope,note,*,marker=None):
    rows=materials_read(page,url,path,scope)
    candidates=[m for m in rows if m.get('noteId',m['id'])==note['id']]
    if marker:candidates=[m for m in candidates if marker in m.get('excerpt','')]
    assert candidates,('real source absent in authorized catalog',note['id'],scope['id'])
    item=candidates[0]
    search=access.get_by_label('搜索来源');search.fill(note['source'])
    select=access.get_by_label('实际资料来源');expect(select.locator('option[value='+json.dumps(item['id'])+']')).to_have_count(1,timeout=15000)
    select.select_option(item['id']);assert select.input_value()==item['id']
    return item


def material_preview(page,access,scope,item,purpose,*,confirm):
    with page.expect_response(response_is('POST','/api/v2/guide/grant-preview')) as response:
        button(access,'预览本次外发片段').click()
    result=ok(response.value)
    assert result['scopeId']==scope['id'] and result['purpose']==purpose and result['material']['id']==item['id']
    assert result['material']['version']==item['version']
    excerpt=result['material']['excerpt']
    preview=access.get_by_test_id('v2r-guide-grant-preview');expect(preview).to_be_visible(timeout=15000)
    assert preview.locator('pre').first.inner_text()==excerpt and preview.locator('pre').last.inner_text()==purpose
    if not confirm:return result,None
    with page.expect_response(response_is('POST','/api/v2/guide/grant-confirm')) as response:
        button(preview,'确认授权本次片段').click()
    grant=ok(response.value)
    assert grant['scopeId']==scope['id'] and grant['materialId']==item['id'] and grant['purpose']==purpose and grant['version']==item['version']
    expect(access.get_by_test_id('v2r-guide-active-grant')).to_be_visible(timeout=15000)
    return result,grant


def reject_request(page,evidence,url,path,supplier,tag,scope,prompt,grant=None):
    n=len(supplier['calls']);data={'prompt':prompt,'scopeId':scope['id']}
    if grant:data['materialGrant']=grant['grantToken']
    response=post(page,url,path,'/api/v2/guide/chat',**data)
    assert response.status in (400,403,404,409,422,429),('expected pre-dispatch rejection',tag,response.status)
    assert len(supplier['calls'])==n,('rejected request sent to supplier',tag)
    evidence.mark('actual_adversarial_request_rejected_before_supplier_dispatch',scenario=tag,statusCode=response.status,taskId=scope['id'],providerCalls=0)
    return response.status


def actual_payload_equals_preview(supplier,expected,purpose,model,alias):
    raw=supplier['raw'][-1];row=supplier['calls'][-1]
    evidence_messages=[]
    for msg in raw['messages']:
        try:data=json.loads(msg.get('content',''))
        except (ValueError,TypeError):continue
        if isinstance(data,dict) and '资料' in data:evidence_messages.append(data['资料'])
    assert evidence_messages==[expected],('actual transmitted fragment differs from exact UI preview',evidence_messages)
    assert raw['messages'][-1]['content']==purpose and row['endpointAlias']==alias and row['model']==model
    assert MARK_A in expected and MARK_A_TAIL not in expected and MARK_B not in expected and MARK_C not in expected
    assert row['presentMarkers']==[MARK_A],('unapproved material leaked',row['presentMarkers'])
    assert not row['credentialInPayload'] and not row['credentialInHeader']
    return {'payloadSha256':row['payloadSha256'],'previewFragmentSha256':sha256(expected.encode()).hexdigest(),'exactPayloadMatch':True,'presentMarkers':row['presentMarkers'],'model':model,'endpointAlias':alias}


def save_policy_ui(page,access,galaxy,read,send):
    settings=access.locator('.cg-access-policy')
    if settings.get_attribute('open') is None:settings.get_by_text('星系资料权限',exact=True).click()
    settings.get_by_label('权限范围').select_option(galaxy['id'] if galaxy else '')
    settings.get_by_label('本地检索权限').select_option(read)
    settings.get_by_label('模型资料权限').select_option(send)
    with page.expect_response(response_is('PUT','/api/v2/library/policies')) as response:button(settings,'保存资料权限').click()
    result=ok(response.value)
    actual=result['default'] if not galaxy else next(r for r in result['domains'] if r['id']==galaxy['id'])
    assert (actual['read'],actual['send'])==(read,send)
    return result


def scope_authorization_budget(page,evidence,url,path,data,supplier):
    panel=open_guide(page)
    configured=guide_api(page,url,path,'settings')
    if configured['mode']!='local' or configured['model']!=MODEL_A:save_mode(page,panel,url,path,'local',endpoint=supplier['endpoints'][MODEL_A],model=MODEL_A)
    access=access_panel(panel);prompt=panel.get_by_role('textbox',name='消息',exact=True)
    # User explicitly configures permissive read/eligible-for-grant policies;
    # this is never a blanket authorization to transmit material.
    save_policy_ui(page,access,None,'allow','allow')
    for g in (data['g1'],data['g2']):save_policy_ui(page,access,g,'allow','allow')
    parent=create_task_ui(page,access,url,path,'C2 父任务：分章节分析',[data['g1'],data['g2']],5,50000)
    before=table_snapshots(path);n=len(supplier['calls'])
    # B asks same material but user explicitly rejects one exact preview.
    btask=create_task_ui(page,access,url,path,'C2 内部章节 B',[data['g1'],data['g2']],1,12000,parent)
    with page.expect_response(response_is('GET','/api/v2/guide/scopes/'+btask['id']+'/tools')) as response:
        button(access,'发现当前任务工具').click()
    tool_catalog=ok(response.value)
    expect(access.get_by_test_id('v2r-guide-scope-tools')).to_be_visible()
    assert {row['id'] for row in tool_catalog['capabilities']}=={'inspect_scope','search_sources','read_source'}
    assert not any(m in json.dumps(tool_catalog,ensure_ascii=False) for m in MARKERS)
    assert len(supplier['calls'])==n
    access.get_by_label('搜索来源').fill('C2 同名概念：缓存')
    with page.expect_response(response_is('POST','/api/v2/guide/scopes/'+btask['id']+'/search')) as response:
        button(access,'在当前任务中检索').click()
    rows=ok(response.value);assert data['a']['id'] in {row['noteId'] for row in rows['results']}
    entry=access.get_by_test_id('v2r-guide-scope-search').locator(f'[data-source-note-id="{data["a"]["id"]}"]')
    expect(entry).to_be_visible()
    with page.expect_response(response_is('GET','/api/v2/guide/scopes/'+btask['id']+'/notes/'+data['a']['id'])) as response:
        button(entry,'读取最小片段').click()
    read=ok(response.value);excerpt=access.get_by_test_id('v2r-guide-scope-read');expect(excerpt).to_be_visible()
    assert excerpt.locator('pre').inner_text()==read['excerpt'] and MARK_A in read['excerpt'] and MARK_A_TAIL not in read['excerpt']
    expect(access.get_by_test_id('v2r-guide-active-grant')).to_have_count(0)
    assert len(supplier['calls'])==n
    evidence.shot(page,'actual-internal-task-tools-scope-search-read-no-send')
    evidence.mark('T02_T08_T09_actual_task_discovery_search_minimal_local_read',taskId=btask['id'],sourceNoteId=data['a']['id'],toolIds=[r['id'] for r in tool_catalog['capabilities']],localExcerptDigest=sha256(read['excerpt'].encode()).hexdigest(),providerCalls=0,automaticGrant=False)
    prompt.fill(PROMPT_TASK_B);item_b=pick_material(page,access,url,path,btask,data['a'],marker=MARK_A)
    prev_b,_=material_preview(page,access,btask,item_b,PROMPT_TASK_B,confirm=False)
    assert len(supplier['calls'])==n
    evidence.shot(page,'actual-chapter-B-exact-preview-before-reject')
    button(access.get_by_test_id('v2r-guide-grant-preview'),'拒绝外发').click()
    expect(access.get_by_test_id('v2r-guide-grant-preview')).to_have_count(0)
    assert len(supplier['calls'])==n and prompt.input_value()==PROMPT_TASK_B
    evidence.mark('actual_chapter_B_refusal_no_dispatch',taskId=btask['id'],sourceId=data['a']['id'],previewDigest=sha256(prev_b['material']['excerpt'].encode()).hexdigest(),providerCalls=0,draftRetained=True)
    return_parent(page,access,parent)
    # A has the same physical source, but separate task identity + exact
    # purpose and signed one-time approval, with a single-call budget.
    atask=create_task_ui(page,access,url,path,'C2 内部章节 A',[data['g1'],data['g2']],1,12000,parent)
    # Actual long AI title is now a real formal source, not a dummy select
    # option. Verify new authorization UI fits mobile and retains ID.
    page.set_viewport_size(MOBILE);page.wait_for_timeout(400)
    prompt.fill(PROMPT_MATERIAL)
    ai_material=pick_material(page,access,url,path,atask,data['ai'])
    source_select=access.get_by_label('实际资料来源');source_select.scroll_into_view_if_needed()
    mobile_geometry=no_overflow(page,panel);source_rect=source_select.bounding_box()
    assert source_rect and source_rect['x']>=0 and source_rect['x']+source_rect['width']<=MOBILE['width']+1
    assert source_select.input_value()==ai_material['id']
    evidence.shot(page,'actual-C2-mobile-permission-source-long-title')
    evidence.mark('actual_mobile_C2_authorization_controls_contained',selectedSourceId=ai_material['id'],sourceRect=source_rect,geometry=mobile_geometry,providerCalls=0)
    page.set_viewport_size(SIZE);page.wait_for_timeout(350)
    scoped_rows=materials_read(page,url,path,atask)
    strict=[r for r in scoped_rows if r.get('noteId',r['id'])==data['c']['id']]
    assert strict and all(m['strict'] and not m.get('shareEligible',False) for m in strict)
    prompt.fill(PROMPT_MATERIAL);item=pick_material(page,access,url,path,atask,data['c'])
    expect(button(access,'预览本次外发片段')).to_be_disabled()
    evidence.shot(page,'actual-strict-local-material-cannot-preview-send')
    # Dedicated human-initiated scoped local tools may read the minimal
    # fragment (if its actual read policy allows) but no supplier grant.
    access.get_by_label('搜索来源').fill(MARK_C)
    with page.expect_response(response_is('POST','/api/v2/guide/scopes/'+atask['id']+'/search')) as found:
        button(access,'在当前任务中检索').click()
    result=ok(found.value);assert data['c']['id'] in {r['noteId'] for r in result['results']}
    strict_result=access.get_by_test_id('v2r-guide-scope-search').locator(f'[data-source-note-id="{data["c"]["id"]}"]')
    with page.expect_response(response_is('GET','/api/v2/guide/scopes/'+atask['id']+'/notes/'+data['c']['id'])) as read:
        button(strict_result,'读取最小片段').click()
    local=ok(read.value);view=access.get_by_test_id('v2r-guide-scope-read');expect(view).to_have_attribute('data-source-note-id',data['c']['id'])
    assert local['strict'] and not local['shareEligible'] and MARK_C in local['excerpt'] and view.locator('pre').inner_text()==local['excerpt']
    expect(access.get_by_test_id('v2r-guide-active-grant')).to_have_count(0)
    assert len(supplier['calls'])==n
    evidence.shot(page,'actual-strict-local-minimal-fragment-visible-not-sent')
    evidence.mark('actual_scoped_strict_local_minimal_read_no_external',noteId=data['c']['id'],taskId=atask['id'],minimalExcerptDigest=sha256(local['excerpt'].encode()).hexdigest(),sendEligible=False,providerCalls=0)
    # Ordinary guide retrieval retains the existing stricter exclusion of
    # strict local original/aliases. Explicit scoped local read is not a
    # permission to inject those records into general assistant retrieval.
    prompt.fill('检索 '+MARK_C)
    with page.expect_response(response_is('POST','/api/v2/retrieve')) as lookup:button(panel,'发送').click()
    lookup_data=ok(lookup.value);assert MARK_C not in json.dumps(lookup_data,ensure_ascii=False) and data['c']['id'] not in json.dumps(lookup_data,ensure_ascii=False)
    assert len(supplier['calls'])==n and set(local_notes(page,url))=={data[k]['id'] for k in ('a','b','c','ai')}
    assert scope_read(page,url,path,atask)['remainingCalls']==1
    evidence.mark('ordinary_guide_retrieval_excludes_strict_local_source_no_provider',taskId=atask['id'],noteId=data['c']['id'],strictSourceExcluded=True,providerCalls=0)
    prompt.fill(PROMPT_MATERIAL);item_a=pick_material(page,access,url,path,atask,data['a'],marker=MARK_A)
    preview,grant=material_preview(page,access,atask,item_a,PROMPT_MATERIAL,confirm=True)
    evidence.shot(page,'actual-chapter-A-explicit-material-grant')
    assert len(supplier['calls'])==n
    reject_request(page,evidence,url,path,supplier,'A grant used by distinct internal chapter B',btask,PROMPT_MATERIAL,grant)
    reject_request(page,evidence,url,path,supplier,'A grant changed purpose',atask,'C2 changed purpose (not approved)',grant)
    with page.expect_response(response_is('POST','/api/v2/guide/chat')) as response:button(panel,'发送').click()
    ok(response.value);assert len(supplier['calls'])==n+1
    match=actual_payload_equals_preview(supplier,preview['material']['excerpt'],PROMPT_MATERIAL,MODEL_A,'alpha')
    evidence.mark('actual_chapter_A_exact_approved_fragment_single_dispatch',scopeId=atask['id'],sourceId=data['a']['id'],**match)
    now=scope_read(page,url,path,atask);assert now['remainingCalls']==0
    # An already consumed one-time grant and exhausted task cannot dispatch.
    reject_request(page,evidence,url,path,supplier,'consumed grant replay',atask,PROMPT_MATERIAL,grant)
    prompt.fill('C2 调用预算耗尽后再试')
    with page.expect_response(response_is('POST','/api/v2/guide/chat')) as response:button(panel,'发送').click()
    assert response.value.status in (403,409,429) and len(supplier['calls'])==n+1
    expect(prompt).to_have_value('C2 调用预算耗尽后再试');evidence.shot(page,'actual-task-budget-exhaustion-draft-retained')
    return_parent(page,access,parent)
    current=scope_read(page,url,path,parent);assert current['remainingCalls']==4
    evidence.mark('actual_parent_shared_budget_child_A_charged_B_no_charge',parent=parent['id'],before=5,after=4,childA=atask['id'],childB=btask['id'])
    # Fresh unused grant then cancellation; an attacker cannot replay it.
    cancelled=create_task_ui(page,access,url,path,'C2 取消待发资料任务',[data['g1'],data['g2']],1,12000,parent)
    prompt.fill('C2 已确认但取消任务');it=pick_material(page,access,url,path,cancelled,data['a'],marker=MARK_A)
    _,cancel_grant=material_preview(page,access,cancelled,it,prompt.input_value(),confirm=True)
    with page.expect_response(response_is('POST','/api/v2/guide/scopes/'+cancelled['id']+'/cancel')) as response:button(access,'取消当前任务').click()
    cancellation=ok(response.value);assert cancellation['active'] is False
    expect(access.get_by_test_id('v2r-guide-current-scope')).to_have_attribute('data-scope-id',parent['id'])
    remaining=scope_read(page,url,path,parent);assert remaining['remainingCalls']==4
    expect(access.get_by_test_id('v2r-guide-active-grant')).to_have_count(0)
    rejected=reject_request(page,evidence,url,path,supplier,'cancelled scope unused grant',cancelled,'C2 已确认但取消任务',cancel_grant)
    assert prompt.input_value()=='C2 已确认但取消任务'
    evidence.mark('actual_cancelled_child_returns_parent_without_budget_refund',child=cancelled['id'],parent=parent['id'],childActive=False,parentRemaining=remaining['remainingCalls'],oldGrantRejected=rejected,draftRetained=True)
    with page.expect_response(response_is('POST','/api/v2/guide/scopes/'+parent['id']+'/cancel')) as response:button(access,'取消当前任务').click()
    assert ok(response.value)['active'] is False
    expect(access.get_by_test_id('v2r-guide-current-scope')).to_have_count(0)
    # Stricter cross-domain send policy on one reference galaxy prohibits
    # the canonical shared note's send from either galaxy.
    save_policy_ui(page,access,data['g2'],'allow','deny')
    cross=create_task_ui(page,access,url,path,'C2 跨星系受限任务',[data['g1'],data['g2']],2,12000)
    prompt.fill('C2 跨星系不得外发')
    shared=pick_material(page,access,url,path,cross,data['a'])
    assert shared.get('shareEligible') is False
    expect(button(access,'预览本次外发片段')).to_be_disabled()
    denied=post(page,url,path,'/api/v2/guide/grant-preview',scopeId=cross['id'],materialId=shared['id'],version=shared['version'],purpose=prompt.input_value())
    assert denied.status in (403,409) and len(supplier['calls'])==n+1
    expect(access).to_contain_text('当前资料不允许发送')
    evidence.shot(page,'actual-cross-galaxy-stricter-send-policy')
    # Cancelling then restrict the source read permission separately. Owner's
    # manual local library read remains legal, agent scope search excludes it.
    button(access,'取消当前任务').click();expect(access.get_by_test_id('v2r-guide-current-scope')).to_have_count(0)
    save_policy_ui(page,access,data['g2'],'deny','deny')
    restricted=create_task_ui(page,access,url,path,'C2 跨星系读取限制',[data['g1'],data['g2']],2,12000)
    found=ok(post(page,url,path,'/api/v2/guide/scopes/'+restricted['id']+'/search',query='C2 同名概念：缓存'))
    results=found.get('results',found) if isinstance(found,dict) else found
    assert not any(r.get('noteId')==data['a']['id'] for r in results)
    assert library_detail(page,url,path,data['a'])['note']['id']==data['a']['id']
    assert len(supplier['calls'])==n+1
    evidence.mark('actual_three_privacy_boundaries_read_export_supplier',sameSharedNote=data['a']['id'],crossReadDenied=True,strictLocalExternalDenied=True,explicitPreviewDenied=True,providerCallsFromRejectedBranches=0)
    button(access,'取消当前任务').click();expect(access.get_by_test_id('v2r-guide-current-scope')).to_have_count(0)
    save_policy_ui(page,access,data['g2'],'allow','allow')
    after=table_snapshots(path)
    for table in ('sky','knowledge_links','surface_knowledge_layout','verification','cognitive_tasks','contributions','weekly_reports'):
        assert before.get(table)==after.get(table),('scoped read or supplier call performed domain write',table)
    close_guide(page,panel);proof_no_gpu(page)


def update_note_ui(page,note,body,source):
    editor=open_editor(page,note)
    editor.get_by_label('Markdown 原文').fill(body)
    editor.get_by_label('来源',exact=True).fill(source)
    with page.expect_response(response_is('POST','/api/v1/capture')) as saved:button(editor,'保存笔记').click()
    updated=ok(saved.value);assert updated['id']==note['id'] and updated['body']==body and updated['source']==source
    close_note_editor(page,editor);close_workbench_reader(page)
    return updated


def fresh_grant(page,evidence,url,path,data,provider_model,supplier,name,purpose):
    panel=open_guide(page);access=access_panel(panel);prompt=panel.get_by_role('textbox',name='消息',exact=True)
    if access.get_by_test_id('v2r-guide-current-scope').is_visible():
        button(access,'取消当前任务').click();expect(access.get_by_test_id('v2r-guide-current-scope')).to_have_count(0)
    scope=create_task_ui(page,access,url,path,name,[data['g1'],data['g2']],2,12000)
    prompt.fill(purpose);item=pick_material(page,access,url,path,scope,data['a'],marker=MARK_A)
    preview,grant=material_preview(page,access,scope,item,purpose,confirm=True)
    assert grant['model']==provider_model
    return panel,access,scope,preview,grant


def scope_expiry_and_supplier_switch(page,evidence,url,path,data,supplier):
    old=local_notes(page,url)[data['a']['id']];before_calls=len(supplier['calls'])
    # Real creator note version edit invalidates previously issued unused
    # authorization (direct later replay exercises service, not disabled UI).
    panel,access,scope,preview,grant=fresh_grant(page,evidence,url,path,data,MODEL_A,supplier,'C2 版本失效负控','C2 旧版本授权不得复用')
    close_guide(page,panel)
    changed=update_note_ui(page,old,old['body']+'\n\nC2 合成原正文版本修订',old['source'])
    assert changed['expected_version']!=old['expected_version']
    reject_request(page,evidence,url,path,supplier,'source Markdown version changed',scope,grant['purpose'],grant)
    # Deliberate restore content through actual user editor; test source-field
    # change independently from prior body change and task ID change.
    current=update_note_ui(page,changed,old['body'],old['source']);data['a']=current
    panel,access,scope2,preview2,grant2=fresh_grant(page,evidence,url,path,data,MODEL_A,supplier,'C2 来源失效负控','C2 旧来源授权不得复用')
    close_guide(page,panel)
    renamed=update_note_ui(page,current,current['body'],current['source']+' · C2 synthetic source revised')
    assert renamed['expected_version']!=current['expected_version'] and renamed['body']==current['body']
    reject_request(page,evidence,url,path,supplier,'source metadata changed independently',scope2,grant2['purpose'],grant2)
    data['a']=update_note_ui(page,renamed,old['body'],old['source'])
    assert len(supplier['calls'])==before_calls
    # Switch actual configured endpoint/model, not merely choose a fake UI
    # option. Old signed approval cannot be re-used at another supplier.
    panel,access,scope3,preview3,grant3=fresh_grant(page,evidence,url,path,data,MODEL_A,supplier,'C2 服务切换失效负控','C2 旧供应商授权不得复用')
    save_mode(page,panel,url,path,'local',endpoint=supplier['endpoints'][MODEL_B],model=MODEL_B)
    expect(access.get_by_test_id('v2r-guide-active-grant')).to_have_count(0)
    expect(access.get_by_test_id('v2r-guide-current-scope')).to_have_count(0)
    reject_request(page,evidence,url,path,supplier,'provider endpoint and model changed',scope3,grant3['purpose'],grant3)
    assert len(supplier['calls'])==before_calls
    # Actual new supplier and new signed grant, not old material token reused.
    prompt=panel.get_by_role('textbox',name='消息',exact=True)
    scope4=create_task_ui(page,access,url,path,'C2 新供应商明确授权',[data['g1'],data['g2']],2,12000)
    purpose='C2 新供应商 B：仅使用本次所选片段。';prompt.fill(purpose)
    item=pick_material(page,access,url,path,scope4,data['a'],marker=MARK_A)
    preview4,grant4=material_preview(page,access,scope4,item,purpose,confirm=True)
    with page.expect_response(response_is('POST','/api/v2/guide/chat')) as sent:button(panel,'发送').click()
    ok(sent.value);assert len(supplier['calls'])==before_calls+1
    match=actual_payload_equals_preview(supplier,preview4['material']['excerpt'],purpose,MODEL_B,'beta')
    evidence.mark('actual_new_provider_requires_new_exact_authority',newScope=scope4['id'],oldScope=scope3['id'],**match)
    # Cancellation after one real in-flight request: supplier may already have
    # been called, no silent retry/late model candidate/graph/AI note writes.
    supplier['behavior']='hold';supplier['entered'].clear();supplier['release'].clear()
    count=len(supplier['calls']);baseline=table_snapshots(path);notes_before=local_notes(page,url)
    cancelled_prompt='C2 取消已发回环请求，保留草稿'
    prompt.fill(cancelled_prompt);button(panel,'发送').click()
    for _ in range(100):
        if supplier['entered'].is_set():break
        page.wait_for_timeout(60)
    assert supplier['entered'].is_set() and len(supplier['calls'])==count+1
    button(panel,'取消发送').click();expect(panel).to_contain_text('已取消发送',timeout=15000)
    supplier['release'].set();supplier['behavior']='normal';page.wait_for_timeout(400)
    expect(prompt).to_have_value(cancelled_prompt)
    assert len(supplier['calls'])==count+1 and local_notes(page,url)==notes_before
    after=table_snapshots(path)
    for table in ('sky','knowledge_links','surface_knowledge_layout','verification','cognitive_tasks','contributions','weekly_reports'):
        assert baseline.get(table)==after.get(table)
    evidence.shot(page,'actual-in-flight-cancel-draft-retained')
    evidence.mark('actual_inflight_provider_cancel_no_next_request',requestAlreadyTransmitted=True,providerCalls=1,noFreshDomainWrites=True,draftRetained=True)
    # Cancel-send is not cancel-task: the completed root remains active with
    # zero budget. Explicitly retire that task before testing a separate
    # domain; neither a spent grant nor its budget may be silently revived.
    remaining=scope_read(page,url,path,scope4);assert remaining['remainingCalls']==0
    expect(access.get_by_test_id('v2r-guide-active-grant')).to_have_count(0)
    with page.expect_response(response_is('POST','/api/v2/guide/scopes/'+scope4['id']+'/cancel')) as response:button(access,'取消当前任务').click()
    assert ok(response.value)['active'] is False
    expect(access.get_by_test_id('v2r-guide-current-scope')).to_have_count(0)
    expect(prompt).to_have_value(cancelled_prompt)
    evidence.mark('actual_exhausted_supplier_task_explicitly_cancelled',oldRemaining=remaining['remainingCalls'],active=False,draftRetained=True)
    close_guide(page,panel);proof_no_gpu(page)


def public_export(page,evidence,url,path,data,supplier,secret):
    before=workspace_digest(path);before_calls=len(supplier['calls'])
    original=library_detail(page,url,path,data['a'])
    by_name={a['name']:a for a in original['attachments']}
    private=by_name[ATTACH_MARK+'.md'];kept=by_name[KEEP_MARK+'.md']
    [strict_attachment]=library_detail(page,url,path,data['c'])['attachments']
    original_names={b['id']:b['name'] for b in state(page,url)[1]}
    downloads=[];confirmations=[]
    listener=lambda download:downloads.append(download.suggested_filename)
    request_listener=lambda request:confirmations.append(request.method) if request.method=='POST' and urlsplit(request.url).path=='/api/v2/public-template/confirm-export' else None
    page.on('download',listener);page.on('request',request_listener)
    panel=manage(page);button(panel,'公开模板').click()
    dialog=page.get_by_role('dialog',name='公开模板');expect(dialog).to_be_visible(timeout=16000)
    button(dialog,'制作模板').click()
    for g in (data['g1'],data['g2']):dialog.get_by_role('checkbox',name=g['name'],exact=True).check()
    dialog.get_by_text('选择公开资源和路线',exact=True).click()
    dialog.get_by_label('归属或起点').select_option(data['p1']['id'])
    dialog.get_by_label('公开资源编号').fill('ISBN:9780262033848');button(dialog,'加入公开书目').click()
    dialog.get_by_label('公开资源编号').fill('arXiv:1706.03762');button(dialog,'加入公开书目').click()
    dialog.get_by_label('路线终点').select_option(data['p2']['id']);button(dialog,'加入路线').click()
    dialog.get_by_label('路线终点').select_option(data['p3']['id']);button(dialog,'加入路线').click()

    def preview():
        with page.expect_response(response_is('POST','/api/v2/public-template/preview-export')) as response:button(dialog,'预览公开内容').click()
        r=ok(response.value);request=response.value.request.post_data_json
        root=dialog.get_by_test_id('v2r-public-preview');expect(root).to_be_visible(timeout=15000)
        assert set(r['package']) >= {'format','nodes','resources','routes'} and not downloads and not confirmations
        assert workspace_digest(path)==before
        return r,request,root

    initial,initial_req,root=preview()
    assert PUBLIC_MARK in json.dumps(initial['package'],ensure_ascii=False)
    assert initial['excluded']['attachments']>=3 and initial['excluded']['personalNotes']>=2
    denied_preview=post(page,url,path,'/api/v2/public-template/preview-export',**{k:v for k,v in initial_req.items() if k not in ('path','attachments')},attachments=[{'id':strict_attachment['id'],'nodeId':data['p1']['id'],'name':'测试绕过严格本地附件'}])
    assert denied_preview.status in (403,422) and not downloads and not confirmations
    assert initial['excluded'].get('aiNotes',0)>=1
    assert initial['excluded']['tagsAvailable'] is False and initial['excluded']['tags'] is None and initial['excluded']['tagNotice'] # do not fabricate a zero tag count
    assert '非正式知识关系' in initial['routeSemantics']
    evidence.shot(page,'actual-public-export-initial-private-preview')
    button(root,'取消导出').click();expect(root).to_have_count(0)
    assert not downloads and not confirmations and workspace_digest(path)==before
    evidence.mark('actual_public_preview_cancel_no_artifact',sourceUnchanged=True,previewCreated=True,downloadCount=0,confirmRequests=0)

    current,_,root=preview()
    # Change local recipient copy names and remove one actual node, one route
    # and one public bibliography item, leaving a different explicitly chosen
    # route and resource. Local private originals are not edited or deleted.
    g1row=root.locator(f'[data-public-source-id="{data["g1"]["id"]}"]');expect(g1row).to_be_visible()
    button(g1row,'替换为中性名称').click()
    p3row=root.locator(f'[data-public-source-id="{data["p3"]["id"]}"]');button(p3row,'移除此对象').click()
    resources=root.get_by_role('region',name='公开书目与关联')
    resources.locator('p').filter(has_text='arXiv:1706.03762').get_by_role('button',name='从副本移除此书目').click()
    # Extra route to the node marked for removal can be explicitly removed
    # while old preview is still visible, before regenerating recipient copy.
    resources.locator('p').filter(has_text=REMOVE_MARK).get_by_role('button',name='从副本移除此路线').click()
    expect(button(root,'确认并下载公开模板')).to_be_disabled()
    root.get_by_text('核对排除的附件',exact=True).click()
    excluded_private=root.locator(f'[data-excluded-attachment="{private["id"]}"]');expect(excluded_private).to_be_visible()
    strict_excluded=root.locator(f'[data-excluded-attachment="{strict_attachment["id"]}"]');expect(strict_excluded).to_be_visible()
    expect(button(strict_excluded,'加入附件元数据（不含原件）')).to_have_count(0)
    allowed=root.locator(f'[data-excluded-attachment="{kept["id"]}"]');expect(allowed).to_be_visible()
    allowed.get_by_label('公开附件名称 · '+kept['name']).fill('公开阅读材料一')
    allowed.get_by_label('附件公开归属 · '+kept['name']).select_option(data['p1']['id'])
    button(allowed,'加入附件元数据（不含原件）').click()
    expect(button(root,'确认并下载公开模板')).to_be_disabled()
    final,final_req,root=preview()
    assert final['package']['format']=='cognisphere.public.v2'
    assert len(final['package']['attachments'])==1
    att=final['package']['attachments'][0]
    node_mapping={item['id']:item['publicId'] for item in final['items']}
    assert att=={'node':node_mapping[data['p1']['id']],'name':'公开阅读材料一','mediaType':kept['mediaType'],'kind':'metadata-only'}
    assert data['p3']['id'] not in node_mapping
    assert final['package']['resources']==[{'node':node_mapping[data['p1']['id']],'reference':'ISBN:9780262033848'}]
    assert final['package']['routes']==[{'source':node_mapping[data['p1']['id']],'target':node_mapping[data['p2']['id']]}]
    expect(root.get_by_test_id('v2r-public-json')).to_have_count(1)
    root.get_by_text('核对实际导出 JSON（名称、字段、路线和资源）',exact=True).click()
    visible_json=root.get_by_test_id('v2r-public-json').inner_text()
    assert json.loads(visible_json)==final['package']
    assert not any(m in visible_json for m in MARKERS) and secret not in visible_json
    assert not any(identifier in visible_json for identifier in [data[k]['id'] for k in ('g1','g2','p1','p2','p3','a','b','c','ai')]+[private['id'],kept['id'],strict_attachment['id']])
    for hidden in ('expected_version','noteId','profileInstanceId','workspaceId','credential','receipt','sha256','digest','attachmentDetails'):
        assert hidden not in visible_json
    # Attempt stale approval from first preview after fields changed: reject
    # before actual UI confirmation and never turn it into a download.
    stale=post(page,url,path,'/api/v2/public-template/confirm-export',**{k:v for k,v in final_req.items() if k!='path'},previewToken=initial['previewToken'])
    assert stale.status in (409,422) and not downloads and workspace_digest(path)==before
    evidence.mark('actual_public_stale_preview_rejected',statusCode=stale.status,downloadCount=0,changedFieldsCannotReuseOldReceipt=True)
    evidence.shot(page,'actual-public-v2-exact-anonymous-recipient-preview')
    page.set_viewport_size(MOBILE);page.wait_for_timeout(450)
    assert no_overflow(page,dialog)['documentWidth']<=MOBILE['width']+1
    evidence.shot(page,'actual-public-export-mobile-preview-contained')
    page.set_viewport_size(SIZE)
    # Only after explicit user click does a real confirmed HTTP response and
    # browser download occur. Compare exact visible JSON bytes plus structure.
    with page.expect_response(response_is('POST','/api/v2/public-template/confirm-export')) as response:
        with page.expect_download(timeout=25000) as download:button(root,'确认并下载公开模板').click()
    package=ok(response.value);package=package.get('package',package)
    downloaded=Path(download.value.path()).read_bytes()
    assert json.loads(downloaded)==package==final['package']
    assert downloaded.decode('utf8')==visible_json
    assert len(downloads)==1 and len(confirmations)==1
    assert workspace_digest(path)==before and {b['id']:b['name'] for b in state(page,url)[1]}==original_names
    again=library_detail(page,url,path,data['a'])
    assert again['attachments']==original['attachments'] and again['note']==original['note']
    for item in again['attachments']:
        r=page.request.get(url+'/api/v2/library/note/'+data['a']['id']+'/attachment/'+item['id'],params=path_query(page,url,path));assert sha256(r.body()).hexdigest()==item['digest']
    assert len(supplier['calls'])==before_calls
    # The archive is purely synthetic and safe; retain actual byte artifact to
    # prove recipient package exactly matches explicit preview, no token.
    (evidence.output/'actual-confirmed-public-template.json').write_bytes(downloaded)
    evidence.mark('actual_public_export_exact_preview_confirm_artifact',format=package['format'],sha256=sha256(downloaded).hexdigest(),bytes=len(downloaded),nodes=len(package['nodes']),resources=len(package['resources']),routes=len(package['routes']),metadataAttachments=1,allLocalOriginalsExcluded=True,sourceUnchanged=True,exactPreviewBytes=True,actualDownloadCount=1,providerCalls=0)
    button(dialog,'关闭模板').click();close_manage(page,panel);proof_no_gpu(page)
    page.remove_listener('download',listener);page.remove_listener('request',request_listener)


def restored_instance_draft_isolation(page,evidence,url,path,volume,tmp,data,supplier,secret):
    # Actual same tab and same localStorage/session browser profile. Restore
    # retains stable workspaces/notes but allocates a new profileInstanceId.
    # Old unsaved draft is not part of backup and must not reappear in copy.
    original=local_notes(page,url)[data['b']['id']]
    source_state=ok(page.request.get(url+'/api/session'))
    before=workspace_digest(path);n=len(supplier['calls']);archive=tmp/'c2-data-only.zip'
    editor=open_editor(page,original)
    recover=editor.locator('[data-v2r-recoverable-draft]');expect(recover).to_be_visible(timeout=15000)
    button(recover,'恢复草稿').click()
    saved_draft=editor.get_by_label('Markdown 原文').input_value()
    assert 'C2 unsaved synthetic draft line 35' in saved_draft
    close_note_editor(page,editor);close_workbench_reader(page)
    panel=create_backup(page,evidence,url,path,archive,secret)
    assert workspace_digest(path)==before
    page.get_by_label('备份文件').set_input_files(archive)
    with page.expect_navigation(wait_until='domcontentloaded',timeout=30000):
        with page.expect_response(response_is('POST','/api/v1/restore'),timeout=30000) as restored:
            button(panel,'恢复并打开新工作区').click()
    assert restored.value.ok
    expect(wb(page)).to_be_visible(timeout=20000);proof_no_gpu(page)
    copy=Path(state(page,url)[0]['path']).resolve();copy_state=ok(page.request.get(url+'/api/session'))
    assert copy!=path.resolve() and copy.is_relative_to(volume.resolve())
    assert copy_state['workspaceId']==source_state['workspaceId'] and copy_state['profileInstanceId']!=source_state['profileInstanceId']
    assert guide_api(page,url,copy,'settings')['mode']=='skip' and not guide_api(page,url,copy,'settings')['configured']
    assert local_notes(page,url)[original['id']]==original
    assert library_detail(page,url,copy,data['c'])['strict']
    editor=open_editor(page,original)
    expect(editor.locator('[data-v2r-recoverable-draft]')).to_have_count(0)
    expect(editor.get_by_label('Markdown 原文')).to_have_value(original['body'])
    evidence.shot(page,'actual-same-stable-ID-restored-copy-no-old-local-draft')
    close_note_editor(page,editor);close_workbench_reader(page)
    reopen_workspace(page,evidence,url,path)
    assert ok(page.request.get(url+'/api/session'))['profileInstanceId']==source_state['profileInstanceId']
    assert workspace_digest(path)==before and len(supplier['calls'])==n
    editor=open_editor(page,original);recover=editor.locator('[data-v2r-recoverable-draft]');expect(recover).to_be_visible(timeout=15000)
    button(recover,'恢复草稿').click();expect(editor.get_by_label('Markdown 原文')).to_have_value(saved_draft)
    close_note_editor(page,editor);close_workbench_reader(page)
    evidence.mark('actual_same_tab_new_profile_draft_isolated_with_same_stable_ids',sameWorkspaceId=True,newProfileInstance=True,stableNoteId=original['id'],newCopyNoDraft=True,originalDraftRestored=True,originalDataUnchanged=True,providerCalls=0)


def actual_3d_readers(page,evidence,url,path,data,supplier):
    # S08 default proof is complete before this user-initiated opt-in. Two
    # real buildings unlocked by explicit synthetic historic fixtures, not
    # live grading, share one stable canonical note. Render only on request.
    page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
    before=workspace_digest(path);calls=len(supplier['calls'])
    canonical=local_notes(page,url)[data['a']['id']]
    raw_hash=sha256(canonical['body'].encode()).hexdigest()
    for role,g,p,plot in (('owner',data['g1'],data['p1'],data['ap']),('reference',data['g2'],data['p2'],data['bp'])):
        page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
        select(page,g);button(wb(page),'查看三维场景').click();draw(page,g['id'],[p['id']])
        scope=scene(page);scope.locator(f'[data-body-id="{p["id"]}"]').click();draw(page,p['id'],[p['id']])
        button(scope,'自由飞行').click();ready(page,p['id'])
        locate_plot(page,plot);actual_mesh_pick(page,evidence,plot,'actual-'+role+'-native-building',True)
        pose=read_pose(page);assert pose['selectedPlotId']==plot['id'] and pose['planetId']==p['id']
        before_pose={k:pose[k] for k in ('position','quaternion','forward','up','target','normal','heading','pitch','selectedPlotId','worldGenerationId')}
        if role=='owner':button(page.locator('[data-v2r-plot-details]'),'专注阅读').click()
        else:
            nav=page.locator('[data-v2r-flight-navigation]')
            # R08 exposed a real human-visible ambiguity: the two different
            # sources had identical button names. Test visible, authoritative
            # source metadata and real distinct accessible text before using
            # the stable ID to click the canonical note. No regex/title-only
            # fallback, and verify both desktop + real narrow sidebar box.
            refs=[]
            for source_note,source_text in ((canonical,SOURCE_A),(data['b'],SOURCE_B)):
                entry=nav.locator(f'button[data-reference-note-id="{source_note["id"]}"]')
                expect(entry).to_have_count(1);expect(entry).to_be_visible()
                subtitle=entry.locator('[data-reference-source]')
                expect(subtitle).to_be_visible();expect(subtitle).to_have_attribute('data-reference-source',source_text)
                expect(subtitle).to_contain_text(source_text)
                expect(entry).to_contain_text('C2 同名概念：缓存')
                owner=subtitle.get_attribute('data-reference-owner');assert owner
                refs.append({'noteId':source_note['id'],'source':source_text,'owner':owner,'accessibleName':entry.get_attribute('aria-label'),'visibleText':entry.inner_text()})
            assert refs[0]['accessibleName']!=refs[1]['accessibleName'] and refs[0]['visibleText']!=refs[1]['visibleText']
            assert refs[0]['owner']!=refs[1]['owner']
            side=page.get_by_test_id('v2r-flight-side')
            ref=nav.locator(f'button[data-reference-note-id="{canonical["id"]}"]')
            layouts=[]
            for view,tag in ((SIZE,'desktop'),(MOBILE,'mobile')):
                page.set_viewport_size(view);page.wait_for_timeout(350)
                ref.scroll_into_view_if_needed();bounds=no_overflow(page,side)
                buttons=nav.locator('button[data-reference-note-id]').evaluate_all("els=>els.map(e=>({id:e.dataset.referenceNoteId,rect:e.getBoundingClientRect().toJSON(),label:e.innerText,clientWidth:e.clientWidth,scrollWidth:e.scrollWidth}))")
                region=bounds['scope']['rect'];assert len(buttons)==2
                assert all(b['rect']['left']>=region['left']-1 and b['rect']['right']<=region['right']+1 and b['scrollWidth']<=b['clientWidth']+1 for b in buttons),buttons
                evidence.shot(page,'actual-3d-distinct-same-title-reference-sources-'+tag)
                layouts.append({'view':tag,'sidebar':bounds,'buttons':buttons})
            page.set_viewport_size(SIZE);page.wait_for_timeout(350)
            assert {k:read_pose(page)[k] for k in before_pose}==before_pose
            evidence.mark('actual_3D_same_title_reference_names_sources_and_stable_ids_distinct',plotId=plot['id'],references=refs,layouts=layouts)
            ref.click()
        reader=page.locator('[data-v2r-flight-reader]');expect(reader).to_be_visible(timeout=15000)
        expect(reader).to_have_attribute('data-note-id',canonical['id'],timeout=15000)
        expect(reader).to_have_attribute('data-reader-plot-context',plot['id'])
        expect(reader).to_contain_text(MARK_A);expect(reader).to_contain_text(SOURCE_A)
        expect(reader.locator('[data-v2r-library-privacy]')).to_have_attribute('data-library-state','ready',timeout=15000)
        expect(reader.locator('[data-math=block] .katex')).to_be_visible()
        expect(reader.locator('[data-reader-chart]')).to_be_visible()
        expect(reader).to_contain_text(ATTACH_MARK+'.md')
        assert page.evaluate('window.__C2_SCRIPT_EXECUTED!==true') and not evidence.external
        native_before=graphics(page)['draws'];page.wait_for_timeout(400);settled=graphics(page)['draws']
        page.wait_for_timeout(500);assert graphics(page)['draws']==settled and settled>=native_before
        evidence.shot(page,'actual-3d-'+role+'-shared-reader-no-draw')
        if role=='owner':
            page.set_viewport_size(MOBILE);page.wait_for_timeout(350)
            mobile=no_overflow(page,reader);assert graphics(page)['draws']==settled
            evidence.shot(page,'actual-3d-shared-reader-mobile-no-draw')
            evidence.mark('actual_3d_focused_reader_mobile_no_horizontal_overflow',geometry=mobile,drawsWhileFocused=0)
            page.set_viewport_size(SIZE);page.wait_for_timeout(300);assert graphics(page)['draws']==settled
        button(reader,'查看原文').click();raw=reader.locator('[data-note-markdown-original]');expect(raw).to_be_visible()
        assert sha256(raw.inner_text().encode()).hexdigest()==raw_hash
        button(reader,'返回建筑详情').click();expect(reader).not_to_be_visible();ready(page,p['id'])
        returned=read_pose(page)
        assert {k:returned[k] for k in before_pose}==before_pose,('camera/selection did not restore exact 3D pre-read pose',role)
        evidence.mark('actual_3d_shared_original_focus_and_exact_return',role=role,plotId=plot['id'],knowledgeId=plot['knowledgeId'],noteId=canonical['id'],version=canonical['expected_version'],bodyDigest=raw_hash,drawsDuringFocus=0,cameraAndSelectionExact=True,permissionVisible=True,attachmentsVisible=True)
        button(page.locator(FLIGHT),'返回轨道视角').click();expect(scope).to_be_visible(timeout=20000)
        button(scope,'返回工作台').click();expect(wb(page)).to_be_visible();expect(scene(page)).to_have_count(0)
        assert graphics(page)['canvases']==0
    assert workspace_digest(path)==before and len(supplier['calls'])==calls and not evidence.external
    evidence.mark('actual_opt_in_3d_both_buildings_read_same_original_no_data_writes',nativeBuildings=2,noteId=canonical['id'],originalUnchanged=True,providerCalls=0)


def c1_settings_regression(page,evidence,url,path,supplier,secret):
    panel=open_guide(page);prompt=panel.get_by_role('textbox',name='消息',exact=True)
    draft='C2 模型切换合成草稿，未经明确授权不在线发送。';prompt.fill(draft)
    settings=guide_api(page,url,path,'settings');assert settings['mode']=='skip'
    before=len(supplier['calls'])
    config,online=save_mode(page,panel,url,path,'online',endpoint='https://c2-provider-test.invalid/v1',model='c2-fake-online',key=secret)
    assert online['configured'] and secret not in json.dumps(online)
    expect(button(config,'测试连接')).to_be_disabled()
    denied=post(page,url,path,'/api/v2/guide/test',kind='connection')
    assert denied.status==403 and len(supplier['calls'])==before
    config,offline=save_mode(page,panel,url,path,'skip');assert offline['mode']=='skip'
    expect(prompt).to_have_value(draft)
    config,local=save_mode(page,panel,url,path,'local',endpoint=supplier['endpoints'][MODEL_A],model=MODEL_A)
    expect(prompt).to_have_value(draft)
    supplier['behavior']='fail'
    with page.expect_response(response_is('POST','/api/v2/guide/test')) as response:button(config,'测试连接').click()
    assert guide_api(page,url,path,'settings')['connection']=='failed'
    supplier['behavior']='normal'
    with page.expect_response(response_is('POST','/api/v2/guide/test')) as response:button(config,'测试连接').click()
    assert guide_api(page,url,path,'settings')['connection']=='ok'
    with page.expect_response(response_is('POST','/api/v2/guide/test')) as response:button(config,'测试工具调用').click()
    assert guide_api(page,url,path,'settings')['nativeTools']=='supported'
    recent=supplier['calls'][before:];assert len(recent)==3 and recent[0]['neutralConnection'] and recent[1]['neutralConnection'] and recent[2]['toolNames']==['cognisphere_connection_probe']
    assert not any(c['presentMarkers'] or c['credentialInPayload'] for c in recent)
    evidence.shot(page,'C1-model-modes-and-distinct-probes-regression')
    evidence.mark('C1_settings_three_modes_draft_neutral_probe_native_protocol_regression',draftRetained=True,onlineNotDispatched=True,localFailureRetry=True,actualNativeTools=True,neutralCalls=3)
    close_guide(page,panel);proof_no_gpu(page)


def c2_native_scoped_skill(page,evidence,url,path,data,supplier):
    panel=open_guide(page);access=access_panel(panel);scope=create_task_ui(page,access,url,path,'C2 原生工具范围检查',[data['g1'],data['g2']],2,12000)
    registry=ok(page.request.get(url+'/api/v2/guide/skills',params=path_query(page,url,path)))
    builtin=next(s for s in registry['skills'] if s['id']=='builtin:domain')
    manager=panel.get_by_test_id('v2r-skill-editor')
    if not manager.is_visible():panel.get_by_text('Skill 工作流',exact=True).click()
    manager.locator('[data-skill-id="builtin:domain"]').click();button(manager,'在对话中 @Skill').click()
    prompt=panel.get_by_role('textbox',name='消息',exact=True)
    prompt.fill('@Skill builtin:domain C2 原生只读任务范围检查')
    def response(body,row):
        tool_receipts=[m for m in body['messages'] if m.get('role')=='tool']
        if not tool_receipts:
            assert row['toolNames']==['inspect_scope'] and not row['presentMarkers']
            return {'role':'assistant','content':None,'tool_calls':[{'id':'C2-actual-native-inspect','type':'function','function':{'name':'inspect_scope','arguments':json.dumps({'scope':'C2 actual scoped test'})}}]}
        [message]=tool_receipts;receipt=json.loads(message['content'])
        assert message['tool_call_id']=='C2-actual-native-inspect' and receipt['callId']=='C2-actual-native-inspect' and receipt['writesPerformed']==0
        assert not row['toolNames'] and not row['presentMarkers']
        row['matchingNativeReceipt']=True
        return {'role':'assistant','content':'C2 原生只读范围核对完成'}
    supplier['skillResponder']=response;supplier['behavior']='skill-native';n=len(supplier['calls']);baseline=table_snapshots(path)
    with page.expect_response(response_is('POST','/api/v2/guide/chat'),timeout=25000) as call:button(panel,'发送').click()
    returned=ok(call.value);receipt=returned['toolReceipt']
    assert returned['followup'] and receipt['writesPerformed']==0 and receipt['callId']=='C2-actual-native-inspect'
    assert receipt['skillId']==builtin['id'] and receipt['skillVersion']==builtin['version']
    assert len(supplier['calls'])==n+2 and supplier['calls'][-1].get('matchingNativeReceipt')
    assert scope_read(page,url,path,scope)['remainingCalls']==0
    after=table_snapshots(path)
    for table in ('sky','knowledge_links','surface_knowledge_layout','verification','cognitive_tasks','contributions','weekly_reports'):
        assert baseline.get(table)==after.get(table)
    supplier['behavior']='normal';evidence.shot(page,'C2-scoped-native-tool-matched-receipt-followup-budget')
    evidence.mark('T02_T05_scoped_native_SKILL_matching_receipt_budget_no_source_leak',scopeId=scope['id'],matchedCallId=receipt['callId'],twoActualCalls=True,remainingCalls=0,sourceMarkers=[],domainWrites=0)
    button(access,'取消当前任务').click();expect(access.get_by_test_id('v2r-guide-current-scope')).to_have_count(0)
    loaded=panel.get_by_test_id('v2r-loaded-skill')
    if loaded.is_visible():button(loaded,'取消 Skill').click()
    # Same actual native operation with input character limit greater than the
    # raw human prompt, but below the full tool/Skill payload. Admission must
    # count full outbound input before doing any provider call.
    tiny=create_task_ui(page,access,url,path,'C2 原生调用完整载荷超预算',[data['g1'],data['g2']],2,80)
    if not manager.is_visible():panel.get_by_text('Skill 工作流',exact=True).click()
    manager.locator('[data-skill-id="builtin:domain"]').click();button(manager,'在对话中 @Skill').click()
    short='@Skill builtin:domain C2 检查';assert len(short)<80
    prompt.fill(short);n=len(supplier['calls'])
    with page.expect_response(response_is('POST','/api/v2/guide/chat')) as denied:button(panel,'发送').click()
    assert denied.value.status==429 and len(supplier['calls'])==n
    assert scope_read(page,url,path,tiny)['remainingCalls']==2
    expect(prompt).to_have_value(short)
    evidence.shot(page,'actual-native-complete-payload-input-budget-rejected')
    evidence.mark('actual_native_full_payload_exceeds_character_budget_before_send',humanPromptChars=len(short),inputLimit=80,statusCode=429,providerCalls=0,remainingCalls=2)
    button(access,'取消当前任务').click();expect(access.get_by_test_id('v2r-guide-current-scope')).to_have_count(0)
    if loaded.is_visible():button(loaded,'取消 Skill').click()
    close_guide(page,panel);proof_no_gpu(page)


def project_note_ui(page,note,new_planet,old_planet=None):
    editor=open_editor(page,note);editor.get_by_text('笔记投影',exact=True).click()
    if old_planet:
        with page.expect_response(response_is('PUT','/api/v1/links')) as removed:
            button(editor,'移除投影 · '+old_planet['name']).click()
        result=ok(removed.value)
        assert not any(x['node']==note['id'] and x['target']==old_planet['id'] and x['kind']=='投影' for x in result['links'])
    editor.get_by_label('投影至').select_option(new_planet['id'])
    with page.expect_response(response_is('PUT','/api/v1/links')) as added:
        button(editor,'添加投影').click()
    result=ok(added.value)
    assert any(x['node']==note['id'] and x['target']==new_planet['id'] and x['kind']=='投影' for x in result['links'])
    close_note_editor(page,editor);close_workbench_reader(page)


def live_scope_membership_move(page,evidence,url,path,data,supplier):
    # Separate explicit projected source so moving its *domain membership*
    # does not modify the user-approved primary/reference layout of A/B.
    # The raw note/version remains unchanged throughout, independent of the
    # two source-version/metadata expiry cases above.
    note=note_capture(page,'# C2 迁移范围夹具\n\n'+MOVE_MARK,'C2 synthetic movable source')
    project_note_ui(page,note,data['p1'])
    panel=open_guide(page);access=access_panel(panel);prompt=panel.get_by_role('textbox',name='消息',exact=True)
    scope=create_task_ui(page,access,url,path,'C2 A域旧任务权限',[data['g1']],2,12000)
    purpose='C2 迁移前明确授权来源';prompt.fill(purpose)
    item=pick_material(page,access,url,path,scope,note,marker=MOVE_MARK)
    _,grant=material_preview(page,access,scope,item,purpose,confirm=True)
    n=len(supplier['calls']);close_guide(page,panel)
    project_note_ui(page,note,data['p2'],data['p1'])
    assert local_notes(page,url)[note['id']]==note
    current=library_detail(page,url,path,note);assert current['galaxyIds']==[data['g2']['id']]
    response=page.request.get(url+'/api/v2/guide/scopes/'+scope['id']+'/notes/'+note['id'],params=path_query(page,url,path))
    assert response.status in (403,409)
    search=post(page,url,path,'/api/v2/guide/scopes/'+scope['id']+'/search',query=MOVE_MARK)
    if search.ok:assert not any(x['noteId']==note['id'] for x in search.json()['results'])
    else:assert search.status in (403,409)
    catalog=page.request.get(url+'/api/v2/guide/materials',params=path_query(page,url,path,{'scopeId':scope['id']}))
    if catalog.ok:assert not any(x.get('noteId',x.get('id'))==note['id'] for x in catalog.json())
    else:assert catalog.status in (403,409)
    reject_request(page,evidence,url,path,supplier,'unchanged original moved A→B invalidates old scope',scope,purpose,grant)
    panel=open_guide(page);access=access_panel(panel)
    if access.get_by_test_id('v2r-guide-current-scope').is_visible():button(access,'取消当前任务').click()
    fresh=create_task_ui(page,access,url,path,'C2 B域新范围',[data['g2']],2,12000)
    prompt=panel.get_by_role('textbox',name='消息',exact=True);prompt.fill('C2 新域允许本地查阅')
    candidate=pick_material(page,access,url,path,fresh,note,marker=MOVE_MARK)
    assert candidate['sourceVersion']==note['expected_version'] and candidate['version']!=item['version']
    material_preview(page,access,fresh,candidate,prompt.input_value(),confirm=False)
    button(access.get_by_test_id('v2r-guide-grant-preview'),'拒绝外发').click()
    assert len(supplier['calls'])==n
    close_guide(page,panel)
    # Return to old physical domain with identical bytes; authority already
    # invalidated by scope/membership epoch, so the old token must not revive.
    project_note_ui(page,note,data['p1'],data['p2'])
    assert local_notes(page,url)[note['id']]==note
    reject_request(page,evidence,url,path,supplier,'A→B→A membership ABA old authorization remains expired',scope,purpose,grant)
    evidence.mark('actual_scope_membership_movement_same_note_and_version_old_authority_invalid',noteId=note['id'],rawVersion=note['expected_version'],oldScope=scope['id'],newScope=fresh['id'],newScopeSourceVisible=True,oldScopeReadCatalogAndGrantRejected=True,abaReplayRejected=True,providerCalls=0)


def run(browser,evidence,temp,supplier,secret):
    data_dir=temp/'runtime';data_dir.mkdir();page=None;ctx=None
    try:
        with server(data_dir,spare_port(),1) as (url,volume):
            ctx,page=evidence.page(browser,url)
            ctx.add_init_script(TRACE)
            ctx.add_init_script("Object.defineProperty(window,'showSaveFilePicker',{value:undefined,configurable:true})")
            page.goto(url,wait_until='domcontentloaded')
            path=new_workspace(page,evidence,url,volume,'C2 合成个人资料与隐私验收')
            proof_no_gpu(page);geometry=no_overflow(page,wb(page));evidence.shot(page,'C1-default-workbench-regression-desktop')
            page.set_viewport_size(MOBILE);page.wait_for_timeout(300);proof_no_gpu(page);no_overflow(page,wb(page));evidence.shot(page,'C1-default-workbench-regression-mobile')
            page.set_viewport_size(SIZE)
            evidence.mark('C1_default_lightweight_home_regression',zero3d=proof_no_gpu(page),desktopGeometry=geometry)
            evidence.mark('start_real_C2_fixtures');data=fixture(page,evidence,url,path)
            evidence.mark('start_C1_settings_regression');c1_settings_regression(page,evidence,url,path,supplier,secret)
            evidence.mark('start_explicit_AI_generation');ordinary_and_ai_generation(page,evidence,url,path,supplier,data)
            evidence.mark('start_note_reader_same_source_search_resources');note_rendering_search(page,evidence,url,path,data,supplier)
            evidence.mark('start_personal_and_AI_history');edit_and_restore_personal(page,evidence,url,path,data);edit_and_restore_AI(page,evidence,url,path,data,supplier)
            explicit_AI_placement(page,evidence,url,path,data)
            evidence.mark('start_draft_reference_recovery');draft_reference_return(page,evidence,url,path,data)
            evidence.mark('start_native_scoped_skill');c2_native_scoped_skill(page,evidence,url,path,data,supplier)
            evidence.mark('start_scope_and_permission_budget');scope_authorization_budget(page,evidence,url,path,data,supplier)
            evidence.mark('start_stale_grants_and_provider_switch');scope_expiry_and_supplier_switch(page,evidence,url,path,data,supplier)
            evidence.mark('start_live_scope_membership_movement');live_scope_membership_move(page,evidence,url,path,data,supplier)
            evidence.mark('start_exact_public_preview_export');public_export(page,evidence,url,path,data,supplier,secret)
            evidence.mark('start_same_tab_restored_copy_draft_isolation');restored_instance_draft_isolation(page,evidence,url,path,volume,temp,data,supplier,secret)
            # Independent user-initiated 3D regression only AFTER local read,
            # search, editing, draft restore and export have all proved zero GPU.
            evidence.mark('start_actual_3D_same_source_focused_readers');actual_3d_readers(page,evidence,url,path,data,supplier)
            assert not evidence.external and not evidence.errors
            assert all(not c['credentialInPayload'] and not c['credentialInHeader'] for c in supplier['calls'])
            assert not any(any(m in c['presentMarkers'] for m in (MARK_C,MARK_B,MARK_A_TAIL,MOVE_MARK,TAG_MARK,AI_REPLY,KEEP_MARK,ATTACH_MARK,STRICT_ATTACH_MARK,DEEP_MARK)) for c in supplier['calls'])
            evidence.mark('completed_C2_actual_browser_acceptance',providerCalls=len(supplier['calls']),externalRequests=0,unhandledPageErrors=0,syntheticOnly=True)
    except Exception:
        if page and not page.is_closed():
            try:
                evidence.shot(page,'failed-last-visible');(evidence.output/'failed-visible-text.txt').write_text(evidence.clean(page.locator('body').inner_text(timeout=1500))[:10000],'utf8')
            except Exception:pass
        raise
    finally:
        if ctx:ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--guard-nvidia',action='store_true');args=parser.parse_args()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    secret='c2-fake-only-'+uuid4().hex
    with TemporaryDirectory(prefix='cog-c2-') as tmp,sync_playwright() as playwright,suppliers(secret) as supplier:
        temp=Path(tmp);ev=Evidence(out,temp,secret);report={'status':'failed'}
        try:
            report.update(provenance())
            report['boundary']='C2 actual production browser, temporary synthetic workspace and two loopback model protocol fixtures; explicit synthetic imported historical proofs for two native buildings, no real grading/provider/service/user data. Actual public v2 attachment metadata only, no raw originals. Tags absent as explicit schema limit. No G2 creator/real-model signoff.'
            tracked=subprocess.check_output(['git','-c','core.quotepath=false','ls-files','--cached','--others','--exclude-standard','--','*.py','qa/c2_browser.py','frontend/src','frontend/package-lock.json'],cwd=ROOT,encoding='utf8').splitlines()
            # Include the production backend C2 modules and source files plus
            # QA script; do not hash runtime volume or secrets.
            report['source_inputs_sha256'].update({p:sha256((ROOT/p).read_bytes()).hexdigest() for p in sorted(set(tracked)) if (ROOT/p).is_file() and ('/' not in p or p.startswith('frontend/src/') or p=='qa/c2_browser.py' or p=='frontend/package-lock.json')})
            with thermal_guard(args.guard_nvidia,report):
                chrome=playwright.chromium.launch(channel='chrome',args=['--disable-background-networking','--disable-sync','--no-first-run'])
                try:
                    cdp=chrome.new_browser_cdp_session();gpu=cdp.send('SystemInfo.getInfo')['gpu']
                    report['runtime']={'browser':chrome.version,'viewports':[SIZE,MOBILE],'gl_renderer':(gpu.get('auxAttributes') or {}).get('glRenderer')};cdp.detach()
                    run(chrome,ev,temp,supplier,secret)
                finally:chrome.close()
            assert all(sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in report['source_inputs_sha256'].items()),'candidate source changed during test'
            assert all(sha256((DIST/k).read_bytes()).hexdigest()==v for k,v in report['dist_sha256'].items()),'dist changed during test'
            report['sameCandidateByteHashesVerified']=True;report['status']='passed'
        except Exception as exc:
            report['failure']={'step':ev.phase,'kind':type(exc).__name__,'details':ev.clean(str(exc))};raise
        finally:
            report['loopback_provider_protocol_calls']=supplier['calls'];ev.save(report)


if __name__=='__main__':main()
