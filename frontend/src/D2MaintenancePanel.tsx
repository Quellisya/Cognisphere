import {useEffect,useRef,useState,type FormEvent} from 'react'
import {GuideSuggestions} from './V2RGuideSuggestions'
import type {C3EvidenceSource} from './C3EvidenceReader'
import {
 D2MaintenanceError,readD2State,startD2Scan,changeD2Scan,saveD2Settings,readD2Suggestions,
 changeD2Suggestion,previewD2Suggestion,sourceD2Evidence,
 type D2Access,type D2State,type D2Job,type D2JobStatus,type D2ScanMode,type D2Settings,type D2SettingsInput,type D2SuggestionDraft,
 type D2Suggestion,type D2SourceState,type D2SuggestionStatus,type D2SuggestionPage,type D2MaintenanceTarget
} from './D2MaintenanceClient'
import './d2-maintenance.css'

export type D2MaintenanceProps={
 path:string;token:string;workspaceIdentity:string;visible?:boolean;target?:D2MaintenanceTarget
 refreshRevision?:number;onOpenEvidence?:(noteId:string,source:C3EvidenceSource)=>void
 onOpenApproval?:(proposalId:string)=>void;onOpenHistory?:(changeId:string)=>void;onChanged?:()=>void
}
const scanStatus:Record<D2JobStatus,string>={indexing:'建立扫描目录',running:'巡检中',paused:'已暂停',cancelled:'已取消',
 completed:'已完成',failed:'任务失败'}
const statusLabels:Record<D2SuggestionStatus,string>={pending:'待处理',snoozed:'已暂缓',ignored:'已忽略',expired:'依据已失效',reviewed:'已通过正式审批'}
const kindLabels:Record<string,string>={orphan:'孤立知识','prerequisite-gap':'前置缺口','same-name':'同名待区分','missing-reference':'断链待检查',isolated:'孤立知识',missing_prerequisite:'前置缺口',duplicate:'可能重复',ambiguous:'同名待区分',
 relation:'关系候选',evidence:'依据复核',cross_domain:'跨领域候选','cross-domain-reference':'跨领域候选','evidence-review':'依据复核',broken_link:'断链待检查'}
const independentLabel:Record<string,string>={independent:'独立验证',original:'原始来源',derivative:'转引或衍生',derived:'转引或衍生',
 unknown:'独立性未知',pending:'待核验',withdrawn:'已撤回',invalid:'已失效'}
const tabs=[{id:'scan',name:'巡检任务'},{id:'suggestions',name:'统一建议'}] as const
const metric=(v:unknown)=>typeof v==='number'&&Number.isFinite(v)?v.toLocaleString('zh-CN'):'未报告'
const stamp=(value:unknown)=>typeof value==='string'&&value?value:typeof value==='number'&&Number.isFinite(value)?new Date(value<1e12?value*1000:value).toLocaleString('zh-CN'):'未报告'
const noticeFor=(error:unknown)=>error instanceof D2MaintenanceError&&error.status===409?'当前版本已变化，旧操作没有被执行。'+error.message:error instanceof Error?error.message:'未取得实际维护结果。'
const running=(job?:D2Job|null)=>!!job&&['indexing','running'].includes(job.status)
function safeText(value:unknown){return typeof value==='string'?value:value&&typeof value==='object'?
 ['id','knowledgeId','noteId','reason','message','status'].flatMap(key=>typeof (value as Record<string,unknown>)[key]==='string'?[String((value as Record<string,unknown>)[key])]:[]).join(' · '):''}
