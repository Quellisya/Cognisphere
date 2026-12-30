import { useEffect, useState } from 'react'

import type { Body } from './BodyEditor'
import { StagePath, type Stage } from './StagePath'
import {readNavigation} from './V2RNavigationClient'
import type {KnowledgePlot} from './V2RSurfaceClient'

const types = ['考试','实践','知识','能力','探索']
const questions = {
  scope:'想覆盖哪些内容？', deadline:'计划何时完成？',
  budget:'可投入多少时间？', outcome:'如何验证成果？'
}
type Field = keyof typeof questions
const fields = Object.keys(questions) as Field[]
export type Goal = {id?:string, stages?:Stage[], types:string[]} & Record<Field,string>

export function extractGoal(reply:string): Goal {
  const data = JSON.parse(reply.trim().replace(/^```(?:json)?|```$/g,''))
  const goal:Goal = {types:types.filter(t=>Array.isArray(data.types) && data.types.includes(t)),
    scope:'', deadline:'', budget:'', outcome:''}
  for (const key of fields) if (typeof data[key]==='string') goal[key]=data[key].trim()
  const date = new Date(goal.deadline)
  if (!Number.isFinite(+date) || date.toISOString().slice(0,10)!==goal.deadline) goal.deadline=''
  return goal
}

function missing(goal:Goal) {
  return !goal.types.length ? 'types' : fields.find(k=>!goal[k].trim())
}

function Interview({initial, cancel, saved, token,path}:{
  initial:Goal, cancel:()=>void, saved:(g:Goal)=>void, token:string,path?:string
}) {
  const [goal, edit] = useState(initial)
  const [step, ask] = useState(missing(initial))
  const [status, report] = useState('')
  async function submit() {
    report('保存中')
    try {
      const {id,...data} = goal
      const res = await fetch('/api/v1/goals'+(id?'/'+id:'')+(path?'?path='+encodeURIComponent(path):''),{method:id?'PUT':'POST',
        headers:{'Content-Type':'application/json','X-Session':token}, body:JSON.stringify(data)})
      if (!res.ok) throw Error()
      saved(await res.json())
    } catch { report('保存失败，请检查内容后重试') }
  }
  return <fieldset disabled={status==='保存中'}>
    <legend>{step?'长期目标访谈':'核对长期目标'}</legend>
    {(!step || step==='types') && <>目标类型（可多选）
      {types.map(t=><label key={t}><input type="checkbox" style={{display:'inline',width:'auto'}}
        checked={goal.types.includes(t)} onChange={e=>edit({...goal,types:e.target.checked ?
          [...goal.types,t] : goal.types.filter(v=>v!==t)})}/>{t}</label>)}</>}
    {fields.map(k=>(!step || k===step) && <label key={k}>{questions[k]}
      <input type={k==='deadline'?'date':'text'} maxLength={k==='outcome'?2000:500}
        value={goal[k]} onChange={e=>edit({...goal,[k]:e.target.value})}/></label>)}
    {step ? <button disabled={missing(goal)===step} onClick={()=>ask(missing(goal))}>下一步</button>
      : <button disabled={!!missing(goal)} onClick={submit}>保存目标</button>}
    <button onClick={cancel}>取消访谈</button>
    {status}
  </fieldset>
}

export function Goals({token,draft,interview,bodies,locate,path,onLocateKnowledge}:{
  bodies:Body[],locate:(body:Body)=>void,
  token:string,draft?:Goal,interview:(g?:Goal)=>void,path?:string,onLocateKnowledge?:(plot:KnowledgePlot)=>void
}) {
  const [goals,list] = useState<Goal[]>([])
  const [plots,setPlots]=useState<KnowledgePlot[]>([])
  useEffect(()=>{
    fetch('/api/v1/goals'+(path?'?path='+encodeURIComponent(path):'')).then(r=>r.ok?r.json():[]).then(list).catch(()=>list([]))
  },[path])
  useEffect(()=>{if(!path)return;const controller=new AbortController();readNavigation(path,controller.signal).then(x=>{if(!controller.signal.aborted)setPlots(x.plots)}).catch(()=>{if(!controller.signal.aborted)setPlots([])});return()=>controller.abort()},[path])
  if (draft) return <Interview initial={draft} token={token} path={path} cancel={()=>interview()}
    saved={g=>{list([g,...goals.filter(old=>old.id!==g.id)]); interview()}}/>
  return <>{goals.map(g=><article key={g.id}>
    <strong>{g.scope} · {g.deadline}</strong>
    <p>{g.types.join('、')} · {g.budget}</p><p>{g.outcome}</p>
    <StagePath goal={g} token={token} path={path} bodies={bodies} plots={plots} locate={locate} onLocateKnowledge={onLocateKnowledge}
      saved={updated=>list(old=>old.map(item=>item.id===updated.id?updated:item))}/>
    <button onClick={()=>interview(g)}>修改目标</button>
  </article>)}</>
}
