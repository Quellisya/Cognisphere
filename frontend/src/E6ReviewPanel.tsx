import {useText} from './Display'
import {useEffect,useLayoutEffect,useRef,useState} from 'react'
import {createReviewQuestionIntent,type ReviewQuestionIntent} from './ReviewQuestionFocus'
import {E3AuthorizationControls} from './E3AuthorizationControls'
import {E3Error,grantReady,cliSelectionReady,refreshAssessmentGrant,requestKey,type AssessmentGrant,type AssessmentScopeTarget,type E3Execution,type E3CliSelection} from './E3EvaluationClient'
import {
 readReviewQueue,readReviewUnit,saveReviewPolicy,previewReviewBatch,predictReview,turnReview,skipReview,cancelReview,reviewTargetCovers,
 type E6Access,type E6Queue,type E6Unit,type E6Mode,type E6BatchMode,type E6Batch,type E6Intent,type E6Frequency,type E6TurnReceipt,type E6Authority
} from './E6ReviewClient'
import {E6UnitPane,E6EventView,e6Error,riskLabel,dueDate} from './E6ReviewPresentation'
import './e6-review.css'
type Props={access:E6Access;openQuestionIntent?:ReviewQuestionIntent;targetReviewUnitId?:string;knowledgeId?:string;goalId?:string;revision?:number|string;onChanged?:()=>void;onOpenKnowledge?:(target:{knowledgeId?:string;plotId?:string;taskId?:string;criterionIndex?:number;reviewUnitId:string})=>void}
function actualGoalActive(q:E6Queue|undefined,id:string){if(!id)return true;const g=q?.goals.find(x=>x.id===id);return !!g&&(g.effectiveActive===true||g.active===true)}
const setUnion=(values:string[][])=>[...new Set(values.flat())].sort()
function authorizeTarget(units:E6Unit[],focused?:E6Unit):AssessmentScopeTarget|undefined{
 const eligible=units.filter(u=>u.scopeTarget.eligible)
 if(!eligible.length)return focused?.scopeTarget
 return {eligible:true,galaxyIds:setUnion(eligible.map(u=>u.scopeTarget.galaxyIds)),noteIds:setUnion(eligible.map(u=>u.scopeTarget.noteIds))}
}
export function E6ReviewPanel(props:Props){return <Panel key={JSON.stringify([props.access.path,props.access.workspaceId,props.access.profileInstanceId,props.targetReviewUnitId,props.knowledgeId,props.goalId])} {...props}/>}
type FocusRequest={intent:ReviewQuestionIntent;epoch:number;context:string;resolved:boolean;opening:boolean}
type FocusTarget={request:FocusRequest;unitId:string;cycle:string}
function Panel({access,targetReviewUnitId,knowledgeId,goalId,revision,onChanged,onOpenKnowledge,openQuestionIntent}:Props){
 const t=useText()
 const [queue,setQueue]=useState<E6Queue>(),[current,setCurrent]=useState<E6Unit>(),[scope,setScope]=useState('universe'),[targetGoal,setGoal]=useState(goalId??'')
 const [budget,setBudget]=useState<number>(),[intent,setIntent]=useState<E6Intent>('长期'),[frequency,setFrequency]=useState<E6Frequency>('活跃'),[batchMode,setBatchMode]=useState<E6BatchMode>('scheduled')
 const [batch,setBatch]=useState<E6Batch>(),[skipped,setSkipped]=useState<string[]>([]),[early,setEarly]=useState(false)
 const [loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[result,setResult]=useState<E6TurnReceipt>()
 const [grant,setGrant]=useState<AssessmentGrant>(),[execution,setExecution]=useState<E3Execution>('native'),[cliSelection,setCliSelection]=useState<E3CliSelection>()
 const [retryFresh,setRetryFresh]=useState(false)
 const [pendingKey,setPendingKey]=useState<string>(),[cancelBusy,setCancelBusy]=useState(false),[reload,setReload]=useState(0)
 const mounted=useRef(true),running=useRef(false),last=useRef<{binding:string;key:string;unitId:string;cycle:E6Unit["cycle"];revision:E6Unit["revision"];auth:E6Authority}|undefined>(undefined),epoch=useRef(0)
 const rootRef=useRef<HTMLElement>(null),questionHeading=useRef<HTMLHeadingElement>(null)
 const activeFocus=useRef<FocusRequest|undefined>(undefined),openingConsumed=useRef(false)
 const [focusTarget,setFocusTarget]=useState<FocusTarget>()
 const focusContext=JSON.stringify([access.path,access.token,access.workspaceId,access.profileInstanceId,scope,targetGoal,targetReviewUnitId,knowledgeId])
 // Only the initial mount/context owns a direct-open ticket. A StrictMode
 // replay may re-arm it, but a changed token or scope must never claim it.
 const openingBinding=useRef({intent:openQuestionIntent,context:focusContext})
 const currentFocusContext=useRef(focusContext);currentFocusContext.current=focusContext
 function cancelFocus(request?:FocusRequest){
  if(request&&activeFocus.current!==request){request.intent.cancel();return}
  activeFocus.current?.intent.cancel();activeFocus.current=undefined
 }
 function beginFocus(origin?:HTMLElement,ownedReviewLayout=false){
  cancelFocus()
  if(!origin)return undefined
  const request:FocusRequest={intent:createReviewQuestionIntent(origin,{ownedReviewLayout}),epoch:epoch.current,context:currentFocusContext.current,resolved:false,opening:false}
  activeFocus.current=request;return request
 }
 function ownLayout(request?:FocusRequest){
  if(!request)return
  if(activeFocus.current!==request||request.epoch!==epoch.current||request.context!==currentFocusContext.current){cancelFocus(request);return}
  request.intent.beforeOwnedLayout()
 }
 // Limit a rebase to a committed render belonging to this still-valid ticket.
 // Ordinary batches, direct opening and list selection have no owned layout.
 useLayoutEffect(()=>{
  const request=activeFocus.current,anchor=questionHeading.current??rootRef.current
  if(request&&anchor&&request.epoch===epoch.current&&request.context===currentFocusContext.current)request.intent.afterOwnedLayout(anchor)
 },[busy,result,current?.unitId,current?.cycle,queue,focusTarget])
 function resolveFocus(request:FocusRequest|undefined,u:E6Unit,expectedId:string){
  if(!request)return
  if(activeFocus.current!==request||request.intent.cancelled||request.epoch!==epoch.current||request.context!==currentFocusContext.current||u.unitId!==expectedId){cancelFocus(request);return}
  request.resolved=true
  setFocusTarget({request,unitId:u.unitId,cycle:u.cycle})
 }
 function cancelIfUnresolved(request?:FocusRequest){if(request&&!request.resolved)cancelFocus(request)}
 useLayoutEffect(()=>{
  if(!focusTarget)return
  const {request,unitId,cycle}=focusTarget
  if(activeFocus.current!==request)return
  const heading=questionHeading.current,unit=heading?.closest<HTMLElement>('[data-testid="e6-review-unit"]')
  if(!mounted.current||request.epoch!==epoch.current||request.context!==currentFocusContext.current||current?.unitId!==unitId||current?.cycle!==cycle||!heading||!unit||unit.dataset.unitId!==unitId||unit.dataset.cycleId!==cycle){
   cancelFocus(request);return
  }
  activeFocus.current=undefined
  request.intent.complete(heading)
 },[focusTarget,current?.unitId,current?.cycle,focusContext])
 const pinned:E6Access={...access,...(queue?{workspaceId:queue.workspaceId,profileInstanceId:queue.profileInstanceId}:{})}
 const pinnedRef=useRef(pinned);pinnedRef.current=pinned
 function mergeQueue(fresh:E6Queue){
  setQueue(old=>({...fresh,cliProviders:fresh.cliProviders.map(row=>{const prior=old?.cliProviders.find(r=>r.provider===row.provider&&r.canStart&&r.models.every(m=>row.models.includes(m)));return prior??row})}))
 }
 function filtered(q:E6Queue,ids:string[]){return ids.map(id=>q.units.find(u=>u.unitId===id)).filter((u):u is E6Unit=>!!u&&(!targetReviewUnitId||u.unitId===targetReviewUnitId)&&(!knowledgeId||u.knowledgeId===knowledgeId))}
 const due=queue?filtered(queue,queue.due):[],future=queue?filtered(queue,queue.future):[]
 const batchUnits=queue&&batch?filtered(queue,batch.selected):[]
 const actualDue=!!current&&(queue?.due.includes(current.unitId)||current.isDue===true||current.dueNow===true)
 const activeGoal=actualGoalActive(queue,targetGoal)
 const authorizationTarget=authorizeTarget(batchUnits.length?batchUnits:current?[current]:[],current)
 const direct=queue?.provider.directEnabled===true
 const nativeReady=direct?!!current?.scopeTarget.eligible&&queue?.provider.nativeTools==='supported':!!current&&reviewTargetCovers(grant?.target,current.scopeTarget)&&grantReady(grant,queue?.provider)
 const cliReady=!!current&&cliSelectionReady(cliSelection,queue?.cliProviders,authorizationTarget)&&reviewTargetCovers(cliSelection?{galaxyIds:cliSelection.galaxyIds,noteIds:cliSelection.noteIds,eligible:true}:undefined,current.scopeTarget)
 const live=activeGoal&&!!current&&!current.reviewPaused&&(!targetGoal||queue?.units.find(u=>u.unitId===current.unitId)?.activeGoalIds?.includes(targetGoal)===true||current.activeGoalIds?.includes(targetGoal)===true)&&(actualDue||early)&&(execution==='native'?nativeReady:cliReady)
 useEffect(()=>{mounted.current=true;return()=>{
  mounted.current=false;epoch.current++
  // Workbench owns the direct-open ticket and cancels on navigation/unmount.
  // Do not kill its still-in-flight ticket solely for a development effect replay.
  const request=activeFocus.current
  if(request?.opening&&!request.resolved)activeFocus.current=undefined
  else cancelFocus()
 }},[])
 useEffect(()=>{
  const ctrl=new AbortController(),e=++epoch.current
  // Only a targeted review explicitly opened by the workbench gets this
  // initial one-shot. Generic opening or later scope/reload never jumps.
  const canOpen=!!openQuestionIntent&&openingBinding.current.intent===openQuestionIntent&&openingBinding.current.context===currentFocusContext.current&&!openQuestionIntent.cancelled&&!openingConsumed.current&&reload===0&&scope==='universe'&&targetGoal===(goalId??'')&&!!(targetReviewUnitId||knowledgeId)
  if(activeFocus.current?.intent!==openQuestionIntent||!canOpen)cancelFocus()
  let openingRequest:FocusRequest|undefined
  if(canOpen&&openQuestionIntent){
   openingRequest={intent:openQuestionIntent,epoch:e,context:currentFocusContext.current,resolved:false,opening:true}
   activeFocus.current=openingRequest
  }else if(openQuestionIntent&&!openingConsumed.current){openingConsumed.current=true;openQuestionIntent.cancel()}
  setLoading(true);setError('');setNotice('');setBatch(undefined);setSkipped([]);setResult(undefined);setCurrent(undefined);setEarly(false)
  void (async()=>{
   try{
    const fresh=await readReviewQueue({...access,signal:ctrl.signal},scope,targetGoal||undefined)
    if(ctrl.signal.aborted||e!==epoch.current)return
    mergeQueue(fresh);setBudget(fresh.policy.budgetMinutes);setIntent(fresh.policy.scopes[scope]?.intent??'长期');setFrequency(fresh.policy.scopes[scope]?.frequency??'活跃')
    if(targetReviewUnitId){
     const actual=await readReviewUnit({...access,workspaceId:fresh.workspaceId,profileInstanceId:fresh.profileInstanceId,signal:ctrl.signal},targetReviewUnitId)
     if(ctrl.signal.aborted||e!==epoch.current)return
     if(knowledgeId&&actual.unit.knowledgeId!==knowledgeId)throw Error(t('指定复习单元不属于该实际知识；不会替换为其他单元。'))
     setCurrent(actual.unit)
     if(openingRequest&&rootRef.current)openingRequest.intent.armViewport(rootRef.current)
     resolveFocus(openingRequest,actual.unit,targetReviewUnitId)
    }else if(knowledgeId){
     const exact=filtered(fresh,fresh.due)[0]
     if(exact){setCurrent(exact);if(openingRequest&&rootRef.current)openingRequest.intent.armViewport(rootRef.current);resolveFocus(openingRequest,exact,exact.unitId)}
    }
   }catch(err){if(!ctrl.signal.aborted&&e===epoch.current)setError(e6Error(err,t))}
   finally{if(!ctrl.signal.aborted&&e===epoch.current){if(openingRequest)openingConsumed.current=true;cancelIfUnresolved(openingRequest);setLoading(false)}}
  })()
  return()=>{ctrl.abort();if(openingRequest&&activeFocus.current===openingRequest&&!openingRequest.resolved)activeFocus.current=undefined}
 },[access.path,access.token,access.workspaceId,access.profileInstanceId,targetReviewUnitId,knowledgeId,scope,targetGoal,reload])
 const seenRevision=useRef(revision)
 useEffect(()=>{
  if(seenRevision.current===revision)return
  seenRevision.current=revision
  if(running.current||busy||loading||!queue)return
  let cancelled=false
  void readReviewQueue(pinnedRef.current,scope,targetGoal||undefined).then(fresh=>{if(!cancelled&&mounted.current)mergeQueue(fresh)}).catch(()=>{})
  return()=>{cancelled=true}
 },[revision])
 function selectUnit(u:E6Unit,practice=false){if(knowledgeId&&u.knowledgeId!==knowledgeId||targetReviewUnitId&&u.unitId!==targetReviewUnitId)return false;setCurrent(u);setEarly(practice);setResult(undefined);setNotice('');setError('');return true}
 async function refresh(request?:FocusRequest){
  const fresh=await readReviewQueue(pinnedRef.current,scope,targetGoal||undefined)
  if(mounted.current){ownLayout(request);mergeQueue(fresh)}
  return fresh
 }
 async function chooseActual(id:string,practice=false,origin?:HTMLElement){
  if(busy)return;const request=beginFocus(origin);setBusy(true);setError('')
  try{const actual=await readReviewUnit(pinnedRef.current,id);if(mounted.current&&selectUnit(actual.unit,practice))resolveFocus(request,actual.unit,id)}
  catch(err){if(mounted.current)setError(e6Error(err,t))}finally{cancelIfUnresolved(request);if(mounted.current)setBusy(false)}
 }
 async function savePolicy(){
  if(!queue||busy||budget===undefined||!Number.isInteger(budget)||budget<0||budget>1440)return
  setBusy(true);setError('');setNotice('')
  try{const fresh=await saveReviewPolicy(pinnedRef.current,queue,{scopeId:scope,intent,frequency,budgetMinutes:budget});mergeQueue(fresh);setBatch(undefined);setCurrent(undefined);setNotice('已保存实际复习偏好与预算；未改动目标状态或历史掌握。');onChanged?.();window.dispatchEvent(new Event('memory-change'))}
  catch(err){setError(e6Error(err,t))}finally{setBusy(false)}
 }
 async function startBatch(origin?:HTMLElement){
  if(!queue||busy||!activeGoal||targetReviewUnitId||knowledgeId||budget===undefined||!Number.isInteger(budget)||budget<1||budget>1440)return
  const request=beginFocus(origin);setBusy(true);setError('');setNotice('');setResult(undefined);setSkipped([])
  try{
   const actual=await previewReviewBatch(pinnedRef.current,{scopeId:scope,goalId:targetGoal||undefined,budgetMinutes:budget,mode:batchMode})
   if(!mounted.current)return
   setBatch(actual)
   const next=actual.selected.length?queue.units.find(u=>u.unitId===actual.selected[0]):undefined
   if(next){if(selectUnit(next,batchMode==='exam-prep'))resolveFocus(request,next,actual.selected[0])}
   else if(actual.selected.length){const loaded=await readReviewUnit(pinnedRef.current,actual.selected[0]);if(mounted.current&&selectUnit(loaded.unit,batchMode==='exam-prep'))resolveFocus(request,loaded.unit,actual.selected[0])}
   else setCurrent(undefined)
   setNotice('已取得实际预算复习范围；尚未发送模型调用或改变计划。')
  }catch(err){if(mounted.current)setError(e6Error(err,t))}finally{cancelIfUnresolved(request);if(mounted.current)setBusy(false)}
 }
 async function predict(independent:boolean){
  if(!current||busy||early||!actualDue||current.reviewPaused||!activeGoal)return;setBusy(true);setError('')
  try{const actual=await predictReview(pinnedRef.current,current,independent);if(!mounted.current)return;setCurrent(actual);setNotice('答前自评已实际保存，仍须独立核验。');onChanged?.();window.dispatchEvent(new Event('memory-change'))}
  catch(err){if(mounted.current)setError(e6Error(err,t))}finally{if(mounted.current)setBusy(false)}
 }
 function nextAfter(fresh:E6Queue,unit:E6Unit,wasEarly:boolean,request?:FocusRequest){
  if(targetReviewUnitId||knowledgeId){setCurrent(unit);setEarly(wasEarly);return}
  const nextId=(batch?.selected??(!wasEarly?fresh.due:[])).find(id=>id!==unit.unitId&&!skipped.includes(id)&&(wasEarly||fresh.due.includes(id)))
  const next=nextId?fresh.units.find(u=>u.unitId===nextId):undefined
  if(next){ownLayout(request);setCurrent(next);setEarly(wasEarly);if(nextId)resolveFocus(request,next,nextId)}else{setCurrent(unit);setEarly(wasEarly)}
 }
 async function submit(answer:string,mode:E6Mode,origin?:HTMLElement){
  if(!current||busy||running.current||!live||!answer.trim())return
  const request=beginFocus(origin,true),u=current,auth:E6Authority=execution==='cli'&&cliSelection?{cli:cliSelection}:direct?{direct:true}:{native:grant!}
  const binding=JSON.stringify([u.unitId,u.cycle,u.revision,answer,mode,early,targetGoal,execution,grant?.binding.receipt.id,cliSelection]),prior=last.current
  const sameUnit=prior?.unitId===u.unitId&&prior.cycle===u.cycle&&prior.revision===u.revision
  if(sameUnit&&!retryFresh&&prior!.binding!==binding){cancelIfUnresolved(request);setError('上一请求结果尚未明确。请保留原作答重试，或重新读取实际记录。');return}
  const replay=sameUnit&&!retryFresh&&prior!.binding===binding,key=replay?prior!.key:requestKey(),authority=replay?prior!.auth:auth
  ownLayout(request);last.current={binding,key,unitId:u.unitId,cycle:u.cycle,revision:u.revision,auth:authority};setRetryFresh(false);running.current=true;setBusy(true);setPendingKey(key);setError('');setNotice('')
  try{
   const actual=await turnReview(pinnedRef.current,u,{answer,mode,early,requestKey:key,...(targetGoal?{goalId:targetGoal}:{})},authority)
   if(!mounted.current)return
   ownLayout(request);setResult(actual);setCurrent(actual.unit??undefined);last.current=undefined
   try{
    const fresh=await refresh(request)
    if(actual.event.consumesCycle&&actual.unit){
     // Keep a failed or partial assessment receipt in view. The existing
     // queue transition still runs exactly as before; only its focus varies.
     const passed=typeof actual.event.outcome==='string'?['independent-correct','hinted-correct'].includes(actual.event.outcome):['独立正确','提示后正确'].includes(actual.event.result)
     nextAfter(fresh,actual.unit,early,passed&&actual.unit.unitId===u.unitId?request:undefined)
    }
   }catch(err){setError(t('评分回执已收到；未能刷新后续队列。请重新读取真实记录。'))}
   onChanged?.();window.dispatchEvent(new Event('memory-change'))
  }catch(err){if(mounted.current){setRetryFresh(err instanceof E3Error&&err.retryFresh);setError(e6Error(err,t))}}finally{
   if(execution==='native'&&grant)try{const g=await refreshAssessmentGrant(pinnedRef.current,grant);if(mounted.current)setGrant(old=>old?.binding.receipt.id===g.binding.receipt.id?g:old)}catch{/* Never assume a grant refresh succeeded. */}
   cancelIfUnresolved(request);running.current=false;if(mounted.current){setBusy(false);setPendingKey(undefined);setCancelBusy(false)}
  }
 }
 async function skip(origin?:HTMLElement){
  if(!current||busy||running.current)return
  const request=beginFocus(origin,true),u=current;ownLayout(request);setBusy(true);setError('');setNotice('')
  try{
   const actual=await skipReview(pinnedRef.current,u,{requestKey:requestKey(),...(targetGoal?{goalId:targetGoal}:{})})
   if(!mounted.current)return
   ownLayout(request);setResult(actual);setCurrent(actual.unit??undefined);setSkipped(old=>[...new Set([...old,u.unitId])]);setNotice('实际跳过已记录，未抵扣到期周期。')
   try{const fresh=await refresh(request);const nextId=batch?.selected.find(id=>id!==u.unitId&&!skipped.includes(id)&&fresh.due.includes(id));const next=nextId&&fresh.units.find(x=>x.unitId===nextId);if(next&&!targetReviewUnitId&&!knowledgeId){ownLayout(request);setCurrent(next);setEarly(false);if(nextId&&actual.unitId===u.unitId)resolveFocus(request,next,nextId)}}catch{/* Actual skip receipt remains valid. */}
   onChanged?.();window.dispatchEvent(new Event('memory-change'))
  }catch(err){setError(e6Error(err,t))}finally{cancelIfUnresolved(request);if(mounted.current)setBusy(false)}
 }
 async function cancel(){
  if(!current||!pendingKey||cancelBusy)return;cancelFocus();setCancelBusy(true)
  try{await cancelReview(pinnedRef.current,current,pendingKey);if(mounted.current)setNotice('已请求取消实际评分；以最终回执为准。')}
  catch(err){if(mounted.current)setError(e6Error(err,t))}finally{if(mounted.current)setCancelBusy(false)}
 }
 const selectedUnits=queue&&batch?filtered(queue,batch.selected):[]
 const displayedDue=due.filter(u=>!skipped.includes(u.unitId))
 return <section ref={rootRef} className="e6-review-panel" data-testid="e6-review-panel" data-target-unit-id={targetReviewUnitId??''}>
  <div className="e6-head"><div><div className="e6-kicker">MEMORY ECHOES</div><h2>{targetReviewUnitId?t("指定实际复习"):knowledgeId?t("当前知识的复习"):t("今日复习")}</h2><p>{t("历史核验、复习风险与本次实测保持独立。")}</p></div><button type="button" disabled={busy||loading} onClick={()=>setReload(v=>v+1)}>{t("重新读取真实复习")}</button></div>
  {loading&&<p role="status">{t("正在读取当前工作区实际复习周期…")}</p>}{error&&<p className="e6-error" role="alert">{error}</p>}{notice&&<p className="e6-notice" role="status">{t(notice)}</p>}
  {queue&&<>
   <div className="e6-metrics"><div><strong>{due.length}</strong><span>{t("实际到期单元")}</span></div><div><strong>{future.length}</strong><span>{t("未来复习单元")}</span></div><div><strong>{queue.availableBudgetMinutes??queue.policy.budgetMinutes}</strong><span>{queue.availableBudgetMinutes===undefined?t("复习预算上限（分钟）"):t("实际剩余预算（分钟）")}</span></div></div>
   {!targetReviewUnitId&&!knowledgeId&&<section className="e6-controls">
    <button type="button" className="e6-primary" disabled={busy||!activeGoal||!budget||budget<1||!Number.isInteger(budget)} onClick={e=>void startBatch(e.currentTarget)}>{t("开始预算内复习")}</button>
    <details><summary>{t("调整复习范围、目标与时间 ·")+" "}{batchMode==='scheduled'?t("今日到期"):batchMode==='sample'?t("抽查积压"):t("考前加练")} · {budget??queue.policy.budgetMinutes}{" "+t("分钟")}</summary>
    <div className="e6-grid"><label>{t("复习范围")}<select value={scope} disabled={busy} onChange={e=>setScope(e.target.value)}><option value="universe">{t("全宇宙")}</option>{queue.regions.filter(r=>r.id!=='universe').map(r=><option key={r.id} value={r.id}>{r.title}</option>)}</select></label>
    <label>{t("活跃学习目标")}<select value={targetGoal} disabled={busy||!!goalId} onChange={e=>setGoal(e.target.value)}><option value="">{t("全部实际活跃目标与普通复习")}</option>{queue.goals.map(g=><option key={g.id} value={g.id} disabled={!actualGoalActive(queue,g.id)}>{g.outcome??g.scope}{actualGoalActive(queue,g.id)?'':" "+t("· 非活跃")}</option>)}</select></label></div>
    <div className="e6-grid"><label>{t("本次复习方式")}<select value={batchMode} disabled={busy} onChange={e=>{setBatchMode(e.target.value as E6BatchMode);setBatch(undefined);setCurrent(undefined);setEarly(false)}}><option value="scheduled">{t("今日到期复习")}</option><option value="sample">{t("抽查积压")}</option><option value="exam-prep">{t("考前加练（不抵扣）")}</option></select></label>
     <label>{t("今日时间预算（分钟）")}<input type="number" min="0" max="1440" value={budget??queue.policy.budgetMinutes} disabled={busy} onChange={e=>setBudget(+e.target.value)}/></label></div>
    </details>
    <details><summary>{t("复习偏好与授权预算")}</summary><div className="e6-grid"><label>{t("记忆意图")}<select value={intent} disabled={busy} onChange={e=>setIntent(e.target.value as E6Intent)}>{(['仅收录','了解','短期','长期','核心'] as const).map(i=><option key={i} value={i}>{t(i)}</option>)}</select></label><label>{t("复习频率")}<select value={frequency} disabled={busy} onChange={e=>setFrequency(e.target.value as E6Frequency)}>{(['活跃','低频','暂停'] as const).map(f=><option key={f} value={f}>{t(f)}</option>)}</select></label></div>
     <button type="button" disabled={busy||budget===undefined||!Number.isInteger(budget)||budget<0||budget>1440} onClick={()=>void savePolicy()}>{t("保存复习偏好与预算")}</button><p className="e6-muted">{t("只修改明确范围内的复习偏好；保留历史，不会恢复暂停目标或擅自挤占其他学习预算。")}</p></details>
   </section>}
   {!activeGoal&&<p role="status">{t("此目标当前非活跃，保留历史复习记录，但不会自动恢复、提醒、排程或提交本目标复习。")}</p>}
   {batch&&<section className="e6-batch" data-testid="e6-review-batch"><h3>{t("实际预算复习范围")}</h3><p>{t("选中")+" "}{batch.selected.length}{" "+t("项 · 预计")+" "}{batch.plannedMinutes}{" "+t("分钟 · 可用")+" "}{batch.availableBudgetMinutes}{" "+t("分钟 · 剩余")+" "}{batch.remainingMinutes}{" "+t("分钟")}</p><p>{t("未覆盖")+" "}{batch.uncovered.length}{" "+t("项（不视为已核验）。")}</p><details><summary>{t("实际选中 / 未覆盖单元")}</summary>{selectedUnits.map(u=><button key={u.unitId} type="button" disabled={busy} onClick={e=>void chooseActual(u.unitId,batchMode==='exam-prep',e.currentTarget)}>{u.scope} · {u.dimension}{skipped.includes(u.unitId)?" "+t("· 暂跳过"):''}</button>)}{batch.uncovered.slice(0,50).map(id=>{const r=batch.uncoveredRows?.find(x=>x.unitId===id);return <p key={id}>{t("未覆盖 ·")+" "}{r?.scope??queue.units.find(u=>u.unitId===id)?.scope??id}{r?.reason?" · "+({"paused-or-unavailable":t("暂停或不可用"),"low-frequency-limit":t("低频范围限制"),"daily-budget-exhausted":t("时间预算不足")}[r.reason]??r.reason):""}</p>})}</details></section>}
   {result&&<E6EventView event={result.event} receiptId={result.receiptId}/>}
   {current&&!actualDue&&!early&&<aside className="e6-warning"><p>{t("本项实际未到期，不能消耗未来周期。可以明确选择提前练习。")}</p><button type="button" disabled={busy||!activeGoal||current.earlyAllowed===false||current.reviewPaused===true} onClick={()=>{setEarly(true);setResult(undefined)}}>{t("考前加练（不抵扣）")}</button></aside>}
   {current?.reviewPaused&&<p className="e6-warning">{t("此知识当前复习策略为暂停或仅收录。不会自动恢复；请明确修改策略后再复习。")}</p>}{current&&<>{queue.provider.directEnabled===undefined?<div className="e6-auth-wrap"><E3AuthorizationControls access={pinned} provider={queue.provider} target={authorizationTarget} grant={grant} onGrant={setGrant} label="本次复习" disabled={busy} execution={execution} onExecution={m=>{setExecution(m);setCliSelection(undefined)}} cliProviders={queue.cliProviders} cliSelection={cliSelection} onCliSelection={setCliSelection} onCliProviders={rows=>setQueue(old=>old?{...old,cliProviders:rows}:old)}/></div>:!direct?<p>请在 AI 服务设置启用向导后开始复习。</p>:queue.provider.nativeTools!=='supported'?<p>当前模型不支持复习评分，请更换 AI 服务。</p>:null}
    <E6UnitPane key={current.unitId+'|'+current.cycle+'|'+(result?.unitId===current.unitId?result.attemptId??'':'')} unit={current} retryFresh={retryFresh&&last.current?.unitId===current.unitId&&last.current?.cycle===current.cycle&&last.current?.revision===current.revision} questionHeadingRef={questionHeading} early={early} allowPrediction={!!actualDue&&!current.reviewPaused&&activeGoal&&!early} ready={live} busy={busy} onPredict={v=>void predict(v)} onSubmit={(a,m,origin)=>void submit(a,m,origin)} onSkip={origin=>void skip(origin)} onCancel={pendingKey&&!cancelBusy?()=>void cancel():undefined} onOpenKnowledge={onOpenKnowledge&&current.knowledgeId?()=>onOpenKnowledge({knowledgeId:current.knowledgeId??undefined,plotId:current.plotId??undefined,taskId:current.taskId??undefined,criterionIndex:current.criterionIndex??undefined,reviewUnitId:current.unitId}):undefined}/></>}
   {!current&&<section className="e6-empty"><h3>{targetReviewUnitId?t("指定复习单元尚不可用"):knowledgeId?t("当前知识没有选中的到期复习"):t("选择实际到期单元或按预算开始复习")}</h3>{(targetReviewUnitId||knowledgeId)&&<p>{t("不会替换为其他无关知识的复习。")}</p>}</section>}
   {!targetReviewUnitId&&<details className="e6-list"><summary>{t("实际到期复习（")}{displayedDue.length}{" "+t("项）")}</summary>{displayedDue.slice(0,50).map(u=><article key={u.unitId}><div><strong>{u.scope} · {u.dimension}</strong><p>{riskLabel(u.risk,t)} · {dueDate(u.due,t)} · {u.minutes}{" "+t("分钟")}</p></div><button type="button" disabled={busy||!activeGoal||u.eligible===false||u.reviewPaused===true} onClick={e=>void chooseActual(u.unitId,false,e.currentTarget)}>{t("选择此复习单元")}</button></article>)}{!displayedDue.length&&<p>{t("无实际到期单元。")}</p>}</details>}
   {!targetReviewUnitId&&<details className="e6-list"><summary>{t("未来复习（")}{future.length}{" "+t("项，提前练习不抵扣）")}</summary>{future.slice(0,50).map(u=><article key={u.unitId}><div><strong>{u.scope} · {u.dimension}</strong><p>{t("原到期")+" "}{dueDate(u.due,t)}</p></div><button type="button" disabled={busy||!activeGoal||u.earlyAllowed===false||u.reviewPaused===true} onClick={e=>void chooseActual(u.unitId,true,e.currentTarget)}>{t("提前练习")}</button></article>)}</details>}
   {skipped.length>0&&<button type="button" disabled={busy} onClick={()=>setSkipped([])}>{t("恢复本批已跳过项")}</button>}
   {!!queue.trust.length&&<details className="e6-trust"><summary>{t("自评与抽查的实际记录")}</summary><p>{t("未批准自动采纳规则时，自评仍需独立核验；不凭信任等级自动点亮知识。")}</p>{queue.trust.map((row,n)=><p key={n}>{row.scope??t("实际范围")} · {row.dimension}{" "+t("· 已观察")+" "}{row.total??'—'}{" "+t("项 · 吻合")+" "}{row.hits??'—'}{" "+t("项")}{row.approved===true?" "+t("· 已批准规则适用"):''}</p>)}</details>}
  </>}
 </section>
}