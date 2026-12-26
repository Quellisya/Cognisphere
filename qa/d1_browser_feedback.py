"""D1 candidate only: trusted-browser recreation of G2 creator feedback. Never runs on personal workspaces."""
from __future__ import annotations
import argparse,hashlib,json,tempfile
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
from b1_browser import ROOT,DIST,button,wb
from c1_browser import proof_no_gpu,open_guide,close_guide
from c6_browser import select_conversation_ui
from d1_feedback_fixture import real_workspace
from d1_browser_guard import guard
from d1_browser_snapshot import freeze,same_candidate
from g2_browser import Evidence

def ui_box(loc):
    return loc.evaluate("""e=>{let r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2,hit=document.elementFromPoint(x,y);return {left:r.left,top:r.top,bottom:r.bottom,width:r.width,height:r.height,topmost:!!hit&&e.contains(hit),position:getComputedStyle(e).position}}""")

def pane_material(root):
    return root.evaluate('''e=>Array.from(e.querySelectorAll('.v2rw-card,.v2r-macro-map,.cg-chat')).filter(x=>!!x.getBoundingClientRect().height).slice(0,12).map(x=>({className:x.className,bg:getComputedStyle(x).backgroundImage,color:getComputedStyle(x).backgroundColor,filter:getComputedStyle(x).backdropFilter,webkit:getComputedStyle(x).webkitBackdropFilter}))''')

def panel_material(panel):
    return panel.evaluate('''e=>({filter:getComputedStyle(e).backdropFilter,webkit:getComputedStyle(e).webkitBackdropFilter,color:getComputedStyle(e).backgroundColor,supports:CSS.supports('backdrop-filter','blur(1px)')})''')

def toggle_transparency(page):
    b=wb(page).get_by_role('button',name='管理',exact=True);b.click()
    panel=page.locator('[data-panel-kind="management"]')
    if not panel.is_visible():panel=page.get_by_role('complementary',name='工作台工具')
    panel.get_by_role('button',name='显示偏好 / Display').click()
    dlg=page.get_by_role('dialog',name='显示偏好 / Display')
    cb=dlg.get_by_label('降低透明度 / Reduce transparency')
    cb.click()
    dlg.get_by_role('button',name='关闭显示偏好').click()
    page.keyboard.press('Escape')

