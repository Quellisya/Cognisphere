import {useEffect,useRef,useState} from 'react'
import {readLibraryNote,searchLibrary,type LibraryDetail,type LibraryHit} from './V2RLibraryClient'
import type {Body} from './BodyEditor'
import type {C3EvidenceInput,C3Operation,C3Relation,C3RelationKind} from './C3ApprovalClient'

export type C3Compose={kind:'create';node?:string;target?:string;relationKind?:C3RelationKind;nodeTitle?:string;targetTitle?:string;reason?:string;seedEvidence?:EvidenceDraft[];edit?:{proposalId:string;version:number}}|{kind:'update'|'attach';relation:C3Relation}
type EvidenceDraft={input:C3EvidenceInput;label:string}
const itemId=()=>crypto.randomUUID()
const kinds:C3RelationKind[]=['依赖','应用','对比']
const noteLabel=(n:LibraryHit)=>`${n.title} · ${n.source||'未注明来源'}`
const relationText=(rel:C3Relation)=>`${rel.nodeTitle||rel.node} → ${rel.targetTitle||rel.target}`

export function C3ChangeComposer({path,token,bodies,initialBodyId,draft,busy,onCancel,onPreview}:{path:string;token:string;bodies:Body[];initialBodyId?:string;draft:C3Compose;busy:boolean;onCancel:()=>void;onPreview:(title:string,operations:C3Operation[])=>void}){
 const current=draft.kind==='create'?undefined:draft.relation
 const [node,setNode]=useState(current?.node??(draft.kind==='create'?draft.node??'':'')),[target,setTarget]=useState(current?.target??(draft.kind==='create'?draft.target??'':''))
 const [kind,setKind]=useState<C3RelationKind>(current?.kind??(draft.kind==='create'?draft.relationKind??'依赖':'依赖')),[query,setQuery]=useState(''),[scope,setScope]=useState(initialBodyId??'')
 const [hits,setHits]=useState<LibraryHit[]>([]),[omitted,setOmitted]=useState(0),[searching,setSearching]=useState(false)
 const [knownHits,setKnownHits]=useState<Map<string,LibraryHit>>(()=>new Map())
 const [noteId,setNoteId]=useState(''),[source,setSource]=useState<LibraryDetail>(),[reading,setReading]=useState(false)
 const [claim,setClaim]=useState(''),[conditions,setConditions]=useState(''),[method,setMethod]=useState<'original'|'derivative'>('original')
 const [stance,setStance]=useState<'support'|'contradict'>('support'),[originId,setOriginId]=useState(''),[reason,setReason]=useState(draft.kind==='create'?draft.reason??'':'')
 const [queue,setQueue]=useState<EvidenceDraft[]>(draft.kind==='create'?draft.seedEvidence??[]:[]),[error,setError]=useState(''),[announced,announce]=useState('')
 const [selected,setSelected]=useState<{offset:number;length:number;quote:string}>(), rawRef=useRef<HTMLTextAreaElement>(null)
 const searchRef=useRef<AbortController|undefined>(undefined),noteRef=useRef<AbortController|undefined>(undefined)
 const scopeOptions=bodies.map(b=>[b.id,b.name] as const)
 useEffect(()=>()=>{searchRef.current?.abort();noteRef.current?.abort()},[])
 async function find(search:string,region:string){
  searchRef.current?.abort();const ctl=new AbortController();searchRef.current=ctl;setSearching(true);setError('')
  try{const result=await searchLibrary(path,search,region||undefined,ctl.signal,token,'all');if(!ctl.signal.aborted){setHits(result.results);setKnownHits(prev=>{
   const active=new Map(result.results.map(n=>[n.noteId,n]));for(const id of [node,target,noteId]){const retained=prev.get(id);if(retained&&!active.has(id))active.set(id,retained)}return active
  });setOmitted(result.omitted);announce(`找到 ${result.results.length} 篇笔记；已选端点仍保留。`)}}
  catch(e){if(!ctl.signal.aborted)setError(e instanceof Error?e.message:'无法读取本地笔记目录。')}
  finally{if(!ctl.signal.aborted)setSearching(false)}
 }
 useEffect(()=>{void find('',initialBodyId??'')},[path,token])
 async function chooseNote(id:string){
  noteRef.current?.abort();setNoteId(id);setSource(undefined);setSelected(undefined);setReading(!!id);setError('')
  if(!id)return
  const ctl=new AbortController();noteRef.current=ctl
  try {const result=await readLibraryNote(path,id,ctl.signal);if(!ctl.signal.aborted){if(result.resolvedId!==id)throw Error('原始笔记身份已变化，请重新查找。');setSource(result)}}
  catch(e){if(!ctl.signal.aborted)setError(e instanceof Error?e.message:'无法读取这篇原始笔记。')}
  finally{if(!ctl.signal.aborted)setReading(false)}
 }
 function inspectSelection(){
  const field=rawRef.current
  if(!field||!source||field.selectionEnd<=field.selectionStart){setSelected(undefined);return undefined}
  const quote=source.note.body.slice(field.selectionStart,field.selectionEnd),offset=Array.from(source.note.body.slice(0,field.selectionStart)).length,length=Array.from(quote).length
  if(!quote.trim()||length===0){setSelected(undefined);return undefined}
  const value={offset,length,quote};setSelected(value);return value
 }
 function makeEvidence():EvidenceDraft|undefined{
  if(!source||!claim.trim()||!conditions.trim())return setError('请选择原始笔记，并写明该片段支持或反驳的具体结论和适用条件。'),undefined
  const fragment=selected??inspectSelection()
  if(!fragment||fragment.length>1000)return setError('请在原文中选中一段 1 至 1000 字的证据。'),undefined
  if(method==='derivative'&&!originId)return setError('转引不算独立依据，请选定它依赖的实际来源。'),undefined
  if(method==='original'&&source.note.metadata?.kind==='ai')return setError('AI 笔记不是独立原始依据。可标记为转引并指出原始来源。'),undefined
  if(queue.some(item=>item.input.noteId===source.resolvedId&&item.input.sourceVersion===source.note.expected_version&&item.input.offset===fragment.offset&&item.input.length===fragment.length&&item.input.claim===claim.trim()))return setError('这个结论及原文片段已在本批。'),undefined
  return {input:{noteId:source.resolvedId,sourceVersion:source.note.expected_version,offset:fragment.offset,length:fragment.length,claim:claim.trim(),conditions:conditions.trim(),method,stance,...(method==='derivative'?{originIds:[originId]}:{})},label:source.note.body.split('\n')[0].replace(/^#+\s*/,'')||source.note.source||'未注明标题'}
 }
 function add(){
  if(queue.length>=12)return setError('本批最多可添加 12 项依据。')
  const item=makeEvidence();if(!item)return
  setQueue(prev=>[...prev,item]);setClaim('');setConditions('');setSelected(undefined);setError('');announce('依据已加入本批草稿，尚未提交。');setNoteId('');setSource(undefined)
 }
 const known=new Map([...knownHits].map(([id,n])=>[id,noteLabel(n)]))
 if(current?.node&&!known.has(current.node))known.set(current.node,current.nodeTitle||current.node)
 if(current?.target&&!known.has(current.target))known.set(current.target,current.targetTitle||current.target)
 if(draft.kind==='create'&&draft.node&&!known.has(draft.node))known.set(draft.node,draft.nodeTitle||draft.node)
 if(draft.kind==='create'&&draft.target&&!known.has(draft.target))known.set(draft.target,draft.targetTitle||draft.target)
 function submit(){
  setError('')
  if(!reason.trim())return setError('请填写此次变更的原因。')
  if(draft.kind!=='attach'&&(!node||!target||node===target))return setError('请明确选择两个不同的已有知识端点。')
  const evidence=[...queue]
  if(claim.trim()||conditions.trim()||selected){const item=makeEvidence();if(!item)return;evidence.push(item)}
  if(draft.kind==='attach'&&!evidence.length)return setError('请先加入正文依据。')
  const relationId=current?.id??itemId(), operationId=itemId(), operations:C3Operation[]=[]
  const title=draft.kind==='attach'?'补充关系依据 · '+relationText(draft.relation):`${draft.kind==='create'?'新增关系':'调整关系'} · ${known.get(node)?.split(' · ')[0]||node} → ${known.get(target)?.split(' · ')[0]||target}`
  if(draft.kind!=='attach')operations.push({id:operationId,kind:'relation',action:draft.kind==='create'?'create':'update',group:'知识关系',reason:reason.trim(),relation:{...(current?{id:current.id}:{}),node,target,kind}})
  for(const evidenceRow of evidence)operations.push({id:itemId(),kind:'evidence',action:'attach',group:'原始依据',reason:reason.trim(),evidence:{...evidenceRow.input,relationId:draft.kind==='create'?operationId:relationId},...(draft.kind==='create'?{dependsOn:[operationId]}:{})})
  onPreview(Array.from(title).slice(0,120).join(''),operations)
 }
 const title=draft.kind==='create'?'起草关系变更':draft.kind==='attach'?'补充关系依据':'调整关系方向或类型'
 const origins=(current?.evidence??[]).filter(item=>item.method==='original')
 const labels=new Map<string,number>();for(const label of known.values())labels.set(label,(labels.get(label)??0)+1)
 const labelFor=(id:string,label:string)=>labels.get(label)!>1?label+' · '+id.slice(0,8):label
 const options=[...known].map(([id,label])=>[id,labelFor(id,label)] as const)
 return <form className="c3-compose" aria-label={title} data-c3-compose onSubmit={e=>{e.preventDefault();submit()}}>
  <h3>{title}</h3><p className="c3-flow-caption">只使用当前工作区的稳定笔记身份。没有独立原始支持时，只能保留候选，不能提交为正式关系。</p>
  <fieldset className="c3-flow-fieldset" disabled={busy}>
   <legend>查找已有笔记</legend>
   <div className="c3-compose-fields"><label>检索范围<select value={scope} onChange={e=>setScope(e.target.value)}><option value="">当前工作区</option>{scopeOptions.map(([id,name])=><option key={id} value={id}>{name}</option>)}</select></label>
   <label>笔记关键词<input type="search" value={query} onChange={e=>setQuery(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'){e.preventDefault();void find(query,scope)}}}/></label><button type="button" disabled={searching} onClick={()=>void find(query,scope)}>检索笔记</button></div>
   {searching?<p role="status">正在检索本地笔记…</p>:omitted>0?<p className="c3-flow-caption">还有 {omitted} 项，请缩小范围或输入更具体的关键词。</p>:null}
   {draft.kind!=='attach'&&<div className="c3-compose-fields"><label>关系起点<select value={node} onChange={e=>setNode(e.target.value)}><option value="">请选择实际笔记</option>{options.map(([id,label])=><option key={id} value={id}>{label}</option>)}</select></label>
   <label>关系终点<select value={target} onChange={e=>setTarget(e.target.value)}><option value="">请选择实际笔记</option>{options.filter(([id])=>id!==node||id===target).map(([id,label])=><option key={id} value={id}>{label}</option>)}</select></label>
   <label>关系类型<select value={kind} onChange={e=>setKind(e.target.value as C3RelationKind)}>{kinds.map(x=><option key={x}>{x}</option>)}</select></label></div>}
   {draft.kind==='attach'&&<p>{relationText(draft.relation)} · {draft.relation.kind}</p>}
  </fieldset>
  <fieldset className="c3-flow-fieldset" disabled={busy}>
   <legend>按结论登记原文依据</legend><p className="c3-flow-caption">请选中原文确切片段。转载、引用、翻译或 AI 总结不会重复增加独立支持。</p>
   <label>证据原笔记<select value={noteId} onChange={e=>void chooseNote(e.target.value)}><option value="">选择要引用的原笔记</option>{hits.map(n=><option key={n.noteId} value={n.noteId}>{labelFor(n.noteId,noteLabel(n))}</option>)}{noteId&&!hits.some(n=>n.noteId===noteId)&&<option value={noteId}>{known.get(noteId)||source?.note.source||'当前选中原笔记'}</option>}</select></label>
   {reading&&<p role="status">正在读取原始笔记…</p>}
   {source&&<><p className="c3-flow-caption">本地来源 · {source.note.source||'未注明来源'} · 版本 {source.note.expected_version.slice(0,12)}</p>
    <label>证据原文（选择片段）<textarea value={source.note.body} readOnly ref={rawRef} rows={5} onSelect={inspectSelection}/></label>
    <output aria-live="polite">{selected?`已选 ${selected.length} 字 · 原文位置 ${selected.offset}`:'尚未选中原文片段'}</output></>}
   <div className="c3-compose-fields"><label>对应结论<input maxLength={500} value={claim} onChange={e=>setClaim(e.target.value)}/></label>
   <label>适用条件<input maxLength={500} value={conditions} onChange={e=>setConditions(e.target.value)}/></label>
   <label>依据类别<select value={method} onChange={e=>setMethod(e.target.value==='derivative'?'derivative':'original')}><option value="original">独立原始依据</option><option value="derivative">同源转引（不独立）</option></select></label>
   <label>对结论的作用<select value={stance} onChange={e=>setStance(e.target.value==='contradict'?'contradict':'support')}><option value="support">支持</option><option value="contradict">反驳</option></select></label></div>
   {method==='derivative'&&<label>所依赖的原始依据<select value={originId} onChange={e=>setOriginId(e.target.value)}><option value="">选择已有原始依据</option>{origins.map(e=><option key={e.id} value={e.id}>{e.claim||e.noteTitle||e.id}{e.valid?'':'（已失效）'}</option>)}</select></label>}
   <button type="button" disabled={!source||reading} onClick={add}>加入本批依据</button>
   {!!queue.length&&<ol className="c3-flow-queued">{queue.map((e,i)=><li key={i}><strong>{e.label} · {e.input.method==='original'?'原始':'转引'}</strong><small>{e.input.claim} · 位置 {e.input.offset}</small><button type="button" aria-label={`移除草稿依据 ${e.label}`} onClick={()=>setQueue(old=>old.filter((_,index)=>index!==i))}>移除</button></li>)}</ol>}
  </fieldset>
  <label>变更原因<input maxLength={500} value={reason} onChange={e=>setReason(e.target.value)}/></label>
  {error&&<p role="alert">{error}</p>}{announced&&<output role="status">{announced}</output>}
  <div className="c3-flow-actions"><button type="submit" className="cg-primary" disabled={busy}>生成变更预览</button><button type="button" onClick={onCancel} disabled={busy}>取消起草</button></div>
 </form>
}