function SettingsForm({settings,locked,onSave}:{settings:D2Settings;locked:boolean;onSave:(revision:number,value:D2SettingsInput)=>void}){
 const [enabled,setEnabled]=useState(settings.autoEnabled)
 const [period,setPeriod]=useState(String(settings.periodMinutes??''))
 const [batch,setBatch]=useState(String(settings.batchSize??''))
 const [maxItems,setMaxItems]=useState(String(settings.maxItemsPerRun??''))
 const values={autoEnabled:enabled,periodMinutes:Number(period),batchSize:Number(batch),maxItemsPerRun:Number(maxItems)}
 const valid=[period,batch,maxItems].every(v=>v.trim()!==''&&Number.isSafeInteger(Number(v))&&Number(v)>0)
 const changed=enabled!==settings.autoEnabled||values.periodMinutes!==settings.periodMinutes||values.batchSize!==settings.batchSize||values.maxItemsPerRun!==settings.maxItemsPerRun
 function save(event:FormEvent){event.preventDefault();if(!locked&&valid&&changed)onSave(settings.revision,values)}
 return <form onSubmit={save} className="d2-settings-form">
  <label className="d2-check"><input type="checkbox" checked={enabled} disabled={locked} onChange={e=>setEnabled(e.currentTarget.checked)}/>允许空闲时执行本地增量检查</label>
  <div className="d2-two"><label>检查间隔（分钟）<input type="number" min={1} step={1} value={period} disabled={locked} onChange={e=>setPeriod(e.currentTarget.value)}/></label>
   <label>每批节点上限<input type="number" min={1} step={1} value={batch} disabled={locked} onChange={e=>setBatch(e.currentTarget.value)}/></label></div>
  <label>单次最多处理节点<input type="number" min={1} step={1} value={maxItems} disabled={locked} onChange={e=>setMaxItems(e.currentTarget.value)}/></label>
  <small>设置仅针对本地结构巡检，不授权在线语义分析或背景付费调用。保存之前不会调整巡检。</small>
  <button type="submit" disabled={locked||!valid||!changed}>保存本地巡检设置</button>
 </form>
}
function JobView({job,locked,onAction}:{job:D2Job;locked:boolean;onAction:(action:'pause'|'resume'|'cancel')=>void}){
 const [confirm,showConfirm]=useState(false)
 useEffect(()=>showConfirm(false),[job.id,job.status])
 const counts=job,done=job.processed
 return <article className="d2-job" data-d2-job-id={job.id} data-d2-job-version={job.revision} aria-label="实际巡检进度">
  <header className="d2-item-head"><div><small>{job.mode==='full'?'全图检查':'受影响邻域 · 增量检查'}</small><h3>{scanStatus[job.status]??job.status}</h3></div><span className="d2-badge">{job.status==='completed'?'任务结束':'真实任务'}</span></header>
  <div className="d2-progress-line"><strong>{metric(done)} / {counts.total===null?'目录统计中':metric(counts.total)}</strong><span>已处理节点</span></div>
  {typeof counts.total==='number'&&counts.total>0&&<progress value={done} max={counts.total} aria-label="已处理节点占总数"/>}
  <dl className="d2-metrics"><div><dt>已扫描</dt><dd>{metric(counts.scanned)}</dd></div><div><dt>失败</dt><dd>{metric(counts.failed)}</dd></div><div><dt>跳过</dt><dd>{metric(counts.skipped)}</dd></div></dl>
  <p className="d2-muted">统计按固定扫描目录对账；发现的建议数量不代表掌握或建设进度。</p>
  {job.reason&&<p>{job.reason}</p>}
  {job.status==='paused'&&<p role="status">恢复前需再次校验当前工作区、来源版本及预算。</p>}
  <div className="d2-actions">
   {running(job)&&<button type="button" disabled={locked} onClick={()=>onAction('pause')}>暂停巡检</button>}
   {['paused','failed'].includes(job.status)&&<button type="button" className="cg-primary" disabled={locked} onClick={()=>onAction('resume')}>重新校验并继续</button>}
   {(running(job)||['paused','failed'].includes(job.status))&&<button type="button" disabled={locked} onClick={()=>showConfirm(true)}>取消巡检</button>}
  </div>
  {confirm&&<div className="d2-confirm"><p>停止未完成的扫描，不删除已记录的建议和正式历史。</p><button type="button" disabled={locked} onClick={()=>{showConfirm(false);onAction('cancel')}}>确认取消巡检</button><button type="button" onClick={()=>showConfirm(false)}>继续保留任务</button></div>}
  <details><summary>检查点、范围与实际用量</summary><dl className="d2-detail">
   <div><dt>任务 ID</dt><dd><code>{job.id}</code></dd></div><div><dt>固定目录版本</dt><dd>{job.worksetRevision??'目录尚未完成'}</dd></div>
   <div><dt>实际游标</dt><dd>{job.cursor??'尚未报告'}</dd></div><div><dt>检查点版本 / 执行世代</dt><dd>{metric(job.revision)} / {metric(job.generation)}</dd></div>
   <div><dt>更新时间</dt><dd>{stamp(job.updatedAt)}</dd></div>
   <div><dt>每批预算（节点）</dt><dd>{metric(job.batchSize)}</dd></div><div><dt>实际模型调用</dt><dd>{metric(job.modelCalls)}</dd></div>
   <div><dt>单次预算（节点） / 本轮已处理</dt><dd>{metric(job.maxItems)} / {metric(job.runProcessed)}</dd></div><div><dt>未访问 / 待处理</dt><dd>{metric(job.unvisited)} / {metric(job.pending)}</dd></div>
  </dl>
   {!!job.affectedIds?.length&&<details><summary>受影响对象（显示 {job.affectedIds.length}{job.affectedTruncated?' / '+metric(job.total):''}）</summary><ul>{job.affectedIds.map(id=><li key={id}><code>{id}</code>{job.affectedReasons?.[id]&&<small>{Array.isArray(job.affectedReasons[id])?(job.affectedReasons[id] as string[]).join('；'):job.affectedReasons[id]}</small>}</li>)}</ul></details>}
   {!!job.failures?.length&&<details><summary>失败详情（显示 {job.failures.length} / {job.failed}）</summary><ul>{job.failures.map((f,i)=><li key={i}>{safeText(f)||'服务未提供详细原因'}</li>)}</ul></details>}
   {!!job.skippedReasons?.length&&<details><summary>跳过详情（显示 {job.skippedReasons.length} / {job.skipped}）</summary><ul>{job.skippedReasons.map((f,i)=><li key={i}>{safeText(f)||'服务未提供详细原因'}</li>)}</ul></details>}
  </details>
 </article>
}
function ClaimEvidence({suggestion,locked,onEvidence}:{suggestion:D2Suggestion;locked:boolean;onEvidence?:D2MaintenanceProps['onOpenEvidence']}){
 const details=suggestion.details
 if(suggestion.kind!=='evidence-review'||!details)return null
 function statusOf(proof:D2SourceState){
  if(proof.withdrawn)return '已撤回'
  if(proof.valid===false)return '当前失效'
  if(proof.method==='derivative')return '转引或衍生 · 不独立'
  if(proof.valid&&proof.independent)return '有效独立验证'
  return '未证明独立性'
 }
 return <section className="d2-evidence" aria-label="当前结论的证据复核">
  <strong>此结论及适用条件的核验记录</strong>
  {suggestion.relationId&&<small>原关系 ID · {suggestion.relationId}</small>}
  {typeof details.claimSupported==='boolean'&&<p>{details.claimSupported?'当前记录存在支持':'当前缺少足够独立支持，需复核'}</p>}
  <small>独立支持（当前记录） {metric(details.independentSupport)} · 不可读来源 {metric(details.unavailableSources)} · 其余未展开 {metric(details.omittedSources)}</small>
  {details.sourceStates?.map((proof,i)=>{
   const source=proof.noteId&&proof.sourceVersion&&typeof proof.offset==='number'&&typeof proof.length==='number'?
    sourceD2Evidence({noteId:proof.noteId,sourceVersion:proof.sourceVersion,offset:proof.offset,length:proof.length}):undefined
   return <div key={proof.proofId??i} className="d2-source-state" data-d2-proof-id={proof.proofId}>
    <strong>{statusOf(proof)}</strong><small>依据 · {proof.noteId??'未报告'} · {proof.stance==='support'?'支持':proof.stance==='contradict'?'反证':'立场未报告'}</small>
    {proof.originIds?.length?<small>记录的原始出处指针 · {proof.originIds.join('、')}</small>:null}
    {source&&onEvidence&&<button type="button" disabled={locked} onClick={()=>onEvidence(proof.noteId!,source)}>核对原始版本（不恢复）</button>}
   </div>
  })}
 </section>
}
function SuggestionDetail({suggestion,locked,onState,onPreview,onEvidence,onHistory,onBack}:{suggestion:D2Suggestion;locked:boolean;
 onState:(value:D2Suggestion,action:'ignore'|'snooze'|'restore')=>void
 onPreview?:(value:D2Suggestion,draft:D2SuggestionDraft)=>void
 onEvidence?:D2MaintenanceProps['onOpenEvidence'];onHistory?:D2MaintenanceProps['onOpenHistory'];onBack:()=>void}){
 const [edit,setEdit]=useState(false),[claim,setClaim]=useState(suggestion.claim),[conditions,setConditions]=useState(suggestion.conditions)
 const [relationKind,setRelationKind]=useState<D2SuggestionDraft['relationKind']|''>(''),[sourceIndex,setSourceIndex]=useState(''),[confirmOriginal,setConfirmOriginal]=useState(false)
 const chosen=sourceIndex===''?undefined:suggestion.evidence[Number(sourceIndex)],anchor=chosen?sourceD2Evidence(chosen):undefined
 const cross=suggestion.kind==='cross-domain-reference',canEvidenceReview=suggestion.kind==='evidence-review'
 useEffect(()=>setConfirmOriginal(false),[sourceIndex,relationKind,claim,conditions])
 const live=suggestion.status==='pending',receipt=suggestion.changeId??suggestion.receipt?.changeId
 return <article className="d2-suggestion-detail" data-suggestion-id={suggestion.id} data-suggestion-revision={suggestion.revision}>
  <button type="button" className="d2-link" onClick={onBack}>返回建议目录</button>
  <div className="d2-item-head"><div><small>{kindLabels[suggestion.kind]??suggestion.kind}</small><h3>{suggestion.claim}</h3></div><span className="d2-badge" data-status={suggestion.status}>{statusLabels[suggestion.status]}</span></div>
  {suggestion.reason&&<p>{suggestion.reason}</p>}
  <p><strong>适用条件</strong> · {suggestion.conditions||'尚未界定'}</p>
  <small>建议 ID · <code>{suggestion.id}</code> · 版本 {suggestion.revision}{suggestion.status==='snoozed'&&suggestion.snoozeUntil?' · 暂缓至 '+stamp(suggestion.snoozeUntil):''}</small>
  {!!suggestion.endpoints.length&&<dl className="d2-detail"><div><dt>相关知识</dt><dd>{suggestion.endpoints.map((point,i)=><span key={i} className="d2-endpoint">{point.title||point.knowledgeId||point.noteId||'待定位'}<small>{point.knowledgeId??point.noteId??'无正式身份'}</small></span>)}</dd></div></dl>}
  <details open={false}><summary>原始依据与独立性（{suggestion.evidence.length}）</summary>
   <p>一个原始来源的转引不增加独立验证次数。这里仅核对引用版本和片段，不从旧快照恢复已删除正文。</p>
   {!suggestion.evidence.length&&<p>当前没有可追溯的片段；不能把缺失来源当作已证实。</p>}
   {suggestion.evidence.map((ref,i)=>{
    const source=sourceD2Evidence(ref)
    return <section key={ref.noteId+'-'+ref.sourceVersion+'-'+i} className="d2-evidence" data-d2-evidence-id={ref.noteId}>
     <strong>{independentLabel[ref.independence??'unknown']??'独立性未报告'}</strong><small>原件 · {ref.noteId}</small>
     <small>版本 {ref.sourceVersion||'未记录'} · {source?'字符 '+source.offset+'–'+(source.offset+source.length-1):'片段待定位'}</small>
     {ref.reason&&<p>{ref.reason}</p>}
     {onEvidence&&source&&ref.canRead!==false&&<button type="button" disabled={locked} onClick={()=>onEvidence(ref.noteId,source)}>读取此原始依据</button>}
     {ref.canRead===false&&<small>当前权限不允许读取。</small>}
    </section>
   })}
  </details>
  <ClaimEvidence suggestion={suggestion} locked={locked} onEvidence={onEvidence}/>
  {!!suggestion.blocking.length&&<section className="d2-confirm"><strong>待解决条件</strong><ul>{suggestion.blocking.map((reason,i)=><li key={i}>{reason}</li>)}</ul></section>}
  {!live&&<p className="d2-muted">此状态不会提示新的采纳操作，也不会写入正式知识。</p>}
  {receipt&&<div><small>实际正式变更回执 · {receipt}</small>{onHistory&&<button type="button" disabled={locked} onClick={()=>onHistory(receipt)}>查看变更历史与撤销入口</button>}</div>}
  {live&&(cross||canEvidenceReview)&&suggestion.canPreview&&onPreview&&<details open={edit} onToggle={event=>setEdit(event.currentTarget.open)}><summary>修订结论、检查正式变更</summary>
   <label>具体结论<textarea disabled={locked} value={claim} maxLength={2000} onChange={e=>setClaim(e.currentTarget.value)}/></label>
   <label>适用条件<textarea disabled={locked} value={conditions} maxLength={2000} onChange={e=>setConditions(e.currentTarget.value)}/></label>
   {cross&&<label>拟议关系类型<select value={relationKind} disabled={locked} onChange={e=>setRelationKind(e.currentTarget.value as D2SuggestionDraft['relationKind']|'')}><option value="">选择关系类型</option>{['依赖','应用','对比'].map(kind=><option key={kind} value={kind}>{kind}</option>)}</select></label>}
   <label>明确选用的原始片段<select value={sourceIndex} disabled={locked} onChange={e=>setSourceIndex(e.currentTarget.value)}><option value="">选择一项可追溯片段</option>{suggestion.evidence.map((ref,i)=>sourceD2Evidence(ref)&&ref.canRead!==false&&!['derivative','derived','withdrawn','invalid'].includes(ref.independence??'unknown')?<option key={i} value={i}>{ref.noteId} · {independentLabel[ref.independence??'unknown']??'独立性未知'} · {ref.offset}–{ref.offset+ref.length-1}</option>:null)}</select></label>
   <p>这里修改的是候选预览，不改个人笔记。一次转引不代表独立证据；正式关系必须进入原有差异预览，由你逐项确认。</p>
   <label className="d2-check"><input type="checkbox" checked={confirmOriginal} disabled={locked||!anchor} onChange={e=>setConfirmOriginal(e.currentTarget.checked)}/>我已核对所选片段是该结论的当前原始依据，而非转引或 AI 生成内容。</label>
   <button type="button" className="cg-primary" disabled={locked||!claim.trim()||!conditions.trim()||cross&&!relationKind||!chosen||!anchor||!confirmOriginal||!suggestion.canPreview} onClick={()=>{if((!cross||relationKind)&&chosen&&anchor&&confirmOriginal)onPreview(suggestion,{claim:claim.trim(),conditions:conditions.trim(),...(cross&&relationKind?{relationKind}:{}),noteId:chosen.noteId,sourceVersion:anchor.version,offset:anchor.offset,length:anchor.length,confirmOriginal:true})}}>预览正式变更</button>
  </details>}
  <div className="d2-actions">
   {live&&<><button type="button" disabled={locked} onClick={()=>onState(suggestion,'snooze')}>暂缓</button><button type="button" disabled={locked} onClick={()=>onState(suggestion,'ignore')}>忽略此版本</button></>}
   {['snoozed','ignored'].includes(suggestion.status)&&<button type="button" disabled={locked} onClick={()=>onState(suggestion,'restore')}>恢复待处理</button>}
  </div>
 </article>
}
export function D2MaintenancePanel(props:D2MaintenanceProps){
 return <D2Instance key={JSON.stringify([props.path,props.workspaceIdentity])} {...props}/>
}
function D2Instance({path,token,visible=true,target,refreshRevision=0,onOpenEvidence,onOpenApproval,onOpenHistory,onChanged}:D2MaintenanceProps){
 const [tab,setTab]=useState<'scan'|'suggestions'>(target?.tab??(target?.suggestionId?'suggestions':'scan'))
 const [jobId,setJobId]=useState(target?.jobId),[selected,setSelected]=useState(target?.suggestionId)
 const [status,setStatus]=useState<D2SuggestionStatus>('pending'),[cursors,setCursors]=useState<string[]>([])
 const [state,setState]=useState<D2State>(),[page,setPage]=useState<D2SuggestionPage>(),[current,setCurrent]=useState<D2Suggestion>()
 const [fresh,setFresh]=useState(false),[loading,setLoading]=useState(true),[error,setError]=useState(''),[notice,setNotice]=useState('')
 const [busy,setBusy]=useState(''),[reload,bump]=useState(0),[manualOpen,setManualOpen]=useState(false)
 const actionRef=useRef<AbortController|null>(null),readRef=useRef<AbortController|null>(null)
 const requestKey=useRef<{mode:D2ScanMode;key:string}|undefined>(undefined),targetRef=useRef(target),visibleRef=useRef(visible),workspaceRef=useRef<string|undefined>(undefined)
 visibleRef.current=visible
 const context:D2Access={path,token}
 const cursor=cursors.at(-1)
 useEffect(()=>{if(targetRef.current!==target){targetRef.current=target;if(target?.tab||target?.suggestionId)setTab(target.tab??'suggestions');setSelected(target?.suggestionId);setJobId(target?.jobId);setCursors([])}},
  [target?.tab,target?.suggestionId,target?.jobId])
 useEffect(()=>{
  if(!visible){setFresh(false);setLoading(false);return}
  const controller=new AbortController();readRef.current?.abort();readRef.current=controller
  let timer:ReturnType<typeof setTimeout>|undefined
  function schedule(next:D2State){if(!controller.signal.aborted&&running(next.activeJob??next.jobs.find(running)))timer=setTimeout(()=>void load(false),1200)}
  async function load(initial:boolean){
   if(controller.signal.aborted||!visibleRef.current||actionRef.current)return
   if(initial){setLoading(true);setFresh(false);setError('')}
   try{
    const access={...context,signal:controller.signal}
    const next=await readD2State(access)
    const suggestions=tab==='suggestions'?await readD2Suggestions(access,selected?{id:selected,limit:1}:{status,cursor,limit:24}):undefined
    if(controller.signal.aborted||!visibleRef.current||actionRef.current)return
    if(workspaceRef.current&&workspaceRef.current!==next.workspaceId){setState(undefined);setFresh(false);throw Error('工作区身份已变化，请返回工作台后重新打开维护中心。')}
    workspaceRef.current=next.workspaceId;setState(next)
    if(suggestions){if(selected)setCurrent(suggestions.items.find(s=>s.id===selected));else setPage(suggestions)}
    setFresh(true)
    setError('')
    schedule(next)
   }catch(e){if(!controller.signal.aborted){setFresh(false);setError(noticeFor(e))}}
   finally{if(!controller.signal.aborted)setLoading(false)}
  }
  void load(true)
  function refresh(){if(!controller.signal.aborted){clearTimeout(timer);void load(true)}}
  function focusChange(){if(document.visibilityState==='hidden'){clearTimeout(timer);setFresh(false)}else refresh()}
  window.addEventListener('focus',refresh);document.addEventListener('visibilitychange',focusChange)
  return()=>{controller.abort();clearTimeout(timer);window.removeEventListener('focus',refresh);document.removeEventListener('visibilitychange',focusChange)}
 },[path,token,visible,tab,status,cursor,selected,reload,refreshRevision])
 useEffect(()=>()=>{readRef.current?.abort();actionRef.current?.abort()},[])
 const locked=!visible||!fresh||loading||!!busy
 const job=state&&(state.jobs.find(item=>item.id===jobId)??state.activeJob??state.jobs[0])
 const active=state&&(state.activeJob??state.jobs.find(running))
 function chooseTab(next:'scan'|'suggestions'){setTab(next);setNotice('');setSelected(undefined);setCursors([]);setFresh(false);bump(n=>n+1)}
 function openSuggestion(id:string){setSelected(id);setCurrent(undefined);setFresh(false)}
 async function mutation<T>(label:string,run:(access:D2Access)=>Promise<T>,complete:(value:T)=>void){
  if(locked||actionRef.current)return
  const c=new AbortController();actionRef.current=c;readRef.current?.abort();setBusy(label);setError('');setNotice('')
  try{const value=await run({...context,signal:c.signal});if(!c.signal.aborted&&visibleRef.current){complete(value);onChanged?.()}}
  catch(e){if(!c.signal.aborted){setError(noticeFor(e));setNotice(noticeFor(e))}}
  finally{if(actionRef.current===c)actionRef.current=null;if(!c.signal.aborted){setBusy('');setFresh(false);bump(n=>n+1)}}
 }
 function start(mode:D2ScanMode){
  if(running(active)||active?.status==='paused')return
  if(!requestKey.current||requestKey.current.mode!==mode)requestKey.current={mode,key:globalThis.crypto?.randomUUID?.()??'d2-'+Date.now()+'-'+Math.random()}
  void mutation('创建巡检任务',access=>startD2Scan(access,mode,requestKey.current!.key),value=>{
   requestKey.current=undefined;setJobId(value.job?.id);setNotice('已获实际任务回执；扫描进度来自服务端。')
  })
 }
 function jobAction(action:'pause'|'resume'|'cancel'){
  if(!job)return
  void mutation('更新巡检任务',access=>changeD2Scan(access,job,action),value=>{setJobId(value.job?.id);setNotice('实际任务状态：'+(value.job?scanStatus[value.job.status]??value.job.status:'未报告'))})
 }
 function suggestionAction(item:D2Suggestion,action:'ignore'|'snooze'|'restore'){
  void mutation('更新建议状态',access=>changeD2Suggestion(access,item,action),value=>{
   setCurrent(value);setNotice('实际建议状态：'+statusLabels[value.status])
  })
 }
 function preview(item:D2Suggestion,draft:D2SuggestionDraft){
  if(!onOpenApproval||!item.canPreview||item.status!=='pending')return
  void mutation('检查正式审批预览',access=>previewD2Suggestion(access,item,draft),value=>onOpenApproval(value.proposalId))
 }
 return <section className="d2-maintenance" data-testid="v2r-d2-maintenance" aria-label="认知核心 · 巡检与建议">
  <header className="d2-hero"><small>COGNITION CORE · INSPECTION</small><h2>巡检与建议</h2><p>检查知识结构和原始依据。默认仅在本地执行，不自动调用付费模型，不生成 AI 笔记，不计入文明成长。</p></header>
  <nav className="d2-tabs" aria-label="维护中心">{tabs.map(item=><button type="button" key={item.id} aria-pressed={tab===item.id} onClick={()=>chooseTab(item.id)}>{item.name}</button>)}</nav>
  {error&&<p role="alert" className="d2-error">{error} <button type="button" onClick={()=>bump(n=>n+1)} disabled={!!busy}>刷新实际状态</button></p>}
  {notice&&<p role="status">{notice}</p>}
  {busy&&<p role="status">正在{busy}…</p>}
  {loading&&!state&&<p role="status">正在读取当前工作区维护记录…</p>}
  {tab==='scan'&&state&&<div className="d2-section">
   <div className="d2-section-title"><div><small>工作区维护</small><h3>本地巡检任务</h3></div><button type="button" className="d2-link" disabled={!!busy} onClick={()=>bump(n=>n+1)}>刷新状态</button></div>
   <p className="d2-muted">受影响范围 {metric(state.index.dirtyCount)} 项 · {state.settings.modelCallsAllowed===false?'在线巡检未启用':'在线权限需在独立任务核对'}<br/>实际模型调用 {metric(state.usage.modelCalls)} 次 · 在线调用 {metric(state.usage.onlineCalls)} 次 · 费用 {metric(state.usage.cost)}</p>
   {(!active||!running(active)&&active.status!=='paused')&&<div className="d2-actions">
    <button type="button" className="cg-primary" disabled={locked} onClick={()=>start('full')}>开始全图巡检</button>
    <button type="button" disabled={locked} onClick={()=>start('incremental')}>检查受影响范围</button>
   </div>}
   {!!state.jobs.length&&<label>任务记录<select disabled={locked} value={job?.id??''} onChange={e=>setJobId(e.currentTarget.value)}>{state.jobs.map(item=><option key={item.id} value={item.id}>{item.mode==='full'?'全图':'增量'} · {scanStatus[item.status]??item.status} · {item.id.slice(-10)}</option>)}</select></label>}
   {job?<JobView key={job.id} job={job} locked={locked} onAction={jobAction}/>:<p>尚无巡检任务。读取本页不会自动开始扫描。</p>}
   <details className="d2-disclosure"><summary>巡检周期与本地预算</summary>
    <SettingsForm key={JSON.stringify(state.settings)} settings={state.settings} locked={locked} onSave={(revision,value)=>void mutation('保存本地设置',access=>saveD2Settings(access,revision,value),()=>setNotice('保存请求已取得回执，当前设置将重新读取。'))}/>
   </details>
  </div>}
  {tab==='suggestions'&&<div className="d2-section">
   {selected?<>{current&&current.id===selected?<SuggestionDetail key={current.id+':'+current.revision} suggestion={current} locked={locked} onState={suggestionAction} onPreview={onOpenApproval?preview:undefined} onEvidence={onOpenEvidence} onHistory={onOpenHistory} onBack={()=>{setSelected(undefined);setCurrent(undefined);setFresh(false)}}/>:!loading&&<><p>该建议当前不可见或已经没有可访问的记录。</p><button type="button" onClick={()=>setSelected(undefined)}>返回建议目录</button></>}</>:<>
    <div className="d2-section-title"><div><small>按实际状态筛选</small><h3>统一建议目录</h3></div><button type="button" className="d2-link" disabled={!!busy} onClick={()=>bump(n=>n+1)}>刷新建议</button></div>
    <label>建议状态<select value={status} disabled={!!busy} onChange={e=>{setStatus(e.currentTarget.value as D2SuggestionStatus);setCursors([]);setPage(undefined)}}>{Object.entries(statusLabels).map(([id,label])=><option key={id} value={id}>{label}</option>)}</select></label>
    {page&&<><p className="d2-muted">{page.totalIsLedgerCount?'状态记录':'实际匹配'} {metric(page.total)} 条；显示当前页 {page.items.length} 条。{page.totalIsLedgerCount?'其他页的来源在读取时重新核验。':''}</p><ul className="d2-list">
      {page.items.map(item=><li key={item.id} data-suggestion-id={item.id}><button type="button" disabled={locked} onClick={()=>openSuggestion(item.id)}><small>{kindLabels[item.kind]??item.kind} · {statusLabels[item.status]}</small><strong>{item.claim}</strong><small>版本 {item.revision} · {item.endpoints.map(p=>p.title).filter(Boolean).join(' / ')}</small></button></li>)}
    </ul>{!page.items.length&&<p>没有符合当前状态的建议。</p>}
    {(page.nextCursor||!!cursors.length)&&<div className="d2-actions"><button type="button" disabled={locked||!cursors.length} onClick={()=>setCursors(old=>old.slice(0,-1))}>上一页</button><button type="button" disabled={locked||!page.nextCursor} onClick={()=>setCursors(old=>[...old,page.nextCursor!])}>下一页</button></div>}</>}
    <details className="d2-disclosure" onToggle={e=>setManualOpen(e.currentTarget.open)}><summary>手动记录与向导旧建议</summary>{manualOpen&&<GuideSuggestions path={path} token={token}/>}</details>
   </>}
  </div>}
 </section>
}