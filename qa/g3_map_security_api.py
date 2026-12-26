"""Independent G3 map semantic, authority, budget and pending-ID API guards.

Real loopback HTTP + real production API + synthetic provider protocol only;
never a paid or external model. Uses new isolated temp workspaces, real C4
confirmation/task verification, and a reversible synthetic external file move.
No production monkeypatches, no database manufacturing, no browser/GPU.
"""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
from tempfile import mkdtemp
from threading import Thread, Lock, Event
from time import sleep, monotonic
from unittest.mock import patch
from uuid import uuid4, uuid5, NAMESPACE_URL

from b1_workspace_api import body, capture, ok, save, select, service, status
from c3_approval_api import full
from d1_domain_api import SyntheticVerifier

M = '/api/v2/knowledge-map'
A = '/api/v2/analysis'
D = '/api/v2/domain'
G = '/api/v2/guide'
L = '/api/v2/surface/lifecycle'
P = '/api/v2/library/policies'
SECRET_SOURCE = 'G3-QA-PRIVATE-ORIGINAL-NEVER-SEND-7a9512-clean'
TITLES = ['缓存锚点', '未选旧节点', '合法新待建', '已有完整核验', '提交前新增核验', '历史原文失踪']
BASIS = dict(source='仅模型合成建议', reason='独立测试关系含义', uncertainty='未独立证实')


def node(title, **overrides):
    return dict(title=title, **{**BASIS, **overrides})


def edge(a, b, kind, **overrides):
    return dict(sourceTitle=a, targetTitle=b, kind=kind, **{**BASIS, **overrides})


def base_result():
    a, b, c, d, e, f = TITLES
    return dict(nodes=[node(t) for t in TITLES], edges=[edge(a,b,'包含'),edge(b,a,'先修'),edge(a,c,'应用'),edge(a,d,'类比'),edge(a,e,'对比'),edge(a,f,'相关')])


