"""Private Chrome driver, CDP without any external API. The only network sockets are ephemeral local endpoints."""
import base64,json,os,subprocess,tempfile,threading,time,urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from websockets.sync.client import connect

class Client:
    def __init__(self,url):
        self.ws=connect(url,proxy=None,max_size=48*1024*1024);self.seq=0;self.events=[]
    def call(self,method,params=None,timeout=35):
        self.seq+=1;self.ws.send(json.dumps({'id':self.seq,'method':method,'params':params or {}}))
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            r=json.loads(self.ws.recv(timeout=max(.01,end-time.monotonic())))
            if 'method' in r:self.events.append((r['method'],r.get('params',{})))
            if r.get('id')==self.seq:
                if r.get('error'):raise RuntimeError(str(r['error']))
                return r.get('result',{})
        raise TimeoutError(method)
    def js(self,expr):
        r=self.call('Runtime.evaluate',{'expression':expr,'returnByValue':True,'awaitPromise':True})
        if r.get('exceptionDetails'):raise RuntimeError(str(r['exceptionDetails']))
        return r['result'].get('value')
    def close(self):self.ws.close()
def wait(f,msg,timeout=90):
    t=time.monotonic()+timeout
    while time.monotonic()<t:
        v=f()
        if v:return v
        time.sleep(.1)
    raise TimeoutError(msg)
class Reject(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reject(self):self.server.denied.append(self.command);self.send_error(403)
    do_GET=do_POST=do_CONNECT=reject
@contextmanager
def chrome_run(exe,preferred):
    deny=ThreadingHTTPServer(('127.0.0.1',0),Reject);deny.denied=[];threading.Thread(target=deny.serve_forever,daemon=True).start()
    try:
        with tempfile.TemporaryDirectory(prefix='cog-a5-chrome-',ignore_cleanup_errors=True) as tmp:
            flags=['--headless=new','--enable-gpu','--disable-software-rasterizer','--disable-background-networking','--disable-component-update','--disable-sync','--disable-default-apps','--disable-extensions','--disable-breakpad','--no-first-run','--no-default-browser-check','--disable-features=MediaRouter,OptimizationHints,AutofillServerCommunication,Translate','--remote-debugging-port=0','--remote-debugging-address=127.0.0.1','--user-data-dir='+tmp,'--proxy-server=http://127.0.0.1:'+str(deny.server_port),'--proxy-bypass-list=127.0.0.1;localhost']
            if preferred=='discrete':flags+=['--use-angle=d3d11','--force_high_performance_gpu']
            proc=subprocess.Popen([str(exe),*flags,'about:blank'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0);b=s=None
            try:
                p=Path(tmp)/'DevToolsActivePort';wait(lambda:p.exists(),'fresh Chrome debugger',30)
                url='http://127.0.0.1:'+p.read_text().splitlines()[0];op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                def get(route):return json.load(op.open(url+route,timeout=6))
                v=get('/json/version');b=Client(v['webSocketDebuggerUrl']);g=b.call('SystemInfo.getInfo')['gpu']
                gpu=dict(devices=[{k:d.get(k) for k in ('deviceString','vendorId','deviceId','driverVersion')} for d in g['devices']],webgl=g['featureStatus'].get('webgl'))
                t=next(t for t in get('/json/list') if t['type']=='page');s=Client(t['webSocketDebuggerUrl'])
                for method in ('Page.enable','Network.enable','Runtime.enable','Log.enable'):s.call(method)
                yield s,v['Browser'],gpu,deny
            finally:
                if b:
                    try:b.call('Browser.close',timeout=3)
                    except Exception:pass
                for item in (b,s):
                    if item:
                        try:item.close()
                        except Exception:pass
                try:proc.wait(timeout=7)
                except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=5)
    finally:deny.shutdown();deny.server_close()
def coord(s,sel,fx=.5,fy=.5):
    return s.js('(()=>{const b=document.querySelector('+json.dumps(sel)+').getBoundingClientRect();return [b.left+b.width*'+str(fx)+',b.top+b.height*'+str(fy)+']})()')
def mouse(s,typ,x,y,**kw):s.call('Input.dispatchMouseEvent',dict(type=typ,x=x,y=y,**kw))
def click_xy(s,x,y):
    mouse(s,'mouseMoved',x,y);mouse(s,'mousePressed',x,y,button='left',buttons=1,clickCount=1);mouse(s,'mouseReleased',x,y,button='left',buttons=0,clickCount=1)
def click(s,sel):click_xy(s,*coord(s,sel))
def key(s,name,code):
    for t in ('keyDown','keyUp'):s.call('Input.dispatchKeyEvent',dict(type=t,key=name,code=name,windowsVirtualKeyCode=code,nativeVirtualKeyCode=code))
def viewport(s,sz):
    s.call('Emulation.setDeviceMetricsOverride',dict(width=sz[0],height=sz[1],deviceScaleFactor=1,mobile=False,screenWidth=sz[0],screenHeight=sz[1]))
def settle(s):s.js('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(r))))')
