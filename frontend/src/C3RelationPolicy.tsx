import {useEffect,useRef,useState} from 'react'
import {GuideError} from './GuideClient'
import './c3-relation-access.css'

type Permission='allow'|'deny'
type Policy={
 revision:number,default:Permission,
 domains:{id:string;name:string;write:Permission;overridden:boolean}[]
}
const endpoint='/api/v2/changes/policy'
async function response(res:Response):Promise<Policy>{
 const data=await res.json().catch(()=>null)
 if(!res.ok){
  const detail=data?.detail
  throw new GuideError(res.status,typeof detail==='string'?detail:typeof detail?.message==='string'?detail.message:'无法读取或保存当前工作区关系权限。')
 }
 if(!Number.isInteger(data?.revision)||!['allow','deny'].includes(data?.default)||!Array.isArray(data?.domains))throw Error('关系权限记录不一致，未替换当前显示。')
 return data
}
export function C3RelationPolicy({path,token,initialBodyId,onChanged}:{path:string;token:string;initialBodyId?:string;onChanged?:()=>void}){
 const [open,setOpen]=useState(false),[policy,setPolicy]=useState<Policy>(),[region,setRegion]=useState('')
 const [write,setWrite]=useState<Permission>('allow'),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[reload,setReload]=useState(0)
 const epoch=useRef(0),locked=useRef(false),changedRegion=useRef(false)
 function pick(p:Policy,key:string){setRegion(key);setWrite(p.domains.find(d=>key&&d.id===key)?.write??p.default)}
 useEffect(()=>{
  if(!open)return
  const controller=new AbortController(),generation=++epoch.current
  void fetch(endpoint+'?'+new URLSearchParams({path}),{cache:'no-store',signal:controller.signal,headers:{'X-Session':token}}).then(response).then(p=>{
   if(generation!==epoch.current||controller.signal.aborted)return
   setPolicy(p);setError('')
   const preferred=changedRegion.current?region:initialBodyId??region
   pick(p,p.domains.some(d=>d.id===preferred)?preferred:'')
  }).catch(e=>{if(!controller.signal.aborted)setError(e instanceof Error?e.message:'无法读取权限。')})
  return()=>{controller.abort();epoch.current++}
 },[open,path,token,initialBodyId,reload])
 async function save(){
  if(locked.current||!policy)return
  const generation=epoch.current
  locked.current=true;setBusy(true);setError('');setNotice('')
  try{
   const next=await response(await fetch(endpoint,{method:'PUT',headers:{'Content-Type':'application/json','X-Session':token},body:JSON.stringify({path,galaxyId:region||null,write,expectedRevision:policy.revision})}))
   if(generation!==epoch.current)return
   setPolicy(next);pick(next,region);setNotice('关系权限已保存。旧预览如已受影响，须重新校验。');onChanged?.()
  }catch(e){
   if(generation!==epoch.current)return
   setError(e instanceof Error?e.message:'保存失败，请重新加载权限。')
   if(e instanceof GuideError&&e.status===409)setPolicy(undefined)
  }finally{locked.current=false;setBusy(false)}
 }
 return <details className="cg-c3-relation-policy" data-testid="v2r-c3-structure-policy" open={open} onToggle={e=>setOpen(e.currentTarget.open)}>
  <summary>关系与结构权限</summary>
  {open&&<><p>这是关系变更权限，不会放行笔记读取或外发。未单独设置的星系继承全宇宙默认；跨星系关系按涉及的端点和原始依据中最严格的权限执行。</p>
   {policy&&<fieldset disabled={busy}><legend>变更审批所用权限</legend>
    <label>结构权限范围<select value={region} onChange={e=>{changedRegion.current=true;pick(policy,e.target.value);setNotice('');setError('')}}>
     <option value="">全宇宙默认</option>{policy.domains.map(d=><option key={d.id} value={d.id}>{d.name}{d.overridden?'（独立设置）':''}</option>)}
    </select></label>
    <label>关系变更审批权限<select value={write} onChange={e=>setWrite(e.target.value as Permission)}><option value="allow">允许提交经单独确认的关系</option><option value="deny">不允许关系变更</option></select></label>
    <button type="button" onClick={()=>void save()}>保存关系权限</button>
   </fieldset>}
   {!policy&&!error&&<p role="status">正在读取真实权限…</p>}
   {error&&<p role="alert">{error} <button type="button" disabled={busy} onClick={()=>setReload(n=>n+1)}>重新读取权限</button></p>}
   {notice&&<p role="status">{notice}</p>}
  </>}
 </details>
}
