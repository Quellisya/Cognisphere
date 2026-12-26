import {useState} from 'react'
import type {E5Knowledge,E5Stage,E5StageEvent} from './E5MasteryClient'
export type E5VerificationTarget={plotId:string;knowledgeId:string;noteId:string;taskId?:string;criterionIndex?:number}
export type E5ActionProps={onOpenVerification?:(target:E5VerificationTarget)=>void;onLocate?:(planetId:string,plotId:string)=>void;onChanged?:()=>void}
export const e5Error=(e:unknown)=>e instanceof Error?e.message:'真实掌握记录暂不可用。'
export const percent=(n:number|null|undefined)=>n==null?'—':new Intl.NumberFormat('zh-CN',{maximumFractionDigits:2}).format(n)+'%'
export const exactText=(x:unknown)=>typeof x==='string'||typeof x==='number'?String(x):x&&typeof x==='object'&&'numerator'in x&&'denominator'in x?String(x.numerator)+' / '+String(x.denominator):undefined
export const stageNames=['待建地块','已核验 · 施工框架','主体建筑','扩展设施','完成／升级']
export function E5StageIcon({stage,small=false}:{stage:number;small?:boolean}){
 if(!Number.isInteger(stage)||stage<0||stage>4)return <span className="e5-stage-unknown">阶段未记录</span>
 return <svg viewBox="0 0 72 64" role="img" aria-label={stageNames[stage]} className={'e5-stage-icon'+(small?' e5-stage-small':'')} data-e5-stage={stage} fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" strokeLinecap="round">
  <path d="M8 44L36 59 64 44 36 29Z" fill="currentColor" opacity=".1"/><path d="M8 44L36 59 64 44 36 29Z" opacity=".8"/>
  {stage===0?<><path d="M20 44V31l16-9 16 9v13M20 31l16 9 16-9M36 22v18" strokeDasharray="3 3"/><path d="M18 45v-5m36 5v-5M36 55v-5"/></>:null}
  {stage===1?<><path d="M19 43V17L35 8l18 9v25M19 17l16 10 18-10M35 8v40M19 27l16 10 18-10M19 37l16 10 18-10M19 17l16 20m18-20L35 37"/><path d="M12 37V12h26M12 12l23 14M18 12v-4"/></>:null}
  {stage>=2?<><path d="M20 43V23L36 14l16 9v20L36 53Z" fill="currentColor" opacity=".25"/><path d="M18 23L36 12 54 23 36 35Z" fill="currentColor" opacity=".42"/><path d="M20 43V23L36 35l16-12v20L36 53ZM36 35v18M27 29v9L33 42v-9m10 4 5-3v9l-5 3Z"/></>:null}
  {stage>=3?<><path d="M10 39v-9l10-6v19l-10 6 11 6 9-5m22-8 10-6v10l-11 6M58 37l4-3M10 30l10 6" fill="currentColor" opacity=".52"/><path d="M7 44l9-5 8 4"/></>:null}
  {stage===4?<><path d="M36 14V5m-7 9 7-5 7 5M31 6l5-3 5 3M22 21l14-8 14 8M23 45l5 3m19-3-5 3M17 17l4-5m34 5-4-5"/><circle cx="36" cy="6" r="3" fill="currentColor"/></>:null}
 </svg>
}
const stageReason:Record<string,string>={"stage-rule-unconfirmed":"后续建设阈值尚未确认。","current-mastery-pending":"当前正式掌握度待核验或待确认权重。","minimum-mastery-not-met":"尚未达到下一已批准阶段阈值。","independent-initial-evidence-required":"仍需首次独立有效核验。","approved-thresholds-met":"已达到当前批准的建设阈值。"}
export function E5StageSummary({row}:{row:E5Knowledge}){const next=row.nextStageThreshold;const threshold=next&&typeof next==="object"&&"minimumMastery"in next&&(typeof next.minimumMastery==="number"||typeof next.minimumMastery==="string")?Number(next.minimumMastery):null;return <div className="e5-stage-description"><E5StageIcon stage={row.stage}/><div><strong>{stageNames[row.stage]??'阶段未记录'}</strong>{row.historicalStage!==undefined&&row.historicalStage!==row.stage&&<p>历史阶段：{stageNames[row.historicalStage]??'历史记录'}</p>}<p>{row.stage===0?'未凭独立核验解锁主体建设。':'阶段取实际记录；风险变化不凭空降低或提升阶段。'}</p>{typeof row.stageMissingReason==="string"&&<p className="e5-muted">{stageReason[row.stageMissingReason]??row.stageMissingReason}</p>}{threshold!==null&&Number.isFinite(threshold)&&<p>下一批准阶段最低正式掌握度 {percent(threshold)}{row.value!=null?" · 距阈值 "+new Intl.NumberFormat("zh-CN",{maximumFractionDigits:2}).format(Math.max(0,threshold-row.value))+" 个百分点":""}。</p>}</div></div>}
export function StageNumbers({stage}:{stage:E5Stage}){return <div className="e5-stage-numbers"><strong>{stage.collectedCount} / {stage.plannedCount}</strong><span>{stage.percent==null?'待规划':percent(stage.percent)}</span></div>}
const eventNames:Record<string,string>={'stage-rules-confirmed':'阶段规则已确认','independent-verification':'独立核验','assessment-corrected':'实际复评纠错','evidence-withdrawn':'证据撤回','evidence-restored':'证据恢复','approved-formal-attachment':'正式知识绑定'}
export function E5StageEvents({events,rows}:{events:E5StageEvent[];rows:E5Knowledge[]}){
 const [selected,setSelected]=useState<string>(),[playing,setPlaying]=useState(false)
 const event=events.find(e=>e.id===selected)??events[0]
 if(!event)return null
 const label=rows.find(r=>r.knowledgeId===event.knowledgeId)?.title??event.knowledgeId
 return <aside className="e5-growth-event" data-testid="e5-actual-stage-events" data-stage-event-id={event.id}>
  <div className="e5-head"><div><strong>真实阶段变化 · {label}</strong><p>{stageNames[event.before]} → {stageNames[event.after]} · {eventNames[event.source??'']??'实际记录'}</p></div>
   <button type="button" onClick={()=>setPlaying(v=>!v)}>{playing?'结束回放':event.after>event.before?'播放实际成长反馈':'查看实际阶段变化'}</button></div>
  {events.length>1&&<label>阶段变化记录<select value={event.id} onChange={e=>{setSelected(e.target.value);setPlaying(false)}}>{events.slice(0,100).map(e=><option key={e.id} value={e.id}>{rows.find(r=>r.knowledgeId===e.knowledgeId)?.title??e.knowledgeId} · {e.before}→{e.after}</option>)}</select></label>}
  {playing&&<div className={'e5-stage-replay '+(event.after>event.before?'e5-stage-grow':'e5-stage-maintenance')} data-testid="e5-stage-replay"><E5StageIcon stage={event.before}/><span aria-hidden="true">→</span><div className="e5-result-icon"><E5StageIcon stage={event.after}/></div><div><p>实际记录 {event.id}</p>{event.receiptId&&<small>核验回执 · {event.receiptId}</small>}<p>回放只展示实际变化，不修改分数、资源或状态。</p><button type="button" onClick={()=>setPlaying(false)}>跳过回放</button></div></div>}
 </aside>
}