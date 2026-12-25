import {useEffect, useState} from 'react'
import './planet-graph.css'

type Entry = {entityId:string, projectionId?:string}
type Graph = {
  entityId:string
  notes:{id:string,body:string,source:string}[]
  bodies:{id:string,name:string}[]
  links:{id:string,node:string,target:string,kind:string}[]
  evidence:{verification:{history:{passed:boolean}[]}}[]
}
type Props = {
  path:string, root:string, onTarget:(bodyId:string, projectionId:string)=>void, onClose:()=>void, closeLabel?:string,onOpenApproval?:(relationId?:string)=>void,revision?:number
}

export function PlanetGraph({path,root,onTarget,onClose,closeLabel,onOpenApproval,revision}:Props) {
  const [trail,visit] = useState<Entry[]>([{entityId:root}])
  const [edge,highlight] = useState('')
  const [limit,expand] = useState(8)
  const [data,setData] = useState<Graph|null>()
  const entry = trail.at(-1)!
  function navigate(next:Entry[]) {
    setData(undefined)
    highlight('')
    expand(8)
    visit(next)
  }
  function back() {
    if (trail.length>1) navigate(trail.slice(0,-1))
    else onClose()
  }
  useEffect(()=>{
    setData(undefined)
    const controller = new AbortController()
    const query = new URLSearchParams({path,...entry})
    fetch('/api/v2/neighborhood?'+query,{signal:controller.signal}).then(async response=>{
      if (!response.ok) throw Error()
      const result = await response.json()
      if (!controller.signal.aborted) setData(result)
    }).catch(()=>{if (!controller.signal.aborted) setData(null)})
    return ()=>controller.abort()
  },[entry,path,revision])
  const note = data?.notes.find(n=>n.id===data.entityId)
  const history = data?.evidence.flatMap(item=>item.verification.history) ?? []
  const title = (id:string)=>data?.notes.find(n=>n.id===id)?.body.split('\n')[0]
    || data?.bodies.find(b=>b.id===id)?.name || id
  return <aside className="planet-graph" aria-label="知识关系图" onKeyDown={event=>{
    if (event.key==='Escape') {event.preventDefault(); back()}
  }}>
    <div className="graph-heading"><strong>知识关系图</strong><button onClick={back}>{trail.length>1?'返回上一节点':closeLabel ?? '返回星图'}</button></div>
    {onOpenApproval&&<button type="button" onClick={()=>onOpenApproval()}>审阅关系与变更</button>}
    {data===null ? <button onClick={()=>navigate([...trail.slice(0,-1),{...entry}])}>读取失败，重试</button>
      : !data ? <p role="status">正在读取相邻知识…</p> : <>
      <h3 aria-live="polite">{title(data.entityId)}</h3>
      {note && <>
        <p>{note.body.split('\n').slice(1).join('\n').trim() || '暂无补充说明'}</p>
        <small>来源 · {note.source || '未知'}</small>
      </>}
      <p>掌握状态 · {history.length ? '核验通过 '+history.filter(h=>h.passed).length+' / '+history.length+' 次' : '未知'}</p>
      {!data.links.length ? <p>暂无关联知识。可在管理中为笔记添加投影。</p>
        : <small>相邻关系 · {data.links.length} 条</small>}
      {data.links.slice(0,limit).map(link=>{
        const outgoing = link.node===data.entityId
        const other = outgoing ? link.target : link.node
        const selected = edge===link.id
        const source = data.notes.find(n=>n.id===link.node)?.source
        return <article key={link.id}>
          <div>
            <button aria-pressed={selected} onClick={()=>highlight('')}>{title(data.entityId)}</button>
            <button aria-pressed={selected} onClick={()=>highlight(selected?'':link.id)}
              aria-label={title(link.node)+' '+link.kind+' '+title(link.target)}>
              {link.kind}<br/>{outgoing?'⟶':'⟵'}
            </button>
            <button aria-pressed={selected} onClick={()=>{
              if (link.kind==='投影' && outgoing) {
                if (other===root) navigate([trail[0]])
                else onTarget(other,link.id)
              } else navigate([...trail,link.kind==='投影'?{entityId:other,projectionId:link.id}:{entityId:other}])
            }}>{title(other)}</button>
          </div>
          <small>来源笔记 · {source || '未知'}</small>
          {onOpenApproval&&link.kind!=='投影'&&<button type="button" aria-label={'查看关系依据与审批 · '+title(link.node)+' '+link.kind+' '+title(link.target)} onClick={()=>onOpenApproval(link.id)}>查看依据与审批</button>}
        </article>
      })}
      {data.links.length>limit && <button onClick={()=>expand(limit+8)}>展开更多（剩余 {data.links.length-limit} 条）</button>}
    </>}
  </aside>
}
