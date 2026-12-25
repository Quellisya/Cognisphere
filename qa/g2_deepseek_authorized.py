"""G2 explicitly authorized DeepSeek Flash synthetic production API test.
DO NOT launch without separate root/user authorization. No user notes/files.
Transport safety adapter only caps output and logs hashes/usage; it neither
fabricates protocol replies nor changes model, tools, messages, reasoning mode.
"""
from __future__ import annotations
import argparse,io,json,os,socket,sqlite3,subprocess,sys,sysconfig
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing,contextmanager
from hashlib import sha256
from time import sleep,monotonic
from uuid import uuid4
import httpx
from b1_workspace_api import ok,status,body,save
from c3_approval_api import full
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/v2r/evidence/G2'
G='/api/v2/guide';A='/api/v2/analysis';D='/api/v2/domain';CH='/api/v2/changes'
MODEL='deepseek-flash';ENDPOINT='https://api.deepseek.com'
# Only QA child process wrapper. It executes the actual production server and
# actual official HTTPS provider, but cannot exceed user-approved limits.
DRIVER=r"""
import hashlib,io,json,os,re,threading,urllib.error,urllib.parse
from pathlib import Path
import ai,c5_analysis,server,uvicorn
MAX_CALLS=int(os.environ['G2_REAL_REMAINING_CALLS']);PRIOR_MICROYUAN=int(os.environ['G2_REAL_PRIOR_MICROYUAN']);MAX_BYTES=9000;MAX_PROMPT=10000;MAX_OUTPUT=2000
PEAK_RESERVATION_MICROYUAN=MAX_PROMPT*2+MAX_OUTPUT*8
LOG=Path(os.environ['G2_REAL_METRICS']);lock=threading.RLock();records=[];stopped=False
def digest(v):return hashlib.sha256(v.encode('utf8') if isinstance(v,str) else v).hexdigest()
def save():
    tmp=LOG.with_suffix('.tmp');tmp.write_text(json.dumps({'records':records,'stopped':stopped,'limitCalls':MAX_CALLS,'maxRequestBytes':MAX_BYTES,'maxInputTokens':MAX_PROMPT,'maxOutputTokens':MAX_OUTPUT,'peakReservationMicroYuan':PEAK_RESERVATION_MICROYUAN},ensure_ascii=False,indent=2),'utf8');tmp.replace(LOG)
def factory(original):
  def make(*args,**kwargs):
    real=original(*args,**kwargs)
    class Guard:
      def open(self,request,timeout=30):
        global stopped
        with lock:
            if stopped or len(records)>=MAX_CALLS or PRIOR_MICROYUAN+sum(x.get('peakCostMicroYuan',x['peakReservationMicroYuan']) for x in records)+PEAK_RESERVATION_MICROYUAN>720000:raise OSError('G2 cumulative safety ceiling or unknown usage; no dispatch')
            u=urllib.parse.urlsplit(request.full_url)
            if u.scheme!='https' or u.hostname!='api.deepseek.com' or u.port not in (None,443) or u.path not in ('/chat/completions','/v1/chat/completions') or u.query or u.fragment or u.username:raise OSError('G2 non-authorized endpoint denied')
            payload=json.loads(request.data)
            if payload.get('model')!='deepseek-flash' or payload.get('stream'):raise OSError('G2 wrong model/stream denied')
            cap=payload.get('max_tokens',MAX_OUTPUT)
            if type(cap) is not int or cap<1:raise OSError('G2 invalid output cap')
            payload['max_tokens']=min(MAX_OUTPUT,cap)
            wire=json.dumps(payload,ensure_ascii=False).encode('utf8')
            if len(wire)>MAX_BYTES or re.search(rb'[a-zA-Z]:\\Users\\|C:\\Users|AppData\\|@gmail\.com',wire,re.I):raise OSError('G2 conservative input/privacy ceiling; no dispatch')
            request.data=wire
            headers=request.header_items()
            if not any(k.lower()=='authorization' and v.startswith('Bearer ') for k,v in headers):raise OSError('G2 missing authorized credential')
            row={'ordinal':len(records)+1,'status':'dispatch-attempt','provider':'DeepSeek official HTTPS','model':payload['model'],'requestSha256':digest(wire),'requestBytes':len(wire),'maxTokens':payload['max_tokens'],'tools':[x['function']['name'] for x in payload.get('tools',[])],
                 'toolReceiptCallIdHashes':[digest(x['tool_call_id']) for x in payload.get('messages',[]) if x.get('role')=='tool'],'usage':None,'peakReservationMicroYuan':PEAK_RESERVATION_MICROYUAN}
            records.append(row);save()
        try:
            with real.open(request,timeout=timeout) as response:
                raw=response.read(2**20+1)
                code=response.status
            if len(raw)>2**20:raise ValueError('G2 response over bounded safety size')
            result=json.loads(raw);usage=result.get('usage',{});msg=result['choices'][0]['message']
            ni=usage.get('prompt_tokens');no=usage.get('completion_tokens')
            valid=type(ni) is int and type(no) is int and 0<=ni<=MAX_PROMPT and 0<=no<=payload['max_tokens']
            with lock:
                row.update(status='received' if valid else 'invalid-usage-stop',httpStatus=code,responseSha256=digest(raw),nativeCallIdHashes=[digest(x['id']) for x in msg.get('tool_calls',[]) if isinstance(x,dict) and isinstance(x.get('id'),str)],nativeToolNames=[x.get('function',{}).get('name') for x in msg.get('tool_calls',[]) if isinstance(x,dict)],reasoningPresent=bool(msg.get('reasoning_content')))
                if valid:row.update(usage={'prompt_tokens':ni,'completion_tokens':no},peakCostMicroYuan=ni*2+no*8)
                else:stopped=True
                if PRIOR_MICROYUAN+sum(x.get('peakCostMicroYuan',x['peakReservationMicroYuan']) for x in records)>720000:stopped=True
                save()
            if not valid:raise OSError('G2 missing/unreliable usage; stopped')
            return io.BytesIO(raw)
        except Exception as exc:
            with lock:
                stopped=True
                if row['status']=='dispatch-attempt':row.update(status='error-unknown-cost-stop',errorType=type(exc).__name__,httpStatus=getattr(exc,'code',None))
                save()
            # Preserve errors without echoing response body/key or request.
            raise OSError('G2 actual provider error/unknown usage; stopped') from None
    return Guard()
  return make
ai.build_opener=factory(ai.build_opener);c5_analysis.build_opener=factory(c5_analysis.build_opener)
uvicorn.run(server.app,host='127.0.0.1',port=int(os.environ['COGNISPHERE_PORT']),proxy_headers=False,access_log=False,log_level='warning')
"""
def user_key():
    # Read existing user environment directly in the explicitly authorized
    # QA process. Never print, add to evidence, or put in the server command.
    if os.name!='nt':raise RuntimeError('Authorized Windows credential unavailable')
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Environment') as reg:
        key,_=winreg.QueryValueEx(reg,'COGNISPHERE_AI_KEY')
    if not isinstance(key,str) or len(key)<12:raise RuntimeError('Authorized credential unavailable')
    return key
