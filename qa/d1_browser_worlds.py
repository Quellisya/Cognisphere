"""Actual D1 planetary flight evidence; source recipes alone never satisfy the case."""
from __future__ import annotations
import argparse,hashlib,json,statistics,tempfile,math
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import expect,sync_playwright
from b1_browser import ROOT,wb,button,state,scene
from b2_browser import TRACE,FLIGHT,FLIGHT_CANVAS,ready,pose,keys,wait_pose
from b3_browser import actual_orbit,surface,locate_plot,actual_mesh_pick,focus_read,leave_flight,compare_eye
from c1_browser import proof_no_gpu
from d1_feedback_fixture import real_workspace
from d1_browser_guard import guard
from d1_browser_lifecycle import unlock
from d1_browser_snapshot import freeze,same_candidate
from d1_browser_feedback import dist_fingerprint
from g2_browser import Evidence
from c3_browser import structural_tables

FAMILIES=('temperate-coast','rocky-highland','wetland-archipelago')
def aim_pitch(page,target):
    for _ in range(8):
        before=pose(page)['pitch']
        if abs(before-target)<.09:return pose(page)
        button_key='ArrowUp' if before<target else 'ArrowDown'
        with keys(page,button_key):
            page.wait_for_timeout(max(60,min(180,int(abs(target-before)*170))))
        page.wait_for_timeout(90)
    return pose(page)

