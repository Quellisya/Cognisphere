"""Trusted-UI tests for the same A2 runtime, holding the caller's existing hardware slot."""
from walkthrough import Inputs,need
def advanced(c,out,thermal,diag,shot):
    d=Inputs(c,thermal);vp=tuple(diag['viewport']);r={}
    def world():return d.state()['world']
    def wd():return world()['workbench']
    def save(tag):return shot(c,out,tag,*vp,diag)
    def choose(id,level):return d.object_pick(id,level)
    def check(tab,kind,expected):
        if d.js("document.querySelector('#control-panel').hidden"):d.click('#control-toggle')
        d.click(f'[data-a2-tab="{tab}"]');d.click(f'input[data-a2-intent="{kind}"]')
        d.wait(lambda:d.js(f"document.querySelector('input[data-a2-intent={kind}]').checked")==expected,kind)
        if not d.js("document.querySelector('#control-panel').hidden"):d.click('[data-a2-control="close"]')
    d.click('#load-sample');choose('G-AI','galaxy');choose('P-ML-01','surface')
    d.control('show','camera','street')
    r['environment']={}
    for name in ('dawn','noon','dusk','night','after-rain'):
        d.control('environment','preset',name)
        s=save('environment-'+name)
        r['environment'][name]=s['world']['environment']
    env=r['environment']
    need(env['night']['daylight']<.15 and env['noon']['daylight']>.65 and env['after-rain']['wetness']>.6,'weather contrast failed')
    d.control('environment','preset','noon')
    check('environment','lock',True)
    d.click('#control-toggle');d.click('[data-a2-tab="environment"]')
    need(d.js("document.querySelector('[data-a2-intent=preset][data-a2-value=night]').disabled"),'wrong weather lock')
    d.click('[data-a2-control="close"]');check('environment','lock',False)

    d.control('show','camera','landmark')
    check('build','parts',True);need(wd()['exploded'],'landmark geometry did not separate');save('landmark-exploded')
    pieces=[e for e in d.js('a2.events()') if e['type']=='visible-parts'][-1]
    need(pieces['subject']=='landmark.ai.core' and pieces['parts'] and
         any(x['original']!=x['current'] for x in pieces['witnesses']),'only real named landmark parts count')
    check('build','parts',False);need(not wd()['exploded'],'landmark parts did not restore');r['parts']=pieces
    d.control('show','camera','street')
    r['simulatedCivilization']={}
    for mode in ('base','expanded'):
        d.control('build','civilization',mode);r['simulatedCivilization'][mode]=world()['movement']
    need(r['simulatedCivilization']['base']['renderedInstances']<r['simulatedCivilization']['expanded']['renderedInstances'],'civilization setting did not affect actual movement scene')

    r['logicalProbes']=[]
    for count in (100,1000,10000):
        d.control('render','scale',count)
        q=d.wait(lambda:x if (x:=wd()['probes'])['drawnInstances']==count else None,'no submitted real instancing')
        need(q['logicalCount']==q['instancedCount']==count,'not actual logical probe count')
        r['logicalProbes'].append(q)
    d.control('render','scale',100)

    d.click('#show-offline');before=d.state()['offlineComparison']
    need(before['rewardReceipts']==[2,2,2] and [x['plotId'] for x in before['items']]==['P-ML-01|E17'],'offline only verified construction')
    save('offline-before')
    d.click('#offline-reopen');save('offline-reopen')
    d.click('#offline-repeat');save('offline-repeat')
    d.click('#offline-close')
    r['offline']=before

    d.control('show','camera','orbit');d.click('#back');d.scene('galaxy');d.click('#back');d.scene('universe')
    d.control('build','sample','generic')
    current=d.state()['workspace']['generated'][-1]
    choose(current['id'],'galaxy');choose(current['planetId'],'surface');d.control('show','camera','street')
    base=wd()['generation'];need(base['glbSHA256'] and base['generated'],'generic template actual bytes');save('generic-baseline')

    d.control('show','camera','orbit');d.click('#back');d.scene('galaxy');d.click('#back');d.scene('universe')
    d.click('#control-toggle');d.click('[data-a2-tab="build"]')
    d.input('[data-a2-input="domain"]','盐沼发光谱谱集')
    d.input('[data-a2-input="seed"]','38921')
    d.click('[data-a2-intent=generate]')
    d.wait(lambda:d.js("document.querySelector('[data-a2-receipt]').dataset.state")=='ack','actual generator did not reply')
    d.click('[data-a2-control="close"]')
    new=d.state()['workspace']['generated'][-1]
    need(new['seed']==38921 and new['id']!=current['id'],'new domain must give distinct identity')
    choose(new['id'],'galaxy');choose(new['planetId'],'surface')
    d.control('show','camera','street')
    generated=wd()['generation'];need(generated['glbSHA256']!=base['glbSHA256'] and generated['generated'],'not actual novel geometry')
    r['templateComparison']={'base':base,'generated':generated,'newID':new}
    r['stages']=[]
    for v in range(1,6):
        thermal();d.control('build','growth',v)
        info=next(x for x in wd()['plots'] if x['template']=='generic')
        need(info['phase']==v-1 and generated['slot']==info['siteId'],('not actual stage',info))
        r['stages'].append(info);save('same-slot-phase-'+str(v))
    need(r['stages'][0]['position']==r['stages'][-1]['position'] and r['stages'][0]['visibleLayers']!=r['stages'][-1]['visibleLayers'],'wrong growth placement')
    return r
