import {useEffect,useRef,useState} from 'react'
import {stableNoteHref} from './StableNoteLink'
import {
 E2ResourceError,feedbackE2Resource,publicE2Href,recommendE2,removeE2Resource,saveE2PrivateLink,saveE2Resource,verifyE2Resource,
 type E2Access,type E2Check,type E2Filters,type E2Gap,type E2Prerequisite,type E2Recommendations,type E2Resource,
 type ResourceFeedback
} from './E2ResourceClient'
import './e2-resources.css'

export type E2AssessmentJump={knowledgeId:string;taskId?:string;criterionIndex?:number}
type E2ResourcePanelProps=Omit<E2Access,'signal'>&{
 onOpenAssessment?:(target:E2AssessmentJump)=>void
 onReadNote?:(noteId:string,knowledgeId:string)=>void
 onOpenPrivateResources?:(noteId:string)=>void
}
type Target=Pick<E2Access,'knowledgeId'|'goalId'|'noteId'>
type Snapshot={key:string;data?:E2Recommendations;error?:string}
type Activity={controller:AbortController;key:string;resourceId?:string;kind:'verify'|'save'|'feedback'|'remove'|'private'}
const languageLabels={zh:'中文',en:'英语'}
const feeLabels={free:'免费',paid:'付费',mixed:'部分免费'}
const difficultyLabels={beginner:'入门',intermediate:'进阶',advanced:'高级'}
const preLabels={none:'无前置要求',met:'前置已具备',gap:'有待补前置',unknown:'前置状态未知'}
const feedbackLabels:Record<ResourceFeedback,string>={useful:'有帮助','not-useful':'不适用',consulted:'已参考'}
const purposes:Record<string,string>={exam:'考试',practice:'实践',knowledge:'知识',ability:'能力',explore:'探索',exploration:'探索'}
const gapStates:Record<string,string>={unconfigured:'未约定条件',pending:'待取得证据',met:'已达标','not-met':'尚未达标','needs-evidence':'依据待补证',unverified:'待核验',missing:'待补证',unavailable:'依据不可用'}
const checkStates:Record<E2Check['status'],string>={unchecked:'尚未核验链接',reachable:'上次检查时可访问',invalid:'链接失效',unverified:'未能核验链接'}
const textError=(error:unknown)=>error instanceof E2ResourceError?error.message:'暂时无法读取资料。请重试。'
const formatCheck=(check:E2Check)=>check.checkedAt?new Intl.DateTimeFormat('zh-CN',{dateStyle:'medium',timeStyle:'short',hour12:false}).format(new Date(check.checkedAt)):'暂无'
const uncertain:E2Check={status:'unverified',checkedAt:null,httpStatus:null,reason:null}

