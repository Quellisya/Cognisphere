import {useEffect,useRef,useState} from 'react'
import type {Body} from './BodyEditor'
import {C3ProposalCard,type C3DiffItem} from './C3ProposalCard'
import {C3ChangesMap} from './C3ChangesMap'
import {C3ChangeComposer,type C3Compose} from './C3ChangeComposer'
import {C3ApprovalError,c3String,c3ToggleSelection,c3Value,confirmC3,previewC3,previewC3Undo,readC3History,readC3Proposals,readC3Relations,updateC3Status,
 type C3Evidence,type C3EvidenceInput,type C3History,type C3Item,type C3Operation,type C3Proposal,type C3Receipt,type C3Relation,type C3RelationKind} from './C3ApprovalClient'
import './c3-approval-flow.css'

const labels={create:'新增',reuse:'复用',move:'迁移',remove:'移除',update:'调整',attach:'登记依据',withdraw:'撤回依据',restore:'恢复依据',undo:'撤销'} as const
type Tab='proposals'|'relations'|'history'
type Issue={kind:'conflict'|'expired'|'retry';message:string}
export type C3NoteLocation={version:string;offset:number;length:number;excerpt?:string}
export type C3ApprovalProps={path:string;token:string;workspaceIdentity:string;bodies:Body[];proposalId?:string;relationId?:string;initialBodyId?:string;policyRevision?:number;
 initialDraft?:Extract<C3Compose,{kind:'create'}>;initialRelationAction?:'remove';initialTab?:Tab;initialChangeId?:string;onApplied?:(receipt:C3Receipt)=>void;onOpenNote?:(noteId:string,source?:C3NoteLocation)=>void;onDismiss?:()=>void}

const readTime=(value:C3Proposal['expiresAt'])=>typeof value==='number'?(value<1e11?value*1000:value):typeof value==='string'?Date.parse(value):NaN
const relationStatus=(rel:C3Relation)=>rel.status==='confirmed'?'已确认航道':rel.status==='pending'?'待复核 · 暂不作为已证实学习依赖':'正式关系 · 无已登记依据'
function noteTarget(e:C3Evidence):C3NoteLocation|undefined {
 if(e.currentVersion===null)return
 const offset=e.sourceOffset??(e.currentVersion===undefined||e.currentVersion===e.sourceVersion?e.offset:undefined)
 if(typeof e.sourceVersion!=='string'||!Number.isInteger(offset)||!Number.isInteger(e.length)||offset!<0||e.length!<1)return
 const quote=typeof e.excerpt==='string'&&Array.from(e.excerpt).length===e.length&&(!e.currentVersion||e.currentVersion===e.sourceVersion)&&offset===e.offset?e.excerpt:undefined
 return {version:e.sourceVersion,offset:offset!,length:e.length!,...(quote!==undefined?{excerpt:quote}:{})}
}
function statusName(plan:C3Proposal,now:number){
 switch(plan.status){case 'paused':return '已暂停';case 'cancelled':return '已取消';case 'committed':return plan.undoOf?'已撤销':'已提交';case 'expired':return '已过期';default:return readTime(plan.expiresAt)<=now?'已过期':plan.summaryOnly?'范围或资料已变，待重新预览':'候选 · 未提交'}
}
function itemPresentation(plan:C3Proposal,item:C3Item,names:Map<string,string>,onOpenNote:C3ApprovalProps['onOpenNote']):C3DiffItem{
 const a=c3Value(item,'before'),b=c3Value(item,'after')
 const title=(r:Record<string,unknown>)=>c3String(r.name)||c3String(r.title)||names.get(c3String(r.id))||''
 const endpoint=(r:Record<string,unknown>,key:'node'|'target')=>c3String(r[key+'Title'])||names.get(c3String(r[key]))||c3String(r[key])
 const display=(r:Record<string,unknown>)=>{
  if(!Object.keys(r).length)return ''
  if(item.kind==='relation')return [endpoint(r,'node'),c3String(r.kind),endpoint(r,'target')].filter(Boolean).join(' → ')
  if(item.kind==='evidence')return [c3String(r.claim),c3String(r.conditions),r.withdrawn===true?'已撤回':r.valid===false?'已失效':r.withdrawn===false?'未撤回':''].filter(Boolean).join(' · ')
  const parent=c3String(r.parent),path=parent?names.get(parent)||parent:'认知核心';return [title(r),path].filter(Boolean).join(' · ')
 }
 const selected=Object.keys(b).length?b:a
 const headline=item.kind==='body'?title(selected):item.kind==='relation'?[endpoint(selected,'node'),endpoint(selected,'target')].filter(Boolean).join(' → '):c3String(selected.claim)||names.get(c3String(selected.noteId))
 const relationId=c3String(selected.id), evidence=item.kind==='relation'?[...plan.relationsAfter??[],...plan.relationsBefore??[]].find(x=>x.id===relationId)?.evidence:item.kind==='evidence'&&c3String(selected.noteId)?[selected as C3Evidence]:[]
 return {id:item.id,group:item.group||(item.kind==='body'?'天体':item.kind==='relation'?'知识关系':'原始依据'),title:headline||labels[item.action],action:labels[item.action],before:display(a),after:display(b),dependencies:item.dependsOn??[],allowed:item.allowed,issue:item.issue,reason:item.reason,
  evidence:evidence?.map(e=>{const source=noteTarget(e);return {id:e.id||c3String(selected.noteId),label:e.claim||e.noteTitle||'原文依据',origin:[e.source||e.noteTitle||(e.noteId&&names.get(e.noteId)),e.conditions,e.valid===false?'已失效':null].filter(Boolean).join(' · '),independent:e.independent??(e.method==='derivative'?false:undefined),onOpen:onOpenNote&&e.noteId&&source?()=>onOpenNote(e.noteId!,source):undefined}})}
}

