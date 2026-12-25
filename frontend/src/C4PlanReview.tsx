import {useEffect,useState,type ReactNode} from 'react'
import {c4Expired,toggleC4Selection,type C4Plan} from './C4DomainClient'
import {planetTypeLabel} from './C4PlanetPicker'
const actionLabels:Record<string,string>={create:'新建',reuse:'复用现有',project:'建立引用/投影',review:'候选 · 待核验',archive:'归档原件',reference:'关联已有知识',historical:'历史成果待证',classify:'归属已有原件',metadata:'仅元数据'}
const groupLabels:Record<string,string>={galaxy:'星系',planet:'星球',knowledge:'知识候选',relation:'关联候选',archive:'原件',reference:'已有知识引用',historical:'历史成果',classify:'待整理归属','public-node':'公开节点','public-resource':'公开书目','public-route':'模板导航','public-metadata':'附件元数据'}
export function C4PlanReview({plan,busy,conflict,onSelect,onResume,onStatus,onConfirm,onEdit,children}:{plan:C4Plan;busy:boolean;conflict?:string;onSelect:(ids:string[])=>void;onResume:()=>void;onStatus:(action:'pause'|'cancel')=>void;onConfirm:()=>void;onEdit?:()=>void;children?:ReactNode}){
 const [clock,tick]=useState(0),[notice,setNotice]=useState(''),[cancel,confirmCancel]=useState(false)
 useEffect(()=>{if(plan.status!=='preview')return;const timer=window.setInterval(()=>tick(x=>x+1),1000);return()=>clearInterval(timer)},[plan.proposalId,plan.status,plan.version]);void clock
 useEffect(()=>confirmCancel(false),[plan.proposalId,plan.version])
 const expired=c4Expired(plan), stale=!!conflict||!!plan.summaryOnly||expired||plan.status==='paused'
 const active=plan.status==='preview'&&!stale, selected=new Set(plan.selected), names=new Map(plan.items.map(item=>[item.id,item.name])),groups=new Map<string,C4Plan['items']>()
 for(const row of plan.items){const items=groups.get(row.kind);if(items)items.push(row);else groups.set(row.kind,[row])}
 const title=plan.status==='paused'?'已暂停':plan.status==='cancelled'?'已取消':plan.status==='committed'?'正式处理完成':expired?'已过期':stale?'待重新核对':'候选 · 未提交'
 function toggle(id:string){const result=toggleC4Selection(plan,id);setNotice(result.message??'');if(!result.blocked)onSelect(result.selected)}
 function all(){
  const eligible=plan.items.filter(i=>i.allowed&&(plan.mode!=='planet'||['planet','galaxy'].includes(i.kind))),ids=new Set(eligible.map(i=>i.id))
  let changed=true;while(changed){changed=false;for(const item of eligible)if(ids.has(item.id)&&(item.dependsOn??[]).some(d=>plan.items.some(x=>x.id===d)&&!ids.has(d))){ids.delete(item.id);changed=true}}
  setNotice('全选仅包括当前可提交且依赖闭合的项目。');onSelect([...ids])
 }
 const confirmLabel=plan.mode==='public'?'确认导入选中项':plan.mode==='material'?'确认所选资料处理':plan.mode==='planet'?'确认建立星球':'确认所选建域项目'
 return <section className="c4-plan-review" aria-label="建域与导入审批预览" data-c4-proposal-id={plan.proposalId} data-c4-proposal-version={plan.version} data-c4-proposal-status={title}>
  <header><span className="c4-status"><span aria-hidden="true">{active?'◇':plan.status==='committed'?'✓':'Ⅱ'}</span> {title}</span><h3>{plan.title}</h3><small>第 {plan.version} 版 · {plan.origin==='native'?'原生向导提案':'本地提案'} · 已选 {plan.selected.length} 项</small></header>
  {active&&plan.draft&&(plan.mode==='domain'||plan.mode==='planet')&&<details open><summary>已明确的定义、范围与路线</summary><p>定义：{plan.draft.definition||'未明确'}</p><p>范围：{plan.draft.scope||'未明确'}</p><p>路线：{plan.draft.route||'未明确'}</p></details>}
  {active&&plan.visualType&&<section className="c4-type-preview"><img src={'/planet-atlas/'+plan.visualType+'.svg'} alt=""/><div><strong>{planetTypeLabel(plan.visualType)}</strong><p>环境配方独立于学科；不重置学习成绩。</p>{plan.environmentRecipe&&<small>稳定环境种子 {plan.environmentRecipe.seed} · 配方 v{plan.environmentRecipe.version}</small>}</div></section>}
  {active&&plan.mode==='planet'&&<p className="c4-instruction">普通建星只正式创建所选星球及必要上层；完整知识与关系继续作为候选。要一次收录所选闭包，请显式切换建域。</p>}
  {active&&plan.mode==='domain'&&<p className="c4-instruction">仅此次已选且依赖闭合的项目会正式写入。新增知识待验证，未有独立依据的关联仍是候选。</p>}
  {active&&<><div className="c4-actions"><button type="button" disabled={busy} onClick={all}>全选可确认项</button><button type="button" disabled={busy} onClick={()=>onSelect([])}>全部撤选</button>{onEdit&&<button type="button" disabled={busy} onClick={onEdit}>继续修改方案</button>}</div>
   {notice&&<p role="status" className="c4-instruction">{notice}</p>}
   {[...groups].map(([kind,rows])=><section key={kind} className="c4-review-group"><h4>{groupLabels[kind]??kind}</h4>{rows.map(row=>{
    const picked=selected.has(row.id), locked=plan.mode==='planet'&&!['planet','galaxy'].includes(kind)
    return <article key={row.id} data-c4-item-id={row.id} data-selected={picked} data-action={row.action}>
     <label><input type="checkbox" checked={picked} disabled={busy||locked||!row.allowed&&!picked} aria-label={`${row.name} · ${actionLabels[row.action]??row.action}`} onChange={()=>toggle(row.id)}/><span><strong>{row.name}</strong><small>{actionLabels[row.action]??row.action} · {picked?'已选':'未选'}</small></span></label>
     {locked&&<small>此项仅保留在普通建星的候选规划。</small>}
     {!!row.dependsOn?.length&&<small>依赖：{row.dependsOn.map(id=>(names.get(id)??id)+(selected.has(id)?'（已选）':'（未选）')).join('、')}</small>}
     {!!row.before&&typeof row.before==='object'&&('noteId' in row.before||'id' in row.before)&&<small>实际已有对象：{String(('noteId' in row.before?row.before.noteId:row.before.id)??'').slice(0,12)}{('source' in row.before)&&typeof row.before.source==='string'?' · '+row.before.source:''}</small>}
     {row.issue&&<p className="c4-item-problem">{row.issue}</p>}
    </article>})}</section>)}
   {!!plan.blocking.length&&<ul className="c4-problem" aria-label="不能确认的原因">{plan.blocking.map((x,i)=><li key={i}>{x}</li>)}</ul>}
   {children}
  </>}
  {stale&&!['cancelled','committed'].includes(plan.status)&&<p role={conflict?'alert':'status'} className="c4-instruction">{conflict??'历史检查点或方案已过期，须根据当前工作区重新预览，旧版不得提交。'}</p>}
  {active&&<div className="c4-actions"><button className="cg-primary" type="button" data-c4-confirm disabled={busy||!plan.selected.length||!!plan.blocking.length} onClick={onConfirm}>{confirmLabel}</button><button type="button" disabled={busy} onClick={()=>onStatus('pause')}>暂停保留候选</button></div>}
  {stale&&!['cancelled','committed'].includes(plan.status)&&<button type="button" disabled={busy} onClick={onResume}>{plan.status==='paused'?'恢复并重新预览':'重新预览'}</button>}
  {!['cancelled','committed'].includes(plan.status)&&<button type="button" disabled={busy} onClick={()=>confirmCancel(x=>!x)}>{cancel?'保留提案':'取消提案'}</button>}
  {cancel&&<section className="c4-instruction"><p>取消只处理未提交候选，不删除已有原文或正式知识。</p><button type="button" disabled={busy} onClick={()=>onStatus('cancel')}>确认取消提案</button></section>}
 </section>
}
