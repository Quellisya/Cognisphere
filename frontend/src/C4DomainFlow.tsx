import {useText} from './Display'
import {useEffect,useRef,useState} from 'react'
import type {Body} from './BodyEditor'
import {C4DomainEditor} from './C4DomainEditor'
import {C4MaterialImport} from './C4MaterialImport'
import {C4PlanReview} from './C4PlanReview'
import {changeDomainStatus,confirmDomain,listDomain,previewDomain,previewMaterial,previewPublic,C4Error,type C4Draft,type C4MaterialDraft,type C4Plan,type C4Receipt,type C4Resume,type C4VisualType} from './C4DomainClient'
import './c4-domain.css'

export type C4DomainProps={path:string;token:string;workspaceIdentity:string;bodies:Body[];initialMode?:'planet'|'domain'|'material'|'public';initialTitle?:string;initialBodyId?:string;proposalId?:string;onApplied?:(receipt:C4Receipt)=>void;onOpenNote?:(noteId:string)=>void;onDismiss?:()=>void}
type Edit={kind:'domain';draft:C4Draft;plan?:C4Plan}|{kind:'material';draft?:Partial<C4MaterialDraft>;plan?:C4Plan}
function blank(mode:'planet'|'domain',bodies:Body[],initialTitle?:string,initialBodyId?:string):C4Draft{
 const body=bodies.find(b=>b.id===initialBodyId),galaxy=body?.kind==='星系'?body:bodies.find(g=>g.id===body?.parent&&g.kind==='星系')
 const planet=body&&galaxy&&body.kind==='天体'&&body.celestial!=='卫星'?body as Body&{visualType?:C4VisualType}:undefined
 return {mode,title:initialTitle??planet?.name??'',galaxyName:galaxy?.name??'',...(galaxy?{galaxyId:galaxy.id}:{}),planetName:planet?.name??initialTitle??'',...(planet?{planetId:planet.id}:{}),visualType:planet?.visualType??'temperate-coast',knowledge:[],relations:[]}
}
function nameOf(value:unknown,t:(text:string)=>string){if(typeof value==='string')return value;if(value&&typeof value==='object'){const v=value as Record<string,unknown>;if(typeof v.name==='string')return v.name;if(typeof v.title==='string')return v.title;if(typeof v.id==='string')return v.id}return t('未命名候选')}
export function C4DomainFlow(props:C4DomainProps){return <C4DomainInstance key={props.workspaceIdentity+'\0'+props.path} {...props}/>}
function C4DomainInstance({path,token,bodies,initialMode,initialTitle,initialBodyId,proposalId,onApplied,onOpenNote}:C4DomainProps){
 const t=useText()
 const [plans,setPlans]=useState<C4Plan[]>([]),[active,setActive]=useState(proposalId??''),[receipt,setReceipt]=useState<C4Receipt>(),[busy,setBusy]=useState(''),[error,setError]=useState(''),[conflict,setConflict]=useState(''),[notice,setNotice]=useState(''),[loading,setLoading]=useState(true)
 const [edit,setEdit]=useState<Edit|undefined>(()=>proposalId?undefined:initialMode==='material'?{kind:'material'}:initialMode==='planet'||initialMode==='domain'?{kind:'domain',draft:blank(initialMode,bodies,initialTitle,initialBodyId)}:undefined)
 const readAbort=useRef<AbortController|undefined>(undefined),actionAbort=useRef<AbortController|undefined>(undefined),ctx={path,token},plan=plans.find(p=>p.proposalId===active)
 async function load(){readAbort.current?.abort();const c=new AbortController();readAbort.current=c;setLoading(true);try{const list=await listDomain({...ctx,signal:c.signal});if(!c.signal.aborted)setPlans(prev=>[...list,...prev.filter(p=>p.status==='committed'&&!list.some(l=>l.proposalId===p.proposalId))])}catch(e){if(!c.signal.aborted)setError(e instanceof Error?e.message:t('无法读取本地候选。'))}finally{if(!c.signal.aborted)setLoading(false)}}
 useEffect(()=>{void load();return()=>{readAbort.current?.abort();actionAbort.current?.abort()}},[path,token])
 useEffect(()=>{if(proposalId){setEdit(undefined);setActive(proposalId);void load()}},[proposalId])
 function store(p:C4Plan){setEdit(undefined);setPlans(old=>[p,...old.filter(x=>x.proposalId!==p.proposalId)]);setActive(p.proposalId);setConflict('')}
 async function run(label:string,work:(signal:AbortSignal)=>Promise<void>){
  if(actionAbort.current)return;const c=new AbortController();actionAbort.current=c;readAbort.current?.abort();setBusy(label);setError('');setConflict('');setNotice('');setLoading(false)
  try{await work(c.signal)}catch(e){if(!c.signal.aborted){const detail=e instanceof Error?e.message:t('操作未完成。');if(e instanceof C4Error&&[403,409,410,412].includes(e.status)&&active&&!edit)setConflict(detail);else setError(detail)}}finally{if(actionAbort.current===c)actionAbort.current=undefined;if(!c.signal.aborted)setBusy('')}
 }
 const resumeData=(p:C4Plan,selected?:string[]):C4Resume=>({proposalId:p.proposalId,expectedVersion:p.version,...(selected?{selected}:{})})
 const preview=(p:C4Plan,signal:AbortSignal,selected?:string[])=>p.mode==='material'?previewMaterial({...ctx,signal},resumeData(p,selected)):p.mode==='public'?previewPublic({...ctx,signal},resumeData(p,selected)):previewDomain({...ctx,signal},{...resumeData(p,selected),...(p.mode==='planet'&&selected?.some(id=>p.items.some(row=>row.id===id&&row.kind==='knowledge'))?{mode:'domain' as const}:{})})
 function start(mode:'planet'|'domain'){setActive('');setError('');setNotice('');setReceipt(undefined);setConflict('');setEdit({kind:'domain',draft:blank(mode,bodies,initialTitle,initialBodyId)})}
 function newMaterial(){setActive('');setError('');setNotice('');setReceipt(undefined);setConflict('');setEdit({kind:'material'})}
 function submitDraft(draft:C4Draft){void run('正在核对实际星系与知识',async signal=>{
  const old=edit?.plan,modeChanged=old&&old.mode!==draft.mode,prior=old?.selected??[]
  // A change of mode never silently authorizes the prior unselected items.
  // Keep old selected IDs; planet and its required parent are resolved server-side.
  const selected=old?(modeChanged&&draft.mode==='planet'?prior.filter(id=>id==='planet'||id==='galaxy'):prior.filter(id=>id==='planet'||id==='galaxy'||draft.knowledge.some(k=>k.id===id)||draft.relations.some(r=>r.id===id))):undefined
  const value=await previewDomain({...ctx,signal},{...draft,...(old?{galaxyId:draft.galaxyId??null,planetId:draft.planetId??null,proposalId:old.proposalId,expectedVersion:old.version,selected}:{})});if(!signal.aborted){store(value);setReceipt(undefined);setNotice('实际差异已生成，尚未收录。')}
 })}
 function submitMaterial(data:C4MaterialDraft){void run('正在核对资料用途与归属',async signal=>{
  const old=edit?.plan, input=data.noteId?{purpose:data.purpose,noteId:data.noteId,planetId:data.planetId}:data
  const value=await previewMaterial({...ctx,signal},{...input,...(old?{proposalId:old.proposalId,expectedVersion:old.version,selected:['archive']}:{})});if(!signal.aborted){store(value);setNotice('资料预览已生成，尚未保存或核验。')}
 })}
 function select(ids:string[]){if(!plan)return;void run('正在重新预览所选依赖',async signal=>{const value=await preview(plan,signal,ids);if(!signal.aborted){store(value);setNotice('选择已重新校验；正式数据未修改。')}})}
 function repreview(){if(!plan)return;void run('正在读取当前状态',async signal=>{const list=await listDomain({...ctx,signal}),latest=list.find(x=>x.proposalId===plan.proposalId);if(!latest)throw new C4Error(t('未找到当前工作区的候选。'),409);if(!signal.aborted){setPlans(list);const value=await preview(latest,signal);if(!signal.aborted){store(value);setNotice('候选的最新版本已生成，请重新核对。')}}})}
 function changeStatus(next:'pause'|'cancel'){if(!plan)return;void run(next==='pause'?'正在暂停':'正在取消',async signal=>{const value=await changeDomainStatus({...ctx,signal},plan,next);if(!signal.aborted){store(value);setNotice(next==='pause'?'已保存待恢复候选；没有收录知识。':'已取消未提交候选。')}})}
 function confirm(){if(!plan)return;void run('正在确认所选项目',async signal=>{const result=await confirmDomain({...ctx,signal},plan);if(signal.aborted)return;setReceipt(result);store({...plan,status:'committed',summaryOnly:true,draft:undefined,items:[],blocking:[],bodiesBefore:[],bodiesAfter:[]});setNotice('所选正式项目已处理；候选不算掌握，资料导入不算核验。');onApplied?.(result);void load()})}
 function open(p:C4Plan){setEdit(undefined);setActive(p.proposalId);setConflict('');setError('');setNotice('');setReceipt(undefined)}
 const availableEdit=plan&&plan.status==='preview'&&!plan.summaryOnly&&!conflict&&(plan.mode==='planet'||plan.mode==='domain')&&plan.draft
 const canContinue=plan&&plan.status==='committed'&&!!plan.draft&&Array.isArray(plan.remainingCandidates)&&plan.remainingCandidates.length>0
 const materialEdit=plan&&plan.status==='preview'&&!plan.summaryOnly&&!conflict&&plan.mode==='material'
 return <section className="c4-domain-flow" data-c4-domain-flow aria-label={t("建域与资料工作台")}>
  <nav className="c4-actions" aria-label={t("建域入口")}><button type="button" disabled={!!busy} onClick={()=>start('planet')}>{t("新建星球方案")}</button><button type="button" disabled={!!busy} onClick={newMaterial}>{t("资料与待整理")}</button><button type="button" disabled={!!busy} onClick={()=>{setEdit(undefined);setActive('');setConflict('');void load()}}>{t("候选与检查点")}</button></nav>
  {error&&<p role="alert" className="c4-problem">{error}</p>}{notice&&<p role="status" className="c4-instruction">{t(notice)}</p>}{busy&&<p role="status">{t(busy)}…</p>}
  {edit?.kind==='domain'?<C4DomainEditor key={edit.plan?.proposalId??edit.draft.mode} path={path} token={token} bodies={bodies} busy={!!busy} initial={edit.draft} onPreview={submitDraft} onCancel={()=>setEdit(undefined)}/>:edit?.kind==='material'?<C4MaterialImport path={path} token={token} bodies={bodies} busy={!!busy} initial={edit.draft} retained={!!edit.plan} onPreview={submitMaterial} onCancel={()=>setEdit(undefined)}/>:plan?<>
   <C4PlanReview plan={plan} busy={!!busy} conflict={conflict} onSelect={select} onResume={repreview} onStatus={changeStatus} onConfirm={confirm} onEdit={availableEdit?()=>setEdit({kind:'domain',draft:availableEdit,plan}):materialEdit?()=>setEdit({kind:'material',plan,draft:plan.draft as unknown as Partial<C4MaterialDraft>|undefined}):undefined}/>
   {canContinue&&<button type="button" disabled={!!busy} onClick={()=>setEdit({kind:'domain',plan,draft:{...plan.draft!,mode:'domain'}})}>{t("继续收录剩余候选")}</button>}
   {receipt&&plan.status==='committed'&&<section className="c4-instruction" data-c4-receipt-id={receipt.changeId}><h3>{t("实际处理结果")}</h3><p>{t("变更 ID ·")+" "}{receipt.changeId}</p>
    {Array.isArray(receipt.createdKnowledge)&&<p>{t("正式新增")+" "}{receipt.createdKnowledge.length}{" "+t("· 仍待核验")}</p>}{Array.isArray(receipt.reusedKnowledge)&&<p>{t("实际复用")+" "}{receipt.reusedKnowledge.length}{" "+t("· 原身份不变")}</p>}
    {Array.isArray(receipt.remainingCandidates)&&!!receipt.remainingCandidates.length&&<details open><summary>{t("保留候选（")}{receipt.remainingCandidates.length}{t("）")}</summary><ul>{receipt.remainingCandidates.map((item,i)=><li key={i}>{nameOf(item,t)}{" "+t("· 未正式收录")}</li>)}</ul></details>}
    {typeof receipt.taskId==='string'&&<p>{t("历史成果待核验任务 ·")+" "}{receipt.taskId}</p>}{typeof receipt.noteId==='string'&&onOpenNote&&<button type="button" onClick={()=>onOpenNote(receipt.noteId!)}>{t("查看同一原始笔记")}</button>}
    <button type="button" onClick={()=>{setActive('');void load()}}>{t("返回候选队列")}</button>
   </section>}
  </>:<><h3>{t("待确认的计划")}</h3><p>{t("从向导或此处创建的同一服务端候选，都可以继续修改、暂停并恢复。已过期的版本不再直接提交。")}</p>{loading?<p role="status">{t("正在读取候选…")}</p>:!plans.length?<p>{t("暂无候选或保存的检查点。")}</p>:<ul className="c4-plan-list">{plans.map(p=><li key={p.proposalId}><button type="button" disabled={!!busy} data-c4-plan-row={p.proposalId} onClick={()=>open(p)}><strong>{p.title}</strong><small>{p.status==='paused'?t("已暂停"):p.status==='cancelled'?t("已取消"):p.status==='expired'?t("已过期"):p.status==='committed'?t("已完成"):t("候选")} · v{p.version} · {p.mode==='planet'||p.mode==='domain'?t("星图规划"):p.mode==='material'?t("资料处理"):t("公开模板")}</small></button></li>)}</ul>}</>}
 </section>
}
