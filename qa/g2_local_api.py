"""G2 final-production independent CPU replay. No Chrome, personal data, or external provider."""
from __future__ import annotations
from contextlib import closing,contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from hashlib import sha256
from uuid import uuid4
from time import monotonic,sleep
import json,os,sqlite3,subprocess,sys
from b1_workspace_api import service,ok,status,body,save
from c3_approval_api import full

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/v2r/evidence/G2'
G='/api/v2/guide';A='/api/v2/analysis';D='/api/v2/domain';CH='/api/v2/changes'
class Evidence:
    def __init__(self):self.timeline=[]
    def mark(self,name,**data):self.timeline.append(dict(name=name,**data));print(name,flush=True)
    def save(self,p):p.write_text(json.dumps(self.timeline,ensure_ascii=False,indent=2),'utf8')
class Provider(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        assert self.path=='/v1/chat/completions' and 'Authorization' not in self.headers
        req=json.loads(self.rfile.read(int(self.headers['Content-Length'])));self.server.calls.append(req)
        name=req['tools'][0]['function']['name'] if req.get('tools') else None
        if self.server.mode=='http-fail':
            self.send_response(503);self.end_headers();return
        if name:
            if name=='cognisphere_connection_probe':args={'challenge':'cognisphere-c1-probe'}
            elif name=='inspect_scope':args={'scope':'G2 isolated native scope'}
            elif name=='propose_domain':args=self.server.draft
            elif name=='analyze_candidates':
                context=json.loads(req['messages'][1]['content']);span=context['fragments'][0]
                args={'items':[dict(id='only',kind='knowledge',title='G2 合成候选',reason='原始位置仅候选',evidence=[{k:span[k] for k in ('noteId','sourceVersion','offset','length')}])]}
            else:raise AssertionError('unexpected tool '+name)
            if self.server.mode=='wrong-tool' and name!='cognisphere_connection_probe':name='arbitrary_write'
            msg={'tool_calls':[{'id':'native-g2-'+str(len(self.server.calls)),'type':'function','function':{'name':name,'arguments':json.dumps(args,ensure_ascii=False)}}]}
        elif req['messages'][-1]['role']=='tool':
            last=req['messages'][-1];receipt=json.loads(last['content'])
            assert last['tool_call_id']==req['messages'][-2]['tool_calls'][0]['id']
            assert receipt['writesPerformed']==0 and receipt['confirmationRequired'] is True
            msg={'content':'合成后继回执：尚未批准'}
        else:msg={'content':'{"plan":"普通文本，不是原生调用或审批"}'}
        raw=json.dumps({'choices':[{'message':msg}],'usage':{'completion_tokens':31}},ensure_ascii=False).encode()
        self.send_response(200);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
@contextmanager
def meter(**env):
    old={k:os.environ.get(k) for k in env}
    for k,v in env.items():
        if v is None:os.environ.pop(k,None)
        else:os.environ[k]=v
    try:yield
    finally:
        for k,v in old.items():
            if v is None:os.environ.pop(k,None)
            else:os.environ[k]=v
def rows(home):
    path=home/'usage.db'
    if not path.exists():return []
    with closing(sqlite3.connect(path)) as db:
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='calls'").fetchone() is None:return []
        return [dict(model=m,feeCents=f) for m,f in db.execute('SELECT model,fee FROM calls ORDER BY rowid')]
def only_tools(req):return [x['function']['name'] for x in req.get('tools',[])]
def local_checks(evidence):
    provider=ThreadingHTTPServer(('127.0.0.1',0),Provider);provider.calls=[];provider.mode='normal';provider.draft={}
    Thread(target=provider.serve_forever,daemon=True).start()
    try:
      with TemporaryDirectory(prefix='g2-protocol-') as tmp:
        box=Path(tmp);endpoint=f'http://127.0.0.1:{provider.server_port}/v1'
        def isolate(c,ws):
            p={'path':str(ws)};ok(c.post('/api/workspace',json={**p,'name':'G2 fixed protocol synthetic'}));ok(c.get('/api/session',params={'zone':'UTC'}))
            ok(c.put(G+'/settings',json={**p,'mode':'local','endpoint':endpoint,'model':'synthetic-G2'}));return p
        def post(c,p,path,**kw):return c.post(path,json={**p,**kw})
        # Real accounting for rejected protocol, successful two-call exchange,
        # supplier error, and hard global cap. Prices are synthetic test
        # environment values; no real money or provider is involved.
        with meter(COGNISPHERE_LOCAL_FEE='0.01',COGNISPHERE_DAY_LIMIT='0.06',COGNISPHERE_MONTH_LIMIT='0.06',COGNISPHERE_ONLINE_FEE=None):
          home=box/'meter-home';ws=box/'meter-workspace';start=len(provider.calls)
          with service(home) as c:
            p=isolate(c,ws);baseline=full(ws)
            assert ok(post(c,p,G+'/test',kind='native-tools'))['status']=='supported'
            ordinary=ok(post(c,p,G+'/chat',prompt='普通合成交流'));assert not ordinary.get('proposal') and not ordinary.get('domainProposal')
            provider.mode='wrong-tool'
            status(post(c,p,G+'/chat',prompt='伪工具',skillId='builtin:domain',skillVersion=1),422)
            assert len(provider.calls)-start==3 and len(rows(home))==3 and full(ws)==baseline
            provider.mode='normal';reply=ok(post(c,p,G+'/chat',prompt='仅真实只读协议',skillId='builtin:domain',skillVersion=1))
            assert reply['followup'] and reply['toolReceipt']['writesPerformed']==0 and len(provider.calls)-start==5
            provider.mode='http-fail'
            status(post(c,p,G+'/chat',prompt='实际供应商错误'),502)
            provider.mode='normal'
            status(post(c,p,G+'/chat',prompt='本地预算已耗尽'),429)
            counted=rows(home);assert len(counted)==6 and all(r['feeCents']==1 for r in counted) and len(provider.calls)-start==6
            assert full(ws)==baseline
            evidence.mark('AT04_AT08_fixed_protocol_actual_admissions_and_failure_cost',providerRequests=6,meterRows=counted,totalSyntheticFeeCents=6,realMoneySpent=0,failedNativeCalls=1,failedHTTPCalls=1,capRejectedStatus=429,capRejectedRequests=0,exactBusinessPreimage=True,wireToolNames=[only_tools(r) for r in provider.calls[start:]])
        # Unknown online fee and paid consent: deliberately target loopback
        # with HTTPS. No external domain even if a negative regresses.
        with meter(COGNISPHERE_LOCAL_FEE='0',COGNISPHERE_DAY_LIMIT='1.00',COGNISPHERE_MONTH_LIMIT='1.00',COGNISPHERE_ONLINE_FEE=None):
          home=box/'unknown-home';ws=box/'unknown-workspace';start=len(provider.calls)
          with service(home) as c:
            p=isolate(c,ws);base=full(ws)
            ok(c.put(G+'/settings',json={**p,'mode':'online','address':f'https://127.0.0.1:{provider.server_port}/v1','model':'synthetic-online-denied','key':'synthetic-g2-unusable-key'}))
            status(post(c,p,G+'/chat',prompt='无付费批准'),403)
            status(post(c,p,G+'/chat',prompt='批准本次但费用未知受硬预算限制',allowPaid=True),429)
            assert len(provider.calls)==start and rows(home)==[] and full(ws)==base
            evidence.mark('AT08_unknown_online_fee_blocks_before_any_transport',unapprovedStatus=403,unknownFeeUnderCapStatus=429,providerRequests=0,meterRows=0,realMoneySpent=0,exactBusinessPreimage=True)
        # Tool discovery is scope-dependent, not permission to execute.
        with meter(COGNISPHERE_LOCAL_FEE='0.02',COGNISPHERE_DAY_LIMIT='0.50',COGNISPHERE_MONTH_LIMIT='0.50',COGNISPHERE_ONLINE_FEE=None):
          home=box/'scope-home';ws=box/'scope-workspace';start=len(provider.calls)
          with service(home) as c:
            p=isolate(c,ws);ok(post(c,p,G+'/test',kind='native-tools'))
            g=body('G2 合成系统星系');planet=body('G2 CSAPP',g['id'],'天体',celestial='行星');ok(save(c,ws,[g,planet]))
            n=ok(c.post('/api/v1/capture',params=p,headers={'Idempotency-Key':str(uuid4())},json=dict(body='# 合成原文\n只允许选中的源',source='synthetic.md')))
            pre=ok(post(c,p,'/api/v2/surface/place-preview',planetId=planet['id'],noteId=n['id']));ok(post(c,p,'/api/v2/surface/place',planetId=planet['id'],noteId=n['id'],previewToken=pre['previewToken']))
            sc=ok(post(c,p,G+'/scopes',label='G2 fixed parent',galaxyIds=[g['id']],noteIds=[n['id']],maxCalls=12,maxInputChars=250000))
            def discover():return {x['id'] for x in ok(c.get(G+'/scopes/'+sc['id']+'/tools',params=p))['capabilities']}
            antes=discover();base=full(ws);ncall=len(provider.calls)
            short=ok(post(c,p,G+'/chat',prompt='创建 CSAPP 星球'))
            assert not short.get('domainProposal') and not only_tools(provider.calls[-1]) and full(ws)==base
            status(post(c,p,G+'/chat',prompt='创建 CSAPP 星球',skillId='builtin:domain',skillVersion=1,scopeId=sc['id'],domainMode='planet'),403)
            assert len(provider.calls)==ncall+1 and full(ws)==base and 'propose_domain' not in antes
            ok(post(c,p,CH+'/scope-grant',scopeId=sc['id'],actions=['domain'],allowed=True));after=discover();assert 'propose_domain' in after
            provider.draft=dict(mode='planet',galaxyId=g['id'],galaxyName=g['name'],planetName='G2 未批准候选',knowledge=[])
            native=ok(post(c,p,G+'/chat',prompt='@Skill 课程建域 创建星球',skillId='builtin:domain',skillVersion=1,scopeId=sc['id'],domainMode='planet'))
            assert native['domainProposal'] and only_tools(provider.calls[-2])==['propose_domain'] and not only_tools(provider.calls[-1]) and full(ws)==base
            # Learning-plan registered capability is read-only inspect pending
            # E1. Do NOT call a fake unimplemented tool or say it executed.
            study=ok(post(c,p,G+'/chat',prompt='切换学习规划',skillId='builtin:study-plan',skillVersion=1))
            assert study['toolReceipt']['tool']=='inspect_scope' and only_tools(provider.calls[-2])==['inspect_scope'] and not only_tools(provider.calls[-1]) and full(ws)==base
            registr=ok(c.get(G+'/skills',params=p))
            study_cap=next(x for x in registr['capabilities'] if x['id']=='draft_learning_plan')
            evidence.mark('AT05_scope_discovery_and_dynamic_selected_wire_tools',beforeGrant=sorted(antes),afterGrant=sorted(after),ordinaryShortTools=[],ordinaryShortIsOnlyText=True,withoutGrantStatus=403,withoutGrantRequests=0,explicitNativeTools=['propose_domain'],followupTools=[],studyLoaded=['inspect_scope'],studyPlanExecutionAvailable=study_cap.get('availableInC1'),exactBusinessPreimage=True,limitation='short instruction is read-only discussion; actual plan execution E1 not available')
            # Branch fee inside total scope: admitted first candidate call
            # consumes the entire approved synthetic fee; next follow-up
            # is not dispatched, no candidate/graph becomes a fact.
            f=dict(noteId=n['id'],sourceVersion=n['expected_version'],offset=0,length=len(n['body']))
            task_req=dict(scopeId=sc['id'],skillId='builtin:analysis',skillVersion=1,prompt='C5 合成费用上限',mode='chapters',galaxyId=g['id'],planetId=planet['id'],maxConcurrent=1,maxCalls=3,maxInputChars=100000,maxOutputTokens=3000,maxFeeCents=2,timeoutSeconds=3,allowPaid=False,branches=[dict(id='one',label='单章',query='仅允许一次付费',fragments=[f])])
            pr=ok(post(c,p,A+'/preview',**task_req));count=len(provider.calls);usage_before=len(rows(home))
            task=ok(post(c,p,A+'/start',previewToken=pr['previewToken']));until=monotonic()+8
            while task['status']=='running' and monotonic()<until:
                sleep(.1);task=ok(c.get(A+'/tasks/'+task['id'],params=p))
            assert task['status']=='failed' and task['usage']['calls']==1 and task['usage']['estimatedFeeCents']==2
            assert len(provider.calls)==count+1 and len(rows(home))==usage_before+1 and full(ws)==base and not task['items']
            evidence.mark('AT08_branch_hard_fee_budget_actual_charge_before_followup',actualTaskUsage=task['usage'],providerRequests=1,additionalMeterRows=1,additionalSyntheticFeeCents=2,followupRejectedRequests=0,branchStatus=task['branches'][0]['status'],exactBusinessPreimage=True,realMoneySpent=0)
    finally:provider.shutdown()
def main():
    OUT.mkdir(parents=True,exist_ok=True);ev=Evidence()
    # Strip all inherited provider, budget, workspace and key configuration.
    for key in list(os.environ):
        if key.upper().startswith(('COGNISPHERE_','OPENAI_','DEEPSEEK_','ANTHROPIC_')):os.environ.pop(key,None)
    with TemporaryDirectory(prefix='g2-atomic-') as tmp:
        import c3_browser,c4_browser
        root=Path(tmp);box=root/'c3';box.mkdir()
        c3_browser.clock_expiry_and_interrupt(ev,box,None)
        box=root/'c4';box.mkdir();c4_browser.c4_real_crash_check(ev,box)
    local_checks(ev);ev.save(OUT/'local-api-native-atomic-fee.json')
    print('G2 independent fixed protocol / real process interruption / fee PASS (real commercial provider unresolved)',flush=True)
if __name__=='__main__':main()
