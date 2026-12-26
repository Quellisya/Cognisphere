"""Destructive scenarios are restricted to owned isolated synthetic browser volumes."""
from http.server import ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import expect
from b1_browser import button,wb,state,ok
from b3_browser import response_is,session_headers,surface,get_plot,local_notes
from d1_domain_api import SyntheticVerifier
import c4_browser as c4

def unlock(page,url,path,star,plot):
    # All evidence arrives via actual ask/answer endpoints. Never inject a grading row.
    scope={'path':str(path)};headers=session_headers(page,url)
    def post(route,body):return ok(page.request.post(url+route,params=scope,data=body,headers=headers))
    row=post('/api/v1/tasks',{'source':'学习日志','body_id':plot['knowledgeId'],'evidence':'D1 隔离合成例证','scope':'D1 浏览器验证','difficulty':'普通知识学习','output':'合成回答','criteria':[{'dimension':'理解','standard':'举例说明'},{'dimension':'应用','standard':'解释独立应用'}]})
    route='/api/v1/tasks/'+row['id']+'/verification'
    v=ok(page.request.get(url+route,params=scope,headers=headers))
    with ThreadingHTTPServer(('127.0.0.1',0),SyntheticVerifier) as model:
        model.calls=[];worker=Thread(target=model.serve_forever,daemon=True);worker.start()
        try:
            for i in range(2):
                base=dict(endpoint='http://127.0.0.1:'+str(model.server_port)+'/v1',model='synthetic-D1',mode='独立')
                v=post(route,{**base,'revision':v['revision'],'action':'ask'})
                v=post(route,{**base,'revision':v['revision'],'action':'answer','answer':'独立举例 '+str(i)})
                assert v['history'][-1]['passed']
                visible=get_plot(surface(page,url,path,star),plot['noteId'])
                assert visible['stage']==i and visible['status']==('unlocked' if i else 'pending')
            assert model.calls==['ask','answer','ask','answer']
            return visible
        finally:model.shutdown();worker.join(5)

def open_life(page,star):
    page.reload(wait_until='domcontentloaded')
    wb(page).locator('#v2rw-tab-core').click()
    scope=wb(page).locator('details[data-d1-planet-lifecycle]')
    for parent in scope.locator('xpath=ancestor::details').all():
        if parent.get_attribute('open') is None:parent.locator(':scope > summary').click()
    if scope.get_attribute('open') is None:scope.locator(':scope > summary').click()
    scope.get_by_label('行星',exact=True).select_option(star['id']);return scope

def lifecycle(page,e,url,path,star,target,plot,note):
    basis=local_notes(page,url);scope=open_life(page,star)
    def inspect(name):
        with page.expect_response(response_is('POST','/api/v2/surface/lifecycle/preview')) as preview:
            button(scope,name).click()
        val=ok(preview.value);expect(scope.locator('[data-d1-lifecycle-impact]')).to_be_visible();return val
    def approve(name):
        with page.expect_response(response_is('POST','/api/v2/surface/lifecycle/confirm')) as rec:button(scope,name).click()
        val=ok(rec.value);assert val['changeId'];return val
    first=inspect('预览归档');button(scope,'取消预览').click()
    assert not next(b for b in state(page,url)[1] if b['id']==star['id']).get('archived') and local_notes(page,url)==basis
    inspect('预览归档');archived=approve('确认归档')
    scope=open_life(page,star);inspect('预览恢复');restored=approve('确认恢复')
    assert get_plot(surface(page,url,path,star),note['id'])['id']==plot['id']
    scope=open_life(page,star);inspect('预览归档');approve('确认归档')
    scope=open_life(page,star);pending=inspect('预览永久删除')
    expect(button(scope,'确认永久删除')).to_be_disabled()
    sel=scope.locator('[data-d1-lifecycle-target="'+plot['knowledgeId']+'"]')
    sel.select_option(target['id']);expect(button(scope,'确认永久删除')).to_be_disabled()
    ok_dest=inspect('重新预览迁移影响');assert not ok_dest['blocking']
    expect(button(scope,'确认永久删除')).to_be_disabled();scope.get_by_role('checkbox',name='我确认永久移除此行星及其入口').check()
    e.shot(page,'explicit-migration-impact')
    receipt=approve('确认永久删除');assert len(receipt['migrations'])==1
    migrated=get_plot(surface(page,url,path,target),note['id'])
    assert all(migrated[k]==plot[k] for k in ('id','knowledgeId','noteId','stage','status'))
    assert local_notes(page,url)==basis and not any(b['id']==star['id'] for b in state(page,url)[1])
    e.shot(page,'migration-receipt-and-surviving-original')
    return dict(archive=archived['changeId'],restore=restored['changeId'],delete=receipt['changeId'],migration=receipt['migrations'][0],persistedOriginal=note['id'])