export function E2ResourcePanel(props:E2ResourcePanelProps){
 const {path,workspaceId,profileInstanceId,knowledgeId,noteId,goalId}=props
 return <ScopedPanel key={JSON.stringify([path,workspaceId,profileInstanceId,knowledgeId,noteId,goalId])} {...props}/>
}
function ScopedPanel({path,token,workspaceId,profileInstanceId,knowledgeId,noteId,goalId,onOpenAssessment,onReadNote,onOpenPrivateResources}:E2ResourcePanelProps){
 const [open,setOpen]=useState(false),[drill,drillTo]=useState<Target>(),[filters,setFilters]=useState<E2Filters>({})
 const [snapshot,setSnapshot]=useState<Snapshot>(),[reload,setReload]=useState(0)
 const [activity,setActivity]=useState<Activity>(),[notice,setNotice]=useState<{key:string;text:string;error?:boolean}>()
 const [privateInput,setPrivate]=useState({title:'',url:''})
 const [feedback,setFeedback]=useState<Record<string,ResourceFeedback|''>>({})
 const [shownDefinitions,showDefinitions]=useState<string[]>([])
 const disclosure=useRef<HTMLDetailsElement>(null),summary=useRef<HTMLElement>(null),activeMutation=useRef<Activity|null>(null)
 const target=drill??{knowledgeId,noteId,goalId}
 const queryKey=JSON.stringify([target.knowledgeId,target.noteId,target.goalId,filters])
 const view=snapshot?.key===queryKey?snapshot:undefined,data=view?.data
 const busy=activity?.key===queryKey&&!activity.controller.signal.aborted
 const status=notice?.key===queryKey?notice:undefined
 const access:E2Access={path,token,workspaceId,profileInstanceId,...target}

 useEffect(()=>{
  if(!open)return
  const controller=new AbortController()
  setSnapshot({key:queryKey})
  void recommendE2({...access,signal:controller.signal},filters).then(data=>{
   if(!controller.signal.aborted)setSnapshot({key:queryKey,data})
  }).catch(error=>{if(!controller.signal.aborted)setSnapshot({key:queryKey,error:textError(error)})})
  return()=>controller.abort()
 },[open,path,token,workspaceId,profileInstanceId,queryKey,reload])
 useEffect(()=>()=>{const current=activeMutation.current;if(current){current.controller.abort();activeMutation.current=null}},[open,queryKey,token])

 function pickFilter<T extends keyof E2Filters>(key:T,value:E2Filters[T]|''){
  setNotice(undefined)
  setFilters(previous=>{const next={...previous};if(value)next[key]=value;else delete next[key];return next})
 }
 function continueHere(){
  if(disclosure.current)disclosure.current.open=false
  setOpen(false)
  summary.current?.focus()
 }
 function findPrerequisite(item:E2Prerequisite){
  if(busy)return
  setNotice(undefined)
  setFeedback({})
  setPrivate({title:'',url:''})
  drillTo(item.knowledgeId===knowledgeId?undefined:{knowledgeId:item.knowledgeId,noteId:item.noteId})
  setFilters({})
 }
 function restoreFocusTarget(){
  drillTo(undefined);setFilters({});setNotice(undefined);setFeedback({});setPrivate({title:'',url:''})
 }
 function refresh(){
  setNotice(undefined)
  setReload(n=>n+1)
 }
 function assess(item:Pick<E2Prerequisite,'knowledgeId'|'taskId'|'criterionIndex'>){
  onOpenAssessment?.({knowledgeId:item.knowledgeId,...(item.taskId?{taskId:item.taskId}:{}),...(item.criterionIndex!=null?{criterionIndex:item.criterionIndex}:{})})
 }
 function patchItem(key:string,updated:E2Resource){
  setSnapshot(old=>{
   if(old?.key!==key||!old.data)return old
   const items=old.data.items.flatMap(item=>item.id!==updated.id?[item]:updated.kind==='private-link'&&!updated.saved?[]:[updated])
   const saved=old.data.saved.filter(item=>item.id!==updated.id)
   if(updated.saved)saved.unshift(updated)
   return {...old,data:{...old.data,items,saved}}
  })
 }
 function patchCheck(key:string,resourceId:string,linkCheck:E2Check){
  setSnapshot(old=>{
   if(old?.key!==key||!old.data)return old
   const update=(items:E2Resource[])=>items.map(item=>item.id===resourceId?{...item,linkCheck}:item)
   return {...old,data:{...old.data,items:update(old.data.items),saved:update(old.data.saved)}}
  })
 }
 async function act(kind:Activity['kind'],item?:E2Resource,selected?:ResourceFeedback|''){
  if(!open||!data||activeMutation.current)return
  const controller=new AbortController(),itemId=item?.id
  const marker={controller,key:queryKey,resourceId:itemId,kind}
  activeMutation.current=marker;setActivity(marker);setNotice(undefined)
  const current=()=>activeMutation.current===marker&&!controller.signal.aborted
  const scoped={...access,workspaceId:data.workspaceId,profileInstanceId:data.profileInstanceId,signal:controller.signal}
  try{
   if(kind==='verify'&&itemId){
    const result=await verifyE2Resource(scoped,itemId)
    if(current()){patchCheck(marker.key,itemId,result);setNotice({key:marker.key,text:checkStates[result.status]+'。'} )}
   }else{
    const resource=kind==='private'?await saveE2PrivateLink(scoped,privateInput):!item?null:
     kind==='save'?await saveE2Resource(scoped,item):kind==='remove'?await removeE2Resource(scoped,item):await feedbackE2Resource(scoped,item,selected||null)
    if(resource&&current()){
     patchItem(marker.key,resource)
     setFeedback(old=>{const next={...old};delete next[resource.id];return next})
     if(kind==='private')setPrivate({title:'',url:''})
     setNotice({key:marker.key,text:kind==='private'||kind==='save'?'已关联到此知识点。':kind==='remove'?'已解除资料关联。':'已记录资料反馈。'})
    }
   }
  }catch(error){
   if(current()){
    if(kind==='verify'&&itemId)patchCheck(marker.key,itemId,uncertain)
    setNotice({key:marker.key,text:textError(error),error:true})
   }
  }finally{
   if(activeMutation.current===marker){activeMutation.current=null;setActivity(undefined)}
  }
 }
 function readDefinition(item:E2Prerequisite){
  if(item.definition){showDefinitions(old=>old.includes(item.knowledgeId)?old.filter(k=>k!==item.knowledgeId):[...old,item.knowledgeId]);return}
  onReadNote?.(item.noteId,item.knowledgeId)
 }
 function gapRow(gap:E2Gap){
  return <li key={gap.conditionId} data-e2-gap={gap.conditionId}>
   <span>{gap.label} · {gapStates[gap.status]??'查看关联证据'}</span>
   {onOpenAssessment&&<button type="button" onClick={()=>assess(gap)}>查看核验证据</button>}
  </li>
 }
 function preRow(item:E2Prerequisite){
  const canRead=item.actions.definition&&(item.definition||onReadNote),link=item.actions.definition&&!canRead?stableNoteHref(data?.workspaceId,item.noteId):undefined
  return <li key={item.knowledgeId} data-e2-prerequisite={item.knowledgeId}>
   <strong>{item.title}</strong><span className="e2-muted"> · {item.state==='met'?'已有核验':'尚缺独立核验证据'}</span>
   {item.state==='gap'&&<div className="e2-actions">
    {item.actions.continue&&<button type="button" onClick={continueHere}>继续当前评估</button>}
    {canRead&&<button type="button" aria-expanded={item.definition?shownDefinitions.includes(item.knowledgeId):undefined} onClick={()=>readDefinition(item)}>查定义 / 原始来源</button>}
    {link&&<a href={link} target="_blank" rel="noopener noreferrer">查定义 / 原始来源</a>}
    {item.actions.resources&&<button type="button" disabled={busy||item.knowledgeId===target.knowledgeId} onClick={()=>findPrerequisite(item)}>找前置资料</button>}
    {item.actions.verify&&onOpenAssessment&&<button type="button" onClick={()=>assess(item)}>前往前置核验</button>}
   </div>}
   {item.definition&&shownDefinitions.includes(item.knowledgeId)&&<p>{item.definition}</p>}
  </li>
 }
 function card(item:E2Resource){
  return <ResourceCard key={item.id} item={item} busy={busy} checking={busy&&activity.resourceId===item.id&&activity.kind==='verify'}
   feedback={feedback[item.id]??item.feedback??''} onFeedback={value=>setFeedback(old=>({...old,[item.id]:value}))}
   onVerify={()=>void act('verify',item)} onSave={()=>void act('save',item)} onRemove={()=>void act('remove',item)}
   onSaveFeedback={value=>void act('feedback',item,value)}
   onOpenPrivate={onOpenPrivateResources&&data?()=>onOpenPrivateResources(data.context.noteId):undefined}/>
 }
 const unsaved=data?.items.filter(item=>!item.saved&&!data.saved.some(saved=>saved.id===item.id))??[]
 return <details className="e2-resources" ref={disclosure} data-testid="e2-resource-panel" data-e2-knowledge={target.knowledgeId} onToggle={event=>setOpen(event.currentTarget.open)}>
  <summary ref={summary}>外部资源与前置缺口</summary>
  {open&&<div className="e2-content">
   <p className="e2-muted">学习在外部完成。查询、核验链接或收藏资料不会提交学习证据，也不改变成绩与掌握状态。</p>
   {drill&&<div><button type="button" disabled={busy} onClick={restoreFocusTarget}>返回当前知识的资源</button></div>}
   <fieldset className="e2-filters" disabled={busy}>
    <legend>筛选推荐资料</legend>
    <label>语言<select value={filters.language??''} onChange={e=>pickFilter('language',e.target.value as E2Filters['language']|'')}><option value="">全部</option><Options labels={languageLabels}/></select></label>
    <label>费用<select value={filters.fee??''} onChange={e=>pickFilter('fee',e.target.value as E2Filters['fee']|'')}><option value="">全部</option><Options labels={feeLabels}/></select></label>
    <label>难度<select value={filters.difficulty??''} onChange={e=>pickFilter('difficulty',e.target.value as E2Filters['difficulty']|'')}><option value="">全部</option><Options labels={difficultyLabels}/></select></label>
    <label>前置要求<select value={filters.prerequisite??''} onChange={e=>pickFilter('prerequisite',e.target.value as E2Filters['prerequisite']|'')}><option value="">全部</option><Options labels={preLabels}/></select></label>
    {Object.keys(filters).length>0&&<button type="button" onClick={()=>{setNotice(undefined);setFilters({})}}>重置筛选</button>}
   </fieldset>
   {!data&&(view?.error?<p role="alert" className="e2-error">{view.error} <button type="button" onClick={refresh}>重新读取</button></p>:<p role="status">正在读取当前知识点的资料和前置要求…</p>)}
   {status&&<p role={status.error?'alert':'status'} className={status.error?'e2-error':undefined}>{status.text}{status.error&&<button type="button" disabled={busy} onClick={refresh}>重新读取</button>}</p>}
   {data&&<>
    <div className="e2-target"><strong>{data.context.title}</strong>{data.context.purposes.length>0&&<span className="e2-muted"> · 学习目的：{data.context.purposes.map(p=>purposes[p]??p).join('、')}</span>}</div>
    {(data.context.gaps.length>0||data.context.prerequisites.length>0)&&<section aria-label="真实前置项及证据缺口" className="e2-gaps">
     {data.context.prerequisites.length>0&&<><h3>前置知识</h3><ul>{data.context.prerequisites.map(preRow)}</ul></>}
     {data.context.gaps.length>0&&<><h3>当前目标的证据缺口</h3><ul>{data.context.gaps.map(gapRow)}</ul></>}
    </section>}
    <section aria-label="推荐外部资料"><h3>推荐外部资料</h3>{unsaved.length===0?<p>没有匹配当前目标和筛选条件的未关联资料。</p>:unsaved.map(card)}</section>
    <section aria-label="当前知识已关联资料"><h3>已关联到当前知识</h3>{data.saved.length===0?<p className="e2-muted">尚未关联资料。</p>:data.saved.map(card)}
     <details className="e2-private"><summary>关联私人链接</summary>
      <p className="e2-muted">仅保存到当前知识点。不会自动访问链接或发送笔记。</p>
      <div className="e2-private-inputs">
       <label>私人资料名称<input value={privateInput.title} maxLength={160} onChange={e=>setPrivate(old=>({...old,title:e.target.value}))}/></label>
       <label>私人资料链接<input type="url" value={privateInput.url} maxLength={1000} onChange={e=>setPrivate(old=>({...old,url:e.target.value}))}/></label>
      </div>
      <button type="button" disabled={busy||!privateInput.title.trim()||!publicE2Href(privateInput.url.trim())} onClick={()=>void act('private')}>保存并关联私人链接</button>
     </details>
    </section>
   </>}
  </div>}
 </details>
}
function Options({labels}:{labels:Record<string,string>}){
 return <>{Object.entries(labels).map(([value,label])=><option key={value} value={value}>{label}</option>)}</>
}
type ResourceCardProps={item:E2Resource;busy:boolean;checking:boolean;feedback:ResourceFeedback|'';onFeedback:(v:ResourceFeedback|'')=>void;
 onVerify:()=>void;onSave:()=>void;onRemove:()=>void;onSaveFeedback:(v:ResourceFeedback|'')=>void;onOpenPrivate?:()=>void}
