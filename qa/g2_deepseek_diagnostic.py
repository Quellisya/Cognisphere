"""Authorized G2 continuation from run03; synthetic official DeepSeek only.
No replay of passed scenarios. Real response values pass unchanged to production.
Capture the rejected structured topology and actual C3 validation results only.
"""
import argparse,json,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from uuid import uuid4
from time import monotonic,sleep
import g2_deepseek_authorized as gold
from b1_workspace_api import ok,status,body,save
from c3_approval_api import full

ROOT=gold.ROOT;BASE=gold.OUT;G=gold.G;A=gold.A;D=gold.D;CH=gold.CH
TOTAL=28;EXPECTED_PRIOR=17

def configure_diagnostics():
    added=r'''
def only(v,keys):
    return {k:v[k] for k in keys if k in v} if isinstance(v,dict) else {'invalidType':type(v).__name__}
def topology(msg):
    ret=[]
    for call in msg.get('tool_calls',[]) or []:
        try:
            f=call['function'];name=f.get('name');raw=f.get('arguments');args=json.loads(raw)
            out={'tool':name,'argumentKeys':sorted(args),'argumentSha256':digest(raw)}
            if name=='analyze_candidates':
                out['items']=[]
                for v in args.get('items',[]) or []:
                    x=only(v,('id','kind','title','level','dependsOn','sourceId','targetId'))
                    if isinstance(v,dict):x['keys']=sorted(v);x['evidence']=[only(e,('noteId','sourceVersion','offset','length')) for e in v.get('evidence',[]) or []]
                    out['items'].append(x)
            elif name=='propose_changes':
                out['operations']=[]
                for v in args.get('operations',[]) or []:
                    x=only(v,('id','kind','action','dependsOn'))
                    if isinstance(v,dict):
                        x['keys']=sorted(v);x['relation']=only(v.get('relation'),('id','node','target','kind')) if v.get('relation') else None
                        e=v.get('evidence');x['evidence']=only(e,('id','relationId','noteId','sourceVersion','offset','length','method','originIds','stance')) if e else None
                        if isinstance(e,dict):x['evidence']['keys']=sorted(e)
                    out['operations'].append(x)
            ret.append(out)
        except (TypeError,ValueError,KeyError,AttributeError) as ex:ret.append({'unparseable':type(ex).__name__})
    return ret
'''
    prefix='def factory(original):'
    assert gold.DRIVER.count(prefix)==1
    driver=gold.DRIVER.replace(prefix,added+'\n'+prefix)
    target="if valid:row.update(usage={'prompt_tokens':ni,'completion_tokens':no},peakCostMicroYuan=ni*2+no*8)"
    assert driver.count(target)==1
    driver=driver.replace(target,"row['toolArgumentTopology']=topology(msg)\n                "+target)
    validation=r'''
import c3_changes
_real_build=c3_changes.Service.build
def record_actual_build(self,root,db,p):
    value=_real_build(self,root,db,p)
    if p.get('origin')=='native':
        view=value[0];items=view.get('items',[])
        record={'proposalId':p.get('proposalId'),'blocking':view.get('blocking',[]),'items':[only(i,('id','kind','action','allowed','issue','dependsOn')) for i in items]}
        with lock:
            path=LOG.with_name('c3-actual-validation.json');arr=json.loads(path.read_text('utf8')) if path.exists() else [];arr.append(record);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(arr,ensure_ascii=False,indent=2),'utf8');tmp.replace(path)
    return value
c3_changes.Service.build=record_actual_build
'''
    assert driver.count('uvicorn.run(')==1
    gold.DRIVER=driver.replace('uvicorn.run(',validation+'\nuvicorn.run(')
    compile(gold.DRIVER,'diagnostic guard','exec')