def run_world(browser,e,url,path,client,planet,galaxy,known,family,visual_review=False):
    ctx,p=e.page(browser,url);ctx.add_init_script(TRACE);console=[]
    p.on('console',lambda m:console.append(m.text) if m.type=='error' or 'shader error' in m.text.lower() else None)
    try:
        p.goto(url,wait_until='domcontentloaded');proof_no_gpu(p)
        if family=='rocky-highland':
            prior=known;known=unlock(p,url,path,planet,known);known['_d1Created']=prior['_d1Created']
            assert known['stage']==1 and known['id']==prior['id']
        wb(p).locator('#v2rw-tab-knowledge').click()
        orbit=actual_orbit(p,e,galaxy,planet);e.shot(p,family+'-orbit')
        button(scene(p),'自由飞行').click();initial=ready(p,planet['id']);assert initial['altitude']>44000
        flight=p.locator(FLIGHT);expect(flight).to_have_attribute('data-flight-environment-family',family)
        canvas=p.locator(FLIGHT_CANVAS)
        renderer=canvas.evaluate('''el=>{const gl=el.getContext('webgl2');if(!gl)return null;const ext=gl.getExtension('WEBGL_debug_renderer_info');return ext?{renderer:gl.getParameter(ext.UNMASKED_RENDERER_WEBGL),vendor:gl.getParameter(ext.UNMASKED_VENDOR_WEBGL)}:{renderer:gl.getParameter(gl.RENDERER),vendor:gl.getParameter(gl.VENDOR)}}''')
        assert renderer and not any(s in renderer['renderer'].lower() for s in ('swiftshader','llvmpipe','software')),'Software renderer: not hardware acceptance'
        canvas.focus()
        with keys(p,'q'):
            above=wait_pose(p,lambda v:v and v['altitude']<v['cloudAltitudeBand'][1]+4000,60,name='cloud deck far')
        e.shot(p,family+'-cloud-deck-above')
        with keys(p,'q'):
            nearCloud=wait_pose(p,lambda v:v and v['altitude']<v['cloudAltitudeBand'][1]+350,45,name='cloud deck near')
        e.shot(p,family+'-cloud-deck-near')
        visual={}
        if visual_review:
            cloudSide=aim_pitch(p,-.22)
            assert abs(cloudSide['pitch']+.22)<.18,'trusted pitch control did not reach natural cloud-side view'
            e.shot(p,family+'-cloud-side-profile')
            sideBefore=pose(p)
            with keys(p,'d'):
                sideAfter=wait_pose(p,lambda v:v and math.dist(v['position'],sideBefore['position'])>80,8,name='trusted cloud lateral travel')
            e.shot(p,family+'-cloud-side-translated')
            with keys(p,'a'):
                wait_pose(p,lambda v:v and math.dist(v['position'],sideAfter['position'])>=80,8,name='return across cloud side')
            visual.update(cloudSide=cloudSide,cloudSideTranslated=sideAfter)
            aim_pitch(p,nearCloud['pitch'])
        with keys(p,'q'):
            cloud=wait_pose(p,lambda v:v and (v['insideCloud'] or v['altitude']<max(380,v['cloudAltitudeBand'][0]-60)),60,name='actual cloud intersection')
        assert cloud['insideCloud'] and cloud['cloudDensity']>0 and cloud['cloudInsideCount']>0,('no actual cloud intersection before lower edge',cloud)
        e.shot(p,family+'-inside-cloud')
        with keys(p,'q'):
            floor=wait_pose(p,lambda v:v and v['clearance']<32,55,name='continuous descent')
        assert floor['terrainDraws']>0 and floor['meshClearance']>=3.97
        e.shot(p,family+'-surface')
        city=flight.get_by_role('combobox',name='城市',exact=True)
        # City locator is the actual product entry, not metadata or JavaScript camera injection.
        city.select_option(index=1);button(flight,'定位城市').click()
        cityPose=wait_pose(p,lambda v:v and v['clearance']>60 and v.get('townDraws',0)>0,15,name='city overview real camera')
        e.shot(p,family+'-city-overview')
        if visual_review:
            canvas.focus()
            with keys(p,'e'):
                highCity=wait_pose(p,lambda v:v and v['clearance']>=max(350,cityPose['clearance']+100),15,name='full town from higher true camera')
            aim_pitch(p,-1.15)
            e.shot(p,family+'-city-wide-aerial')
            # The original product city locator returns to its normal camera.
            button(flight,'定位城市').click()
            wait_pose(p,lambda v:v and abs(v['clearance']-cityPose['clearance'])<.5,12,name='restore city framing')
            canvas.focus()
            with keys(p,'q'):
                lowerCity=wait_pose(p,lambda v:v and v['clearance']<65,12,name='near town facade flight')
            aim_pitch(p,-.35)
            e.shot(p,family+'-city-near-profile')
            visual.update(cityWide=highCity,cityNear=lowerCity,cityActualClearance=cityPose['clearance'],cityCloudDensity=cityPose['cloudDensity'],cityTechnicalVisibilityBlockers=[name for good,name in [(cityPose['cloudDensity']<.15,'actual camera obstructed by cloud'),(cityPose['clearance']<700,'town locator too high for legible city')] if not good])
        focused=locate_plot(p,known)
        town=wait_pose(p,lambda v:v and v.get('townDraws',0)>0 and v.get('drawnTownComponents') and v.get('drawnSettlements'),15,name='actual settlement draw, not a plan')
        e.shot(p,family+'-connected-settlement')
        actual_mesh_pick(p,e,known,family,known['status']=='unlocked')
        focus_read(p,e,known,'D1 场地观察' if known.get('_d1Created') else '局部性')
        # Return through the camera/reader stack before changing family.
        e.shot(p,family+'-plot-details')
        trace=p.evaluate('window.__b2QA');samples=trace['frames']
        assert len(samples)>20 and len({v['worldGenerationId'] for v in samples})==1 and all(v['planetId']==planet['id'] for v in samples)
        assert any(i.get('trusted') and i.get('code')=='KeyQ' for i in trace['input'])
        if pose(p)['paused']:button(flight,'继续飞行').click()
        canvas.focus()
        before=pose(p)
        with keys(p,'w'):
            frame_times=p.evaluate("""()=>new Promise(resolve=>{let last=0,a=[];function tick(t){if(last)a.push(t-last);last=t;if(a.length>=90)resolve(a);else requestAnimationFrame(tick)}requestAnimationFrame(tick)})""")
        after=pose(p);assert after['frame']>before['frame'] and after['position']!=before['position'],'RAF sampling must include actual camera movement'
        canvas.focus()
        with keys(p,'e'):
            high=wait_pose(p,lambda v:v and v['altitude']>44000,65,name='manual ascent to orbit')
        leave_flight(p,planet,orbit)
        (e.output/'raw-flight.json').write_text(json.dumps(trace,ensure_ascii=False),'utf8')
        assert not any('shader' in m.lower() or 'webgl' in m.lower() for m in console),console
        return dict(family=family,renderer=renderer,planet=planet['id'],plot=known['id'],knowledge=known['knowledgeId'],note=known['noteId'],world=initial['worldGenerationId'],recipe=planet['environmentRecipe'],terrain=town.get('terrainFamily'),visualReview=visual,townComponents=town['drawnTownComponents'],settlements=town['drawnSettlements'],townDraws=town['townDraws'],cityPose=cityPose,actualCloudDensity=cloud['cloudDensity'],meshClearance=floor['meshClearance'],finalAltitude=high['altitude'],rafMs={'sample':frame_times,'frameCounterGain':after['frame']-before['frame'],'input':'W real camera translation','p50':statistics.median(frame_times),'p95':sorted(frame_times)[int(len(frame_times)*.95)]},console=console)
    except Exception:
        e.shot(p,family+'-failure')
        if p.locator(FLIGHT_CANVAS).count():
            (e.output/'failed-flight.json').write_text(json.dumps(p.evaluate('window.__b2QA'),ensure_ascii=False),'utf8')
        raise
    finally:ctx.close()

