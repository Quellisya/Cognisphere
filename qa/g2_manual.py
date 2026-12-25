"""G2 creator hand-test. Explicit start/stop only; isolated synthetic workspace.

No user's workspace, credentials, external API, public bind, or GPU launch is
required. The deterministic loopback model seeds a real candidate checkpoint
and conversation, then shuts down before handoff; the guide defaults to skip.
"""
from __future__ import annotations
import argparse
import json
import os
import sys
import sysconfig
import subprocess
import threading
import socket
import time
import webbrowser
from hashlib import sha256
from pathlib import Path
from tempfile import gettempdir
from uuid import uuid4
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx

REPO=Path(__file__).resolve().parents[1]
# Use the user's actual local Temp on Windows, not an execution sandbox's
# per-command TEMP directory, so the explicit stop/status can find the same run.
TEMP_BASE=(Path.home()/'AppData'/'Local'/'Temp').resolve() if os.name=='nt' else Path(gettempdir()).resolve()
AREA=TEMP_BASE/'cognisphere-g2-manual'
ACTIVE=AREA/'active.json'
GUIDE='/api/v2/guide';JOURNAL='/api/v2/journal';CHANGES='/api/v2/changes';DOMAIN='/api/v2/domain';ANALYSIS='/api/v2/analysis'
DEFAULT_PORT=8170
MARKER='cognisphere-G2-synthetic-manual-v1'
def dump(path,value):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),'utf8')
    tmp.replace(path)
def read(path):return json.loads(path.read_text('utf8'))
def ensure_area():
    AREA.mkdir(parents=True,exist_ok=True)
    if AREA.is_symlink() or AREA.resolve()!=AREA.resolve().parent/'cognisphere-g2-manual' or AREA.resolve().parent!=TEMP_BASE:
        raise RuntimeError('拒绝使用非隔离测试目录。')
def safe_run(run):
    ensure_area();p=Path(run)
    if not p.is_absolute() or p.parent!=AREA or p.resolve()!=p or not p.name.startswith('run-'):
        raise RuntimeError('拒绝非隔离运行目录。')
    m=read(p/'run.json')
    if m.get('marker')!=MARKER or m.get('run')!=str(p) or not isinstance(m.get('nonce'),str):
        raise RuntimeError('运行标记不匹配。')
    for d in ('home','workspace'):
        x=p/d
        if x.exists() and x.resolve()!=x:raise RuntimeError('隔离目录不能是链接或联接点。')
    return p,m
def request(c,method,route,**kwargs):
    r=c.request(method,route,**kwargs)
    if not r.is_success:raise RuntimeError(f'{method} {route}: {r.status_code} {r.text[:280]}')
    return r.json()
def live(m):
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{m['port']}",trust_env=False,timeout=.7) as c:
            data=request(c,'GET','/api/session')
            token_hash=sha256(data['token'].encode()).hexdigest()
            if m.get('sessionTokenHash')!=token_hash:return False
            return data.get('workspace',{}).get('path')==str(Path(m['run'])/'workspace')
    except Exception:return False
def port_available(port):
    with socket.socket() as s:
        if os.name=='nt':s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        s.bind(('127.0.0.1',port))
def build_identity():
    index=REPO/'frontend'/'dist'/'index.html'
    if not index.is_file():raise RuntimeError('正式前端构建不存在；请使用已冻结验收构建。')
    stamp=index.stat().st_mtime_ns
    if any(p.stat().st_mtime_ns>stamp for p in (REPO/'frontend'/'src').rglob('*') if p.is_file() and '.test.' not in p.name):
        raise RuntimeError('前端构建早于生产源，拒绝启动陈旧测试版。')
    return {'indexSha256':sha256(index.read_bytes()).hexdigest(),'gitHead':subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
            'assets':{p.name:sha256(p.read_bytes()).hexdigest() for p in (index.parent/'assets').glob('index-*')}}
