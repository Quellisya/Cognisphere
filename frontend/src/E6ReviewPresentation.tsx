import {useText} from './Display'
import {useId,useState,type RefObject} from 'react'
import type {E6Unit,E6Event,E6Mode,E6Prediction} from './E6ReviewClient'
import {rec} from './E3EvaluationClient'
const identity=(s:string)=>s
type Text=(s:string)=>string
const known=(labels:Record<string,string>,code:string,t:Text)=>Object.prototype.hasOwnProperty.call(labels,code)?t(labels[code]):code
export const e6Error=(e:unknown,t:Text=identity)=>e instanceof Error?e.message:t('未取得真实复习回执。')
export const stateLabel=(state:string,t:Text=identity)=>known({stable:'实际稳定',due:'待复习',declined:'实测衰退',relearn:'需重新学习'},state,t)
export const riskLabel=(risk:E6Unit['risk'],t:Text=identity)=>typeof risk==='number'?t(['低风险','候选风险','高风险','优先重新核验'][risk]??'风险待确认'):risk===null?t('尚无风险估计'):typeof risk==='string'?known({low:'低风险',candidate:'候选风险',high:'高风险',urgent:'优先重新核验'},risk,t):t('以实际风险记录为准')
export function dueDate(value?:string|null,t:Text=identity){return value?value.replace('T',' ').slice(0,16)+(value.endsWith('Z')||value.endsWith('+00:00')?' UTC':value.match(/[+-]\d\d:\d\d$/)?.[0]??''):t('尚未记录')}
const resultLabels={'independent-correct':'独立正确','hinted-correct':'提示后正确','critical-failure':'关键失败',partial:'部分正确',pending:'待核验','self-assessed':'自评待查',skipped:'跳过','open-book':'开卷练习'}
const resultLabel=(v:string,t:Text)=>Object.values(resultLabels).includes(v)?t(v):known(resultLabels,v,t)
export function E6EventView({event,receiptId}:{event:E6Event;receiptId?:string|null}){
 const t=useText()
 const receipt=receiptId??event.receiptId??(rec(event.evaluationReceipt)&&typeof event.evaluationReceipt.id==="string"?event.evaluationReceipt.id:null),revival=rec(event.revival)?event.revival:undefined
 return <article className="e6-result" data-testid="e6-review-receipt">
  <h3 role="status">{event.outcome==='critical-failure'||event.result==='关键失败'?t("本次未通过"):event.outcome==='independent-correct'||event.result==='独立正确'?t("本次通过 · 独立作答"):resultLabel(event.result,t)}</h3>{(event.outcome==='critical-failure'||event.result==='关键失败')&&<p>{t("已记录这次尝试，不代表已掌握，也不会获得复习奖励。")}</p>}<p>{typeof event.score==='number'?t("实际评分")+" "+event.score+'/4 · ':''}{event.confidence?t("置信")+" "+event.confidence+' · ':''}{event.consumesCycle===true?t("本次实际到期周期已结算"):event.consumesCycle===false?t("未抵扣到期周期"):t("历史记录 · 现代周期回执未记录")}</p>
  {event.reason&&<p>{event.reason}</p>}<p>{event.stage!=null?t("实际复习阶段")+" "+event.stage+' · ':''}{event.days!=null?t("下次实际间隔")+" "+event.days+" "+t("天 ·")+" ":''}{t("下一到期")+" "}{dueDate(event.due,t)}</p>
  {event.early&&<p className="e6-muted">{t("提前/考前练习保留原到期周期；不提前抵扣、不发放重复奖励。")}</p>}
  {event.rewardEligible===true?<p>{event.rewardRecorded===true?t("实际独立复习贡献已记录。"):t("符合本次独立到期复习的结算资格；实际资源以独立账本为准。")}</p>:event.rewardEligible===false?<p>{t("没有新的独立复习结算资格。")}</p>:<p>{t("历史结算资格未记录，不推断新增奖励。")}</p>}
  {receipt&&<small>{t("实际复习回执 ·")+" "}{receipt}</small>}{event.at&&<small>{t("记录时间 ·")+" "}{dueDate(event.at,t)}</small>}
  {revival&&<details><summary>{t("实际复苏反馈")}</summary><p>{t("仅本次直接合格的实际知识获得复苏；相关邻居仅视觉回应，不独立计分。")}</p>{Array.isArray(revival.directKnowledgeIds)&&<p>{t("直接知识")+" "}{revival.directKnowledgeIds.length}{" "+t("项")}</p>}{Array.isArray(revival.neighborKnowledgeIds)&&<p>{t("相邻视觉回应")+" "}{revival.neighborKnowledgeIds.length}{" "+t("项")}</p>}</details>}
 </article>
}
function predictionText(p:E6Prediction){
 const provisional=rec(p.provisional)?p.provisional.state:undefined
 if(provisional==='building'||provisional==='pending-check'||provisional==='provisional')return '已保存待抽查建设声明；正式掌握度保持实际历史结果。'
 return '已保存答前自评，尚待独立核验；没有自动掌握或完成建设。'
}
export function E6UnitPane({unit,retryFresh,ready,busy,early,allowPrediction,onPredict,onSubmit,onSkip,onCancel,onOpenKnowledge,questionHeadingRef}:{unit:E6Unit;retryFresh?:boolean;ready:boolean;busy:boolean;early:boolean;allowPrediction:boolean;onPredict:(independent:boolean)=>void;onSubmit:(answer:string,mode:E6Mode,origin?:HTMLElement)=>void;onSkip:(origin?:HTMLElement)=>void;onCancel?:()=>void;onOpenKnowledge?:()=>void;questionHeadingRef?:RefObject<HTMLHeadingElement|null>}){
 const t=useText()
 const [answer,setAnswer]=useState(''),[mode,setMode]=useState<E6Mode>('独立')
 const p=unit.prediction,questionId=useId()
 return <section className="e6-unit" data-testid="e6-review-unit" data-unit-id={unit.unitId} data-cycle-id={unit.cycle}>
  <div className="e6-head"><div><div className="e6-kicker">{early?'EARLY PRACTICE':'INDEPENDENT REVIEW'}</div><h2>{unit.scope} · {unit.dimension}</h2><p>{unit.relationId?t("独立关系复习 · 不改变正式航道"):t("实际知识复习单元")}{" "+t("· 预计")+" "}{unit.minutes}{" "+t("分钟")}</p></div><span className={'e6-risk e6-risk-'+String(unit.risk)}>{riskLabel(unit.risk,t)}</span></div>
  <details><summary>{t("复习安排与知识详情")}</summary><p>{t("实际状态：")}{stateLabel(unit.actualState,t)}{" "+t("· 到期")+" "}{dueDate(unit.due,t)}{" "+t("· 当前复习阶段")+" "}{unit.stage}</p>
  <p className="e6-muted">{t("风险估计和实测状态独立于历史正式掌握与建筑成果；仅时间经过不会撤销原有历史。")}</p>
  {early&&<p className="e6-warning">{t("提前/考前练习：实际作答可记录，但本次不会消耗当前或未来的原到期周期，也不会重复奖励。")}</p>}
  {onOpenKnowledge&&<button type="button" className="e6-text" onClick={onOpenKnowledge}>{t("查看对应知识建设证据")}</button>}</details>
  <div className="e6-prediction" data-testid="e6-self-assessment"><h3>{t("答前自评")}</h3>{p?<><p>{p.independent?t("自评能独立完成"):t("自评需要帮助")} · {p.sampled?t("本次按实际安排抽查"):t("待实际核验")}</p><p>{t(predictionText(p))}</p></>:early?<p>{t("提前练习不改变原到期周期的自评或抽查。")}</p>:<>
   <p>{t("先选择自己的把握，再独立回答。自评本身不是掌握分。")}</p><div className="e6-actions"><button type="button" disabled={busy||!allowPrediction||!!answer||mode!=='独立'} onClick={()=>onPredict(true)}>{t("自评能独立完成")}</button><button type="button" disabled={busy||!allowPrediction||!!answer||mode!=='独立'} onClick={()=>onPredict(false)}>{t("自评需要帮助")}</button></div>
  </>}</div>
  <div className="e6-question"><h3 ref={questionHeadingRef} tabIndex={-1} data-e6-question-focus aria-describedby={questionId}>{t("向导提问")}</h3>{/Independent synthetic|合成演示/.test(unit.standard)&&<small>{t("合成演示题 · 非个人学习成果")}</small>}<details><summary>{t("本题核验依据")}</summary><p className="e6-standard">{t("冻结标准：")}{unit.standard}</p></details><p id={questionId} className="e6-question-text">{unit.question}</p>
   <details><summary>{t("作答方式：")}{t(mode)}</summary><label>{t("作答方式")}<select value={mode} disabled={busy} onChange={e=>setMode(e.target.value as E6Mode)}>{(['独立','提示后','开卷'] as const).map(m=><option key={m} value={m}>{t(m)}</option>)}</select></label></details>
   {mode!=='独立'&&<p className="e6-muted">{t("提示后、开卷或自评不等于独立正确，也不会获得独立复习结算。")}</p>}
   <label>{t("复习回答")}<textarea value={answer} maxLength={16000} rows={5} disabled={busy} onChange={e=>setAnswer(e.target.value)}/></label>
   <p className="e6-muted">{t("本次只按冻结判据、问题与实际作答评分，不自动发送原始笔记、完整项目或其他私人材料。")}</p>
   <div className="e6-actions"><button className="e6-primary" type="button" disabled={busy||!ready||!answer.trim()} onClick={e=>onSubmit(answer,mode,e.currentTarget)}>{retryFresh?"重新发起复习评分（可能再次计费）":t("确认复习评分")}</button><button type="button" disabled={busy} onClick={e=>onSkip(e.currentTarget)}>{t("暂时跳过本项")}</button>{busy&&onCancel&&<button type="button" onClick={onCancel}>{t("取消本次实际评估")}</button>}</div>
   {!ready&&!busy&&<p role="status">{t("当前暂不可评分，请查看 AI 服务或本项知识状态。")}</p>}
  </div>
  {unit.history.length>0&&<details className="e6-history"><summary>{t("历史复习与抽查（")}{unit.history.length}{" "+t("项）")}</summary>{unit.history.slice(-30).reverse().map((event,n)=><E6EventView key={event.receiptId??event.at??n} event={event}/>)}</details>}
 </section>
}