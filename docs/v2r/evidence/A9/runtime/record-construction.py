"""Short silent capture of real authorized drone movement and 2→3 transition."""
import argparse,base64,io,json,math,time
from pathlib import Path
from PIL import Image
from capture import (A9,ENTRY,W,H,serving,chrome_run,viewport,actual_click,ready,ui,project,AI,snap,gpu,slot,report_net,settle,clean_backend,digest,say,dump,utc)
def record(args):
    out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=False)
    rec={'schema':'cognisphere.a9.real-time-construction/1','utc':utc(),'noAudio':True,'sourceRaster':[W,H],'deliveryRaster':[1280,800],
         'frames':[],'gpu':[],'network':None}
    imgs=[]
    with slot(),serving() as base:
        g=gpu();rec['gpu'].append(g);assert g['tempC']<70 and g['utilPct']<35
        with chrome_run(args.chrome,'discrete') as (c,b,gpu_info,proxy):
            viewport(c,[W,H]);c.call('Page.navigate',{'url':base+ENTRY+'?scope=buildings&backend=webgpu'})
            d=ready(c);rec['browser']=b;rec['backend']=d['scene']['render'];clean_backend(d,'webgpu')
            ui(c,'build.ai');ui(c,'build.collect');d=ui(c,'build.verify')
            assert project(d,AI)['constructionStatus']=='authorized'
            c.js('a9.hideHud(true)');settle(c)
            t0=time.monotonic();end=t0+19.0;last=0;check=t0-1.6;latest=t0
            while time.monotonic()<end and len(imgs)<105:
                now=time.monotonic()
                if now-check>=1.5:
                    check=now;g=gpu();rec['gpu'].append(g)
                    assert g['tempC']<82
                q=c.call('Page.captureScreenshot',{'format':'png','fromSurface':True,'captureBeyondViewport':False},timeout=10)
                raw=base64.b64decode(q['data']);p=Image.open(io.BytesIO(raw));assert p.size==(W,H)
                stamp=round((time.monotonic()-t0)*1000)
                d=snap(c);land=project(d,AI);loc=d['scene']['civilization']['construction'];cam=d['scene']['camera']['local']
                rec['frames'].append({'ms':stamp,'sha256':digest(raw),'phase':land['phase'],'construction':loc,'camera':cam,
                  'appWallMs':d['view']['nowMs'],'source':'Page.captureScreenshot','world':d['scene']['world']})
                imgs.append(p.convert('RGB').resize((1280,800),Image.Resampling.LANCZOS))
                time.sleep(max(0,.157-(time.monotonic()-now)))
            rec['network']=report_net(c.events,base); assert not any(rec['network'][k] for k in ('external','errors','warnings','failures','writes')),rec['network']
            rec['last']=snap(c)
    a=rec['frames'];phases={f['phase'] for f in a};coordinates=[tuple(f['construction'][0]['local']) for f in a if f['construction']]
    assert len(a)>28 and {2,3}<=phases and len(set(coordinates))>10,(phases,len(a),len(set(coordinates)))
    stable=[i for i,f in enumerate(a) if f['camera']==a[-1]['camera']]
    assert len(stable)>22
    # Whole-frame half-size preview, never shown inside the 3D workbench.
    durations=[max(1,x['ms']-y['ms']) for x,y in zip(a[1:],a)];durations.append(166)
    p=out/'real-construction.webp';imgs[0].save(p,save_all=True,append_images=imgs[1:],duration=durations,loop=0,quality=84,method=3)
    rec['durationMs']=sum(durations);rec['capturedFrameCount']=len(a);rec['previewSHA256']=digest(p.read_bytes());rec['bytes']=p.stat().st_size
    rec['phases']=sorted(phases);rec['distinctConstructionPoints']=len(set(coordinates))
    rec['durationPerFrameMs']=durations
    dump(out/'real-construction.json',rec)
    say(f"real frame capture {len(a)} frames, duration {rec['durationMs']} ms, phases {rec['phases']}")
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);p.add_argument('--chrome',default=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
    record(p.parse_args())
