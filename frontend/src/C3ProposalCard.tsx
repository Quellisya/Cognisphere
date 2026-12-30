import type { ReactNode } from 'react'
import './c3-proposal-card.css'

export type C3Phase = 'candidate'|'paused'|'conflict'|'expired'|'cancelled'|'applied'|'undone'
export type C3DiffItem = {id:string; group:string; title:string; action:string; before?:string; after?:string; dependencies?:string[]; allowed?:boolean; issue?:string; reason?:string; evidence?:{id:string;label:string;origin?:string;independent?:boolean;onOpen?:()=>void}[]}
const phases:Record<C3Phase,[string,string]>={candidate:['◇','候选 · 尚未提交'],paused:['Ⅱ','已暂停'],conflict:['!','存在冲突'],expired:['◷','预览已过期'],cancelled:['×','已取消'],applied:['✓','已正式提交'],undone:['↶','已撤销']}
export function C3ProposalCard({title,phase,items,selected,onToggle,onFocus,focusedId,locked=false,notice,children}:{title:string;phase:C3Phase;items:C3DiffItem[];selected:string[];onToggle?:(id:string)=>void;onFocus?:(id:string)=>void;focusedId?:string;locked?:boolean;notice?:string;children?:ReactNode}) {
  const picked=new Set(selected), names=new Map(items.map(i=>[i.id,i.title])), groups=new Map<string,C3DiffItem[]>()
  for(const item of items){const rows=groups.get(item.group);if(rows)rows.push(item);else groups.set(item.group,[item])}
  return <article className="c3-proposal-card" data-phase={phase} aria-label={title}>
    <header><span className="c3-phase"><i aria-hidden="true">{phases[phase][0]}</i>{phases[phase][1]}</span><h3>{title}</h3>{items.length>0&&<p>{items.length} 项变更 · 已选 {items.filter(i=>picked.has(i.id)).length} 项</p>}</header>
    {notice && <p className="c3-notice" role="status">{notice}</p>}
    {Array.from(groups,([group,rows])=><section key={group}><h4>{group}</h4>{rows.map(item=><div key={item.id} className="c3-change" data-c3-diff-id={item.id} data-selected={picked.has(item.id)} data-focused={focusedId===item.id}>
      <div className="c3-change-heading"><label>{onToggle && <input type="checkbox" checked={picked.has(item.id)} disabled={locked||phase!=='candidate'||item.allowed===false&&!picked.has(item.id)} onChange={()=>onToggle(item.id)} aria-label={`${item.action} ${item.title}（${group}）`}/>}<span className="c3-action">{item.action}</span><strong>{item.title}</strong></label>
       {onFocus&&<button type="button" aria-label={'在星图查看 · '+item.title} aria-pressed={focusedId===item.id} onClick={()=>onFocus(item.id)}>定位差异</button>}</div>
      {item.reason&&<p className="c3-deps">变更原因 · {item.reason}</p>}
      {item.issue&&<p className="c3-change-issue">待处理 · {item.issue}</p>}
      {(item.before!==undefined||item.after!==undefined)&&<dl className="c3-diff">{item.before!==undefined&&<div><dt>变更前</dt><dd>{item.before||'（空）'}</dd></div>}{item.after!==undefined&&<div><dt>变更后</dt><dd>{item.after||'（空）'}</dd></div>}</dl>}
      {!!item.dependencies?.length && <p className="c3-deps">依赖：{item.dependencies.map(id=>(names.get(id)??id)+(picked.has(id)?'（已选）':'（未选）')).join('、')}</p>}
      {!!item.evidence?.length && <details><summary>查看依据（{item.evidence.length}）</summary><ul>{item.evidence.map(e=><li key={e.id}><strong>{e.label}</strong>{e.origin&&<span> · 原始来源：{e.origin}</span>}{e.independent!==undefined&&<span> · {e.independent?'独立核验':'非独立依据'}</span>}{e.onOpen&&<button type="button" onClick={e.onOpen}>阅读证据原文</button>}</li>)}</ul></details>}
    </div>)}</section>)}
    {children && <footer>{children}</footer>}
  </article>
}
