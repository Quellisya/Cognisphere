import {useEffect,useMemo,useRef,useState} from 'react'
import {readLibraryNote,searchLibrary,type LibraryHit,type LibraryDetail} from './V2RLibraryClient'
import {parseReaderMarkdown} from './V2RNoteReader'
import {noteReferences,type NoteReference} from './StableNoteLink'
import {readC3Relations,type C3Relation} from './C3ApprovalClient'
import {readD2Suggestions,type D2Suggestion} from './D2MaintenanceClient'
import './d2-maintenance.css'

export type D3NoteTarget={noteId:string;expectedVersion?:string;plotId?:string}
export type D3NoteRelationsProps={path:string;token:string;workspaceIdentity:string;workspaceId?:string;target:D3NoteTarget;visible?:boolean;refreshRevision?:number
 onOpenReference?:(noteId:string)=>void;onOpenSuggestion?:(suggestionId:string)=>void;onOpenRelation?:(relationId:string)=>void}
type Data={detail:LibraryDetail;references:NoteReference[];relations?:C3Relation[];suggestions?:D2Suggestion[];suggestionCursor?:string|null;
 catalog:LibraryHit[];offset:number;omitted:number;errors:string[]}
const statusName:Record<D2Suggestion['status'],string>={pending:'未确认候选',snoozed:'已暂缓',ignored:'已忽略',expired:'依据已失效',reviewed:'已通过独立审批'}
const relationStatus=(r:C3Relation)=>r.status==='confirmed'?'已确认正式关系':r.status==='pending'?'正式记录 · 待证，不参与已证实推理':'历史正式记录 · 未登记独立依据'
const err=(e:unknown)=>e instanceof Error?e.message:'未取得实际记录'
export function noteProse(markdown:string){
 const prose=parseReaderMarkdown(markdown).flatMap(block=>block.kind==='paragraph'||block.kind==='heading'||block.kind==='quote'?[block.body]:
  block.kind==='list'?block.items:block.kind==='table'?block.rows.flat():[])
 // The same renderer excludes fenced code, math blocks and inline code.
 return prose.map(text=>text.replace(/\x60[^\x60\r\n]+\x60/g,' ')).join('\n')
}
export function literalMentions(prose:string,rows:LibraryHit[],sourceId:string){
 // Link labels are their own authored-reference layer, not counted as plain
 // mentions. Match exact visible title text, never infer meaning or edges.
 const plain=prose.replace(/!?\[[^\]\r\n]+\]\([^)\r\n]+\)/g,' ')
 const groups=new Map<string,{title:string;count:number;ids:string[]}>()
 for(const row of rows){if(row.noteId===sourceId||!row.agentReadable)continue
  const title=row.title?.trim();if(!title||Array.from(title).length<2||title==='无标题笔记')continue
  let at=0,count=0
  for(;;){const found=plain.indexOf(title,at);if(found<0)break;count++;at=found+title.length}
  if(!count)continue
  const existing=groups.get(title)
  if(existing){if(!existing.ids.includes(row.noteId))existing.ids.push(row.noteId)}else groups.set(title,{title,count,ids:[row.noteId]})
 }
 return Array.from(groups.values()).sort((a,b)=>a.title.localeCompare(b.title,'zh-CN'))
}
export function D3NoteRelationsPanel(props:D3NoteRelationsProps){
 return <D3Instance key={JSON.stringify([props.workspaceIdentity,props.target.noteId,props.target.expectedVersion??'',props.target.plotId??''])} {...props}/>
}
function D3Instance({path,token,workspaceId,target,visible=true,refreshRevision=0,onOpenReference,onOpenSuggestion,onOpenRelation}:D3NoteRelationsProps){
 const [data,setData]=useState<Data>(),[initialLoading,setInitialLoading]=useState(true),[more,setMore]=useState(false),[error,setError]=useState(''),[refresh,bump]=useState(0)
 const extra=useRef<AbortController|null>(null)
 const prose=useMemo(()=>data?noteProse(data.detail.note.body):'',[data?.detail.note.body])
 const allowed=useMemo(()=>new Map((data?.catalog??[]).filter(row=>row.agentReadable).map(row=>[row.noteId,row])),[data?.catalog])
 const mentions=useMemo(()=>literalMentions(prose,data?.catalog??[],target.noteId),[prose,data?.catalog,target.noteId])
 const chosenId=data?.detail.references.find(x=>x.primary)?.knowledgeId??target.noteId
 useEffect(()=>{
  if(!visible)return
  const c=new AbortController();extra.current?.abort();setData(undefined);setError('');setInitialLoading(true)
  async function load(){
   try{
    const detail=await readLibraryNote(path,target.noteId,c.signal,target.plotId)
    if(detail.resolvedId!==target.noteId||target.expectedVersion&&detail.note.expected_version!==target.expectedVersion)throw Error('原文身份或版本已变化；请返回阅读最新原文后重新打开。')
    if(!detail.agentReadable){if(!c.signal.aborted)setData({detail,references:[],catalog:[],offset:0,omitted:0,errors:[]});return}
    const endpoint=detail.references.find(x=>x.primary)?.knowledgeId??target.noteId
    const [catalog,formal,candidates]=await Promise.allSettled([
      searchLibrary(path,'',undefined,c.signal,token,'all',0),readC3Relations({path,token,signal:c.signal}),
      readD2Suggestions({path,token,signal:c.signal},{endpointId:endpoint,limit:24})
    ])
    if(c.signal.aborted)return
    const errors=[...(catalog.status==='rejected'?['名称目录读取失败：'+err(catalog.reason)]:[]),
     ...(formal.status==='rejected'?['正式关系读取失败：'+err(formal.reason)]:[]),...(candidates.status==='rejected'?['候选读取失败：'+err(candidates.reason)]:[])]
    const items=catalog.status==='fulfilled'?catalog.value.results:[]
    setData({detail,references:noteReferences(noteProse(detail.note.body),workspaceId),catalog:items,offset:items.length,
      omitted:catalog.status==='fulfilled'?catalog.value.omitted:0,relations:formal.status==='fulfilled'?formal.value.filter(rel=>rel.node===target.noteId||rel.target===target.noteId):undefined,
      suggestions:candidates.status==='fulfilled'?candidates.value.items.filter(item=>item.status==='expired'&&!item.endpoints.length||item.endpoints.some(p=>p.noteId===target.noteId||p.knowledgeId===endpoint)):undefined,
      suggestionCursor:candidates.status==='fulfilled'?candidates.value.nextCursor:undefined,errors})
   }catch(e){if(!c.signal.aborted)setError(err(e))}
   finally{if(!c.signal.aborted)setInitialLoading(false)}
  }
  void load()
  return()=>{c.abort();extra.current?.abort()}
 },[path,token,target.noteId,target.expectedVersion,target.plotId,workspaceId,visible,refreshRevision,refresh])
 async function nextPage(kind:'catalog'|'candidates'){
  if(!data||more||!visible)return
  const c=new AbortController();extra.current?.abort();extra.current=c;setMore(true)
  try{
   if(kind==='catalog'){
    const page=await searchLibrary(path,'',undefined,c.signal,token,'all',data.offset)
    if(!c.signal.aborted)setData(old=>old&&({...old,catalog:[...new Map([...old.catalog,...page.results].map(x=>[x.noteId,x])).values()],offset:old.offset+page.results.length,omitted:page.omitted}))
   }else{
    const page=await readD2Suggestions({path,token,signal:c.signal},{endpointId:chosenId,cursor:data.suggestionCursor??undefined,limit:24})
    if(!c.signal.aborted)setData(old=>old&&({...old,suggestions:[...new Map([...(old.suggestions??[]),...page.items.filter(x=>x.status==='expired'&&!x.endpoints.length||x.endpoints.some(p=>p.noteId===target.noteId||p.knowledgeId===chosenId))].map(x=>[x.id,x])).values()],suggestionCursor:page.nextCursor}))
   }
  }catch(e){if(!c.signal.aborted)setError(err(e))}
  finally{if(!c.signal.aborted)setMore(false)}
 }
 const allowedRelations=(data?.relations??[]).filter(rel=>allowed.has(rel.node===target.noteId?rel.target:rel.node))
 const omittedRelations=(data?.relations?.length??0)>allowedRelations.length
 return <section className="d2-maintenance" data-testid="v2r-d3-note-relations" data-note-id={target.noteId} aria-label="原文关系辨析">
  <header className="d2-hero"><small>COGNITION CORE · RELATIONS</small><h2>原文关系辨析</h2>
   <p>普通提及、原文明示引用、巡检候选、已审批关系彼此独立；打开或阅读这些记录不会创建航道，也不会外发资料。</p><button type="button" disabled={initialLoading||more} onClick={()=>bump(n=>n+1)}>重新核对当前原文</button></header>
  {initialLoading&&<p role="status">正在核对当前原文与有权访问的关系…</p>}
  {error&&<p role="alert" className="d2-error">{error}<button type="button" onClick={()=>bump(n=>n+1)}>重新读取</button></p>}
  {data&&!data.detail.agentReadable&&<p role="alert">当前原文未授权关系分析，未读取其他端点、候选或目录。仍可按原本个人阅读规则查看笔记。</p>}
  {data&&data.detail.agentReadable&&<>
   <p className="d2-muted">当前原文 ID · {data.detail.resolvedId} · 版本 {data.detail.note.expected_version.slice(0,12)}</p>
   {data.errors.map((message,i)=><p role="alert" key={i}>{message}</p>)}
   <section className="d2-section" data-d3-layer="mentions"><h3>1 · 普通文字提及</h3><p className="d2-muted">仅与当前已读取、允许分析的目录标题作原文字面匹配。不是链接，不提供关系确认。</p>
    {mentions.length?<ul className="d2-list">{mentions.map(item=><li key={item.title} data-d3-mention={item.title}><strong>{item.title}</strong><small>普通提及 {item.count} 次{item.ids.length>1?' · 同名 '+item.ids.length+' 项，暂不判定归属':''}</small></li>)}</ul>:<p>当前目录页未找到可确认的普通文字提及。</p>}
    <small>已查看目录 {data.offset} 项，未读取 {data.omitted} 项；普通文字匹配不保证穷尽或理解语义。</small>
    {!!data.omitted&&<button type="button" disabled={more} onClick={()=>void nextPage('catalog')}>继续检查下一页名称</button>}
   </section>
   <section className="d2-section" data-d3-layer="references"><h3>2 · 原文明示的稳定引用</h3><p className="d2-muted">链接作者明确写入原文，只指向原笔记；引用本身不提供独立验证，也不创建航道。</p>
    {data.references.length?<ul className="d2-list">{data.references.map(ref=><li key={ref.noteId} data-d3-reference={ref.noteId}>
      <strong>{ref.title}</strong>{allowed.has(ref.noteId)&&onOpenReference?<button type="button" onClick={()=>onOpenReference(ref.noteId)}>打开同一原文</button>:<small>当前目录尚未确认目标可读，不能从此处跳转。</small>}</li>)}</ul>:<p>此原文没有明示的同工作区稳定引用。</p>}
   </section>
   <section className="d2-section" data-d3-layer="candidates"><h3>3 · 建议与候选</h3><p className="d2-muted">使用同一个巡检建议身份；未经正式审批不得连边。</p>
    {data.suggestions?.length?<ul className="d2-list">{data.suggestions.map(item=><li key={item.id} data-suggestion-id={item.id} data-suggestion-revision={item.revision}>
     <strong>{item.claim}</strong><small>{statusName[item.status]} · 版本 {item.revision}</small>{onOpenSuggestion&&<button type="button" onClick={()=>onOpenSuggestion(item.id)}>查看同一建议</button>}</li>)}</ul>:data.suggestions?<p>当前未返回关联的建议。</p>:<p>候选记录尚不可用。</p>}
    {data.suggestionCursor&&<button type="button" disabled={more} onClick={()=>void nextPage('candidates')}>继续读取候选</button>}
   </section>
   <section className="d2-section" data-d3-layer="formal"><h3>4 · 正式关系与当前依据</h3><p className="d2-muted">待证仍保留原关系 ID，但不能作为已证实航道或推理依据。</p>
    {allowedRelations.length?<ul className="d2-list">{allowedRelations.map(rel=>{
      const other=rel.node===target.noteId?rel.target:rel.node,otherName=allowed.get(other)?.title??''
      return <li key={rel.id} data-d3-relation-id={rel.id} data-d3-relation-status={rel.status}><strong>{rel.node===target.noteId?'当前原文 → '+otherName:otherName+' → 当前原文'}</strong><small>{rel.kind} · {relationStatus(rel)}</small>
       {onOpenRelation&&<button type="button" onClick={()=>onOpenRelation(rel.id)}>审阅关系与原始依据</button>}</li>
    })}</ul>:data.relations?<p>当前未显示可核验权限的正式关系。</p>:<p>正式关系记录尚不可用。</p>}
    {omittedRelations&&<small>其他端点尚未核对可见权限，未显示其名称或关系。必要时检查下一页目录。</small>}
   </section>
  </>}
 </section>
}