function editableProposal(plan:C3Proposal,names:Map<string,string>):Extract<C3Compose,{kind:'create'}>|undefined {
 if(plan.origin!=='manual'||plan.undoOf||plan.status!=='preview'||plan.summaryOnly)return
 const [only,...extra]=plan.items.filter(x=>x.kind==='relation')
 if(!only||extra.length||only.action!=='create'||plan.items.some(i=>i.id!==only.id&&(i.kind!=='evidence'||i.action!=='attach')))return
 const rel=c3Value(only,'after'),node=c3String(rel.node),target=c3String(rel.target),relationKind=c3String(rel.kind) as C3RelationKind
 if(!node||!target||!['依赖','应用','对比'].includes(relationKind))return
 const selected=new Set(plan.selected)
 const seedEvidence=plan.items.flatMap(item=>{
  if(item.kind!=='evidence'||!selected.has(item.id))return []
  const proof=c3Value(item,'after'), noteId=c3String(proof.noteId),sourceVersion=c3String(proof.sourceVersion),claim=c3String(proof.claim),conditions=c3String(proof.conditions)
  if(!noteId||!sourceVersion||!claim||!conditions||proof.method!=='original'||!Number.isInteger(proof.offset)||!Number.isInteger(proof.length))return []
  const input:C3EvidenceInput={noteId,sourceVersion,claim,conditions,method:'original',offset:proof.offset as number,length:proof.length as number,stance:proof.stance==='contradict'?'contradict':'support'}
  return [{input,label:c3String(proof.noteTitle)||names.get(noteId)||'原文依据 · '+noteId.slice(0,8)}]
 })
 return {kind:'create',node,target,relationKind,nodeTitle:c3String(rel.nodeTitle)||names.get(node),targetTitle:c3String(rel.targetTitle)||names.get(target),reason:only.reason,seedEvidence,edit:{proposalId:plan.proposalId,version:plan.version}}
}

/** The same server-backed approval surface is used from core, graph and guide.
 * Only the immutable selected preview can be confirmed; the model cannot submit it. */
