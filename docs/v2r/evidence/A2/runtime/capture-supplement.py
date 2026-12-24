"""Small hardware recheck for the two A2 integrated interactions omitted in the first receipts.
Only actual CDP input changes product presentation. Read-only inspectors/observer collect evidence.
No scene script edits, no pressure route, no continuous high-frequency record, no real database.
"""
import argparse,hashlib,json,sys,threading,time
from pathlib import Path
from types import SimpleNamespace
import capture as hw
sys.path.insert(1,str(hw.A2/'controls'))
from walkthrough import Inputs,need

SCHEMA='cognisphere.a2.integration-supplement/1'
def hash_state(data):return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()
def view_guide(d):
    return {k:d['guide'][k] for k in ('workspace','guide','graph','suggestions','messages','focused','bubble','activeView')}
def identity(d):
    guide=d['guide']['guide']
    return {'id':guide['id'],'profileId':guide['profileId'],'conversationId':guide['conversationId'],'draft':guide['draft'],'modelIdentity':d['guideModel']['identity']}
def compact(d):
    return {'camera':d['camera'],'planet':d['planet']['coordinate'],'layers':d['layers'],'relation':d['relation'],
            'selected':d['selected'],'study':d['study'],'nav':d['nav'],'guide':view_guide(d),'authority':d['authority']}
def known_kinds(q):return sorted(set(x['kind'] for x in q['relation']['visible']))
def source_figure(d):return {'requested':d['guideModel']['requested'],'last':d['guideModel']['last'],'models':d['guideModel']['models']}
def verify_receipt(diag):
    p=diag['supplement'];need(diag['ok'] and diag['captureComplete'] and not diag.get('thermalAbort'),'valid safe run required')
    need(diag['hardware'][0]['tempC']<70 and max(x['tempC'] for x in diag['hardware'])<78,'unsafe run')
    need(not any(diag['network'][k] for k in ('bad','external','writes','errors')),'network or runtime failures')
    g=p['guideForms'];need(list(g)==['solid','hologram','icon'],'three actual forms expected')
    need(len({q['idHash'] for q in g.values()})==1,'identity and draft changed')
    for key,q in g.items():
        need(q['idHash']==hash_state(q['identity']) and q['identity']['draft']==p['syntheticDraft'],'invalid identity hash')
        need(q['appearance']==key and q['model']['last']['form']==key and q['model']['requested']==key and q['model']['last']['settled'] is True,'renderer guide form differs')
        need(q['graphSHA256']==hash_state(q['graph'])==p['initialGuideGraphSHA256'],'cosmetic action modified graph')
    q=p['journey']
    for k in ('before','during','after'):
        need(q[k]['combinedHash']==hash_state(q[k]['state']),'scene snapshot hash')
        need(q[k]['formalFingerprint']==q['before']['formalFingerprint'],'formal graph/layout modified')
    before,during,after=[q[x]['state'] for x in ('before','during','after')]
    need(before['study'] is None and during['study']=='exam-review' and after['study'] is None,'actual focus navigation')
    for k in ('camera','planet','layers','selected'):
        need(before[k]==after[k],('not restored',k))
    for k in ('camera','planet','selected'):
        need(before[k]==during[k],('focus moved position or camera',k))
    need(not during['guide']['bubble'] and during['guide']['focused'] and not during['guide']['activeView'],'focused guide leaked')
    need(before['guide']['suggestions']==during['guide']['suggestions']==after['guide']['suggestions'],'core suggestion disappeared')
    need(before['guide']['graph']==during['guide']['graph']==after['guide']['graph'],'isolated graph changed from display')
    need(set(known_kinds({'relation':during['relation']})) >= {'formal','jump','study'},'focus did not actually draw three relation kinds')
    need(before['guide']['bubble'] and p['suggestion']['id']==before['guide']['bubble']['id'],'did not actually observe suggestion before focusing')
    need(p['suggestion']['id'] in [x['id'] for x in p['afterCoreSuggestionDOM']],'core suggestion UI not present')
    need(set(p['layerSwitches'])=={'formal-off','formal-on','free-off','free-on','study-off','study-on','study-restored-off'},'layer switch records absent')
    for k,s in p['layerSwitches'].items():need(s['hash']==hash_state(s['state']),'layer evidence hash')
    a=p['layerSwitches'];need('formal' not in a['formal-off']['kinds'] and 'formal' in a['formal-on']['kinds'],'formal geometry did not toggle')
    need('jump' not in a['free-off']['kinds'] and 'jump' in a['free-on']['kinds'],'temporary path geometry did not toggle')
    need('study' in known_kinds({'relation':during['relation']}) and 'study' not in known_kinds({'relation':after['relation']}),'numbered route did not toggle')
    seen={x['control'] for x in p['trustedClicks'] if x['trusted']}
    wanted={'a2-guide-form-solid','a2-guide-form-hologram','a2-guide-form-icon','preview-jump','a2-guide-send','back','layers:knowledge','layers:navigation','layers:route','focus:true'}
    need(wanted<=seen,('missing trusted input',sorted(wanted-seen)))
    need(any(x['type']=='study-enter' for x in diag['events']) and len([x for x in diag['events'] if x['type']=='line-visibility'])>=7,'actual runtime events')
    need(all(x==0 for k,x in after['authority'].items() if isinstance(x,int)),'real access')
    return {'verified':True,'screenshots':len(diag['images']),'realTrustedInputs':sum(x['trusted'] for x in p['trustedClicks']),
            'guideForms':list(g),'sameCamera':True,'sameLayout':True,'sameFormalGraph':True,'pendingSuggestionRetained':True}

