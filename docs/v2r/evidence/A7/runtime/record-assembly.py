"""Capture the actual running canvas during 1 accessible assembly play; encode a silent WebP browser recording."""
import argparse,base64,hashlib,io,time
from pathlib import Path
from PIL import Image,ImageChops,ImageStat
from capture import A7,chrome_run,exclusive_slot,serving,gpu,viewport,click,wait,network,put,utc
import os
def run(a):
 p=Path(a.out).resolve();p.parent.mkdir(parents=True,exist_ok=True);assert not p.exists()
 steam=[];thermals=[];receipt={}
 def guard(boot=False):
  v=gpu();thermals.append(v);assert v['tempC']<82 and (not boot or v['tempC']<70 and v['utilPct']<35),v
 with exclusive_slot():
  guard(True)
  with serving() as base,chrome_run(a.chrome,'discrete') as (c,version,hw,deny):
   url=base+'/docs/v2r/evidence/A7/runtime/index.html?backend=webgpu&asset=math.matrix-multiplication.research-center'
   viewport(c,(2560,1600));c.call('Page.navigate',{'url':url})
   d=wait(lambda:(v if (v:=c.js('window.a7?.describe?.()')) and v['ready'] else None),'native page',25)
   assert d['backend']['kind']=='webgpu' and not d['fault'] and d['backend']['actualSize']==[2560,1600]
   click(c,'#assemble');c.js('a7.hide(true)')
   t0=time.monotonic();therm_at=t0
   while time.monotonic()-t0<6.20:
    t=time.monotonic()
    cap=c.call('Page.captureScreenshot',{'format':'jpeg','quality':86,'fromSurface':True,'captureBeyondViewport':False,
     'clip':{'x':0,'y':0,'width':2560,'height':1600,'scale':.5}})
    frame=Image.open(io.BytesIO(base64.b64decode(cap['data']))).convert('RGB')
    assert frame.size==(1280,800),frame.size
    steam.append((t,frame))
    if time.monotonic()-therm_at>1.5:guard();therm_at=time.monotonic()
    time.sleep(.018)
   s=c.js('a7.describe()');assert s['asset']['phase']==5 and s['backend']['errors']==[] and not s['fault']
   n=network(c.events,base);assert all(not n[k] for k in ('external','writes','badResponses','errors','warnings')),n
   receipt.update(browser=version,hardware=hw,backend=s['backend'],source=s['asset']['source'],network=n,utc=utc(),firstShow=d['asset']['id'],finalPhase=s['asset']['phase'],events=s['messages'])
  guard()
 # Encode only native Browser screencast frames, outside GPU load, preserving capture timestamp intervals.
 assert len(steam)>=12,len(steam)
 steam.sort(key=lambda x:x[0]);t=steam[0][0]
 dts=[max(1,round(1000*(n-steam[i][0]))) for i,(n,_) in enumerate(steam[1:])]
 frames=[f for _,f in steam];durs=dts+[480]
 first,last=frames[0],frames[-1];diff=ImageChops.difference(first,last)
 assert sum(ImageStat.Stat(diff).mean)>2,'construction did not change pixels'
 frames[0].save(p,format='WEBP',save_all=True,append_images=frames[1:],duration=durs,loop=0,quality=83,method=2)
 with Image.open(p) as r:assert r.is_animated and r.n_frames>=10 and r.size==(1280,800)
 receipt.update(frameCount=len(frames),durationsMs=durs,seconds=sum(durs)/1000,
   capture='Chrome CDP Page.captureScreenshot sequence, compositor-native 2560x1600, capture scale .5 gives 1280x800, silent',
   thermal=thermals,path=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)
 put(p.with_suffix('.json'),receipt)
 print('Recorded',len(frames),'actual frames',round(sum(durs)/1000,3),'sec',p.stat().st_size,'bytes',flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);p.add_argument('--chrome',default=str(Path(os.environ['ProgramFiles'])/'Google/Chrome/Application/chrome.exe'))
 run(p.parse_args())