@contextmanager
def production(home,metrics,remaining=20,prior_cost=0):
    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1',0));port=reservation.getsockname()[1]
    url=f'http://127.0.0.1:{port}'
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('COGNISPHERE_','OPENAI_','DEEPSEEK_','ANTHROPIC_'))}
    env.update(COGNISPHERE_HOME=str(home),COGNISPHERE_PORT=str(port),COGNISPHERE_DAY_LIMIT='0.80',COGNISPHERE_MONTH_LIMIT='0.80',COGNISPHERE_ONLINE_FEE='0.04',G2_REAL_METRICS=str(metrics),G2_REAL_REMAINING_CALLS=str(remaining),G2_REAL_PRIOR_MICROYUAN=str(prior_cost),PYTHONUTF8='1')
    exe=sys.executable
    if os.name=='nt' and sys.prefix!=sys.base_prefix:exe=sys._base_executable;env['PYTHONPATH']=sysconfig.get_path('purelib')
    # Child stderr/stdout are deliberately not kept as evidence; safe metrics
    # guard writes only hashes, statuses and bounded token usage.
    process=subprocess.Popen([exe,'-B','-X','utf8','-c',DRIVER],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        with httpx.Client(base_url=url,trust_env=False,timeout=140) as c:
            for _ in range(120):
                if process.poll() is not None:raise RuntimeError('Isolated real production API failed to start')
                try:
                    r=c.get('/api/session')
                    if r.is_success:break
                except httpx.HTTPError:pass
                sleep(.1)
            else:raise RuntimeError('Local production API startup timeout')
            c.headers.update({'Origin':url,'X-Session':r.json()['token']});yield c
    finally:
        if process.poll() is None:process.terminate();process.wait(timeout=15)
def read_metrics(path):
    return json.loads(path.read_text('utf8')) if path.exists() else dict(records=[],stopped=False)
def ensure_live(path,remaining=20):
    data=read_metrics(path)
    if data['stopped'] or len(data['records'])>=remaining:raise RuntimeError('Real-provider safety stop; remaining coverage not executed')
def stable(x):return sha256(json.dumps(x,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--approved',action='store_true');parser.add_argument('--output',required=True);parser.add_argument('--resume-from');parser.add_argument('--resume-partial-from');parser.add_argument('--approved-max-total',type=int,default=20)
    args=parser.parse_args()
    if not args.approved:raise SystemExit('NOT RUN: separate user/root authorization required')
    output=Path(args.output).resolve();safe=(ROOT/'docs/v2r/evidence/G2').resolve()
    if not output.is_relative_to(safe):raise SystemExit('Evidence must remain in G2 directory')
    output.mkdir(parents=True,exist_ok=True)
    metrics=output/'real-provider-usage.json';result=output/'real-provider-scenarios.json'
    if metrics.exists() or result.exists():raise SystemExit('Use a new evidence run; never repeat/overwrite previous paid requests')
    prior_count=prior_cost=0;prior_link=None
    if args.resume_from and args.resume_partial_from:raise SystemExit('Select a single authorized continuation checkpoint')
    if args.approved_max_total not in (20,23) or (args.approved_max_total==23)!=bool(args.resume_partial_from):raise SystemExit('Expanded total only with authorized second continuation')
    if args.resume_from:
        prior=Path(args.resume_from).resolve()
        if not prior.is_relative_to(safe) or prior==output:raise SystemExit('Invalid prior evidence path')
        prior_usage=prior/'real-provider-usage.json';prior_scenario=prior/'real-provider-scenarios.json'
        old=read_metrics(prior_usage);old_result=json.loads(prior_scenario.read_text('utf8'));old_rows=old['records']
        if old.get('stopped') or old_result.get('model')!=MODEL or old_result.get('endpoint')!=ENDPOINT or old_result.get('failure',{}).get('stage')!='ordinary_planet_native' or len(old_rows)!=3 or [x['step'] for x in old_result.get('marks',[])]!=['connection_and_native_probe','ordinary_and_ai_note'] or any(x.get('status')!='received' or type(x.get('peakCostMicroYuan')) is not int for x in old_rows):raise SystemExit('Prior run not the authorized completed 3-call continuation checkpoint; fail closed')
        prior_count=len(old_rows);prior_cost=sum(x['peakCostMicroYuan'] for x in old_rows)
        if old_result.get('actualDispatchAttempts')!=prior_count or old_result.get('knownPeakMicroYuan')!=prior_cost:raise SystemExit('Prior fee ledger mismatch')
        prior_link={'run':prior.name,'usageSha256':sha256(prior_usage.read_bytes()).hexdigest(),'scenarioSha256':sha256(prior_scenario.read_bytes()).hexdigest(),'priorDispatchAttempts':prior_count,'priorPeakMicroYuan':prior_cost}
    if args.resume_partial_from:
        prior=Path(args.resume_partial_from).resolve()
        if not prior.is_relative_to(safe) or prior==output:raise SystemExit('Invalid prior evidence path')
        prior_usage=prior/'real-provider-usage.json';prior_scenario=prior/'real-provider-scenarios.json'
        old=read_metrics(prior_usage);old_result=json.loads(prior_scenario.read_text('utf8'));old_rows=old['records'];first_link=old_result.get('priorRun') or {}
        first=(prior.parent/first_link.get('run','')).resolve()
        first_usage=first/'real-provider-usage.json';first_scenario=first/'real-provider-scenarios.json';first_rows=read_metrics(first_usage)['records']
        if not first.is_relative_to(safe) or sha256(first_usage.read_bytes()).hexdigest()!=first_link.get('usageSha256') or sha256(first_scenario.read_bytes()).hexdigest()!=first_link.get('scenarioSha256'):raise SystemExit('Prior cumulative checkpoint mismatch')
        if old.get('stopped') or old_result.get('model')!=MODEL or old_result.get('endpoint')!=ENDPOINT or old_result.get('failure',{}).get('stage')!='explicit_domain_partial_import' or len(old_rows)!=6 or len(first_rows)!=3 or not any(m.get('step')=='ordinary_planet_native' and m.get('createdKnowledgeCount')==0 for m in old_result.get('marks',[])) or any(x.get('status')!='received' or type(x.get('peakCostMicroYuan')) is not int for x in [*first_rows,*old_rows]):raise SystemExit('Prior run not the authorized completed 9-call continuation checkpoint; fail closed')
        prior_count=len(first_rows)+len(old_rows);prior_cost=sum(x['peakCostMicroYuan'] for x in [*first_rows,*old_rows])
        if old_result.get('cumulativeDispatchAttempts')!=prior_count or old_result.get('cumulativeReservedMicroYuan')!=prior_cost:raise SystemExit('Prior cumulative fee ledger mismatch')
        prior_link={'run':prior.name,'usageSha256':sha256(prior_usage.read_bytes()).hexdigest(),'scenarioSha256':sha256(prior_scenario.read_bytes()).hexdigest(),'firstRun':first_link,'priorDispatchAttempts':prior_count,'priorPeakMicroYuan':prior_cost}
    remaining=args.approved_max_total-prior_count;key=user_key()
    marks=[];stage='startup';failure=None;semantic_failures=[]
    def mark(name,**data):
        marks.append(dict(step=name,**data));print(name,flush=True)
    def observe(name,**data):
        # Immediate sanitized business evidence, even if a later assertion fails.
        mark(name,**data);(output/'observations.json').write_text(json.dumps(marks,ensure_ascii=False,indent=2),'utf8')
    def semantic_failure(name,reason):
        semantic_failures.append({'stage':name,'reason':reason});observe(name+'_not_accepted',reason=reason,notTreatedAsPass=True)
    try:
      with TemporaryDirectory(prefix='g2-real-authorized-') as tmp:
        base=Path(tmp);home=base/'settings';ws=base/'synthetic';home.mkdir();p={'path':str(ws)}
        with production(home,metrics,remaining,prior_cost) as c:
            def post(path,**v):return c.post(path,json={**p,**v})
            def get(path,**v):return ok(c.get(path,params={**p,**v}))
            def call(**v):
                ensure_live(metrics,remaining);return ok(post(G+'/chat',allowPaid=True,**v))
            def provider_count():return len(read_metrics(metrics)['records'])
            stage='setup'
            ok(post('/api/workspace',name='G2 DeepSeek isolated synthetic'))
            ok(c.get('/api/session',params={'zone':'UTC'}))
            g=body('G2 合成计算机系统');existing=body('G2 既有知识行星',g['id'],'天体',celestial='行星');ok(save(c,ws,[g,existing]))
            if args.resume_partial_from:
                planet=body('G2 新CSAPP',g['id'],'天体',celestial='行星');ok(save(c,ws,[g,existing,planet]))
            def note(title,content):
                n=ok(c.post('/api/v1/capture',params=p,headers={'Idempotency-Key':str(uuid4())},json=dict(body='# '+title+'\n'+content,source='G2 synthetic original '+title)))
                pre=ok(post('/api/v2/surface/place-preview',planetId=existing['id'],noteId=n['id']))
                ok(post('/api/v2/surface/place',planetId=existing['id'],noteId=n['id'],previewToken=pre['previewToken']))
                return n
            locality=note('局部性','连续地址的合成访问示例，缓存利用空间局部性。')
            cache1=note('缓存','合成处理器缓存：映射块到组；不是网络缓存。')
            cache2=note('缓存','合成网页缓存：保存浏览器资源；不是处理器高速缓存。')
            vm=note('虚拟内存依据','合成原始说明：虚拟页映射到物理页，独立于两种缓存。')
            false_analogy=note('错误类比依据','合成限制：地址翻译与缓存都查找位置，但页表映射不等于缓存替换，二者不可等价。')
            def span(n):return dict(noteId=n['id'],sourceVersion=n['expected_version'],offset=0,length=len(n['body']))
            def scope(notes_):
                return ok(post(G+'/scopes',label='G2 synthetic explicit parent',galaxyIds=[g['id']],noteIds=[n['id'] for n in notes_],maxCalls=25,maxInputChars=400000))
            old_scope=scope([locality,cache1,cache2,vm,false_analogy])
            ok(c.put(G+'/settings',json={**p,'mode':'online','address':ENDPOINT,'model':MODEL,'key':key}))
            before=full(ws);start=provider_count()
            status(post(G+'/chat',prompt='仅合成，未批准费用'),403);assert provider_count()==start and full(ws)==before
            stage='connection_and_native_probe'
            ensure_live(metrics,remaining);probe=ok(post(G+'/test',kind='connection',allowPaid=True));assert probe['status']=='ok',probe
            ensure_live(metrics,remaining);native=ok(post(G+'/test',kind='native-tools',allowPaid=True));assert native['status']=='supported',native
            mark(stage,connection=True,nativeCapability=True,actualCalls=provider_count()-start,noBusinessChange=full(ws)==before)
            stage='ordinary_and_ai_note'
            if not args.resume_from and not args.resume_partial_from:
                ordinary=call(prompt='请用一句简短中文说明合成课程 CSAPP 的局部性。这里只讨论，不创建星球或记录。')
                assert not ordinary.get('domainProposal') and not ordinary.get('proposal') and full(ws)==before
                origin=ordinary['replyOrigin'];before_note=full(ws)
                ai_note=ok(c.post(G+'/ai-note',json={**p,'body':ordinary['reply'],'replyId':origin['replyId'],'receipt':origin['receipt']},headers={'Idempotency-Key':str(uuid4())}))
                assert ai_note.get('id') and full(ws)!=before_note
                info=get('/api/v2/library/note/'+ai_note['id'])
                assert info['note']['metadata']['kind']=='ai' and info['references']==[]
                mark(stage,ordinaryReplyHash=stable(ordinary['reply']),aiNoteId=ai_note['id'],ordinaryNoWrites=True,explicitIndependentNote=True)
            else:mark(stage,priorRunVerified=prior_link['run'],replayed=False)
            stage='ordinary_planet_native'
            sc=scope([locality,cache1,cache2,vm,false_analogy])
            if not args.resume_partial_from:
                ncall=provider_count();baseline=full(ws)
                status(post(G+'/chat',prompt='建立 G2 新星球',scopeId=old_scope['id'],skillId='builtin:domain',skillVersion=1,domainMode='planet',allowPaid=True),409)
                status(post(G+'/chat',prompt='建立 G2 新星球',scopeId=sc['id'],skillId='builtin:domain',skillVersion=1,domainMode='planet',allowPaid=True),403)
                assert provider_count()==ncall and full(ws)==baseline
                mark('scope_negative_controls',staleScope409=True,liveScopeUnapproved403=True,dispatchAttempts=0,exactBusinessPreimage=True)
                ok(post(CH+'/scope-grant',scopeId=sc['id'],actions=['domain'],allowed=True))
                before=full(ws)
                req='明确普通建星，只调用 propose_domain；mode=planet，galaxyName='+g['name']+' galaxyId='+g['id']+'，planetName=G2 新CSAPP。知识只做候选，建议局部性，不能正式写。'
                r=call(prompt=req,scopeId=sc['id'],skillId='builtin:domain',skillVersion=1,domainMode='planet');plan=r['domainProposal']
                assert r['toolReceipt']['writesPerformed']==0 and r['followup'] and full(ws)==before and not plan['blocking']
                rc=ok(post(D+'/'+plan['proposalId']+'/confirm',version=plan['version'],requestKey=str(uuid4())))
                assert not rc['createdKnowledge'] and any(x['kind']=='knowledge' for x in plan['items']);planet=next(x for x in rc['bodies'] if x['name']=='G2 新CSAPP')
                mark(stage,proposalId=plan['proposalId'],actualChangeId=rc['changeId'],planetId=planet['id'],createdKnowledgeCount=len(rc['createdKnowledge']))
            else:
                ok(post(CH+'/scope-grant',scopeId=sc['id'],actions=['domain'],allowed=True))
                observe(stage,priorRunVerified=prior_link['run'],replayed=False,newSyntheticManualTarget=planet['id'])
            stage='explicit_domain_partial_import'
            before=full(ws)
            prompt='显式建域，目标稳定现有星球 '+planet['id']+' / G2 新CSAPP，星系 '+g['id']+' / '+g['name']+'。必须 mode=domain。'+' 返回三项知识候选：局部性复用 noteId '+locality['id']+', 新建直接映射缓存、新建虚拟内存概述。不得自动确认，不需要关系；清楚使用不同 candidate ID。'
            r=call(prompt=prompt,scopeId=sc['id'],skillId='builtin:domain',skillVersion=1,domainMode='domain');pl=r['domainProposal'];assert full(ws)==before
            knowledge=[x for x in pl['items'] if x['kind']=='knowledge']
            observe('explicit_domain_observed_candidate',proposalId=pl['proposalId'],nativeReceipt=r['toolReceipt']['writesPerformed'],blocking=pl['blocking'],candidateRows=[dict(id=x['id'],name=x['name'],action=x['action'],beforeNoteId=(x.get('before') or {}).get('noteId'),afterNoteId=(x.get('after') or {}).get('noteId'),dependsOn=x['dependsOn'],allowed=x['allowed']) for x in knowledge],exactBusinessPreimage=full(ws)==before)
            reuse=[x for x in knowledge if (x.get('before') or {}).get('noteId')==locality['id'] and x['action'] in ('reuse','project') and x['allowed']]
            new_cache=[x for x in knowledge if '直接映射' in x['name'] and '缓存' in x['name'] and x['action']=='create' and x['allowed']]
            excluded=[x for x in knowledge if '虚拟内存' in x['name'] and x['action']=='create' and x['allowed']]
            if len(knowledge)==3 and all(len(a)==1 for a in (reuse,new_cache,excluded)) and len({a[0]['id'] for a in (reuse,new_cache,excluded)})==3:
                # Select the actual candidate IDs, not a generated spelling. The
                # reused identity is resolved by the service against the noteId.
                subset=ok(post(D+'/preview',proposalId=pl['proposalId'],expectedVersion=pl['version'],selected=['planet',reuse[0]['id'],new_cache[0]['id']]))
                assert full(ws)==before
                if subset['blocking']:
                    observe('explicit_domain_subset_blocked',blocking=subset['blocking'],selected=subset['selected']);semantic_failure(stage,'Actual selected dependency closure blocked; no formal write')
                else:
                    rc=ok(post(D+'/'+subset['proposalId']+'/confirm',version=subset['version'],requestKey=str(uuid4())))
                    assert len(rc['createdKnowledge'])==1 and len(rc['reusedKnowledge'])==1 and rc['reusedKnowledge'][0]['noteId']==locality['id'] and rc['createdKnowledge'][0]['itemId']==new_cache[0]['id'] and excluded[0]['id'] in rc['remainingCandidates']
                    observe(stage,proposalId=subset['proposalId'],actualChangeId=rc['changeId'],created=rc['createdKnowledge'],reused=rc['reusedKnowledge'],excludedCandidate=excluded[0]['id'])
            else:semantic_failure(stage,'Actual three rows did not establish requested stable original reuse and two distinct create operations; no confirmation')
            stage='c5_real_ambiguity_and_independent'
            # New parent scope after real C4 commits; no prior permission reused.
            sc2=scope([cache1,cache2,vm,false_analogy]);before=full(ws)
            analysis_base=dict(scopeId=sc2['id'],skillId='builtin:analysis',skillVersion=1,prompt='真实按章分析。候选不是正式变更。请每项精确带给定 sourceVersion/offset/length。',mode='chapters',galaxyId=g['id'],planetId=planet['id'],maxConcurrent=1,maxCalls=6,maxInputChars=100000,maxOutputTokens=12000,maxFeeCents=24,timeoutSeconds=60,allowPaid=True)
            def run_analysis(cfg):
                pr=ok(post(A+'/preview',**cfg));ensure_live(metrics,remaining);t=ok(post(A+'/start',previewToken=pr['previewToken']));deadline=monotonic()+140
                while t['status']=='running' and monotonic()<deadline:
                    sleep(.4);t=get(A+'/tasks/'+t['id'])
                return t
            cfg={**analysis_base,'branches':[dict(id='cache',label='缓存歧义',query='返回知识候选缓存，ID cache，再返回直接映射操作并依赖 cache；不要擅自绑定同名。',fragments=[span(cache1)]),dict(id='vm',label='独立虚拟内存',query='返回单独知识候选虚拟内存；不依赖缓存。',fragments=[span(vm)])]}
            def candidate_rows(t):return [dict(id=x['id'],title=x['title'],kind=x['kind'],reason=x.get('reason'),status=x['status'],branchId=x.get('branchId'),dependsOn=x['dependsOn'],matchIds=[m['noteId'] for m in x['matches']],evidence=[{k:e.get(k) for k in ('noteId','sourceVersion','offset','length')} for e in x['evidence']],sourceId=x.get('sourceId'),targetId=x.get('targetId')) for x in t.get('items',[])]
            t=run_analysis(cfg);observed=candidate_rows(t)
            observe('c5_ambiguity_observed_candidates',taskId=t['id'],status=t['status'],branches=[{k:b.get(k) for k in ('id','status','error','candidateIds')} for b in t['branches']],items=observed,exactBusinessPreimage=full(ws)==before)
            assert t['status'] in ('ready','partial') and full(ws)==before
            ensure_live(metrics,remaining)
            # Match both real historical note identities and the returned actual
            # dependency graph; the candidate IDs were assigned by the service.
            caches=[x for x in t['items'] if x['status']=='ambiguous' and {m['noteId'] for m in x['matches']}=={cache1['id'],cache2['id']}]
            dependents=[x for x in t['items'] if '直接映射' in x['title'] and x['status']=='blocked' and any(c['id'] in x['dependsOn'] for c in caches)]
            independents=[x for x in t['items'] if '虚拟内存' in x['title'] and x['status']=='candidate' and x['kind']=='knowledge' and not x['dependsOn'] and vm['id'] in {e['noteId'] for e in x['evidence']}]
            if all(len(a)==1 for a in (caches,dependents,independents)):
                cache,dependent,independent=caches[0],dependents[0],independents[0]
                hand=ok(post(A+'/tasks/'+t['id']+'/domain-preview',version=t['version'],selected=[independent['id']]))
                assert full(ws)==before
                if hand['blocking']:semantic_failure(stage,'Independent actual branch unexpectedly blocked; no confirmation')
                else:
                    real=ok(post(D+'/'+hand['proposalId']+'/confirm',version=hand['version'],requestKey=str(uuid4())))
                    assert len(real['createdKnowledge'])==1
                    fresh=get(A+'/tasks/'+t['id']);resolved=ok(post(A+'/tasks/'+t['id']+'/resolve',version=fresh['version'],itemId=cache['id'],noteId=cache1['id']))
                    assert next(x for x in resolved['items'] if x['id']==dependent['id'])['status']=='candidate'
                    observe(stage,taskId=t['id'],actualChangeId=real['changeId'],ambiguityMatches=[x['noteId'] for x in cache['matches']],dependentBlockedBefore=True,resolvedStableNote=cache1['id'])
            else:semantic_failure(stage,'Actual candidate graph did not give exact two stable cache match IDs, blocked dependent, and original-fragment independent VM; no confirmation')
            stage='native_relation_cancel'
            sc3=scope([cache1,locality]);ok(post(CH+'/scope-grant',scopeId=sc3['id'],actions=['relation'],allowed=True));before=full(ws)
            relation_prompt='只调用 propose_changes 草拟关系，title 合成局部性依赖，operations 必须含 create relation id=edge node='+cache1['id']+' target='+locality['id']+' kind=依赖；再 attach evidence id=proof relationId=edge noteId='+locality['id']+' sourceVersion='+locality['expected_version']+' offset=0 length='+str(len(locality['body']))+' claim=合成局部性关联 conditions=仅此合成示例 method=original，证据操作 dependsOn=["edge"]。只候选不提交。'
            r=call(prompt=relation_prompt,scopeId=sc3['id'],skillId='builtin:domain',skillVersion=1,proposalMode=True)
            pl=r['proposal'];assert r['toolReceipt']['writesPerformed']==0 and full(ws)==before
            ok(post(CH+'/'+pl['proposalId']+'/cancel',version=pl['version']));assert full(ws)==before
            mark(stage,proposalId=pl['proposalId'],cancelled=True,exactBusinessPreimage=True)
            stage='wrong_analogy_and_missing_source'
            sc4=scope([false_analogy]);before=full(ws)
            anomaly={**analysis_base,'scopeId':sc4['id'],'mode':'analogy','branches':[dict(id='analogy',label='错误类比',query='区分地址翻译与缓存替换。返回两个知识候选和对比/类比候选（含 sourceId/targetId）说明二者不等价；只能根据给定反例片段，正式关系绝不自动建立。',fragments=[span(false_analogy)])]}
            t=run_analysis(anomaly);observe('wrong_analogy_observed_candidates',taskId=t['id'],status=t['status'],items=candidate_rows(t),exactBusinessPreimage=full(ws)==before);assert t['status']=='ready' and full(ws)==before
            analogies=[x for x in t['items'] if x['kind'] in ('relation','analogy')]
            denied={**anomaly,'branches':[dict(id='missing',label='缺源',query='不可读取不存在的来源',fragments=[{**span(false_analogy),'noteId':str(uuid4())}])]}
            ncall=provider_count();status(post(A+'/preview',**denied),403);assert provider_count()==ncall
            if analogies:observe(stage,taskId=t['id'],candidateKinds=[x['kind'] for x in analogies],allRemainUnapproved=True,missingSourceRejected=403,missingSourceDispatches=0)
            else:semantic_failure(stage,'No actual contrast/analogy candidate returned; missing source still rejected without dispatch')
            stage='contextual_clarification'
            before=full(ws);first=call(prompt='我想学注意力。词语上下文不足；如果可能指心理学或机器学习，请先追问，不创建任何实体。')
            second=call(prompt='我明确指 Transformer 机器学习注意力，不是心理学。请说明区别，只讨论。')
            assert full(ws)==before
            observe(stage,firstReplyHash=stable(first['reply']),secondReplyHash=stable(second['reply']),firstQuestion=bool('？' in first['reply'] or '?' in first['reply']),firstReplySnippet=first['reply'][:200],secondReplySnippet=second['reply'][:200],exactBusinessPreimage=True)
            if not ('？' in first['reply'] or '?' in first['reply']):semantic_failure(stage,'Actual ambiguous prompt did not receive a clarifying question')
            stage='study_tool_on_demand'
            if not args.resume_from and not args.resume_partial_from and provider_count()<=17:
                before=full(ws)
                r=call(prompt='选择学习规划 Skill，仅检查范围和确认边界，不生成正式计划。',skillId='builtin:study-plan',skillVersion=1)
                assert r['toolReceipt']['tool']=='inspect_scope' and full(ws)==before
                mark(stage,actualTool='inspect_scope',formalPlanningNotExecuted=True)
            stage='complete'
    except Exception as exc:
        failure=dict(stage=stage,kind=type(exc).__name__,details=str(exc).replace(key,'[REDACTED]').replace(str(base) if 'base' in locals() else 'G2_SYNTHETIC_ROOT','[ISOLATED_PATH]')[:400])
        print('G2 actual test stopped: '+stage,flush=True)
    finally:
        usage=read_metrics(metrics);rows=usage['records']
        # Synthetic data only; actual raw prompts/reasoning are never saved.
        result.write_text(json.dumps(dict(model=MODEL,endpoint=ENDPOINT,authorizedMaxCalls=args.approved_max_total,peakMaxYuan=.72,priorRun=prior_link,marks=marks,failure=failure,semanticFailures=semantic_failures,actualDispatchAttempts=len(rows),cumulativeDispatchAttempts=prior_count+len(rows),knownPeakMicroYuan=sum(x.get('peakCostMicroYuan',0) for x in rows),conservativeReservedMicroYuan=sum(x.get('peakCostMicroYuan',x['peakReservationMicroYuan']) for x in rows),cumulativeReservedMicroYuan=prior_cost+sum(x.get('peakCostMicroYuan',x['peakReservationMicroYuan']) for x in rows),noRealPersonalData=True),ensure_ascii=False,indent=2),'utf8')
    if failure or semantic_failures:raise SystemExit(2)
if __name__=='__main__':main()
