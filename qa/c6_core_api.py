"""C6 real loopback synthetic journal, cleanup and restart semantics."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from threading import Thread
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from time import sleep,monotonic,time
from contextlib import closing
import json,sqlite3
from b1_workspace_api import service,ok,status,body,save
from c3_approval_api import full
J='/api/v2/journal';G='/api/v2/guide';D='/api/v2/domain';A='/api/v2/analysis'
class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        r=json.loads(self.rfile.read(int(self.headers['Content-Length'])));self.server.calls.append(r)
        if r.get('tools'):
            name=r['tools'][0]['function']['name']
            if name=='cognisphere_connection_probe':out={'challenge':'cognisphere-c1-probe'}
            elif name=='propose_domain':out=self.server.domain_draft
            else:
                req=json.loads(r['messages'][1]['content']);bid=req['branch']['id']
                if bid=='slow' and self.server.slow:sleep(3)
                f=req['fragments'][0]
                basis=[{k:f[k] for k in ('noteId','sourceVersion','offset','length')}]
                out={'items':[dict(id=bid,title='原始材料' if bid=='fast' else '合成 '+bid,kind='knowledge',reason='原始位置待审',evidence=basis)]}
                if bid=='fast':out['items'].append(dict(id='dependent',title='不持久的生成标题',kind='knowledge',level='operation',reason='不持久的生成原因',dependsOn=['fast'],evidence=basis))
            msg={'tool_calls':[{'id':'C6-'+str(len(self.server.calls)),'type':'function','function':{'name':name,'arguments':json.dumps(out,ensure_ascii=False)}}]}
        else:msg={'content':'合成实际回复；候选不等于完成'}
        raw=json.dumps({'choices':[{'message':msg}],'usage':{'completion_tokens':30}},ensure_ascii=False).encode()
        try:self.send_response(200);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        except OSError:pass
def main():
    provider=ThreadingHTTPServer(('127.0.0.1',0),Provider);provider.calls=[];provider.slow=True;provider.domain_draft={}
    Thread(target=provider.serve_forever,daemon=True).start()
    try:
      with TemporaryDirectory(prefix='c6-core-') as tmp:
        base=Path(tmp);home=base/'home';ws=base/'workspace';p={'path':str(ws)}
        def post(c,route,**v):
            if route==G+'/chat' and v.get('conversationId') and 'conversationVersion' not in v:v['conversationVersion']=ok(c.get(J+'/conversations/'+v['conversationId'],params=p))['conversation']['version']
            return c.post(route,json={**p,**v})
        def get(c,route,**v):return ok(c.get(route,params={**p,**v}))
        def task(c,k,i):return get(c,J+'/tasks/'+k+'/'+i)
        def scope(c,g,n):return ok(post(c,G+'/scopes',label='C6 synthetic',galaxyIds=[g['id']],noteIds=[n['id']],maxCalls=20,maxInputChars=300000))
        with service(home) as c:
            ok(post(c,'/api/workspace',name='C6 合成'));ok(c.get('/api/session',params={'zone':'UTC'}))
            g=body('计算机');planet=body('CSAPP',g['id'],'天体',celestial='行星');ok(save(c,ws,[g,planet]))
            n=ok(c.post('/api/v1/capture',params=p,headers={'Idempotency-Key':str(uuid4())},json={'body':'# 原始材料\nC6_SOURCE_POINTER','source':'synthetic.md'}))
            pl=ok(post(c,'/api/v2/surface/place-preview',planetId=planet['id'],noteId=n['id']))
            ok(post(c,'/api/v2/surface/place',planetId=planet['id'],noteId=n['id'],previewToken=pl['previewToken']))
            ok(c.put(G+'/settings',json={**p,'mode':'local','endpoint':f'http://127.0.0.1:{provider.server_port}/v1','model':'synthetic-C6'}))
            assert ok(post(c,G+'/test',kind='native-tools'))['status']=='supported'
            n2=ok(c.post('/api/v1/capture',params=p,headers={'Idempotency-Key':str(uuid4())},json={'body':'# 第二原文\nC6_SECOND_SOURCE','source':'synthetic2.md'}))
            pl2=ok(post(c,'/api/v2/surface/place-preview',planetId=planet['id'],noteId=n2['id']));ok(post(c,'/api/v2/surface/place',planetId=planet['id'],noteId=n2['id'],previewToken=pl2['previewToken']))
            initial=get(c,J+'/settings');assert initial['revision']==0
            baseline=full(ws)
            setting=ok(c.put(J+'/settings',json={**p,'expectedRevision':0,'name':'星云','style':'用清晰短句','retentionDays':None}))
            assert full(ws)==baseline and setting['name']=='星云'
            cv=ok(post(c,J+'/conversations',title='允许记录',recording='allow'));excluded=ok(post(c,J+'/conversations',title='排除记录',recording='exclude'))
            result=ok(post(c,G+'/chat',prompt='TRANSFORMER_GOAL_MARKER',conversationId=cv['id']))
            turn=result['conversationTurnId'];assert '星云' in json.dumps(provider.calls[-1],ensure_ascii=False)
            status(c.get(J+'/conversations/'+cv['id'],params=p,headers={'X-Session':''}),403)
            status(c.get(J+'/conversations/'+cv['id'],params={'path':str(base/'foreign')}),409)
            count=len(provider.calls)
            status(post(c,G+'/chat',prompt='旧列表',memories=['TRANSFORMER_GOAL_MARKER']),403)
            status(c.post('/api/chat',params=p,json={'mode':'local','endpoint':f'http://127.0.0.1:{provider.server_port}/v1','model':'synthetic-C6','prompt':'旧上下文','memories':['TRANSFORMER_GOAL_MARKER']}),403)
            assert len(provider.calls)==count
            assert 'conversationTurnId' not in ok(post(c,G+'/chat',prompt='NEVER_RETAIN_PRIVATE',conversationId=excluded['id']))
            assert get(c,J+'/conversations/'+excluded['id'])['turns']==[]
            detail=get(c,J+'/conversations/'+cv['id']);assert detail['turns'][0]['id']==turn and detail['summary'] and detail['index']
            m=ok(post(c,J+'/memories',conversationId=cv['id'],turnId=turn,kind='goal',text='TRANSFORMER_GOAL_MARKER'));m2=ok(post(c,J+'/memories',conversationId=cv['id'],turnId=turn,kind='suggestion',text='候选待复核，不是已完成'));m3=ok(post(c,J+'/memories',kind='fact',text='INDEPENDENT_KEEP'))
            assert not get(c,J+'/search',q='NEVER_RETAIN_PRIVATE')['turns']
            recall=ok(post(c,J+'/recall',query='上次定了什么，还有什么没做？'));assert recall['confirmedGoals'][0]['id']==m['id'] and recall['pendingSuggestions'][0]['id']==m2['id']
            grantreq=dict(conversationId=cv['id'],purpose='只发送指定记忆',memoryIds=[m['id']])
            gp=ok(post(c,J+'/memory-grant-preview',**grantreq));assert len(gp['items'])==1
            grant=ok(post(c,J+'/memory-grant-confirm',**grantreq,previewToken=gp['previewToken']))['grantToken']
            count=len(provider.calls);status(post(c,G+'/chat',prompt='不同用途',conversationId=cv['id'],memoryGrant=grant),403);assert len(provider.calls)==count
            ok(post(c,G+'/chat',prompt=grantreq['purpose'],conversationId=cv['id'],memoryGrant=grant));wire=json.dumps(provider.calls[-1],ensure_ascii=False)
            assert 'TRANSFORMER_GOAL_MARKER' in wire and 'INDEPENDENT_KEEP' not in wire and 'NEVER_RETAIN_PRIVATE' not in wire
            status(post(c,G+'/chat',prompt=grantreq['purpose'],conversationId=cv['id'],memoryGrant=grant),403)
            # ABA: even explicit re-enable does not revive source or destination grant.
            dest=ok(post(c,J+'/conversations',title='新目标会话',recording='allow'))
            req2={**grantreq,'conversationId':dest['id']}
            g1=ok(post(c,J+'/memory-grant-preview',**req2));tok1=ok(post(c,J+'/memory-grant-confirm',**req2,previewToken=g1['previewToken']))['grantToken']
            ok(c.put(J+'/conversations/'+cv['id'],json={**p,'recording':'exclude'}));ok(c.put(J+'/conversations/'+cv['id'],json={**p,'recording':'allow'}))
            count=len(provider.calls);status(post(c,G+'/chat',prompt=req2['purpose'],conversationId=dest['id'],memoryGrant=tok1),403);assert len(provider.calls)==count
            g2=ok(post(c,J+'/memory-grant-preview',**req2));tok2=ok(post(c,J+'/memory-grant-confirm',**req2,previewToken=g2['previewToken']))['grantToken']
            ok(c.put(J+'/conversations/'+dest['id'],json={**p,'recording':'exclude'}));ok(c.put(J+'/conversations/'+dest['id'],json={**p,'recording':'allow'}))
            status(post(c,G+'/chat',prompt=req2['purpose'],conversationId=dest['id'],memoryGrant=tok2),403);assert len(provider.calls)==count
            g3=ok(post(c,J+'/memory-grant-preview',**req2));tok3=ok(post(c,J+'/memory-grant-confirm',**req2,previewToken=g3['previewToken']))['grantToken']
            ok(post(c,G+'/chat',prompt=req2['purpose'],conversationId=dest['id'],memoryGrant=tok3));assert len(provider.calls)==count+1
            clean=ok(post(c,J+'/cleanup-preview',conversationIds=[cv['id']]))
            assert len(clean['memories'])==2 and clean['turnCount']==2 and clean['summaryCount']==2 and clean['indexCount']==2
            done=ok(post(c,J+'/cleanup-confirm',previewToken=clean['previewToken'],selectedMemoryIds=[m['id']]))
            assert done['deletedTurns']==2 and done['deletedIndexes']==2
            assert {x['id'] for x in get(c,J+'/memories')}=={m2['id'],m3['id']}
            assert next(x for x in get(c,J+'/memories') if x['id']==m2['id'])['sourceStatus']=='source-cleared'
            assert not get(c,J+'/search',q='TRANSFORMER_GOAL_MARKER')['turns'] and not get(c,J+'/search',q='TRANSFORMER_GOAL_MARKER')['memories'] and full(ws)==baseline
            # A linked native candidate cannot resurrect unapproved private
            # prose after the actual source conversation is permanently cleared.
            cvp=ok(post(c,J+'/conversations',title='C6 native candidate',recording='allow'))
            ns=scope(c,g,n);ok(post(c,'/api/v2/changes/scope-grant',scopeId=ns['id'],actions=['domain'],allowed=True))
            provider.domain_draft=dict(mode='planet',galaxyId=g['id'],galaxyName=g['name'],planetName='C6_PRIVATE_DRAFT',knowledge=[])
            native=ok(post(c,G+'/chat',prompt='C6_PRIVATE_DRAFT',conversationId=cvp['id'],scopeId=ns['id'],skillId='builtin:domain',skillVersion=1,domainMode='planet'))
            np=native['domainProposal'];nt=task(c,'domain',np['proposalId']);assert nt['skillId']=='builtin:domain' and nt['model']=='synthetic-C6' and nt['usage']['calls']==2
            cp=ok(post(c,J+'/cleanup-preview',conversationIds=[cvp['id']]))
            ok(post(c,J+'/cleanup-confirm',previewToken=cp['previewToken'],selectedMemoryIds=[]))
            status(post(c,D+'/'+np['proposalId']+'/confirm',version=np['version'],requestKey=str(uuid4())),409)
            assert task(c,'domain',np['proposalId'])['status']=='invalidated' and not get(c,J+'/search',q='C6_PRIVATE_DRAFT')['turns'] and full(ws)==baseline
            # Real ordinary pending C4 plan, exact pause and stable restart.
            plan=ok(post(c,D+'/preview',mode='domain',galaxyId=g['id'],galaxyName=g['name'],planetId=planet['id'],planetName=planet['name'],knowledge=[dict(id='pending',name='C6_PENDING')],selected=['galaxy','planet','pending']))
            pid=plan['proposalId'];t=task(c,'domain',pid);assert t['status']=='pending' and full(ws)==baseline
            t=ok(post(c,J+'/tasks/domain/'+pid+'/pause',version=t['version']))['task'];assert t['status']=='paused'
            edge=dict(id='edge',kind='relation',action='create',reason='合成关系',relation=dict(node=n['id'],target=n2['id'],kind='依赖'))
            proof=dict(id='proof',kind='evidence',action='attach',reason='合成原始依据',evidence=dict(relationId='edge',noteId=n['id'],sourceVersion=n['expected_version'],offset=0,length=len(n['body']),claim='合成独立依据',conditions='隔离测试'))
            cp=ok(post(c,'/api/v2/changes/preview',title='C6 合成关系',operations=[edge,proof]));cid=cp['proposalId']
            ct=task(c,'approval',cid);assert ct['status']=='pending'
            assert ok(post(c,J+'/tasks/approval/'+cid+'/pause',version=ct['version']))['task']['status']=='paused'
            # Actual configured retention: create synthetic historical fixture.
            ret=ok(post(c,J+'/conversations',title='过期轮次',recording='allow'))
            rr=ok(post(c,G+'/chat',prompt='RETENTION_DELETE_MARKER',conversationId=ret['id']))
            keep=ok(post(c,J+'/memories',conversationId=ret['id'],turnId=rr['conversationTurnId'],kind='fact',text='RETENTION_KEEP_INDEPENDENT'))
            settings=get(c,J+'/settings');ok(c.put(J+'/settings',json={**p,'expectedRevision':settings['revision'],'retentionDays':1}))
            journalfile=next((home/'journal').glob('*.sqlite3'))
            with closing(sqlite3.connect(journalfile)) as localdb,localdb:
                localdb.execute('UPDATE turns SET at=? WHERE id=?',(int(time())-2*86400,rr['conversationTurnId']))
            # Real C5 first branch completed, slow remaining branch paused.
            sc=scope(c,g,n);frag=dict(noteId=n['id'],sourceVersion=n['expected_version'],offset=0,length=len(n['body']))
            cfg=dict(scopeId=sc['id'],skillId='builtin:analysis',skillVersion=1,prompt='合成章节',mode='chapters',galaxyId=g['id'],planetId=planet['id'],maxConcurrent=1,maxCalls=6,maxInputChars=100000,maxOutputTokens=6000,timeoutSeconds=5,allowPaid=False,branches=[dict(id='fast',label='已完成',query='FAST',fragments=[frag]),dict(id='slow',label='待恢复',query='SLOW',fragments=[frag])])
            pre=ok(post(c,A+'/preview',**cfg));a=ok(post(c,A+'/start',previewToken=pre['previewToken']));aid=a['id']
            deadline=monotonic()+8
            while monotonic()<deadline:
                a=get(c,A+'/tasks/'+aid)
                if a['branches'][0]['status']=='ready' and a['branches'][1]['status']=='running':break
                sleep(.1)
            assert a['branches'][0]['status']=='ready',a
            at=task(c,'analysis',aid);pause=ok(post(c,J+'/tasks/analysis/'+aid+'/pause',version=at['version']))['task'];assert pause['status']=='paused' and pause['checkpoint']['remainingBranchIds']==['slow']
        with service(home) as c:
            assert get(c,J+'/conversations/'+ret['id'])['turns']==[]
            assert next(x for x in get(c,J+'/memories') if x['id']==keep['id'])['sourceStatus']=='source-cleared'
            assert b'RETENTION_DELETE_MARKER' not in journalfile.read_bytes() and b'TRANSFORMER_GOAL_MARKER' not in journalfile.read_bytes()
            old=task(c,'domain',pid);assert old['status']=='paused' and old['id']==pid and full(ws)==baseline,(old,full(ws)==baseline, [r for r in full(ws)[0] if r not in baseline[0]][:10])
            resumed=ok(post(c,J+'/tasks/domain/'+pid+'/resume',version=old['version']))
            assert resumed['task']['id']==pid and resumed['preview']['proposalId']==pid and full(ws)==baseline
            result=ok(post(c,D+'/'+pid+'/confirm',version=resumed['preview']['version'],requestKey=str(uuid4())))
            assert task(c,'domain',pid)['receiptIds']==[result['changeId']]
            ct=task(c,'approval',cid);assert ct['status']=='paused'
            renewed=ok(post(c,J+'/tasks/approval/'+cid+'/resume',version=ct['version']))
            assert renewed['preview']['proposalId']==cid and renewed['task']['id']==cid
            rel=ok(post(c,'/api/v2/changes/'+cid+'/confirm',version=renewed['preview']['version'],requestKey=str(uuid4())))
            assert task(c,'approval',cid)['receiptIds']==[rel['changeId']]
            old=task(c,'analysis',aid);assert old['status']=='paused' and old['checkpoint']['completedBranchIds']==['fast']
            shape=old['analysis']['candidateStructure'];assert len(shape)==2 and all('title' not in x and 'reason' not in x for x in shape)
            known=next(x for x in shape if x.get('binding')==n['id']);dependency=next(x for x in shape if x['id']!=known['id'])
            assert dependency['dependsOn']==[known['id']] and dependency['level']=='operation' and dependency['status']=='candidate'
            checkpoint=next((home/'analysis-checkpoints').glob('*.json')).read_text('utf8');assert '不持久的生成标题' not in checkpoint and '不持久的生成原因' not in checkpoint and 'C6_SOURCE_POINTER' not in checkpoint
            status(post(c,A+'/tasks/'+aid+'/restore-structure',scopeId=sc['id']),403)
            newsc=scope(c,g,n);restored=ok(post(c,A+'/tasks/'+aid+'/restore-structure',scopeId=newsc['id']))
            actual=next(x for x in restored['candidateStructure'] if x['id']==known['id']);unbound=next(x for x in restored['candidateStructure'] if x['id']==dependency['id'])
            assert actual['resolvedTitle']=='原始材料' and actual['availability']=='current-source' and unbound['availability']=='requires-reanalysis' and 'resolvedTitle' not in unbound
            provider.slow=False
            cfg.update(scopeId=newsc['id'],branches=[dict(id='slow',label='重新明确授权',query='SLOW',fragments=[frag])])
            fresh=ok(post(c,A+'/preview',**cfg));res=ok(post(c,J+'/tasks/analysis/'+aid+'/resume',version=old['version'],previewToken=fresh['previewToken']))
            assert res['task']['id']==aid
            end=monotonic()+10
            while monotonic()<end:
                a=get(c,A+'/tasks/'+aid)
                if a['status']!='running':break
                sleep(.1)
            assert a['status']=='ready' and [i['title'] for i in a['items']]==['合成 slow'],a
            calls=[json.loads(v['messages'][1]['content'])['branch']['id'] for v in provider.calls if v.get('tools') and v['tools'][0]['function']['name']=='analyze_candidates']
            assert calls.count('fast')==1 and calls.count('slow')<=2,calls
            rev=ok(c.get('/api/v1/structure',params=p))['revision']
            ok(c.post('/api/v1/capture',params=p,headers={'Idempotency-Key':str(uuid4()),'X-Revision':str(rev)},json={'id':n['id'],'body':'# 新版本\nPRIVATE REMOVED','source':n['source'],'expected_version':n['expected_version']}))
            stale=ok(post(c,A+'/tasks/'+aid+'/restore-structure',scopeId=newsc['id']))
            assert all(x['status']=='invalidated' and x['availability']=='source-unavailable' and 'resolvedTitle' not in x for x in stale['candidateStructure'])
            assert not get(c,J+'/search',q='NEVER_RETAIN_PRIVATE')['turns']
            assert not get(c,J+'/search',q='TRANSFORMER_GOAL_MARKER')['turns']
            assert next(x for x in get(c,J+'/memories') if x['id']==m2['id'])['sourceStatus']=='source-cleared'
        print('C6 CORE PASS: actual journal, scope, memory grant/cleanup, same stable task pause/restart/C4 commit/C5 no completed replay',len(provider.calls))
    finally:provider.shutdown()
if __name__=='__main__':main()
