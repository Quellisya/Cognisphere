import {useRef,useState} from 'react'

export type TagScope={path:string;token:string;workspaceId:string;profileInstanceId:string|null}
export type CelestialTag={id:string;bodyId:string;name:string;revision:number}
export type TagSnapshot={tags:CelestialTag[];expectedVersion:string}
export type TagChoice={id:string;nodeId:string;revision:number;name:string}
type Edit={op:'create'|'rename'|'delete';name?:string;tagId?:string;expectedVersion:string;requestKey:string}
export async function tagRequest(scope:TagScope,bodyId:string,edit?:Edit):Promise<TagSnapshot>{
 const r=await fetch('/api/v2/celestial-tags/'+(edit?'edit':'list'),{method:'POST',cache:'no-store',headers:{'X-Session':scope.token,'Content-Type':'application/json'},body:JSON.stringify({path:scope.path,workspaceId:scope.workspaceId,profileInstanceId:scope.profileInstanceId,bodyId,...edit})})
 if(!r.ok)throw Error(r.status===409?'标签或工作区状态已变，请重新读取。':'标签操作未完成，请确认当前天体及权限。')
 const x=await r.json()
 if(!Array.isArray(x.tags)||typeof x.expectedVersion!=='string'||x.tags.some((t:CelestialTag)=>t.bodyId!==bodyId||typeof t.name!=='string'||typeof t.id!=='string'||!Number.isInteger(t.revision)))throw Error('标签回执无法核对。')
 return x
}
export function CelestialTags({scope,bodyId}:{scope:TagScope;bodyId:string}){
 const [data,setData]=useState<TagSnapshot>(),[name,setName]=useState(''),[rename,setRename]=useState(''),[target,setTarget]=useState<string>(),[pending,setPending]=useState<string>(),[busy,setBusy]=useState(false),[message,setMessage]=useState('')
 const lock=useRef(false)
 async function run(input?:Omit<Edit,'expectedVersion'|'requestKey'>){
  if(lock.current||input&&!data)return
  lock.current=true;setBusy(true);setMessage('')
  try{const next=await tagRequest(scope,bodyId,input?{...input,expectedVersion:data!.expectedVersion,requestKey:crypto.randomUUID()}:undefined)
   setData(next);setName('');setRename('');setTarget(undefined);setPending(undefined)
   if(input)setMessage('标签已保存。')}
  catch(e){setData(undefined);setTarget(undefined);setPending(undefined);setMessage(e instanceof Error?e.message:'标签操作未完成。')}
  finally{setBusy(false);lock.current=false}
 }
 return <details><summary>天体标签</summary><p>仅为当前天体整理短标签；不会改变知识掌握或奖励。保存标签即时生效，不需要再次保存天体。</p>
 <button type="button" disabled={busy} onClick={()=>void run()}>{data?'重新读取标签':'读取当前标签'}</button>
 {data&&<><ul>{data.tags.map(t=><li key={t.id}><span>{t.name}</span>{target===t.id?<><label>新标签名称<input value={rename} maxLength={80} onKeyDown={e=>{if(e.key==='Enter')e.preventDefault()}} onChange={e=>setRename(e.target.value)}/></label><button disabled={busy||!rename.trim()} type="button" onClick={()=>void run({op:'rename',tagId:t.id,name:rename.trim()})}>保存名称</button><button type="button" onClick={()=>setTarget(undefined)}>取消改名</button></>:<button type="button" disabled={busy} onClick={()=>{setPending(undefined);setTarget(t.id);setRename(t.name)}}>改名</button>}
 {pending===t.id?<><button type="button" disabled={busy} onClick={()=>void run({op:'delete',tagId:t.id})}>确认移除标签</button><button type="button" onClick={()=>setPending(undefined)}>保留标签</button></>:<button type="button" disabled={busy} onClick={()=>{setTarget(undefined);setPending(t.id)}}>移除</button>}</li>)}</ul>
 <label>新增标签<input maxLength={80} value={name} onKeyDown={e=>{if(e.key==='Enter')e.preventDefault()}} onChange={e=>setName(e.target.value)}/></label><button type="button" disabled={busy||!name.trim()||data.tags.length>=32} onClick={()=>void run({op:'create',name:name.trim()})}>添加标签</button></>}
 {message&&<p role="status">{message}</p>}</details>
}
export function PublicTagPicker({scope,bodies,choices,change}:{scope:TagScope;bodies:{id:string;name:string}[];choices:TagChoice[];change:(x:TagChoice[])=>void}){
 const [body,setBody]=useState(''),[snapshot,setSnapshot]=useState<TagSnapshot>(),[aliases,setAliases]=useState<Record<string,string>>({}),[busy,setBusy]=useState(false),[error,setError]=useState('')
 const seq=useRef(0);const eligible=!!body&&bodies.some(b=>b.id===body)
 async function load(){if(!eligible)return;const generation=++seq.current;setBusy(true);setError('');setSnapshot(undefined)
  try{const v=await tagRequest(scope,body);if(generation===seq.current){setSnapshot(v);setAliases({})}}
  catch(e){if(generation===seq.current)setError(e instanceof Error?e.message:'标签读取失败。')}
  finally{if(generation===seq.current)setBusy(false)}
 }
 return <details><summary>公开标签（可选） · 已选 {choices.length} 项</summary><p>默认不分享标签。仅公开明确填写的别名，不公开本地标签 ID 或原名称。请先选好天体；公开权限仍由服务校验。</p>
 <label>读取标签的天体<select value={eligible?body:''} onChange={e=>{seq.current++;setBody(e.target.value);setSnapshot(undefined);setAliases({});setBusy(false);setError('')}}><option value="">选择已包含节点</option>{bodies.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}</select></label>
 <button type="button" disabled={busy||!eligible} onClick={()=>void load()}>读取该天体标签</button>
 {eligible&&snapshot&&snapshot.tags.map(t=>{const picked=choices.find(x=>x.id===t.id);return <article key={t.id}><small>本地名称（不公开）：{t.name}</small><label>公开别名 · {t.name}<input value={aliases[t.id]??''} maxLength={80} placeholder="手动填写公开别名" onChange={e=>setAliases(old=>({...old,[t.id]:e.target.value}))}/></label><button type="button" disabled={!!picked||!aliases[t.id]?.trim()||choices.length>=250} onClick={()=>change([...choices,{id:t.id,nodeId:body,revision:t.revision,name:aliases[t.id].trim()}])}>加入公开标签</button></article>})}
 {choices.map(t=><p key={t.id}>{bodies.find(b=>b.id===t.nodeId)?.name??'已移除节点'} · {t.name} <button type="button" onClick={()=>change(choices.filter(x=>x.id!==t.id))}>撤选标签</button></p>)}
 {error&&<p role="alert">{error}</p>}</details>
}
