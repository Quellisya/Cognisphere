"""User-equivalent A9 hardware review. One exclusive native GPU/browser job; never overwrite."""
import argparse, base64, hashlib, io, json, math, subprocess, sys, tempfile, time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, ImageStat
from serve import serving, allowed, A9, ENTRY
sys.path.insert(0,str(A9.parent/'A5'/'viewer'))
from cdp import chrome_run,viewport,click,coord,key,mouse,settle,wait

W,H=2560,1600
AI,GEN='P-ML-01|E17','P-GENERIC-A9|E17'
MATRIX,WEST='P-ML-01|matrix','P-ML-01|west'
SKEY='test.cognisphere.a9.independent-learning-sentinel'
SENTINEL='{"learning":{"pending":2,"mastery":73,"dp":91},"origin":"unrelated synthetic readback"}'
def utc():return datetime.now(timezone.utc).isoformat()
def digest(b):return hashlib.sha256(b).hexdigest()
def dump(path,data):path.write_text(json.dumps(data,indent=1,ensure_ascii=False)+'\n',encoding='utf-8',newline='\n')
def say(text):print(text,flush=True)
def gpu():
    raw=subprocess.run(['nvidia-smi','--query-gpu=name,temperature.gpu,utilization.gpu,memory.used','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True,timeout=5).stdout.strip().splitlines()[0]
    name,t,u,v=raw.rsplit(',',3)
    return {'name':name.strip(),'tempC':int(t),'utilPct':int(u),'vramMiB':int(v),'at':utc()}
@contextmanager
def slot():
    import msvcrt
    path=Path(tempfile.gettempdir())/'cognisphere-a6-hardware-exclusive.lock'
    with path.open('a+b') as f:
        if f.tell()==0:f.write(b'1');f.flush()
        f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
def report_net(events,base):
    req=[];errors=[];warnings=[];failures=[];writes=[]
    def clip(s):
        if s.startswith(base+'/'):return s[len(base):]
        if s.startswith('blob:'+base+'/'):return 'blob:<local>'
        if s.startswith('data:'):return 'data:<embedded>'
        return s.split('?')[0]
    for ev,d in events:
        if ev=='Network.requestWillBeSent':
            r=d['request'];p=clip(r['url']);req.append(p)
            if r.get('method') not in ('GET','HEAD'):writes.append([r.get('method'),p])
        elif ev=='Network.responseReceived' and d['response']['status']>=400:
            failures.append([clip(d['response']['url']),d['response']['status']])
        elif ev=='Runtime.exceptionThrown':
            q=d['exceptionDetails'];errors.append(q.get('exception',{}).get('description',q['text']))
        elif ev=='Runtime.consoleAPICalled' and d['type'] in ('error','warning','warn'):
            (errors if d['type']=='error' else warnings).append(' '.join(str(i.get('value',i.get('description','')))[:3000] for i in d['args']))
        elif ev=='Log.entryAdded' and d['entry'].get('level')=='error' and d['entry'].get('source')!='network':
            errors.append(d['entry']['text'][:3000])
    external=[u for u in req if not u.startswith(('/docs/','blob:<local>','data:<embedded>','about:blank'))]
    requests=sorted(set(req))
    localHashes={}
    for name in requests:
        path=allowed(name) if name.startswith('/docs/') else None
        if path and path.suffix in ('.mjs','.js','.json','.css','.html','.glb','.png','.bin'):
            localHashes[name.split('?')[0]]=digest(path.read_bytes())
    return {'requests':requests,'external':external,'errors':errors,'warnings':warnings,'failures':failures,'writes':writes,'localHashes':localHashes}
def snap(c):
    q=c.js('window.a9?.describe?.()')
    if q and q.get('fault'):raise RuntimeError(q['fault'])
    return q
def ready(c):return wait(lambda:(d if (d:=snap(c)) and d.get('ready') else None),'A9 hardware readiness',40)
def actual_click(c,sel):
    found=c.js('(()=>{const x=document.querySelector('+json.dumps(sel)+');if(!x||x.disabled)return false;x.scrollIntoView({block:"center"});return !!x.offsetWidth})()')
    assert found,('Visible DOM control missing',sel)
    settle(c);click(c,sel);settle(c)
def ui(c,id,ok=True):
    actual_click(c,'button[data-intent="'+id+'"]');d=snap(c);r=d['view']['lastAction']
    assert r and r['id']==id and r['ok']==ok,(id,r)
    return d
def tab(c,id):actual_click(c,'[data-presentation-tab="'+id+'"]')
def camera(c,id):
    actual_click(c,'button[data-camera="'+id+'"]')
    wait(lambda:(d if (d:=snap(c))['scene']['activeCamera']==id and not d['scene']['camera']['moving'] else False),'camera '+id,5)
def view(c):return snap(c)['view']
def stored(c):
    return c.js('Object.fromEntries(Object.keys(localStorage).map(k=>[k,localStorage.getItem(k)]))')
def project(d,site):
    return next(x for x in d['view']['growth']['plots'] if x['siteId']==site)
def drawn(d,site):return next(x for x in d['scene']['neighborhood']['plots'] if x['siteId']==site)
def krow(d,k):return next(x for x in d['view']['growth']['knowledge'] if x['id']==k)
def economy(d):return d['view']['economy']
def observed(d,id):return next(x for x in d['scene']['observedProjections'] if x['siteId']==id)
def clean_backend(d,b):
    r=d['scene']['render']
    assert r['kind']==b and r['actualSize']==[W,H] and not r['errors'] and not r['lost']
    if b=='webgpu':
        f=r['first'];s=f['swapTexture']
        assert f['commandBuffers']>0 and (s['width'],s['height'])==(W,H)
    else:assert r['first']['drawingBuffer']==[W,H] and 'swiftshader' not in r['hardware'].lower()
    assert d['viewport']['internal']==[W,H] and d['realWorkspaceOpens']==d['realLearningWrites']==d['appRewardWrites']==0
def run(a):
    out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=False)
    rec={'schema':'cognisphere.a9.capture/1','group':a.group,'requestedBackend':a.backend,'utc':utc(),'hardware':[],'images':{},'states':{},'checks':{}}
    t0=time.monotonic();checked=-2
    def therm(force=False,boot=False):
        nonlocal checked
        if not force and time.monotonic()-checked<1.5:return
        checked=time.monotonic()
        x=gpu();rec['hardware'].append(x)
        if x['tempC']>=82 or boot and (x['tempC']>=70 or x['utilPct']>=35) or checked-t0>160:
            raise RuntimeError('GPU thermal/exclusive/time limit: '+str(x))
    def shot(c,n,hud=False):
        therm()
        c.js('a9.hideHud('+str(not hud).lower()+')');settle(c)
        d=c.js('a9.saveFrame()'); clean_backend(d,a.backend)
        q=c.call('Page.captureScreenshot',{'format':'png','fromSurface':True,'captureBeyondViewport':False},timeout=12)
        raw=base64.b64decode(q['data']);im=Image.open(io.BytesIO(raw));assert im.size==(W,H);im.load()
        g=im.convert('L');g.thumbnail((256,160));dev=ImageStat.Stat(g).stddev[0];assert dev>1.8,(n,dev)
        path=out/(n+'.png')
        with path.open('xb') as f:f.write(raw)
        rec['states'][n]=d;rec['images'][n]={'file':path.name,'sha256':digest(raw),'bytes':len(raw),'size':[W,H],'lumaStd256':dev}
        c.js('a9.hideHud(false)');settle(c);say(n)
        return d
    def intended(c,i,ok=True):
        therm()
        return ui(c,i,ok)
    def phase(c,site,p,label,hud=False):
        d=snap(c);v='ai' if site==AI else 'generic'
        wait(lambda:not snap(c)['scene']['camera']['moving'],'same plot camera settled',5)
        d=shot(c,label,hud)
        assert d['scene']['activeCamera']==v,(v,d['scene']['activeCamera'])
        assert project(d,site)['phase']==drawn(d,site)['phase']==p,(label,project(d,site),drawn(d,site))
        return d
    def inspect_before(values,key):
        return {'onlyIsolatedKey':set(values)=={SKEY,key},'sentinelSame':values.get(SKEY)==SENTINEL,'sentinelSHA256':digest(values.get(SKEY,'').encode()),'keys':sorted(values)}
    try:
      with slot(),serving() as base:
        therm(force=True,boot=True)
        with chrome_run(a.chrome,'discrete') as (c,ver,system,proxy):
            rec['browser']=ver;rec['browserGpu']=system
            page=base+ENTRY+'?scope='+('main' if a.group=='smoke' else a.group)+'&backend='+a.backend
            viewport(c,[W,H]);c.call('Page.navigate',{'url':page});d=ready(c);clean_backend(d,a.backend)
            rec['initial']=d
            try:
                if a.group=='smoke':
                    shot(c,'bay',True);camera(c,'street');shot(c,'street');time.sleep(.5);shot(c,'street-motion')
                elif a.group=='buildings':
                    c.js('localStorage.setItem('+json.dumps(SKEY)+','+json.dumps(SENTINEL)+')')
                    shot(c,'city-with-dynamics');camera(c,'street');m1=shot(c,'district-a')
                    time.sleep(.72);m2=shot(c,'district-b')
                    u=lambda row:{s['id']:s['local'] for s in row['scene']['civilization']['samples']}
                    aa,bb=u(m1),u(m2);moved={i:math.dist(aa[i],bb[i]) for i in aa.keys()&bb.keys() if aa[i]!=bb[i]};assert moved
                    rec['checks']['motion']={'sameCamera':m1['scene']['camera']['local']==m2['scene']['camera']['local'],'moved':moved}
                    assert rec['checks']['motion']['sameCamera']
                    assert m1['scene']['neighborhood']['replacedLots']==59 and len(m1['scene']['neighborhood']['types'])>=5
                    camera(c,'harbor');shot(c,'harbor-dynamics')
                    phase_pairs=[]
                    for suffix,site in [('ai',AI),('generic',GEN)]:
                        sel='build.'+suffix
                        intended(c,sel);pp=[phase(c,site,0,suffix+'-0-natural')]
                        intended(c,'build.collect');pp.append(phase(c,site,1,suffix+'-1-collected',suffix=='ai'))
                        if suffix=='ai':
                            v=project(pp[-1],site);r=intended(c,'build.recommend');m=intended(c,'build.plan')
                            rn,mm=project(r,site),project(m,site)
                            assert v['mastery'] is None and rn['mastery'] is None and mm['mastery'] is None
                            assert mm['phase']==1 and mm['constructionStatus']==v['constructionStatus']
                            rec['checks']['recommendation']={'before':v,'recommended':rn,'manual':mm}
                        intended(c,'build.verify');pp.append(phase(c,site,2,suffix+'-2-foundations'))
                        if suffix=='ai':
                            time.sleep(.43);construction=shot(c,'ai-transport-before')
                            time.sleep(.55);construction2=shot(c,'ai-transport-after')
                            ca=construction['scene']['civilization']['construction'];cb=construction2['scene']['civilization']['construction']
                            assert ca and cb and ca[0]['local']!=cb[0]['local'],(ca,cb)
                            rec['checks']['constructionMotion']={'before':ca,'after':cb}
                        intended(c,'time.20s');pp.append(phase(c,site,3,suffix+'-3-hall'))
                        intended(c,'build.practice');intended(c,'build.review');intended(c,'build.review');intended(c,'time.20s')
                        pp.append(phase(c,site,4,suffix+'-4-thriving',suffix=='generic'))
                        assert len({tuple(drawn(x,site)['position']) for x in pp})==1
                        assert all(x['scene']['camera']['local']==pp[0]['scene']['camera']['local'] for x in pp)
                        assert [len(drawn(x,site)['visibleLayers']) for x in pp]==sorted(len(drawn(x,site)['visibleLayers']) for x in pp)
                        phase_pairs.append({'siteId':site,'positions':[drawn(x,site)['position'] for x in pp],
                            'liveLayers':[drawn(x,site)['visibleLayers'] for x in pp],
                            'practiceVisible':drawn(pp[-1],site)['practiceVisible']})
                    rec['checks']['phases']=phase_pairs
                    # Real field keystrokes and click. Same seed twice then a different combination.
                    def change_seed(n):
                        actual_click(c,'#generic-seed');c.call('Input.dispatchKeyEvent',{'type':'keyDown','key':'Control','code':'ControlLeft','windowsVirtualKeyCode':17})
                        c.call('Input.dispatchKeyEvent',{'type':'keyDown','key':'a','code':'KeyA','modifiers':2,'windowsVirtualKeyCode':65})
                        c.call('Input.dispatchKeyEvent',{'type':'keyUp','key':'a','code':'KeyA','modifiers':2,'windowsVirtualKeyCode':65})
                        c.call('Input.dispatchKeyEvent',{'type':'keyUp','key':'Control','code':'ControlLeft','windowsVirtualKeyCode':17})
                        c.call('Input.insertText',{'text':str(n)})
                        a0=snap(c)['scene']['neighborhood']['genericGenerations']
                        actual_click(c,'#generate-generic');return wait(lambda:(d if (d:=snap(c))['scene']['neighborhood']['genericGenerations']>a0 and not d['scene']['camera']['moving'] else None),'actual generation',10)
                    def generated_receipt(d):
                        g=d['scene']['neighborhood']['generic'];return {'model':g,'asset':d['scene']['generated'][-1],'anchor':drawn(d,GEN)['position'],'metrics':d['view']['metrics']}
                    f1=generated_receipt(change_seed(102));f2=generated_receipt(change_seed(102));f3=generated_receipt(change_seed(811))
                    assert f1['asset']==f2['asset'] and f1['asset']['sha256']!=f3['asset']['sha256'] and f1['anchor']==f2['anchor']==f3['anchor'] and f1['model']['choices']!=f3['model']['choices']
                    assert f1['metrics']==f2['metrics']==f3['metrics']
                    rec['checks']['liveGeneration']=[f1,f2,f3];shot(c,'generic-after-real-regeneration')
                    tab(c,'goals');shot(c,'goal-and-three-metrics',True)
                    rec['checks']['storage']=inspect_before(stored(c),view(c)['metrics']['key'])
                elif a.group=='offline':
                    c.js('localStorage.setItem('+json.dumps(SKEY)+','+json.dumps(SENTINEL)+')')
                    camera(c,'matrix'); none=shot(c,'matrix-before-verification')
                    assert not observed(none,MATRIX)['full'] and not observed(none,MATRIX)['foundation']
                    before=intended(c,'three.offline'); b=before['view']['growth']['projects']
                    assert project(before,AI)['constructionStatus']=='authorized' and project(before,WEST)['constructionStatus']=='waiting'
                    assert project(before,MATRIX)['constructionStatus']=='pendingAudit'
                    pre=stored(c);k=before['view']['metrics']['key']
                    camera(c,'matrix'); pend=shot(c,'matrix-existing-hall-pending-audit',True)
                    assert observed(pend,MATRIX)['pendingAuditMarker'] and observed(pend,MATRIX)['full'] and not observed(pend,MATRIX)['verifiedFacility']
                    camera(c,'west'); west=shot(c,'west-collected-no-construction')
                    assert observed(west,WEST)['waitingStakes'] and not observed(west,WEST)['foundation'] and not observed(west,WEST)['full']
                    rec['checks']['visualEligibility']={'naturalMatrix':observed(none,MATRIX),'auditedMatrix':observed(pend,MATRIX),'waitingWest':observed(west,WEST)}
                    shot(c,'before-offline-three-jobs',True)
                    closed=time.monotonic();c.call('Page.navigate',{'url':'about:blank'})
                    wait(lambda:c.js('location.href')=='about:blank','tab left workbench',5)
                    time.sleep(16.3);therm()
                    c.call('Page.navigate',{'url':page});after=ready(c);post=stored(c)
                    assert time.monotonic()-closed>=15.5
                    assert project(after,AI)['constructionStatus']=='complete' and project(after,WEST)['constructionStatus']=='waiting' and project(after,MATRIX)['constructionStatus']=='pendingAudit'
                    complete=[p for p in after['view']['growth']['projects'] if p.get('completionMode')=='reopen']
                    assert len(complete)==1 and complete[0]['siteId']==AI
                    assert after['view']['metrics']['receiptCount']==before['view']['metrics']['receiptCount']
                    rec['checks']['offline']={'elapsedWallSecs':time.monotonic()-closed,'beforeCompleted':sum(p['status']=='completed' for p in b),
                      'afterCompleted':sum(p['status']=='completed' for p in after['view']['growth']['projects']),
                      'completion':complete[0],'recovery':after['view']['recovery'],'before':inspect_before(pre,k),'after':inspect_before(post,k),
                      'sourceStable':before['view']['metrics']['receiptCount']==after['view']['metrics']['receiptCount']}
                    tab(c,'playback');shot(c,'after-offline-accepted-only',True)
                    raw=stored(c)[k];actual_click(c,'[data-presentation-action="recovery-trace"]')
                    tab(c,'playback');actual_click(c,'[data-presentation-action="recovery-skip"]')
                    assert raw==stored(c)[k]
                    rec['checks']['offline']['skipAndTraceNoWrite']=True
                    intended(c,'build.shared.practice');intended(c,'time.20s')
                    mp=[p for p in snap(c)['view']['growth']['plots'] if p['knowledgeId']=='K-MATMUL']
                    assert len(mp)==2 and mp[0]['mastery']==mp[1]['mastery']==70
                    act=next(p for p in mp if p['domainId']=='D-ML');alt=next(p for p in mp if p['domainId']=='D-GENERIC')
                    assert act['practice']['facilities'] and not alt['practice']['facilities']
                    rec['checks']['sharedPractice']=[act,alt]
                    intended(c,'sleep.prepare');intended(c,'time.long')
                    sleeping=snap(c)
                    prior_store=stored(c)[k]
                    actual_click(c,'#weather-view')
                    key(c,'End',35);key(c,'Enter',13);settle(c)
                    switched=snap(c)
                    assert sleeping['scene']['environment']['weather']!=switched['scene']['environment']['weather'] and stored(c)[k]==prior_store
                    rec['checks']['weatherSeparate']={'before':sleeping['scene']['environment']['weather'],'after':switched['scene']['environment']['weather'],'persistedUnchanged':True}
                    assert all(krow(sleeping,k)['dormant'] for k in ('K-ATTN','K-MATMUL','K-TRANSFORMER'))
                    camera(c,'ai');shot(c,'attention-dormant',True)
                    batch=intended(c,'sleep.batch')
                    outcomes=[x['outcome'] for x in batch['view']['ceremony']['items']]
                    assert outcomes==['pass','pass','fail','uncovered'],outcomes
                    assert not krow(batch,'K-ATTN')['dormant'] and not krow(batch,'K-MATMUL')['dormant'] and krow(batch,'K-TRANSFORMER')['dormant']
                    assert krow(batch,'K-TRANSFORMER')['neighborResponse']
                    raw=stored(c)[k];tab(c,'playback');shot(c,'partial-ceremony-evidence',True)
                    actual_click(c,'[data-presentation-action="ceremony-play"]')
                    time.sleep(.65);tab(c,'playback');actual_click(c,'[data-presentation-action="ceremony-skip"]')
                    tab(c,'playback');actual_click(c,'[data-presentation-action="ceremony-replay"]')
                    time.sleep(.5);actual_click(c,'[data-presentation-action="ceremony-exit"]')
                    assert raw==stored(c)[k]
                    shot(c,'revived-attention',True)
                    c.call('Page.reload',{'ignoreCache':True});re=ready(c)
                    assert re['view']['metrics']['receiptCount']==batch['view']['metrics']['receiptCount']
                    rec['checks']['ceremony']={'outcomes':batch['view']['ceremony'],'skipReplayExitNoWrite':True,'repeatReloadNoReward':True}
                    rec['checks']['storage']=inspect_before(stored(c),k)
                elif a.group=='ledger':
                    c.js('localStorage.setItem('+json.dumps(SKEY)+','+json.dumps(SENTINEL)+')')
                    demo=intended(c,'economy.compare')['view']['comparison']
                    assert demo['sameInput'] and demo['sameOutput'] and len(set(x['elapsedMs'] for x in demo['rows']))==len(demo['rows'])
                    rec['checks']['sameEnergyComparison']=demo;tab(c,'core');shot(c,'rates-same-yield',True)
                    created=intended(c,'economy.prepare');wp=economy(created)
                    assert wp['stage']==0 and wp['ldp']==0 and wp['weekEstimatedDp']==12
                    intended(c,'economy.next-week');intended(c,'time.20s');settled=intended(c,'time.20s');orig=economy(settled)
                    assert orig['storedEnergy']==0,'wait for conversion to finish before comparing purchase balance'
                    assert orig['stage']==1 and orig['ldp']==12
                    b=economy(intended(c,'economy.style.buy'))['balance']
                    assert b==orig['balance']-8
                    a1=economy(intended(c,'economy.style.ai'));a2=economy(intended(c,'economy.style.generic'))
                    assert a1['balance']==a2['balance']==b and len(a2['decorations']['applications'])==2
                    ent=economy(intended(c,'economy.entity.buy'));assert ent['balance']==b-10
                    moves=[economy(intended(c,'economy.entity.move')),economy(intended(c,'economy.entity.move'))]
                    assert len({x['decorations']['entities'][0]['entityId'] for x in moves})==1
                    assert moves[0]['decorations']['entities'][0]['location']!=moves[1]['decorations']['entities'][0]['location']
                    dup=economy(intended(c,'economy.entity.duplicate',False))
                    assert dup['balance']==moves[1]['balance']==moves[0]['balance']==ent['balance'] and dup['decorations']==moves[1]['decorations']
                    camera(c,'ai');tab(c,'core');decor=shot(c,'placed-style-and-single-entity',True)
                    assert len(decor['scene']['decorations']['styles'])==2 and sum(x['visible'] for x in decor['scene']['decorations']['entities'])==1
                    rec['checks']['decoration']={'afterStyle':a2['decorations'],'afterMove':moves[1]['decorations'],'duplicateRejected':True,'oneCost':orig['balance']-ent['balance']}
                    correction=intended(c,'economy.correct');new=economy(correction)
                    assert new['stage']==0 and new['ldp']==8 and new['historicalStage']==1 and new['needsRecovery']
                    assert new['balance']==dup['balance'] and new['decorations']==dup['decorations']
                    assert project(correction,AI)['phase']==project(decor,AI)['phase']
                    rec['checks']['correction']={'priorStage':orig['stage'],'effectiveStage':new['stage'],'historicalStage':new['historicalStage'],
                      'balance':new['balance'],'visualBefore':project(decor,AI)['phase'],'visualAfter':project(correction,AI)['phase']}
                    tab(c,'core');shot(c,'corrected-core-keeps-history',True)
                    intended(c,'economy.recover');recovered=intended(c,'economy.next-week');n=economy(recovered)
                    assert n['stage']==1 and n['ldp']==12 and not n['needsRecovery']
                    rec['checks']['correction']['recoveredStage']=n['stage']
                    rec['checks']['storage']=inspect_before(stored(c),view(c)['metrics']['key'])
                elif a.group=='compat':
                    shot(c,'webgl2-city',True);intended(c,'build.ai');phase(c,AI,0,'webgl2-ai-natural')
                    intended(c,'build.collect');intended(c,'build.verify');phase(c,AI,2,'webgl2-ai-foundations')
                    camera(c,'harbor');shot(c,'webgl2-harbor')
                rec['completion']=snap(c);rec['frameIntervalsMs']=c.js('a9.frameSample()');clean_backend(rec['completion'],a.backend)
                if 'storage' in rec['checks']:assert all(rec['checks']['storage'][n] for n in ('onlyIsolatedKey','sentinelSame'))
            finally:
                rec['network']=report_net(c.events,base);rec['backgroundProxyDenials']=len(proxy.denied)
            assert not any(rec['network'][k] for k in ('external','errors','warnings','failures','writes')),rec['network']
        therm(force=True)
      rec['status']='accepted';dump(out/'capture.json',rec);say('accepted '+a.group)
    except Exception as e:
      rec['status']='rejected';rec['cause']=repr(e);dump(out/'capture.json',rec);raise
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);p.add_argument('--backend',choices=['webgpu','webgl2'],default='webgpu')
    p.add_argument('--group',choices=['smoke','buildings','offline','ledger','compat'],required=True)
    p.add_argument('--chrome',default=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
    run(p.parse_args())