class Protocol(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        assert self.path == '/v1/chat/completions' and not self.headers.get('Authorization')
        req = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        wire = json.dumps(req, ensure_ascii=False)
        assert SECRET_SOURCE not in wire, 'private note content must not be sent'
        tools = req.get('tools', [])
        with self.server.lock:
            if tools and tools[0]['function']['name'] == 'cognisphere_connection_probe':
                mode = 'probe'; native_ok = self.server.native_ok
            elif tools and tools[0]['function']['name'] == 'analyze_candidates':
                mode = 'expand'; value = deepcopy(self.server.result); blocked = self.server.block
                msg = json.loads(req['messages'][-1]['content'])
                assert msg['fragments'] == [] and msg['mode'] == 'planning'
                schema = json.dumps(tools[0]['function']['parameters'], ensure_ascii=False)
                assert all(k in schema for k in ('包含','先修','应用','类比','对比','相关'))
                assert req['tool_choice']['function']['name'] == 'analyze_candidates'
            else:
                mode = 'follow'
                assert not tools and req['messages'][-1]['role'] == 'tool'
                receipt = json.loads(req['messages'][-1]['content'])
                assert receipt['writesPerformed'] == 0 and receipt['confirmationRequired'] is True
            self.server.calls.append(mode)
        if mode == 'probe' and native_ok:
            msg = dict(tool_calls=[dict(id='probe-synthetic',type='function',function=dict(name='cognisphere_connection_probe',arguments=json.dumps(dict(challenge='cognisphere-c1-probe'))))])
        elif mode == 'probe':
            msg = dict(content='plain text is not native tool support')
        elif mode == 'expand':
            if blocked:
                self.server.started.set()
                self.server.release.wait(8)
            msg = dict(tool_calls=[dict(id='map-synthetic',type='function',function=dict(name='analyze_candidates',arguments=json.dumps(value,ensure_ascii=False)))])
        else:
            msg = dict(content='仅本合成候选，不写入个人知识')
        data = json.dumps(dict(choices=[dict(message=msg)],usage=dict(completion_tokens=32)),ensure_ascii=False).encode()
        try:
            self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass


@contextmanager
def provider(handler):
    with ThreadingHTTPServer(('127.0.0.1',0),handler) as model:
        model.calls=[];model.lock=Lock();model.result=base_result();model.native_ok=True;model.block=False
        model.started=Event();model.release=Event()
        worker=Thread(target=model.serve_forever,daemon=True);worker.start()
        try:
            yield model
        finally:
            model.release.set();model.shutdown();worker.join(5)


def derive(workspace, title):
    # Independent derivation of the IDs from the actual documented C4/B3
    # deterministic stable key formula, not a DB insert.
    import unicodedata
    normalized=unicodedata.normalize('NFKC',title).strip().casefold()
    args=json.dumps(['knowledge',normalized],sort_keys=True,separators=(',',':'),ensure_ascii=False)
    note=str(uuid5(NAMESPACE_URL,'cognisphere:c4:'+workspace+':'+args))
    formal=str(uuid5(NAMESPACE_URL,f'cognisphere:{workspace}:formal-knowledge:{note}'))
    return note,formal


def input_hashes():
    repo=Path(__file__).resolve().parents[1]
    names=('knowledge_map.py','c5_analysis.py','server.py','c4_domain.py','c3_changes.py','surface_layout.py','d4_reclassification.py','d1_lifecycle.py','guide_api.py','guide_scopes.py','library_api.py','budget.py','verification.py','frontend/dist/index.html')
    return {name:sha256((repo/name).read_bytes()).hexdigest() for name in names}


def run(out):
    frozen=input_hashes(); began=monotonic()
    result=dict(status='failed',syntheticOnly=True,paidExternalCalls=0,checks=[],candidateInputs=frozen)
    def record(name,**details):result['checks'].append(dict(name=name,**details))
    try:
        # Known synthetic accounting fee only, no actual monetary charge;
        # choose a safe isolated daily/month limit instead of inheriting user's.
        root=Path(mkdtemp(prefix='g3-map-security-',dir=Path.home()/'AppData/Local/Temp')).resolve()
        result['retainedSyntheticRoot']=str(root)
        with patch.dict(os.environ,{'COGNISPHERE_LOCAL_FEE':'0.03','COGNISPHERE_DAY_LIMIT':'1000','COGNISPHERE_MONTH_LIMIT':'1000'}), provider(Protocol) as model, provider(SyntheticVerifier) as verifier:
            home=root/'home';ws=root/'workspace';q={'path':str(ws)}
            g=body('隔离主星系');planet=body('隔离主行星',g['id'],'天体',celestial='行星');g2=body('隔离可移除空星系'); destination=body('隔离历史迁移行星',g['id'],'天体',celestial='行星')
            endpoint=f'http://127.0.0.1:{model.server_port}/v1';verify_endpoint=f'http://127.0.0.1:{verifier.server_port}/v1'
            with service(home) as c:
                def post(route,**data):return c.post(route,json={**q,**data})
                def get(route,**data):return ok(c.get(route,params={**q,**data}))
                def state():return get('/api/session')['bodies']
                def scope(gids=None,max_calls=2):
                    return ok(post(G+'/scopes',label='明确合成范围',galaxyIds=[g['id']] if gids is None else gids,noteIds=[],maxCalls=max_calls,maxInputChars=120000))['id']
                def grant(s,allowed=True):return ok(post('/api/v2/changes/scope-grant',scopeId=s,actions=['domain'],allowed=allowed))
                def probe(supported=True):
                    model.native_ok=supported
                    got=ok(post(G+'/test',kind='native-tools'))
                    assert got['status']==('supported' if supported else 'unsupported'),got
                def preview(s,version=0,focus=None,goal='缓存合成学习拓展',**overrides):
                    return post(M+'/preview',scopeId=s,version=version,focus=focus or [],goal=goal,
                                **dict(dict(maxInputChars=100000,maxOutputTokens=4000,timeoutSeconds=10,maxFeeCents=6),**overrides))
                def start(pre):return post(A+'/start',previewToken=pre['previewToken'])
                def wait(task):
                    until=monotonic()+15
                    while task['status']=='running' and monotonic()<until:
                        sleep(.04);task=get(A+'/tasks/'+task['id'])
                    assert task['status']!='running',task
                    return task
                def released(task):
                    until=monotonic()+12
                    while (task['status']=='running' or not task['usage']['outputTokens']) and monotonic()<until:
                        sleep(.04);task=get(A+'/tasks/'+task['id'])
                    assert task['status']!='running' and task['usage']['outputTokens']>0,task
                    return task
                def merge(task):return post(M+'/merge',taskId=task['id'],version=task['version'])
                def graphs(s):return c.post(M+'/graphs',params={**q,'scopeId':s})
                def import_plan(s,graph,ids,where=planet['id']):return post(M+'/import-preview',scopeId=s,graphId=graph['id'],version=graph['version'],selected=ids,planetId=where)
                def confirm(plan,key=None):return post(D+'/'+plan['proposalId']+'/confirm',version=plan['version'],requestKey=key or str(uuid4()))
                def nav():return get('/api/v2/surface/navigation')
                def calls():
                    with model.lock:return list(model.calls)
                def push(value):
                    with model.lock:model.result=deepcopy(value)
                def set_block(value):
                    with model.lock:model.block=value
                    if value:model.started.clear();model.release.clear()
                    else:model.release.set()
                def assert_rejected(response,codes=(403,409)):
                    assert response.status_code in codes,(response.request.url,response.status_code,response.text)
                def qualified(target,title):
                    task=ok(c.post('/api/v1/tasks',params=q,json=dict(body_id=target,source='学习日志',evidence='仅为独立合成验证',scope=title,difficulty='普通知识学习',output='合成规范证据',criteria=[dict(dimension='理解',standard='独立解释合成机制')])))
                    uri='/api/v1/tasks/'+task['id']+'/verification';t=get(uri)
                    for action in ('ask','answer'):
                        t=ok(c.post(uri,params=q,json=dict(action=action,mode='独立',revision=t['revision'],endpoint=verify_endpoint,model='synthetic-verifier',answer='合成回答')))
                    assert t['history'][0]['passed'] and t['history'][0]['mode']=='独立'
                    return task['id']
                ok(post('/api/workspace',name='Map guard isolated synthetic'))
                ok(save(c,ws,[g,planet,g2,destination]));wid=get('/api/session')['workspaceId']
                secret=ok(capture(c,ws,'# 隔离原始私料\n'+SECRET_SOURCE))
                assert secret['id']
                ok(c.put(G+'/settings',json={**q,'mode':'local','endpoint':endpoint,'model':'map-synthetic-only'}));probe()
                # Reject insufficient full two-call known fee, not just the first call.
                s=scope();old=calls();before=full(ws)
                status(preview(s,maxFeeCents=3),429)
                status(preview(scope(max_calls=1)),429)
                assert calls()==old and full(ws)==before
                pre=ok(preview(s));assert calls()==old  # actual preview never invokes model
                task=wait(ok(start(pre)));assert task['status']=='ready'
                assert calls()[len(old):]==['expand','follow'] and task['usage']['calls']==2 and task['usage']['estimatedFeeCents']==6
                graph=ok(merge(task));assert graph['version']==1 and len(graph['nodes'])==6 and len(graph['edges'])==6
                assert {e['kind'] for e in graph['edges']}=={'包含','先修','应用','类比','对比','相关'}
                assert all(row['modelSuggested'] for row in graph['nodes']+graph['edges']) and not nav()['plots']
                assert ok(merge(task))==graph and full(ws)==before
                record('actual six-kind graph, two-call fee preflight, native+follow-up, no business writes',graphId=graph['id'],usage=task['usage'])
                ids={n['title']:n['id'] for n in graph['nodes']};anchor,unfocused=TITLES[:2]
                def current_graph(s):return next(x for x in ok(graphs(s)) if x['id']==graph['id'])
                def reject_payload(label,value):
                    frozen_graph=current_graph(scope());business=full(ws);ss=scope();push(value)
                    t=wait(ok(start(ok(preview(ss,frozen_graph['version'],[ids[anchor]])))))
                    rejected=None
                    if t['status']=='ready':
                        rejected=merge(t);status(rejected,409)
                    else:assert t['status'] in ('failed','invalidated'),t
                    assert current_graph(scope())==frozen_graph and full(ws)==business
                    record(label,status=t['status'],mergeHttp=rejected.status_code if rejected is not None else None,unchangedGraphVersion=frozen_graph['version'])
                reject_payload('non-focused old node metadata overwrite denied',dict(nodes=[node(unfocused,reason='illegal overwrite')],edges=[edge(anchor,unfocused,'包含')]))
                reject_payload('new or changed edge to unselected old endpoint denied',dict(nodes=[node(unfocused)],edges=[edge(anchor,unfocused,'相关')]))
                reject_payload('duplicate normalized node denied',dict(nodes=[node('ABC'),node('ＡＢＣ')],edges=[edge(anchor,'ABC','相关')]))
                reject_payload('same symmetric edge duplicate with contradictory content denied',dict(nodes=[node('新冲突节点')],edges=[edge(anchor,'新冲突节点','相关'),edge('新冲突节点',anchor,'相关',reason='conflict')]))
                # Exact old echoes are safe no-ops, including when only an old
                # non-focus endpoint was echoed. Identical duplicate new edge
                # is normalized once, not duplicated or treated as another fact.
                ss=scope();push(dict(nodes=[node(unfocused)],edges=[edge(anchor,unfocused,'包含')]))
                prev=current_graph(ss);business=full(ws);noop=ok(merge(wait(ok(start(ok(preview(ss,prev['version'],[ids[anchor]])))))))
                assert noop['version']==prev['version'] and noop['nodes']==prev['nodes'] and noop['edges']==prev['edges'] and noop['history'][-1]['changes']==[]
                ss=scope();push(dict(nodes=[node('新增相关候选')],edges=[edge(anchor,'新增相关候选','相关'),edge('新增相关候选',anchor,'相关')]))
                graph=ok(merge(wait(ok(start(ok(preview(ss,noop['version'],[ids[anchor]])))))))
                assert graph['version']==2 and len(graph['nodes'])==7 and len(graph['edges'])==7 and len(graph['history'][-1]['changes'])==2 and full(ws)==business
                record('unchanged old echo no version change; identical symmetric edge deduplicated',version=graph['version'],nodes=len(graph['nodes']),edges=len(graph['edges']))
                # Native capability status can change without config revision;
                # stale preview must not incur another request.
                ss=scope();pre=ok(preview(ss,graph['version'],[ids[anchor]]));probe(False);old=calls()
                status(start(pre),409);assert calls()==old;probe(True)
                record('supported→unsupported old preview rejected before provider call')
                push(dict(nodes=[node('新迟返')],edges=[edge(anchor,'新迟返','包含')]))
                ss=scope();pre=ok(preview(ss,graph['version'],[ids[anchor]]));set_block(True);old=calls();running=ok(start(pre));assert model.started.wait(4)
                try:probe(False)
                finally:set_block(False)
                finished=released(running);assert finished['status']=='invalidated' and calls()[len(old):]==['expand','probe']
                assert_rejected(merge(finished));probe(True);assert current_graph(scope())==graph
                record('native loss while actual first call in flight: no follow-up, late result invalidated')
                ss=scope();pre=ok(preview(ss,graph['version'],[ids[anchor]]));set_block(True);old=calls();running=ok(start(pre));assert model.started.wait(4)
                try:
                    cancelled=ok(post(A+'/tasks/'+running['id']+'/cancel'));assert cancelled['status']=='cancelled'
                finally:set_block(False)
                finished=released(cancelled);assert finished['status']=='cancelled' and calls()[len(old):]==['expand']
                assert_rejected(merge(finished));assert current_graph(scope())==graph
                record('user cancelled actual in-flight task, late result not merged and no second call')
                # Explicit source policy revision cancels late result and blocks
                # the old scope. Fresh scope can read saved graph only after read restored.
                ss=scope();pre=ok(preview(ss,graph['version'],[ids[anchor]]));set_block(True);old=calls();running=ok(start(pre));assert model.started.wait(4)
                def policy(read,send):
                    rev=get(P)['revision'];return ok(c.put(P,json={**q,'galaxyId':g['id'],'read':read,'send':send,'expectedRevision':rev}))
                try:policy('deny','deny')
                finally:set_block(False)
                finished=released(running);assert finished['status']=='invalidated' and calls()[len(old):]==['expand']
                assert_rejected(merge(finished));assert_rejected(graphs(ss));assert_rejected(graphs(scope()))
                policy('allow','allow');assert current_graph(scope())==graph
                record('actual permission withdrawal blocks old/fresh denied graph and late second call; restored scope reads saved version')
                # Removed empty galaxy leaves prior process scope ID present, but
                # it no longer grants graph read or send rights.
                ss=scope([g2['id']]);pre=ok(preview(ss,goal='被移除的合成空域'));old=calls()
                ok(save(c,ws,[x for x in state() if x['id']!=g2['id']]))
                assert_rejected(start(pre));assert_rejected(graphs(ss));assert calls()==old
                record('removed actual galaxy invalidates old map scope and preview, zero model calls')
                # Deterministic identities with real historical verification,
                # not fake DB records. One block at import preview, another
                # newly acquired evidence after preview blocks confirmation.
                ids={n['title']:n['id'] for n in graph['nodes']}
                ss=scope(max_calls=4);grant(ss)
                _,old_formal=derive(wid,TITLES[3]);old_task=qualified(old_formal,TITLES[3])
                before=full(ws);status(import_plan(ss,graph,[ids[TITLES[3]]]),409);assert full(ws)==before
                plan=ok(import_plan(ss,graph,[ids[TITLES[4]]]));late_note,_=derive(wid,TITLES[4]);late_task=qualified(late_note,TITLES[4]);before=full(ws)
                status(confirm(plan),409);assert full(ws)==before and not nav()['plots']
                record('deterministic formal/primary note ID previous and after-preview real independent tasks prevent pending-only import',priorTask=old_task,lateTask=late_task,verificationCalls=verifier.calls[:])
                # Source moved away externally, real note versions/plot history
                # remain. Exact deterministic history is not a new blank note.
                past=ok(post(D+'/preview',mode='domain',title='历史合成记录',galaxyId=g['id'],galaxyName=g['name'],planetId=planet['id'],planetName=planet['name'],knowledge=[dict(id='former',name=TITLES[5])]))
                rc=ok(confirm(past));former=rc['createdKnowledge'][0];assert (former['noteId'],former['knowledgeId'])==derive(wid,TITLES[5])
                # Actual D4 migration creates real history port and surface
                # history; later positive map import exercises the same history
                # table query against an unrelated never-used identity.
                move=dict(mode='move',reason='隔离合成历史迁移',requestKey=str(uuid4()),moves=[dict(plotId=former['plotId'],targetPlanetId=destination['id'])])
                mp=ok(post('/api/v2/reclassification/preview',**move));assert not mp['blocking'],mp
                mr=ok(post('/api/v2/reclassification/confirm',**move,previewToken=mp['previewToken']))
                port=next(p for p in nav()['migrationPorts'] if p['plotId']==former['plotId'])
                assert port['current']['planetId']==destination['id']
                source=ws/'knowledge'/(former['noteId']+'.md');assert source.is_file() and source.resolve().is_relative_to(ws.resolve())
                quarantine=root/'synthetic-source-quarantine.md';assert not quarantine.exists()
                source.rename(quarantine)
                try:
                    before=full(ws);status(import_plan(ss,graph,[ids[TITLES[5]]]),409);assert full(ws)==before and quarantine.is_file() and not source.exists()
                    assert next(x for x in nav()['plots'] if x['id']==former['plotId'])['sourceMissing']
                finally:quarantine.rename(source)
                record('actual C4/D4 historic stable plot whose synthetic Markdown was temporarily absent cannot be recreated',former=former,port=port,migrationChange=mr['changeId'])
                # Grant and target lifecycle are rechecked, not merely a stale UI selection.
                ss=scope();grant(ss);plan=ok(import_plan(ss,graph,[ids[TITLES[2]]]))
                status(post(D+'/preview',proposalId=plan['proposalId'],expectedVersion=plan['version'],planetName='篡改后的不同目标'),409)
                grant(ss,False);before=full(ws);assert_rejected(confirm(plan));assert full(ws)==before
                grant(ss);plan=ok(import_plan(ss,graph,[ids[TITLES[2]]]))
                def life(op):
                    args=dict(planetId=planet['id'],operation=op)
                    pre=ok(post(L+'/preview',**args));assert not pre['blocking'],pre
                    return ok(post(L+'/confirm',**args,previewToken=pre['previewToken']))
                life('archive');before=full(ws);assert_rejected(confirm(plan),(403,409,422));assert_rejected(import_plan(ss,graph,[ids[TITLES[2]]]));assert full(ws)==before
                life('restore');grant(ss);plan=ok(import_plan(ss,graph,[ids[TITLES[2]],ids['新增相关候选']]))
                # User cancels one candidate in the exact existing C4 preview;
                # actual user-selected item only, no extra relations/verification.
                revised=ok(post(D+'/preview',proposalId=plan['proposalId'],expectedVersion=plan['version'],selected=['galaxy','planet',ids[TITLES[2]]]))
                assert_rejected(confirm(plan));business_tasks=get('/api/v1/tasks');business_contributions=get('/api/v1/contributions')
                key=str(uuid4());confirmed=ok(confirm(revised,key));assert ok(confirm(revised,key))==confirmed
                assert len(confirmed['createdKnowledge'])==1 and not confirmed['reusedKnowledge']
                created=confirmed['createdKnowledge'][0]
                plot=next(x for x in nav()['plots'] if x['id']==created['plotId'])
                assert plot['noteId']==derive(wid,TITLES[2])[0] and plot['status']=='pending' and plot['stage']==0 and not plot['evidenceTaskIds']
                assert not any(x['name']=='新增相关候选' for x in nav()['plots']) and not get('/api/v2/changes/relations')['relations']
                assert get('/api/v1/tasks')==business_tasks and get('/api/v1/contributions')==business_contributions
                assert current_graph(scope())==graph
                record('active target lifecycle + selective real C4 pending import + same-key idempotence; no knowledge grade/relationship writes',receipt=confirmed,plot=plot)
                # Dummy online configuration only; no external or paid request.
                old=calls();dummy='synthetic-NOT-A-REAL-KEY-'+uuid4().hex
                ok(c.put(G+'/settings',json={**q,'mode':'online','address':'https://example.invalid/v1','model':'dummy-online','key':dummy}))
                status(preview(scope(),graph['version'],[ids[anchor]],maxFeeCents=None),403)
                assert calls()==old
                ok(c.put(G+'/settings',json={**q,'mode':'skip','clearKey':True}))
                record('online dummy no-consent map preview refused without provider traffic')
                result['actualSyntheticProtocolCalls']=calls();result['actualSyntheticVerificationCalls']=verifier.calls[:]
                before_restart=full(ws)
            # New process, exact workspace and explicit new scope. Persisted
            # graph remains unchanged; prior task tokens do not restore authority.
            with service(home) as c:
                ok(select(c,ws));fresh=scope()
                assert current_graph(fresh)==graph
                old_task=get(A+'/tasks/'+task['id']);assert old_task['status']=='invalidated'
                status(merge(old_task),409)
                assert full(ws)==before_restart and calls()==result['actualSyntheticProtocolCalls']
                record('real service restart retained verified graph and personal receipt, old merge task rejected without calls')
        assert input_hashes()==frozen,'production inputs changed during independent API run'
        result['sameCandidateInputs']=True
        result['status']='passed'
    except BaseException as exc:
        result['failure']=f'{type(exc).__name__}: {exc}'
        raise
    finally:
        result['elapsedSeconds']=round(monotonic()-began,3)
        out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
    return result


if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('usage: g3_map_security_api.py OUTPUT_JSON')
    result=run(Path(sys.argv[1]));print('G3 independent map security API OK:',len(result['checks']),'checks')