def empty_public_city(browser,e,url,path,planet,galaxy):
    ctx,p=e.page(browser,url);ctx.add_init_script(TRACE)
    try:
        p.goto(url,wait_until='domcontentloaded');proof_no_gpu(p);wb(p).locator('#v2rw-tab-knowledge').click()
        assert not surface(p,url,path,planet)['plots']
        before=structural_tables(path)
        orbit=actual_orbit(p,e,galaxy,planet)
        button(scene(p),'自由飞行').click();initial=ready(p,planet['id'])
        flight=p.locator(FLIGHT)
        ctl=flight.locator('[data-flight-public-overview=true]');expect(ctl).to_have_accessible_name('查看公共城镇')
        expect(ctl).to_be_enabled()
        ctl.click()
        city=wait_pose(p,lambda v:v and v['frame']>initial['frame'] and v.get('townDraws',0)>0 and v['clearance']<2000,20,name='empty typed world public town')
        assert not city.get('selectedPlotId') and not city.get('renderedPlotIds')
        e.shot(p,'empty-public-town-overview')
        flight.get_by_role('button',name='返回上一位置',exact=True).click()
        restored=wait_pose(p,lambda v:v and v['frame']>city['frame'] and v['altitude']>44000,15,name='return to exact arrival camera')
        error=compare_eye(initial,restored,1e-5)
        leave_flight(p,planet,orbit)
        assert not surface(p,url,path,planet)['plots'] and structural_tables(path)==before
        e.shot(p,'empty-typed-no-knowledge-after-return')
        trace=p.evaluate('window.__b2QA')
        (e.output/'raw-flight.json').write_text(json.dumps(trace,ensure_ascii=False),'utf8')
        return {'planet':planet['id'],'world':initial['worldGenerationId'],'recipe':planet['environmentRecipe'],'cityPose':city,'samePoseError':error,'zeroKnowledgeBeforeAfter':True,'noBusinessWrites':True}
    except Exception:e.shot(p,'empty-public-town-failed');raise
    finally:ctx.close()

def place_fixture(client,path,planet):
    scope={'path':str(path)};response=client.post('/api/v1/capture',params=scope,headers={'Idempotency-Key':uuid4().hex},json={'body':'# D1 场地观察\n\nD1 场地观察：合成场景资料，不代表已核验知识。','source':'D1 合成城镇观察'});response.raise_for_status();note=response.json()
    payload=dict(**scope,planetId=planet['id'],noteId=note['id']);pre=client.post('/api/v2/surface/place-preview',json=payload);pre.raise_for_status()
    placed=client.post('/api/v2/surface/place',json={**payload,'previewToken':pre.json()['previewToken']});placed.raise_for_status()
    r=client.get('/api/v2/surface',params={**scope,'planetId':planet['id']});r.raise_for_status()
    return dict(next(x for x in r.json()['plots'] if x['noteId']==note['id']),_d1Created=True)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);ap.add_argument('--index-sha256',required=True);ap.add_argument('--families',nargs='+',choices=FAMILIES,default=FAMILIES);ap.add_argument('--visual-review',action='store_true');a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/'docs/v2r/evidence/D1').resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='d1qw-',dir=Path.home()/'AppData/Local/Temp') as temp:
        root=Path(temp);e=Evidence(out,root,'d1-world-fixture-'+uuid4().hex)
        report={'status':'failed','boundary':'Three-world flight subset only. Synthetic public fixtures; no G3/D1 or visual creator signature.','indexSHA256':a.index_sha256,'cases':{}}
        frozen=freeze();(out/'candidate-inputs.json').write_text(json.dumps(frozen,ensure_ascii=False,indent=1),'utf8')
        try:
            with guard(out/'thermal.jsonl'),real_workspace(root) as (url,run,path,client,seed,conversation,prompts),sync_playwright() as pw:
                r=client.get('/api/session');r.raise_for_status();bodies=r.json()['bodies']
                browser=pw.chromium.launch(channel='chrome',args=['--disable-background-networking','--disable-sync','--no-first-run'])
                try:
                    for family in a.families:
                        e.segment(family);planet=next(b for b in bodies if (b.get('environmentRecipe') or {}).get('visualType')==family)
                        galaxy=next(b for b in bodies if b['id']==planet['parent'])
                        known=place_fixture(client,path,planet)
                        report['cases'][family]=run_world(browser,e,url,path,client,planet,galaxy,known,family,a.visual_review)
                    if a.visual_review:
                        e.segment('empty-public-town')
                        planet=next(b for b in bodies if (b.get('environmentRecipe') or {}).get('visualType')=='volcanic-geothermal')
                        galaxy=next(b for b in bodies if b['id']==planet['parent'])
                        report['emptyPublicTown']=empty_public_city(browser,e,url,path,planet,galaxy)
                finally:browser.close()
            assert not e.errors and not e.external and dist_fingerprint()==a.index_sha256
            same_candidate(frozen,freeze());report['sameProductionHashes']=True;report['status']='passed'
        except BaseException as exc:
            report['failure']=e.clean(str(exc));raise
        finally:
            e.save(report);(out/'g2-browser-result.json').rename(out/'d1-worlds-result.json')
if __name__=='__main__':main()

