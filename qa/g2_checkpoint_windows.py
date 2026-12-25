"""Actual Windows checkpoint sharing regression via production HTTP.

Uses real CreateFileW share flags, not an injected Python exception. The only
QA server instrumentation records the actual OS error from the real replace.
No external provider, personal workspace, browser or GPU is used.
"""
import argparse,ctypes,json,os,socket,subprocess,sys,sysconfig,time
from contextlib import contextmanager
from pathlib import Path
from tempfile import mkdtemp,gettempdir
from shutil import rmtree
from threading import Thread
from uuid import uuid4
from ctypes import wintypes
import httpx
from b1_workspace_api import ok,status,body,save
from c3_approval_api import full

ROOT=Path(__file__).resolve().parents[1];APP='/api/v2/changes'
DRIVER=r'''
import json,os
from pathlib import Path
from threading import Lock
import server,uvicorn
_lock=Lock();trace=Path(os.environ['G2_CHECKPOINT_TRACE'])
def traced(name,original):
    def operation(self,*args,**kwargs):
        try:return original(self,*args,**kwargs)
        except OSError as e:
            if any(folder in str(self) for folder in ('approval-checkpoints','domain-checkpoints','analysis-checkpoints')):
                target=args[0] if name=='replace' else self
                with _lock:
                    with trace.open('a',encoding='utf8') as out:out.write(json.dumps({'operation':name,'winerror':getattr(e,'winerror',None),'errno':e.errno,'errorType':type(e).__name__,'sourceLength':len(str(self)),'targetLength':len(str(target)),'sourceExists':self.exists(),'targetExists':Path(target).exists()},ensure_ascii=False)+'\n')
            raise
    return operation
for name in ('mkdir','write_text','replace','unlink'):
    setattr(Path,name,traced(name,getattr(Path,name)))
uvicorn.run(server.app,host='127.0.0.1',port=int(os.environ['COGNISPHERE_PORT']),access_log=False,log_level='warning',proxy_headers=False)
'''

@contextmanager
def service(home,trace):
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('COGNISPHERE_','OPENAI_','DEEPSEEK_','ANTHROPIC_'))}
    env.update(COGNISPHERE_HOME=str(home),COGNISPHERE_PORT=str(port),COGNISPHERE_AI_URL='http://127.0.0.1:1/v1',G2_CHECKPOINT_TRACE=str(trace),PYTHONUTF8='1')
    exe=sys.executable
    if os.name=='nt' and sys.prefix!=sys.base_prefix:exe=sys._base_executable;env['PYTHONPATH']=sysconfig.get_path('purelib')
    proc=subprocess.Popen([exe,'-B','-X','utf8','-c',DRIVER],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    url=f'http://127.0.0.1:{port}'
    try:
        with httpx.Client(base_url=url,trust_env=False,timeout=12) as c:
            for i in range(120):
                if proc.poll() is not None:raise RuntimeError('Isolated production start failed')
                try:
                    r=c.get('/api/session')
                    if r.is_success:break
                except httpx.HTTPError:pass
                time.sleep(.1)
            else:raise RuntimeError('Isolated production start timeout')
            c.headers.update({'Origin':url,'X-Session':r.json()['token']});yield c
    finally:
        if proc.poll() is None:proc.terminate();proc.wait(timeout=10)

def errors(trace):return [json.loads(x) for x in trace.read_text('utf8').splitlines()] if trace.exists() else []
@contextmanager
def checked_temp():
    # CPython 3.10's Windows cleanup of default sandbox temp can itself hit
    # MAX_PATH once the actual product successfully writes the long checkpoint.
    base=Path(gettempdir()).resolve();path=Path(mkdtemp(prefix='cog-g2-browser-')).resolve()
    assert path.parent==base and path.name.startswith('cog-g2-browser-')
    try:yield path
    finally:
        assert path.parent==base and path.name.startswith('cog-g2-browser-') and path.resolve().parent==base
        rmtree('\\\\?\\'+str(path))
def win_lock(path):
    # GENERIC_READ, FILE_SHARE_READ|WRITE (explicitly NOT SHARE_DELETE),
    # OPEN_EXISTING. Normal Windows sharing violation; no ACL changes.
    k=ctypes.WinDLL('kernel32',use_last_error=True);cf=k.CreateFileW
    cf.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE];cf.restype=wintypes.HANDLE
    close=k.CloseHandle;close.argtypes=[wintypes.HANDLE];close.restype=wintypes.BOOL
    h=cf(str(path),0x80000000,3,None,3,0x80,None)
    if h==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    return lambda:close(h)

