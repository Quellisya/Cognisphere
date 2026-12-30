import { appearance, Celestials } from './Celestials'
import { createContext, useContext, useEffect, useState } from 'react'
import type { Body } from './BodyEditor'

export const skyPageSize = 200
export const ActiveBody = createContext<string|null|undefined>(undefined)
export const VisibleBodies = createContext<Body[]>([])

type Evidence = {body_id:string, content:number, level:number, risk:number}
type State = {items:Evidence[]}

export function Growth({bodies,choose,notes,projected}:{
  bodies:Body[], choose:(body:Body)=>void, notes:{id?:string,body:string}[],
  projected:(id:string|undefined,target:string)=>boolean
}) {
  const [units,setUnits] = useState<Evidence[]>([])
  useEffect(()=>{
    let request:AbortController
    function refresh(){
      request?.abort()
      request = new AbortController()
      fetch('/api/v1/echoes',{signal:request.signal}).then(r=>r.json()).then(data=>{
        setUnits(Object.values<State>(data.states).flatMap(s=>s.items))
      }).catch(()=>{})
    }
    refresh()
    window.addEventListener('memory-change',refresh)
    return ()=>{ request.abort(); window.removeEventListener('memory-change',refresh) }
  },[])

  const children = new Map<string,string[]>()
  for (const b of bodies) {
    if (!children.has(b.parent)) children.set(b.parent,[])
    children.get(b.parent)!.push(b.id)
  }
  const [selected,select] = useState<string>()
  const active = useContext(ActiveBody)
  const visible = useContext(VisibleBodies)
  const planets = visible.map(body=>{
    const ids = new Set([body.id])
    for (const id of ids) children.get(id)?.forEach(child=>ids.add(child))
    const records = notes.filter(n=>Array.from(ids).some(id=>projected(n.id,id)))
    const items = units.filter(u=>ids.has(u.body_id))
    const count = ids.size-1+records.length
    const content = records.reduce((n,r)=>n+r.body.length,0)+items.reduce((n,u)=>n+u.content,0)
    const level = Math.max(0,...items.map(u=>u.level))
    const risk = Math.max(level,...items.map(u=>u.risk))
    const light = items.reduce((n,u)=>n+(u.level<2?1:0),0)
    const status = items.length ? '已点亮 '+light+' · '+['稳定','待复习','记忆衰退','需重新学习'][level] : '未核验'
    const ring = items.length>=2
    const form = body.kind==='天体' ? '天体' : body.form && body.form!=='自动' ? body.form :
      count===2 ? '双星' : count>2 ? '星团' : '星云'
    const title = (body.kind==='星系'?form+' · 结构 '+count+' · ':'天体 · ')+status+(ring?' · 星环':'')
    return {...appearance(body,visible.length,count), body, form, title, ring,
      glow:items.length?'0 0 '+(24-risk*6)+'px '+(6-risk*2)+'px currentColor':undefined,
      brightness:items.length ? .58+Math.min(.8,light*.24+Math.log2(content+1)*.02) : undefined}
  })
  return <div className="planets" key={visible[0]?.parent}>
    <Celestials planets={planets} selected={active === undefined ? selected : active ?? undefined}
      activate={p=>{select(p.id); choose(p.body)}}/>
  </div>
}
