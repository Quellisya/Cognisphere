"""A10 real user-equivalent actions; the app exposes no tour or teleport API."""
import base64,io,json,math,time
from PIL import Image
from capture import W,H,sha,dump,state,expect,eclick,ray,press,drag,change_speed,click_xy,wait,settle

AI='P-ML-01|E17'
MATRIX='P-ML-01|matrix'
def browser_pose(c):return c.js('a10.describe().planet')
def setkeys(c,on,*codes):
    for cd in codes:press(c,cd,on,8 if cd!='ShiftLeft' and 'ShiftLeft' in codes and on else 0)
def hold(c,code,seconds,fast=False):
    if fast:press(c,'ShiftLeft',True,8)
    press(c,code,True,8 if fast else 0);time.sleep(seconds);press(c,code,False,8 if fast else 0)
    if fast:press(c,'ShiftLeft',False)
    settle(c)
def stable_hand(c,t=.30):time.sleep(t);settle(c)
def aim_angles(c,yaw,pitch):
    p=browser_pose(c)
    d=((yaw-p['headingDeg']+540)%360)-180;v=pitch-p['pitchDeg'];u=.0035
    for _ in range(3):
        if abs(d)<.3 and abs(v)<.3:break
        drag(c,max(-500,min(500,-math.radians(d)/u)),max(-620,min(620,-math.radians(v)/u)))
        p=browser_pose(c);d=((yaw-p['headingDeg']+540)%360)-180;v=pitch-p['pitchDeg']
    return p
def aim_site(c,k):
    target={AI:(225,12,-75),MATRIX:(165,12,-75)}[k]
    a=browser_pose(c)['coordinate'];d=[x-y for x,y in zip(target,a)]
    yaw=math.degrees(math.atan2(d[0],-d[2]));pitch=math.degrees(math.atan2(d[1],math.hypot(d[0],d[2])))
    return aim_angles(c,yaw,pitch)
def enter(c):
    ray(c,'G-AI');expect(c,'galaxy')
    d=state(c);assert d['nav']['current']['entityId']=='G-AI'
    drag(c,100,-128,x=1660,y=860);d2=state(c)
    assert math.dist(d['camera']['position'],d2['camera']['position'])>2 and abs(d['camera']['position'][1]-d2['camera']['position'][1])>2
    ray(c,'P-ML-01');d=expect(c,'surface')
    assert d['bridge']['planetId']=='P-ML-01' and d['bridge']['maxNdcError']<1e-7 and d['bridge']['terrainShared']
    return d

class Recording:
    def __init__(self,out):
        self.out=out;self.rows=[];self.ims=[];self.last=0;self.t=time.monotonic()
    def frame(self,c,interval=.25):
        now=time.monotonic()
        if now-self.last<interval:return
        self.last=now
        p=browser_pose(c)
        raw=base64.b64decode(c.call('Page.captureScreenshot',{
            'format':'jpeg','quality':72,'clip':{'x':0,'y':0,'width':W,'height':H,'scale':.5},
            'fromSurface':True,'captureBeyondViewport':False},timeout=8)['data'])
        im=Image.open(io.BytesIO(raw)).convert('RGB');im.load()
        assert im.size==(1280,800)
        self.ims.append(im);self.rows.append({'ms':int((now-self.t)*1000),'captureSha256':sha(raw),'coordinate':p['coordinate'],'headingDeg':p['headingDeg'],'phase':p['phase'],'manualFrame':p['manualFrame']})
    def finish(self):
        if len(self.ims)<10:raise RuntimeError('no real manual recording')
        ms=[x['ms'] for x in self.rows];ds=[max(1,t-s) for s,t in zip(ms,ms[1:])]+[250]
        fn=self.out/'manual-flight.webp';self.ims[0].save(fn,save_all=True,append_images=self.ims[1:],duration=ds,loop=0,quality=78,method=3)
        return dict(file=fn.name,encodedSha256=sha(fn.read_bytes()),sourceFrames=len(ms),durationMs=sum(ds),duration=ds,shots=self.rows,silent=True,recordedViewport=[W,H])

