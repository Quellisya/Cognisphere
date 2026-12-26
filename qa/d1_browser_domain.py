"""D1 isolated blank workspace/persistence and selective domain creation. Actual product gates; no backend mutation helpers that bypass product APIs."""
from __future__ import annotations
import argparse,json,tempfile
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
from b1_browser import ROOT,button,wb,create,server,spare_port,state,select
from b3_browser import response_is,local_notes,surface,get_plot,stable_href,read_note_marker,expect_cold_stable_link
from c1_browser import open_guide,save_mode,guide_api,proof_no_gpu
from c2_browser import MODEL_A,suppliers
import c4_browser as c4
import g2_supplement_browser as g2
from g2_browser import Evidence,ready_page
from d1_browser_guard import guard
from d1_browser_lifecycle import unlock,lifecycle
from d1_browser_snapshot import freeze,same_candidate
from d1_browser_feedback import dist_fingerprint

def ensure_tools(panel):
    t=button(panel,'工具与设置')
    if t.get_attribute('aria-expanded')!='true':t.click()

def native_service(page,e,url,path,supplier):
    panel=open_guide(page);ensure_tools(panel)
    cfg,_=save_mode(page,panel,url,path,'local',endpoint=supplier['endpoints'][MODEL_A],model=MODEL_A)
    with page.expect_response(response_is('POST','/api/v2/guide/test')) as probe:button(cfg,'测试工具调用').click()
    assert probe.value.ok and guide_api(page,url,path,'settings')['nativeTools']=='supported'
    return panel

