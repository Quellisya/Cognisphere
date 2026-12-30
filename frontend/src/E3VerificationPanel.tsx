import {E6InitialSelf} from './E6InitialSelf'
import {useText} from './Display'
import {useEffect,useRef,useState} from 'react'
import {E3AuthorizationControls} from './E3AuthorizationControls'
import {
 E3Error,loadEvaluation,evaluationTurn,cancelEvaluation,grantReady,grantFields,prepareAssessmentGrant,assessmentCovers,refreshAssessmentGrant,requestKey,cliSelectionReady,cliTurn,
 type AssessmentAccess,type AssessmentGrant,type EvaluationRecord,type EvaluationAction,type EvaluationTurnInput,type EvaluationGrade,type E3Execution,type E3CliSelection,type QuestionLanguage
} from './E3EvaluationClient'
import './e3-assessment.css'
type E3VerificationProps=AssessmentAccess&{taskId:string;criterionIndex?:number;onChanged?:()=>void}
const errorText=(e:unknown)=>e instanceof Error?e.message:'未取得实际核验回执。'
export function E3VerificationPanel(props:E3VerificationProps){return <Scoped key={JSON.stringify([props.path,props.workspaceId,props.profileInstanceId,props.taskId])} {...props}/>}
function Scoped({path,token,workspaceId,profileInstanceId,taskId,criterionIndex,onChanged}:E3VerificationProps){
 const t=useText()
 const original:AssessmentAccess={path,token,workspaceId,profileInstanceId}
 const [initialSelfIndex,setInitialSelfIndex]=useState<number>(),[record,setRecord]=useState<EvaluationRecord|null>(),[reload,setReload]=useState(0),[projectUnknown,setProjectUnknown]=useState(false)
 const [questionLanguage,setQuestionLanguage]=useState<QuestionLanguage|'interface'>('interface')
 const [execution,setExecution]=useState<E3Execution>('native'),[cliSelection,setCliSelection]=useState<E3CliSelection>()
 const [grant,setGrant]=useState<AssessmentGrant>(),[answer,setAnswer]=useState(''),[mode,setMode]=useState<EvaluationTurnInput['mode']>('独立')
 const [artifact,setArtifact]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[pending,setPending]=useState<string>(),[cancelPending,setCancelPending]=useState(false)
 const [retryFresh,setRetryFresh]=useState(false)
 const current=record?.state.current,project=record?.projectOutcome
 const pin:AssessmentAccess={...original,...(record?{workspaceId:record.workspaceId,profileInstanceId:record.profileInstanceId}:{})}
 const direct=record?.provider.directEnabled===true
 const nativeLive=direct?!!record?.scopeTarget.eligible&&record.provider.nativeTools==='supported':grantReady(grant,record?.provider)&&!!grant&&!!record&&assessmentCovers(grant.target,record.scopeTarget),cliLive=cliSelectionReady(cliSelection,record?.cliProviders,record?.scopeTarget)
 const live=!projectUnknown&&(execution==="cli"?cliLive:nativeLive)
 const allowedArtifact=!record?.plotBound&&(!project||project.artifactAvailable)
 const mayUseArtifact=artifact&&allowedArtifact
 const requiredArtifactSatisfied=!project?.requiresArtifact||mayUseArtifact
 const running=useRef<string|null>(null),last=useRef<{fingerprint:string;key:string;body?:EvaluationTurnInput;revision:number}|undefined>(undefined),mounted=useRef(true)
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false}},[])
 useEffect(()=>{
  const c=new AbortController()
  setRecord(undefined);setError('');setProjectUnknown(false);setArtifact(false)
  void loadEvaluation({...original,signal:c.signal},taskId).then(value=>{if(!c.signal.aborted){if(last.current&&last.current.revision!==value.state.revision){last.current=undefined;setRetryFresh(false)}setRecord(value)}}).catch(e=>{if(!c.signal.aborted){setRecord(null);setError(errorText(e))}})
  return()=>c.abort()
 },[path,token,workspaceId,profileInstanceId,taskId,reload])
 async function submit(action:EvaluationAction,extra:Partial<EvaluationTurnInput>={}){
  if(!record||running.current)return
  const modelAction=action==='ask'||action==='answer'||action==='appeal'
  if(modelAction&&(!live||!record.scopeTarget.eligible)){setError('此项暂不能核验，请查看 AI 服务设置或知识依据。');return}
  if(modelAction&&action!=='ask'&&!requiredArtifactSatisfied){setError('本项个人实践或关系核验需明确授权当前可用的实际证据；若源已失效，请先回到项目补证。');return}
  const input={action,revision:record.state.revision,...(action==='ask'?{questionLanguage:questionLanguage==='interface'?(document.documentElement.lang==='en'?'en' as const:'zh-CN' as const):questionLanguage}:{}),...(modelAction?(execution==="cli"&&cliSelection?{cli:cliTurn(cliSelection)}:grant&&!direct?grantFields(grant):{}):{}),...(modelAction?{includeArtifact:mayUseArtifact}:{}),...extra}
  const fingerprint=JSON.stringify({...input,grantVersion:undefined}),previous=last.current
  if(previous&&previous.revision===record.state.revision&&!retryFresh&&previous.fingerprint!==fingerprint){setError('上一请求结果尚未明确。请保留原作答重试，或重新读取实际记录。');return}
  const replay=!!previous&&previous.revision===record.state.revision&&!retryFresh&&previous.fingerprint===fingerprint
  const key=replay?previous!.key:requestKey()
  last.current={fingerprint,key,revision:record.state.revision,body:replay?previous!.body:undefined};setRetryFresh(false);running.current=key;setPending(key);setError('');setNotice('')
  try{
   const verified=!last.current?.body&&modelAction&&execution==='native'&&!direct&&grant?.reusable?await prepareAssessmentGrant(pin,grant,record.scopeTarget):undefined
   const body=last.current?.body??{...input,...(verified?grantFields(verified):{}),requestKey:key}
   if(last.current?.key===key)last.current.body=body
   const result=await evaluationTurn(pin,taskId,body,record.criteria.length)
   if(!mounted.current)return
   setRecord(old=>old?{...old,state:result.state,managed:true}:old)
   if(record.projectOutcome){
    setProjectUnknown(true)
    try{const fresh=await loadEvaluation(pin,taskId);if(!mounted.current)return
     if(!fresh.projectOutcome||fresh.projectOutcome.projectId!==record.projectOutcome.projectId||fresh.projectOutcome.itemId!==record.projectOutcome.itemId)throw Error("项目核验绑定已变化")
     setRecord(old=>({...fresh,cliProviders:fresh.cliProviders.map(row=>{const prior=old?.cliProviders.find(r=>r.provider===row.provider&&r.canStart&&r.models.every(m=>row.models.includes(m)));return prior??row})}))
     if(!fresh.projectOutcome.artifactAvailable)setArtifact(false)
     setProjectUnknown(false)
    }catch{setError("实际核验回执已保存，但当前项目依据状态尚未重新读取。")}
   }
   last.current=undefined
   if(action==='answer'||action==='skip'||action==='end'){setAnswer('');setMode('独立')}
   setNotice(direct?'本次核验已完成。':'实际核验回执：'+result.receiptId+(result.replayed?' · 重复请求已核对':'')+(result.cliReceipt?' · 实际外部 CLI · 单次授权 '+result.cliReceipt.authorization.grantId+' · 外部用量/费用未知':''))
   if(direct&&action==='answer'&&!record.projectOutcome&&!result.replayed&&result.state.history.at(-1)?.passed&&!result.state.current&&new Set(result.state.history.filter(h=>h.passed).map(h=>h.index)).size<record.criteria.length&&result.state.count<(result.state.limit??0)){
    const nextKey=requestKey();setPending(nextKey);running.current=nextKey
    const nextInput:EvaluationTurnInput={action:'ask',revision:result.state.revision,requestKey:nextKey,questionLanguage:questionLanguage==='interface'?(document.documentElement.lang==='en'?'en':'zh-CN'):questionLanguage,includeArtifact:mayUseArtifact}
    const {requestKey:_requestKey,...nextFingerprint}=nextInput
    last.current={fingerprint:JSON.stringify(nextFingerprint),key:nextKey,revision:result.state.revision,body:nextInput}
    try{
     const next=await evaluationTurn(pin,taskId,nextInput,record.criteria.length)
     if(mounted.current){last.current=undefined;setRetryFresh(false);setRecord(old=>old?{...old,state:next.state,managed:true}:old)}
    }catch(e){if(mounted.current){setRetryFresh(e instanceof E3Error&&e.retryFresh);setError(errorText(e))}}
    finally{if(running.current===nextKey)running.current=key}
   }
   onChanged?.();window.dispatchEvent(new Event('memory-change'))
  }catch(e){if(mounted.current){setRetryFresh(e instanceof E3Error&&e.retryFresh);setError(errorText(e))}}
  finally{
   if(modelAction&&execution==="native"&&grant)try{const next=await refreshAssessmentGrant(pin,grant);if(mounted.current)setGrant(old=>old?.binding.receipt.id===next.binding.receipt.id?next:old)}catch{/* receipt not assumed renewed */}
   if(running.current===key){running.current=null;if(mounted.current){setPending(undefined);setCancelPending(false)}}
  }
 }
 async function cancel(){
  if(!pending||cancelPending)return
  setCancelPending(true)
  try{await cancelEvaluation(pin,taskId,pending);if(mounted.current)setNotice('已请求取消；以最终实际回执为准。')}
  catch(e){if(mounted.current)setError(errorText(e));setCancelPending(false)}
 }
 if(!record)return <section className="e3-assessment" data-testid="e3-verification-panel">{record===null?<><p role="alert">{error||'当前真实核验不可用。'}</p><button type="button" onClick={()=>setReload(r=>r+1)}>重新读取核验</button></>:<p role="status">正在读取当前实际核验记录…</p>}</section>
 const passed=new Set(record.state.history.filter(h=>h.passed).map(h=>h.index)),historicalComplete=passed.size===record.criteria.length
 const complete=project?project.status==="verified"&&!projectUnknown:historicalComplete
 const currentCount=project?Number(complete):passed.size
 return <section className="e3-assessment" aria-label="独立成果核验" data-testid="e3-verification-panel" data-e3-task-id={record.taskId}>
  <h3>{projectUnknown?'当前项目状态待重新读取':project?project.status==='verified'?(project.formalEligible?'项目当前独立核验有效':'独立核验有效（非正式掌握）'):project.status==='needs-evidence'?'当前项目依据待补证':project.status==='not-met'?'项目当前核验未通过':'项目待独立核验':complete?'全部必要标准已通过':passed.size?'已有部分通过':'待取独立证据'}</h3>
  {project&&<aside data-testid='e4-project-outcome' className='e3-summary'><p>{project.reason??'项目当前证据状态以实际回执为准。'}</p><p>当前独立证据根 {project.currentEvidenceRoots.length} 个 · 历史独立核验保留，不因来源撤回自动删除。</p>{project.receiptId&&<small>实际项目核验回执 · {project.receiptId}</small>}{project.requiresArtifact&&<p>{project.artifactAvailable?'本项回答与复评须明确允许使用对应实际证据。':'原始依据不可用。请返回项目补证或恢复实际来源，不能以旧历史判定当前通过。'}</p>}</aside>}
  <p>仅按其他资料阅读或模型解释不计掌握。已有核验记录 {record.state.history.length} 项，当前合格 {currentCount}/{record.criteria.length} 项。</p>
  {record.state.credited!==undefined&&<p>实际抵扣到期复习：{record.state.credited} 项</p>}
  <ol className="e3-criteria">{record.criteria.map((c,i)=><li key={i} data-criterion-index={i} data-focused={i===criterionIndex?'true':undefined}><strong>{c.dimension} · {project?(complete?'当前通过':passed.has(i)?'历史曾通过 · 当前待补证':'待补证'):passed.has(i)?'通过':'待补证'}</strong><p>{c.standard}</p>{!passed.has(i)&&<button type="button" className="v2rw-text-button" aria-expanded={initialSelfIndex===i} onClick={()=>setInitialSelfIndex(old=>old===i?undefined:i)}>首次独立核验自评（可选）</button>}{initialSelfIndex===i&&<E6InitialSelf access={pin} taskId={record.taskId} criterionIndex={i} revision={record.state.revision} onChanged={onChanged}/>}</li>)}</ol>
  {record.provider.directEnabled===undefined?<>  <E3AuthorizationControls access={pin} provider={record.provider} target={record.scopeTarget} grant={grant} onGrant={setGrant} label="独立核验" disabled={!!pending} execution={execution} onExecution={m=>{setExecution(m);setCliSelection(undefined)}} cliProviders={record.cliProviders} cliSelection={cliSelection} onCliSelection={setCliSelection} onCliProviders={rows=>setRecord(old=>old?{...old,cliProviders:rows}:old)}/></>:!direct?<p>请在 AI 服务设置启用向导后开始核验。</p>:record.provider.nativeTools!=='supported'?<p>当前模型不支持核验，请更换 AI 服务。</p>:null}
  {!record.plotBound&&<label className="e3-check"><input type="checkbox" disabled={!!pending||!record.scopeTarget.eligible||!allowedArtifact} checked={mayUseArtifact} onChange={e=>setArtifact(e.target.checked)}/>{direct?"附上本项已提交的成果证据（可选）":project?"明确允许本次核验使用项目已授权的实际证据范围（否则仅冻结标准和必要作答）":"明确允许本次核验使用已提交的成果原文（否则仅冻结标准和必要作答）"}</label>}
  <fieldset disabled={!!pending} className="e3-verification-turn">
   <legend>{t("独立作答")}</legend>
   {current?<><h4>{record.criteria[current.index]?.dimension} · 第 {record.state.count}/{record.state.limit??'—'} 题</h4><p className="e3-content-text">{current.question}</p>
    <label>{t("作答方式")}<select value={mode} onChange={e=>setMode(e.target.value as EvaluationTurnInput['mode'])}>
     {['独立','提示后','开卷','自评'].map(v=><option key={v}>{v}</option>)}</select></label>
    <label>{t("本题回答")}<textarea value={answer} rows={4} maxLength={16000} onChange={e=>setAnswer(e.target.value)}/></label>
    <div className="e3-actions"><button type="button" disabled={!live||!answer.trim()||!requiredArtifactSatisfied} onClick={()=>void submit('answer',{answer,mode})}>{retryFresh?"重新发起核验（可能再次计费）":t("提交实际核验回答")}</button><button type="button" onClick={()=>void submit('skip')}>{t("跳过本题")}</button></div>
   </>:!complete&&!historicalComplete&&<><label>出题语言 / Question language<select value={questionLanguage} onChange={e=>setQuestionLanguage(e.target.value as QuestionLanguage|'interface')}><option value="interface">跟随界面 / Follow interface</option><option value="zh-CN">简体中文</option><option value="en">English</option></select></label><button type="button" disabled={!live} onClick={()=>void submit('ask')}>{retryFresh?'重新发起出题（可能再次计费）':t(record.state.history.length?'补证核验':'开始独立核验')}</button></>}
   {!complete&&record.state.count>0&&<button type="button" onClick={()=>void submit('end')}>提前结束</button>}
  </fieldset>
  {pending&&<button type="button" disabled={cancelPending} onClick={()=>void cancel()}>{cancelPending?'已请求取消':'取消本次评估调用'}</button>}
  {record.state.history.length>0&&<section aria-label="实际核验历史"><h4>历次版本与补证</h4>{record.state.history.map((h,i)=><details className="e3-grade" key={i}>
   <summary>{record.criteria[h.index].dimension} · {h.mode} · {h.passed?(project?'历史判定通过':'当前通过'):(project?'历史未通过':'当前待补证')}</summary>
   <p className="e3-content-text">{h.question}</p>{h.answer&&<details><summary>原作答</summary><p className="e3-content-text">{h.answer}</p></details>}
   {[...(h.versions??[]),h].map((v,n)=><GradeView key={n} grade={v} label={n===0?'原判':'复评 '+n}/>)}
   {!current&&h.score!==undefined&&<form className="e3-appeal" onSubmit={e=>{e.preventDefault();const data=new FormData(e.currentTarget);void submit('appeal',{target:i,objection:String(data.get('objection')??''),answer:String(data.get('supplement')??'')})}}>
    <label>核验异议<textarea required maxLength={2000} name="objection"/></label><label>独立补证说明<textarea required maxLength={16000} name="supplement"/></label>
    <p>仅读取本题历史与明确补证。复评保留原判版本。</p><button type="submit" disabled={!live||!!pending||!requiredArtifactSatisfied}>{retryFresh?"重新发起复评（可能再次计费）":"提交本项复评"}</button>
   </form>}
  </details>)}</section>}
  {notice&&<p role="status">{notice}</p>}
  {error&&<p role="alert">{error} <button type="button" disabled={!!pending} onClick={()=>setReload(r=>r+1)}>重新读取实际记录</button></p>}
 </section>
}
function GradeView({grade,label}:{grade:EvaluationGrade;label:string}){return <article className="e3-grade-version">
 <strong>{label} · {grade.score==null?'未取得实际分数':grade.score+'/4'} · {grade.passed===true?'通过':grade.passed===false?'未通过':'待核验'}</strong>
 {grade.at!=null&&<small> · {typeof grade.at==='number'?new Date(grade.at*1000).toLocaleString():grade.at}</small>}
 {grade.reason&&<p>{grade.reason}</p>}{grade.objection&&<p>异议：{grade.objection}</p>}{grade.supplement&&<details><summary>补证说明</summary><p>{grade.supplement}</p></details>}
 {grade.evaluationReceipt&&<small>实际评估回执 · {grade.evaluationReceipt.id}</small>}
 </article>}