def descent(c,side,thermal,shot,data,out):
    d=enter(c);shot(c,'orbit-live')
    initial=d['world']['identity']
    rec=Recording(out)
    change_speed(c,3)
    assert abs(browser_pose(c)['speedMultiplier']-2.2)<.001,browser_pose(c)['speedMultiplier']
    rec.frame(c,0)
    t0=time.monotonic();setkeys(c,True,'ShiftLeft','KeyQ')
    cloud=False
    while True:
        thermal();p=browser_pose(c);a=p['coordinate'][1]
        if a<=172:break
        if not cloud and 500<a<925:
            # Take a real native-resolution picture without changing the camera.
            shot(c,'actual-cloud')
            cloud=True
        else:rec.frame(c)
        if time.monotonic()-t0>25:raise TimeoutError('manual keyboard descent did not reach 172 m '+repr(p))
        time.sleep(.035)
    setkeys(c,False,'KeyQ','ShiftLeft')
    stable_hand(c,.16)
    if not cloud:print('No full screenshot in cloud band; trace still records every rendered flight frame.',flush=True)
    change_speed(c,0)
    p=browser_pose(c);assert abs(p['speedMultiplier']-.72)<.001
    aim_angles(c,22 if side=='east' else 338,-10)
    c0=browser_pose(c)['coordinate'];setkeys(c,True,'KeyQ');setkeys(c,True,'KeyD' if side=='east' else 'KeyA')
    stop=time.monotonic()+4.2
    while browser_pose(c)['coordinate'][1]>89:
        thermal();rec.frame(c)
        if time.monotonic()>stop:break
        time.sleep(.06)
    setkeys(c,False,'KeyD' if side=='east' else 'KeyA','KeyQ')
    t=time.monotonic()+1.95;setkeys(c,True,'KeyW')
    while time.monotonic()<t:thermal();rec.frame(c);time.sleep(.05)
    setkeys(c,False,'KeyW');stable_hand(c,.36)
    p=browser_pose(c);assert p['coordinate'][1]<100,(p['coordinate'],p['blockedBy'])
    final=shot(c,'manual-'+side+'-coastline')
    assert final['world']['identity']==initial
    data['checks']['descent']={'side':side,'flightEntry':final['nav']['entryId'],'traceCount':len(c.js('a10.readTrace()')),
       'originalPlanet':initial,'start':d['planet']['coordinate'],'finish':p['coordinate'],'lateralAfterCloud':math.dist(c0,p['coordinate'])}
    data['motion']=rec.finish();return final

def control(c,title):
    eclick(c,'[data-a10-action='+title+']')
def retry_ray(c,k,layer,expected):
    for st in ('anchor','center','origin'):
        for d in ((0,0),(0,-8),(-8,0),(8,0),(-15,-12),(15,12),(0,12)):
            try:ray(c,k,st,d)
            except (KeyError,TypeError):continue
            q=state(c)
            if q['nav']['current']['layer']==layer and (expected is None or q['nav']['current']['entityId']==expected):
                return expect(c,layer)
    p=state(c); raise AssertionError(f'real pointer hit missed {k} at {p["planet"]["coordinate"]}, projected {c.js("a10.projectTargets()").get(k)}')
def explore(c,site,thermal,shot,data):
    aim_site(c,site)
    target={AI:(225,-75),MATRIX:(165,-75)}[site]
    now=browser_pose(c)['coordinate'];dist=math.hypot(now[0]-target[0],now[2]-target[1])
    if dist>185:
        hold(c,'KeyW',min(6.8,(dist-150)/34));stable_hand(c);aim_site(c,site)
    eclick(c,'#pause'); assert browser_pose(c)['paused']
    initial=shot(c,'site-approach',False)
    d=retry_ray(c,site,'building',site)
    assert d['sourceHits'] if 'sourceHits' in d else d['hits']
    d=shot(c,'first-real-building-focus');b=d['camera'];refs=c.js('a10.fingerprints()')
    assert d['display']=='surface' and d['room'] is None and d['nav']['current']['entityId']==site
    assert any(x['id']==site and x['verified'] and x['trusted'] and x['faceIndex'] is not None for x in d['hits'])
    eclick(c,'[data-a10-section=views]>summary')
    eclick(c,'[data-a10-action=projection][data-projection-id=network]')
    proj=state(c)['projection'];assert proj=='network'
    control(c,'enter-knowledge');k=expect(c,'knowledge')
    assert k['display']=='knowledge' and k['room']['knowledgeId'] in ('K-ATTN','K-MATMUL')
    shot(c,'independent-knowledge-space',False)
    nodes=c.js('Object.keys(a10.projectTargets())');picked=False
    for id in nodes:
        ray(c,id,'center')
        if state(c)['holo']:picked=True;break
    assert picked
    shot(c,'hologram-picked')
    control(c,'reading');r=expect(c,'reading');assert r['noteId']
    shot(c,'focused-reading')
    control(c,'edit-note');editor='#a10-personal-editor'
    eclick(c,editor);c.call('Input.insertText',{'text':'[A10 isolated draft] '});settle(c)
    d=state(c);assert d['draft'] and d['draft']['length']>6
    control(c,'save-note');settle(c)
    assert any(row['type']=='synthetic-note-saved' and row['changed'] for row in c.js('a10.events()'))
    control(c,'back');expect(c,'knowledge')
    control(c,'back');restored=expect(c,'building');assert restored['camera']==b and restored['selected']==site and restored['projection']==proj and c.js('a10.fingerprints()')==refs
    data['checks']['restoration']={'buildingBefore':b,'buildingRestored':restored['camera'],'enteredRoom':k['room']['knowledgeId'],'noteId':r['noteId'],'topologySame':True}
    shot(c,'restored-original-building')
    eclick(c,'#back');q=expect(c,'surface')
    assert math.dist(initial['planet']['coordinate'],q['planet']['coordinate'])<1e-7
    data['checks']['surfaceRestore']={'before':initial['planet']['coordinate'],'after':q['planet']['coordinate']}
    eclick(c,'#pause'); assert not browser_pose(c)['paused']
    return q

