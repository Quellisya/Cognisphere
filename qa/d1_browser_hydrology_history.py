"""R07 actual archived-code historical fixture; original fixture is read only.

Copies the separately created unmodified R05 API workspace into an owned
temporary volume, opens the actual product, and visits each original outer
plot and dry reservation by trusted keyboard input. Never changes historical
fixture data or writes to the source checkout.
"""
from __future__ import annotations
import argparse,json,shutil,tempfile,math
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import expect,sync_playwright
from b1_browser import ROOT,button,wb,scene,server,spare_port,state,ok
from b2_browser import TRACE,FLIGHT,FLIGHT_CANVAS,ready,pose,keys,wait_pose
from b3_browser import actual_orbit,leave_flight,surface,locate_plot,actual_mesh_pick,focus_read,session_headers
from c1_browser import proof_no_gpu
from c3_browser import structural_tables,delta
from d1_browser_guard import guard
from d1_browser_snapshot import freeze,same_candidate
from d1_browser_feedback import dist_fingerprint
from d1_browser_worlds import FAMILIES
from d1_browser_hydrology import chart,navigate_to_station,actual_hydro,options
from g2_browser import Evidence

FIXTURE=Path.home()/'AppData/Local/Temp/cog-r07-legacy-hydro-fixture-20261226-v2'
def read_fixture():
    data=json.loads((FIXTURE/'fixture.json').read_text('utf8'))
    src=Path(data['workspace']).resolve(strict=True)
    assert src==FIXTURE.resolve()/'workspace' and data['sourceCommit']=='2c8ccff25eade8549523591a7dfaea1c11b18724'
    return src,data

def old_plot(page,url,path,planet,m):
    p=m['plot'];found=next(q for q in surface(page,url,path,planet)['plots'] if q['id']==p['id'])
    for k in ('id','knowledgeId','noteId','x','z','stage','status','recipe'):
        assert found[k]==p[k],(k,found[k],p[k])
    return found

def protect_route(page,url,path,planet):
    # Explicit session-scoped same production endpoint used by the actual
    # mounted flight gate. Receipt token never stored or transmitted outside.
    response=page.request.post(url+'/api/v2/surface/hydrology-protection',data={'path':str(path),'planetId':planet['id']},headers=session_headers(page,url))
    return ok(response)

def run_family(browser,e,url,path,planet,galaxy,m):
    ctx,p=e.page(browser,url);ctx.add_init_script(TRACE);console=[]
    p.on('console',lambda msg:console.append(msg.text) if msg.type=='error' else None)
    try:
        p.goto(url,wait_until='domcontentloaded');proof_no_gpu(p);wb(p).locator('#v2rw-tab-knowledge').click()
        original=old_plot(p,url,path,planet,m);receipt=protect_route(p,url,path,planet)
        before=structural_tables(path)
        orbit=actual_orbit(p,e,galaxy,planet)
        button(scene(p),'自由飞行').click();initial=ready(p,planet['id'])
        traceProtection=initial['hydrologyProtection']
        assert traceProtection['protectedCount']>=1 and traceProtection.get('revision')
        flight=p.locator(FLIGHT);canvas=p.locator(FLIGHT_CANVAS);canvas.focus()
        with keys(p,'q'):wait_pose(p,lambda v:v and v['clearance']<250,65,name='actual descent to prior outer plot')
        near=locate_plot(p,original)
        actual_mesh_pick(p,e,original,'protected-old-real-mesh',original['status']=='unlocked')
        focus_read(p,e,original,m['original']['body'].split('\n')[0].lstrip('# '))
        e.shot(p,'old-plot-exact-visible')
        # Inspect real 24m reservation and halo. A plot can lie inside what
        # would be water in current hydro recipe; old site identity wins.
        probes={}
        for label,dx,dz in [('center',0,0),('nw',-11,-11),('se',11,11)]:
            target=(original['x']+dx,original['z']+dz)
            reached,route=navigate_to_station(p,target,deadline=35,tolerance=3)
            sample=actual_hydro(reached)
            assert not sample['water'],(label,sample,reached['hydrologyProtection'])
            assert reached['meshClearance']>=3.97
            probes[label]={'chart':chart(reached['normal']),'sample':sample,'protection':reached['hydrologyProtection']}
            e.shot(p,'old-reservation-'+label)
        d=flight.locator('details[data-v2r-hydrology]')
        if d.is_visible():
            if d.get_attribute('open') is None:d.locator(':scope > summary').click()
            opts=d.locator('option[data-hydrology-station]').evaluate_all('els=>els.map(e=>({id:e.value,...e.dataset}))')
            stations=[x for x in opts if x['id']!='waterfront']
        else:stations=[]
        if stations:
            station=stations[1];target=(float(station['chartX']),float(station['chartZ']))
            # A fresh move into the real new defined river must fail preview,
            # not create a preview approval token or write to data.
            start=structural_tables(path)
            response=p.request.post(url+'/api/v2/surface/move-preview',data={'path':str(path),'planetId':planet['id'],'plotId':original['id'],'x':round(target[0]),'z':round(target[1])},headers=session_headers(p,url))
            assert response.status in (400,409,422),('new water move preview unexpectedly accepted',response.status,response.json(),station)
            assert structural_tables(path)==start
            wetMove={'status':response.status,'station':station,'body':response.json()}
        else:
            expect(flight.locator('[data-flight-hydrology-protection=blocked]')).to_be_visible();wetMove={'blocked':'physical flow unavailable; actual protection status disclosed'}
        canvas.focus()
        with keys(p,'e'):wait_pose(p,lambda v:v and v['altitude']>=44000,65,name='actual ascent')
        trace=p.evaluate('window.__b2QA');(e.output/'raw-history-flight.json').write_text(json.dumps(trace,ensure_ascii=False),'utf8')
        leave_flight(p,planet,orbit)
        after=old_plot(p,url,path,planet,m);end=structural_tables(path);changes=delta(before,end)
        e.shot(p,'workbench-history-after')
        result={'original':original,'after':after,'probes':probes,'protection':traceProtection,'apiReceipt':{k:v for k,v in receipt.items() if k!='token'},'wetMove':wetMove,'changes':changes,'console':console,'sameFormalData':same(candidate=original,actual=after) and before==end}
        assert result['sameFormalData'] and not console,(changes,console)
        return result
    except Exception:
        e.shot(p,'history-protected-failed')
        if p.locator(FLIGHT_CANVAS).count():(e.output/'failed-history-flight.json').write_text(json.dumps(p.evaluate('window.__b2QA'),ensure_ascii=False),'utf8')
        raise
    finally:ctx.close()

