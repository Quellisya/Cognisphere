"""R06 actual hydrology: keyboard navigation only; no simulator pose writes.

The chapter station descriptors are read-only product measurements. Actual
visible water/ground telemetry and screenshots must accompany each station;
planning coordinates alone do not constitute a pass.
"""
from __future__ import annotations
import argparse,json,math,tempfile,time
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import expect,sync_playwright
from b1_browser import ROOT,button,wb,scene
from b2_browser import TRACE,FLIGHT,FLIGHT_CANVAS,ready,pose,keys,wait_pose,dot,cross
from b3_browser import actual_orbit,leave_flight,surface,compare_eye
from c1_browser import proof_no_gpu
from c3_browser import structural_tables,delta
from d1_feedback_fixture import real_workspace
from d1_browser_guard import guard
from d1_browser_snapshot import freeze,same_candidate
from d1_browser_feedback import dist_fingerprint
from d1_browser_worlds import aim_pitch,FAMILIES,place_fixture
from g2_browser import Evidence

R=36000.
# Initial coordinates from production watershed definition; seed can shift
# each by ±12 m. Final measurements must be taken from the actual renderer.
STATIONS={
 'temperate-coast':[('spring',-600,-880),('upper-river',290,-450),('confluence',415,-280),('middle-river',470,80),('estuary',460,860)],
 'rocky-highland':[('spring',-520,-880),('upper-river',350,-470),('confluence',445,-260),('middle-river',455,30),('lake',420,620),('outflow',1040,1100)],
 'wetland-archipelago':[('lagoon-source',435,-650),('upper-channel',435,-360),('middle-channel',430,-130),('tidal-channel',460,460),('estuary',530,1050)]
}

def chart(normal):
    horizontal=math.hypot(normal[0],normal[2])
    if horizontal<1e-12:return (0.,0.)
    distance=math.atan2(horizontal,normal[1])*R
    return (distance*normal[0]/horizontal,distance*normal[2]/horizontal)

def world_normal(east,south):
    d=math.hypot(east,south)
    if d<1e-12:return [0.,1.,0.]
    return [math.sin(d/R)*east/d,math.cos(d/R),math.sin(d/R)*south/d]

def turn_to_station(page,target,tolerance=.10):
    targetn=world_normal(*target)
    for _ in range(24):
        p=pose(page);n,h=p['normal'],p['heading']
        tangent=[v-dot(targetn,n)*ni for v,ni in zip(targetn,n)]
        if math.sqrt(dot(tangent,tangent))<1e-8:return p
        angle=math.atan2(dot(n,cross(h,tangent)),dot(h,tangent))
        if abs(angle)<tolerance:return p
        with keys(page,'ArrowLeft' if angle>0 else 'ArrowRight'):
            page.wait_for_timeout(min(400,max(70,int(abs(angle)/1.35*1000))))
        page.wait_for_timeout(80)
    raise AssertionError(('actual heading failed to converge',target,pose(page)))

def navigate_to_station(page,target,deadline=55,tolerance=12):
    canvas=page.locator(FLIGHT_CANVAS);canvas.focus()
    elapsed=time.monotonic()
    points=[]
    while True:
        p=pose(page);here=chart(p['normal']);dist=math.dist(here,target)
        points.append({'chart':here,'distance':dist,'frame':p['frame']})
        if dist<=tolerance:return p,points
        assert time.monotonic()-elapsed<deadline,('could not reach river coordinate with actual keys',target,here,dist)
        # At low clearance, adjust using an actual vertical key; horizontal
        # speed is naturally altitude-dependent, no camera setter is used.
        # Aim only after lift settles, then make bounded forward motion.
        if p['clearance']<135:
            with keys(page,'e'):
                wait_pose(page,lambda a:a and a['clearance']>=190,10,name='lift to safe river travel altitude')
        turn_to_station(page,target)
        curr=pose(page);speed=min(12000,8+.42*max(0,curr['clearance']-4))
        with keys(page,'w'):
            page.wait_for_timeout(max(25,min(330,int(.83*dist/speed*1000))))
        page.wait_for_timeout(70)

def actual_hydro(row):
    # Final trace should expose real terrain.sampler result, not test metadata.
    h=row.get('hydrology') or row
    required=('water','bed','waterDepth','waterSurface','groundHeight','hydrologyId')
    if not all(k in h for k in required):
        raise AssertionError(('actual hydrology telemetry unavailable',required,[k for k in h.keys()]))
    return {k:h[k] for k in required}