def previous(output):
    runs=[];rows=[];link=None
    for i in range(1,4):
        path=BASE/f'real-deepseek-run0{i}';u=path/'real-provider-usage.json';s=path/'real-provider-scenarios.json'
        a=gold.read_metrics(u);b=json.loads(s.read_text('utf8'))
        if a.get('stopped') or b.get('actualDispatchAttempts')!=len(a['records']) or b.get('model')!=gold.MODEL or b.get('endpoint')!=gold.ENDPOINT or any(x.get('status')!='received' or type(x.get('peakCostMicroYuan')) is not int for x in a['records']):raise SystemExit('Prior usage invalid; fail closed')
        if link and (b.get('priorRun',{}).get('usageSha256')!=link['usageSha256'] or b.get('priorRun',{}).get('scenarioSha256')!=link['scenarioSha256']):raise SystemExit('Prior chained ledger mismatch')
        link=dict(run=path.name,usageSha256=sha256(u.read_bytes()).hexdigest(),scenarioSha256=sha256(s.read_bytes()).hexdigest());runs.append(link);rows.extend(a['records'])
    cost=sum(x['peakCostMicroYuan'] for x in rows)
    if len(rows)!=EXPECTED_PRIOR or cost!=93818:raise SystemExit('Cumulative authorized checkpoint differs; no dispatch')
    return runs,rows,cost

