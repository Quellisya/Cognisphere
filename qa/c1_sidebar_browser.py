"""Bounded C1 actual 3D sidebar long-option diagnostic/retest. Synthetic only."""
from c1_browser import *

BOX_JS="""(root)=>{const b=root.getBoundingClientRect(),detail=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return {tag:e.tagName,cls:e.getAttribute('class')||'',label:e.getAttribute('aria-label')||'',left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width,height:r.height,clientWidth:e.clientWidth,scrollWidth:e.scrollWidth,minWidth:s.minWidth,maxWidth:s.maxWidth,display:s.display,gridTemplateColumns:s.gridTemplateColumns,overflowX:s.overflowX}};return {root:detail(root),selects:[...root.querySelectorAll('select')].map(e=>({...detail(e),parent:detail(e.parentElement),options:[...e.options].map(o=>({text:o.text,value:o.value}))})),offenders:[...root.querySelectorAll('*')].map(detail).filter(x=>x.width>0&&(x.left<b.left-1||x.right>b.right+1||x.scrollWidth>x.clientWidth+2)).slice(0,50)}}"""

def measure_sidebar(page,evidence,side,label,*,require_long=False):
    row=side.evaluate(BOX_JS)
    evidence.mark('actual_3d_sidebar_geometry',label=label,actual=row,viewport=page.viewport_size)
    write_json(evidence.output/f'{label}-geometry.json',row)
    if require_long:
        dest=side.get_by_label('自由目的地',exact=True)
        expect(dest).to_be_visible()
        matching=dest.locator('option').evaluate_all('options=>options.map(e=>({text:e.text,value:e.value}))')
        [long]=[v for v in matching if AI_REPLY in v['text']]
        dest.scroll_into_view_if_needed();evidence.shot(page,label+'-free-destination-before-selection')
        dest.select_option(value=long['value']);assert dest.input_value()==long['value']
        evidence.shot(page,label+'-free-destination-selected')
        assert any(x['label']=='自由目的地' for x in row['selects'])
        dest.select_option(value='')
        row['actualLongChoice']=long
    else:evidence.shot(page,label)
    return row

def run_diag(browser,ev,tmp,stub,strict):
    data=tmp/'runtime';data.mkdir()
    with server(data,spare_port(),1) as (url,volume):
        ctx,page=ev.page(browser,url)
        try:
            ctx.add_init_script(TRACE)
            page.goto(url,wait_until='domcontentloaded')
            path=new_workspace(page,ev,url,volume,'C1 sidebar 合成独立宇宙')
            proof_no_gpu(page)
            g,p,p2,n1,n2=capture_data(page,ev,url,path)
            panel=open_guide(page);save_mode(page,panel,url,path,'local',endpoint=stub['endpoint'],model=MODEL)
            stub['behavior']='normal'
            added=explicit_note_suggestion(page,ev,url,path,panel,stub)
            ai_note_migration(page,ev,url,path,added,p)
            page.reload(wait_until='domcontentloaded');proof_no_gpu(page)
            before=workspace_digest(path)
            select(page,g);button(wb(page),'查看三维场景').click();draw(page,g['id'],[p['id']])
            scope=scene(page);orbit=scope.get_by_test_id('v2r-orbit-side');expect(orbit).to_be_visible()
            results=[measure_sidebar(page,ev,orbit,'actual-orbit-desktop')]
            page.set_viewport_size(MOBILE);page.wait_for_timeout(450)
            results.append(measure_sidebar(page,ev,orbit,'actual-orbit-mobile'))
            scope.locator(f'[data-body-id="{p["id"]}"]').click();draw(page,p['id'],[p['id']])
            page.set_viewport_size(SIZE);page.wait_for_timeout(350)
            button(scope,'自由飞行').click();ready(page,p['id'])
            plot=next(x for x in surface(page,url,path,p)['plots'] if x['name']==TITLE)
            locate_plot(page,plot);actual_mesh_pick(page,ev,plot,'diagnostic-actual-geometry',True)
            side=page.get_by_test_id('v2r-flight-side');expect(side).to_be_visible()
            results.append(measure_sidebar(page,ev,side,'actual-flight-desktop',require_long=True))
            page.set_viewport_size(MOBILE);page.wait_for_timeout(450)
            results.append(measure_sidebar(page,ev,side,'actual-flight-mobile',require_long=True))
            assert workspace_digest(path)==before,'ordinary sidebar selection wrote business data'
            assert not ev.external and not ev.errors
            write_json(ev.output/'sidebar-geometry-all.json',results)
            if strict:
                for row in results:
                    root=row['root']; assert root['scrollWidth']<=root['clientWidth']+1,('sidebar horizontal scroll',root)
                    for item in row['selects']:
                        assert item['left']>=root['left']-1 and item['right']<=root['right']+1,('select outside sidebar',item,root)
                        assert item['parent']['left']>=root['left']-1 and item['parent']['right']<=root['right']+1,('select label outside sidebar',item['parent'],root)
            ev.mark('sidebar_actual_long_option_read_only',strict=strict,sameData=True)
        finally:ctx.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);parser.add_argument('--guard-nvidia',action='store_true');parser.add_argument('--strict',action='store_true');args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    secret='c1-fake-only-'+uuid4().hex
    with TemporaryDirectory(prefix='cog-c1-sidebar-') as d,sync_playwright() as pw,provider(secret) as stub:
        tmp=Path(d);ev=C1Evidence(args.output,tmp,secret);report={'status':'failed'}
        try:
            report.update(provenance());report['boundary']='Bounded production C1 sidebar diagnostic; genuine signed synthetic AI note and formal placement; actual UI and native geometry; no real provider or personal data.'
            with thermal_guard(args.guard_nvidia,report):
                browser=pw.chromium.launch(channel='chrome',args=['--disable-background-networking','--disable-sync','--no-first-run'])
                try:run_diag(browser,ev,tmp,stub,args.strict)
                finally:browser.close()
            assert all(sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in report['source_inputs_sha256'].items())
            assert all(sha256((DIST/k).read_bytes()).hexdigest()==v for k,v in report['dist_sha256'].items())
            report['status']='passed' if args.strict else 'diagnostic-only';report['sameCandidateByteHashesVerified']=True
        except Exception as exc:
            report['failure']={'step':ev.phase,'kind':type(exc).__name__,'details':ev.clean(str(exc))};raise
        finally:ev.save(report)
