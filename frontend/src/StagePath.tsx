import { useState } from 'react'
import type { Body } from './BodyEditor'
import type { Goal } from './Goals'
import type {KnowledgePlot} from './V2RSurfaceClient'

export type Stage = {node:string, done:boolean, skipped:string}

export function StagePath({goal,token,bodies,locate,saved,path,plots=[],onLocateKnowledge}:{
  goal:Goal, token:string, bodies:Body[], locate:(body:Body)=>void, saved:(goal:Goal)=>void,path?:string,plots?:KnowledgePlot[],onLocateKnowledge?:(plot:KnowledgePlot)=>void
}) {
  const stages = goal.stages ?? []
  const [choice, choose] = useState('')
  const [status, report] = useState('')
  const nodes = new Map(bodies.map(b=>[b.id,b]))
  const knowledge=new Map(plots.map(p=>[p.knowledgeId,p]))
  const availableKnowledge=plots.filter(p=>!p.sourceMissing&&!stages.some(s=>s.node===p.knowledgeId||s.node===p.noteId))
  const available = bodies.filter(b=>!stages.some(s=>s.node===b.id))
  const label = (b:Body) => {
    const parent = nodes.get(b.parent)
    return parent ? parent.name+' / '+b.name : b.name
  }

  async function save(next:Stage[]) {
    report('保存中')
    const {id,...data} = goal
    try {
      const result = await fetch('/api/v1/goals/'+id+(path?'?path='+encodeURIComponent(path):''),{
        method:'PUT', headers:{'Content-Type':'application/json','X-Session':token},
        body:JSON.stringify({...data, stages:next.map((s,i)=>
          s.skipped && s.skipped!==next[i-1]?.node ? {...s, skipped:''} : s)})
      })
      if (!result.ok) throw Error()
      saved(await result.json())
      choose('')
      report('')
    } catch { report('路径保存失败，请重试') }
  }

  return <fieldset disabled={status==='保存中'}>
    <legend>阶段路径</legend>
    <small>按学习顺序添加星图节点。建议先完成上一阶段，手动完成仅记录计划进度。</small>
    {stages.map((stage,i)=>{
      const body = nodes.get(stage.node)
      const plot=knowledge.get(stage.node)??plots.find(p=>p.noteId===stage.node)
      const name = body ? label(body) : plot?.name??'节点已移除'
      const prev = stages[i-1]
      const prior = prev && nodes.get(prev.node)
      const priorPlot=prev&&(knowledge.get(prev.node)??plots.find(p=>p.noteId===prev.node))
      const skipped = prev && stage.skipped===prev.node
      const update = (patch:Partial<Stage>)=>save(stages.map(s=>s===stage?{...s,...patch}:s))
      return <article key={stage.node}>
        <button disabled={!body&&(!plot||!onLocateKnowledge||plot.sourceMissing)} onClick={()=>body?locate(body):plot&&onLocateKnowledge?.(plot)}>阶段 {i+1} · {name}</button>
        {prev && <p>
          <span>{prev.done?'已满足':skipped?'已跳过':'先修缺口'} · {prior?label(prior):priorPlot?.name??'节点已移除'}</span>
          {!prev.done && <button onClick={()=>update({skipped:skipped?'':prev.node})}>
            {skipped?'恢复先修':'跳过先修'}</button>}
        </p>}
        <button onClick={()=>update({done:!stage.done})}>{stage.done?'已完成，撤销':'标记完成'} · {name}</button>
        {i>0 && <button onClick={()=>{
          const next = [...stages]
          next.splice(i-1,2,stage,prev)
          void save(next)
        }}>上移 · {name}</button>}
        <button onClick={()=>save(stages.filter(s=>s!==stage))}>移除阶段</button>
      </article>
    })}
    <select aria-label="阶段节点" value={choice} onChange={e=>choose(e.target.value)}>
      <option value="">选择阶段节点</option>
      {available.map(b=><option key={b.id} value={b.id}>{label(b)}</option>)}
      {availableKnowledge.map(p=><option key={p.knowledgeId} value={p.knowledgeId}>知识 · {p.name}</option>)}
    </select>
    <button disabled={!available.some(b=>b.id===choice)&&!availableKnowledge.some(p=>p.knowledgeId===choice)}
      onClick={()=>save([...stages,{node:choice,done:false,skipped:''}])}>添加阶段</button>
    <span role="status">{status}</span>
  </fieldset>
}
