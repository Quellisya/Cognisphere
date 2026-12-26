import {forwardRef,useEffect,useImperativeHandle,useRef,useState} from 'react'
import type {C4Plan} from './C4DomainClient'
import {
 activateCliProposal,authorizeCli,cancelCliTask,cliDiscover,cliReady,cliTaskStatus,previewCliSelection,
 publishCliGraph,queryCliAuthorization,revokeCliAuthorization,selectCliInstallation,startCliTask,
 type CliAccess,type CliAccepted,type CliAuthorization,type CliAuthorizationInput,type CliGoal,type CliGraph,
 type CliInstallation,type CliProvider,type CliReady,type CliStartInput,type CliTaskStatus
} from './S10ExternalAgentClient'
import './s10-external-agent.css'

export type S10ExternalMode='builtin'|CliProvider
export type S10ExternalAgentHandle={start:(intent:string)=>Promise<boolean>}
type Galaxy={id:string;name:string}
type Planet=Galaxy&{galaxyId:string}
export type S10ExternalAgentProps={
 path:string;token:string;workspaceIdentity?:string;mode:S10ExternalMode;onModeChange:(value:S10ExternalMode)=>void
 galaxyOptions?:Galaxy[];planetOptions?:Planet[];onReadyChange?:(canStart:boolean)=>void
 onOpenDomain?:(target:{proposalId:string})=>void
 onOpenKnowledgeMap?:(target:{graphId:string;version:number;scopeId:string})=>void
}
type Authorized={receipt:CliAuthorization;input:CliAuthorizationInput}
type Running={receipt:CliAccepted;input:CliStartInput}
const providers:Record<CliProvider,string>={codex:'Codex CLI',claude:'Claude Code CLI'}
const providerState:Record<string,string>={
 isolation_required:'未配置可信隔离的 CLI 服务',missing:'未检测到可用 CLI',unsafe_path:'可执行文件位置未经信任',
 not_logged_in:'独立 CLI 配置尚未登录',unsupported:'不支持所需 MCP / 流式能力',unknown:'实际能力仍未知',
 probe_passed:'基础能力探测通过，尚无实际 MCP 回执',mcp_observed:'本机已观察到实际 MCP 证据'
}
const installationState:Record<string,string>={
 'detected-unconfigured':'已检测签名可信安装；尚不等于可启动',missing:'未检测到官方安装',
 'unsupported-wrapper':'仅找到未受支持的命令封装器', 'metadata-unavailable':'安装元数据无法核验', 'signature-unverified':'签名未经核验'
}
const taskState:Record<string,string>={accepted:'已受理',queued:'已排队',started:'正在执行',completed:'已完成执行',failed:'执行失败',cancelled:'已取消',paused:'已暂停'}
const eventLabels:Record<string,string>={tool_request:'实际工具请求',tool_result:'实际工具回执',proposal_ready:'提案就绪',progress:'收到 CLI 进度',started:'实际进程启动'}
const terminal=new Set(['completed','failed','cancelled','paused'])
const errorText=(e:unknown)=>e instanceof Error?e.message:'操作未取得实际回执，请重试。'
const live=(a:Authorized|undefined)=>!!a&&a.receipt.grant.state==='active'&&a.receipt.grant.expiresAt*1000>Date.now()
const unique=(items:string[])=>[...new Set(items)]
export const S10ExternalAgentPanel=forwardRef<S10ExternalAgentHandle,S10ExternalAgentProps>(function ExternalPanel(props,ref){
 return <ScopedExternal key={JSON.stringify([props.path,props.workspaceIdentity])} {...props} ref={ref}/>
})
const ScopedExternal=forwardRef<S10ExternalAgentHandle,S10ExternalAgentProps>(function ScopedExternal({
 path,token,mode,onModeChange,galaxyOptions=[],planetOptions=[],onReadyChange,onOpenDomain,onOpenKnowledgeMap
},ref){
 const [readiness,setReadiness]=useState<CliReady[]>(),[installs,setInstalls]=useState<CliInstallation[]>()
 const [goal,setGoal]=useState<CliGoal>('expand'),[model,setModel]=useState(''),[galaxies,setGalaxies]=useState<string[]>([])
 const [chars,setChars]=useState(50000),[tokens,setTokens]=useState(4096),[minutes,setMinutes]=useState(10)
 const [billing,setBilling]=useState(false),[domainAllowed,setDomainAllowed]=useState(false),[shareTitles,setShareTitles]=useState(false)
 const [auth,setAuth]=useState<Authorized>(),[job,setJob]=useState<Running>(),[status,setStatus]=useState<CliTaskStatus>()
 const [busy,setBusy]=useState(false),[notice,setNotice]=useState(''),[error,setError]=useState(''),[statusLost,setStatusLost]=useState(false),[cancelRequested,setCancel]=useState(false),[startUncertain,setStartUncertain]=useState(false)
 const [published,setPublished]=useState<Record<string,number>>({}),[extra,setExtra]=useState<C4Plan[]>([]),[activated,setActivated]=useState<string[]>([])
 const lock=useRef(false),alive=useRef(true)
 const access:CliAccess={path,token}
 const selectedProvider=mode==='builtin'?undefined:mode
 const ready=readiness?.find(r=>r.provider===selectedProvider),installation=installs?.find(r=>r.provider===selectedProvider)
 const holding=live(auth),actualMode=!!selectedProvider&&ready?.canStart===true&&!!model&&ready.models?.includes(model)
 const scopeAvailable=galaxies.length>0&&galaxies.length<=100&&galaxies.every(id=>galaxyOptions.some(p=>p.id===id))
 const configValid=actualMode&&scopeAvailable&&billing&&domainAllowed&&Number.isInteger(chars)&&chars>=100&&chars<=500000&&Number.isInteger(tokens)&&tokens>=1&&tokens<=200000&&Number.isInteger(minutes)&&minutes>=1&&minutes<=60
 const canStart=!!actualMode&&scopeAvailable&&!!holding&&!busy&&!job&&!startUncertain&&auth?.input.provider===selectedProvider&&auth?.input.model===model&&auth?.input.goal===goal&&auth.receipt.grant.remaining.calls>0
 const running=!!job&&(!status||!terminal.has(status.status))&&!statusLost
 const finished=job&&status?.status==='completed'&&!statusLost&&!cancelRequested&&holding
 useEffect(()=>{onReadyChange?.(!!canStart)},[canStart,onReadyChange])
 useEffect(()=>{alive.current=true;return()=>{alive.current=false}},[])
 function modeChange(value:S10ExternalMode){
  if(holding||running||busy)return
  setModel('');setGalaxies([]);setBilling(false);setDomainAllowed(false);setShareTitles(false)
  setAuth(undefined);setStartUncertain(false);setJob(undefined);setStatus(undefined);setStatusLost(false);setCancel(false);setPublished({});setExtra([]);setActivated([]);setNotice('');setError('')
  onModeChange(value)
 }
 async function work(fn:()=>Promise<void>){
  if(lock.current)return false
  lock.current=true;setBusy(true);setError('');setNotice('')
  try{await fn();return true}catch(e){if(alive.current)setError(errorText(e));return false}finally{lock.current=false;if(alive.current)setBusy(false)}
 }
 async function detect(){
  return work(async()=>{
   const [r,i]=await Promise.all([cliReady(access),cliDiscover(access,true)])
   if(!alive.current)return
   setReadiness(r);setInstalls(i)
   if(selectedProvider){
    const models=r.find(entry=>entry.provider===selectedProvider)?.models??[]
    if(!models.includes(model))setModel(models.length===1?models[0]:'')
   }
  })
 }
 async function selectInstallation(){
  if(!installation?.trusted)return
  return work(async()=>{
   const result=await selectCliInstallation(access,installation)
   if(!alive.current)return
   setInstalls(old=>old?.map(row=>row.provider===result.provider?result:row))
   setNotice('已选择签名可信的本机安装；选择不等于授权执行或已通过 MCP。')
  })
 }
 async function authorize(){
  if(!selectedProvider||!configValid||holding)return
  return work(async()=>{
   const input:CliAuthorizationInput={provider:selectedProvider,model,goal,galaxyIds:[...galaxies],noteIds:[],
    maxInputChars:chars,maxOutputTokens:tokens,ttlSeconds:minutes*60,allowUnknownBilling:true,allowDomainPreview:true}
   const receipt=await authorizeCli(access,input)
   if(!alive.current)return
   setAuth({receipt,input});setStartUncertain(false);setJob(undefined);setStatus(undefined);setStatusLost(false);setCancel(false);setPublished({});setExtra([]);setActivated([])
   setNotice('已取得本次独立 CLI 任务授权。只允许候选与预览，最后由你确认。')
  })
 }
 async function start(intent:string):Promise<boolean>{
  if(!canStart||!auth||!selectedProvider||lock.current)return false
  if(!intent.trim()||intent.length>4000){setError('请在当前对话输入框填写 1 至 4000 字符的明确任务。');return false}
  return work(async()=>{
   const input:CliStartInput={requestId:crypto.randomUUID(),grantId:auth.receipt.grantId,grantRevision:auth.receipt.grantRevision,
    scopeId:auth.receipt.scopeId,provider:selectedProvider,model,goal,intent,timeout:120,shareTitles,allowUnknownBilling:true}
   try{
    const receipt=await startCliTask(access,input)
    if(alive.current){setJob({receipt,input});setStatus(undefined);setStatusLost(false);setCancel(false);setNotice('已取得实际排队回执，等待任务状态。')}
   }catch(e){
    // Reservation may have been consumed even if the host failed to start. Do
    // not retry automatically or leave an apparently usable stale grant.
    if(alive.current){setStartUncertain(true);setNotice('启动未确认；不要重复启动；可刷新实际授权状态并撤销。')}
    throw e
   }
  })
 }
 useImperativeHandle(ref,()=>({start}),[canStart,auth,selectedProvider,model,goal,shareTitles,path,token])
 useEffect(()=>{
  if(!job)return
  const controller=new AbortController()
  let timer:ReturnType<typeof setTimeout>|undefined
  async function poll(){
   try{
    const result=await cliTaskStatus({...access,signal:controller.signal},job!.receipt,job!.input)
    if(controller.signal.aborted)return
    setStatus(previous=>previous&&previous.cursor>result.cursor?previous:result)
    setStatusLost(false)
    if(!terminal.has(result.status))timer=setTimeout(()=>void poll(),1400)
   }catch(e){
    if(controller.signal.aborted)return
    setStatusLost(true);setError(errorText(e))
   }
  }
  void poll()
  return()=>{controller.abort();if(timer)clearTimeout(timer)}
 },[job,path,token])
 async function refreshStatus(){
  if(!job)return
  return work(async()=>{
   const result=await cliTaskStatus(access,job.receipt,job.input)
   if(!alive.current)return
   setStatus(result);setStatusLost(false)
  })
 }
 async function cancel(){
  if(!job||cancelRequested)return
  return work(async()=>{
   await cancelCliTask(access,job.receipt.taskId)
   if(!alive.current)return
   setCancel(true);setNotice('已请求取消；实际状态以主机回执为准。')
   try{const result=await cliTaskStatus(access,job.receipt,job.input);if(alive.current)setStatus(result)}
   catch{if(alive.current)setStatusLost(true)}
  })
 }
 async function refreshGrant(){
  if(!auth)return
  return work(async()=>{const grant=await queryCliAuthorization(access,auth.receipt);if(alive.current){setAuth(old=>old?{...old,receipt:{...old.receipt,grantRevision:grant.version,grant}}:old);setNotice('已读取实际 CLI 授权状态。')}})
 }
 async function revoke(){
  if(!auth)return
  return work(async()=>{
   const v=await revokeCliAuthorization(access,auth.receipt,Math.max(job?.receipt.grantRevision??0,auth.receipt.grantRevision))
   if(!alive.current)return
   setAuth(old=>old?{...old,receipt:{...old.receipt,grantRevision:v.version,grant:v}}:old)
   setNotice('已取得撤销回执；此授权不能继续执行、发布或启用审批。')
  })
 }
 async function publish(candidate:CliGraph){
  if(!finished||!job)return
  return work(async()=>{
   const graph=await publishCliGraph(access,job.receipt.taskId,candidate)
   if(alive.current){setPublished(old=>({...old,[graph.id]:graph.version}));setNotice('已发布到共享候选图。不是正式知识确认或掌握证明。')}
  })
 }
 async function preview(candidate:CliGraph,selected:string[],planetId:string){
  if(!finished||!job||!auth)return
  return work(async()=>{
   const plan=await previewCliSelection(access,job.receipt.taskId,auth.receipt.scopeId,candidate,selected,planetId)
   if(alive.current){setExtra(old=>[...old.filter(p=>p.proposalId!==plan.proposalId),plan]);setNotice('已取得同一范围的选点预览。还未进入正式审批。')}
  })
 }
 async function activate(candidate:C4Plan){
  if(!finished||!job||!auth||activated.includes(candidate.proposalId))return
  return work(async()=>{
   const plan=await activateCliProposal(access,job.receipt.taskId,auth.receipt.scopeId,candidate)
   if(alive.current){setActivated(old=>[...old,plan.proposalId]);setNotice('已将本次预览启用为正式审批候选；尚未确认任何正式知识写入。')}
  })
 }
 const graphList=finished?latestGraphs(status?.receipts.flatMap(r=>r.graph?[r.graph]:[])??[]):[]
 const plans=finished?latestPlans([...(status?.receipts.flatMap(r=>r.proposal?[r.proposal]:[])??[]),...extra]):[]
 return <section className="s10-external" data-testid="v2r-s10-external-agent" aria-label="任务执行方式">
  <label>工作执行器<select aria-label="工作执行器" disabled={!!holding||running||busy} value={mode} onChange={e=>modeChange(e.target.value as S10ExternalMode)}>
   <option value="builtin">内置 AI（默认）</option><option value="codex">Codex CLI</option><option value="claude">Claude Code CLI</option>
  </select></label>
  {selectedProvider&&<>
   <p className="s10x-muted">CLI 使用可信独立配置，不需要在知穹填写 API Key。现有授权与内置 AI 不通用。</p>
   <div className="s10x-actions"><button type="button" disabled={busy||running} onClick={()=>void detect()}>检测本机 CLI</button></div>
   <div className="s10x-install">
    <strong>{providers[selectedProvider]}</strong>
    <p data-testid="v2r-s10-cli-readiness">{ready?(providerState[ready.status]??'当前能力尚未验证'): '尚未检测实际服务状态'}</p>
    {installation&&<div data-installation-status={installation.status}><p>{installationState[installation.status]??'安装状态未知'}{installation.version?' · '+installation.version:''}</p>
     {installation.trusted&&<button type="button" disabled={busy||holding||installation.selected} onClick={()=>void selectInstallation()}>{installation.selected?'已选择可信安装':'选择可信安装'}</button>}
    </div>}
    {ready?.canStart!==true&&<p role="note">请按本机部署指引设置独立的可信隔离 CLI 配置并登录，再重新检测。不能仅凭发现程序或签名启动任务；你可以继续切换到内置 AI。</p>}
   </div>
   {ready?.canStart===true&&<section className="s10x-config" aria-label="独立 CLI 任务授权">
    <p className="s10x-muted">外部 CLI 可能使用订阅或另行计费，知穹无法保证其费用、配额或 Token 硬上限。以下是知穹的本地授权限制。</p>
    <fieldset disabled={busy||!!holding}>
     <legend>本次任务范围</legend>
     <label>任务类型<select aria-label="CLI 任务类型" value={goal} onChange={e=>setGoal(e.target.value as CliGoal)}><option value="expand">探索与拓展候选图</option><option value="draft">生成建域与知识草案</option></select></label>
     <label>实际 CLI 模型<select aria-label="CLI 模型" value={model} onChange={e=>setModel(e.target.value)}><option value="">请选择已配置模型</option>{ready.models?.map(m=><option key={m} value={m}>{m}</option>)}</select></label>
     <fieldset className="s10x-list"><legend>允许的星系（只授权真实范围）</legend>{galaxyOptions.length?galaxyOptions.map(g=><label className="s10x-check" key={g.id}><input type="checkbox" checked={galaxies.includes(g.id)} onChange={e=>setGalaxies(old=>e.target.checked?unique([...old,g.id]):old.filter(id=>id!==g.id))}/>{g.name}</label>):<p>当前无可选真实星系。</p>}</fieldset>
     <p className="s10x-muted">不授权私人笔记原文。只在所选星系允许共享时，工具才能读取其范围。</p>
     <div className="s10x-grid"><label>本地输入字符预算<input type="number" min={100} max={500000} value={chars} onChange={e=>setChars(+e.target.value)}/></label><label>本地输出预算（Token）<input type="number" min={1} max={200000} value={tokens} onChange={e=>setTokens(+e.target.value)}/></label><label>授权时长（分钟）<input type="number" min={1} max={60} value={minutes} onChange={e=>setMinutes(+e.target.value)}/></label></div>
     <label className="s10x-check"><input type="checkbox" checked={billing} onChange={e=>setBilling(e.target.checked)}/>理解外部使用量与计费可能未知，允许这一次 CLI 执行</label>
     <label className="s10x-check"><input type="checkbox" checked={domainAllowed} onChange={e=>setDomainAllowed(e.target.checked)}/>允许生成并预览候选域，正式写入仍由我单独审批</label>
     <button type="button" disabled={!configValid} onClick={()=>void authorize()}>确认独立 CLI 任务授权</button>
    </fieldset>
    {auth&&<div data-cli-grant-id={auth.receipt.grantId}>
     <p>独立授权：{holding?'有效':'已失效或撤销'} · {job?'本次启动已提交':'尚未启动'} · 范围 {auth.input.galaxyIds.length} 个星系</p>
     <button type="button" disabled={busy} onClick={()=>void refreshGrant()}>刷新 CLI 实际授权</button>{holding&&<button type="button" disabled={busy} onClick={()=>void revoke()}>撤销 CLI 授权</button>}
    </div>}
    {holding&&!job&&<label className="s10x-check"><input type="checkbox" checked={shareTitles} onChange={e=>setShareTitles(e.target.checked)}/>明确允许向此 CLI 分享已授权范围内的标题（仍不附原文）</label>}
    {canStart&&<p role="status">授权准备完成，请在上方现有对话框输入明确任务并发送。{ready.actualMcp!==true?'首次任务将检验实际 MCP 能力。':''}</p>}
   </section>}
  </>}
  {job&&<section className="s10x-task" data-cli-task-id={job.receipt.taskId} aria-label="CLI 任务状态">
   <strong>{providers[job.input.provider]} · {job.input.model}</strong>
   <p data-testid="v2r-s10-cli-task-status">{statusLost?'实际状态不可用，停止展示候选':taskState[status?.status??'queued']} · 外部用量未知</p>
   {status&&!statusLost&&<p className="s10x-muted">事件 {status.cursor}{eventLabels[status.type]?` · ${eventLabels[status.type]}`:''} · 已观察到 {status.receipts.length} 条工具回执；任务剩余工具调用 {status.toolsLeft}</p>}
   <div className="s10x-actions"><button type="button" disabled={busy} onClick={()=>void refreshStatus()}>刷新实际任务状态</button>{!cancelRequested&&status?.status!=='cancelled'&&<button type="button" disabled={busy} onClick={()=>void cancel()}>取消 CLI 任务</button>}</div>
   {finished&&auth&&<><p className="s10x-muted">以下来自实际工具回执。发布候选图、启用正式审批、最终确认是不同操作。</p>
    {graphList.map(graph=><GraphCard key={graph.id+':'+graph.version} graph={graph} busy={busy} published={published[graph.id]===graph.version} planets={planetOptions.filter(p=>auth.input.galaxyIds.includes(p.galaxyId)&&graph.galaxyIds.includes(p.galaxyId))}
     onPublish={()=>void publish(graph)} onPreview={(selected,planetId)=>void preview(graph,selected,planetId)}
     onOpen={onOpenKnowledgeMap?()=>onOpenKnowledgeMap({graphId:graph.id,version:graph.version,scopeId:auth.receipt.scopeId}):undefined}/>)}
    {plans.map(plan=><article className="s10x-receipt" key={plan.proposalId+':'+plan.version} data-cli-proposal-id={plan.proposalId}>
     <h4>{plan.title||'实际域候选提案'}</h4><p>版本 {plan.version} · {plan.selected.length} 项已选 · {plan.blocking.length} 项阻塞</p>
     {plan.blocking.length>0&&<ul>{plan.blocking.map((b,i)=><li key={i}>{b}</li>)}</ul>}
     {activated.includes(plan.proposalId)?<div><p>已启用审批候选，尚未确认写入。</p>{onOpenDomain&&<button type="button" onClick={()=>onOpenDomain({proposalId:plan.proposalId})}>进入正式人工审批</button>}</div>:
      <button type="button" disabled={busy||plan.blocking.length>0} onClick={()=>void activate(plan)}>启用正式审批候选</button>}
    </article>)}
   </>}
   {!running&&(!holding||cancelRequested||statusLost)&&<p className="s10x-muted">当前任务无可使用的正式授权。任何未确认候选均不会自动收录。</p>}
  </section>}
  {notice&&<p role="status">{notice}</p>}
  {error&&<p role="alert" className="s10x-error">{error}</p>}
 </section>
})
function latestGraphs(items:CliGraph[]){
 const result=new Map<string,CliGraph>()
 for(const item of items)if((result.get(item.id)?.version??0)<=item.version)result.set(item.id,item)
 return [...result.values()]
}
function latestPlans(items:C4Plan[]){
 const result=new Map<string,C4Plan>()
 for(const item of items)if((result.get(item.proposalId)?.version??0)<=item.version)result.set(item.proposalId,item)
 return [...result.values()]
}
function GraphCard({graph,busy,published,planets,onPublish,onPreview,onOpen}:{
 graph:CliGraph;busy:boolean;published:boolean;planets:Planet[];onPublish:()=>void;onPreview:(ids:string[],planetId:string)=>void;onOpen?:()=>void
}){
 const [selected,setSelected]=useState<string[]>([]),[planetId,setPlanetId]=useState('')
 return <article className="s10x-receipt" data-cli-graph-id={graph.id} data-cli-graph-version={graph.version}>
  <h4>{graph.goal||'候选知识图'}</h4><p>版本 {graph.version} · {graph.nodes.length} 个候选点、{graph.edges.length} 条候选关系 · {published?'已发布共享候选':'尚未发布共享候选'}</p>
  <div className="s10x-actions"><button type="button" disabled={busy||published} onClick={onPublish}>发布至共享候选图（非正式收录）</button>{published&&onOpen&&<button type="button" onClick={onOpen}>查看共享拓展图</button>}</div>
  <details><summary>选择知识点并生成审批预览</summary>
   <fieldset className="s10x-list" disabled={busy}><legend>明确选择候选（最多 100 项）</legend>
    {graph.nodes.map(node=><label className="s10x-check" key={node.id}><input type="checkbox" checked={selected.includes(node.id)} disabled={!selected.includes(node.id)&&selected.length>=100} onChange={e=>setSelected(old=>e.target.checked?unique([...old,node.id]):old.filter(id=>id!==node.id))}/>{node.title}</label>)}
   </fieldset>
   <p className="s10x-muted">已选 {selected.length} 项；未选择的不写入个人宇宙。</p>
   <label>收录目标星球<select disabled={busy} value={planetId} onChange={e=>setPlanetId(e.target.value)}><option value="">请选择真实目标星球</option>{planets.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
   <button type="button" disabled={busy||!selected.length||!planets.some(p=>p.id===planetId)} onClick={()=>onPreview(selected,planetId)}>生成选点收录预览</button>
  </details>
 </article>
}
