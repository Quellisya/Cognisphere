"""Fresh saved local model -> single enable -> native proposals and candidate graph.
Only synthetic localhost services; no extraction of source notes or actual API keys.
"""
from s10_actions_api import Provider,ThreadingHTTPServer,Thread,Event,TemporaryDirectory,Path,sleep,uuid4,service,ok,save,body,AG,G,D,M,A
import json,os
from unittest.mock import patch
class Peer(Provider):
 def do_POST(self):
  from io import BytesIO
  raw=self.rfile.read(int(self.headers['Content-Length']));self.server.wires.append(raw)
  original=self.rfile
  try:
   self.rfile=BytesIO(raw);super().do_POST()
  finally:self.rfile=original

def run():
 with TemporaryDirectory() as tmp,ThreadingHTTPServer(('127.0.0.1',0),Peer) as peer:
  peer.variant='domain';peer.calls=[];peer.wires=[];peer.started=Event();peer.release=Event();Thread(target=peer.serve_forever,daemon=True).start()
  home=Path(tmp)/'home';ws=Path(tmp)/'ws';path=dict(path=str(ws));nonce=str(uuid4())
  try:
   with service(home) as c:
    def post(url,**kw):return c.post(url,json={**path,**kw})
    ok(post('/api/workspace',name='合成验收'));ok(save(c,ws,[body('PRIVATE_EXISTING_SKY')]))
    saved=ok(c.put(G+'/settings',json={**path,'mode':'local','model':'fixture','endpoint':f'http://127.0.0.1:{peer.server_port}/v1'}))
    assert saved['nativeTools']=='untested'
    def enable():return ok(post(AG+'/grants/direct/enable',enableId=nonce,allowPaid=False,maxFeeCents=0,expectedRevision=saved['revision']))
    idle=ok(post(AG+'/grants/direct/status'));assert idle['grant'] is None and not peer.calls
    got=enable();g=got['grant']['receipt'];assert g['direct'] and g['purpose']=='task' and g['remaining']['calls']==11,g
    assert got['scope']['galaxyIds']==[] and got['scope']['noteIds']==[] and peer.calls==['cognisphere_connection_probe']
    assert enable()['grant']['receipt']['id']==g['id'] and len(peer.calls)==1
    action={'scopeId':got['scope']['id'],'grantId':g['id'],'timeoutSeconds':8}
    draft=ok(post(AG+'/actions/preview',**action,prompt='为我建一个机器学习知识域'));assert draft['kind']=='domain-preview' and draft['domainProposal']['draft']['route'] and not draft['toolReceipt']['writesPerformed']
    peer.variant='expand';ex=ok(post(AG+'/actions/preview',**action,prompt='拓展高速缓存的知识'));task=ok(post(A+'/start',previewToken=ex['analysisPreview']['previewToken']))
    for _ in range(100):
     if task['status']!='running':break
     sleep(.05);task=ok(c.get(A+'/tasks/'+task['id'],params=path))
    assert task['status']=='ready',task
    graph=ok(post(M+'/merge',taskId=task['id'],version=task['version']));assert len(graph['nodes'])==2 and len(graph['edges'])==1
    assert not ok(c.get('/api/v2/changes/relations',params=path))['relations']
    assert b'PRIVATE_EXISTING_SKY' not in b''.join(peer.wires)
    other=ok(post(AG+'/grants/direct/status',conversationId='new-chat'));assert other['grant']['receipt']['id']!=g['id']
    remaining=other['grant']['receipt']['remaining'];assert remaining['calls']<11,remaining
    n=len(peer.calls)
   with service(home) as c:
    def post(url,**kw):return c.post(url,json={**path,**kw})
    ok(c.post('/api/workspace/open',params=path));again=ok(post(AG+'/grants/direct/status'))
    assert again['grant'] and len(peer.calls)==n
    newer=again['grant']['receipt'];assert newer['id']!=g['id'] and newer['remaining']==remaining,(newer,remaining)
    assert post(AG+'/actions/preview',**action,prompt='stale').status_code in (403,409)
    deny=post(G+'/chat',grantId=newer['id'],scopeId=newer['scopeId'],prompt='hello',materialGrant='forbidden');assert deny.status_code==403 and len(peer.calls)==n,deny.text
    ok(post(AG+'/grants/'+newer['id']+'/revoke',version=newer['version']));assert ok(post(AG+'/grants/direct/status',conversationId='next'))['grant'] is None
    assert post(AG+'/grants/direct/enable',enableId=nonce,allowPaid=False,maxFeeCents=0,expectedRevision=saved['revision']).status_code==409
    for attempt in (dict(prompt='撤回后普通请求'),dict(prompt='撤回后显式允许',allowPaid=True),dict(prompt='旧凭据请求',grantId=newer['id'],scopeId=newer['scopeId'])):
     assert post(G+'/chat',**attempt).status_code in (403,409)
    assert len(peer.calls)==n
   with patch.dict(os.environ,{'COGNISPHERE_LOCAL_FEE':''}),service(home) as c:
    ok(c.post('/api/workspace/open',params=path));before=len(peer.calls)
    blocked=c.post(AG+'/grants/direct/enable',json={**path,'enableId':str(uuid4()),'allowPaid':False,'maxFeeCents':50,'previousFeeCap':0,'expectedRevision':saved['revision']})
    assert blocked.status_code==429 and '上限' in blocked.text and len(peer.calls)==before,blocked.text
    held=ok(c.get(G+'/settings',params=path));assert held['directFeeCap']==50 and held['directManaged'] and not held['directEnabled']
    no_cap=c.post(AG+'/grants/direct/enable',json={**path,'enableId':str(uuid4()),'allowPaid':False,'maxFeeCents':None,'expectedRevision':saved['revision']})
    assert no_cap.status_code==409 and len(peer.calls)==before,no_cap.text
   print('PASS: 50-cent explicit cap with unknown provider price rejects before network')
   print('PASS: first save / metered probe / idempotent one-click / native domain preview / generated candidate graph 2 nodes + 1 edge / blank private scope / new conversation / restart / reject private material and stale token / sticky revoke + replay. Provider requests:',len(peer.calls))
  finally:peer.shutdown()
if __name__=='__main__':run()