def short_session(c,out,thermal,diag,_existing_shot):
    d=Inputs(c,thermal);vp=tuple(diag['viewport'])
    def safe():thermal();return d.state()
    # Installed observation only. Never invokes handlers or alters application model.
    c.js("""(()=>{window.__a2EvidenceClicks=[];document.addEventListener('click',e=>{
      const t=e.target.closest('button,input,textarea,select');if(!t)return;
      const action=t.dataset.a2Intent, v=t.dataset.a2Value;
      const control=t.id||(action?(action+':'+(v||'true')):'');
      window.__a2EvidenceClicks.push({control,checked:typeof t.checked==='boolean'?t.checked:null,
          trusted:e.isTrusted,at:performance.now(),x:e.clientX,y:e.clientY});
    },true);return true})()""")
    def snap(name):thermal();return hw.shot(c,out,name,*vp,diag)
    d.click('#load-sample');d.click('#guide-toggle')
    initial=safe();draft='隔离补验：这段草稿未发送，三态不应改变我的文字'
    d.input('#a2-guide-text',draft)
    baseline=hash_state(safe()['guide']['graph'])
    p={'schema':SCHEMA,'syntheticDraft':draft,'initialGuideGraphSHA256':baseline,'guideForms':{},'layerSwitches':{}}
    for form in ('solid','hologram','icon'):
        d.click('#a2-guide-form-'+form)
        q=d.wait(lambda:a if (a:=safe())['guideModel']['last'] and a['guideModel']['last']['form']==form and a['guideModel']['last']['settled'] and
                  a['guideModel']['requested']==form and a['guide']['guide']['appearance']==form else None,
                  'renderer form '+form)
        q=snap('guide-form-'+form)
        obj=identity(q);need(obj['draft']==draft,'draft lost')
        p['guideForms'][form]={'identity':obj,'idHash':hash_state(obj),'appearance':q['guide']['guide']['appearance'],
                               'model':source_figure(q),'graph':q['guide']['graph'],'graphSHA256':hash_state(q['guide']['graph'])}
    d.click('#a2-guide-close')
    d.object_pick('G-AI','galaxy');d.object_pick('P-ML-01','surface');d.control('show','camera','street')
    def layer(which,value,label):
        if d.js("document.querySelector('#control-panel').hidden"):d.click('#control-toggle')
        d.click('[data-a2-tab="show"]')
        selector='input[data-a2-intent="layers"][data-a2-value="'+which+'"]'
        current=d.js("document.querySelector("+json.dumps(selector)+").checked")
        need(current is not value,('requested switch already true',label))
        d.click(selector)
        d.wait(lambda:d.js("document.querySelector("+json.dumps(selector)+").checked")==value,'actual switch '+label)
        d.click('[data-a2-control="close"]')
        q=safe();mapping={'navigation':'free','knowledge':'formal','route':'study'}
        need(q['layers'][mapping[which]] is value and q['relation']['layerVisibility'][mapping[which]] is value,'layer state differs')
        s={'layers':q['layers'],'relation':q['relation'],'camera':q['camera']}
        p['layerSwitches'][label]={'state':s,'hash':hash_state(s),'kinds':known_kinds(q)}
    layer('knowledge',False,'formal-off');layer('knowledge',True,'formal-on')
    d.click('#preview-jump');layer('navigation',False,'free-off');layer('navigation',True,'free-on')
    # Enable, disable, then re-enable the numbered relation while not focused.
    # The actual route geometry appears only upon entering a learning goal.
    layer('route',True,'study-on');layer('route',False,'study-off')
    # Ensure pending suggestion is genuinely displayed before entering focus; do not confirm.
    d.click('#guide-toggle');d.say('创建机器学习星球')
    proposal=safe()['guide']['activeProposal'];need(proposal and proposal['suggestionId'] and proposal['mode']=='planet','no single planet proposal')
    # The confirmed existing planet is reused, never a learning or reward write.
    # Its unselected candidates automatically create a separate core suggestion/bubble.
    d.click('#a2-guide-confirm')
    receipt=safe()['guide']['latestReceipt'];need(receipt and receipt['unselected'],'candidate suggestion not produced')
    d.click('#a2-guide-close')
    q=safe();candidate=next((x for x in q['guide']['suggestions'] if x['status']=='active' and x['source']['kind']=='isolated-candidates'),None)
    need(candidate and q['guide']['bubble'] and q['guide']['bubble']['id']==candidate['id'],'suggestion bubble not observed')
    p['suggestion']={'id':candidate['id'],'proposal':candidate['proposalId'],'notAuthorized':True,'originalReceipt':receipt['id']}
    def audited():
        q=safe();s=compact(q)
        return {'state':s,'combinedHash':hash_state(s),'formalFingerprint':c.js('a2.fingerprints()')}
    p['journey']={'before':audited()}
    d.click('#control-toggle');d.click('[data-a2-tab="show"]');d.click('input[data-a2-intent="focus"]')
    d.wait(lambda:safe()['study']=='exam-review','actual focus')
    during=safe();need(during['guide']['bubble'] is None and during['guide']['focused'],'bubble in exam focus')
    need(d.js("document.querySelector('#a2-guide-bubble').hidden"),'hidden bubble DOM not proved')
    snap('exam-focus-three-layers')
    p['journey']['during']=audited()
    d.click('#back');d.scene('surface');p['journey']['after']=audited()
    # The learning-route layer is restored as false by real navigation history; record actual draw state.
    q=safe();s={'layers':q['layers'],'relation':q['relation'],'camera':q['camera']}
    p['layerSwitches']['study-restored-off']={'state':s,'hash':hash_state(s),'kinds':known_kinds(q)}
    need(q['layers']['study'] is False,'study flag not restored')
    d.click('#guide-toggle');d.click('#a2-guide-suggestions')
    sid=candidate['id'];d.wait(lambda:d.js("!!document.querySelector('[data-guide-suggestion-id="+sid+"]')"),'core suggestion persisted')
    p['afterCoreSuggestionDOM']=d.js("""[...document.querySelectorAll('[data-guide-suggestion-id]')].map(e=>({id:e.dataset.guideSuggestionId,status:e.dataset.guideStatus}))""")
    p['trustedClicks']=c.js('window.__a2EvidenceClicks')
    diag['supplement']=p
    return {'interactionSupplement':True,'screenCount':len(diag['images'])}

def one(args):
    # Use the same existing safe, scoped capture harness. Only the review callback is
    # replaced in this Python process; the served HTML, JS, CSS and assets are untouched.
    import advanced_review
    advanced_review.advanced=short_session
    data=hw.run(SimpleNamespace(out=args.out,group='review',backend='webgpu',size=[1366,768],chrome=args.chrome))
    # hw.run has already closed its dedicated browser, watcher and loopback server.
    summary=verify_receipt(data);p=Path(args.out)/'supplement-check.json';hw.dump(p,summary)
    return summary
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',required=True)
    ap.add_argument('--chrome',default=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
    ap.add_argument('--verify',action='store_true')
    args=ap.parse_args()
    if args.verify:
        print(json.dumps(verify_receipt(json.loads((Path(args.out)/'capture.json').read_text(encoding='utf-8'))),ensure_ascii=False))
    else:print(json.dumps(one(args),ensure_ascii=False))
