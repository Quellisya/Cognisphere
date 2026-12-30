import {useEffect,useRef,useState} from 'react'
import type {C6Conversation} from './C6MemoryClient'
export type C6DraftState={conversationId:string;recording:'allow'|'exclude';conversationVersion:number;revision:number;prompt:string;editId:string|null}
export type C6DraftTicket={key:string;context:DraftContext;editId:string|null;prompt:string;generation:number}
type DraftContext={key:string;conversation?:C6Conversation;prompt:string;editId:string|null;revision?:number;savedPrompt:string;savedEditId:string|null;generation:number;dirty:boolean;loaded:boolean;writing:boolean;conflict:boolean;status:string}
const make=(key:string,conversation?:C6Conversation):DraftContext=>({key,conversation,prompt:'',editId:null,savedPrompt:'',savedEditId:null,generation:0,dirty:false,loaded:!conversation||conversation.recording!=='allow',writing:false,conflict:false,status:conversation?.recording==='allow'?'正在读取本会话草稿…':'临时内存草稿 · 不写入磁盘'})
const identity=(conversation?:C6Conversation)=>conversation?conversation.id+':'+conversation.recording+':'+String(conversation.version??'unknown'):'temporary'
const unique=()=>crypto.randomUUID()
class DraftError extends Error{constructor(message:string,readonly status:number){super(message)}}
async function request<T>(path:string,token:string,endpoint:string,method='GET',payload?:object,signal?:AbortSignal):Promise<T>{
 const url='/api/v2/journal'+endpoint+(method==='GET'?'?'+new URLSearchParams({path}):'')
 const response=await fetch(url,{method,signal,cache:'no-store',headers:{'Content-Type':'application/json','X-Session':token},...(payload?{body:JSON.stringify({path,...payload})}:{})})
 const data=await response.json().catch(()=>null)
 if(!response.ok||!data||typeof data!=='object')throw new DraftError(typeof data?.detail==='string'?data.detail:typeof data?.detail?.message==='string'?data.detail.message:'未取得实际草稿回执。',response.status)
 return data
}
const endpoint=(id:string)=>'/conversations/'+encodeURIComponent(id)+'/draft'
function checked(row:C6DraftState,ctx:DraftContext){
 if(row?.conversationId!==ctx.conversation?.id||row.recording!=='allow'||row.conversationVersion!==ctx.conversation?.version||!Number.isInteger(row.revision)||typeof row.prompt!=='string'||row.editId!==null&&typeof row.editId!=='string')throw Error('草稿回执与本会话记录范围不一致。')
 return row
}
/** Each recorded conversation owns a separate CAS draft. Temporary and
 * explicitly excluded prompts are never transmitted to a draft endpoint.
 * Edit identities and generation checks guard a late write/send (ABA). */