class FixtureProvider(BaseHTTPRequestHandler):
    """No credentials and no stored raw request; real protocol, synthetic text."""
    def log_message(self,*args):pass
    def do_POST(self):
        try:
            if self.path!='/v1/chat/completions' or self.headers.get('Authorization'):
                self.send_error(403);return
            size=int(self.headers['Content-Length'])
            if not 0<size<=1000000:self.send_error(413);return
            data=json.loads(self.rfile.read(size));self.server.calls+=1
            if data.get('tools'):
                tool=data['tools'][0]['function']['name']
                if tool=='cognisphere_connection_probe':args={'challenge':'cognisphere-c1-probe'}
                elif tool=='inspect_scope':args={'scope':'G2 隔离合成课程'}
                elif tool=='analyze_candidates':
                    req=json.loads(data['messages'][1]['content']);f=req['fragments'][0];bid=req['branch']['id']
                    if bid=='slow':time.sleep(3)
                    basis={k:f[k] for k in ('noteId','sourceVersion','offset','length')}
                    title='高速缓存' if bid=='fast' else '缓存映射练习'
                    args={'items':[dict(id=bid,title=title,kind='knowledge',reason='合成候选，需人工确认',evidence=[basis])]}
                else:self.send_error(422);return
                message={'tool_calls':[{'id':'g2-manual-'+uuid4().hex,'type':'function','function':{'name':tool,'arguments':json.dumps(args,ensure_ascii=False)}}]}
            else:message={'content':'【本地合成协议回复，非真实模型】建议复习高速缓存局部性；此处只是待审建议，不代表完成。'}
            raw=json.dumps({'choices':[{'message':message}],'usage':{'completion_tokens':32}},ensure_ascii=False).encode()
            self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        except (ValueError,KeyError,TypeError,OSError):pass
