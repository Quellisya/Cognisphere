"""Actual Chrome compositor recording of A8's continuous descent, silent; never used as the runtime."""
import argparse,base64,io,math,time
from pathlib import Path
from PIL import Image,ImageStat,ImageChops
from capture import slot,serving,chrome_run,viewport,click,gpu,ready,under,dump,digest,utc,report_net,check_trace
def record(args):
    path=Path(args.out).resolve();assert not path.exists() and not path.with_suffix('.json').exists()
    if not path.parent.is_dir():raise FileNotFoundError(path.parent)
    shots=[];temps=[];poses=[];r={}
    def guard(start=False):
        q=gpu();temps.append(q);assert q['tempC']<82 and (not start or q['tempC']<70 and q['utilPct']<35),q
    with slot():
        guard(True)
        with serving() as base,chrome_run(args.chrome,'discrete') as (c,version,hw,proxy):
            viewport(c,(2560,1600));c.call('Page.navigate',{'url':base+'/docs/v2r/evidence/A8/runtime/index.html?backend=webgpu'})
            d=ready(c)
            assert d['render']['first']['commandBuffers']>0 and d['render']['actualSize']==[2560,1600],d['render']
            click(c,'#preset-noon');c.js('a8.hideHud(true)')
            def frame():
                v=c.call('Page.captureScreenshot',{'format':'jpeg','quality':89,'fromSurface':True,'captureBeyondViewport':False,
                    'clip':{'x':0,'y':0,'width':2560,'height':1600,'scale':.5}},timeout=12)
                b=base64.b64decode(v['data']);im=Image.open(io.BytesIO(b)).convert('RGB')
                assert im.size==(1280,800),im.size
                return im
            # Hold an actual orbit still before issuing the real DOM click. All later frames advance one real scene.
            t0=time.monotonic(); shots.append((t0,frame()))
            c.js('a8.hideHud(false)');click(c,'#tour');c.js('a8.hideHud(true)')
            last=t0;tail=0;serial=under(c)['recordId'];count=0
            while time.monotonic()-t0<44:
                t=time.monotonic()
                if t-last>1.50:guard();last=time.monotonic()
                shots.append((t,frame()));count+=1
                if count%4==0:
                    p=under(c)['pose'];poses.append({'elapsedRecordMs':round((t-t0)*1000,3),'position':p['position'],
                       'local':p['coordinate'],'phase':p['phase'],'routeSeconds':p['routeSeconds']})
                    if p['routeComplete'] and p['routeId']=='descent':
                        if not tail:tail=t
                        if t-tail>.66:break
                time.sleep(.021)
            final=under(c)
            assert final['pose']['routeComplete'] and final['pose']['coordinate'][1]<68,final['pose']
            tr=check_trace(c.js('a8.getTrace('+str(serial)+')'),'descent')
            n=report_net(c.events,base);assert not any(n[k] for k in ('external','errors','warnings','failures','writes')),n
            r.update(schema='cognisphere.a8.real-recording/1',browser=version,cdpHardware=hw,initialBackend=d['render'],finalBackend=final['render'],
               traceChecks=tr,poseSamples=poses,appNetwork=n,thermals=temps,utc=utc(),continuousSingleScene=True,
               first=d['pose']['coordinate'],last=final['pose']['coordinate'],audio=False)
        guard()
    assert len(shots)>=72,len(shots)
    dts=[max(1,round(1000*(t-shots[i][0]))) for i,(t,_) in enumerate(shots[1:])]+[440]
    images=[im for _,im in shots]
    assert sum(ImageStat.Stat(ImageChops.difference(images[0],images[-1])).mean)>7,'recording scene identical'
    images[0].save(path,format='WEBP',save_all=True,append_images=images[1:],duration=dts,loop=0,quality=79,method=2)
    with Image.open(path) as im:
        assert im.is_animated and im.n_frames>=42 and im.size==(1280,800)
        frames=im.n_frames
    raw=path.read_bytes()
    r.update(file=path.name,sha256=digest(raw),bytes=len(raw),capture='Chrome compositor CDP capture native 2560×1600 then .5x, no crop; local browser action',
       framesAcquired=len(shots),framesEncoded=frames,frameDurationsMs=dts,seconds=sum(dts)/1000,durationIsActual=True)
    dump(path.with_suffix('.json'),r);print('recorded',r['seconds'],'s, native frames',len(shots),'->',frames,len(raw),'B',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);p.add_argument('--chrome',default=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
    record(p.parse_args())