export function useC6Draft(path:string|undefined,token:string,enabled:boolean){
 const contexts=useRef(new Map<string,DraftContext>()),current=useRef<DraftContext>(make('temporary')),timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined),mounted=useRef(true),fence=useRef<'pending'|'ready'|'failed'>('pending'),[snapshot,publish]=useState({prompt:'',status:current.current.status,loaded:true,revision:0}),[legacyAvailable,setLegacyAvailable]=useState(false),[activationError,setActivationError]=useState('')
 const pathRef=useRef(path);pathRef.current=path
 function present(ctx=current.current){if(mounted.current&&ctx===current.current)publish(s=>({prompt:ctx.prompt,status:ctx.status,loaded:ctx.loaded,revision:s.revision+1}))}
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;clearTimeout(timer.current)}},[])
 function stopTimer(){clearTimeout(timer.current);timer.current=undefined}
 function schedule(ctx=current.current){
  if(ctx!==current.current||ctx.conversation?.recording!=='allow'||!ctx.loaded||fence.current!=='ready'||ctx.conflict||!ctx.dirty||ctx.writing)return
  stopTimer();timer.current=setTimeout(()=>void flushContext(ctx),240)
 }
 function activate(){
  if(!enabled||!path)return
  const at=path;fence.current='pending';setActivationError('')
  void request<{active:boolean;legacyAvailable:boolean}>(path,token,'/drafts/activate','POST',{}).then(v=>{
   if(!mounted.current||pathRef.current!==at)return
   if(v.active!==true)throw Error('未能确认私密草稿边界。')
   fence.current='ready';setLegacyAvailable(v.legacyAvailable===true);if(current.current.conversation?.recording==='allow')void load(current.current)
  }).catch(e=>{if(!mounted.current||pathRef.current!==at)return;fence.current='failed';setActivationError(e instanceof Error?e.message:'未能确认草稿保存边界。');const c=current.current;c.loaded=true;c.status='持久草稿保护尚未就绪；当前输入仅保留在内存。';present(c)})
 }
 useEffect(()=>{activate();return()=>{stopTimer()}},[path,token,enabled])
 async function load(ctx:DraftContext){
  if(!path||ctx.conversation?.recording!=='allow'||!Number.isInteger(ctx.conversation.version)||fence.current!=='ready')return
  if(ctx.writing)return
  ctx.loaded=false;ctx.status='正在读取本会话草稿…';present(ctx)
  const at=path
  try{const state=checked(await request<C6DraftState>(at,token,endpoint(ctx.conversation.id)),ctx);if(!mounted.current||pathRef.current!==at)return
   const localDirty=ctx.dirty
   if(localDirty&&ctx.revision!==undefined&&ctx.revision!==state.revision&&(ctx.savedEditId!==state.editId||ctx.savedPrompt!==state.prompt)){ctx.conflict=true;ctx.status='此会话草稿在另一处已变更，当前输入保留；可明确重试保存。'}
   else if(!localDirty){ctx.prompt=state.prompt;ctx.editId=state.editId;ctx.conflict=false;ctx.status='草稿已恢复'}
   else ctx.status='本会话草稿待保存'
   ctx.revision=state.revision;ctx.savedPrompt=state.prompt;ctx.savedEditId=state.editId;ctx.loaded=true;present(ctx);schedule(ctx)
  }catch(e){if(!mounted.current||pathRef.current!==at)return;ctx.loaded=true;ctx.status='本会话草稿读取失败；当前输入仅在内存。';present(ctx)}
 }
 function select(conversation?:C6Conversation){
  const old=current.current,key=identity(conversation)
  if(old.key===key)return
  // Leaving a normal recorded conversation may flush its own exact old
  // draft, never the prompt from the next context. Same-ID exclusion does not
  // flush and the server immediately fences/revokes any earlier write.
  if(old.conversation?.recording==='allow'&&old.conversation.id!==conversation?.id&&old.dirty&&!old.writing&&old.revision!==undefined)void flushContext(old)
  stopTimer()
  if(!contexts.current.has(old.key))contexts.current.set(old.key,old)
  let next=contexts.current.get(key)
  if(!next){next=make(key,conversation);contexts.current.set(key,next)}
  // If the user just excluded this same conversation, retain their currently
  // typed text only in the ephemeral context. Never copy into another allowed
  // conversation or auto-migrate a prior temporary/excluded draft.
  if(old.conversation?.id===conversation?.id&&conversation?.recording==='exclude'&&old.conversation?.recording==='allow'){
   next.prompt=old.prompt;next.editId=null;next.generation=old.generation+1;next.dirty=false;next.status='排除会话 · 草稿仅在内存'
   contexts.current.delete(old.key)
  }
  if(conversation?.recording==='allow'&&old.conversation?.id===conversation.id&&old.conversation?.recording==='exclude')contexts.current.delete(old.key)
  next.conversation=conversation;current.current=next
  if(conversation?.recording==='allow'){
   if(!Number.isInteger(conversation.version)||fence.current==='failed'){next.loaded=true;next.status='无法确认记录版本；草稿仅在内存。'}
   else if(fence.current==='ready')void load(next)
  }else{next.loaded=true;next.status=conversation?.recording==='exclude'?'排除会话 · 草稿仅在内存':'临时内存草稿 · 不写入磁盘'}
  present(next)
 }
 function edit(value:string){
  const ctx=current.current;ctx.prompt=value;ctx.generation++;ctx.editId=ctx.conversation?.recording==='allow'?unique():null;ctx.dirty=ctx.conversation?.recording==='allow'
  ctx.status=ctx.conversation?.recording==='allow'?'本会话草稿待保存':ctx.conversation?.recording==='exclude'?'排除会话 · 草稿仅在内存':'临时内存草稿 · 不写入磁盘'
  present(ctx);schedule(ctx)
 }
 async function flushContext(ctx=current.current,force=false){
  if(!enabled||!path||ctx!==current.current||ctx.conversation?.recording!=='allow'||!ctx.loaded||!Number.isInteger(ctx.conversation.version)||fence.current!=='ready'||ctx.writing||!ctx.dirty||ctx.conflict&&!force||!ctx.editId)return
  stopTimer();ctx.writing=true;ctx.status='正在保存本会话草稿…';present(ctx)
  const at=path,submission={generation:ctx.generation,prompt:ctx.prompt,editId:ctx.editId},conv=ctx.conversation
  try{
   if(ctx.revision===undefined||force){const state=checked(await request<C6DraftState>(at,token,endpoint(conv.id)),ctx)
    if(!mounted.current||ctx!==current.current||pathRef.current!==at||submission.generation!==ctx.generation)return
    if(!force&&state.editId!==ctx.savedEditId&&state.prompt!==ctx.savedPrompt){ctx.conflict=true;ctx.status='本会话已有其他草稿；当前输入保留，请明确重试保存。';return}
    ctx.revision=state.revision;ctx.savedPrompt=state.prompt;ctx.savedEditId=state.editId
   }
   if(ctx!==current.current||submission.generation!==ctx.generation)return
   const value=checked(await request<C6DraftState>(at,token,endpoint(conv.id),'PUT',{conversationVersion:conv.version,expectedRevision:ctx.revision,prompt:submission.prompt,editId:submission.editId}),ctx)
   if(!mounted.current||pathRef.current!==at||ctx!==current.current&&contexts.current.get(ctx.key)!==ctx)return
   if(ctx.revision!==undefined&&value.revision<ctx.revision)return
   ctx.revision=value.revision;ctx.savedPrompt=value.prompt;ctx.savedEditId=value.editId
   if(ctx.generation===submission.generation){ctx.dirty=false;ctx.conflict=false;ctx.status='草稿已保存'}
  }catch(e){if(!mounted.current||ctx!==current.current||pathRef.current!==at)return
   if(submission.generation!==ctx.generation){return}
   ctx.conflict=e instanceof DraftError&&e.status===409;ctx.status=ctx.conflict?'草稿版本冲突；当前输入保留，请明确重试保存。':'草稿保存失败；当前输入仍在内存。'
  }finally{ctx.writing=false;if(ctx===current.current){present(ctx);if(submission.generation!==ctx.generation)schedule(ctx)}}
 }
 function capture():C6DraftTicket{const ctx=current.current;return {key:ctx.key,context:ctx,editId:ctx.editId,prompt:ctx.prompt,generation:ctx.generation}}
 function complete(ticket:C6DraftTicket,response?:C6DraftState){
  const ctx=ticket.context
  if(ctx!==current.current||ctx.key!==ticket.key)return
  stopTimer()
  if(response&&ctx.conversation?.recording==='allow'){
   try{const row=checked(response,ctx);if(ctx.revision===undefined||row.revision>=ctx.revision){ctx.revision=row.revision;ctx.savedPrompt=row.prompt;ctx.savedEditId=row.editId}}catch{}
  }
  if(ctx.generation!==ticket.generation||ctx.editId!==ticket.editId||ctx.prompt!==ticket.prompt){schedule(ctx);return}
  // The server has cleared this exact submitted edit, or kept a different
  // newer edit. For local-only successful actions, persist an empty new edit
  // only with the current CAS. Never restore a sent edit ID on a late retry.
  ctx.generation++;ctx.conflict=false
  if(response&&ctx.conversation?.recording==='allow'){
   ctx.prompt=ctx.savedPrompt;ctx.editId=ctx.savedEditId;ctx.dirty=false;ctx.status='本次已发送草稿已处理，未覆盖其他编辑'
  }else{
   ctx.prompt='';ctx.editId=ctx.conversation?.recording==='allow'?unique():null;ctx.dirty=!!ctx.editId
   ctx.status=ctx.conversation?.recording==='allow'?'本次草稿已清空':ctx.conversation?.recording==='exclude'?'排除会话 · 草稿仅在内存':'临时内存草稿 · 不写入磁盘'
  }
  present(ctx);schedule(ctx)
 }
 async function prepare(ticket:C6DraftTicket){
  const ctx=ticket.context
  if(ctx!==current.current||ctx.generation!==ticket.generation)return false
  if(ctx.conversation?.recording!=='allow'||fence.current!=='ready')return true
  stopTimer()
  // Let an existing write complete, then persist the exact clicked edit before
  // sending. A context change cancels the preparation, not the new draft.
  const deadline=Date.now()+5000
  while(ctx.writing&&ctx===current.current&&ctx.generation===ticket.generation&&Date.now()<deadline)await new Promise(r=>setTimeout(r,20))
  if(ctx.writing)return false
  if(ctx!==current.current||ctx.generation!==ticket.generation)return false
  if(ctx.dirty&&!ctx.conflict)await flushContext(ctx)
  return ctx===current.current&&ctx.generation===ticket.generation
 }
 async function restoreLegacy(){
  const ctx=current.current
  if(!path||!legacyAvailable||ctx.conversation?.recording==='exclude'||ctx.prompt)return
  try{const value=await request<{prompt:string;revision:number;available:boolean}>(path,token,'/drafts/legacy')
   if(ctx!==current.current||ctx.prompt)return
   if(value.available&&typeof value.prompt==='string'){edit(value.prompt);setLegacyAvailable(false)}else setLegacyAvailable(false)
  }catch(e){ctx.status='旧版独立草稿读取失败；未改写本会话。';present(ctx)}
 }
 return {prompt:snapshot.prompt,status:snapshot.status,loaded:snapshot.loaded,edit,select,capture,complete,prepare,flush:()=>flushContext(),retry:()=>{if(fence.current==='failed')activate();else void flushContext(current.current,true)},activationError,hasLegacy:legacyAvailable&&current.current.conversation?.recording!=='exclude',restoreLegacy}
}
