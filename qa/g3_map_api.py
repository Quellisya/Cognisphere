"""Real loopback only, synthetic task and native tool responses."""
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread, Event
from contextlib import ExitStack
from time import sleep
from uuid import uuid4
from unittest.mock import patch
import b1_workspace_api
import json
from b1_workspace_api import service, ok, body, save, select

M = '/api/v2/knowledge-map'
A = '/api/v2/analysis'
D = '/api/v2/domain'
G = '/api/v2/guide'
titles = ['CSAPP 高速缓存', '存储层次', '局部性', '地址映射', '虚拟内存', '矩阵分块']


class Provider(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        msg = {'content': '仅候选'}
        if req.get('tools'):
            name = req['tools'][0]['function']['name']
            args = {'challenge': 'cognisphere-c1-probe'}
            if name == 'analyze_candidates':
                assert 'CSAPP' in str(req)
                if self.server.delay:
                    self.server.started.set()
                    self.server.release.wait(3)
                basis = dict(reason='合成教学示例', uncertainty='待核实', source='合成材料')
                links = [(1,0,'包含'), (2,0,'先修'), (0,3,'应用'), (0,4,'对比'), (0,5,'类比')]
                args = dict(nodes=[dict(title=x, **basis) for x in titles],
                            edges=[dict(sourceTitle=titles[i], targetTitle=titles[j], kind=k, **basis)
                                   for i,j,k in links])
                if self.server.extra:
                    args['nodes'].append(dict(title='Cache line', **basis))
                    args['edges'].append(dict(sourceTitle=titles[0], targetTitle='Cache line', kind='包含', **basis))
            msg = dict(tool_calls=[dict(id='local', type='function',
                        function=dict(name=name, arguments=json.dumps(args)))])
        elif req['messages'][-1]['role']=='tool':
            assert json.loads(req['messages'][-1]['content'])['candidateCount'] in (11,13)
        raw = json.dumps(dict(choices=[dict(message=msg)])).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def main():
    with TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1', 0), Provider) as provider, ExitStack() as stack:
        provider.started, provider.release = Event(), Event()
        provider.delay = provider.extra = False
        Thread(target=provider.serve_forever, daemon=True).start()
        stack.callback(provider.shutdown)
        home = Path(tmp)/'state'
        ws = Path(tmp)/'workspace'
        p = dict(path=str(ws))
        g = body('计算机')
        planet = body('CSAPP', g['id'], '天体', celestial='行星')

        def post(route, **kw):
            return c.post(route, json={**p, **kw})

        def scope():
            return ok(post(G+'/scopes', label='合成', galaxyIds=[g['id']], noteIds=[],
                           maxCalls=20, maxInputChars=300000))['id']

        def grant(value):
            ok(post('/api/v2/changes/scope-grant', scopeId=s, actions=['domain'], allowed=value))

        def expand(version, focus=None, pause=False):
            nonlocal s
            focus = focus or []
            pre = ok(post(M+'/preview', scopeId=s, goal=titles[0], version=version, focus=focus,
                          maxInputChars=50000, maxOutputTokens=8000, timeoutSeconds=5))
            t = ok(post(A+'/start', previewToken=pre['previewToken']))
            if pause:
                assert provider.started.wait(3)
                route = '/api/v2/journal/tasks/analysis/'+t['id']
                active = ok(c.get(route, params=p))
                paused = ok(post(route+'/pause', version=active['version']))['task']
                provider.delay = False
                provider.release.set()
                s = scope()
                fresh = ok(post(M+'/preview', scopeId=s, goal=titles[0], version=version,
                                focus=focus, maxInputChars=50000, maxOutputTokens=8000, timeoutSeconds=5))
                for _ in range(60):
                    r = post(route+'/resume', version=paused['version'], previewToken=fresh['previewToken'])
                    if r.status_code != 409:
                        break
                    sleep(.05)
                t = ok(r)['analysis']
            for _ in range(100):
                if t['status'] != 'running':
                    break
                sleep(.06)
                t = ok(c.get(A+'/tasks/'+t['id'], params=p))
            assert t['status']=='ready', t
            return dict(taskId=t['id'], version=t['version'])

        def preview():
            return ok(post(M+'/import-preview', scopeId=s, graphId=graph['id'],
                           version=graph['version'], selected=ids, planetId=planet['id']))

        def confirm(plan):
            return post(D+'/'+plan['proposalId']+'/confirm', version=plan['version'], requestKey=str(uuid4()))

        def plots():
            return ok(c.get('/api/v2/surface', params={**p,'planetId':planet['id']}))['plots']

        with service(home) as c:
            ok(post('/api/workspace', name='隔离'))
            ok(save(c, ws, [g,planet]))
            ok(c.put(G+'/settings', json={**p,'mode':'local','endpoint':f'http://127.0.0.1:{provider.server_port}/v1','model':'synthetic'}))
            ok(post(G+'/test', kind='native-tools'))
            s = scope()
            denied = post(M+'/preview', scopeId=s, goal=titles[0], version=0,
                          maxInputChars=400000, maxOutputTokens=8000, timeoutSeconds=5)
            assert denied.status_code == 429
            provider.delay = True
            task = expand(0, pause=True)
            with ThreadPoolExecutor(2) as pool:
                a,b = pool.map(lambda _: ok(post(M+'/merge', **task)), range(2))
            assert a==b and len(a['nodes'])==6 and len(a['edges'])==5
            ids = [n['id'] for n in a['nodes'][:2]]
            assert ok(post(M+'/merge', **expand(1, ids)))['version']==1
            stale = ok(post(M+'/preview', scopeId=s, goal=titles[0], version=1, focus=ids,
                            maxInputChars=50000, maxOutputTokens=8000, timeoutSeconds=5))
            grant(True)
            graph = a
            outdated = preview()
            provider.extra = True
            other = expand(1, ids)
            graph = ok(post(M+'/merge', **expand(1, ids)))
            assert post(A+'/start', previewToken=stale['previewToken']).status_code == 409
            assert post(M+'/merge', **other).status_code == 409
            assert len(graph['nodes'])==7 and graph['version']==2
            assert len(graph['history'][-1]['changes']) == 2
            assert confirm(outdated).status_code==409 and not plots()
            grant(False)
            assert post(M+'/import-preview', scopeId=s, graphId=graph['id'], version=2,
                        selected=ids, planetId=planet['id']).status_code==403
            grant(True)
            plan = preview()
            assert post(D+'/preview', proposalId=plan['proposalId'], expectedVersion=1,
                        planetName='tampered').status_code == 409
            grant(False)
            assert confirm(plan).status_code in (403,409) and not plots()
            grant(True)
            plan = preview()
            revised = ok(post(D+'/preview', proposalId=plan['proposalId'], expectedVersion=1,
                              selected=['galaxy','planet',ids[0]]))
            assert confirm(plan).status_code==409
            with ThreadPoolExecutor(2) as pool:
                results = list(pool.map(lambda _: ok(confirm(revised)), range(2)))
            assert results[0]==results[1] and len(plots())==1 and plots()[0]['status']=='pending'
            assert not ok(c.get('/api/v2/changes/relations', params=p))['relations']
        # Exercise the real confirmation transaction with a short test clock window.
        repo = b1_workspace_api.REPO
        (Path(tmp)/'server.py').write_text(
            f"import sys,runpy\nsys.path.insert(0, {str(repo)!r})\n"
            f"import c3_changes\nc3_changes.TTL=2\nrunpy.run_path({str(repo/'server.py')!r}, run_name='__main__')",
            encoding='utf8')
        with patch.object(b1_workspace_api, 'REPO', Path(tmp)), service(home) as c:
            ok(select(c,ws))
            s = scope()
            grant(True)
            short = ok(post(M+'/import-preview', scopeId=s, graphId=graph['id'], version=2,
                            selected=ids[1:], planetId=planet['id']))
            sleep(2.1)
            assert confirm(short).status_code == 409 and len(plots()) == 1
            assert post(D+'/preview', proposalId=short['proposalId'], expectedVersion=1,
                        selected=['galaxy','planet',ids[1]]).status_code == 409
        with service(home) as c:
            ok(select(c,ws))
            s = scope()
            assert ok(c.get(M+'/graphs', params={**p,'scopeId':s}))==[graph]
            empty = ok(post(G+'/scopes', label='empty', galaxyIds=[], noteIds=[],
                            maxCalls=2, maxInputChars=50000))
            assert ok(c.post(M+'/graphs', params={**p,'scopeId':empty['id']})) == []
            assert len(plots())==1
            grant(True)
            assert post(M+'/import-preview', scopeId=s, graphId=graph['id'], version=2,
                        selected=ids, planetId=planet['id']).status_code == 409
            policy = '/api/v2/library/policies'
            rev = ok(c.get(policy, params=p))['revision']
            ok(c.put(policy, json={**p, 'galaxyId':g['id'], 'read':'allow', 'send':'deny',
                                   'expectedRevision':rev}))
            assert post(M+'/preview', scopeId=scope(), goal=titles[0], version=2, focus=ids,
                        maxInputChars=50000, maxOutputTokens=8000, timeoutSeconds=5).status_code==403
        print('G3 knowledge map OK')


if __name__ == '__main__':
    main()
