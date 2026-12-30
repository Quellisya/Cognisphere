import {useState} from 'react'
import {GrowthCeremony} from './GrowthCeremony'
import {timeLabel,exactText,type E7Exact} from './E7GrowthClient'
import './e7-growth.css'
/** Every displayed transition is a persisted server event. No reward or
 * animation side-effects, network writes, or forced 3D are allowed. */
export type E7GrowthEvent={id:string;kind:string;at:string|number;label?:string;knowledgeId?:string|null;plotId?:string|null;planetId?:string|null;galaxyId?:string|null;taskId?:string|null;criterionIndex?:number|null;receiptIds?:string[];sourceEventId?:string|null;masteryExact?:E7Exact|null;stageRuleVersion?:number|string|null;lineageId?:string|null;sourceId?:string|null;sourceUnitId?:string|null;ruleVersion?:number|string|null;lotId?:string|null;before?:number|string|null;after?:number|string|null;resourceIncome?:E7Exact|null;energyIssued?:E7Exact|null;directKnowledgeIds?:string[];neighborKnowledgeIds?:string[];relationId?:string|null;[key:string]:unknown}
export type E7VerificationTarget={knowledgeId:string;plotId?:string;taskId?:string;criterionIndex?:number;noteId?:string}
export type E7GrowthActions={onOpenVerification?:(target:E7VerificationTarget)=>void;onOpenReview?:(target:{reviewUnitId?:string;knowledgeId?:string})=>void;onLocate?:(target:{planetId:string;plotId:string;knowledgeId?:string})=>void}
const eventLabels:Record<string,string>={'core-stage':'认知核心阶段变化','town-stage':'城镇状态变化','stage-rules-confirmed':'批准建筑阶段规则','independent-verification':'独立核验带来的实际建设变化','assessment-corrected':'正式纠错','evidence-withdrawn':'证据撤回','evidence-restored':'证据恢复','approved-formal-attachment':'确认成果与知识关联','building-stage':'主体建筑阶段变化','review-revival':'有效复习复苏','review-settled':'实际到期复习','relationship-review':'关系独立复习','knowledge-layout':'实际正式收录或迁移','qualified-learning-source':'合格学习证据','verified-correction':'独立证据纠错','correction-recovery':'纠错后确认恢复','relation-confirmed':'已确认关系','mint':'真实资源发放','convert':'能量实际转换','redeem':'装饰兑换','place':'装饰放置','correction':'纠错修订','historical-mint':'历史证据折算'}
export const eventKey=(event:E7GrowthEvent)=>JSON.stringify([event.id,event.kind,event.knowledgeId??null])
export const eventName=(event:E7GrowthEvent)=>event.label||eventLabels[event.kind]||event.kind
export function E7GrowthPlayback({events,actions}: {events:E7GrowthEvent[];actions?:E7GrowthActions}){
 const [selected,setSelected]=useState<string>(),[playing,setPlaying]=useState(false)
 const event=events.find(e=>eventKey(e)===selected)??events[0]
 const groups=new Map<string,E7GrowthEvent[]>()
 for(const row of events){const group=row.kind==="building-stage"?"建设与升级":/mint|convert|redeem|place/.test(row.kind)?"资源与装饰":/correct|withdraw|restor/.test(row.kind)?"更正与恢复":"核验与成长";if(!groups.has(group))groups.set(group,[]);groups.get(group)!.push(row)}
 return <section className="e7-playback" data-testid="e7-growth-playback"><h3>真实成长回放</h3><p className="e7-muted">只显示实际已记录的阶段、关系和复苏变化。跳过、关闭、复看均不结算或重发任何奖励。</p>
 {!event?<p>尚无可回放的实际成长变化。</p>:<>
  <label>成长事件<select aria-label="成长事件" value={eventKey(event)} onChange={e=>{setSelected(e.target.value);setPlaying(false)}}>{[...groups].map(([group,rows])=><optgroup key={group} label={group}>{rows.map(x=><option key={eventKey(x)} value={eventKey(x)}>{typeof x.title==='string'?x.title+' · ':''}{eventName(x)} · {timeLabel(x.at)}</option>)}</optgroup>)}</select></label>
  <p>{eventName(event)} · {timeLabel(event.at)}{typeof event.detail==='string'?' · '+event.detail:''}{event.before!=null&&event.after!=null?' · '+event.before+' → '+event.after:''}</p>
  <button type="button" className="e7-primary" onClick={()=>setPlaying(v=>!v)}>回放实际成长</button>
  {playing&&<GrowthCeremony event={event} label={eventName(event)} close={()=>setPlaying(false)} locate={event.planetId&&event.plotId&&actions?.onLocate?()=>actions.onLocate?.({planetId:event.planetId!,plotId:event.plotId!,...(event.knowledgeId?{knowledgeId:event.knowledgeId}:{})}):undefined}/>}
  {!!event.directKnowledgeIds?.length&&<p>直接复苏知识 {event.directKnowledgeIds.length} 项；{event.neighborKnowledgeIds?.length??0} 项邻近关系响应，不代表邻居通过核验。</p>}
  <details><summary>真实事件与证据定位</summary><dl className="e7-impact"><div><dt>事件 ID</dt><dd>{event.id}</dd></div>{event.sourceEventId&&<div><dt>来源事件</dt><dd>{event.sourceEventId}</dd></div>}{event.receiptIds?.length&&<div><dt>核验回执</dt><dd>{event.receiptIds.join('、')}</dd></div>}{event.resourceIncome!=null&&<div><dt>原实际资源记录</dt><dd>{exactText(event.resourceIncome)}</dd></div>}{event.energyIssued!=null&&<div><dt>原实际能量记录</dt><dd>{exactText(event.energyIssued)}</dd></div>}</dl>
   {event.knowledgeId&&event.taskId&&actions?.onOpenVerification&&<button type="button" onClick={()=>actions.onOpenVerification?.({knowledgeId:event.knowledgeId!,taskId:event.taskId!,...(event.plotId?{plotId:event.plotId}:{}),...(event.criterionIndex!=null?{criterionIndex:event.criterionIndex}:{})})}>查看实际核验证据</button>}
   {event.planetId&&event.plotId&&actions?.onLocate&&<button type="button" onClick={()=>actions.onLocate?.({planetId:event.planetId!,plotId:event.plotId!,...(event.knowledgeId?{knowledgeId:event.knowledgeId}:{})})}>定位知识建筑</button>}
  </details>
 </>}
 </section>
}