def observe_station(page,e,label,target,previous):
    settled=pose(page)
    assert math.dist(chart(settled['normal']),target)<=12
    canvas=page.locator(FLIGHT_CANVAS);canvas.focus()
    # Approach water at normal flying altitude and then actual Q descent.
    aim_pitch(page,-.75)
    e.shot(page,label+'-approach')
    with keys(page,'q'):
        low=wait_pose(page,lambda v:v and v['clearance']<=18,15,name='actual riverbank descent')
    low=pose(page);water=actual_hydro(low)
    assert low['meshClearance']>=3.97
    assert low['waterTerrainDraws']>0 and low['submergedBedDraws']>0
    assert water['water'] and water['waterDepth']>0 and water['hydrologyId']
    assert abs((water['waterSurface']-water['bed'])-water['waterDepth'])<1e-4
    assert water['groundHeight']>=water['waterSurface']-1e-4,('collision top below water',water)
    assert low['altitude']>=water['waterSurface']+3.97,('camera entered actual water surface',low,water)
    aim_pitch(page,-.32)
    e.shot(page,label+'-water-level')
    if previous:
        assert water['waterSurface']<=previous['waterSurface']+6,('unexpected upstream jump along main river',previous,water)
    return water,low

def options(page):
    scene=page.locator(FLIGHT);d=scene.locator('details[data-v2r-hydrology]')
    if d.get_attribute('open') is None:d.locator(':scope > summary').click()
    select=d.get_by_label('自然景观位置')
    page.wait_for_timeout(1200)
    entries=select.locator('option[data-hydrology-station]').evaluate_all('''els=>els.map(e=>({id:e.value,...e.dataset}))''')
    assert len(entries)>=3,entries
    stations=sorted([x for x in entries if x['id']!='waterfront'],key=lambda x:int(x['stationIndex']))
    assert len(stations)==3 and len({x['id'] for x in stations})==3
    bridge=next((x for x in entries if x['id']=='waterfront'),None)
    return d,select,stations,bridge

def scenic_locate(page,selector,control,station):
    prior=pose(page);selector.select_option(station['id']);control.click()
    after=wait_pose(page,lambda v:v and v['frame']>prior['frame'] and math.dist(v['position'],prior['position'])>1,15,name='actual scenic locator')
    assert after['worldGenerationId']==prior['worldGenerationId']
    return prior,after