def receipt_plan(p,e,url,path,supplier,panel,scope,galaxy,title,existing=None):
    ensure_tools(panel)
    data=dict(mode='domain',title='D1 QA '+title,galaxyId=galaxy['id'],galaxyName=galaxy['name'],planetName=title,visualType='temperate-coast',knowledge=[
        dict(id='chosen',name=g2.CHAPTER,definition='D1 合成原文：虚拟地址到物理地址；稳定、多入口的原文。',**({'noteId':existing['id']} if existing else {})),
        dict(id='unchecked',name=g2.OPTIONAL,definition='明确未选，不可成为正式地块。',dependsOn=['chosen'])],relations=[])
    before=set(local_notes(p,url))
    plan,link,call,_=g2.chapter_offer(p,e,url,path,supplier,panel,scope,data)
    assert set(local_notes(p,url))==before
    plan=g2.selected_chapter(p,plan);e.shot(p,'selected-before-write-'+title)
    receipt=c4.apply_real(p,e,url,path,plan)
    changed=receipt['createdKnowledge']+receipt['reusedKnowledge']
    assert len(changed)==1 and changed[0]['itemId']==c4.row_named(plan,'knowledge',g2.CHAPTER)['id']
    row=changed[0];planet=next(b for b in state(p,url)[1] if b['id']==receipt['focusId'])
    actualnotes=local_notes(p,url);note=actualnotes[row['noteId']]
    assert all(g2.OPTIONAL not in str(n.get('title','')) for n in actualnotes.values())
    if not existing:assert set(actualnotes)-before=={row['noteId']}
    else:assert existing['id']==row['noteId'] and set(actualnotes)==before
    c4.leave_native(p,panel,link);return planet,note,receipt,call

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);ap.add_argument('--index-sha256',required=True);a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/'docs/v2r/evidence/D1').resolve()) and dist_fingerprint()==a.index_sha256
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='d1qd-',dir=Path.home()/'AppData/Local/Temp') as temp:
        root=Path(temp);e=Evidence(out,root,'d1-domain-fixture-'+uuid4().hex);report={'status':'failed','candidateIndex':a.index_sha256,'boundary':'Blank-to-selected formal site plus cold restart; separate G3, D2, visual and lifecycle gates.'};port=spare_port()
        frozen=freeze();(out/'candidate-inputs.json').write_text(json.dumps(frozen,ensure_ascii=False,indent=1),'utf8')
        try:
            with guard(out/'thermal.jsonl'),suppliers(e.secret) as supplier,sync_playwright() as pw:
                browser=pw.chromium.launch(channel='chrome',args=['--disable-background-networking','--disable-sync','--no-first-run'])
                try:
                    with server(root,port,1) as (url,volume):
                        e.segment('blank-domain');ctx,p,path=ready_page(browser,e,url,volume,'D1 隔离空白宇宙')
                        try:
                            assert not state(p,url)[1] and not local_notes(p,url);galaxy=create(p,'新建星系','计算机系统',28,29,parent='',evidence=e,url=url)
                            panel=native_service(p,e,url,path,supplier);scope=g2.domain_scope(p,panel,url,path,galaxy,'D1 仅在此星系生成候选')
                            star,note,receipt,call=receipt_plan(p,e,url,path,supplier,panel,scope,galaxy,'计算机系统课程甲')
                            plot=get_plot(surface(p,url,path,star),note['id'])
                            assert plot['status']=='pending' and plot['stage']==0 and plot['knowledgeId']
                            # A second explicit scoped approval creates a projection, never another original.
                            ensure_tools(panel);scope=g2.domain_scope(p,panel,url,path,galaxy,'D1 fresh authorized shared note scope',cancel=True)
                            target,same,receiptB,callB=receipt_plan(p,e,url,path,supplier,panel,scope,galaxy,'计算机系统课程乙',existing=note)
                            assert same['id']==note['id'] and target['id']!=star['id']
                            assert receiptB['reusedKnowledge'][0]['plotId']==plot['id']
                            ptrs=[]
                            for which in (star,target):
                                p.reload(wait_until='domcontentloaded');wb(p).locator('#v2rw-tab-knowledge').click()
                                select(p,galaxy);select(p,which)
                                entry=wb(p).locator('[data-note-id="'+note['id']+'"]')
                                expect(entry).to_be_visible();entry.click();view=p.locator('[data-v2r-reader]')
                                expect(view).to_have_attribute('data-entity-id',note['id'])
                                ptrs.append(stable_href(view));e.shot(p,'same-original-'+which['id'])
                            assert ptrs[0]==ptrs[1];report['sameOriginalEntries']=ptrs
                            plot=unlock(p,url,path,star,plot)
                            report.update(secondReceipt=receiptB['changeId'],verifiedStage=plot['stage'])
                            report['lifecycle']=lifecycle(p,e,url,path,star,target,plot,note)
                            star=target;plot=get_plot(surface(p,url,path,star),note['id'])
                            p.reload(wait_until='domcontentloaded');reader=read_note_marker(p,note,g2.CHAPTER)
                            href=stable_href(reader);report.update(workspaceName='D1 隔离空白宇宙',nativeCall=call,receipt=receipt,plot=plot,href=href)
                            e.shot(p,'original-via-universe-library')
                        except Exception:e.shot(p,'failed-product-state');raise
                        finally:ctx.close()
                    with server(root,port,2) as (url,volume):
                        e.segment('restart');ctx,p=e.page(browser,url)
                        try:
                            expect_cold_stable_link(p,e,url,href,note,g2.CHAPTER)
                            same=get_plot(surface(p,url,path,star),note['id'])
                            assert all(plot[k]==same[k] for k in ('id','noteId','knowledgeId','x','z','stage','status'))
                            report['restartedBackend']=True;report['persistedFields']=['id','noteId','knowledgeId','x','z','stage','status']
                        finally:ctx.close()
                finally:browser.close()
            assert not e.external and not e.errors and dist_fingerprint()==a.index_sha256
            same_candidate(frozen,freeze());report['sameProductionHashes']=True;report['status']='passed'
        except BaseException as exc:report['failure']=e.clean(str(exc));raise
        finally:e.save(report);(out/'g2-browser-result.json').rename(out/'d1-domain-result.json')
if __name__=='__main__':main()

