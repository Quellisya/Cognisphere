"""A10 capture of the real loopback application with actual Chrome pointer and keyboard events."""
import argparse,base64,hashlib,io,json,math,subprocess,sys,tempfile,time
from contextlib import contextmanager
from datetime import datetime,timezone
from pathlib import Path
from PIL import Image,ImageStat
from serve import serving,allowed,A10,ENTRY
sys.path.insert(0,str(A10.parent/'A5/viewer'))
from cdp import chrome_run,viewport,click,click_xy,coord,mouse,settle,wait

W,H=2560,1600
def utc():return datetime.now(timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=1)+'\n',encoding='utf-8',newline='\n')
def gpu():
    s=subprocess.run(['nvidia-smi','--query-gpu=name,temperature.gpu,utilization.gpu,memory.used','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True,timeout=5).stdout.splitlines()[0]
    name,t,u,m=s.rsplit(',',3)
    return dict(name=name.strip(),tempC=int(t),utilPct=int(u),memoryMB=int(m),at=utc())
@contextmanager
def slot():
    import msvcrt
    p=Path(tempfile.gettempdir())/'cognisphere-a6-hardware-exclusive.lock'
    with p.open('a+b') as f:
        if f.tell()==0:f.write(b'1');f.flush()
        f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
def network(events,base):
    requests=set();external=[];writes=[];errors=[];warnings=[];bad=[]
    def red(u):
        if u.startswith(base+'/'):return u[len(base):].split('?')[0]
        if u.startswith('blob:'+base+'/'):return 'blob:<local>'
        if u.startswith('data:'):return 'data:<embedded>'
        return u.split('?')[0]
    for t,d in events:
        if t=='Network.requestWillBeSent':
            q=d['request'];p=red(q['url']);requests.add(p)
            if not p.startswith(('/docs/','blob:<local>','data:<embedded>','about:blank')):external.append(p)
            if q['method'] not in ('HEAD','GET'):writes.append([q['method'],p])
        if t=='Network.responseReceived' and d['response']['status']>=400:bad.append([red(d['response']['url']),d['response']['status']])
        if t=='Runtime.exceptionThrown':
            e=d['exceptionDetails'];errors.append(e.get('exception',{}).get('description',e.get('text'))[:3500])
        if t=='Runtime.consoleAPICalled' and d['type'] in ('error','warning','warn'):
            (errors if d['type']=='error' else warnings).append(' '.join(str(a.get('value',a.get('description','')))[:3500] for a in d['args']))
        if t=='Log.entryAdded' and d['entry'].get('level')=='error' and d['entry'].get('source')!='network':errors.append(d['entry']['text'][:3500])
    return dict(requests=sorted(requests),external=external,writes=writes,errors=errors,warnings=warnings,bad=bad,sha256={p:sha(f.read_bytes()) for p in sorted(requests) if p.startswith('/docs/') and (f:=allowed(p))})
def state(c):
    d=c.js('window.a10?.describe?.()')
    if d and d.get('fault'):raise RuntimeError(d['fault'])
    return d
def booted(c):return wait(lambda:d if (d:=state(c)) and d['ready'] else None,'native A10 ready',55)
def expect(c,layer,t=15):
    return wait(lambda:d if (d:=state(c)) and d['nav']['current']['layer']==layer and not d['transition'] else None,layer,t)
def eclick(c,sel):
    d=c.js('(()=>{const e=document.querySelector('+json.dumps(sel)+');if(!e||e.disabled||!e.getClientRects().length)return null; e.scrollIntoView({block:"nearest"}); const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()')
    assert d,(sel,'DOM control unavailable');click_xy(c,*d);settle(c)
def ray(c,id,which='origin',delta=(0,0)):
    d=c.js('a10.projectTargets()')[id][which]
    p=d['xy'];click_xy(c,p[0]+delta[0],p[1]+delta[1]);settle(c)
def press(c,code,on,mods=0):
    k=code[-1].lower() if code.startswith('Key') else 'Shift' if code.startswith('Shift') else code
    v=16 if k=='Shift' else 27 if k=='Escape' else ord(k.upper()) if len(k)==1 else {'ArrowUp':38,'ArrowDown':40,'ArrowRight':39,'ArrowLeft':37}.get(k,0)
    c.call('Input.dispatchKeyEvent',{'type':'keyDown' if on else 'keyUp','code':code,'key':k,'modifiers':mods,'windowsVirtualKeyCode':v,'nativeVirtualKeyCode':v})
def drag(c,dx,dy,x=1370,y=850,steps=7):
    mouse(c,'mousePressed',x,y,button='left',buttons=1,clickCount=1)
    for i in range(1,steps+1):
        mouse(c,'mouseMoved',x+dx*i/steps,y+dy*i/steps,button='left',buttons=1);time.sleep(.026)
    mouse(c,'mouseReleased',x+dx,y+dy,button='left',buttons=0,clickCount=1);settle(c)
def change_speed(c,choice):
    eclick(c,'#speed')
    for k in ('Home',)*1+('ArrowDown',)*choice+('Enter',):
        v={'Home':36,'ArrowDown':40,'Enter':13}[k]
        for t in ('keyDown','keyUp'):c.call('Input.dispatchKeyEvent',{'type':t,'code':k,'key':k,'windowsVirtualKeyCode':v,'nativeVirtualKeyCode':v})
    settle(c)
def verify_backend(d,kind):
    b=d['render']
    assert b['kind']==kind and b['actualSize']==[W,H] and not b['errors'] and not b['lost'],b
    if kind=='webgpu':assert b['first']['commandBuffers'] and [b['first']['swapTexture'][x] for x in ('width','height')]==[W,H],b
    else:assert b['first']['drawingBuffer']==[W,H] and 'swiftshader' not in b['hardware'].lower(),b
    assert d['viewport']==[W,H] and not any(v for v in d['authority'].values() if isinstance(v,int))
def run(args):
    out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    data=dict(schema='cognisphere.a10.hardware/1',backend=args.backend,group=args.group,utc=utc(),hardware=[],images={},observations={},checks={})
    start=time.monotonic();last=0
    def thermal(boot=False):
        nonlocal last
        t=time.monotonic()
        if not boot and t-last<1.3:return
        last=t;s=gpu();data['hardware'].append(s)
        if t-start>=210 or s['tempC']>=82 or boot and (s['tempC']>=70 or s['utilPct']>=35):raise RuntimeError('GPU safety limit '+str(s))
    def shot(c,name,hud=True):
        thermal();c.js('a10.hideHud('+str(not hud).lower()+')');settle(c)
        d=c.js('a10.saveFrame()');verify_backend(d,args.backend)
        q=c.call('Page.captureScreenshot',{'format':'png','fromSurface':True,'captureBeyondViewport':False},timeout=15)
        raw=base64.b64decode(q['data']);im=Image.open(io.BytesIO(raw));im.load();assert im.size==(W,H)
        gray=im.convert('L');gray.thumbnail((256,160));sd=ImageStat.Stat(gray).stddev[0];assert sd>1.7,(name,sd)
        path=out/(name+'.png')
        with path.open('xb') as f:f.write(raw)
        data['images'][name]=dict(file=path.name,sha256=sha(raw),size=[W,H],bytes=len(raw),lumaStd=sd)
        data['observations'][name]=d;c.js('a10.hideHud(false)');settle(c);print('OK '+name,flush=True);return d
    try:
      with slot(),serving() as base:
        thermal(boot=True)
        with chrome_run(args.chrome,'discrete') as (c,version,devices,denied):
          data.update(chrome=version,devices=devices)
          try:
            viewport(c,[W,H]);c.call('Page.navigate',{'url':base+ENTRY+'?backend='+args.backend})
            d=booted(c);verify_backend(d,args.backend)
            if args.group=='smoke':
                shot(c,'chart-probe')
                ray(c,'G-AI');expect(c,'galaxy');shot(c,'galaxy-probe')
                ray(c,'P-ML-01');expect(c,'surface');shot(c,'orbit-probe')
            else:full(c,args.group,thermal,shot,data,out)
            data.update(events=c.js('a10.events()'),transfers=c.js('a10.readTransfers()'),trace=c.js('a10.readTrace()'),frameIntervalsMs=c.js('a10.rawFrameMs()'))
            data['network']=network(c.events,base);n=data['network'];assert not n['external'] and not n['writes'] and not n['bad'] and not n['errors'],n
            data['ok']=True
          except Exception:
            data['network']=network(c.events,base)
            try:data['lastState']=c.js('a10.describe()')
            except Exception:pass
            raise
    finally:dump(out/'capture.json',data)
    return data
def full(*args):
    from scenario import full as apply
    return apply(*args)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--chrome',required=True);p.add_argument('--out',required=True)
    p.add_argument('--backend',choices=['webgpu','webgl2'],default='webgpu');p.add_argument('--group',default='smoke')
    a=p.parse_args();d=run(a);print(json.dumps({'ok':d['ok'],'group':a.group,'images':len(d['images'])}))