export function C3ApprovalFlow(props:C3ApprovalProps){return <C3Instance key={props.workspaceIdentity+'\0'+props.path} {...props}/>}
function C3Instance({path,token,bodies,proposalId,relationId,initialBodyId,policyRevision,initialDraft,initialRelationAction,initialTab,initialChangeId,onApplied,onOpenNote}:C3ApprovalProps){
 const [tab,setTab]=useState<Tab>(initialTab??(relationId?'relations':'proposals')),[plans,setPlans]=useState<C3Proposal[]>([]),[relations,setRelations]=useState<C3Relation[]>([]),[history,setHistory]=useState<C3History[]>([])
 const [active,setActive]=useState(proposalId??''),[activeRelation,setActiveRelation]=useState(relationId??''),[focus,setFocus]=useState('')
 const [message,setMessage]=useState(''),[issue,setIssue]=useState<Issue>(),[busy,setBusy]=useState(''),[readError,setReadError]=useState(''),[loading,setLoading]=useState(true)
 const [draft,setDraft]=useState<C3Compose|undefined>(initialDraft),[now,setNow]=useState(()=>Date.now()),[lastReceipt,setLastReceipt]=useState<C3Receipt>()
 const [undoChoice,setUndoChoice]=useState(''),[undoReason,setUndoReason]=useState(''),[policyStale,setPolicyStale]=useState(false),[cancelChoice,setCancelChoice]=useState(false)
 const mutate=useRef<AbortController|undefined>(undefined),read=useRef<AbortController|undefined>(undefined), policyRef=useRef(policyRevision),diffRef=useRef<HTMLDivElement>(null)
 const historyFocus=useRef<HTMLLIElement|null>(null),focusedHistory=useRef<string|undefined>(undefined)
 const plan=plans.find(item=>item.proposalId===active), relation=relations.find(item=>item.id===activeRelation)
 const [retainedChoice,setRetainedChoice]=useState<{proposalId:string;selected:string[]}>()
 const readFailed=(e:unknown)=>e instanceof Error?e.message:'无法读取当前工作区。'
 async function refresh(){
  read.current?.abort();const ctl=new AbortController();read.current=ctl;setLoading(true);setReadError('')
  const ctx={path,token,signal:ctl.signal}
  const output=await Promise.allSettled([readC3Proposals(ctx),readC3Relations(ctx),readC3History(ctx)])
  if(ctl.signal.aborted)return
  if(output[0].status==='fulfilled'){const current=output[0].value;setPlans(old=>[...current,...old.filter(p=>p.status==='committed'&&!current.some(x=>x.proposalId===p.proposalId))])}
  if(output[1].status==='fulfilled')setRelations(output[1].value)
  if(output[2].status==='fulfilled')setHistory(output[2].value)
  const failed=output.find((r):r is PromiseRejectedResult=>r.status==='rejected')
  if(failed)setReadError(readFailed(failed.reason))
  setLoading(false)
 }
 useEffect(()=>{void refresh();return()=>{read.current?.abort();mutate.current?.abort()}},[path,token])
 useEffect(()=>{if(proposalId){setTab('proposals');setActive(proposalId);setDraft(undefined);setIssue(undefined);setPolicyStale(false);void refresh()}},[proposalId])
 useEffect(()=>{if(relationId){setTab('relations');setActiveRelation(relationId);setDraft(undefined);void refresh()}},[relationId])
 useEffect(()=>{if(initialDraft){setTab('proposals');setActive('');setDraft(initialDraft)}},[initialDraft])
 useEffect(()=>{if(initialTab)setTab(initialTab)},[initialTab])
 useEffect(()=>{if(initialChangeId){focusedHistory.current=undefined;setTab('history')}},[initialChangeId])
 useEffect(()=>{if(tab==='history'&&initialChangeId&&historyFocus.current&&focusedHistory.current!==initialChangeId){focusedHistory.current=initialChangeId;historyFocus.current.focus();historyFocus.current.scrollIntoView?.({block:'nearest'})}},[initialChangeId,history,tab])
 useEffect(()=>{if(policyRef.current!==policyRevision){policyRef.current=policyRevision;if(plan?.status==='preview'){setPolicyStale(true);setIssue({kind:'conflict',message:'关系与结构权限已变化，须重新预览并检查所选项。'})}void refresh()}},[policyRevision])
 useEffect(()=>{if(!plan||plan.status!=='preview')return;setNow(Date.now());const timer=window.setInterval(()=>setNow(Date.now()),1000);return()=>clearInterval(timer)},[plan?.proposalId,plan?.version,plan?.status])
 const expired=!!plan&&(plan.status==='expired'||plan.status==='preview'&&readTime(plan.expiresAt)<=now)
 const locked=!!busy
 const ctx={path,token}
 function store(value:C3Proposal){setPlans(prev=>[value,...prev.filter(item=>item.proposalId!==value.proposalId)]);setActive(value.proposalId);setTab('proposals');setCancelChoice(false);setPolicyStale(false);setRetainedChoice(undefined)}
 async function action(work:string,call:(signal:AbortSignal)=>Promise<void>){
  if(mutate.current)return
  const ctl=new AbortController();mutate.current=ctl;setBusy(work);setIssue(undefined);setMessage('')
  // An older collection response must never overwrite the new authoritative proposal version.
  read.current?.abort();setLoading(false)
  try{await call(ctl.signal)}catch(e){
   if(ctl.signal.aborted)return
   const detail=readFailed(e)
   const kind=e instanceof C3ApprovalError?((e.status===410||/expired/i.test(e.code??'')||detail.includes('过期'))?'expired':[403,409,412].includes(e.status)?'conflict':'retry'):'retry'
   setIssue({kind,message:detail})
  }finally{if(mutate.current===ctl)mutate.current=undefined;if(!ctl.signal.aborted)setBusy('')}
 }
 function selectTab(next:Tab){setTab(next);setDraft(undefined);setIssue(undefined);setMessage('');setCancelChoice(false);setUndoChoice('');void refresh()}
 function selectPlan(next:string){setActive(next);setFocus('');setIssue(undefined);setRetainedChoice(undefined);setMessage('');setDraft(undefined);setPolicyStale(false);setCancelChoice(false)}
 function previewDraft(title:string,operations:C3Operation[]){void action('正在生成预览',async signal=>{
  const edit=draft?.kind==='create'?draft.edit:undefined
  const value=await previewC3({...ctx,signal},{title,operations,...(edit?{proposalId:edit.proposalId,expectedVersion:edit.version}:{})});if(signal.aborted)return;store(value);setFocus('');setDraft(undefined);setIssue(undefined);setMessage('预览已更新，尚未写入星图。')
 })}
 function toggleItem(id:string){
  if(!plan||plan.status!=='preview'||plan.summaryOnly||expired||policyStale||issue?.kind==='conflict'||issue?.kind==='expired')return
  const next=c3ToggleSelection(plan,id)
  if(next.blocked){setMessage(next.blocked);return}
  setFocus(id);setRetainedChoice({proposalId:plan.proposalId,selected:next.selected})
  void action('正在重新校验所选项',async signal=>{
   const value=await previewC3({...ctx,signal},{proposalId:plan.proposalId,expectedVersion:plan.version,selected:next.selected})
   if(signal.aborted)return;store(value);setMessage(next.removed?.length?`同时撤选 ${next.removed.length} 项依赖该变更的项目。请检查新预览。`:'所选项已重新预览，尚未写入星图。')
  })
 }
 function repreview(){
  if(!plan||plan.status==='cancelled'||plan.status==='committed')return
  const desired=retainedChoice?.proposalId===plan.proposalId?retainedChoice.selected:plan.selected
  void action('正在重新预览',async signal=>{
   const versions=await readC3Proposals({...ctx,signal}),latest=versions.find(p=>p.proposalId===plan.proposalId)
   if(signal.aborted)return
   if(!latest)throw new C3ApprovalError('无法读取这条提案，请返回队列刷新。',409)
   setPlans(versions)
   if(latest.status==='cancelled'||latest.status==='committed'){setMessage('提案已在其他入口处理。');return}
   const known=latest.summaryOnly?null:new Set(latest.items.map(i=>i.id));const selected=known?desired.filter(id=>known.has(id)):desired
   const value=await previewC3({...ctx,signal},{proposalId:latest.proposalId,expectedVersion:latest.version,selected})
   if(!signal.aborted){store(value);setMessage('已用当前状态重新预览。请检查影响并再次明确确认。')}
  })
 }
 function changeStatus(next:'pause'|'cancel'){
  if(!plan)return
  void action(next==='pause'?'正在暂停':'正在取消',async signal=>{
   const value=await updateC3Status({...ctx,signal},plan,next);if(signal.aborted)return;store(value)
   setMessage(next==='pause'?'提案已暂停，候选仍保存。恢复时会重新检查。':'候选已取消，已提交的星图与笔记没有回滚。')
  })
 }
 function approve(){
  if(!plan||plan.status!=='preview'||expired||policyStale||issue?.kind==='expired'||issue?.kind==='conflict'||plan.blocking.length||!plan.selected.length)return
  void action('正在提交已确认的变更',async signal=>{
   const key='c3-'+plan.proposalId+'-'+plan.version
   const receipt=await confirmC3({...ctx,signal},plan,key)
   if(signal.aborted)return
   setLastReceipt(receipt);store({...plan,status:'committed',summaryOnly:true,items:[],bodiesBefore:[],bodiesAfter:[],relationsBefore:[],relationsAfter:[],targets:[],blocking:[]});setMessage(plan.undoOf?'安全撤销已完成，后续独立记录保留。':'所选批次已正式提交。')
   onApplied?.(receipt);void refresh()
  })
 }
 function undo(id:string){
  if(!undoReason.trim())return setMessage('请先填写撤销的原因。')
  void action('正在核对撤销影响',async signal=>{
   const value=await previewC3Undo({...ctx,signal},id,undoReason.trim());if(signal.aborted)return
   store(value);setUndoChoice('');setUndoReason('');setFocus('');setMessage('请核对撤销范围。新增的独立笔记不会被删除；若存在后续依赖，服务会阻止不安全的回退。')
  })
 }
 function fromMap(id:string){
  setFocus(id)
  const row=[...diffRef.current?.querySelectorAll<HTMLElement>('[data-c3-diff-id]')??[]].find(element=>element.dataset.c3DiffId===id)
  row?.scrollIntoView?.({block:'nearest',behavior:'auto'})
 }
 const names=new Map([...bodies,...plan?.bodiesBefore??[],...plan?.bodiesAfter??[]].map(b=>[b.id,b.name]))
 for(const n of plan?.targets??[])names.set(n.id,n.title)
 for(const e of [...relations,...plan?.relationsBefore??[],...plan?.relationsAfter??[]]){if(e.nodeTitle)names.set(e.node,e.nodeTitle);if(e.targetTitle)names.set(e.target,e.targetTitle)}
 const title=(id:string)=>names.get(id)||'知识 '+id.slice(0,8),phase=plan?.status==='committed'?(plan.undoOf?'undone':'applied'):plan?.status==='cancelled'?'cancelled':plan?.status==='paused'?'paused':expired||issue?.kind==='expired'?'expired':plan?.summaryOnly||policyStale||issue?.kind==='conflict'?'conflict':'candidate'
 const requiresReview=phase==='conflict'||phase==='expired'||phase==='paused', canEdit=phase==='candidate'&&!locked&&!plan?.undoOf&&!plan?.d2SuggestionId
 const showDetails=phase==='candidate'&&!!plan&&!plan.summaryOnly
 const editable=showDetails&&plan&&!plan.d2SuggestionId?editableProposal(plan,names):undefined
 const undone=new Set(history.map(record=>record.undoOf).filter(Boolean))
 return <section className="c3-approval-flow" aria-label="变更审批工作台" data-c3-approval>
  <nav className="c3-flow-switch c3-flow-nav" aria-label="变更审批视图">
   <button type="button" aria-pressed={tab==='proposals'} disabled={locked} onClick={()=>selectTab('proposals')}>提案</button>
   <button type="button" aria-pressed={tab==='relations'} disabled={locked} onClick={()=>selectTab('relations')}>关系与依据</button>
   <button type="button" aria-pressed={tab==='history'} disabled={locked} onClick={()=>selectTab('history')}>变更与撤销</button>
  </nav>
  {readError&&<p role="alert">{readError} <button type="button" onClick={()=>void refresh()} disabled={locked}>重新读取</button></p>}
  {loading&&<p role="status">正在读取工作区审批记录…</p>}
  {busy&&<p role="status" aria-live="polite">{busy}…</p>}
  {message&&<p className="c3-flow-message" role="status">{message}</p>}
  {issue&&<p className="c3-flow-problem" role="alert" data-c3-conflict={issue.kind}>{issue.message}</p>}
  {draft?<C3ChangeComposer key={draft.kind+('relation' in draft?draft.relation.id:'')} path={path} token={token} bodies={bodies} initialBodyId={initialBodyId} draft={draft} busy={locked} onPreview={previewDraft} onCancel={()=>{setDraft(undefined);setIssue(undefined)}}/>:null}
  {!draft&&tab==='proposals'&&(!plan?<>
   <header className="c3-flow-heading"><div><h3>待确认的变更</h3><p>向导、认知核心与星图引用同一提案。候选不会变成正式航道，除非你明确确认。</p></div><button type="button" disabled={locked} onClick={()=>setDraft({kind:'create'})}>起草关系变更</button></header>
   {active&&history.some(record=>record.proposalId===active)&&<p role="status">此提案已正式处理。 <button type="button" disabled={locked} onClick={()=>selectTab('history')}>查看对应变更记录</button></p>}
   {!loading&&!plans.length&&<p className="c3-flow-caption">当前没有审批提案。</p>}
   {!!plans.length&&<ul className="c3-flow-list">{plans.map(p=><li key={p.proposalId} data-c3-proposal-row={p.proposalId}>
    <button type="button" disabled={locked} onClick={()=>selectPlan(p.proposalId)}><strong>{p.title}</strong><span>{statusName(p,now)} · {p.origin==='native'?'向导原生提案':'手动提案'} · v{p.version}</span></button>
   </li>)}</ul>}
  </>:<article data-c3-proposal-id={plan.proposalId} data-c3-proposal-version={plan.version} data-c3-proposal-status={phase}>
   <header className="c3-flow-heading"><div><p className="c3-flow-caption">{plan.origin==='native'?'向导原生提案':'手动提案'} · 第 {plan.version} 版 · {plan.selected.length} 项已选</p>
    {Number.isFinite(readTime(plan.expiresAt))&&plan.status==='preview'&&<small>此版有效至 {new Date(readTime(plan.expiresAt)).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}</small>}</div>
    <button type="button" disabled={locked} onClick={()=>selectPlan('')}>返回提案队列</button></header>
   {showDetails&&<C3ChangesMap key={plan.proposalId} plan={plan} focused={focus} onFocus={fromMap}/>}
   <div ref={diffRef} data-c3-diff><C3ProposalCard title={plan.title} phase={phase} items={showDetails?plan.items.map(item=>itemPresentation(plan,item,names,onOpenNote)):[]} selected={plan.selected}
    focusedId={focus} onFocus={setFocus} onToggle={showDetails&&!plan.undoOf&&!plan.d2SuggestionId?toggleItem:undefined} locked={!canEdit} notice={plan.status==='paused'?'这是保存的检查点，恢复后会重新读取真实差异。':requiresReview?'此版本不能提交，须重新预览。':showDetails&&plan.resumedManually?'旧任务权限未重新启用；将以手动提案重新审批。':undefined}>
    {!!plan.blocking.length&&phase==='candidate'&&<ul className="c3-flow-blockers" aria-label="阻止提交的原因">{plan.blocking.map((item,i)=><li key={i}>{item}</li>)}</ul>}
    {plan.status==='committed'?<p role="status" data-c3-receipt-id={lastReceipt?.proposalId===plan.proposalId?lastReceipt.changeId:undefined}>已正式记录。<button type="button" onClick={()=>selectTab('history')}>查看实际变更</button></p>:null}
    {plan.status!=='committed'&&plan.status!=='cancelled'&&<div className="c3-flow-actions">
     {requiresReview&&plan.d2SuggestionId&&<p role="status">请返回统一建议区，重新核对当前原始片段再生成预览。</p>}
     {requiresReview&&!plan.d2SuggestionId&&<button type="button" disabled={locked} onClick={repreview}>{phase==='paused'?'恢复并重新预览':'重新预览'}</button>}
     {phase==='candidate'&&<button type="button" className="cg-primary" data-c3-confirm disabled={locked||!!plan.blocking.length||!plan.selected.length} onClick={approve}>{plan.undoOf?'确认安全撤销':'确认所选变更'}</button>}
     {editable&&<button type="button" disabled={locked} onClick={()=>{setDraft(editable);setMessage('修改候选后会生成同一提案的新版本。')}}>编辑并补充依据</button>}
     {phase==='candidate'&&<button type="button" disabled={locked} onClick={()=>changeStatus('pause')}>暂停此提案</button>}
     <button type="button" disabled={locked} onClick={()=>setCancelChoice(x=>!x)}>{cancelChoice?'继续保留提案':'取消提案'}</button>
    </div>}
    {cancelChoice&&plan.status!=='committed'&&plan.status!=='cancelled'&&<div className="c3-flow-confirm-note"><p>取消此候选不改变已经确认的星图、笔记与历史。{plan.d2SuggestionId?' 如不希望再出现这条建议，请返回统一建议区忽略此版本。':''}</p><button type="button" disabled={locked} onClick={()=>changeStatus('cancel')}>确认取消提案</button></div>}
   </C3ProposalCard></div>
  </article>)}
  {!draft&&tab==='relations'&&<>
   <header className="c3-flow-heading"><div><h3>正式关系与依据</h3><p>关系的身份、当前证据与审批候选分开记录。</p></div><button type="button" disabled={locked} onClick={()=>setDraft({kind:'create'})}>起草关系变更</button></header>
   {!loading&&!relations.length&&<p className="c3-flow-caption">当前工作区暂无关系记录。</p>}
   {relation?<section data-c3-relation-id={relation.id} data-c3-relation-status={relation.status} className="c3-relation-detail">
    <div className="c3-flow-heading"><div><h4>{title(relation.node)} → {title(relation.target)}</h4><p>{relation.kind} · {relationStatus(relation)}</p></div><button type="button" disabled={locked} onClick={()=>setActiveRelation('')}>返回关系列表</button></div>
    {relation.status==='pending'&&<p className="c3-flow-problem">原关系仍保留原有身份。证据不足、失效或冲突时不作为已证实的学习依赖。</p>}
    {!!relation.claimStates?.length&&<section data-d3-claim-states className="c3-flow-disclosure" aria-label="按结论和适用条件核验">
     <h4>逐项结论与适用条件</h4>
     {typeof relation.independentCount==='number'&&<small>当前有效独立支持记录 · {relation.independentCount}（不同条件独立核对）</small>}
     <ul className="c3-flow-evidence">{relation.claimStates.map((state,i)=><li key={i} data-d3-claim-index={i} data-d3-claim-supported={state.supported}>
      <strong>{state.claim||'未注明具体结论'}</strong><small>适用条件 · {state.conditions||'未注明'}</small>
      <p>{state.required?'此条件为必需':'此条件非必需'} · {state.supported?'有有效独立支持':'缺乏有效独立支持'}</p>
      {state.independentConflict&&<p className="c3-flow-problem">独立来源之间存在冲突，需要核验。</p>}
      {state.sourceConflict&&<p className="c3-flow-problem">同源记录内部不一致，不计作两个独立来源。</p>}
      {state.conflict&&!state.independentConflict&&!state.sourceConflict&&<p className="c3-flow-problem">此结论存在尚未消除的矛盾。</p>}
     </li>)}</ul>
    </section>}
    {!relation.evidence?.length&&<p className="c3-flow-caption">暂无登记的原文依据。</p>}
    <ul className="c3-flow-evidence">{(relation.evidence??[]).map(item=><li key={item.id} data-c3-evidence={item.id} data-c3-evidence-valid={item.valid}>
     <p className="c3-evidence-status">{item.method==='derivative'?'同源转引（不独立）':item.independent?'独立原始验证':item.method==='original'?'原始来源（不另计独立支持）':'来源待核'} · {item.withdrawn?'已撤回':item.valid?'有效':'已失效'}{item.stance==='contradict'?' · 反驳':item.stance==='support'?' · 支持':''}</p>
     <strong>{item.claim||'未登记具体结论'}</strong><small>适用条件 · {item.conditions||'未注明'}</small>
     <small>原文来源 · {item.noteTitle||item.source||(item.noteId?title(item.noteId):'无法定位')}{item.sourceVersion?' · 版本 '+item.sourceVersion.slice(0,12):''}{typeof item.offset==='number'?' · 位置 '+item.offset:''}</small>
     {item.valid&&item.excerpt&&<blockquote>{item.excerpt}</blockquote>}
     {item.independentConflict&&<p className="c3-flow-problem">当前适用条件下的独立来源存在矛盾。</p>}{item.sourceConflict&&<p className="c3-flow-problem">同源记录内部不一致，不是多份独立验证。</p>}{item.conflict&&!item.independentConflict&&!item.sourceConflict&&<p className="c3-flow-problem">{typeof item.conflict==='string'?item.conflict:'该依据与其余来源存在冲突。'}</p>}
     {item.originIds?.length? <small>依赖 {item.originIds.length} 条原始记录；转述不会算作独立支持。</small>:null}
     <div className="c3-flow-actions">
      {item.noteId&&onOpenNote&&item.currentVersion!==null&&<button type="button" disabled={locked} onClick={()=>onOpenNote(item.noteId!,noteTarget(item))}>{noteTarget(item)?'打开原始笔记':'查看当前笔记（非原始依据）'}</button>}
      {!item.withdrawn&&<button type="button" disabled={locked} onClick={()=>previewDraft(Array.from('撤回关系依据 · '+(item.claim||title(relation.node))).slice(0,120).join(''),[{id:crypto.randomUUID(),kind:'evidence',action:'withdraw',group:'原始依据',reason:'创造者要求预览撤回该证据。',evidence:{id:item.id,relationId:relation.id}}])}>预览撤回此依据</button>}
       {item.withdrawn&&<button type="button" disabled={locked||item.restoreAvailable===false} onClick={()=>previewDraft(Array.from('恢复关系依据 · '+(item.claim||title(relation.node))).slice(0,120).join(''),[{id:crypto.randomUUID(),kind:'evidence',action:'restore',group:'原始依据',reason:'创造者要求核对原锚、来源及权限后恢复此同一依据。',evidence:{id:item.id,relationId:relation.id}}])}>预览恢复此依据</button>}
     </div></li>)}</ul>
    <div className="c3-flow-actions"><button type="button" disabled={locked} onClick={()=>setDraft({kind:'attach',relation})}>补充依据</button><button type="button" disabled={locked} onClick={()=>setDraft({kind:'update',relation})}>调整方向或类型</button></div>
    <details className="c3-flow-disclosure" open={initialRelationAction==='remove'&&relation.id===relationId?true:undefined}><summary>更多关系操作</summary><button type="button" disabled={locked} onClick={()=>previewDraft(Array.from('移除正式关系 · '+title(relation.node)+' → '+title(relation.target)).slice(0,120).join(''),[{id:crypto.randomUUID(),kind:'relation',action:'remove',group:'知识关系',reason:'创造者要求预览移除关系，原笔记保留。',relation:{id:relation.id,node:relation.node,target:relation.target,kind:relation.kind}}])}>预览移除关系</button></details>
   </section>:<ul className="c3-flow-list">{relations.map(item=><li key={item.id}>
    <button type="button" disabled={locked} data-c3-relation-row={item.id} onClick={()=>setActiveRelation(item.id)}><strong>{title(item.node)} → {title(item.target)}</strong><span>{item.kind} · {relationStatus(item)}</span></button>
   </li>)}</ul>}
  </>}
  {!draft&&tab==='history'&&<>
   <header className="c3-flow-heading"><div><h3>真实变更记录</h3><p>只能安全回退本次变化，不会覆盖之后独立保存的原文。</p></div></header>
   {!loading&&!history.length&&<p className="c3-flow-caption">暂无已提交的变更。</p>}
   <ol className="c3-flow-history">{history.map(record=><li key={record.changeId} data-c3-change-id={record.changeId} ref={record.changeId===initialChangeId?historyFocus:undefined} tabIndex={record.changeId===initialChangeId?-1:undefined}>
    <strong>{record.title||plans.find(p=>p.proposalId===record.proposalId)?.title||'星图变更'} · {record.undoOf?'撤销回执':undone.has(record.changeId)?'已撤销':'已提交'}</strong>
    <small>{record.actor||'创造者'} · {record.changeId.slice(0,12)}</small>
    {!!record.items?.length&&<ul>{record.items.map(item=><li key={item.id}>{labels[item.action]} · {item.reason}</li>)}</ul>}
    {!!record.operations?.length&&<ul>{record.operations.map((op,i)=><li key={op.body?.id??i}>{op.action} · {op.body?.name||op.reason}</li>)}</ul>}
    {!record.undoOf&&!undone.has(record.changeId)&&record.undoAvailable!==false&&<>{undoChoice===record.changeId?<div className="c3-flow-confirm-note">
     <label>撤销原因<input value={undoReason} maxLength={500} onChange={e=>setUndoReason(e.target.value)}/></label><div className="c3-flow-actions"><button type="button" disabled={locked||!undoReason.trim()} onClick={()=>undo(record.changeId)}>生成撤销预览</button><button type="button" disabled={locked} onClick={()=>setUndoChoice('')}>取消撤销</button></div></div>
     :<button type="button" disabled={locked} onClick={()=>{setUndoChoice(record.changeId);setUndoReason('');setIssue(undefined)}}>预览安全撤销</button>}</>}
   </li>)}</ol>
  </>}
 </section>
}
