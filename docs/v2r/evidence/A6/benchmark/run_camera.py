"""Bounded one-route hardware capture. Fresh Chrome profile; one named GPU slot across processes."""
import argparse,base64,hashlib,io,json,os,platform,subprocess,sys,tempfile,time
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
from contextlib import contextmanager
from PIL import Image,ImageStat
from serve import serving,HERE,A6
sys.path.insert(0,str(A6.parent/'A5'/'viewer'))
from cdp import chrome_run,viewport,click,coord,key,mouse,settle
def digest(raw):return hashlib.sha256(raw).hexdigest()
def put(path,obj):path.write_bytes((json.dumps(obj,ensure_ascii=False,indent=1)+'\n').encode('utf8'))
def utc():return datetime.now(timezone.utc).isoformat()
def readgpu():
 r=subprocess.run(['nvidia-smi','--query-gpu=name,temperature.gpu,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=5,check=True)
 name,temp,util=r.stdout.strip().splitlines()[0].rsplit(',',2);return dict(name=name.strip(),tempC=int(temp),utilPct=int(util),at=utc())
@contextmanager
def slot():
 import msvcrt
 p=Path(tempfile.gettempdir())/'cognisphere-a6-hardware-exclusive.lock'
 with open(p,'a+b') as f:
  if f.tell()==0:f.write(b'1');f.flush()
  f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
  try:yield
  finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
def net(events,base):
 req=[];err=[];warn=[];bad=[]
 def name(url):
  if url.startswith(base+'/'):return url[len(base):]
  if url.startswith('blob:'+base+'/'):return 'blob:<local>'
  if url.startswith('data:'):return 'data:<embedded>'
  return url.split('?')[0]
 for ev,pa in events:
  if ev=='Network.requestWillBeSent':req.append(name(pa['request']['url']))
  if ev=='Network.responseReceived' and pa['response']['status']>=400:bad.append([name(pa['response']['url']),pa['response']['status']])
  if ev=='Runtime.exceptionThrown':err.append(pa['exceptionDetails'].get('exception',{}).get('description',pa['exceptionDetails']['text']))
  if ev=='Runtime.consoleAPICalled' and pa['type'] in ('error','warning','warn'):
   (err if pa['type']=='error' else warn).append(' '.join(str(i.get('value',i.get('description','')))[:1500] for i in pa['args']))
 return dict(requests=req,external=[u for u in req if not u.startswith(('/docs/','blob:<local>','data:<embedded>','about:blank'))],badResponses=bad,errors=err,warnings=warn)
def capture(c,out):
 r=c.call('Page.captureScreenshot',{'format':'png','fromSurface':True,'captureBeyondViewport':False});raw=base64.b64decode(r['data']);im=Image.open(io.BytesIO(raw));assert im.size==(2560,1600)
 lum=im.convert('L');lum.thumbnail((256,160));dev=ImageStat.Stat(lum).stddev[0];assert dev>1,('blank image',dev)
 out.write_bytes(raw);return dict(filename=out.name,sha256=digest(raw),pixels=list(im.size),lumaStdDev=dev)
def run(a):
 # Never overwrite an earlier run (pass or failure). A new attempt gets a new directory.
 out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=False)
 log=dict(start=utc(),engine=a.engine,nodes=a.nodes,mode=a.mode,host=platform.system()+' '+platform.release(),hardware=[],passed=False,notes='Headless hardware Chrome; requestAnimationFrame cadence is not physical presentation or GPU time.')
 try:
  with slot():
   warm=readgpu();log['hardware'].append(warm)
   if warm['tempC']>=72 or warm['utilPct']>=40:raise RuntimeError('Wait for cool, idle GPU before launch: '+str(warm))
   with serving() as base,chrome_run(Path(a.chrome),'discrete') as (c,version,gpu,deny):
    log.update(chrome=version,cdpGPU=gpu);viewport(c,[2560,1600])
    url=base+'/docs/v2r/evidence/A6/benchmark/index.html?engine='+a.engine+'&mode='+a.mode+'&nodes='+str(a.nodes)
    def poll(expr,limit):
     until=time.monotonic()+limit;next_gpu=time.monotonic()+2
     while time.monotonic()<until:
      if time.monotonic()>=next_gpu:
       obs=readgpu();log['hardware'].append(obs)
       if obs['tempC']>=82:raise RuntimeError('Thermal stop at '+str(obs))
       next_gpu=time.monotonic()+3
      v=c.js(expr)
      if v:return v
      time.sleep(.12)
     raise TimeoutError(expr)
    try:
     c.call('Page.navigate',{'url':url})
     poll('window.a6&&(a6.ready||a6.error)',50)
     if c.js('a6.error'):raise RuntimeError(c.js('a6.error'))
     log['setup']=c.js('a6.setup');log['initial']=c.js('a6.info')
     log['runtimeInputs']={str(q.relative_to(A6)).replace('\\','/'):digest(q.read_bytes()) for q in [HERE/'benchmark.js',HERE/'shared.mjs',HERE/'index.html',A6/'common'/'fixture.json',A6/'common'/'shared-fx.mjs',A6/a.engine/'adapter.js',*(q for q in (A6/a.engine/'vendor').iterdir() if q.suffix in ('.js','.mjs')),*(q for q in [A6/a.engine/'native-proof.mjs',A6/a.engine/'fixture-contract.mjs'] if q.exists()),*([A6/'three-webgl'/'three-scene.js',A6/'three-webgl'/'integrity.mjs'] if a.engine.startswith('three-') else [])]}
     assert log['setup']['fixtureSHA256']==log['runtimeInputs']['common/fixture.json']
     click(c,'#run');poll('a6.busy||a6.lastRun||a6.error',5)
     frozen=c.js("""(()=>{const ids=['engine','mode','nodes','pose','run','reset'];const e=document.querySelector('#nodes');const old=e.value;e.value=(old==='100'?'10000':'100');e.dispatchEvent(new Event('change'));return {disabled:ids.every(i=>document.getElementById(i).disabled),preserved:old===e.value,stopEnabled:!document.getElementById('stop').disabled};})()""")
     log['duringRunControls']=frozen
     if not all(frozen.values()):raise ValueError('in-flight controls did not freeze')
     poll('a6.lastRun||a6.error',32)
     data=c.js('a6.lastRun');put(out/'frames.json',data);assert data and data['complete'],data and data['stopReason']
     assert data['samples'] and all(s['nodes']==a.nodes for s in data['samples'])
     log['stats']=data['stats'];log['transitions']=data['qualityTransitions'];log['final']=data['finalInfo'];log['routeSHA256']=digest((out/'frames.json').read_bytes())
     if a.mode=='adaptive' and a.nodes==10000:
      # Explicit, separate mechanic check AFTER the measured route. This does not
      # count as an automatic tier transition and is not used in the speed table.
      log['offRoutePolicyCheck']=[]
      for level in range(4):
       snap=c.js('a6.view(2,'+str(level)+',10000)')
       log['offRoutePolicyCheck'].append(snap)
       assert snap['info']['width']==2560 and snap['info']['height']==1600
      assert len(log['offRoutePolicyCheck'])==4
     if a.views:
      log['views']=[]
      for p in a.views:
       meta=c.js('a6.view('+str(p)+',0,'+str(a.nodes)+')');c.js('a6.hide(true)');image=capture(c,out/('pose-'+str(p)+'.png'));log['views'].append(dict(shot=image,observation=meta))
      c.js('a6.hide(false)');s0=c.js('a6.describe().camera');x,y=coord(c,'#stage',.7,.4)
      mouse(c,'mousePressed',x,y,button='left',buttons=1,clickCount=1);mouse(c,'mouseMoved',x+28,y+11,buttons=1);mouse(c,'mouseReleased',x+28,y+11,button='left',buttons=0);settle(c);s1=c.js('a6.describe().camera');mouse(c,'mouseWheel',x,y,deltaX=0,deltaY=-110);settle(c);s2=c.js('a6.describe().camera');click(c,'#reset');settle(c);s3=c.js('a6.describe().camera')
      log['interaction']={'orbitChanged':s0['eye']!=s1['eye'],'zoomChanged':s1['eye']!=s2['eye'],'resetRestored':s0['eye']==s3['eye'],'events':c.js('a6.interactions')}
      assert all(log['interaction'][k] for k in ('orbitChanged','zoomChanged','resetRestored'))
     if a.mode=='locked' and a.nodes==1000:
      c.js('a6.hide(false)')
      # Native selector and real pointer event, outside timed route. E1 center is
      # the physical surface at 1m. Menu remains visible in this extra capture.
      click(c,'#pose');key(c,'Home',36)
      for i in range(3):key(c,'ArrowDown',40)
      key(c,'Enter',13);settle(c);assert c.js('a6.describe().view')==3
      c.call('Input.dispatchMouseEvent',dict(type='mousePressed',x=1280,y=800,button='left',buttons=1,clickCount=1))
      c.call('Input.dispatchMouseEvent',dict(type='mouseReleased',x=1280,y=800,button='left',buttons=0,clickCount=1))
      settle(c);events=c.js('a6.interactions');assert events[-1].get('object'),events
      log['guiPick']={'events':events,'workbench':capture(c,out/'workbench.png')}
     log['passed']=True
    finally:
     log['network']=net(c.events,base);log['backgroundProxyDenials']=len(deny.denied)
     if log['network']['external'] or log['network']['badResponses'] or log['network']['errors']:log['passed']=False
   log['hardware'].append(readgpu())
  if not log['passed']:raise ValueError('See network/errors in capture.json')
 except BaseException as e:
  log['passed']=False;log['error']=str(e);raise
 finally:
  log['end']=utc();put(out/'capture.json',log)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--engine',choices=['three-webgl','three-webgpu','babylon'],required=True);p.add_argument('--mode',choices=['locked','adaptive'],required=True);p.add_argument('--nodes',type=int,choices=[100,1000,10000],required=True);p.add_argument('--out',required=True);p.add_argument('--views',type=int,nargs='*',help='Optional zero-based canonical poses, outside measured route');p.add_argument('--chrome',default=str(Path(os.environ['ProgramFiles'])/'Google/Chrome/Application/chrome.exe'));run(p.parse_args())

