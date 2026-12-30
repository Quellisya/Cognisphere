import {useText} from './Display'
import {useEffect,useState,type ReactNode} from 'react'
import {c4Expired,toggleC4Selection,type C4Plan} from './C4DomainClient'
import {planetTypeLabel} from './C4PlanetPicker'
const actionLabels:Record<string,string>={create:'新建',reuse:'复用现有',project:'建立引用/投影',review:'候选 · 待核验',archive:'归档原件',reference:'关联已有知识',historical:'历史成果待证',classify:'归属已有原件',metadata:'仅元数据'}
const groupLabels:Record<string,string>={galaxy:'星系',planet:'星球',knowledge:'知识候选',relation:'关联候选',archive:'原件',reference:'已有知识引用',historical:'历史成果',classify:'待整理归属','public-node':'公开节点','public-resource':'公开书目','public-route':'模板导航','public-metadata':'附件元数据','public-tag':'公开天体标签'}
export function C4PlanReview({plan,busy,conflict,onSelect,onResume,onStatus,onConfirm,onEdit,children}:{plan:C4Plan;busy:boolean;conflict?:string;onSelect:(ids:string[])=>void;onResume:()=>void;onStatus:(action:'pause'|'cancel')=>void;onConfirm:()=>void;onEdit?:()=>void;children?:ReactNode}){
 const t=useText()
 const [clock,tick]=useState(0),[notice,setNotice]=useState(''),[cancel,confirmCancel]=useState(false)
 useEffect(()=>{if(plan.status!=='preview')return;const timer=window.setInterval(()=>tick(x=>x+1),1000);return()=>clearInterval(timer)},[plan.proposalId,plan.status,plan.version]);void clock
 useEffect(()=>confirmCancel(false),[plan.proposalId,plan.version])
 const expired=c4Expired(plan), stale=!!conflict||!!plan.summaryOnly||expired||plan.status==='paused'
 const active=plan.status==='preview'&&!stale, selected=new Set(plan.selected), names=new Map(plan.items.map(item=>[item.id,item.name])),groups=new Map<string,C4Plan['items']>()
 for(const row of plan.items){const items=groups.get(row.kind);if(items)items.push(row);else groups.set(row.kind,[row])}
 const title=plan.status==='paused'?'已暂停':plan.status==='cancelled'?'已取消':plan.status==='committed'?'正式处理完成':expired?'已过期':stale?'待重新核对':'候选 · 未提交'
 function toggle(id:string){const result=toggleC4Selection(plan,id,t);setNotice(result.message??'');if(!result.blocked)onSelect(result.selected)}
 function all(){
  const eligible=plan.items.filter(i=>i.allowed&&(i.kind!=='public-tag'||selected.has(i.id))&&(plan.mode!=='planet'||['planet','galaxy','knowledge'].includes(i.kind))),ids=new Set(eligible.map(i=>i.id))
  let changed=true;while(changed){changed=false;for(const item of eligible)if(ids.has(item.id)&&(item.dependsOn??[]).some(d=>plan.items.some(x=>x.id===d)&&!ids.has(d))){ids.delete(item.id);changed=true}}
  setNotice(t(plan.items.some(i=>i.kind==='public-tag')?'全选不包含尚未单独勾选的公开标签。':'全选仅包括当前可提交且依赖闭合的项目。'));onSelect([...ids])
 }
 const confirmLabel=plan.mode==='public'?'确认导入选中项':plan.mode==='material'?'确认所选资料处理':(plan.mode==='planet'||plan.mode==='domain')&&!plan.items.some(row=>!['planet','galaxy'].includes(row.kind)&&selected.has(row.id))?'确认建立星球':'确认收录所选项目'
 return <section className="c4-plan-review" aria-label={t("建域与导入审批预览")} data-c4-proposal-id={plan.proposalId} data-c4-proposal-version={plan.version} data-c4-proposal-status={title}>
  <header><span className="c4-status"><span aria-hidden="true">{active?'◇':plan.status==='committed'?'✓':'Ⅱ'}</span> {t(title)}</span><h3>{plan.title}</h3><small>{t("第 {n} 版").replace("{n}",String(plan.version))} · {plan.origin==='native'?t("原生向导提案"):t("本地提案")}{" "+t("· 已选")+" "}{plan.selected.length}{" "+t("项")}</small></header>
  {active&&plan.draft&&(plan.mode==='domain'||plan.mode==='planet')&&<details open><summary>{t("已明确的定义、范围与路线")}</summary><p>{t("定义：")}{plan.draft.definition||t("未明确")}</p><p>{t("范围：")}{plan.draft.scope||t("未明确")}</p><p>{t("路线：")}{plan.draft.route||t("未明确")}</p></details>}
  {active&&plan.visualType&&<section className="c4-type-preview"><img src={'/planet-atlas/'+plan.visualType+'.svg'} alt=""/><div><strong>{planetTypeLabel(plan.visualType,t)}</strong><p>{t("环境配方独立于学科；不重置学习成绩。")}</p>{plan.environmentRecipe&&<small>{t("稳定环境种子")+" "}{plan.environmentRecipe.seed}{" "+t("· 配方 v")}{plan.environmentRecipe.version}</small>}</div></section>}
  {active&&plan.mode==='planet'&&<p className="c4-instruction">{t("普通建星只正式创建所选星球及必要上层；勾选知识即可一并收录为待建知识，未选候选仍保留。必要依赖会显示在预览中；最终仅确认一次。")}</p>}
  {active&&plan.mode==='domain'&&<p className="c4-instruction">{t("仅此次已选且依赖闭合的项目会正式写入。新增知识待验证，未有独立依据的关联仍是候选。")}</p>}
  {active&&<><div className="c4-actions"><button type="button" disabled={busy} onClick={all}>{t("全选可确认项")}</button><button type="button" disabled={busy} onClick={()=>onSelect([])}>{t("全部撤选")}</button>{onEdit&&<button type="button" disabled={busy} onClick={onEdit}>{t("继续修改方案")}</button>}</div>
   {notice&&<p role="status" className="c4-instruction">{notice}</p>}
   {[...groups].map(([kind,rows])=><section key={kind} className="c4-review-group"><h4>{groupLabels[kind]?t(groupLabels[kind]):kind}</h4>{kind==='public-tag'&&<p>{t("标签需要逐项选择，且所属天体也必须选中；不代表已掌握知识。")}</p>}{rows.map(row=>{
    const picked=selected.has(row.id), locked=plan.mode==='planet'&&kind==='relation'
    return <article key={row.id} data-c4-item-id={row.id} data-selected={picked} data-action={row.action}>
     <label><input type="checkbox" checked={picked} disabled={busy||locked||!row.allowed&&!picked} aria-label={`${row.name} · ${actionLabels[row.action]?t(actionLabels[row.action]):row.action}`} onChange={()=>toggle(row.id)}/><span><strong>{row.name}</strong><small>{actionLabels[row.action]?t(actionLabels[row.action]):row.action} · {picked?t("已选"):t("未选")}</small></span></label>
     {locked&&<small>{t("选择相关知识后可重新核对关联；没有独立依据时仍保留为候选。")}</small>}
     {!!row.dependsOn?.length&&<small>{t("依赖：")}{row.dependsOn.map(id=>(names.get(id)??id)+(selected.has(id)?t("（已选）"):t("（未选）"))).join('、')}</small>}
     {!!row.before&&typeof row.before==='object'&&('noteId' in row.before||'id' in row.before)&&<small>{t("实际已有对象：")}{String(('noteId' in row.before?row.before.noteId:row.before.id)??'').slice(0,12)}{('source' in row.before)&&typeof row.before.source==='string'?' · '+row.before.source:''}</small>}
     {row.issue&&<p className="c4-item-problem">{row.issue}</p>}
    </article>})}</section>)}
   {!!plan.blocking.length&&<ul className="c4-problem" aria-label={t("不能确认的原因")}>{plan.blocking.map((x,i)=><li key={i}>{x}</li>)}</ul>}
   {children}
  </>}
  {stale&&!['cancelled','committed'].includes(plan.status)&&<p role={conflict?'alert':'status'} className="c4-instruction">{conflict??t("历史检查点或方案已过期，须根据当前工作区重新预览，旧版不得提交。")}</p>}
  {active&&<div className="c4-actions"><button className="cg-primary" type="button" data-c4-confirm disabled={busy||!plan.selected.length||!!plan.blocking.length} onClick={onConfirm}>{t(confirmLabel)}</button><button type="button" disabled={busy} onClick={()=>onStatus('pause')}>{t("暂停保留候选")}</button></div>}
  {stale&&!['cancelled','committed'].includes(plan.status)&&<button type="button" disabled={busy} onClick={onResume}>{plan.status==='paused'?t("恢复并重新预览"):t("重新预览")}</button>}
  {!['cancelled','committed'].includes(plan.status)&&<button type="button" disabled={busy} onClick={()=>confirmCancel(x=>!x)}>{cancel?t("保留提案"):t("取消提案")}</button>}
  {cancel&&<section className="c4-instruction"><p>{t("取消只处理未提交候选，不删除已有原文或正式知识。")}</p><button type="button" disabled={busy} onClick={()=>onStatus('cancel')}>{t("确认取消提案")}</button></section>}
 </section>
}
