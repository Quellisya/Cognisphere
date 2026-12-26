import {useEffect,useState} from 'react'
import {readD2Suggestions,type D2MaintenanceTarget,type D2Suggestion} from './D2MaintenanceClient'
import './d2-maintenance.css'

/** A quiet, optional view of one actual pending suggestion. It never starts
 * a scan or calls a model, never pushes on a focused reading surface, and
 * opens the exact identity in the shared maintenance center. */
export function D2GuideSuggestionHint({path,token,enabled,revision=0,onOpen}:{path:string;token:string;enabled:boolean;revision?:number;onOpen:(target:D2MaintenanceTarget)=>void}){
 const [current,setCurrent]=useState<D2Suggestion>()
 useEffect(()=>{
  setCurrent(undefined)
  if(!enabled)return
  const c=new AbortController()
  readD2Suggestions({path,token,signal:c.signal},{status:'pending',limit:1}).then(data=>{
   if(!c.signal.aborted)setCurrent(data.items.find(item=>item.status==='pending'))
  }).catch(()=>{if(!c.signal.aborted)setCurrent(undefined)})
  return()=>c.abort()
 },[path,token,enabled,revision])
 if(!enabled||!current)return null
 return <aside className="d2-guide-hint" data-suggestion-id={current.id} data-suggestion-revision={current.revision} aria-label="巡检建议提示">
  <div><strong>有一条待处理的巡检建议</strong><small>{current.claim}{current.endpoints.length>0&&<> · {current.endpoints.map(item=>item.title).filter(Boolean).join(' / ')}</>}</small></div>
  <button type="button" onClick={()=>onOpen({suggestionId:current.id,tab:'suggestions'})}>查看建议详情</button>
 </aside>
}