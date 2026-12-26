"""S10-B actual local service + synthetic native provider, no paid requests."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread,Event
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from pathlib import Path
from time import sleep
from uuid import uuid4
import json
from b1_workspace_api import service,ok,body,save

AG='/api/v2/agent';G='/api/v2/guide';D='/api/v2/domain';M='/api/v2/knowledge-map';A='/api/v2/analysis'
class Provider(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_POST(self):
  req=json.loads(self.rfile.read(int(self.headers['Content-Length'])));tool=(req.get('tools') or [{}])[0].get('function',{}).get('name');self.server.calls.append(tool)
  msg={'content':'合成候选，未核验'}
  if tool=='cognisphere_connection_probe':args={'challenge':'cognisphere-c1-probe'}
  elif tool=='choose_agent_action':
   if self.server.variant=='bad':args=None
   elif self.server.variant=='expand':args=dict(kind='expand-knowledge',expansion=dict(goal='CSAPP cache',version=0,focus=[]))
   else:
    args=dict(kind='draft-domain',domain=dict(mode='domain',galaxyName='AI computing',planetName='CNN',definition='卷积神经网络，用局部权重共享提取特征',scope='卷积到池化与训练验证',route='卷积→池化→训练与评估',knowledge=[dict(id='conv',name='CNN卷积',definition='局部感受野与共享权重'),dict(id='pool',name='CNN池化',definition='空间降采样',dependsOn=['conv'])],relations=[dict(id='pre',source='conv',target='pool',kind='依赖')]))
    if self.server.variant=='incomplete':args['domain'].pop('route')
   if self.server.variant=='delay':self.server.started.set();self.server.release.wait(3)
  elif tool=='analyze_candidates':
   basis=dict(source='合成模型建议',reason='本地协议示例',uncertainty='待验证');args=dict(nodes=[dict(title='Cache hierarchy',**basis),dict(title='Cache line',**basis)],edges=[dict(sourceTitle='Cache hierarchy',targetTitle='Cache line',kind='包含',**basis)])
  else:args=None
  if args is not None:msg={'tool_calls':[dict(id='call-'+str(len(self.server.calls)),type='function',function=dict(name=tool,arguments=json.dumps(args,ensure_ascii=False)))]}
  raw=json.dumps(dict(choices=[dict(message=msg)],usage=dict(completion_tokens=50))).encode();self.send_response(200);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)

def main():
 with TemporaryDirectory() as tmp,ThreadingHTTPServer(('127.0.0.1',0),Provider) as provider:
  provider.variant='domain';provider.calls=[];provider.started=Event();provider.release=Event();Thread(target=provider.serve_forever,daemon=True).start()
  home=Path(tmp)/'state';ws=Path(tmp)/'ws';p=dict(path=str(ws));g=body('AI computing');planet=body('CSAPP',g['id'],'天体',celestial='行星')
  try:
   with service(home) as c:
    def post(url,**kw):return c.post(url,json={**p,**kw})
    ok(post('/api/workspace',name='合成'))
    ok(save(c,ws,[g,planet]));ok(c.put(G+'/settings',json={**p,'mode':'local','endpoint':f'http://127.0.0.1:{provider.server_port}/v1','model':'synthetic'}));ok(post(G+'/test',kind='native-tools'))
    scope=ok(post(G+'/scopes',label='合成动作',galaxyIds=[g['id']],noteIds=[],maxCalls=30,maxInputChars=500000))['id']
    ok(post('/api/v2/changes/scope-grant',scopeId=scope,actions=['domain'],allowed=True))
    def grant(caps=None,calls=10):return ok(post(AG+'/grants',scopeId=scope,purpose='task',maxCalls=calls,maxInputChars=400000,maxOutputTokens=calls*2000,maxFeeCents=0,ttlSeconds=600,allowPaid=False,capabilities=caps or ['skill-preview','domain-draft','knowledge-expand']))
    gr=grant();gid=gr['id'];base={'scopeId':scope,'grantId':gid,'prompt':'帮我创建CNN星球','timeoutSeconds':8}
    preview=ok(post(AG+'/actions/preview',**base));assert preview['kind']=='domain-preview';proposal=preview['domainProposal'];assert proposal['draft']['route'] and proposal['draft']['scope'] and proposal['draft']['definition'];assert len(proposal['draft']['knowledge'])==2 and len(proposal['draft']['relations'])==1
    assert len(ok(c.get('/api/v2/surface',params={**p,'planetId':planet['id']}))['plots'])==0
    result=ok(post(D+'/'+proposal['proposalId']+'/confirm',version=proposal['version'],requestKey=str(uuid4())))
    assert not ok(c.get('/api/v2/changes/relations',params=p))['relations']
    used=ok(post(AG+'/grants/'+gid+'/query'));assert used['remaining']['calls']==gr['remaining']['calls']-1
    provider.variant='bad';assert post(AG+'/actions/preview',**base).status_code==422
    provider.variant='incomplete';assert post(AG+'/actions/preview',**base).status_code==422
    provider.variant='domain';limited=grant(['skill-preview','knowledge-expand']);assert post(AG+'/actions/preview',**{**base,'grantId':limited['id']}).status_code==403
    provider.variant='expand';pre=ok(post(AG+'/actions/preview',**{**base,'prompt':'拓展CSAPP'}));assert pre['kind']=='knowledge-expansion-preview';assert pre['expansionInput']['goal']=='CSAPP cache'
    before=ok(post(AG+'/grants/'+gid+'/query'))['remaining']['calls'];task=ok(post(A+'/start',previewToken=pre['analysisPreview']['previewToken']))
    for _ in range(100):
     if task['status']!='running':break
     sleep(.05);task=ok(c.get(A+'/tasks/'+task['id'],params=p))
    assert task['status']=='ready',task
    graph=ok(post(M+'/merge',taskId=task['id'],version=task['version']));assert len(graph['nodes'])==2 and len(graph['edges'])==1
    after=ok(post(AG+'/grants/'+gid+'/query'))['remaining']['calls'];assert before-after==2,(before,after)
    assert not ok(c.get('/api/v2/changes/relations',params=p))['relations']
    provider.variant='domain';one=grant(calls=1);once={**base,'grantId':one['id']};ok(post(AG+'/actions/preview',**once));prior=len(provider.calls);assert post(AG+'/actions/preview',**once).status_code==429 and len(provider.calls)==prior
    provider.variant='delay';late=grant();late_data={**base,'grantId':late['id']}
    with ThreadPoolExecutor(1) as pool:
     thread=pool.submit(post,AG+'/actions/preview',**late_data);assert provider.started.wait(3);current=ok(post(AG+'/grants/'+late['id']+'/query'));ok(post(AG+'/grants/'+late['id']+'/revoke',version=current['version']));provider.release.set();answer=thread.result();assert answer.status_code==409,answer.text
    print('S10 actual native CNN preview/approval, CSAPP real map, rejection, metering, exhausted and revoked late result PASS')
  except Exception:
   for log in Path(tmp).glob("service-*.log"):print(log.read_text(encoding="utf8",errors="replace")[-10000:])
   raise
  finally:provider.shutdown()
if __name__=='__main__':main()
