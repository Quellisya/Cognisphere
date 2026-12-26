import {useEffect,useRef,useState} from 'react'
import {E3AuthorizationControls} from './E3AuthorizationControls'
import {
 loadEvaluation,evaluationTurn,cancelEvaluation,grantReady,grantFields,refreshAssessmentGrant,requestKey,cliSelectionReady,cliTurn,
 type AssessmentAccess,type AssessmentGrant,type EvaluationRecord,type EvaluationAction,type EvaluationTurnInput,type EvaluationGrade,type E3Execution,type E3CliSelection
} from './E3EvaluationClient'
import './e3-assessment.css'
type E3VerificationProps=AssessmentAccess&{taskId:string;criterionIndex?:number;onChanged?:()=>void}
const errorText=(e:unknown)=>e instanceof Error?e.message:'未取得实际核验回执。'
export function E3VerificationPanel(props:E3VerificationProps){return <Scoped key={JSON.stringify([props.path,props.workspaceId,props.profileInstanceId,props.taskId])} {...props}/>}
function Scoped({path,token,workspaceId,profileInstanceId,taskId,criterionIndex,onChanged}:E3VerificationProps){
 const original:AssessmentAccess={path,token,workspaceId,profileInstanceId}
 const [record,setRecord]=useState<EvaluationRecord|null>(),[reload,setReload]=useState(0)
 const [execution,setExecution]=useState<E3Execution>('native'),[cliSelection,setCliSelection]=useState<E3CliSelection>()
 const [grant,setGrant]=useState<AssessmentGrant>(),[answer,setAnswer]=useState(''),[mode,setMode]=useState<EvaluationTurnInput['mode']>('独立')
 const [artifact,setArtifact]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[pending,setPending]=useState<string>(),[cancelPending,setCancelPending]=useState(false)
 const current=record?.state.current
 const pin:AssessmentAccess={...original,...(record?{workspaceId:record.workspaceId,profileInstanceId:record.profileInstanceId}:{})}
 const nativeLive=grantReady(grant,record?.provider),cliLive=cliSelectionReady(cliSelection,record?.cliProviders,record?.scopeTarget)
 const live=execution==="cli"?cliLive:nativeLive
 const running=useRef<string|null>(null),last=useRef<{fingerprint:string;key:string}|undefined>(undefined),mounted=useRef(true)
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false}},[])
 useEffect(()=>{
  const c=new AbortController()
  setRecord(undefined);setError('')
  void loadEvaluation({...original,signal:c.signal},taskId).then(value=>{if(!c.signal.aborted)setRecord(value)}).catch(e=>{if(!c.signal.aborted){setRecord(null);setError(errorText(e))}})
  return()=>c.abort()
 },[path,token,workspaceId,profileInstanceId,taskId,reload])
 async function submit(action:EvaluationAction,extra:Partial<EvaluationTurnInput>={}){
  if(!record||running.current)return
  const modelAction=action==='ask'||action==='answer'||action==='appeal'
  if(modelAction&&(!live||!record.scopeTarget.eligible)){setError('请先明确授权当前核验对象的实际模型调用。');return}
  const input={action,revision:record.state.revision,...(modelAction?(execution==="cli"&&cliSelection?{cli:cliTurn(cliSelection)}:grant?grantFields(grant):{}):{}),...(modelAction?{includeArtifact:artifact}:{}),...extra}
  const fingerprint=JSON.stringify(input),key=last.current?.fingerprint===fingerprint?last.current.key:requestKey()
  last.current={fingerprint,key};running.current=key;setPending(key);setError('');setNotice('')
  try{
   const result=await evaluationTurn(pin,taskId,{...input,requestKey:key},record.criteria.length)
   if(!mounted.current)return
   setRecord(old=>old?{...old,state:result.state,managed:true}:old)
   last.current=undefined
   if(action==='answer'||action==='skip'||action==='end'){setAnswer('');setMode('独立')}
   setNotice('实际核验回执：'+result.receiptId+(result.replayed?' · 重复请求已核对':'')+(result.cliReceipt?' · 实际外部 CLI · 单次授权 '+result.cliReceipt.authorization.grantId+' · 外部用量/费用未知':''))
   onChanged?.();window.dispatchEvent(new Event('memory-change'))
  }catch(e){if(mounted.current)setError(errorText(e))}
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
 const passed=new Set(record.state.history.filter(h=>h.passed).map(h=>h.index)),complete=passed.size===record.criteria.length
 return <section className="e3-assessment" aria-label="独立成果核验" data-testid="e3-verification-panel" data-e3-task-id={record.taskId}>
  <h3>{complete?'全部必要标准已通过':passed.size?'已有部分通过':'待取独立证据'}</h3>
  <p>仅按其他资料阅读或模型解释不计掌握。已有核验记录 {record.state.history.length} 项，当前合格 {passed.size}/{record.criteria.length} 项。</p>
  {record.state.credited!==undefined&&<p>实际抵扣到期复习：{record.state.credited} 项</p>}
  <ol className="e3-criteria">{record.criteria.map((c,i)=><li key={i} data-criterion-index={i} data-focused={i===criterionIndex?'true':undefined}><strong>{c.dimension} · {passed.has(i)?'通过':'待补证'}</strong><p>{c.standard}</p></li>)}</ol>
  <E3AuthorizationControls access={pin} provider={record.provider} target={record.scopeTarget} grant={grant} onGrant={setGrant} label="独立核验" disabled={!!pending} execution={execution} onExecution={m=>{setExecution(m);setCliSelection(undefined)}} cliProviders={record.cliProviders} cliSelection={cliSelection} onCliSelection={setCliSelection} onCliProviders={rows=>setRecord(old=>old?{...old,cliProviders:rows}:old)}/>
  <label className="e3-check"><input type="checkbox" disabled={!!pending||!record.scopeTarget.eligible} checked={artifact} onChange={e=>setArtifact(e.target.checked)}/>明确允许本次核验使用已提交的成果原文（否则仅冻结标准和必要作答）</label>
  <fieldset disabled={!!pending} className="e3-verification-turn">
   <legend>独立作答</legend>
   {current?<><h4>{record.criteria[current.index]?.dimension} · 第 {record.state.count}/{record.state.limit??'—'} 题</h4><p className="e3-content-text">{current.question}</p>
    <label>作答方式<select value={mode} onChange={e=>setMode(e.target.value as EvaluationTurnInput['mode'])}>
     {['独立','提示后','开卷','自评'].map(v=><option key={v}>{v}</option>)}</select></label>
    <label>本题回答<textarea value={answer} rows={4} maxLength={16000} onChange={e=>setAnswer(e.target.value)}/></label>
    <div className="e3-actions"><button type="button" disabled={!live||!answer.trim()} onClick={()=>void submit('answer',{answer,mode})}>提交实际核验回答</button><button type="button" onClick={()=>void submit('skip')}>跳过本题</button></div>
   </>:!complete&&<button type="button" disabled={!live} onClick={()=>void submit('ask')}>{record.state.history.length?'补证核验':'开始独立核验'}</button>}
   {!complete&&record.state.count>0&&<button type="button" onClick={()=>void submit('end')}>提前结束</button>}
  </fieldset>
  {pending&&<button type="button" disabled={cancelPending} onClick={()=>void cancel()}>{cancelPending?'已请求取消':'取消本次评估调用'}</button>}
  {record.state.history.length>0&&<section aria-label="实际核验历史"><h4>历次版本与补证</h4>{record.state.history.map((h,i)=><details className="e3-grade" key={i}>
   <summary>{record.criteria[h.index].dimension} · {h.mode} · {h.passed?'当前通过':'当前待补证'}</summary>
   <p className="e3-content-text">{h.question}</p>{h.answer&&<details><summary>原作答</summary><p className="e3-content-text">{h.answer}</p></details>}
   {[...(h.versions??[]),h].map((v,n)=><GradeView key={n} grade={v} label={n===0?'原判':'复评 '+n}/>)}
   {!current&&h.score!==undefined&&<form className="e3-appeal" onSubmit={e=>{e.preventDefault();const data=new FormData(e.currentTarget);void submit('appeal',{target:i,objection:String(data.get('objection')??''),answer:String(data.get('supplement')??'')})}}>
    <label>核验异议<textarea required maxLength={2000} name="objection"/></label><label>独立补证说明<textarea required maxLength={16000} name="supplement"/></label>
    <p>仅读取本题历史与明确补证。复评保留原判版本。</p><button type="submit" disabled={!live||!!pending}>提交本项复评</button>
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
