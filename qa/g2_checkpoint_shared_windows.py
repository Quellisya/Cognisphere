"""Shared C4/C5/C6 real long Windows state paths, synthetic loopback only."""
import argparse,json,os,time
from pathlib import Path
from uuid import uuid4
from http.server import ThreadingHTTPServer
from threading import Thread
from g2_checkpoint_windows import checked_temp,service,errors,win_lock
from b1_workspace_api import ok,status,body,save
from c3_approval_api import full
from c5_core_api import Provider

G='/api/v2/guide';A='/api/v2/analysis';D='/api/v2/domain';J='/api/v2/journal'
def extended(p):return Path('\\\\?\\'+str(p))
def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args();out=Path(args.output).resolve()
    if out.exists():raise SystemExit('New evidence only')
    marks=[];provider=ThreadingHTTPServer(('127.0.0.1',0),Provider);provider.calls=[];Thread(target=provider.serve_forever,daemon=True).start()
    try:
      with checked_temp() as tmp:
        base=tmp/'02-cross-domain';base.mkdir();home=base/'settings';home.mkdir();ws=base/'synthetic';path={'path':str(ws)};trace=base/'trace.jsonl'
        def post(c,route,**v):return c.post(route,json={**path,**v})
        def get(c,route,**v):return ok(c.get(route,params={**path,**v}))
        with service(home,trace) as c:
            ok(post(c,'/api/workspace',name='G2 shared long-path synthetic'));ok(c.get('/api/session',params={'zone':'UTC'}))
            g=body('Synthetic galaxy');planet=body('CSAPP',g['id'],'天体',celestial='行星');ok(save(c,ws,[g,planet]))
            n=ok(c.post('/api/v1/capture',params=path,headers={'Idempotency-Key':str(uuid4())},json=dict(body='# VM source\nsynthetic source',source='synthetic.md')))
            pp=ok(post(c,'/api/v2/surface/place-preview',planetId=planet['id'],noteId=n['id']));ok(post(c,'/api/v2/surface/place',planetId=planet['id'],noteId=n['id'],previewToken=pp['previewToken']))
            before=full(ws)
            plan=ok(post(c,D+'/preview',mode='domain',galaxyName=g['name'],galaxyId=g['id'],planetName=planet['name'],planetId=planet['id'],knowledge=[dict(id='candidate',name='Synthetic candidate')],selected=['planet','candidate']))
            paused=ok(post(c,D+'/'+plan['proposalId']+'/pause',version=plan['version']));assert paused['status']=='paused' and full(ws)==before
            domain_file=next((home/'domain-checkpoints').glob('*.json'));assert extended(domain_file).is_file()
            marks.append(dict(case='C4-pause',pathLength=len(str(domain_file)),proposalId=paused['proposalId'],version=paused['version'],businessUnchanged=True))
            dfile=extended(domain_file);old=dfile.read_bytes();d2=ok(post(c,D+'/preview',mode='domain',galaxyName=g['name'],galaxyId=g['id'],planetName=planet['name'],planetId=planet['id'],knowledge=[dict(id='candidate2',name='Another synthetic candidate')]))
            for route in (D+'/'+d2['proposalId']+'/pause',J+'/tasks/domain/'+d2['proposalId']+'/pause'):
                unlock=win_lock(dfile)
                try:refused=post(c,route,version=d2['version'])
                finally:unlock()
                status(refused,409);assert dfile.read_bytes()==old and full(ws)==before
                cur=next(x for x in get(c,D+'/proposals')['proposals'] if x['proposalId']==d2['proposalId']);assert cur['version']==d2['version'] and cur['status']=='preview'
                marks.append(dict(case='C4-permanent-lock-no-false-pause',route='journal' if route.startswith(J) else 'direct',http=409,priorVersionKept=True,checkpointBytesUnchanged=True,businessUnchanged=True))
            recovered=ok(post(c,D+'/'+d2['proposalId']+'/pause',version=d2['version']));assert recovered['status']=='paused'
            ok(c.put(G+'/settings',json={**path,'mode':'local','endpoint':f'http://127.0.0.1:{provider.server_port}/v1','model':'synthetic-local-C5'}))
            assert ok(post(c,G+'/test',kind='native-tools'))['status']=='supported'
            scope=ok(post(c,G+'/scopes',label='Synthetic long C5 parent',galaxyIds=[g['id']],noteIds=[n['id']],maxCalls=8,maxInputChars=100000))
            req=dict(scopeId=scope['id'],skillId='builtin:analysis',skillVersion=1,prompt='Synthetic authorized pointer',mode='chapters',galaxyId=g['id'],planetId=planet['id'],maxConcurrent=1,maxCalls=4,maxInputChars=50000,maxOutputTokens=8000,timeoutSeconds=10,allowPaid=False,branches=[dict(id='vm',label='VM',query='VM',fragments=[dict(noteId=n['id'],sourceVersion=n['expected_version'],offset=0,length=len(n['body']))])])
            preview=ok(post(c,A+'/preview',**req));tid=ok(post(c,A+'/start',previewToken=preview['previewToken']))['id'];deadline=time.monotonic()+25
            t=get(c,A+'/tasks/'+tid)
            while t['status']=='running' and time.monotonic()<deadline:time.sleep(.1);t=get(c,A+'/tasks/'+tid)
            assert t['status']=='ready' and full(ws)==before and len(t['items'])==1
            afile=next((home/'analysis-checkpoints').glob('*.json'));assert len(str(afile))>=260 and extended(afile).is_file()
            marks.append(dict(case='C5-actual-persistent-candidate',pathLength=len(str(afile)),taskId=tid,status=t['status'],sourcePointer=t['items'][0]['evidence'][0]['noteId'],businessUnchanged=True,loopbackCalls=len(provider.calls)))
            aext=extended(afile);old=aext.read_bytes();oldids={q['id'] for q in get(c,A+'/tasks')};calls=len(provider.calls)
            scope2=ok(post(c,G+'/scopes',label='Synthetic second parent',galaxyIds=[g['id']],noteIds=[n['id']],maxCalls=8,maxInputChars=100000))
            pv2=ok(post(c,A+'/preview',**{**req,'scopeId':scope2['id']}));unlock=win_lock(aext)
            try:refused=post(c,A+'/start',previewToken=pv2['previewToken'])
            finally:unlock()
            status(refused,409);assert aext.read_bytes()==old and {q['id'] for q in get(c,A+'/tasks')}==oldids and len(provider.calls)==calls and full(ws)==before
            t2=ok(post(c,A+'/start',previewToken=pv2['previewToken']));deadline=time.monotonic()+25
            while t2['status']=='running' and time.monotonic()<deadline:time.sleep(.1);t2=get(c,A+'/tasks/'+t2['id'])
            assert t2['status']=='ready' and full(ws)==before
            marks.append(dict(case='C5-start-persistent-lock-no-ghost-no-dispatch',http=409,originalCheckpointBytesUnchanged=True,oldTaskIdsPreserved=True,blockedDispatches=0,explicitSamePreviewRetrySucceeded=True))
            scope3=ok(post(c,G+'/scopes',label='Synthetic slow parent',galaxyIds=[g['id']],noteIds=[n['id']],maxCalls=8,maxInputChars=100000))
            pv3=ok(post(c,A+'/preview',**{**req,'scopeId':scope3['id'],'branches':[{**req['branches'][0],'id':'slow','label':'Slow branch'}]}));calls=len(provider.calls);sv=ok(post(c,A+'/start',previewToken=pv3['previewToken']));deadline=time.monotonic()+5
            while len(provider.calls)==calls and time.monotonic()<deadline:time.sleep(.05)
            now=get(c,A+'/tasks/'+sv['id']);assert now['status']=='running';inflight_calls=len(provider.calls);unlock=win_lock(aext)
            try:refused=post(c,J+'/tasks/analysis/'+sv['id']+'/pause',version=now['version'])
            finally:unlock()
            status(refused,409);time.sleep(2.5);ended=get(c,A+'/tasks/'+sv['id']);assert ended['status']=='invalidated' and len(provider.calls)==inflight_calls and full(ws)==before
            marks.append(dict(case='C5-pause-persistent-lock-fail-closed',http=409,taskInvalidated=True,noFollowupAfterFailedPause=True,businessUnchanged=True))
            cv=ok(post(c,J+'/conversations',title='Synthetic long journal',recording='allow'))
            jfile=next((home/'journal').glob('*.sqlite3'));assert extended(jfile).is_file()
            marks.append(dict(case='C6-actual-journal',pathLength=len(str(jfile)),conversationId=cv['id'],recording=cv['recording']))
        with service(home,trace) as c:
            dp=next(x for x in get(c,D+'/proposals')['proposals'] if x['proposalId']==paused['proposalId']);assert dp['status']=='paused' and dp['version']==paused['version']
            ta=get(c,A+'/tasks/'+tid);assert ta['id']==tid and ta['status']=='invalidated' and ta.get('candidateStructure') and ta.get('provenance')
            cc=get(c,J+'/conversations/'+cv['id']);assert cc['conversation']['id']==cv['id'] and cc['conversation']['recording']=='allow'
            assert full(ws)==before
            marks.append(dict(case='actual-shared-restart',C4SameIdAndVersion=True,C5OldTaskScopeInvalidated=True,C5ActualPointerHistory=True,C6SameConversation=True,businessUnchanged=True))
        # The journal database itself is long enough to cross MAX_PATH in a
        # slightly deeper settings directory, not just its JSON siblings.
        deep=base/'settings-extra-long-location-abcdefghijklmnopqrstuvwxyz';deep.mkdir();ws2=base/'synthetic-journal';p2={'path':str(ws2)}
        with service(deep,trace) as c:
            ok(c.post('/api/workspace',json={**p2,'name':'G2 deep synthetic journal'}));cv2=ok(c.post(J+'/conversations',json={**p2,'title':'Deep synthetic journal','recording':'allow'}))
            j2=next(extended(deep/'journal').glob('*.sqlite3'));raw_len=len(str(j2))-4;assert raw_len>=260 and j2.is_file()
            marks.append(dict(case='C6-beyond-MAX_PATH-sqlite',pathLength=raw_len,conversationId=cv2['id']))
        with service(deep,trace) as c:
            assert ok(c.get(J+'/conversations/'+cv2['id'],params=p2))['conversation']['id']==cv2['id']
            marks.append(dict(case='C6-beyond-MAX_PATH-actual-restart',sameConversation=True))
        marks.append(dict(case='actual-windows-induced-lock-errors',errors=errors(trace)))
        assert errors(trace) and all(e['winerror'] in (5,32,33) for e in errors(trace))
    finally:provider.shutdown();provider.server_close()
    out.write_text(json.dumps(dict(actualProductionHTTP=True,noExternalProvider=True,marks=marks),ensure_ascii=False,indent=2),'utf8');print('C4/C5/C6 shared real Windows checkpoint paths passed',flush=True)
if __name__=='__main__':main()