def seed(c,workspace):
    p={'path':str(workspace)}
    def post(route,**data):return request(c,'POST',route,json={**p,**data})
    def get(route,**q):return request(c,'GET',route,params={**p,**q})
    def put(route,**data):return request(c,'PUT',route,json={**p,**data})
    post('/api/workspace',name='知穹 G2 创造者验收 · 隔离合成宇宙')
    # Stable identities, six different environment recipes and two domains.
    def body(name,parent='',kind='星系',x=50,y=50,color='#88ccff',**fields):
        return dict(id=str(uuid4()),name=name,kind=kind,parent=parent,x=x,y=y,color=color,**fields)
    cs=body('计算机系统 · 合成',x=28,y=41);math=body('数学与机器学习 · 合成',x=72,y=68,color='#ffbb55')
    types=[('CSAPP 温带滨海','temperate-coast',cs,28,18,'#88ccff'),('岩谷架构','rocky-highland',cs,68,39,'#de99ff'),('湿地群岛','wetland-archipelago',cs,44,76,'#88ccff'),
           ('线性代数 干旱沙岩','arid-sandstone',math,30,25,'#ffbb55'),('冰雪概率','polar-ice',math,68,45,'#88ccff'),('火山地热','volcanic-geothermal',math,50,78,'#de99ff')]
    planets=[body(name,g['id'],'天体',x,y,color,celestial='行星',visualType=visual) for name,visual,g,x,y,color in types]
    rows=request(c,'PUT','/api/bodies',params=p,json=[cs,math,*planets])
    assert len(rows)==8 and sum(b.get('environmentRecipe') is not None for b in rows)==6
    def note(title,content,world):
        n=request(c,'POST','/api/v1/capture',params=p,headers={'Idempotency-Key':str(uuid4())},json={'body':'# '+title+'\n\n【G2 隔离合成验收资料】\n'+content,'source':'G2 合成教材 / '+title})
        q=dict(planetId=world['id'],noteId=n['id']);pre=post('/api/v2/surface/place-preview',**q)
        post('/api/v2/surface/place',**q,previewToken=pre['previewToken']);return n
    cache=note('高速缓存','局部性：同一缓存块中的数据可被多次访问。跨域例：分块矩阵乘法可利用数据复用。',planets[0])
    vm=note('虚拟内存','页表把虚拟页映射到物理页；这是独立待复习概念。',planets[0])
    mat=note('矩阵乘法','分块后的局部数据复用可与缓存局部性产生可验证的跨域关系。',planets[3])
    prob=note('条件概率','P(A|B) = P(A ∩ B) / P(B)，其中 P(B)>0。',planets[4])
    notes=[cache,vm,mat,prob]
    # A real formal cross-domain edge and another paused unapproved proposal.
    def relation(title,a,b,kind='应用'):
        ops=[dict(id='edge',kind='relation',action='create',reason='合成验收候选',relation=dict(node=a['id'],target=b['id'],kind=kind)),
             dict(id='proof',kind='evidence',action='attach',reason='合成原始依据',evidence=dict(relationId='edge',noteId=a['id'],sourceVersion=a['expected_version'],offset=0,length=len(a['body']),claim='合成原件独立依据，待用户核对',conditions='仅用于隔离验收'))]
        return post(CHANGES+'/preview',title=title,operations=ops)
    approved=relation('高速缓存 → 矩阵乘法 · 合成正式应用',cache,mat)
    assert not approved.get('blocking'),approved
    receipt=post(CHANGES+'/'+approved['proposalId']+'/confirm',version=approved['version'],requestKey=str(uuid4()))
    pending=relation('虚拟内存与高速缓存 · 待审关系',vm,cache,'依赖')
    pending_task=post(JOURNAL+'/tasks/approval/'+pending['proposalId']+'/pause',version=pending['version'])['task']
    domain=post(DOMAIN+'/preview',mode='domain',title='CSAPP 复习课程 · 未收录候选',galaxyId=cs['id'],galaxyName=cs['name'],planetId=planets[0]['id'],planetName=planets[0]['name'],visualType='temperate-coast',
                knowledge=[dict(id='candidate-pipeline',name='流水线冒险',definition='合成章节候选'),dict(id='candidate-cache',name='缓存映射练习',definition='合成章节候选',dependsOn=['candidate-pipeline'])],relations=[])
    domain_task=post(JOURNAL+'/tasks/domain/'+domain['proposalId']+'/pause',version=domain['version'])['task']
    # Actual allowed history and explicit long-term memories, never a real API.
    provider=ThreadingHTTPServer(('127.0.0.1',0),FixtureProvider);provider.calls=0
    provider_marker=workspace.parent/'seed-provider.json'
    provider_url=f'http://127.0.0.1:{provider.server_port}/v1'
    dump(provider_marker,{'nonce':read(workspace.parent/'run.json')['nonce'],'endpoint':provider_url})
    worker=threading.Thread(target=provider.serve_forever,daemon=True);worker.start()
    analysis_task=None;conv=None
    try:
        put(GUIDE+'/settings',mode='local',endpoint=provider_url,model='G2-local-synthetic-only')
        assert post(GUIDE+'/test',kind='native-tools')['status']=='supported'
        js=get(JOURNAL+'/settings')
        put(JOURNAL+'/settings',expectedRevision=js['revision'],name='验收向导 · 青穹',style='简洁，明确区分候选与事实',retentionDays=None)
        conv=post(JOURNAL+'/conversations',title='G2 合成学习会话 · 允许记录',recording='allow')
        result=post(GUIDE+'/chat',prompt='【合成】我们先复习高速缓存局部性，哪些建议仍待核验？',conversationId=conv['id'],conversationVersion=conv['version'])
        turn=result['conversationTurnId']
        post(JOURNAL+'/memories',kind='goal',text='合成目标：复习 CSAPP 高速缓存及虚拟内存。',conversationId=conv['id'],turnId=turn)
        post(JOURNAL+'/memories',kind='suggestion',text='待审建议：比较分块矩阵乘法和缓存局部性，不代表已完成。',conversationId=conv['id'],turnId=turn)
        post(JOURNAL+'/conversations',title='G2 排除记忆会话 · 不留原文',recording='exclude')
        # This exact draft is independent, normal and allowed; no implicit history
        # or long-term memory relationship.
        state=get(JOURNAL+'/conversations/'+conv['id']+'/draft')
        put(JOURNAL+'/conversations/'+conv['id']+'/draft',conversationVersion=conv['version'],expectedRevision=state['revision'],prompt='【G2 合成未发送草稿】想确认高速缓存和虚拟内存的区别。',editId=uuid4().hex)
        scope=post(GUIDE+'/scopes',label='G2 合成章节范围',galaxyIds=[cs['id']],noteIds=[cache['id']],maxCalls=10,maxInputChars=120000)
        frag=dict(noteId=cache['id'],sourceVersion=cache['expected_version'],offset=0,length=len(cache['body']))
        cfg=dict(scopeId=scope['id'],skillId='builtin:analysis',skillVersion=1,prompt='G2 合成章节待审分析',mode='chapters',galaxyId=cs['id'],planetId=planets[0]['id'],
                 maxConcurrent=1,maxCalls=6,maxInputChars=90000,maxOutputTokens=6000,timeoutSeconds=6,allowPaid=False,
                 branches=[dict(id='fast',label='高速缓存局部性',query='局部性候选',fragments=[frag]),dict(id='slow',label='待恢复缓存映射',query='缓存映射候选',fragments=[frag])])
        pre=post(ANALYSIS+'/preview',**cfg);a=post(ANALYSIS+'/start',previewToken=pre['previewToken'])
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            t=get(ANALYSIS+'/tasks/'+a['id'])
            if any(b['id']=='fast' and b['status']=='ready' for b in t['branches']):
                detail=get(JOURNAL+'/tasks/analysis/'+a['id'])
                analysis_task=post(JOURNAL+'/tasks/analysis/'+a['id']+'/pause',version=detail['version'])['task'];break
            time.sleep(.06)
        assert analysis_task and analysis_task['status']=='paused'
    finally:
        try:put(GUIDE+'/settings',mode='skip')
        finally:
            provider.shutdown();provider.server_close()
            if provider_marker.is_file():provider_marker.unlink()
    profile=get(GUIDE+'/settings');assert profile['mode']=='skip' and not profile['configured']
    tasks=get(JOURNAL+'/tasks')['tasks']
    assert any(t['id']==analysis_task['id'] and t['status']=='paused' for t in tasks)
    return {'bodies':len(rows),'sixTypes':[t[1] for t in types],'noteIds':[n['id'] for n in notes],
            'formalReceipt':receipt['changeId'],'pausedRelation':pending_task['id'],'pausedDomain':domain_task['id'],
            'pausedAnalysis':analysis_task['id'],'allowedConversation':conv['id'],'defaultMode':'skip','provider':'deterministic local fixture stopped','syntheticProtocolCalls':provider.calls}