def same(candidate,actual):
    return all(candidate[k]==actual[k] for k in ('id','knowledgeId','noteId','x','z','stage','status','recipe'))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);ap.add_argument('--index-sha256',required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/'docs/v2r/evidence/D1').resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False)
    src,data=read_fixture()
    with tempfile.TemporaryDirectory(prefix='d1qold-',dir=Path.home()/'AppData/Local/Temp') as temp:
        root=Path(temp);e=Evidence(out,root,'d1-history-fixture-'+uuid4().hex)
        report={'status':'failed','boundary':'R05 actual old API fixture, protected by R07 candidate; only isolated copied workspace and actual Chrome. No paid/private/outer data.','indexSHA256':a.index_sha256,'sourceCommit':data['sourceCommit'],'cases':{}}
        frozen=freeze();(out/'candidate-inputs.json').write_text(json.dumps(frozen,ensure_ascii=False,indent=1),'utf8')
        try:
            with guard(out/'thermal.jsonl'),server(root,spare_port(),1) as (url,volume),sync_playwright() as pw:
                path=volume/'old-r05-copy';shutil.copytree(src,path)
                browser=pw.chromium.launch(channel='chrome',args=['--disable-background-networking','--disable-sync','--no-first-run'])
                try:
                    e.segment('actual-open');ctx,p=e.page(browser,url)
                    try:
                        p.goto(url,wait_until='domcontentloaded')
                        response=p.request.post(url+'/api/workspace/open',params={'path':str(path)},headers=session_headers(p,url));ok(response)
                        p.reload(wait_until='domcontentloaded');proof_no_gpu(p)
                        _,bodies=state(p,url);e.shot(p,'old-r05-workspace-open')
                    finally:ctx.close()
                    for family in FAMILIES:
                        e.segment(family);m=data['entries'][family]
                        planet=next(b for b in bodies if b['id']==m['plot']['planetId'])
                        galaxy=next(b for b in bodies if b['id']==planet['parent'])
                        report['cases'][family]=run_family(browser,e,url,path,planet,galaxy,m)
                finally:browser.close()
            assert not e.errors and not e.external
            same_candidate(frozen,freeze());report['sameProductionHashes']=True;report['status']='passed'
        except BaseException as exc:report['failure']=e.clean(str(exc));raise
        finally:e.save(report);(out/'g2-browser-result.json').rename(out/'d1-history-result.json')
if __name__=='__main__':main()