def bridge_run(page,e,controls,select,bridge):
    earlier,located=scenic_locate(page,select,controls.locator('[data-flight-scenery-locate=true]'),bridge)
    observed=wait_pose(page,lambda v:v and v['waterfrontDraws']>0 and v.get('drawnWaterfronts'),18,name='actual waterfront rendered')
    span=float(bridge['bridgeSpan']);receipt=next(x for x in observed['drawnWaterfronts'] if abs(x['span']-span)<1e-5)
    assert receipt['span']>10 and receipt['deck']>receipt['surface']
    assert receipt['waterPoints']>0 and receipt['routePointCount']>1
    e.shot(page,'waterfront-full-actual')
    west=json.loads(bridge['bridgeWest']);east=json.loads(bridge['bridgeEast'])
    assert len(west)==2 and len(east)==2
    mid=((west[0]+east[0])/2,(west[1]+east[1])/2)
    physical=[]
    for label,point in [('west',west),('middle',mid),('east',east)]:
        # Actual bridge width is narrow; approach vertical plan points with
        # real keys and measure wet/dry ground under the camera, not fake masks.
        reached,_=navigate_to_station(page,point,deadline=35,tolerance=4)
        physical.append({'label':label,'chart':chart(reached['normal']),'sample':actual_hydro(reached)})
        if label=='middle':
            aim_pitch(page,-.75);e.shot(page,'waterfront-bridge-midwater')
    assert not physical[0]['sample']['water'] and physical[1]['sample']['water'] and not physical[2]['sample']['water'],physical
    return {'receipt':receipt,'physical':physical}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);ap.add_argument('--index-sha256',required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/'docs/v2r/evidence/D1').resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='d1qh-',dir=Path.home()/'AppData/Local/Temp') as temp:
        root=Path(temp);e=Evidence(out,root,'d1-hydrology-fixture-'+uuid4().hex)
        report={'status':'failed','boundary':'Actual hydrology browser evidence, real water and route travel; no personal or paid model data. Does not imply final creator signature.','indexSHA256':a.index_sha256,'cases':{}}
        frozen=freeze();(out/'candidate-inputs.json').write_text(json.dumps(frozen,ensure_ascii=False,indent=1),'utf8')
        try:
            with guard(out/'thermal.jsonl'),real_workspace(root) as (url,run,path,client,seed,conversation,prompts),sync_playwright() as pw:
                bodies=client.get('/api/session').json()['bodies'];browser=pw.chromium.launch(channel='chrome',args=['--disable-background-networking','--disable-sync','--no-first-run'])
                try:
                    for family in FAMILIES:
                        e.segment(family);planet=next(b for b in bodies if (b.get('environmentRecipe') or {}).get('visualType')==family)
                        galaxy=next(b for b in bodies if b['id']==planet['parent'])
                        plot=place_fixture(client,path,planet)
                        ctx,p=e.page(browser,url);ctx.add_init_script(TRACE);console=[]
                        p.on('console',lambda m:console.append(m.text) if m.type=='error' else None)
                        try:
                            p.goto(url,wait_until='domcontentloaded');proof_no_gpu(p);wb(p).locator('#v2rw-tab-knowledge').click()
                            initialPlots=surface(p,url,path,planet)['plots'];before=structural_tables(path)
                            orbit=actual_orbit(p,e,galaxy,planet);button(scene(p),'自由飞行').click();initial=ready(p,planet['id'])
                            canvas=p.locator(FLIGHT_CANVAS);canvas.focus()
                            with keys(p,'q'):
                                wait_pose(p,lambda v:v and v['clearance']<300,60,name='manual arrival below cloud')
                            controls,select,actualStations,bridge=options(p)
                            # Verify real locator entry and exact history return once.
                            beforeLocate,located=scenic_locate(p,select,controls.locator('[data-flight-scenery-locate=true]'),actualStations[0])
                            e.shot(p,'actual-source-locator')
                            button(p.locator(FLIGHT),'返回上一位置').click()
                            returned=wait_pose(p,lambda v:v and v['frame']>located['frame'] and math.dist(v['position'],beforeLocate['position'])<1e-4,12,name='scenery locator exact previous position')
                            restoreError=compare_eye(beforeLocate,returned,1e-4)
                            previous=None;stations={}
                            for station in actualStations:
                                label=station['id'];dest=(float(station['chartX']),float(station['chartZ']))
                                arrived,route=navigate_to_station(p,dest)
                                hydro,low=observe_station(p,e,label,dest,previous)
                                assert abs(hydro['waterSurface']-float(station['waterSurface']))<8
                                stations[label]={'actualChart':chart(low['normal']),'target':dest,'route':route,'water':hydro,'pose':low,'actualStation':station}
                                previous=hydro
                            if bridge is None:
                                controls,select,_,bridge=options(p)
                            bridgeResult=bridge_run(p,e,controls,select,bridge) if bridge else {'blocked':'actual waterfront plan/option unavailable for this seed'}
                            canvas.focus()
                            with keys(p,'e'):
                                wait_pose(p,lambda v:v and v['altitude']>=44000,65,name='actual return ascent')
                            trace=p.evaluate('window.__b2QA')
                            (e.output/'raw-hydrology-flight.json').write_text(json.dumps(trace,ensure_ascii=False),'utf8')
                            assert len({f['worldGenerationId'] for f in trace['frames']})==1
                            assert any(i.get('trusted') and i.get('code')=='KeyW' for i in trace['input'])
                            leave_flight(p,planet,orbit)
                            end=structural_tables(path);changes=delta(before,end);samePlots=surface(p,url,path,planet)['plots']==initialPlots
                            report['cases'][family]={'stations':stations,'bridge':bridgeResult,'sceneryReturnError':restoreError,'sameFormalData':samePlots and end==before,'changes':changes,'sameWorld':len({f['worldGenerationId'] for f in trace['frames']})==1,'console':console}
                            assert samePlots and end==before,('business-state drift',changes,samePlots)
                            assert not console,console
                        except Exception:
                            e.shot(p,'failed-hydrology-visual')
                            if p.locator(FLIGHT_CANVAS).count():(e.output/'failed-hydrology-flight.json').write_text(json.dumps(p.evaluate('window.__b2QA'),ensure_ascii=False),'utf8')
                            raise
                        finally:ctx.close()
                finally:browser.close()
            assert not e.errors and not e.external
            same_candidate(frozen,freeze());report['sameProductionHashes']=True;assert all(not x['bridge'].get('blocked') for x in report['cases'].values()),'actual bridge option unavailable';report['status']='passed'
        except BaseException as exc:report['failure']=e.clean(str(exc));raise
        finally:e.save(report);(out/'g2-browser-result.json').rename(out/'d1-hydrology-result.json')
if __name__=='__main__':main()