def serve(run,nonce,port):
    directory,m=safe_run(run)
    if nonce!=m['nonce'] or port!=m['port']:raise RuntimeError('运行nonce不匹配。')
    os.environ['COGNISPHERE_HOME']=str(directory/'home');os.environ['COGNISPHERE_PORT']=str(port)
    os.environ['COGNISPHERE_AI_URL']='https://example.invalid'
    os.environ.pop('COGNISPHERE_AI_KEY',None)
    os.environ['COGNISPHERE_VOLUME']=str(directory)
    sys.path.insert(0,str(REPO))
    import server
    import uvicorn
    from fastapi.responses import JSONResponse
    # Harness-only isolation guard: production code and real API paths stay
    # unchanged. The manual service must never activate a personal workspace,
    # even if somebody clicks a generic workspace picker or enters a path.
    def local_workspace(value):
        try:
            path=Path(value)
            return path.is_absolute() and path.parent==directory and path.resolve()==path and path.name not in {'home','run.json','service.log','fixture.json'}
        except (TypeError,OSError,ValueError):return False
    def denied(message='隔离验收仅允许本次合成运行目录。'):
        return JSONResponse({'detail':message},status_code=403)
    @server.app.middleware('http')
    async def isolated_manual_guard(req,call_next):
        if server.current.is_file():
            try:
                if not local_workspace(read(server.current).get('path')):return denied()
            except (OSError,ValueError):return denied()
        if req.method=='POST' and req.url.path=='/api/workspace':
            try:payload=await req.json()
            except Exception:return denied()
            if not local_workspace(payload.get('path')):return denied()
        if req.method=='POST' and req.url.path=='/api/workspace/open' and not local_workspace(req.query_params.get('path')):return denied()
        if req.method=='POST' and req.url.path=='/api/v1/restore' and not local_workspace(req.query_params.get('destination')):return denied()
        if req.method=='PUT' and req.url.path=='/api/v2/guide/settings':
            try:payload=await req.json()
            except Exception:return denied()
            mode=payload.get('mode')
            if mode=='local':
                try:allowed=read(directory/'seed-provider.json')
                except (OSError,ValueError):return denied('隔离手验仅离线；本地合成模拟器已停止。')
                if allowed.get('nonce')!=nonce or payload.get('endpoint')!=allowed.get('endpoint') or payload.get('model')!='G2-local-synthetic-only':return denied('隔离手验禁止外部模型。')
            elif mode!='skip':return denied('隔离手验禁止外部模型；真实在线验收另行授权。')
        if req.url.path in ('/api/chat','/api/v1/provider'):return denied('隔离手验只使用当前统一向导及离线入口。')
        return await call_next(req)

    service=uvicorn.Server(uvicorn.Config(server.app,host='127.0.0.1',port=port,proxy_headers=False))
    def monitor():
        while not service.should_exit:
            try:
                if read(directory/'stop.json').get('nonce')==nonce:service.should_exit=True;return
            except (OSError,ValueError):pass
            time.sleep(.25)
    threading.Thread(target=monitor,daemon=True).start()
    service.run()
