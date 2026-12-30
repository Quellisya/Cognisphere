import type { Body } from './BodyEditor'
import { useState } from 'react'

export type Plan = {name:string, discussion:string, branches:string[]}

export function parsePlan(reply:string): Plan {
  const plan = JSON.parse(reply.trim().replace(/^```(?:json)?|```$/g, ''))
  const valid = (s:unknown) => typeof s === 'string' && s.trim() && s.length <= 80
  if (!valid(plan.name) || typeof plan.discussion !== 'string' || !plan.discussion.trim() ||
      !Array.isArray(plan.branches) || !plan.branches.length || plan.branches.length > 8 ||
      !plan.branches.every(valid) || new Set(plan.branches).size !== plan.branches.length) throw Error()
  return plan
}

export function Proposal({plan, revise, commit}: {
  plan: Plan, revise: () => void, commit: (added:Body[]) => void
}) {
  const [picked, pick] = useState(plan.branches.map((_,i)=>i))
  const [mode, choose] = useState('全量')
  function submit() {
    const root:Body = {id:crypto.randomUUID(), name:plan.name, kind:'星系', parent:'', x:32, y:35, color:'#de99ff'}
    commit([root, ...plan.branches.filter((_,i)=>picked.includes(i)).map((name,i):Body => ({
      id:crypto.randomUUID(), name, kind:'天体', parent:root.id,
      x:12 + i%4*21, y:56 + Math.floor(i/4)*18, color:'#88ccff'
    }))])
  }
  return <article>
    <h3>{plan.name} · 导入预览</h3>
    <p>{plan.discussion}</p>
    {['全量','精简','自定义'].map(label => <button key={label} aria-pressed={mode===label}
      onClick={() => {choose(label); pick(label==='精简' ? [0] : plan.branches.map((_,i)=>i))}}>{label}</button>)}
    {plan.branches.map((name,i) => <label key={name} style={{display:'block'}}>
      <input type="checkbox" style={{display:'inline',width:'auto'}} disabled={mode!=='自定义'}
        checked={picked.includes(i)} onChange={e => pick(e.target.checked ? [...picked,i] : picked.filter(n=>n!==i))}/>
      {name}</label>)}
    <button onClick={revise}>继续讨论</button>
    <button onClick={submit}>确认导入</button>
  </article>
}
