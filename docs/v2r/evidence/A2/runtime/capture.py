"""Windows A2 real hardware integration test. Loopback-only, fresh profile per invocation."""
import argparse,base64,hashlib,io,json,os,subprocess,sys,tempfile,time,threading
from urllib.request import ProxyHandler,build_opener
from http.server import ThreadingHTTPServer
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image,ImageStat
from serve import serving,allowed,A2,ENTRY
sys.path.insert(0,str(A2.parent/'A5/viewer'))
from cdp import Client,Reject,viewport,click_xy,settle,wait
W,H=2560,1600
SIZES=((1366,768),(1920,1080),(960,620),(390,844))
def stamp():return datetime.now(timezone.utc).isoformat()
def sha(s):return hashlib.sha256(s).hexdigest()
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=1)+'\n',encoding='utf-8',newline='\n')
def hardware():
    raw=subprocess.run(['nvidia-smi','--query-gpu=name,temperature.gpu,utilization.gpu,memory.used','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=4,check=True).stdout.splitlines()[0]
    n,t,u,m=raw.rsplit(',',3)
    return {'adapter':n.strip(),'tempC':int(t),'util':int(u),'mb':int(m),'at':stamp()}
@contextmanager
def slot():
    import msvcrt
    p=Path(tempfile.gettempdir())/'cognisphere-a6-hardware-exclusive.lock'
    with p.open('a+b') as f:
        if f.tell()==0:f.write(b'1');f.flush()
        f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
class QuietDeny(Reject):
    def reject(self):
        self.server.denied.append(self.command)
        try:self.send_error(403)
        except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass
    do_GET=do_POST=do_CONNECT=reject

@contextmanager
def dedicated_chrome(exe, stop, owned):
    # Each call has a unique empty user profile and ephemeral browser-only CDP address.
    deny=ThreadingHTTPServer(('127.0.0.1',0),QuietDeny);deny.denied=[]
    threading.Thread(target=deny.serve_forever,daemon=True).start()
    try:
      with tempfile.TemporaryDirectory(prefix='cog-a2-isolated-',ignore_cleanup_errors=True) as tmp:
        flags=['--headless=new','--enable-gpu','--disable-software-rasterizer','--disable-background-networking',
          '--disable-component-update','--disable-sync','--disable-default-apps','--disable-extensions','--no-first-run',
          '--no-default-browser-check','--remote-debugging-port=0','--remote-debugging-address=127.0.0.1',
          '--user-data-dir='+tmp,'--proxy-server=http://127.0.0.1:'+str(deny.server_port),'--proxy-bypass-list=127.0.0.1;localhost',
          '--use-angle=d3d11','--force_high_performance_gpu']
        if stop.is_set():raise RuntimeError('GPU slot aborted before Chrome')
        proc=subprocess.Popen([str(exe),*flags,'about:blank'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                              creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        owned['proc']=proc;b=s=None
        try:
          def boot_port():
            if stop.is_set() or proc.poll() is not None:raise RuntimeError('isolated browser terminated before port')
            p=Path(tmp)/'DevToolsActivePort';return p if p.exists() else None
          url='http://127.0.0.1:'+wait(boot_port,'fresh Chrome debugger',24).read_text().splitlines()[0]
          opener=build_opener(ProxyHandler({}))
          def get(route):
            with opener.open(url+route,timeout=4) as f:return json.load(f)
          v=get('/json/version');owned['url']=v['webSocketDebuggerUrl'];b=Client(owned['url'])
          g=b.call('SystemInfo.getInfo')['gpu'];gpu={'devices':[{k:d.get(k) for k in ('deviceString','vendorId','deviceId','driverVersion')} for d in g['devices']],
                                                'webgl':g['featureStatus'].get('webgl')}
          t=next(x for x in get('/json/list') if x['type']=='page')
          s=Client(t['webSocketDebuggerUrl'])
          for m in ('Page.enable','Network.enable','Runtime.enable','Log.enable'):s.call(m,timeout=4)
          yield s,v['Browser'],gpu,deny
        finally:
          if b and proc.poll() is None:
            try:b.call('Browser.close',timeout=1.2)
            except Exception:pass
          for item in (b,s):
            if item:
              try:item.close()
              except Exception:pass
          try:proc.wait(timeout=3.0)
          except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=3)
          owned.clear()
    finally:deny.shutdown();deny.server_close()

def emergency_stop(held):
    proc=held.get('proc')
    if not proc or proc.poll() is not None:return
    ep=held.get('url')
    if isinstance(ep,str) and ep.startswith('ws://127.0.0.1:'):
      try:
        emergency=Client(ep)
        try:emergency.call('Browser.close',timeout=.45)
        finally:emergency.close()
      except Exception:pass
    if proc.poll() is None:
      try:proc.terminate()
      except (ProcessLookupError,PermissionError):pass

def diagnostics(c,base):
    req=set();external=[];writes=[];errors=[];warnings=[];bad=[]
    for t,d in c.events:
        if t=='Network.requestWillBeSent':
            q=d['request'];url=q['url'];p=url.split('?')[0]
            if p.startswith(base+'/'):p=p[len(base):]
            if not p.startswith(('/docs/','blob:'+base+'/','data:','about:blank')):external.append(p)
            if q['method'] not in ('GET','HEAD'):writes.append([q['method'],p])
            if p.startswith('/docs/'):req.add(p)
        if t=='Network.responseReceived' and d['response']['status']>=400:bad.append([d['response']['url'].split('?')[0],d['response']['status']])
        if t=='Runtime.exceptionThrown':
            e=d['exceptionDetails'];errors.append(e.get('exception',{}).get('description',e.get('text'))[:3500])
        if t=='Runtime.consoleAPICalled' and d['type'] in ('error','warning','warn'):
            (errors if d['type']=='error' else warnings).append(' '.join(str(a.get('value',a.get('description','')))[:2500] for a in d['args']))
        if t=='Log.entryAdded' and d['entry'].get('level')=='error' and d['entry'].get('source')!='network':errors.append(d['entry']['text'][:2500])
    return {'assets':{p:sha(f.read_bytes()) for p in sorted(req) if (f:=allowed(p))},'external':external,'writes':writes,'errors':errors,'warnings':warnings,'bad':bad}
def state(c):
    d=c.js('window.a2?.describe?.()')
    if d and d['fault']:raise RuntimeError(d['fault'])
    return d
def expect(c,level,t=20):
    return wait(lambda:d if (d:=state(c)) and d['ready'] and d['nav']['current']['layer']==level and not d['transition'] else None,level,t)
def eclick(c,sel):
    xy=c.js("""(()=>{const e=document.querySelector("""+json.dumps(sel)+""");if(!e||e.disabled||!e.getClientRects().length)return null;e.scrollIntoView({block:'nearest'});const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2];})()""")
    assert xy,(sel,'DOM control not visible')
    click_xy(c,*xy);settle(c)
def text_click(c,name,scope='button'):
    xy=c.js("""(()=>{const e=[...document.querySelectorAll("""+json.dumps(scope)+""")].find(x=>!x.disabled&&x.getClientRects().length&&x.textContent.trim()==="""+json.dumps(name)+""");if(!e)return null;e.scrollIntoView({block:'nearest'});const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2];})()""")
    assert xy,(name,'UI label missing')
    click_xy(c,*xy);settle(c)
def core_ray(c,id):
    t=c.js('a2.projectTargets()')[id]['origin']['xy'];click_xy(c,*t);settle(c)
def raw_state(c):
    return c.js('a2.saveFrame()')
def verify_backend(d,kind):
    b=d['render']
    assert b['kind']==kind and b['actualSize']==[W,H] and not b['errors'] and not b['lost'],b
    if kind=='webgpu':assert b['first']['commandBuffers'] and [b['first']['swapTexture'][x] for x in ('width','height')]==[W,H],b
    else:assert b['first']['drawingBuffer']==[W,H] and 'swiftshader' not in b['hardware'].lower(),b
    assert not any(v for v in d['authority'].values() if isinstance(v,int)),d['authority']
def shot(c,out,name,w,h,diag):
    d=raw_state(c);q=c.call('Page.captureScreenshot',{'format':'png','fromSurface':True,'captureBeyondViewport':False},timeout=25)
    raw=base64.b64decode(q['data']);im=Image.open(io.BytesIO(raw));im.load()
    assert im.size==(w,h),im.size
    gray=im.convert('L');gray.thumbnail((200,150));sd=ImageStat.Stat(gray).stddev[0];assert sd>1.5,(name,sd)
    (out/(name+'.png')).write_bytes(raw)
    diag['images'][name]={'path':name+'.png','sha256':sha(raw),'pixels':[w,h],'lumaStd':sd,'layer':d['nav']['current']['layer'],'actualGPU':d['render']['actualSize']}
    print('OK',name,flush=True);return d
def responsive_pass(c,out,thermal,diag):
    import walkthrough as lane
    original=lane.Journey.shot
    sizes=((1920,1080),(960,620),(390,844))
    meta={'schema':'cognisphere.a2.responsive-shots/1','sizes':[list(s) for s in sizes],'shots':{}}
    (out/'matrix').mkdir(exist_ok=False)
    baseline=tuple(c.js('[innerWidth,innerHeight]'))
    def css(size):
        w,h=size
        c.call('Emulation.setDeviceMetricsOverride',{'width':w,'height':h,'deviceScaleFactor':1,
          'mobile':w<500,'screenWidth':w,'screenHeight':h})
        settle(c);time.sleep(.08)
    def variant(self,id,**terms):
        d=original(self,id,**terms)
        try:
            for w,h in sizes:
                thermal();css((w,h))
                td=c.js('a2.saveFrame()');verify_backend(td,diag['backend'])
                need_at=td['nav']['current']['entityId']
                assert [td['nav']['current']['layer'],need_at]==[d['nav']['current']['layer'],d['nav']['current']['entityId']]
                raw=base64.b64decode(c.call('Page.captureScreenshot',{'format':'png','fromSurface':True,'captureBeyondViewport':False},timeout=16)['data'])
                im=Image.open(io.BytesIO(raw));assert im.size==(w,h),im.size
                name=f'{w}x{h}-{id}.png';(out/'matrix'/name).write_bytes(raw)
                meta['shots'][f'{w}x{h}-{id}']={'file':name,'sha256':sha(raw),'viewport':[w,h],
                 'mobileEmulation':w<500,'buffer':td['render']['actualSize'],'camera':td['camera'],'layer':td['nav']['current']['layer']}
        finally:css(baseline)
        return d
    lane.Journey.shot=variant
    try: 
        diag['walk']=lane.run(c,out/'journey',thermal,validate=False)
        diag['viewportChecks']=lane.check_viewports(c,thermal)
    finally:
        lane.Journey.shot=original
        dump(out/'matrix.json',meta)

def run(args):
    out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    diag={'schema':'cognisphere.a2.hardware/1','backend':args.backend,'group':args.group,'date':stamp(),'hardware':[],'images':{},'ok':False}
    stopped=threading.Event();hot=threading.Event();owned={};verification=None
    def poll():
        while not stopped.wait(.6):
            try:
                t=hardware();diag['hardware'].append(t)
                if t['tempC']>=78:
                    diag['thermalAbort']={'threshold':78,'hardLimit':82,'observed':t,'independentWatchdog':True}
                    hot.set();emergency_stop(owned);return
            except Exception as e:
                diag['temperatureReadError']=str(e);hot.set();emergency_stop(owned);return
    def thermal():
        if hot.is_set():raise RuntimeError('A2 hardware safety, stopped in advance at 78°C (hard cap 82°C) or no temperature telemetry')
    monitor=threading.Thread(target=poll,daemon=True)
    try:
      with slot(),serving() as base:
        before=hardware();diag['hardware'].append(before)
        if before['tempC']>=70 or before['util']>=35:raise RuntimeError('A2 wait until <70°C and no unrelated heavy GPU load: '+str(before))
        if args.group in ('walk','matrix','review'):sys.path.insert(1,str(A2/'controls'))
        monitor.start()
        with dedicated_chrome(args.chrome,hot,owned) as (c,version,devices,denied):
          try:
            vp=tuple(args.size)
            diag.update(chrome=version,devices=devices,viewport=vp)
            viewport(c,list(vp));c.call('Page.navigate',{'url':base+ENTRY+'?backend='+args.backend})
            def ready():
                thermal();f=c.js('window.a2?.flags?.()')
                if f and f.get('fault'):raise RuntimeError(f['fault'])
                return state(c) if f and f['ready'] else None
            s=wait(ready,'real A2 interactive startup',130);verify_backend(s,args.backend)
            assert s['workspace']['visibleGalaxies']==[],s['workspace'];print('BOOT',s['render']['kind'],s['frames'],flush=True)
            if args.group=='walk':
                from walkthrough import run as walk,verify
                diag['walk']=walk(c,out/'journey',thermal,validate=False);verification=verify
            elif args.group=='matrix':
                responsive_pass(c,out,thermal,diag)
                from walkthrough import verify
                verification=verify
            elif args.group=='review':
                from advanced_review import advanced
                diag['review']=advanced(c,out,thermal,diag,shot)
            else:
                if args.group!='benchmark':shot(c,out,'V01-personal-blank',*vp,diag)
                eclick(c,'#load-sample');thermal();core_ray(c,'G-AI');expect(c,'galaxy')
                if args.group!='benchmark':shot(c,out,'V02-existing-galaxy',*vp,diag)
                else:
                    eclick(c,'#back');expect(c,'universe');core_ray(c,'G-AI');expect(c,'galaxy')
                core_ray(c,'P-ML-01');expect(c,'surface')
                if args.group=='benchmark':
                    eclick(c,'#show-benchmark')
                    for mode in ('locked','adaptive'):
                        thermal();rt=hardware();diag['hardware'].append(rt)
                        assert rt['tempC']<70,('benchmark thermal start must be <70',mode,rt)
                        eclick(c,'#bench-'+mode);print('TIMING',mode,flush=True)
                        started=time.monotonic()
                        # No capture and no browser polling during the measured route.
                        while time.monotonic()-started<24:thermal();time.sleep(.24)
                        q=c.js('a2.benchmarkResult()')
                        assert q and q['mode']==mode and not q['error'],q
                        diag[mode]=q;dump(out/(mode+'.json'),q)
                        print('RESULT',mode,q['stats'],flush=True)
                        assert not state(c)['benchmarkBusy']
                    diag['protocol']={'sameDeviceSession':True,'noCaptureDuringTiming':True,'oneHeavyJob':True,'freshColdProfile':True,'offlineLoopbackOnly':True,
                                      'temperatureC':{'before':before['tempC'],'max':max(d['tempC'] for d in diag['hardware'])}}
                else:
                    shot(c,out,'V03-orbital-first',*vp,diag)
                    eclick(c,'#back');expect(c,'galaxy');eclick(c,'#back');expect(c,'universe')
            diag['cold']=c.js('a2.startup()');diag['network']=diagnostics(c,base);diag['events']=c.js('a2.events()')
            diag['lastState']=state(c);verify_backend(diag['lastState'],args.backend)
            n=diag['network'];assert not any(n[k] for k in ('errors','bad','external','writes')),{k:n[k] for k in ('errors','bad','external','writes')}
            thermal();diag['captureComplete']=True
          except Exception:
            try:diag['lastState']=c.js('window.a2?.describe?.()');diag['cold']=c.js('window.a2?.startup?.()')
            except Exception:pass
            diag['network']=diagnostics(c,base);raise
        stopped.set();monitor.join(2.5)
        thermal()
        if verification:diag['walkValidation']=verification(out/'journey')
        diag['ok']=True
    finally:
      stopped.set()
      if monitor.is_alive():monitor.join(3)
      dump(out/'capture.json',diag)
    return diag
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True);p.add_argument('--group',choices=('smoke','benchmark','walk','matrix','review'),default='smoke')
    p.add_argument('--size',type=int,nargs=2,default=[1366,768]);p.add_argument('--backend',choices=('webgpu','webgl2'),default='webgpu')
    p.add_argument('--chrome',default=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
    a=p.parse_args(); d=run(a);print(d['ok'],len(d['images']),flush=True)
