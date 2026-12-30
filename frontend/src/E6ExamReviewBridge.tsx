import {useEffect,useRef,useState} from 'react'
import {E3AuthorizationControls} from './E3AuthorizationControls'
import {cliSelectionReady,grantReady,refreshAssessmentGrant,requestKey,type AssessmentGrant,type E3Execution,type E3CliSelection,type AssessmentAccess,type AssessmentScopeTarget} from './E3EvaluationClient'
import {readExamReviewPreview,readReviewUnit,reviewTargetCovers,turnReview,type E6ExamPreview,type E6ExamCandidate,type E6UnitView,type E6TurnReceipt} from './E6ReviewClient'
import {E6EventView,e6Error} from './E6ReviewPresentation'
import './e6-review.css'
type Props={access:AssessmentAccess;examId:string;revision:number;onChanged?:()=>void}
const union=(a:string[],b:string[])=>[...new Set([...a,...b])].sort()
export function E6ExamReviewBridge(props:Props){return <Bridge key={JSON.stringify([props.access.path,props.access.workspaceId,props.access.profileInstanceId,props.examId,props.revision])} {...props}/>}
function Bridge({access,examId,revision,onChanged}:Props){
 const [preview,setPreview]=useState<E6ExamPreview>(),[selected,setSelected]=useState<E6ExamCandidate>(),[actual,setActual]=useState<E6UnitView>(),[result,setResult]=useState<E6TurnReceipt>()
 const [grant,setGrant]=useState<AssessmentGrant>(),[execution,setExecution]=useState<E3Execution>('native'),[cli,setCli]=useState<E3CliSelection>()
 const [independent,setIndependent]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('')
 const mounted=useRef(true),retry=useRef<{binding:string;key:string}|undefined>(undefined)
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false}},[])
 const pin:AssessmentAccess={...access,...(preview?{workspaceId:preview.workspaceId,profileInstanceId:preview.profileInstanceId}:{})}
 const target:AssessmentScopeTarget|undefined=selected&&actual?{...actual.unit.scopeTarget,galaxyIds:union(actual.unit.scopeTarget.galaxyIds,selected.scopeTarget.galaxyIds),noteIds:execution==='cli'?actual.unit.scopeTarget.noteIds:union(actual.unit.scopeTarget.noteIds,selected.scopeTarget.noteIds)}:undefined
 const valid=!!selected&&!!actual&&!!target?.eligible&&!actual.unit.reviewPaused&&actual.unit.isDue===true&&independent&&(execution==='native'?grantReady(grant,actual.provider)&&reviewTargetCovers(grant?.target,target):cliSelectionReady(cli,actual.cliProviders,target))
 async function load(){
  if(busy)return;setBusy(true);setError('');setSelected(undefined);setActual(undefined);setIndependent(false)
  try{const p=await readExamReviewPreview(pin,examId,revision);if(mounted.current)setPreview(p)}
  catch(e){if(mounted.current){setPreview(undefined);setError(e6Error(e))}}finally{if(mounted.current)setBusy(false)}
 }
 async function choose(c:E6ExamCandidate){
  if(busy)return;setBusy(true);setError('');setSelected(undefined);setActual(undefined);setIndependent(false);setResult(undefined)
  try{const row=await readReviewUnit(pin,c.unitId);if(row.unit.cycle!==c.cycle||row.unit.revision!==c.unitRevision||row.unit.dimension!==c.criterion.dimension||row.unit.standard!==c.criterion.standard)throw Error('当前复习周期或判据已变化，请重新预览。');if(mounted.current){setSelected(c);setActual(row)}}
  catch(e){if(mounted.current)setError(e6Error(e))}finally{if(mounted.current)setBusy(false)}
 }
 async function submit(){
  if(busy||!valid||!selected||!actual||!target)return
  setBusy(true);setError('');const auth=execution==='cli'&&cli?{cli}:{native:grant!},u={...actual.unit,scopeTarget:target}
  const binding=JSON.stringify([selected.sourceDigest,u.cycle,u.revision,execution,cli,grant?.binding.receipt.id,grant?.binding.receipt.version])
  const key=retry.current?.binding===binding?retry.current.key:requestKey();retry.current={binding,key}
  try{
   const receipt=await turnReview(pin,u,{mode:'独立',answer:'',early:false,requestKey:key,examSource:{examId,examRevision:revision,itemIndex:selected.itemIndex,sourceDigest:selected.sourceDigest,independent:true,...(execution==='cli'?{contextNoteIds:selected.scopeTarget.noteIds}:{})}},auth)
   if(!mounted.current)return;setResult(receipt);setSelected(undefined);setActual(undefined);setIndependent(false);retry.current=undefined
   try{setPreview(await readExamReviewPreview(pin,examId,revision))}catch{setPreview(undefined);setError('实际回执已保存，重新读取剩余可覆盖项。')}
   onChanged?.();window.dispatchEvent(new Event('memory-change'))
  }catch(e){if(mounted.current)setError(e6Error(e))}finally{
   if(execution==='native'&&grant)try{const g=await refreshAssessmentGrant(pin,grant);if(mounted.current)setGrant(g)}catch{if(mounted.current)setGrant(undefined)}
   if(mounted.current)setBusy(false)
  }
 }
 return <section className="e6-exam-review" data-testid="e6-exam-review-bridge">
  <h4>把已交卷证据用于实际复习</h4><p>仅明确选中的、提交时已到期且有真实逐题独立评分依据的题目可重新核验。不改变原试卷成绩、历史掌握或未覆盖周期。</p>
  <button type="button" disabled={busy} onClick={()=>void load()}>预览可覆盖的实际复习</button>
  {preview&&<section data-testid="e6-exam-review-preview"><p>真实到期 {preview.dueCount} 项 · 可重新核验 {preview.coveredCount} 项 · 未覆盖 {preview.uncovered.length} 项</p>
   {preview.candidates.map(c=><button type="button" key={c.unitId} disabled={busy} onClick={()=>void choose(c)} data-unit-id={c.unitId}>第 {c.itemIndex+1} 题 · {c.criterion.dimension}：{c.criterion.standard}</button>)}
   {!preview.candidates.length&&<p>没有可直接重新核验的独立考试证据；客观题成绩本身不能抵扣实际复习。</p>}
  </section>}
  {selected&&actual&&target&&<section key={selected.sourceDigest} data-testid="e6-exam-review-select"><p>第 {selected.itemIndex+1} 题 · {actual.unit.scope} · 当前真实判据 {actual.unit.dimension}</p><p>仅发送相应已交卷原始作答及冻结判据到当前明确授权的评分服务，不要求重填原答。</p>
   {execution==='cli'&&<p>授权服务端仅用原考试的 {selected.scopeTarget.noteIds.length} 个笔记 ID 校验权限。CLI 仅接收判据、复习问题及含原题的作答，不可读取笔记。</p>}
   <label><input type="checkbox" checked={independent} disabled={busy} onChange={e=>setIndependent(e.target.checked)}/>确认该题为我的独立作答，允许以实际已提交证据重新核验</label>
   <E3AuthorizationControls access={pin} provider={actual.provider} target={target} grant={grant} onGrant={setGrant} label="本题复习" disabled={busy} execution={execution} onExecution={v=>{setExecution(v);setCli(undefined);setIndependent(false)}} cliProviders={actual.cliProviders} cliSelection={cli} onCliSelection={setCli} onCliProviders={rows=>setActual(old=>old?{...old,cliProviders:rows}:old)}/>
   <button type="button" disabled={busy||!valid} onClick={()=>void submit()}>重新核验该实际考试证据</button>
  </section>}
  {result&&<E6EventView event={result.event} receiptId={result.receiptId}/>}
  {error&&<p role="alert">{error}</p>}
 </section>
}