def actual(page,e,label,convo,prompts,results,visual_review=False):
    board=wb(page);expect(board).to_be_visible(timeout=20000)
    expect(board.locator('[data-growth-stage="pending"] strong')).to_have_text('4',timeout=12000)
    expect(board.locator('[data-growth-stage="construction"] strong')).to_have_text('0')
    material=pane_material(board);macro=board.locator('svg').count()
    assert macro
    proof_no_gpu(page); e.shot(page,label+'-workbench')
    growth=board.locator('[data-v2r-growth]')
    expect(growth).to_contain_text('核验');expect(growth).to_contain_text('城镇')
    CTA=growth.get_by_role('button',name='阅读源笔记',exact=True);expect(CTA).to_be_visible()
    selected=growth.get_by_label('选择目标地块');selected.select_option(index=1)
    waitTarget=selected.input_value()
    expect(growth.locator('[data-growth-target]')).to_have_attribute('data-growth-target',waitTarget)
    CTA.click();reader=page.locator('[data-v2r-reader]');expect(reader).to_contain_text('合成')
    readerMaterial=reader.evaluate('e=>({color:getComputedStyle(e).backgroundColor,filter:getComputedStyle(e).backdropFilter})')
    e.shot(page,label+'-original-reader')
    page.keyboard.press('Escape');expect(reader).not_to_be_visible()
    board.locator('#v2rw-tab-core').click(); ledger=board.locator('[data-core-ledger]')
    expect(ledger).to_be_visible()
    for key in ('资源余额','资源产出','能量储存','能量转化'):
        expect(ledger.locator('dt').filter(has_text=key).locator('..').locator('dd')).to_have_text('尚未记录')
    e.shot(page,label+'-growth-core')
    board.locator('#v2rw-tab-workbench').click()
    panel=open_guide(page); chat=panel.locator('.cg-chat')
    log=chat.get_by_role('log',name='消息历史');prompt=chat.get_by_role('textbox',name='消息',exact=True)
    toggle=chat.get_by_role('button',name='工具与设置');send=chat.get_by_role('button',name='发送',exact=True)
    expect(toggle).to_have_attribute('aria-expanded','false')
    expect(chat.locator('textarea:visible')).to_have_count(1)
    expect(chat.get_by_role('button')).to_have_count(2)
    e.shot(page,label+'-guide-default')
    normalPanel=panel_material(panel)
    if visual_review:
        assert normalPanel['supports'] and normalPanel['filter']!='none',normalPanel
        assert any(v['filter']!='none' for v in material),material
        close_guide(page,panel);toggle_transparency(page)
        expect(page.locator('html')).to_have_attribute('data-cg-low-transparency','true')
        reduced=pane_material(wb(page));panel=open_guide(page);reducedPanel=panel_material(panel)
        assert reducedPanel['filter']=='none' and all(x['filter']=='none' for x in reduced)
        e.shot(page,label+'-guide-reduced-transparency')
        close_guide(page,panel);toggle_transparency(page)
        expect(page.locator('html')).to_have_attribute('data-cg-low-transparency','false')
        panel=open_guide(page)
    else:reducedPanel=None

    toggle.click()
    visual=panel.locator('[data-c6-guide-identity]').first
    identity=visual.get_attribute('data-c6-guide-identity')
    expect(visual).to_have_attribute('data-c6-guide-form','icon');expect(button(visual,'实体向导')).to_be_disabled()
    button(visual,'全息投影').click();expect(visual).to_have_attribute('data-c6-guide-form','hologram')
    assert visual.get_attribute('data-c6-guide-identity')==identity
    e.shot(page,label+'-guide-light-hologram');button(visual,'简化图标').click()
    select_conversation_ui(page,convo);toggle.click()
    expect(log).to_contain_text(prompts[0],timeout=12000)
    expect(log).to_contain_text(prompts[-1])
    draft='D1 合成草稿：保留换行\n复习虚拟内存。'
    prompt.fill(draft)
    log.hover();page.mouse.wheel(0,-8000);page.wait_for_timeout(420)
    y0=log.evaluate('e=>e.scrollTop');start=ui_box(prompt);documentY=page.evaluate('document.scrollingElement.scrollTop')
    log.hover();page.mouse.wheel(0,165);page.wait_for_timeout(420)
    y1=log.evaluate('e=>e.scrollTop');after=ui_box(prompt)
    assert abs(page.evaluate('document.scrollingElement.scrollTop')-documentY)<=1
    assert y1>y0 and abs(start['top']-after['top'])<=2,(y0,y1,start,after)
    assert after['topmost'] and ui_box(send)['topmost']
    assert ui_box(log)['bottom']<=after['top']+1
    toggle.click();tools=chat.get_by_role('region',name='工具与设置')
    expect(tools).to_contain_text('Skill 工作流')
    expect(tools).to_contain_text('资料、权限与预算')
    expect(tools).to_contain_text('记忆与历史')
    tools.hover();page.mouse.wheel(0,830);page.wait_for_timeout(320)
    assert ui_box(tools)['bottom']<=ui_box(prompt)['top']+1
    e.shot(page,label+'-tools-scrolled')
    toggle.focus();page.keyboard.press('Escape')
    expect(toggle).to_have_attribute('aria-expanded','false');expect(prompt).to_have_value(draft)
    expect(toggle).to_be_focused()
    assert abs(log.evaluate('e=>e.scrollTop')-y1)<=2
    if label=='390':
        page.set_viewport_size({'width':390,'height':510});expect(prompt).to_be_in_viewport()
        assert ui_box(prompt)['topmost'] and ui_box(send)['topmost']
        e.shot(page,'390-short-viewport');page.set_viewport_size({'width':390,'height':844})
    close_guide(page,panel);panel=open_guide(page);expect(prompt).to_have_value(draft)
    proof_no_gpu(page)
    overflow=page.evaluate('document.documentElement.scrollWidth-innerWidth');assert overflow<=1
    results[label]={'initialHistoryY':y0,'scrolledHistoryY':y1,'composerBefore':start,'composerAfter':after,'viewportOverflow':overflow,'svgCount':macro,'visibleMaterials':material,'normalPanel':normalPanel,'reducedPanel':reducedPanel,'readerMaterial':readerMaterial,'outerScroll':documentY,'originalFirstPromptPresent':True,'originalEighthPromptPresent':True}

def dist_fingerprint():
    return hashlib.sha256((DIST/'index.html').read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--index-sha256',required=True);ap.add_argument('--visual-review',action='store_true');a=ap.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/'docs/v2r/evidence/D1').resolve())
    assert dist_fingerprint()==a.index_sha256,'frozen production index mismatch; may still be old G2 dist'
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='d1qa-',dir=Path.home()/'AppData/Local/Temp') as temp:
        root=Path(temp); e=Evidence(out,root,'D1-fixture-only-'+uuid4().hex)
        report={'status':'failed','candidateIndex':a.index_sha256,'boundary':'D1 two-viewport feedback subset only; neither D1 nor D2/G3 approval. Simulated CSS viewport, not phone IME.','cases':{}}
        frozen=freeze();(out/'candidate-inputs.json').write_text(json.dumps(frozen,ensure_ascii=False,indent=1),'utf8')
        try:
            with guard(out/'thermal.jsonl'),real_workspace(root) as (url,run,path,client,seed,convo,prompts),sync_playwright() as pw:
                browser=pw.chromium.launch(channel='chrome',args=['--disable-background-networking','--disable-sync','--no-first-run'])
                try:
                    for label,w,h in [('desktop',1366,768),('390',390,844)]:
                        e.segment(label);ctx,p=e.page(browser,url)
                        try:
                            p.set_viewport_size({'width':w,'height':h});p.goto(url,wait_until='domcontentloaded')
                            actual(p,e,label,convo,prompts,report['cases'],a.visual_review)
                        except Exception:
                            e.shot(p,label+'-failure');raise
                        finally:ctx.close()
                finally:browser.close()
            assert not e.errors and not e.external
            assert dist_fingerprint()==a.index_sha256
            same_candidate(frozen,freeze());report['sameProductionHashes']=True;report['status']='passed'
        except BaseException as exc:
            report['failure']=e.clean(str(exc));raise
        finally:
            e.save(report)
            (out/'g2-browser-result.json').rename(out/'d1-feedback-result.json')

if __name__=='__main__':main()

