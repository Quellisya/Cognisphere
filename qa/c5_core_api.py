"""Synthetic native provider smoke; no personal data or external API."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread
from time import sleep,monotonic
import json
from b1_workspace_api import service,ok,status,body,save
from c3_approval_api import full
from b3_layout_api import fixture_assessment

G='/api/v2/guide'; A='/api/v2/analysis';D='/api/v2/domain'
class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        r=json.loads(self.rfile.read(int(self.headers['Content-Length'])));self.server.calls.append(r)
        if r.get('tools'):
            name=r['tools'][0]['function']['name']
            if name=='cognisphere_connection_probe':out={'challenge':'cognisphere-c1-probe'}
            else:
                assert name=='analyze_candidates'
                data=json.loads(r['messages'][1]['content']);bid=data['branch']['id'];f=data['fragments'][0]
                evidence=[{k:f[k] for k in ('noteId','sourceVersion','offset','length')}]
                def item(id,title,dep=[]):return dict(id=id,title=title,kind='knowledge',reason='合成片段候选',dependsOn=dep,evidence=evidence)
                if bid=='slow':sleep(2.2)
                out={'items':[item('cache','缓存'),item('operation','映射操作',['cache'])]} if bid=='cache' else {'items':[item('vm','虚拟内存')]}
            m={'tool_calls':[{'id':'native-'+str(len(self.server.calls)),'type':'function','function':{'name':name,'arguments':json.dumps(out,ensure_ascii=False)}}]}
        else:
            receipt=json.loads(r['messages'][-1]['content']);assert receipt['tool']=='analyze_candidates' and receipt['writesPerformed']==0
            assert r['messages'][-1]['tool_call_id']==r['messages'][-2]['tool_calls'][0]['id']
            m={'content':'候选已返回，等待人工审批'}
        if r.get('model')=='synthetic-unsupported':m={'content':'ordinary JSON, not native tools'}
        raw=json.dumps({'choices':[{'message':m}],'usage':{'completion_tokens':50}},ensure_ascii=False).encode()
        try:self.send_response(200);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        except OSError:pass

def main():
    provider=ThreadingHTTPServer(('127.0.0.1',0),Provider);provider.calls=[]
    Thread(target=provider.serve_forever,daemon=True).start()
    try:
        with TemporaryDirectory(prefix='c5-core-') as tmp:
            folder=Path(tmp);ws=folder/'workspace';home=folder/'state';p={'path':str(ws)}
            with service(home) as c:
                ok(c.post('/api/workspace',json={**p,'name':'C5 隔离合成'}))
                g=body('计算机');planet=body('CSAPP',g['id'],'天体',celestial='行星')
                ok(save(c,ws,[g,planet]))
                def note(title,contents):
                    n=ok(c.post('/api/v1/capture',params=p,headers={'Idempotency-Key':str(uuid4())},json={'body':'# '+title+'\n'+contents,'source':contents+'.md'}))
                    pre=ok(c.post('/api/v2/surface/place-preview',json={**p,'planetId':planet['id'],'noteId':n['id']}))
                    ok(c.post('/api/v2/surface/place',json={**p,'planetId':planet['id'],'noteId':n['id'],'previewToken':pre['previewToken']}))
                    return n
                n=note('缓存','CACHE_ONE');n2=note('缓存','CACHE_TWO');src=note('章节依据','VM_SOURCE')
                ok(c.put(G+'/settings',json={**p,'mode':'local','endpoint':f'http://127.0.0.1:{provider.server_port}/v1','model':'synthetic-C5'}))
                assert ok(c.post(G+'/test',json={**p,'kind':'native-tools'}))['status']=='supported'
                scope=ok(c.post(G+'/scopes',json={**p,'label':'C5 owner','galaxyIds':[g['id']],'noteIds':[n['id'],n2['id'],src['id']],'maxCalls':20,'maxInputChars':300000}))
                def span(v):return dict(noteId=v['id'],sourceVersion=v['expected_version'],offset=0,length=len(v['body']))
                request={**p,'scopeId':scope['id'],'skillId':'builtin:analysis','skillVersion':1,'prompt':'分析合成片段','mode':'chapters','galaxyId':g['id'],'planetId':planet['id'],'maxConcurrent':2,'maxCalls':8,'maxInputChars':120000,'maxOutputTokens':8000,'timeoutSeconds':1,'allowPaid':False,'branches':[{'id':'cache','label':'缓存章节','query':'CACHE','fragments':[span(n)]},{'id':'vm','label':'内存章节','query':'VM','model':'synthetic-second','fragments':[span(src)]},{'id':'slow','label':'超时章','query':'SLOW','fragments':[span(n2)]}]}
                # Same original source, actual synthetic historical review and real
                # plan budgets. Recommendations do not change business records.
                # Confirm actual managed dependency edges, not fabricated
                # planner requirements. Distinct same-name note identities.
                def edge(uid,target,source):
                    e=dict(id=uid,kind='relation',action='create',reason='合成前置',relation=dict(node=n['id'],target=target['id'],kind='依赖'))
                    proof=dict(id=uid+'-proof',kind='evidence',action='attach',reason='合成独立来源',evidence=dict(relationId=uid,noteId=source['id'],sourceVersion=source['expected_version'],offset=0,length=len(source['body']),claim='合成前置依赖 '+uid,conditions='隔离测试'))
                    return [e,proof]
                c3plan=ok(c.post('/api/v2/changes/preview',json={**p,'title':'合成实际前置依赖','operations':edge('edge-1',src,n)+edge('edge-2',n2,src)}))
                assert not c3plan['blocking'],c3plan
                ok(c.post('/api/v2/changes/'+c3plan['proposalId']+'/confirm',json={**p,'version':c3plan['version'],'requestKey':str(uuid4())}))
                graph=ok(c.get('/api/v2/changes/relations',params=p))['relations'];assert len(graph)==2 and all(x['status']=='confirmed' for x in graph)
                plots=ok(c.get('/api/v2/surface',params={**p,'planetId':planet['id']}))['plots'];placed={x['noteId']:x for x in plots}
                fixture_assessment(c,ws,planet['id'],'独立')
                checkpoint=full(ws);rec=ok(c.post(A+'/preview',json=request))['recommendation']
                assert rec['prerequisiteGaps']==2 and rec['verifiedUnits']==0 and rec['domainVerifiedUnits']==1 and full(ws)==checkpoint,rec
                fixture_assessment(c,ws,placed[src['id']]['knowledgeId'],'独立')
                checkpoint=full(ws);rec=ok(c.post(A+'/preview',json=request))['recommendation']
                assert rec['prerequisiteGaps']==1 and rec['verifiedUnits']==1 and rec['domainVerifiedUnits']==1 and full(ws)==checkpoint,rec
                fixture_assessment(c,ws,placed[n2['id']]['id'],'独立')
                checkpoint=full(ws);rec=ok(c.post(A+'/preview',json=request))['recommendation']
                assert rec['prerequisiteGaps']==0 and rec['verifiedUnits']==2 and rec['domainVerifiedUnits']==1 and full(ws)==checkpoint,rec
                schedule=ok(c.get('/api/v1/planner',params=p))
                schedule['budget']=2;ok(c.put('/api/v1/planner',params=p,json=schedule))
                low_before=full(ws);low=ok(c.post(A+'/preview',json=request))['recommendation']
                assert low['direction']=='consolidate' and low['reviewDue']==3 and low['remainingMinutes']==2 and full(ws)==low_before,low
                schedule=ok(c.get('/api/v1/planner',params=p));schedule['budget']=60;ok(c.put('/api/v1/planner',params=p,json=schedule))
                before=full(ws);pre=ok(c.post(A+'/preview',json=request))
                assert pre['recommendation']['direction']=='expand' and pre['recommendation']['reviewDue']==3 and pre['recommendation']['remainingMinutes']==60,pre
                assert len(provider.calls)==1 and full(ws)==before and pre['branches'][0]['fragments'][0]['excerpt']==n['body']
                task=ok(c.post(A+'/start',json={**p,'previewToken':pre['previewToken']}));tid=task['id']
                end=monotonic()+12
                while task['status']=='running' and monotonic()<end:
                    sleep(.1);task=ok(c.get(A+'/tasks/'+tid,params=p))
                assert task['status']=='partial',task
                by={i['title']:i for i in task['items']};assert by['缓存']['status']=='ambiguous' and len(by['缓存']['matches'])==2
                assert by['映射操作']['status']=='blocked' and by['虚拟内存']['status']=='candidate' and full(ws)==before,task
                assert task['branches'][2]['status']=='timeout' and task['usage']['calls']==6,task
                child=task['branches'][0]['scopeId'];status(c.post('/api/v2/changes/scope-grant',json={**p,'scopeId':child,'actions':['domain'],'allowed':True}),403)
                hand=A+'/tasks/'+tid+'/domain-preview';status(c.post(hand,json={**p,'version':task['version'],'selected':[by['映射操作']['id']]}),409)
                plan=ok(c.post(hand,json={**p,'version':task['version'],'selected':[by['虚拟内存']['id']]}));assert not plan['blocking'] and full(ws)==before,plan
                receipt=ok(c.post(D+'/'+plan['proposalId']+'/confirm',json={**p,'version':plan['version'],'requestKey':str(uuid4())}));assert len(receipt['createdKnowledge'])==1
                task=ok(c.get(A+'/tasks/'+tid,params=p));assert task['receipts'][0]['changeId']==receipt['changeId'] and next(i for i in task['items'] if i['title']=='虚拟内存')['status']=='applied',task
                cache=next(i for i in task['items'] if i['title']=='缓存');task=ok(c.post(A+'/tasks/'+tid+'/resolve',json={**p,'version':task['version'],'itemId':cache['id'],'noteId':n['id']}))
                by={i['title']:i for i in task['items']};assert by['缓存']['binding']==n['id'] and by['映射操作']['status']=='candidate'
                plan=ok(c.post(hand,json={**p,'version':task['version'],'selected':[by['缓存']['id'],by['映射操作']['id']]}))
                ok(c.post(G+'/scopes/'+scope['id']+'/cancel',json=p));snapshot=full(ws)
                status(c.post(D+'/'+plan['proposalId']+'/confirm',json={**p,'version':plan['version'],'requestKey':str(uuid4())}),409)
                assert full(ws)==snapshot
                task=ok(c.get(A+'/tasks/'+tid,params=p));assert task['status']=='invalidated' and task['items']==[] and task['receipts']
                assert all('CACHE_TWO' not in json.dumps(call,ensure_ascii=False) for call in provider.calls if call.get('model')=='synthetic-second')
                scope2=ok(c.post(G+'/scopes',json={**p,'label':'unsupported model negative','galaxyIds':[g['id']],'noteIds':[src['id']],'maxCalls':4,'maxInputChars':50000}))
                request2={**request,'scopeId':scope2['id'],'maxCalls':3,'maxConcurrent':1,'maxInputChars':50000,'branches':[{'id':'bad','label':'不支持工具','query':'BAD','model':'synthetic-unsupported','fragments':[span(src)]}]}
                pre2=ok(c.post(A+'/preview',json=request2));assert pre2['branches'][0]['nativeProbeRequired']
                snapshot=full(ws);count=len(provider.calls);bad=ok(c.post(A+'/start',json={**p,'previewToken':pre2['previewToken']}))
                expires=monotonic()+8
                while bad['status']=='running' and monotonic()<expires:
                    sleep(.1);bad=ok(c.get(A+'/tasks/'+bad['id'],params=p))
                assert bad['status']=='failed' and bad['usage']['calls']==1 and len(provider.calls)==count+1 and 'VM_SOURCE' not in json.dumps(provider.calls[-1],ensure_ascii=False) and full(ws)==snapshot,bad
                assert task['provenance'] and all(set(e)=={'noteId','sourceVersion','offset','length'} for item in task['provenance'] for e in item['evidence'])
                checkpoint=next((home/'analysis-checkpoints').glob('*.json')).read_text('utf8')
                assert 'CACHE_ONE' not in checkpoint and 'VM_SOURCE' not in checkpoint and '合成片段候选' not in checkpoint
            # Actual same-host restart: no old task/formal permission revived.
            with service(home) as c:
                old=ok(c.get(A+'/tasks/'+tid,params=p));assert old['status']=='invalidated' and old['items']==[] and old['provenance']
                pointer=next(x for x in old['provenance'] if any(e['noteId']==src['id'] for e in x['evidence']))
                ref=next(e for e in pointer['evidence'] if e['noteId']==src['id'])
                request_evidence={**p,'itemId':pointer['itemId'],**ref}
                target=A+'/tasks/'+tid+'/evidence'
                status(c.post(target,json={**request_evidence,'scopeId':scope['id']}),403)
                fresh=ok(c.post(G+'/scopes',json={**p,'label':'重新明确查阅原始指针','galaxyIds':[g['id']],'noteIds':[src['id']],'maxCalls':2,'maxInputChars':10000}))
                scoped={**request_evidence,'scopeId':fresh['id']};null=full(ws)
                assert ok(c.post(target,json=scoped))['excerpt']==src['body'] and full(ws)==null
                rev=ok(c.get('/api/v1/structure',params=p))['revision']
                ok(c.post('/api/v1/capture',params=p,headers={'Idempotency-Key':str(uuid4()),'X-Revision':str(rev)},json={'id':src['id'],'body':src['body']+' replacement','source':src['source'],'expected_version':src['expected_version']}))
                null=full(ws);status(c.post(target,json=scoped),409);assert full(ws)==null
                print('C5 CORE PASS: native calls, timeout, ambiguity, child scope, real independent atomic C4, receipt and revoked handoff',len(provider.calls))
    finally:provider.shutdown()
if __name__=='__main__':main()