def main():
    p=argparse.ArgumentParser();p.add_argument('--fixed',action='store_true');p.add_argument('--output',required=True);args=p.parse_args()
    if os.name!='nt':raise SystemExit('Windows real share-lock fixture only')
    out=Path(args.output).resolve();out.parent.mkdir(parents=True,exist_ok=True);marks=[];trace=out.with_suffix('.errors.jsonl')
    if out.exists() or trace.exists():raise SystemExit('New output evidence only')
    with checked_temp() as tmp:
        base=Path(tmp)/'02-cross-domain';base.mkdir();home=base/'settings';home.mkdir();ws=base/'synthetic';path={'path':str(ws)}
        def post(c,route,**v):return c.post(APP+route,json={**path,**v})
        def get(c):return ok(c.get(APP+'/proposals',params=path))['proposals']
        def plan(c,label):
            uid='g2-checkpoint-'+uuid4().hex[:12];op=dict(id='op-'+uid,group='structure',reason='G2 synthetic checkpoint',kind='body',action='create',body=dict(id=uid,name=label,kind='星系',parent='',x=36,y=44,color='#88ccff'))
            return ok(post(c,'/preview',title=label,operations=[op]))
        def pause(c,x):return post(c,'/'+x['proposalId']+'/pause',version=x['version'])
        def confirm(c,x):return post(c,'/'+x['proposalId']+'/confirm',version=x['version'],requestKey=str(uuid4()))
        def same_preview(c,x):
            z=next(i for i in get(c) if i['proposalId']==x['proposalId']);assert z['status']=='preview' and z['version']==x['version']
        with service(home,trace) as c:
            ok(c.post('/api/workspace',json={**path,'name':'G2 synthetic repair'}));ok(c.get('/api/session',params={'zone':'UTC'}))
            ok(save(c,ws,[body('Existing synthetic galaxy')]))
            # The R02 click followed real successful commits, not a new session.
            for i in range(2):ok(confirm(c,plan(c,f'Committed synthetic {i}')))
            before=full(ws);checkpoints=[]
            # Normal first pause at matching path layout; then cancel revised
            # checkpoint repeatedly to exercise normal filesystem operations.
            for i in range(6):
                x=plan(c,f'Normal pause {i}');res=pause(c,x)
                if not res.is_success:
                    out.write_text(json.dumps(dict(mode='fixed' if args.fixed else 'original',case='natural-pause-failure-no-artificial-lock',normalPausesBeforeFailure=i,http=res.status_code,detail=res.json().get('detail'),actualWindowsErrors=errors(trace),businessUnchanged=full(ws)==before),ensure_ascii=False,indent=2),'utf8')
                    print('Actual unforced pause failed:',i,res.status_code,json.dumps(errors(trace)),flush=True);raise SystemExit(3)
                r=ok(res);assert r['status']=='paused' and r['version']==x['version']+1;checkpoints.append(r)
            assert full(ws)==before and not errors(trace)
            raw_cp=next((home/'approval-checkpoints').glob('*.json'));cp=Path('\\\\?\\'+str(raw_cp))
            if args.fixed:assert len(str(raw_cp))>=260
            marks.append(dict(case='normal-real-path',successfulPauses=6,checkpointPathLength=len(str(raw_cp)),businessUnchanged=True))
            x=plan(c,'Transient Windows target sharing');old=cp.read_bytes();offset=len(errors(trace));unlock=win_lock(cp)
            def later_release():
                until=time.monotonic()+4
                while len(errors(trace))==offset and time.monotonic()<until:time.sleep(.01)
                time.sleep(.10);unlock()
            t=Thread(target=later_release);t.start()
            try:r=pause(c,x)
            finally:t.join(5)
            attempts=errors(trace)[offset:];assert attempts and all(q['winerror'] in (5,32,33) for q in attempts)
            if args.fixed:
                rr=ok(r);assert rr['status']=='paused' and rr['version']==x['version']+1;checkpoints.append(rr)
                assert cp.read_bytes()!=old
            else:
                status(r,409);assert cp.read_bytes()==old and r.json()['detail']['code']=='local-state';same_preview(c,x)
                rr=ok(pause(c,x));checkpoints.append(rr)
            assert full(ws)==before
            marks.append(dict(case='transient-real-windows-target-lock',http=r.status_code,actualWindowsErrors=attempts,stableProposalId=x['proposalId'],businessUnchanged=True,oldVersion=x['version'],newVersion=rr['version'],oldCheckpointPreservedOnFailure=not args.fixed))
            # Permanent lock must fail closed; never delete the old valid
            # checkpoint, advance the candidate, or falsely acknowledge pause.
            y=plan(c,'Persistent Windows target sharing');old=cp.read_bytes();offset=len(errors(trace));unlock=win_lock(cp)
            try:r=pause(c,y)
            finally:unlock()
            status(r,409);assert r.json()['detail']['code']=='local-state' and cp.read_bytes()==old and full(ws)==before;same_preview(c,y)
            failures=errors(trace)[offset:];assert failures and all(q['winerror'] in (5,32,33) for q in failures)
            assert not list(cp.parent.glob('stage-*.tmp'))
            rr=ok(pause(c,y));checkpoints.append(rr)
            marks.append(dict(case='persistent-windows-target-lock-fail-closed',http=r.status_code,actualWindowsErrors=failures,checkpointBytesUnchanged=True,oldVersionStillUsable=True,noStageResidue=True,businessUnchanged=True))
        with service(home,trace) as c:
            old={p['proposalId']:p for p in get(c)}
            assert all(old[x['proposalId']]['status']=='paused' and old[x['proposalId']]['version']==x['version'] and 'items' not in old[x['proposalId']] for x in checkpoints)
            status(confirm(c,checkpoints[-1]),409)
            y=checkpoints[-1];revised=ok(post(c,'/preview',proposalId=y['proposalId'],expectedVersion=y['version']));assert revised['version']==y['version']+1 and revised['proposalId']==y['proposalId'] and not revised['blocking']
            assert full(ws)==before and not list(cp.parent.glob('stage-*.tmp'))
            marks.append(dict(case='actual-process-restart-paused-no-replay',stablePausedCount=len(checkpoints),freshSameIdPreview=True,oldConfirmation409=True,businessUnchanged=True))
    out.write_text(json.dumps(dict(mode='fixed' if args.fixed else 'original',actualWindowsHandle=True,actualProductionHTTP=True,marks=marks),ensure_ascii=False,indent=2),'utf8');print('Windows real checkpoint sharing regression passed',args.fixed,flush=True)

if __name__=='__main__':main()