def start(port,no_open,fresh):
    ensure_area();build=build_identity()
    if ACTIVE.exists() and not fresh:
        p,m=safe_run(read(ACTIVE)['run'])
        if live(m):
            url=f"http://127.0.0.1:{m['port']}/";print('已运行独立合成验收：',url,'\n目录：',p)
            if not no_open:webbrowser.open(url)
            return
        if not (p/'fixture.json').exists():raise RuntimeError('上一运行未完整准备。请 --fresh 建立新的隔离副本，不删除原目录。')
        port=m['port']
        if (p/'stop.json').exists():(p/'stop.json').unlink()
    else:
        port_available(port);p=AREA/('run-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid4().hex[:8]);p.mkdir()
        m={'marker':MARKER,'run':str(p),'port':port,'nonce':uuid4().hex,'build':build};dump(p/'run.json',m);dump(ACTIVE,{'run':str(p)})
    port_available(port)
    m['build']=build;dump(p/'run.json',m)
    env=dict(os.environ);env['COGNISPHERE_HOME']=str(p/'home');env['COGNISPHERE_PORT']=str(port);env['COGNISPHERE_AI_URL']='https://example.invalid'
    for key in ('COGNISPHERE_AI_KEY','COGNISPHERE_VOLUME'):env.pop(key,None)
    executable=sys.executable
    if os.name=='nt' and sys.prefix!=sys.base_prefix:
        executable=sys._base_executable;env['PYTHONPATH']=sysconfig.get_path('purelib')
    with (p/'service.log').open('a',encoding='utf8') as log:
        proc=subprocess.Popen([executable,'-B','-X','utf8',str(Path(__file__).resolve()),'serve','--run',str(p),'--nonce',m['nonce'],'--port',str(port)],cwd=REPO,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    url=f'http://127.0.0.1:{port}'
    try:
        with httpx.Client(base_url=url,trust_env=False,timeout=15) as c:
            for _ in range(120):
                if proc.poll() is not None:raise RuntimeError(f'服务进程已退出，请检查 {p/"service.log"}')
                try:
                    session=request(c,'GET','/api/session');break
                except (httpx.HTTPError,RuntimeError):time.sleep(.15)
            else:raise RuntimeError('隔离本机服务未能启动。')
            c.headers.update({'Origin':url,'X-Session':session['token']})
            assert session['workspace'] is None or session['workspace']['path']==str(p/'workspace')
            if not (p/'fixture.json').exists():dump(p/'fixture.json',seed(c,p/'workspace'))
            session=request(c,'GET','/api/session');assert session['workspace']['path']==str(p/'workspace')
            profile=request(c,'GET',GUIDE+'/settings',params={'path':str(p/'workspace')})
            if profile['mode']!='skip':
                request(c,'PUT',GUIDE+'/settings',json={'path':str(p/'workspace'),'mode':'skip'})
            m['sessionTokenHash']=sha256(session['token'].encode()).hexdigest();m['pid']=proc.pid;dump(p/'run.json',m)
        print('知穹 G2 独立合成验收已启动：',url+'/', '\n工作区：',p/'workspace','\n默认 AI：仅离线；无联网模型。')
        if not no_open:webbrowser.open(url+'/')
    except Exception:
        dump(p/'stop.json',{'nonce':m['nonce']});raise
def stop():
    if not ACTIVE.exists():print('无已记录的 G2 验收服务。');return
    p,m=safe_run(read(ACTIVE)['run'])
    # No PID killing. Only our own nonce-bound process reads this file.
    dump(p/'stop.json',{'nonce':m['nonce']})
    deadline=time.monotonic()+15
    while live(m) and time.monotonic()<deadline:time.sleep(.25)
    if live(m):raise RuntimeError('已请求停止但仍在运行，请查看独立日志，不要终止其他服务。')
    print('G2 验收服务已停止或未运行；隔离工作区完整保留：',p)
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=['start','stop','status','serve'])
    parser.add_argument('--port',type=int,default=DEFAULT_PORT);parser.add_argument('--no-open',action='store_true');parser.add_argument('--fresh',action='store_true')
    parser.add_argument('--run');parser.add_argument('--nonce')
    args=parser.parse_args()
    if not 1024<=args.port<=65535:parser.error('请选择1024–65535之间的端口')
    if args.action=='serve':serve(args.run,args.nonce,args.port)
    elif args.action=='start':start(args.port,args.no_open,args.fresh)
    elif args.action=='stop':stop()
    elif ACTIVE.exists():
        p,m=safe_run(read(ACTIVE)['run']);print('运行中' if live(m) else '未运行',f'http://127.0.0.1:{m["port"]}/',p)
    else:print('未准备 G2 隔离验收工作区。')
if __name__=='__main__':main()
