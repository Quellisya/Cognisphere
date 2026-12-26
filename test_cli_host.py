"""Actual S10 grant route + offline subprocess MCP, no paid or installed CLI call."""
import unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import cli_host, guide_api, guide_scopes, library_api, s10_grants
from cli_runner import CodexCliRunner
from test_cli_domain import DomainFixture
from test_cli_runner import setup,wait_for


class HostTest(unittest.TestCase):
    def test_disabled_without_trusted_provider(self):
        with DomainFixture() as f:
            grants=s10_grants.Service(f.domains.home,f.domains.active,f.domains.db,lambda: 1)
            f.tools.maps.analysis.maps=f.tools.maps
            host=cli_host.Service(grants,f.domains,f.tools.maps.analysis)
            self.assertTrue(all(not x['enabled'] for x in host.ready(str(f.root))))
            with self.assertRaises(HTTPException):host.authorize(cli_host.Authorize(path=str(f.root),provider='codex',model='fixture-model',goal='draft',galaxyIds=[],allowUnknownBilling=True,allowDomainPreview=True))

    def test_real_grant_offline_runner_shared_map_and_revoked_c4(self):
        with DomainFixture() as f:
            grants=s10_grants.Service(f.domains.home,f.domains.active,f.domains.db,lambda: 1)
            f.tools.maps.analysis.maps=f.tools.maps
            host=cli_host.Service(grants,f.domains,f.tools.maps.analysis,{'codex':('fixture',None,['fixture-model'])})
            # No native/API model is configured. The CLI provider is a local fixture.
            identity=guide_api.profile_id(f.root)
            original=guide_api.load_profile(f.domains.home,identity)
            self.assertEqual(original['mode'],'skip');self.assertFalse(original['key'])
            try:
                q=dict(path=str(f.root))
                api=FastAPI();api.include_router(grants.routes(lambda:None));client=TestClient(api)
                def grant():
                    issued=host.authorize(cli_host.Authorize(**dict(q,provider='codex',model='fixture-model',goal='expand',galaxyIds=[f.galaxy.id],allowUnknownBilling=True,allowDomainPreview=True)))
                    row=issued['grant'];self.assertEqual(row['transport'],'codex-cli');self.assertEqual(row['remaining']['calls'],1)
                    self.assertEqual(issued['scope']['transport'],'codex-cli');self.assertEqual(issued['scope']['noteIds'],[])
                    return row
                def make_runner(provider, session=None):
                    runner,_=setup(f,CodexCliRunner,mode="incremental" if session and len(host.tasks)>1 else "normal")
                    runner.session=session
                    runner.dispatch=host.tools
                    runner.preflight=host.tools.preflight
                    return runner
                with patch.object(host,'make_runner',side_effect=make_runner):
                    with self.assertRaises(HTTPException):host.authorize(cli_host.Authorize(**dict(q,provider='codex',model='fixture-model',goal='expand',galaxyIds=[f.galaxy.id],allowUnknownBilling=False,allowDomainPreview=True)))
                    g=grant();sid=g['scopeId']
                    with f.context(None) as (root,db):
                        ctx=library_api.context(f.domains.home,root,db);rev=ctx['policy']['revision']
                        for transport,model in [('native',None),('claude-cli','fixture-model'),('codex-cli','other')]:
                            with self.assertRaises(HTTPException):grants.guard(g['id'],identity,original,rev,sid,'domain-draft',transport=transport,model=model)
                        with self.assertRaises(HTTPException):guide_scopes.admit(sid,None,'test',lambda _:1,identity,original,ctx,lambda: self.fail('native charge used CLI scope'))
                    req=cli_host.Start(**dict(q,requestId=str(uuid4()),grantId=g['id'],grantRevision=g['version'],scopeId=sid,provider='codex',model='fixture-model',goal='expand',intent='\u62d3\u5c55CSAPP\u77e5\u8bc6',allowUnknownBilling=True,shareTitles=True))
                    with self.assertRaises(HTTPException):host.start(req.model_copy(update={'goal':'draft'}))
                    started=host.start(req);tid=started['taskId']
                    runner=host.tasks[tid]['runner'];done=wait_for(runner,'completed');self.assertEqual(done['type'],'completed',done)
                    graph=done['receipts'][-1]['graph']
                    self.assertEqual(host.publish(str(f.root),tid,graph['id'],1),graph)
                    selected=[graph['nodes'][0]['id']]
                    proposal=host.preview(str(f.root),tid,graph['id'],1,selected,f.planet.id)
                    host.activate(str(f.root),tid,proposal['proposalId'],proposal['version'])
                    current=client.post('/api/v2/agent/grants/'+g['id']+'/query',json=q).json()
                    self.assertEqual(current['remaining']['calls'],0)
                    revoke=client.post('/api/v2/agent/grants/'+g['id']+'/revoke',json=dict(q,version=current['version']))
                    self.assertEqual(revoke.status_code,200,revoke.text)
                    with self.assertRaises(HTTPException):host.publish(str(f.root),tid,graph['id'],1)
                    response=f.approval_client.post('/api/v2/domain/'+proposal['proposalId']+'/confirm',json=dict(q,version=proposal['version'],requestKey=str(uuid4())))
                    self.assertEqual(response.status_code,409,response.text)
                    host.cancel(str(f.root),tid)
                    second=grant()
                    nxt=req.model_copy(update=dict(requestId=str(uuid4()),grantId=second['id'],scopeId=second['scopeId'],grantRevision=second['version'],shareTitles=False))
                    tid2=host.start(nxt)['taskId'];runner2=host.tasks[tid2]['runner'];done2=wait_for(runner2,'completed')
                    self.assertEqual(done2['type'],'completed',done2)
                    reads=[e for e in runner2.events(tid2) if e['type']=='tool_result' and e['tool']=='knowledge.graph.list']
                    self.assertEqual(len(reads),1)
                    summary=reads[0]['result']['results'][0]
                    self.assertEqual(summary['graphId'],graph['id']);self.assertEqual(summary['version'],1)
                    self.assertEqual(summary['nextNodeOffset'],1);self.assertNotIn('goal',summary)
                    self.assertNotIn('title',summary['nodes'][0]);self.assertNotIn('source',str(summary))
                    graph2=done2['receipts'][-1]['graph'];self.assertEqual(graph2['version'],2)
                    self.assertEqual(host.publish(str(f.root),tid2,graph2['id'],2),graph2)
                    self.assertEqual(len(graph2['nodes']),3)
                    self.assertTrue({n['id'] for n in graph['nodes']} <= {n['id'] for n in graph2['nodes']})
                    with f.context(None) as (root,db):
                        maps,_,_,_=host.analyses.maps.read(root,db,second['scopeId'])
                        self.assertEqual(maps[graph2['id']],graph2)
                    preview=host.preview(str(f.root),tid2,graph2['id'],2,[graph2['nodes'][-1]['id']],f.planet.id)
                    host.activate(str(f.root),tid2,preview['proposalId'],preview['version'])
                    confirmed=f.approval_client.post('/api/v2/domain/'+preview['proposalId']+'/confirm',json=dict(q,version=preview['version'],requestKey=str(uuid4())))
                    self.assertEqual(confirmed.status_code,200,confirmed.text)
                    self.assertEqual(len(confirmed.json()['createdKnowledge']),1)
                    plots=f.client.get('/api/v2/surface',params=dict(q,planetId=f.planet.id)).json()['plots']
                    self.assertEqual({p['status'] for p in plots},{'pending'})
                    with grants.lock:grants.rows[second['id']]['deadline']=0
                    with self.assertRaises(HTTPException):host.status(str(f.root),tid2)
                    third=grant()
                    with f.context(None) as (root,db):
                        guide_scopes.cancel(third['scopeId'],identity,original,library_api.context(f.domains.home,root,db))
                    with self.assertRaises(HTTPException):host.start(req.model_copy(update=dict(requestId=str(uuid4()),scopeId=third['scopeId'],grantId=third['id'],grantRevision=third['version'])))

            finally:
                guide_api.save_profile(f.domains.home,identity,original)

    def test_native_and_cli_grants_cannot_cross_even_with_configured_native_model(self):
        with DomainFixture() as f:
            grants=s10_grants.Service(f.domains.home,f.domains.active,f.domains.db,lambda:1)
            f.tools.maps.analysis.maps=f.tools.maps
            host=cli_host.Service(grants,f.domains,f.tools.maps.analysis,{'codex':('fixture',None,['fixture-model']),'claude':('fixture',None,['fixture-model'])})
            identity=guide_api.profile_id(f.root);original=guide_api.load_profile(f.domains.home,identity)
            profile=dict(original,mode='local',localModel='fixture-model',nativeTools='supported',connection='ready')
            q=dict(path=str(f.root))
            api=FastAPI();api.include_router(grants.routes(lambda:None));client=TestClient(api)
            try:
                guide_api.save_profile(f.domains.home,identity,profile)
                with f.context(None) as(root,db):
                    ctx=library_api.context(f.domains.home,root,db)
                    native=guide_scopes.create(guide_scopes.ScopeRequest(path=str(root),label='Native',galaxyIds=[f.galaxy.id],noteIds=[],maxCalls=3),identity,profile,ctx)
                payload=dict(q,scopeId=native['id'],purpose='task',maxCalls=1,maxInputChars=5000,maxOutputTokens=1000,ttlSeconds=120,allowPaid=True,capabilities=['skill-preview','domain-draft','knowledge-expand'])
                g=client.post('/api/v2/agent/grants',json=payload)
                self.assertEqual(g.status_code,200,g.text);g=g.json();self.assertEqual(g['transport'],'native')
                fixture_runner,_=setup(f,CodexCliRunner)
                with patch.object(host,'make_runner',return_value=fixture_runner):
                    issued=host.authorize(cli_host.Authorize(**dict(q,provider='codex',model='fixture-model',goal='draft',galaxyIds=[f.galaxy.id],allowUnknownBilling=True,allowDomainPreview=True)))
                    req=cli_host.Start(**dict(q,requestId=str(uuid4()),grantId=g['id'],scopeId=native['id'],grantRevision=g['version'],provider='codex',model='fixture-model',goal='draft',intent='fixture CNN',allowUnknownBilling=True))
                    with self.assertRaises(HTTPException):host.start(req)
                    cli=issued['grant'];sid=issued['scopeId']
                    with self.assertRaises(HTTPException):host.start(req.model_copy(update=dict(grantId=cli['id'],scopeId=sid,grantRevision=cli['version'],provider='claude')))
                    denied=client.post('/api/v2/agent/grants',json=dict(payload,scopeId=sid))
                    self.assertEqual(denied.status_code,403,denied.text)
                    with f.context(None) as(root,db):
                        ctx=library_api.context(f.domains.home,root,db)
                        with self.assertRaises(HTTPException):guide_scopes.create(guide_scopes.ScopeRequest(path=str(root),label='Native child',galaxyIds=[f.galaxy.id],noteIds=[],maxCalls=1),identity,profile,ctx,parent_id=sid)
                    guide_api.save_profile(f.domains.home,identity,dict(profile,revision=profile['revision']+1))
                    with self.assertRaises(HTTPException):host.start(req.model_copy(update=dict(grantId=cli['id'],scopeId=sid,grantRevision=cli['version'])))
            finally:
                guide_api.save_profile(f.domains.home,identity,original)
