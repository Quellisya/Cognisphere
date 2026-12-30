import {useMemo,useState} from 'react'
import type {KnowledgePlot} from './V2RSurfaceClient'
import type {NavPlanet} from './V2RNavigationClient'
type Plot=Pick<KnowledgePlot,'id'|'name'|'planetId'|'sourceMissing'|'noteId'|'x'|'z'>
type Planet=Pick<NavPlanet,'id'|'name'>
export const proofPageSize=24

export function R08ProofPicker({plots,planets,selected,onSelect}:{plots?:readonly Plot[];planets?:readonly Planet[];selected:string;onSelect:(id:string)=>void}){
 const [query,setQuery]=useState(''),[page,setPage]=useState(0)
 const rows=useMemo(()=>{
   const names=new Map(planets?.map(p=>[p.id,p.name]))
   return (plots??[]).filter(p=>!p.sourceMissing&&!!p.noteId).map(p=>{
     const planet=names.get(p.planetId)
     return {id:p.id,label:[p.name,planet,Number.isFinite(p.x)&&Number.isFinite(p.z)?'坐标 '+p.x+', '+p.z:undefined].filter(Boolean).join(' · '),search:(p.name+' '+(planet??'')).toLocaleLowerCase()}
   })
 },[plots,planets])
 const key=query.trim().toLocaleLowerCase()
 const hits=useMemo(()=>key?rows.filter(row=>row.search.includes(key)):rows,[rows,key])
 const pages=Math.max(1,Math.ceil(hits.length/proofPageSize)),current=Math.min(page,pages-1)
 const visible=hits.slice(current*proofPageSize,(current+1)*proofPageSize)
 const pinned=selected&&!visible.some(row=>row.id===selected)?rows.find(row=>row.id===selected):undefined
 return <div className="r08-picker">
   <label>按知识或星球筛选<input type="search" value={query} onChange={e=>{setQuery(e.target.value);setPage(0)}} placeholder="例如：高速缓存"/></label>
   <label>继续核验或查看结果<select value={selected} onChange={e=>onSelect(e.target.value)}>
     <option value="">选择知识地块</option>
     {pinned&&<option value={pinned.id}>当前选择：{pinned.label}</option>}
     {visible.map(row=><option key={row.id} value={row.id}>{row.label}</option>)}
   </select></label>
   <nav aria-label="地块筛选结果分页">
     <span role="status">{plots===undefined?'暂未取得地块数据':!hits.length?'没有符合条件的可核验地块':hits.length+' 项 · 第 '+(current+1)+' / '+pages+' 页'}</span>
     {pages>1&&<><button type="button" disabled={!current} onClick={()=>setPage(current-1)}>上一页地块</button><button type="button" disabled={current>=pages-1} onClick={()=>setPage(current+1)}>下一页地块</button></>}
   </nav>
 </div>
}