def full(c,group,thermal,shot,data,out):
    if group in ('east','west'):
        if group=='east':alternate_galaxy(c,shot,data)
        descent(c,group,thermal,shot,data,out)
        explore(c,AI if group=='east' else MATRIX,thermal,shot,data)
        if group=='east':route_layers(c,thermal,shot,data)
    elif group=='compat':
        shot(c,'compatibility-chart');enter(c);shot(c,'compatibility-actual-orbit')
        return
    else:raise ValueError('invalid run group '+group)

def route_layers(c,thermal,shot,data):
    d0=state(c);assert d0['nav']['current']['layer']=='surface'
    # Move the real pilot back and up to widen the field of view. Every manoeuvre
    # is a human-operable key/mouse event, never an inspection camera preset.
    change_speed(c,3);press(c,'KeyE',True)
    wait(lambda:browser_pose(c)['coordinate'][1]>=222,'manual ascent to route overview',7)
    press(c,'KeyE',False);stable_hand(c,.25)
    aim_angles(c,180,-4);hold(c,'KeyW',3.2);stable_hand(c,.35)
    a=browser_pose(c)['coordinate'];aim_angles(c,math.degrees(math.atan2(-35-a[0],a[2]+68)),
       math.degrees(math.atan2(17-a[1],math.hypot(-35-a[0],a[2]+68))))
    eclick(c,'#pause'); assert browser_pose(c)['paused']
    b=shot(c,'before-study-focus');f0=c.js('a10.fingerprints()')
    eclick(c,'[data-a10-focus=enter]');expect(c,'focus')
    eclick(c,'#preview-jump');eclick(c,'#gray-view')
    f=shot(c,'gray-three-distinct-layers')
    kinds={x['kind']:x['style'] for x in f['relation']['visible']}
    assert all(x in kinds for x in ('formal','jump','study')),kinds
    assert f['relation']['gray'] and any(x['kind']=='study' for x in f['relation']['labelProof'])
    eclick(c,'input[data-a10-line-layer=formal]')
    n=shot(c,'formal-only-hidden');assert not n['relation']['layerVisibility']['formal'] and n['relation']['layerVisibility']['study']
    assert not any(x['kind']=='formal' for x in n['relation']['visible'])
    eclick(c,'input[data-a10-line-layer=formal]');eclick(c,'#gray-view')
    eclick(c,'[data-a10-focus=exit]')
    r=expect(c,'surface');assert b['camera']==r['camera'] and r['layers']==b['layers']
    assert r['selected']==b['selected'] and f0==c.js('a10.fingerprints()')
    assert f['world']['identity']['plotAnchors']==b['world']['identity']['plotAnchors']==r['world']['identity']['plotAnchors']
    shot(c,'study-exit-original-view')
    data['checks']['layerToggles']={'before':b['camera'],'after':r['camera'],'fingerprints':f0,'shapes':kinds,
       'visibleLabels':f['relation']['labelProof'],'gray':f['relation']['gray'],'formalDisabledOnly':True,'originalAnchors':True}
    # Actual manual back to orbit, then re-enter previous galaxy and chart entries.
    # End with the real resume button, which returns keyboard focus to the canvas.
    change_speed(c,3);eclick(c,'#pause');assert not browser_pose(c)['paused']
    press(c,'ShiftLeft',True,8);press(c,'KeyE',True,8)
    t=time.monotonic()+35
    while browser_pose(c)['coordinate'][1]<24400:
        thermal()
        if time.monotonic()>t:
            press(c,'KeyE',False);press(c,'ShiftLeft',False);raise TimeoutError('real ascent did not reach orbit')
        time.sleep(.08)
    press(c,'KeyE',False,8);press(c,'ShiftLeft',False);stable_hand(c,.2);shot(c,'actual-manual-return-to-orbit')
    eclick(c,'#back');g=expect(c,'galaxy');shot(c,'returned-to-original-galaxy')
    eclick(c,'#back');u=expect(c,'universe');shot(c,'returned-to-original-universe')
    data['checks']['manualAscentAndReturn']={'galaxy':g['camera'],'chart':u['camera'],'depth':u['nav']['historyDepth'],'formalUnchanged':f0==c.js('a10.fingerprints()')}

def alternate_galaxy(c,shot,data):
    b=expect(c,'universe')
    f0=c.js('a10.fingerprints()')
    eclick(c,'#preview-jump');s=shot(c,'temporary-route-before-free-jump')
    assert s['relation']['jump'] is not None and any(e['kind']=='jump' for e in s['relation']['visible'])
    ray(c,'G-SYSTEMS');d=expect(c,'galaxy')
    assert d['nav']['current']['entityId']=='G-SYSTEMS' and d['relation']['jump'] is None
    shot(c,'independent-systems-galaxy')
    eclick(c,'#back');r=expect(c,'universe')
    assert r['camera']==b['camera'] and c.js('a10.fingerprints()')==f0
    data['checks']['temporaryFreeJump']={'to':'G-SYSTEMS','realVisit':True,'removedOnArrival':True,'priorCameraRestored':True,'oldGraph':f0}
    eclick(c,'input[data-a10-line-layer=free]')