function ResourceCard({item,busy,checking,feedback,onFeedback,onVerify,onSave,onRemove,onSaveFeedback,onOpenPrivate}:ResourceCardProps){
 const link=publicE2Href(item.url),status=item.linkCheck
 const kind=item.kind==='catalog'?undefined:item.kind==='private-link'?'私人链接':'本地资料'
 return <article className="e2-resource" data-resource-id={item.id} data-link-status={status.status}>
  <h4>{item.title}</h4>
  <p className="e2-muted">来源：{item.provider||'未标注'}{item.site?' · '+item.site:''}{kind?' · '+kind:''}{item.chapter?' · '+item.chapter:''}</p>
  {(item.language||item.fee||item.difficulty)&&<p>{item.language?languageLabels[item.language]:'语言未标注'} · {item.fee?feeLabels[item.fee]:'费用未标注'} · {item.difficulty?difficultyLabels[item.difficulty]:'难度未标注'}</p>}
  {item.prerequisite&&<p>前置：{preLabels[item.prerequisite.state]}{item.prerequisite.label?' · '+item.prerequisite.label:''}</p>}
  {item.reason&&<p>推荐依据：{item.reason}</p>}
  {item.kind!=='private-file'&&<p className="e2-check" aria-live="polite">{checking?'正在核验链接…':checkStates[status.status]}
   <span> · 核验时间：{status.checkedAt?<time dateTime={status.checkedAt}>{formatCheck(status)}</time>:'暂无'}</span>
   {status.httpStatus&&<span> · HTTP {status.httpStatus}</span>}
  </p>}
  <div className="e2-actions">
   {link&&<><a href={link} target="_blank" rel="noopener noreferrer" className={status.status==='invalid'?'e2-invalid-link':undefined}>{status.status==='invalid'?'打开失效外链（可选）':'在外部打开'}</a><button type="button" disabled={busy} onClick={onVerify}>核验链接</button></>}
   {item.kind==='private-file'&&onOpenPrivate&&<button type="button" onClick={onOpenPrivate}>查看此知识点的原始附件</button>}
   {item.kind!=='private-file'&&!item.saved&&<button type="button" disabled={busy} onClick={onSave}>关联到此知识点</button>}
   {item.kind!=='private-file'&&item.saved&&<button type="button" disabled={busy} onClick={onRemove}>解除资料关联</button>}
  </div>
  {item.kind!=='private-file'&&item.saved&&<div className="e2-feedback">
   <label>资料反馈<select disabled={busy} value={feedback} onChange={event=>onFeedback(event.target.value as ResourceFeedback|'')}><option value="">未反馈</option><Options labels={feedbackLabels}/></select></label>
   <button type="button" disabled={busy||feedback===(item.feedback??'')} onClick={()=>onSaveFeedback(feedback)}>保存资料反馈</button>
  </div>}
 </article>
}
