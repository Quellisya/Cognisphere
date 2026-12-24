"""A7 real-browser evidence capture. RTX/Chrome, one bounded exclusive slot and fresh isolated profile."""
import argparse,base64,hashlib,io,json,os,sys,tempfile,time,subprocess
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, ImageStat
from serve import serving,HERE,A7
sys.path.insert(0,str(A7.parent/'A5'/'viewer'))
from cdp import chrome_run,viewport,click,click_xy,coord,key,mouse,settle,wait
def utc():return datetime.now(timezone.utc).isoformat()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def put(p,data):p.write_bytes((json.dumps(data,ensure_ascii=False,indent=1)+'\n').encode('utf8'))
def gpu():
 s=subprocess.run(['nvidia-smi','--query-gpu=name,temperature.gpu,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True,timeout=5).stdout.strip().splitlines()[0]
 n,t,u=s.rsplit(',',2);return {'name':n.strip(),'tempC':int(t),'utilPct':int(u),'at':utc()}
@contextmanager
def exclusive_slot():
 import msvcrt
 p=Path(tempfile.gettempdir())/'cognisphere-a6-hardware-exclusive.lock'
 with p.open('a+b') as f:
  if f.tell()==0:f.write(b'1');f.flush()
  f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
  try:yield
  finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
def network(events,base):
 req=[];err=[];warn=[];bad=[];writes=[]
 def path(url):
  if url.startswith(base+'/'):return url[len(base):]
  if url.startswith('blob:'+base+'/'):return 'blob:<local>'
  if url.startswith('data:'):return 'data:<embedded>'
  return url.split('?')[0]
 for ev,p in events:
  if ev=='Network.requestWillBeSent':
   r=p['request'];req.append(path(r['url']))
   if r.get('method') not in ('GET','HEAD'):writes.append([r.get('method'),path(r['url'])])
  if ev=='Network.responseReceived' and p['response']['status']>=400:bad.append([path(p['response']['url']),p['response']['status']])
  if ev=='Runtime.exceptionThrown':err.append(p['exceptionDetails'].get('exception',{}).get('description',p['exceptionDetails']['text']))
  if ev=='Runtime.consoleAPICalled' and p['type'] in ('error','warning','warn'):
   (err if p['type']=='error' else warn).append(' '.join(str(i.get('value',i.get('description','')))[:1500] for i in p['args']))
 return dict(requests=req,external=[u for u in req if not u.startswith(('/docs/','blob:<local>','data:<embedded>','about:blank'))],writes=writes,badResponses=bad,errors=err,warnings=warn)
def native_select(c,selector,value):
 opt=c.js("Array.from(document.querySelector("+json.dumps(selector)+").options).findIndex(o=>o.value==="+json.dumps(value)+")")
 assert opt>=0,(selector,value)
 click(c,selector);key(c,'Home',36)
 for _ in range(opt):key(c,'ArrowDown',40)
 key(c,'Enter',13);settle(c)
 actual=c.js("document.querySelector("+json.dumps(selector)+").value")
 assert actual==value,(selector,value,actual)
def wait_asset(c,id):
 def ok():
  d=c.js('a7.describe()')
  if d.get('fault'):raise RuntimeError(d['fault'])
  return d if not d['pending'] and d.get('asset') and d['asset']['id']==id else None
 return wait(ok,'asset loaded '+id,28)
def show(c,id):
 native_select(c,'#asset',id)
 return wait_asset(c,id)
def record(c):
 d=c.js('a7.describe()')
 assert not d.get('fault'),d.get('fault')
 return {k:d[k] for k in ('world','asset','guide','backend','generation','loadingMs','selectedPart','sceneEpoch') if k in d}
def image(c,folder,label,gui=False):
 c.js('a7.hide('+str(not gui).lower()+')');settle(c)
 c.js('a7.saveFrame()');settle(c)
 v=c.call('Page.captureScreenshot',dict(format='png',fromSurface=True,captureBeyondViewport=False))
 b=base64.b64decode(v['data']);im=Image.open(io.BytesIO(b));assert im.size==(2560,1600)
 lum=im.convert('L');lum.thumbnail((256,160));std=ImageStat.Stat(lum).stddev[0];assert std>1,('blank photo',label)
 f=folder/(label+'.png');assert not f.exists();f.write_bytes(b)
 c.js('a7.hide(false)');settle(c)
 return {'file':f.name,'sha256':digest(b),'bytes':len(b),'width':2560,'height':1600,'lumaStd256':std}
def say(label):print(label,flush=True)
def run(args):
 out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=False)
 rec={'backendRequested':args.backend,'group':args.group,'utc':utc(),'hardware':[],'images':{},'checks':{},'states':{}}
 t0=time.monotonic()
 def therm(boot=False):
  v=gpu();rec['hardware'].append(v)
  if v['tempC']>=82 or (boot and (v['utilPct']>=35 or v['tempC']>=70)) or time.monotonic()-t0>128:
   raise RuntimeError("Too hot, not idle, or budget exceeded: "+str(v))
 def shot(c,label,gui=False):
  therm();rec['states'][label]=record(c);r=image(c,out,label,gui);rec['images'][label]=r;say(label)
 def state(c,name):rec['states'][name]=record(c);return rec['states'][name]
 try:
  with exclusive_slot():
   therm(True)
   with serving() as base,chrome_run(args.chrome,'discrete') as (c,ver,hardware,proxy):
    url=base+'/docs/v2r/evidence/A7/runtime/index.html?backend='+args.backend
    rec.update({'browser':ver,'cdpHardware':hardware,'urlPath':url[len(base):],'version':'A7 native Three r187'})
    viewport(c,(2560,1600));c.call('Page.navigate',{'url':url})
    try:
     def ready():
      d=c.js('window.a7?.describe?.()')
      if d and d.get('fault'):raise RuntimeError(d['fault'])
      return d if d and d['ready'] else None
     d=wait(ready,'A7 workbench',28)
     assert not d['missing'],d['missing']
     assert d['backend']['kind']==args.backend and d['backend']['actualSize']==[2560,1600],d['backend']
     rec['catalog']=d['assets'];rec['firstRenderer']=d['backend'];say('native ready '+args.backend)
     if args.group=='buildings':
      shot(c,'landmark-overview')
      a=state(c,'orbit-before')['asset']['camera']
      x,y=coord(c,'#stage',.63,.53)
      mouse(c,'mousePressed',x,y,button='left',buttons=1,clickCount=1)
      mouse(c,'mouseMoved',x+118,y-19,buttons=1);mouse(c,'mouseReleased',x+118,y-19,button='left',buttons=0)
      settle(c);b=state(c,'orbit-drag')['asset']['camera']
      mouse(c,'mouseWheel',x,y,deltaX=0,deltaY=-110);settle(c);z=state(c,'orbit-zoom')['asset']['camera']
      click(c,'#reset');settle(c);rst=state(c,'orbit-reset')['asset']['camera']
      rec['checks']['dragZoomReset']=a['eye']!=b['eye'] and b['eye']!=z['eye'] and a==rst
      assert rec['checks']['dragZoomReset']
      native_select(c,'#camera','frontcourt');shot(c,'landmark-frontcourt')
      native_select(c,'#camera','service');shot(c,'landmark-service');native_select(c,'#camera','socket');shot(c,'landmark-north-bypass')
      native_select(c,'#variant-north-feed','exchanger');shot(c,'landmark-north-exchanger')
      ba=rec['states']['landmark-north-bypass']['asset'];ex=rec['states']['landmark-north-exchanger']['asset']
      assert ba['anchors']==ex['anchors'] and ba['identity']==ex['identity']
      assert {p['id'] for p in ba['parts'] if p['visible'] and p['id'].startswith('module.north.')}=={'module.north.bypass'}
      assert {p['id'] for p in ex['parts'] if p['visible'] and p['id'].startswith('module.north.')}=={'module.north.exchanger'}
      rec['checks']['sameSocketDistinctVariant']=True
      native_select(c,'#camera','near');shot(c,'landmark-e1')
      hit=rec['states']['landmark-e1']['asset']['centerPick'];assert hit and abs(hit['meters']-1)<.05,hit
      click_xy(c,*coord(c,'#stage'));settle(c);r=state(c,'landmark-native-pick')['selectedPart']
      assert r and abs(r['meters']-1)<.05 and r['face'] is not None,r
      sample=c.js('a7.sample(64)');put(out/'landmark-native-frames.json',sample);assert sample['samples']>=32
      show(c,'math.matrix-multiplication.research-center');shot(c,'research-overview')
      native_select(c,'#camera','back');shot(c,'research-back')
      native_select(c,'#camera','near');shot(c,'research-entry')
      r=rec['states']['research-entry']['asset']['centerPick'];assert 3<=r['meters']<=5,r
      click(c,'#detach');settle(c);d=state(c,'research-plaquedetached')['asset']
      click(c,'#detach');settle(c);r=state(c,'research-plaquerestored')['asset']
      bp=next(p for p in rec['states']['research-entry']['asset']['parts'] if p['id']=='matrix-research.identity')
      dp=next(p for p in d['parts'] if p['id']==bp['id']);rp=next(p for p in r['parts'] if p['id']==bp['id'])
      assert bp['position']==rp['position'] and dp['position']!=bp['position'] and dp['detached'] and not rp['detached']
      native_select(c,'#camera','window');shot(c,'research-window');native_select(c,'#light','night');shot(c,'research-window-night');native_select(c,'#light','day')
      native_select(c,'#camera','overview');click(c,'#explode');shot(c,'research-exploded')
      click(c,'#explode');settle(c);rec['checks']['researchExplodedMoved']=any(p['position']!=b['position'] for p,b in zip(rec['states']['research-exploded']['asset']['parts'],rec['states']['research-overview']['asset']['parts']))
      assert rec['checks']['researchExplodedMoved']
      x,y=coord(c,'#phase',.37,.5);click_xy(c,x,y);settle(c);shot(c,'research-assembly')
      click(c,'#assemble');settle(c);inflight=state(c,'research-during-assembly')['asset']
      done=wait(lambda:c.js('a7.describe().asset.phase===5'),'assembly finishes',9)
      built=state(c,'research-finished')['asset'];assert done and inflight['visibleMeshes']<built['visibleMeshes']
      rec['checks']['researchAssemblyParts']=True
      native_select(c,'#lod','far');far=state(c,'research-lod-far')['asset']
      assert far['visibleMeshes']!=built['visibleMeshes'] and far['identity']==built['identity']
      rec['checks']['researchSwapLodAndStablePlaque']=True
     elif args.group=='landmark':
      native_select(c,'#camera','back');shot(c,'landmark-back')
      b=rec['states']['landmark-back']['asset'];assert b['camera']['eye'][2]<0
      click(c,'#explode');shot(c,'landmark-back-exploded')
      e=rec['states']['landmark-back-exploded']['asset']
      click(c,'#explode');shot(c,'landmark-back-restored')
      r=rec['states']['landmark-back-restored']['asset']
      moved=[x['id'] for x,y in zip(e['parts'],b['parts']) if x['visible'] and x['position']!=y['position']]
      assert len(moved)>=8 and b['parts']==r['parts'] and b['camera']==e['camera']==r['camera']
      rec['landmarkRestore']={'movedParts':moved,'sameExactWorldPositions':True,'camera':b['camera']}
      rec['checks']['landmarkFullBackExplodeAndExactRestore']=True
     elif args.group=='world':
      show(c,'generic.foldleaf.library')
      native_select(c,'#camera','near');gate=state(c,'generic-entry')['asset']['centerPick'];assert 3<=gate['meters']<=5,gate
      native_select(c,'#camera','overview');shot(c,'generic-base')
      click(c,'#generation summary');settle(c)
      def generate(domain,seed):
       for sel,val in (('#domain',domain),('#seed',seed)):
        click(c,sel)
        c.call('Input.dispatchKeyEvent',dict(type='rawKeyDown',key='a',code='KeyA',modifiers=2,windowsVirtualKeyCode=65))
        c.call('Input.dispatchKeyEvent',dict(type='keyUp',key='a',code='KeyA',modifiers=2,windowsVirtualKeyCode=65))
        c.call('Input.insertText',{'text':str(val)})
       click(c,'#form button')
       d=wait_asset(c,'generic.live')
       assert d['generation']['domain']==domain and d['generation']['seed']==seed,d['generation']
       return d['generation']
      new=generate('潮间带微生物',73);shot(c,'generic-new-biota')
      same=generate('潮间带微生物',73)
      assert new==same
      another=generate('版画修复',21);shot(c,'generic-new-printcraft')
      assert new['geometryPositionsSHA256']!=another['geometryPositionsSHA256'] and new['anchors']==another['anchors'] and new['parts']==another['parts']
      native_select(c,'#lod','far');f=state(c,'generic-live-far')['asset']
      assert f['visibleMeshes']!=rec['states']['generic-new-printcraft']['asset']['visibleMeshes']
      rec['checks']['reproducibleGeometryNotRename']=True
      show(c,'guide.solid')
      click(c,'#draft');c.call('Input.insertText',{'text':'测试草稿'})
      shot(c,'guide-solid')
      click(c,'#form-hologram');wait_asset(c,'guide.hologram');shot(c,'guide-hologram')
      click(c,'#form-icon');wait_asset(c,'guide.icon');shot(c,'guide-icon')
      click(c,'#form-solid');wait_asset(c,'guide.solid');d=state(c,'guide-return')
      g=[rec['states'][k] for k in ('guide-solid','guide-hologram','guide-icon','guide-return')]
      assert all(x['guide']['draft']=='测试草稿' and x['asset']['identity']==g[0]['asset']['identity'] for x in g)
      assert len({x['asset']['source'][0]['sha256'] for x in g})==3
      rec['checks']['threeGuideShapesOneDraftIdentity']=True
      show(c,'S-AI-00');shot(c,'management-star')
      show(c,'P-ML-01');shot(c,'ml-planet-initial')
      native_select(c,'#growth','mature');shot(c,'ml-planet-mature')
      a,b=[rec['states'][k] for k in ('ml-planet-initial','ml-planet-mature')]
      assert a['asset']['identity']==b['asset']['identity'] and a['world']==b['world'] and a['asset']['visibleMeshes']<b['asset']['visibleMeshes']
      assert b['world']['star']['count']==1 and b['asset']['kind']=='planet'
      rec['checks']['planetMatureWithoutReclassification']=True
      show(c,'surface.ai.tidal-walk');shot(c,'tidalwalk-overview')
      click(c,'#motion');time.sleep(.30);s=state(c,'tidalwalk-wind');assert s['asset']['motionTime']>0 and s['asset']['clips'];click(c,'#motion')
      native_select(c,'#lod','far')
      f=state(c,'tidalwalk-far')['asset'];assert f['visibleMeshes']!=rec['states']['tidalwalk-overview']['asset']['visibleMeshes']
      rec['checks']['groundModuleMotionAndLOD']=True
     else:
      shot(c,'webgl-landmark',True)
      show(c,'math.matrix-multiplication.research-center');native_select(c,'#camera','near');shot(c,'webgl-research-entry')
      show(c,'guide.solid');click(c,'#motion');time.sleep(.30);shot(c,'webgl-guide');click(c,'#motion')
      rec['checks']['explicitWebGLCompatibility']=True
     d=c.js('a7.describe()');rec['interactions']=d['messages'];assert not d['fault'] and not d['backend']['errors'],d['fault']
     rec['worldFinal']=d['world'];assert d['world']['persistentWrites']==0 and d['world']['rewards']==0 and not d['world']['authorizedOperation']
     rec['passed']=all(rec['checks'].values())
    finally:
     rec['network']=network(c.events,base);rec['proxyBackgroundDenials']=len(proxy.denied)
     n=rec['network']
     if n['external'] or n['writes'] or n['badResponses'] or n['errors']:rec['passed']=False
   therm()
  if not rec['passed']:raise ValueError('A7 capture has failing checks or network/browser errors')
 except BaseException as e:
  rec['passed']=False;rec['error']=str(e);raise
 finally:
  rec['end']=utc();put(out/'capture.json',rec)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--backend',choices=['webgpu','webgl2'],required=True);p.add_argument('--group',choices=['buildings','world','compat','landmark'],required=True)
 p.add_argument('--out',required=True);p.add_argument('--chrome',default=str(Path(os.environ['ProgramFiles'])/'Google/Chrome/Application/chrome.exe'))
 run(p.parse_args())

