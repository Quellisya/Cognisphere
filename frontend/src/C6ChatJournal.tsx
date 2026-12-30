import {useEffect,useRef,useState} from 'react'
import {createC6Conversation,readC6Conversations,readC6Detail,updateC6Conversation,type C6Access,type C6Conversation,type C6Turn,type C6Memory} from './C6MemoryClient'
import './c6-chat-journal.css'

type RecallItem={id:string;kind:string;text:string;conversationId?:string;turnId?:string;sourceCleared?:boolean;sourceStatus?:string;[key:string]:unknown}
type Recall={memories?:C6Memory[];items?:RecallItem[];history?:RecallItem[];matches?:RecallItem[];turns?:C6Turn[];confirmedGoals?:RecallItem[];pendingSuggestions?:RecallItem[];message?:string;[key:string]:unknown}
type Preview={previewToken:string;items:RecallItem[];purpose:string;model:string;service:string}
type Props={path?:string;token:string;enabled:boolean;workspaceIdentity?:string;prompt:string;blocked:boolean;serviceStamp:string;revision?:number;request?:{id:string;serial:number};onHistory:(turns:C6Turn[])=>void;onConversationChanged?:(conversation?:C6Conversation)=>void}
async function req<T>(a:C6Access,endpoint:string,body:object):Promise<T>{
 const res=await fetch('/api/v2/journal'+endpoint,{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json','X-Session':a.token},body:JSON.stringify({path:a.path,...body})})
 const value=await res.json().catch(()=>null);if(!res.ok||!value||typeof value!=='object')throw Error(typeof value?.detail==='string'?value.detail:typeof value?.detail?.message==='string'?value.detail.message:'本地记忆操作未完成。')
 return value
}
const err=(e:unknown)=>e instanceof Error?e.message:'本地记忆操作未完成。'
const itemText=(x:RecallItem)=>x.text
/** Scoped journal controls do not restore prior task authorization or silently
 * insert history into a model request. The grant exists for one exact draft. */
export function useC6ChatJournal({path,token,enabled,workspaceIdentity,prompt,blocked,serviceStamp,revision=0,request,onHistory,onConversationChanged}:Props){
 const access=path?{path,token}:undefined
 const [open,setOpen]=useState(false),[conversations,setConversations]=useState<C6Conversation[]>([]),[conversation,setConversation]=useState<C6Conversation>(),[title,setTitle]=useState('')
 const [query,setQuery]=useState(''),[recall,setRecall]=useState<Recall>(),[selected,setSelected]=useState<string[]>([]),[selectedTurns,setSelectedTurns]=useState<string[]>([])
 const [preview,setPreview]=useState<Preview>(),[grant,setGrant]=useState<{token:string;purpose:string;stamp:string}>(),[busy,setBusy]=useState(false),[notice,setNotice]=useState(''),[error,setError]=useState('')
 const [reload,bump]=useState(0)
 const current=useRef({path,conversationId:conversation?.id,prompt,serviceStamp,blocked});current.current={path,conversationId:conversation?.id,prompt,serviceStamp,blocked}
 const historyCallback=useRef(onHistory);historyCallback.current=onHistory
 const changedCallback=useRef(onConversationChanged);changedCallback.current=onConversationChanged
 const sequence=useRef(0),requested=useRef(0),restored=useRef(false)
 const selectionKey='c6-recorded-conversation:v1:'+JSON.stringify(workspaceIdentity??path??'')
 function setSelectedConversation(value?:C6Conversation){
  // The sole browser-persisted value is the opaque allowed conversation ID,
  // never a prompt, reply, model history or prior authorization.
  try{if(value?.recording==='allow')localStorage.setItem(selectionKey,value.id);else localStorage.removeItem(selectionKey)}catch{}
  changedCallback.current?.(value)
  setConversation(value)
 }
 const resetGrant=()=>{setPreview(undefined);setGrant(undefined)}
 const resetContext=()=>{resetGrant();setRecall(undefined);setSelected([]);setSelectedTurns([])}
 useEffect(()=>{resetGrant()},[prompt,serviceStamp,conversation?.id,blocked])
 // Any actual workspace refresh may include a journal cleanup. Never keep a
 // stale local search result or an old one-use preview visible after a return.
 useEffect(()=>{resetContext()},[revision])
 useEffect(()=>{if(!enabled||!access||!open)return;const c=new AbortController();readC6Conversations({...access,signal:c.signal}).then(rows=>{if(!c.signal.aborted)setConversations(rows)}).catch(e=>{if(!c.signal.aborted)setError(err(e))});return()=>c.abort()},[enabled,path,token,open,reload,revision])
 useEffect(()=>{if(!enabled||!access||!conversation||!revision)return;const c=new AbortController(),id=conversation.id
  readC6Conversations({...access,signal:c.signal}).then(async rows=>{
   const entry=rows.find(row=>row.id===id);if(!entry)throw Error('该会话已清理或不存在。')
   const d=entry.recording==='allow'?await readC6Detail({...access,signal:c.signal},id):{conversation:entry,turns:[]}
   if(!c.signal.aborted&&current.current.conversationId===id){if(d.conversation.recording!==conversation.recording||d.conversation.version!==conversation.version)setSelectedConversation(d.conversation);else setConversation(d.conversation);historyCallback.current(d.conversation.recording==='allow'?d.turns:[]);resetContext()}
  }).catch(e=>{if(!c.signal.aborted&&current.current.conversationId===id){setSelectedConversation(undefined);historyCallback.current([]);resetContext();setError(err(e))}})
  return()=>c.abort()
 },[revision,enabled,path,token])
 async function run(fn:()=>Promise<void>){if(busy)return;setBusy(true);setError('');setNotice('');try{await fn()}catch(e){setError(err(e))}finally{setBusy(false)}}
 async function choose(id:string,allowOnly=false){
  if(!access)return
  if(!id){sequence.current++;setSelectedConversation(undefined);historyCallback.current([]);resetContext();setNotice('当前为临时未记录对话；未恢复任何旧资料授权。');return}
  const op=++sequence.current
  const entry=(await readC6Conversations(access)).find(row=>row.id===id);if(!entry||allowOnly&&entry.recording!=='allow'){if(allowOnly){setSelectedConversation(undefined);return}throw Error('当前工作区没有此会话。')}
  const d=entry.recording==='allow'?await readC6Detail(access,id):{conversation:entry,turns:[]}
  if(op!==sequence.current||current.current.path!==path)return
  setSelectedConversation(d.conversation);historyCallback.current(d.conversation.recording==='allow'?d.turns:[]);resetContext();setNotice('已打开同一工作区会话。既往记录仅本地显示，不会自动发送。')
 }
 useEffect(()=>{if(!request||requested.current===request.serial||!enabled||!access)return;requested.current=request.serial;restored.current=true;setOpen(true);void run(()=>choose(request.id))},[request?.serial,enabled,path])
 useEffect(()=>{if(restored.current||!enabled||!access||request)return;restored.current=true
  let id:string|null=null;try{id=localStorage.getItem(selectionKey)}catch{}
  if(id){setOpen(true);void run(()=>choose(id!,true))}
 },[enabled,path,selectionKey])
 async function create(recording:'allow'|'exclude'){
  if(!access)return
  await run(async()=>{const value=await createC6Conversation(access,{title:title.trim()||(recording==='allow'?'向导会话':'排除记忆的会话'),recording});if(!value.id||value.recording!==recording)throw Error('会话创建回执不一致。')
   setSelectedConversation(value);historyCallback.current([]);resetContext();setTitle('');bump(n=>n+1);setNotice(recording==='allow'?'之后成功的真实回复会记录到此会话，历史不会自动作为模型上下文。':'此会话不读写对话记忆。')})
 }
 async function exclude(){
  if(!access||!conversation)return
  await run(async()=>{const value=await updateC6Conversation(access,conversation.id,'exclude');if(value.id!==conversation.id||value.recording!=='exclude')throw Error('排除会话回执不一致。')
   setSelectedConversation(value);historyCallback.current([]);resetContext();bump(n=>n+1);setNotice('该会话已排除；回忆与外发不再读取其内容。既往记录仅在管理中保留，可另行清理。正式知识及任务没有改写。')})
 }
 async function search(){
  if(!access||!query.trim()||conversation?.recording==='exclude')return
  await run(async()=>{resetContext();const value=await req<Recall>(access,'/recall',{query:query.trim(),});setRecall(value);setNotice('实际本地回忆结果；未发送给模型，待审建议不是事实。')})
 }
 const memories=(Array.isArray(recall?.memories)?recall.memories:[]) as RecallItem[]
 const others:RecallItem[]=[...(Array.isArray(recall?.items)?recall.items:Array.isArray(recall?.history)?recall.history:Array.isArray(recall?.matches)?recall.matches:[]),...(Array.isArray(recall?.turns)?recall.turns.map(t=>({id:t.id,turnId:t.id,kind:'turn',text:[t.prompt,t.reply].filter(x=>typeof x==='string').join('\n')})):[])]
 const rows=[...memories,...others].filter((x,i,a)=>x&&typeof x.id==='string'&&typeof x.text==='string'&&a.findIndex(y=>y.id===x.id)===i)
 const canGrant=!!(access&&!blocked&&conversation?.recording!=='exclude'&&prompt.trim()&&(selected.length+selectedTurns.length)>0)
 function body(){return {purpose:prompt,memoryIds:selected,turnIds:selectedTurns,...(conversation?{conversationId:conversation.id}:{})}}
 async function makePreview(){
  if(!access||!canGrant)return
  const stamp=JSON.stringify(current.current)
  await run(async()=>{resetGrant();const v=await req<Preview>(access,'/memory-grant-preview',body());if(stamp!==JSON.stringify(current.current))return
   if(typeof v.previewToken!=='string'||v.purpose!==prompt||!Array.isArray(v.items)||!v.items.length||v.items.some(x=>typeof x.id!=='string'||typeof x.text!=='string'||!selected.includes(x.id)&&!selectedTurns.includes(x.id)))throw Error('记忆预览内容与本次选择不一致。')
   setPreview(v)})
 }
 async function confirm(){
  if(!access||!canGrant||!preview)return
  const stamp=JSON.stringify(current.current),operationStamp=serviceStamp
  await run(async()=>{const v=await req<{grantToken:string}>(access,'/memory-grant-confirm',{...body(),previewToken:preview.previewToken});if(stamp!==JSON.stringify(current.current))return;if(typeof v.grantToken!=='string'||!v.grantToken)throw Error('授权回执无效。')
   setGrant({token:v.grantToken,purpose:prompt,stamp:operationStamp});setPreview(undefined);setNotice('已明确授权本次所选记忆；仅当前消息和服务，使用后失效。')})
 }
 async function recallPrompt(value:string){
  if(!access||!enabled||conversation?.recording==='exclude')return '本次会话已排除记忆，没有读取历史或记忆。'
  const data=await req<Recall>(access,'/recall',{query:value})
  const actual=Array.isArray(data.memories)?data.memories:[]
  const history=Array.isArray(data.turns)?data.turns:[]
  const labels:Record<string,string>={goal:'已确认的学习目标',fact:'已确认事实',evidence:'保存的依据',suggestion:'待审建议（未批准）'}
  const result=actual.filter(m=>typeof m.text==='string').map(m=>(labels[m.kind]??'已保存记忆')+'：'+m.text+(m.sourceStatus==='source-cleared'?'（原始来源已清理）':''))
  for(const h of history){if(typeof h.prompt==='string'&&typeof h.reply==='string')result.push('历史交流（并非已确认事实）：'+h.prompt+' / '+h.reply)}
  return [data.message||(!result.length?'没有找到实际可回忆的记录，不能确认这段经历。':'本地回忆结果（未发送给模型）。'),...result].join('\n')
 }
 const actualGrant=!blocked&&grant?.purpose===prompt&&grant.stamp===serviceStamp?grant.token:undefined
 const panel=enabled&&<details className="cg-c6-chat-journal" open={open} onToggle={e=>setOpen(e.currentTarget.open)} data-testid="v2r-c6-conversation">
  <summary>会话与本地回忆</summary>
  {open&&<><p>临时与排除会话的草稿只在内存；新建允许记录的会话才拥有独立、可恢复的本地草稿。历史、摘要或记忆从不自动发送给模型。</p>
   <label>选择已有会话<select aria-label="选择已有会话" value={conversation?.id??''} disabled={busy} onChange={e=>void run(()=>choose(e.target.value))}><option value="">临时未记录对话</option>{conversations.map(c=><option key={c.id} value={c.id}>{c.title} · {c.recording==='exclude'?'排除':'已记录'}（{c.turnCount}轮）</option>)}{conversation&&!conversations.some(c=>c.id===conversation.id)&&<option value={conversation.id}>{conversation.title}</option>}</select></label>
   {conversation&&<p data-testid="v2r-c6-active-conversation" data-conversation-id={conversation.id} data-recording={conversation.recording}>{conversation.title} · {conversation.recording==='allow'?'记录真实成功回复':'排除记忆'}</p>}
   <label>新会话名称<input value={title} maxLength={120} onChange={e=>setTitle(e.target.value)} placeholder="可选"/></label>
   <div className="cg-c6-journal-actions"><button type="button" data-testid="v2r-c6-record-new" disabled={busy} onClick={()=>void create('allow')}>新建并允许记录</button><button type="button" disabled={busy} onClick={()=>void create('exclude')}>新建排除会话</button>{conversation?.recording==='allow'&&<button type="button" disabled={busy} onClick={()=>void exclude()}>排除此会话的记忆</button>}</div>
   {conversation?.recording==='exclude'?<p>排除会话不提供回忆或发送记忆的授权入口。</p>:<>
    <label>本地回忆查询<input value={query} maxLength={2000} onChange={e=>{setQuery(e.target.value);resetContext()}} placeholder="例如：我以前的学习目标"/></label>
    <button type="button" data-testid="v2r-c6-recall" disabled={busy||!query.trim()} onClick={()=>void search()}>仅在本机查找回忆</button>
    {recall&&<section data-testid="v2r-c6-recall-results"><h4>实际可回忆的记录</h4>{recall.message&&<p>{recall.message}</p>}{rows.length?rows.map(x=>{
      const memory=memories.some(m=>m.id===x.id)||['fact','goal','evidence','suggestion'].includes(x.kind)
      const turnId=x.turnId??x.id;const key=memory?x.id:turnId,chosen=memory?selected:selectedTurns,change=memory?setSelected:setSelectedTurns
      return <article key={x.id} className="cg-c6-recall-item"><small>{x.kind==='suggestion'?'待审建议 · 未批准':x.kind==='goal'?'学习目标':x.kind==='fact'?'已确认事实':x.kind==='evidence'?'学习依据':'历史记录'}{x.sourceCleared||x.sourceStatus==='source-cleared'||x.sourceStatus==='cleared'?' · 来源已清理':''}</small><p>{itemText(x)}</p><label><input type="checkbox" disabled={blocked||busy} checked={chosen.includes(key)} onChange={e=>{change(old=>e.target.checked?[...old,key]:old.filter(id=>id!==key));resetGrant()}}/>本次选择（仍需预览授权）</label></article>
     }):<p>没有匹配的已保存记录。没有编造不存在的记忆。</p>}</section>}
    {blocked&&<p>在资料任务、Skill 或其他独立授权期间不能叠加记忆片段。</p>}
    {!!(selected.length+selectedTurns.length)&&<button type="button" disabled={!canGrant||busy} onClick={()=>void makePreview()}>预览本次记忆外发</button>}
    {preview&&<section className="cg-confirm" data-testid="v2r-c6-memory-grant-preview"><h4>即将发送的准确记忆片段</h4><p>{preview.service} · {preview.model}</p>{preview.items.map(i=><p key={i.id}>{i.text}</p>)}<p>本次用途：{preview.purpose}</p><button type="button" disabled={busy} onClick={()=>void confirm()}>确认本次记忆授权</button><button type="button" onClick={resetGrant}>拒绝外发</button></section>}
    {actualGrant&&<p data-testid="v2r-c6-memory-grant">已授权本次明确选择的记忆。<button type="button" onClick={resetGrant}>取消本次授权</button></p>}
   </>}
   {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
  </>}
 </details>
 return {panel,conversationId:conversation?.id,conversationVersion:conversation?.version,recording:conversation?.recording,grant:actualGrant,resetGrant,recallPrompt,busy}
}
