import contextlib,json,os,socket,subprocess,sys,time
from pathlib import Path
from uuid import uuid4
B=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(B));sys.path.insert(0,str(B/'qa'))
from qa.e3_independent_provider import owned_peer,Expected,MODEL,task_result,UNAUTHORIZED
from qa.b1_workspace_api import body,save
import httpx

def run(folder):
 # The requested fresh test folder must not exist; never open an existing user workspace.
 folder.mkdir(exist_ok=False)
 ws=folder/'workspace'
 with socket.socket() as sk:sk.bind(('127.0.0.1',0));port=sk.getsockname()[1]
 url='http://127.0.0.1:'+str(port)
 env={k:v for k,v in os.environ.items() if not k.upper().startswith(('COGNISPHERE_','DEEPSEEK_','OPENAI_','ANTHROPIC_')) and not k.lower().endswith('_proxy')}
 env.update(COGNISPHERE_HOME=str(folder/'home'),COGNISPHERE_PORT=str(port),COGNISPHERE_LOCAL_FEE="0",COGNISPHERE_DAY_LIMIT="1000",COGNISPHERE_MONTH_LIMIT="1000",COGNISPHERE_AI_URL="https://example.invalid")
 clock=folder/'clock';clock.write_text('0',encoding='utf8')
 shim="""
from datetime import datetime as RealDateTime,timedelta
from pathlib import Path
import verification,echoes,contributions,weekly,e6_reviews
p=Path(%r)
class FixtureClock(RealDateTime):
 @classmethod
 def now(cls,tz=None):return RealDateTime.now(tz)+timedelta(days=int(p.read_text('utf8')))
for module in (verification,echoes,contributions,weekly,e6_reviews):module.datetime=FixtureClock
""" % str(clock)
 entry="import sys,runpy;sys.path[:0]="+repr([str(B)])+";exec("+repr(shim)+");runpy.run_path("+repr(str(B/'server.py'))+",run_name='__main__')"
 with (folder/'server.log').open('xb') as log,owned_peer() as (peer,endpoint),httpx.Client(base_url=url,trust_env=False,timeout=8) as c:
  p=subprocess.Popen([sys.executable,'-B','-X','utf8','-c',entry],env=env,cwd=folder,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  try:
   for _ in range(100):
    if p.poll() is not None:raise RuntimeError('server died; see server.log')
    try:
     rr=c.get('/api/session')
     if rr.is_success:break
    except httpx.TransportError:pass
    time.sleep(.08)
   else:raise RuntimeError('server not ready')
   c.headers.update({'Origin':url,'X-Session':rr.json()['token']})
   def ok(r):assert r.is_success,(r.request.url,r.status_code,r.text[:700]);return r.json()
   q={'path':str(ws)}
   def post(route,**kw):return ok(c.post(route,json=q|kw))
   def get(route,**kw):return ok(c.get(route,params=q|kw))
   post('/api/workspace',name='E3 synthetic assessment integrity')
   g=body('Synthetic galaxy');planet=body('Synthetic knowledge planet',g['id'],'天体',celestial='行星')
   ok(save(c,ws,[g,planet]))
   guide='/api/v2/guide';gp='/api/v2/agent/grants';ev='/api/v2/learning/evaluation/tasks/'
   saved=ok(c.put(guide+'/settings',json=q|dict(mode='local',endpoint=endpoint,model=MODEL)))
   peer.queue.append(Expected('probe',None))
   enabled=post(gp+'/direct/enable',enableId=str(uuid4()),expectedRevision=saved['revision'],maxFeeCents=0,allowPaid=False)
   first=enabled['grant']['receipt'];assert first['direct'] and first['remaining']['calls']==11,first
   def auth():return dict(requestKey=str(uuid4()))
   def make(name,std):
    n=ok(c.post('/api/v1/capture',params=q,headers={'Idempotency-Key':str(uuid4())},json={'body':'# '+name+'\n\nOnly synthetic knowledge, not user notes. '+UNAUTHORIZED,'source':name}))
    a=dict(planetId=planet['id'],noteId=n['id'])
    tok=post('/api/v2/surface/place-preview',**a)['previewToken']
    post('/api/v2/surface/place',**a,previewToken=tok)
    plot=next(x for x in get('/api/v2/surface',planetId=planet['id'])['plots'] if x['noteId']==n['id'])
    t=ok(c.post('/api/v1/tasks',params=q,json=dict(body_id=plot['knowledgeId'],source='学习日志',evidence='Synthetic evidence '+name,scope=name,difficulty='普通知识学习',output='Synthetic output '+name,criteria=[{'dimension':'理解','standard':std}])))
    return t['id']
   def ask(t,qu):
    s=get(ev+t)['state'];peer.queue.append(Expected('question',lambda b:task_result(b,question=qu)))
    return post(ev+t+'/turn',**auth(),revision=s['revision'],action='ask')
   def answer(t,a,kind='grade',score=4,**kw):
    s=get(ev+t)['state'];peer.queue.append(Expected(kind,lambda b:task_result(b,score=score),contains=(a,)))
    return c.post(ev+t+'/turn',json={**q,**auth(),'revision':s['revision'],'action':'answer' if kind=='grade' else 'appeal','answer':a,'mode':'独立',**kw})
   reviews='/api/v2/learning/reviews'
   def counts():return (len(get(reviews)['units']),len([x for x in get('/api/v1/contributions') if x['kind']=='M']),get('/api/v2/civilization/overview')['sourceSummary']['byKind']['M']['count'])
   print('initial',counts(),flush=True)
   t=make('Cache principle','说明原理');ask(t,'请解释为什么缓存命中？')
   before=counts();r=answer(t,'1');s=get(ev+t)['state'];after=counts()
   outcome=dict(http=r.status_code,stateRevision=s['revision'],historyPasses=[h['passed'] for h in s['history']],countsBefore=before,countsAfter=after)
   print('bare response',json.dumps(outcome),flush=True)
   assert r.status_code==422 and r.json()['detail']['code']=='explanation-evidence-required' and s['current'] and s['revision']==1 and not s['history'] and after==before,(r.text,s)
   print('visible correction',r.json()['detail'],flush=True)
   good='所需缓存块已驻留，并且该行有效且标记与地址匹配，所以不必从下一级再取。'
   rr=ok(answer(t,good));assert rr['state']['history'][-1]['passed'] and counts()==tuple(x+1 for x in before)
   unit=get(reviews)['units'][0];peer.queue.append(Expected('review',lambda b:task_result(b,score=4),contains=('1',)))
   rv=post(reviews+'/units/'+unit['id']+'/turn',**auth(),cycle=unit['cycle'],revision=unit['revision'],answer='1',early=True)
   print('review receipt',rv.get('event',{}).get('outcome'),rv.get('event',{}).get('evidenceConflict'),flush=True)
   assert rv['event']['evidenceConflict']=='explanation-required' and not rv['event']['rewardEligible'] and not rv['event']['consumesCycle']
   clock.write_text('21',encoding='utf8')
   peer.queue.append(Expected('review',lambda b:task_result(b,score=4),contains=(good,)))
   due=get(reviews)['due'];assert due,due
   unit=due[0]
   review=post(reviews+'/units/'+unit['id']+'/turn',**auth(),cycle=unit['cycle'],revision=unit['revision'],answer=good,early=False)
   assert review['receiptId'] and review['event']['consumesCycle'] and review['event']['rewardEligible'],review
   live=post(gp+'/direct/status')['grant']['receipt'];assert live['remaining']['calls']==12-len(peer.trace),(live,len(peer.trace))
   assert len(peer.trace)==6 and get(ev+t)['provider']['directEnabled'] and get(reviews)['provider']['directEnabled']
   post(gp+'/'+live['id']+'/revoke',version=live['version'])
   denied=make('Revoked','说明原理');before=len(peer.trace)
   r=c.post(ev+denied+'/turn',json={**q,**auth(),'action':'ask','revision':get(ev+denied)['state']['revision']})
   assert r.status_code==403 and len(peer.trace)==before,r.text
   assert not peer.errors and not peer.queue,(peer.errors,[e.kind for e in peer.queue])
   print('PASS','native localhost calls',len(peer.trace),'external=0','counts',counts(),flush=True)
  finally:
   if p.poll() is None:p.terminate()
   p.wait(timeout=8);print('stopped pid',p.pid,flush=True)
if __name__=='__main__':
 if len(sys.argv)!=2:raise SystemExit('Provide a fresh, nonexistent directory for synthetic test data.')
 run(Path(sys.argv[1]).resolve())
