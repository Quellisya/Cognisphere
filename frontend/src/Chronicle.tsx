import {useEffect,useState} from 'react'
import type {Body} from './BodyEditor'

type Obj = Record<string,string|number>
type Change = {seq:number,at:string,kind:string,object_id:string,before:Obj|null,after:Obj|null}
export type Award = {id:string,at:string,name:string,kind:string,detail:string,body_id?:string}
type Week = {start:string, revision:number, dp:number}
type Row = {id:string,at:string,label:string,obj:string,target?:string,kind:string,before:unknown,after:unknown}

export function Chronicle({entries,bodies,history,zone,locate}:{entries:Award[],bodies:Body[],history:Week[][],zone:string,locate:(b:Body)=>void}) {
 const [changes,save]=useState<Change[]>([]), [error,fail]=useState(false)
 const [mode,period]=useState('周'),[selected,select]=useState<Row>()
 useEffect(()=>{const c=new AbortController()
   fetch('/api/v1/chronicle',{signal:c.signal}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(save).catch(()=>{if(!c.signal.aborted)fail(true)})
   return ()=>c.abort()
 },[entries])
 const rows:Row[]=changes.map(c=>{
   const obj=(c.after??c.before)!
   const kind=c.kind==='sky'?'天体结构':c.kind==='link'?'关系':'归并'
   return {id:'s'+c.seq,at:c.at,label:(c.before?c.after?'变更':'移除':'新增')+kind,obj:String(obj.name??obj.kind??obj.id),
     target:c.kind==='sky'?c.object_id:undefined,kind,before:c.before,after:c.after}
 })
 for(const e of entries)rows.push({id:'c'+e.id,at:e.at,label:e.kind==='M'?'掌握突破':'贡献 '+e.kind,obj:e.name,
   target:e.body_id,kind:'贡献',before:null,after:e})
 rows.sort((a,b)=>Date.parse(b.at)-Date.parse(a.at))
 const groups=new Map<string,number>()
 for(const [w] of history){const key=w.start.slice(0,mode==='月'?7:mode==='年'?4:10);groups.set(key,(groups.get(key)??0)+w.dp)}
 const current=bodies.find(b=>b.id===selected?.target)
 return <section aria-label="编年史"><h3>编年史</h3>
 <p>当前状态：{bodies.length} 个星图对象 · 已记录新增：{changes.filter(c=>c.kind==='sky'&&!c.before).length} 个</p>
 <label>周期报告<select value={mode} onChange={e=>period(e.target.value)}>{['周','月','年'].map(t=><option key={t}>{t}</option>)}</select></label>
 <p>按周一起始日归属，使用有效结算版本，不含本周预估。</p>
 {[...groups].map(([k,v])=><p key={k}>{k} · 本期新增 {v.toFixed(2)} DP</p>)}
 {!groups.size&&<p>暂无已结算周期。</p>}
 {error&&<p role="alert">结构历史读取失败</p>}
 <ol>{rows.map(r=><li key={r.id}><button onClick={()=>select(r)}>{r.label} · {r.obj}</button> <time dateTime={r.at}>{new Date(r.at).toLocaleString(undefined,{timeZone:zone})}</time></li>)}</ol>
 {selected&&<article aria-label="事件对象"><h4>{selected.kind} · {selected.obj}</h4>
 {current&&<button onClick={()=>locate(current)}>定位当前对象 · {current.name}</button>}
 <p>事件发生时的对象记录</p>
 <pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify({变更前:selected.before,变更后:selected.after},null,2)}</pre>
 </article>}</section>
}