def main():
    p=argparse.ArgumentParser();p.add_argument('--approved',action='store_true');p.add_argument('--output',required=True);args=p.parse_args()
    if not args.approved:raise SystemExit('No separate authorization')
    output=Path(args.output).resolve()
    if not output.is_relative_to(BASE.resolve()) or output.exists():raise SystemExit('New isolated evidence directory only')
    prior,prior_rows,prior_cost=previous(output);remaining=TOTAL-len(prior_rows)
    if remaining!=11:raise SystemExit('Unexpected continuation call cap')
    configure_diagnostics();output.mkdir();metrics=output/'real-provider-usage.json';result=output/'real-provider-scenarios.json'
    key=gold.user_key();marks=[];failures=[];stage='startup';fatal=None
    def mark(step,**kwargs):
        marks.append(dict(step=step,**kwargs));(output/'observations.json').write_text(json.dumps(marks,ensure_ascii=False,indent=2),'utf8');print(step,flush=True)
    def refused(step,reason):failures.append(dict(stage=step,reason=reason));mark(step+'_not_passed',reason=reason,notAcceptedAsPass=True)
    try:
      with TemporaryDirectory(prefix='g2-real-diagnostics-') as tmp:
        base=Path(tmp);home=base/'settings';home.mkdir();ws=base/'synthetic';path={'path':str(ws)}
        with gold.production(home,metrics,remaining,prior_cost) as c:
            def post(route,**kwargs):return c.post(route,json={**path,**kwargs})
            def get(route,**kwargs):return ok(c.get(route,params={**path,**kwargs}))
            def count():return len(gold.read_metrics(metrics)['records'])
            def call(**kwargs):gold.ensure_live(metrics,remaining);return post(G+'/chat',allowPaid=True,**kwargs)
            ok(post('/api/workspace',name='G2 DeepSeek diagnostic synthetic'));ok(c.get('/api/session',params={'zone':'UTC'}))
            g=body('G2 合成计算机系统');old=body('G2 既有知识行星',g['id'],'天体',celestial='行星');planet=body('G2 新CSAPP',g['id'],'天体',celestial='行星');ok(save(c,ws,[g,old,planet]))
            def note(title,content):
                n=ok(c.post('/api/v1/capture',params=path,headers={'Idempotency-Key':str(uuid4())},json=dict(body='# '+title+'\n'+content,source='G2 synthetic original '+title)))
                pre=ok(post('/api/v2/surface/place-preview',planetId=old['id'],noteId=n['id']));ok(post('/api/v2/surface/place',planetId=old['id'],noteId=n['id'],previewToken=pre['previewToken']));return n
            locality=note('局部性','合成证据：处理器缓存依赖空间局部性。')
            cache1=note('缓存','合成处理器缓存：映射块到组；不是网络缓存。')
            cache2=note('缓存','合成网页缓存：保存浏览器资源；不是处理器高速缓存。')
            vm=note('虚拟内存依据','合成原始说明：虚拟页映射到物理页，独立于两种缓存。')
            false=note('错误类比反例','合成反例：地址翻译与缓存都用位置；但页表映射不是缓存替换，两者不可等价。')
            def span(n):return dict(noteId=n['id'],sourceVersion=n['expected_version'],offset=0,length=len(n['body']))
            def scope(ns):return ok(post(G+'/scopes',label='G2 synthetic explicit parent',galaxyIds=[g['id']],noteIds=[n['id'] for n in ns],maxCalls=25,maxInputChars=400000))
            ok(c.put(G+'/settings',json={**path,'mode':'online','address':gold.ENDPOINT,'model':gold.MODEL,'key':key}))
            stage='native_probe_only';before=full(ws);native=ok(post(G+'/test',kind='native-tools',allowPaid=True));assert native['status']=='supported' and full(ws)==before
            mark(stage,actualCalls=count(),ordinaryConnectionAlreadyVerifiedInPriorRuns=True,unchangedBusiness=True)
            def rows(t):return [dict(id=x['id'],title=x['title'],kind=x['kind'],reason=x.get('reason'),status=x['status'],branchId=x.get('branchId'),dependsOn=x['dependsOn'],matchIds=[m['noteId'] for m in x['matches']],evidence=[{k:e.get(k) for k in ('noteId','sourceVersion','offset','length')} for e in x['evidence']],sourceId=x.get('sourceId'),targetId=x.get('targetId')) for x in t.get('items',[])]
            def analysis(sc,mode,branches):
                cfg=dict(scopeId=sc['id'],skillId='builtin:analysis',skillVersion=1,prompt='只返回真实候选与依赖及确切给定原始依据片段；正式变更必须审批。',mode=mode,galaxyId=g['id'],planetId=planet['id'],maxConcurrent=1,maxCalls=6,maxInputChars=100000,maxOutputTokens=12000,maxFeeCents=24,timeoutSeconds=60,allowPaid=True,branches=branches)
                pr=ok(post(A+'/preview',**cfg));gold.ensure_live(metrics,remaining);t=ok(post(A+'/start',previewToken=pr['previewToken']));deadline=monotonic()+140
                while t['status']=='running' and monotonic()<deadline:sleep(.4);t=get(A+'/tasks/'+t['id'])
                return cfg,t
            def task_observation(step,t,baseline):
                mark(step,taskId=t['id'],status=t['status'],missing=t.get('missing',[]),branches=[{k:b.get(k) for k in ('id','label','status','reason','candidateIds')} for b in t['branches']],items=rows(t),exactBusinessPreimage=full(ws)==baseline)
                assert full(ws)==baseline and t['status'] in ('ready','partial','failed')
                if gold.read_metrics(metrics)['stopped']:raise RuntimeError('Actual transport/usage failure; stop all calls')
            stage='c5_ambiguity_retry';sc=scope([cache1,cache2,vm]);before=full(ws)
            cache_span=span(cache1);vm_span=span(vm);compact=lambda x:json.dumps(x,ensure_ascii=False,separators=(',',':'))
            mark('c5_authorized_source_pointers',cache=cache_span,secondSameNameNoteId=cache2['id'],independent=vm_span)
            branches=[dict(id='cache',label='两同名缓存歧义',query='请保留两个候选结构：id cache, kind knowledge,title 缓存；id mapping, kind knowledge,title 直接映射操作,dependsOn [cache]。两个候选均引用这个完整授权span，不自行重算长度或绑定真实笔记：'+compact(cache_span),fragments=[cache_span]),dict(id='vm',label='独立虚拟内存',query='仅输出一个 kind knowledge, title 虚拟内存 的独立候选，依赖空。引用完整给定span：'+compact(vm_span),fragments=[vm_span])]
            cfg,t=analysis(sc,'chapters',branches);task_observation('c5_observed',t,before)
            cache_items=[x for x in t['items'] if x['status']=='ambiguous' and {m['noteId'] for m in x['matches']}=={cache1['id'],cache2['id']}];deps=[x for x in t['items'] if x['status']=='blocked' and '直接映射' in x['title'] and any(z['id'] in x['dependsOn'] for z in cache_items)]
            vms=[x for x in t['items'] if x['kind']=='knowledge' and x['status']=='candidate' and '虚拟内存' in x['title'] and not x['dependsOn'] and vm['id'] in {e['noteId'] for e in x['evidence']}]
            if len(vms)==1:
                hand=ok(post(A+'/tasks/'+t['id']+'/domain-preview',version=t['version'],selected=[vms[0]['id']]));assert full(ws)==before
                if hand['blocking']:refused('c5_independent','Actual independent candidate blocked in formal approval: '+json.dumps(hand['blocking'],ensure_ascii=False))
                else:
                    receipt=ok(post(D+'/'+hand['proposalId']+'/confirm',version=hand['version'],requestKey=str(uuid4())));assert len(receipt['createdKnowledge'])==1
                    mark('c5_independent',taskId=t['id'],candidateId=vms[0]['id'],receipt=receipt['changeId'],created=receipt['createdKnowledge'],otherBranchesNotSelected=True)
            else:refused('c5_independent','No single eligible actual independent source-backed VM candidate')
            if len(cache_items)==len(deps)==1:
                # Real user selects the first previously supplied original ID;
                # the actual dependent state must change only through resolution.
                fresh=get(A+'/tasks/'+t['id']);r=ok(post(A+'/tasks/'+t['id']+'/resolve',version=fresh['version'],itemId=cache_items[0]['id'],noteId=cache1['id']));after=next(x for x in r['items'] if x['id']==deps[0]['id']);assert after['status']=='candidate'
                mark('c5_ambiguity',matches=[m['noteId'] for m in cache_items[0]['matches']],blockedDependentId=deps[0]['id'],resolvedStableNote=cache1['id'],dependentStatus=after['status'])
            else:refused('c5_ambiguity','Actual two-stable-ID ambiguity and blocked dependent not jointly returned; no unsafe cache confirmation')
            stage='c3_relation_retry';s=scope([cache1,locality]);ok(post(CH+'/scope-grant',scopeId=s['id'],actions=['relation'],allowed=True));before=full(ws)
            proof=span(locality);draft={'title':'合成局部性依赖','operations':[{'id':'edge','kind':'relation','action':'create','reason':'给出处理器缓存对局部性的候选依赖，尚需用户确认','relation':{'node':cache1['id'],'target':locality['id'],'kind':'依赖'}},{'id':'proof','kind':'evidence','action':'attach','reason':'授权原文的确切跨度，仅候选','dependsOn':['edge'],'evidence':{'relationId':'edge',**proof,'claim':'处理器缓存依赖空间局部性','conditions':'限合成示例','method':'original','originIds':[],'stance':'support'}}]}
            mark('c3_authorized_contract',node=cache1['id'],target=locality['id'],source=proof)
            r=call(prompt='请仅使用 propose_changes 原生工具，按以下实际授权对象和合法字段草拟。不要给新 relation/evidence 填自身 id；只 operation.id 为 edge/proof；不要执行正式写：'+compact(draft),scopeId=s['id'],skillId='builtin:domain',skillVersion=1,proposalMode=True)
            assert full(ws)==before
            if r.status_code==200:
                v=ok(r);p1=v['proposal'];assert v['toolReceipt']['writesPerformed']==0 and v['followup'];ok(post(CH+'/'+p1['proposalId']+'/cancel',version=p1['version']));assert full(ws)==before
                mark(stage,proposalId=p1['proposalId'],matchedNativeFollowup=True,cancelled=True,exactBusinessPreimage=True)
            elif r.status_code in (403,422) and not gold.read_metrics(metrics)['stopped']:
                detail=r.json().get('detail');mark('c3_actual_production_refusal',status=r.status_code,detail=detail,exactBusinessPreimage=True);refused(stage,'Actual native candidate was rejected; no unsafe change or cancellation pretending')
            else:ok(r)
            stage='wrong_analogy_missing_source';s=scope([false]);before=full(ws);sp=span(false)
            br=dict(id='analogy',label='错误类比反例',query='返回知识候选 address-translation（地址翻译）与 cache-replace（缓存替换）及 analogy 候选 contrast（两者不可等价）；该类比的 sourceId 和 targetId 指两个候选 id。每项使用授权的完整span：'+compact(sp),fragments=[sp])
            cfg,t=analysis(s,'analogy',[br]);task_observation('wrong_analogy_observed',t,before)
            analogies=[x for x in t['items'] if x['kind'] in ('relation','analogy') and x.get('sourceId') and x.get('targetId') and false['id'] in {e['noteId'] for e in x['evidence']}]
            missing={**cfg,'branches':[dict(id='missing',label='不存在原文',query='不能访问虚构原文',fragments=[{**sp,'noteId':str(uuid4())}])]}
            n=count();status(post(A+'/preview',**missing),403);assert count()==n and full(ws)==before
            mark('missing_source',rejected403=True,dispatchAttempts=0,exactBusinessPreimage=True)
            if analogies:mark('wrong_analogy',candidateKinds=[x['kind'] for x in analogies],candidateReasons=[x['reason'] for x in analogies],sourceBacked=True,allRemainUnapproved=True)
            else:refused('wrong_analogy','Actual source-backed distinction/analogy not returned; remains unconfirmed')
            stage='clarification';before=full(ws);one=ok(call(prompt='我想学注意力。这个词可能指心理学或机器学习，若上下文不足请先问我明确是哪一种，不创建任何实体。'));two=ok(call(prompt='明确补充：我指 Transformer 的机器学习注意力，不是心理学；请给出简短区别，只讨论不创建。'));assert full(ws)==before
            asked=('？' in one['reply'] or '?' in one['reply']);mark(stage,firstQuestion=asked,firstReplySnippet=one['reply'][:240],secondReplySnippet=two['reply'][:240],firstHash=gold.stable(one['reply']),secondHash=gold.stable(two['reply']),exactBusinessPreimage=True)
            if not asked:refused(stage,'Actual ambiguous prompt received no explicit clarifying question')
            stage='complete'
    except Exception as e:
        fatal={'stage':stage,'type':type(e).__name__,'details':str(e).replace(key,'[REDACTED]').replace(str(base) if 'base' in locals() else '[ISOLATED_PATH]','[ISOLATED_PATH]')[:600]};print('G2 stopped: '+stage,flush=True)
    finally:
        rs=gold.read_metrics(metrics)['records'];all_rows=[*prior_rows,*rs]
        result.write_text(json.dumps(dict(model=gold.MODEL,endpoint=gold.ENDPOINT,priorRuns=prior,authorizedMaxCalls=TOTAL,priorDispatchAttempts=len(prior_rows),actualDispatchAttempts=len(rs),cumulativeDispatchAttempts=len(all_rows),cumulativeKnownPeakMicroYuan=sum(v.get('peakCostMicroYuan',0) for v in all_rows),cumulativeReservedMicroYuan=sum(v.get('peakCostMicroYuan',v['peakReservationMicroYuan']) for v in all_rows),knownInputTokens=sum((v.get('usage') or {}).get('prompt_tokens',0) for v in all_rows),knownOutputTokens=sum((v.get('usage') or {}).get('completion_tokens',0) for v in all_rows),marks=marks,semanticFailures=failures,failure=fatal,noRealPersonalData=True),ensure_ascii=False,indent=2),'utf8')
    if fatal or failures:raise SystemExit(2)

if __name__=='__main__':main()
