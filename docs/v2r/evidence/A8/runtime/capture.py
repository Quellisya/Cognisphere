"""Repeat A8 with an isolated, loopback, actual Chrome/RTX session. Never overwrite evidence."""
import argparse,base64,hashlib,io,json,math,subprocess,sys,tempfile,time
from contextlib import contextmanager
from datetime import datetime,timezone
from pathlib import Path
from PIL import Image,ImageChops,ImageStat
from serve import serving,HERE,A8
sys.path.insert(0,str(A8.parent/'A5'/'viewer'))
from cdp import chrome_run,viewport,click,coord,key,mouse,settle,wait
W,H=2560,1600
EKEY='cognisphere.v2r.a8.environment.v1.P-ML-01'
SKEY='test.cognisphere.a8.sentinel.learning.fixture'
SENTINEL=json.dumps({'id':'synthetic-lesson','reviewAt':'2031-02-07T12:00:00Z','evidenceCount':2,'mastery':43,'resource':9},sort_keys=True,separators=(',',':'))
LUMA_MAX=255
def utc():return datetime.now(timezone.utc).isoformat()
def digest(b):return hashlib.sha256(b).hexdigest()
def dump(path,data):path.write_text(json.dumps(data,indent=1,ensure_ascii=False)+'\n',encoding='utf-8',newline='\n')
def say(msg):print(msg,flush=True)
def gpu():
    s=subprocess.run(['nvidia-smi','--query-gpu=name,temperature.gpu,utilization.gpu,memory.used','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True,timeout=5).stdout.strip().splitlines()[0]
    name,t,u,mb=s.rsplit(',',3)
    return {'name':name.strip(),'tempC':int(t),'utilPct':int(u),'vramMiB':int(mb),'at':utc()}
@contextmanager
def slot():
    import msvcrt
    file=Path(tempfile.gettempdir())/'cognisphere-a6-hardware-exclusive.lock'
    with file.open('a+b') as f:
        if f.tell()==0:f.write(b'1');f.flush()
        f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
def report_net(events,base):
    requests=[];errors=[];warnings=[];failures=[];writes=[]
    def url(s):
        if s.startswith(base+'/'):return s[len(base):]
        if s.startswith('blob:'+base+'/'):return 'blob:<local>'
        if s.startswith('data:'):return 'data:<embedded>'
        return s.split('?')[0]
    for event,data in events:
        if event=='Network.requestWillBeSent':
            req=data['request'];p=url(req['url']);requests.append(p)
            if req.get('method') not in ('GET','HEAD'):writes.append([req.get('method'),p])
        elif event=='Network.responseReceived' and data['response']['status']>=400:
            failures.append([url(data['response']['url']),data['response']['status']])
        elif event=='Runtime.exceptionThrown':
            d=data['exceptionDetails'];errors.append(d.get('exception',{}).get('description',d['text']))
        elif event=='Runtime.consoleAPICalled' and data['type'] in ('error','warning','warn'):
            (errors if data['type']=='error' else warnings).append(' '.join(str(i.get('value',i.get('description','')))[:3000] for i in data['args']))
        elif event=='Log.entryAdded' and data['entry'].get('level')=='error' and data['entry'].get('source')!='network':
            # Runtime exceptions also appear above; duplicates are harmless.
            errors.append(data['entry']['text'][:3000])
    ext=[u for u in requests if not u.startswith(('/docs/','blob:<local>','data:<embedded>','about:blank'))]
    return {'requests':requests,'external':ext,'errors':errors,'warnings':warnings,'failures':failures,'writes':writes}
def probe(c):
    info=c.js('window.a8?.describe?.()')
    if info and info.get('fault'):raise RuntimeError(info['fault'])
    return info
def ready(c):
    return wait(lambda:(d if (d:=probe(c)) and d.get('ready') else None),'A8 hardware ready',34)
def under(c):
    d=probe(c);assert d and d['ready'],d
    return d
def active_pose(d):return {k:d['pose'][k] for k in ('position','target','up','coordinate','transitionSerial')}
def store_read(c):
    return c.js('Object.fromEntries(Object.keys(localStorage).map(k=>[k,localStorage.getItem(k)]))')
def inject_sentinel(c):
    c.js('localStorage.setItem('+json.dumps(SKEY)+','+json.dumps(SENTINEL)+')')
def delay_keys(c,seq='w',sec=.35):
    code='Key'+seq.upper();p={'key':seq,'code':code,'windowsVirtualKeyCode':ord(seq.upper()),'nativeVirtualKeyCode':ord(seq.upper())}
    c.call('Input.dispatchKeyEvent',{'type':'keyDown',**p})
    try:time.sleep(sec)
    finally:c.call('Input.dispatchKeyEvent',{'type':'keyUp',**p})
    settle(c)
def input_focus(c):click(c,'#stage')
def capture_still(c,folder,label,hud=False):
    c.js('a8.hideHud('+str(not hud).lower()+')');settle(c)
    d=c.js('a8.saveFrame()')
    q=c.call('Page.captureScreenshot',{'format':'png','fromSurface':True,'captureBeyondViewport':False},timeout=12)
    raw=base64.b64decode(q['data']);im=Image.open(io.BytesIO(raw));assert im.size==(W,H);im.load()
    stat=im.convert('L');stat.thumbnail((256,160));sd=ImageStat.Stat(stat).stddev[0]
    assert sd>1.4,(label,sd)
    path=folder/(label+'.png')
    with path.open('xb') as out:out.write(raw)
    c.js('a8.hideHud(false)');settle(c)
    return d,{'file':path.name,'sha256':digest(raw),'bytes':len(raw),'width':W,'height':H,'lumaStd256':sd}
def check_trace(rows,kind):
    assert len(rows)>260,(kind,len(rows))
    serials={p['transitionSerial'] for p in rows}
    assert len(serials)==1,(kind,serials)
    pairs=[(math.dist(a['world'],b['world']),b['ms']-a['ms']) for a,b in zip(rows,rows[1:])]
    assert all(dt>=0 and d<=780 for d,dt in pairs),(kind,max(pairs))
    rad=[p['local'][1] for p in rows if p['mode']=='tour']
    if kind=='descent':
        assert max(rad)>=50000 and min(rad)<102
        assert all(b<=a+.00002 for a,b in zip(rad,rad[1:])),(kind,'non-monotonic radial height')
        assert {'orbit','entry','cloud','bay','low-city'}<={p['phase'] for p in rows}
        assert max((p['insideCloud'] or 0) for p in rows)>.12,'route did not enter actual cloud'
    b=sorted({p['biome'] for p in rows})
    if kind=='ecology':assert len(b)>=3,b
    return {'samples':len(rows),'biomes':b,'phases':sorted({p['phase'] for p in rows}),'maxDisplacementBetweenTraceSamplesM':max(p[0] for p in pairs),
      'maxElapsedGapMs':max(p[1] for p in pairs),'maxCloudInterior':max((p['insideCloud'] or 0) for p in rows),
      'id':rows[0]['id'],'transitionSerials':list(serials),'minClearance':min(p['clearance'] for p in rows)}
def run(args):
    out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=False)
    rec={'schema':'cognisphere.a8.browser-hardware/1','backendRequested':args.backend,'kind':args.group,'utc':utc(),'hardware':[],'images':{},'states':{},'checks':{}}
    t0=time.monotonic();lastTherm=0
    def thermal(boot=False):
        nonlocal lastTherm
        if not boot and time.monotonic()-lastTherm<1.5:return
        lastTherm=time.monotonic()
        item=gpu();rec['hardware'].append(item)
        if item['tempC']>=82 or boot and (item['tempC']>=70 or item['utilPct']>=35) or time.monotonic()-t0>117:
            raise RuntimeError('Temperature, GPU load or time limit: '+str(item))
    def shot(c,label,hud=False):
        thermal();d,i=capture_still(c,out,label,hud);rec['images'][label]=i;rec['states'][label]=d;say(label);return d
    def tour(c,kind,shots,tag=None):
        click(c,'#tour' if kind=='descent' else '#eco');d=under(c);idx=d['recordId'];seen=set();end=time.monotonic()+55
        while time.monotonic()<end:
            thermal();d=under(c);p=d['pose'];sec=p.get('routeSeconds') or 0
            for time_mark,name in shots:
                if sec>=time_mark and name not in seen and p.get('routeId')==kind:
                    shot(c,name);seen.add(name)
            if sec>0 and p.get('routeComplete') and p.get('routeId')==kind:break
            time.sleep(.035)
        else:raise TimeoutError(f'{kind} never reached route completion: '+str(d['pose']))
        rows=c.js('a8.getTrace('+str(idx)+')')
        record=check_trace(rows,kind);record['file']=(tag or kind)+'-trace.json';dump(out/record['file'],rows)
        rec['checks'][tag or kind]=record
        assert len(seen)==len(shots),(seen,shots)
        return under(c)
    try:
        with slot():
            thermal(boot=True)
            with serving() as base,chrome_run(args.chrome,'discrete') as (c,browser,hardware,proxy):
                path='/docs/v2r/evidence/A8/runtime/index.html?backend='+args.backend
                rec.update(browser=browser,cdpHardware=hardware,urlPath=path)
                viewport(c,(W,H));c.call('Page.navigate',{'url':base+path})
                try:
                    d=ready(c);ref=d['render'];thermal()
                    assert ref['kind']==args.backend and ref['actualSize']==[W,H]
                    if args.backend=='webgpu':assert ref['first']['commandBuffers']>0 and ref['first']['swapTexture']['width']==W and ref['first']['swapTexture']['height']==H
                    rec['initialRenderer']=ref;rec['glbSources']=d['sources'];rec['initialGeometry']=d['geometry']
                    if args.group=='smoke':
                        shot(c,'smoke-orbit',True)
                    elif args.group=='descent':
                        # Stored scene starts at the actual orbital camera. Set a noon reference (not a camera change).
                        click(c,'#preset-noon');shot(c,'V03-orbit')
                        d=tour(c,'descent',[(11.34,'atmosphere-entry'),(14.12,'V04-inside-cloud'),(17.57,'V05-south-bay')])
                        shot(c,'V06-low-city');rec['checks']['finalGeometryUnchanged']=d['geometry']==rec['initialGeometry']
                        assert rec['checks']['finalGeometryUnchanged']
                        # Same scene with an actual user-equivalent drag and then thrust key, not an injected pose.
                        eye=active_pose(d);links={k:v['world'] for k,v in d['anchors'].items()};x,y=coord(c,'#stage',.53,.59)
                        mouse(c,'mouseMoved',x,y,buttons=0);settle(c)
                        mouse(c,'mousePressed',x,y,button='left',buttons=1,clickCount=1);settle(c)
                        for k in range(1,6):
                            mouse(c,'mouseMoved',x+23*k,y-3.6*k,button='left',buttons=1);settle(c)
                        mouse(c,'mouseReleased',x+115,y-18,button='left',buttons=0,clickCount=1)
                        settle(c);drag=under(c);delay_keys(c,'w',.42);drive=under(c)
                        rec['checks']['manual']={'eyeBefore':eye,'drag':active_pose(drag),'drive':active_pose(drive),
                          'changedDirection':eye['target']!=drag['pose']['target'],'changedPosition':drag['pose']['position']!=drive['pose']['position'],
                          'positionMetres':math.dist(drag['pose']['position'],drive['pose']['position']),
                          'assetsUnmoved':links=={k:v['world'] for k,v in drive['anchors'].items()},'controls':drive['orbits']}
                        assert all(rec['checks']['manual'][n] for n in ('changedDirection','changedPosition','assetsUnmoved'))
                        shot(c,'manual-flight',True)
                    elif args.group=='environment':
                        # Fresh renderer, shared actual route first, then pause camera ON the bay. No preset camera jump.
                        inject_sentinel(c);click(c,'#preset-noon');tour(c,'descent',[]);click(c,'#flightpause')
                        assert under(c)['pose']['paused']
                        still=None;palette={}
                        for preset in ['dawn','noon','dusk','night','after-rain']:
                            click(c,'#preset-'+preset);d=shot(c,'bay-'+preset)
                            basePose=active_pose(d)
                            if still is None:still=basePose
                            assert still==basePose,(preset,'camera changed')
                            palette[preset]={k:d['environment'].get(k) for k in ('hhmm','phase','weather','wetness','sunDirection','daylight','effectiveRate')}
                        l=after=under(c);click(c,'#env-lock');locked=shot(c,'environment-locked',True)
                        assert locked['environment']['locked'] and locked['environment']['effectiveRate']==0
                        rec['checks']['palette']=palette
                        rec['checks']['fixedLightingPose']=still
                        assert locked['environment']['weather']=='after-rain' and locked['environment']['wetness']>.4
                        assert c.js("document.querySelector('#preset-noon').disabled")
                        prior=store_read(c);print('lock store',list(prior),flush=True)
                        assert set(prior)=={SKEY,EKEY} and prior[SKEY]==SENTINEL,prior
                        c.call('Page.reload',{'ignoreCache':True});reopened=ready(c);time.sleep(.48)
                        reopened=shot(c,'reopened-lock',True);after=store_read(c)
                        prev=locked['environment'];cur=reopened['environment'];k=('phase','hhmm','elapsedSec','sunDirection','effectiveRate')
                        assert all(prev[n]==cur[n] for n in k) and cur['locked'] and cur['persistence']=='loaded',(prev,cur)
                        # Biome weather is retained in the stored immutable map; no invented global override.
                        a=json.loads(after[EKEY]);o=json.loads(prior[EKEY])
                        assert a==o and after[SKEY]==SENTINEL and set(after)=={SKEY,EKEY}
                        rec['checks']['lockPersistence']={'lockedBefore':prev,'reloaded':cur,'weatherByBiome':a['overrides'],
                          'sameEnvironmentValue':prior[EKEY]==after[EKEY],'learningSentinelSame':prior[SKEY]==after[SKEY],
                          'learningSentinelSHA':digest(SENTINEL.encode()),'observedKeys':sorted(after),'onlySimulation':True}
                        tour(c,'descent',[],tag='reopened-descent')
                        onBay=shot(c,'reopened-bay-after-rain');same=onBay['environment']
                        assert active_pose(onBay)==still and all(same[n]==prev[n] for n in ('phase','hhmm','elapsedSec','weather','wetness','locked','biomeId'))
                        rec['checks']['lockPersistence']['sameBayAfterReload']=same;rec['checks']['lockPersistence']['matchesPreviousCamera']=True
                    elif args.group=='ecology':
                        click(c,'#preset-noon');tour(c,'descent',[])
                        d=tour(c,'ecology',[(3.7,'tidal-margin'),(7.0,'cedar-slopes'),(9.9,'ridge-overflight')])
                        shot(c,'inland-meadow',True)
                        # Use native control change for the observed local ecology zone.
                        click(c,'#preset-after-rain');d=shot(c,'inland-after-rain')
                        assert d['environment']['weather']=='after-rain' and d['environment']['wetness']>.4
                        rec['checks']['localWeather']={'biomeId':d['environment']['biomeId'],'weather':d['environment']['weather'],'geometry':d['geometry']}
                    elif args.group=='compat':
                        shot(c,'orbit-gl2',True)
                        d=tour(c,'descent',[]);shot(c,'low-city-gl2')
                        rec['checks']['sameGeometry']=d['geometry']==rec['initialGeometry']
                        assert rec['checks']['sameGeometry']
                    n=under(c)
                    rec['frameIntervalsMs']=c.js('a8.getIntervals()')
                    rec['completion']=n
                    assert n['world']['learningWrites']==0 and n['world']['workspacesOpened']==0
                finally:
                    rec['network']=report_net(c.events,base)
                    rec['proxyBackendRefusedBackgroundTraffic']=len(proxy.denied)
                assert not any(rec['network'][k] for k in ('external','errors','warnings','failures','writes')),rec['network']
        rec['status']='accepted';dump(out/'capture.json',rec);say('valid '+args.group)
    except Exception as e:
        rec['status']='rejected';rec['cause']=repr(e);dump(out/'capture.json',rec);raise
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);p.add_argument('--backend',choices=['webgpu','webgl2'],default='webgpu')
    p.add_argument('--group',choices=['smoke','descent','environment','ecology','compat'],required=True)
    p.add_argument('--chrome',default=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
    run(p.parse_args())
