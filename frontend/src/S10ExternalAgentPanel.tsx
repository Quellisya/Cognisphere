import {forwardRef,useEffect,useImperativeHandle,useRef,useState} from 'react'
import type {C4Plan} from './C4DomainClient'
import {
 StdioUnavailable,activateCliProposal,authorizeCli,authorizeManualCli,cancelCliTask,cliDiscover,cliReady,cliTaskStatus,previewCliSelection,
 publishCliGraph,queryCliAuthorization,revokeCliAuthorization,selectCliInstallation,startCliTask,startManualCliTask,validManualModel,nativeSelection,
 type CliAccess,type CliAccepted,type CliAuthorization,type CliAuthorizationInput,type CliGoal,type CliGraph,
 type CliInstallation,type CliProvider,type CliReady,type CliStartInput,type CliStatus,type CliManualConnection,type CliManualTransport,type CliNativeSelection
} from './S10ExternalAgentClient'
import {S10ManualCLIConnection} from './S10ManualCLIConnection'
import {S10ManualEvidence} from './S10ManualEvidence'
import './s10-external-agent.css'

export type S10ExternalMode='builtin'|CliProvider|'codex-manual'|'claude-manual'
export const isManualCliMode=(mode:S10ExternalMode)=>mode==='codex-manual'||mode==='claude-manual'
export const cliModeProvider=(mode:S10ExternalMode):CliProvider|undefined=>mode==='builtin'?undefined:mode==='codex'||mode==='codex-manual'?'codex':'claude'
export type S10ExternalAgentHandle={start:(intent:string)=>Promise<boolean>}
type Galaxy={id:string;name:string}
type Planet=Galaxy&{galaxyId:string}
export type S10ExternalAgentProps={
 path:string;token:string;workspaceIdentity?:string;visible?:boolean;mode:S10ExternalMode;onModeChange:(value:S10ExternalMode)=>void
 galaxyOptions?:Galaxy[];planetOptions?:Planet[];onReadyChange?:(canStart:boolean)=>void
 onOpenDomain?:(target:{proposalId:string})=>void
 onOpenKnowledgeMap?:(target:{graphId:string;version:number;scopeId:string})=>void
}
type Authorized={receipt:CliAuthorization;input:CliAuthorizationInput;native?:CliNativeSelection}
type Running={receipt:CliAccepted;input:CliStartInput;manual?:CliManualConnection;deadline?:number}
type ManualInstallChoice={kind:'initial'}|{kind:'legacy'}|{kind:'native';selection:CliNativeSelection;valid:boolean}
const invalidated=(old:ManualInstallChoice):ManualInstallChoice=>old.kind==='native'?{...old,valid:false}:old
const providers:Record<CliProvider,string>={codex:'Codex CLI',claude:'Claude Code CLI'}
const providerState:Record<string,string>={
 isolation_required:'未配置可信隔离的 CLI 服务',missing:'未检测到可用 CLI',unsafe_path:'可执行文件位置未经信任',
 not_logged_in:'独立 CLI 配置尚未登录',unsupported:'不支持所需 MCP / 流式能力',unknown:'实际能力仍未知',
 probe_passed:'基础能力探测通过，尚无实际 MCP 回执',mcp_observed:'本机已观察到实际 MCP 证据'
}
const installationState:Record<string,string>={
 'detected-unconfigured':'已检测签名可信安装；尚不等于可启动',missing:'未检测到官方安装',
 'unsupported-wrapper':'仅找到未受支持的命令封装器','ambiguous-installation':'有多个可信原生候选，无法唯一核定', 'metadata-unavailable':'安装元数据无法核验', 'signature-unverified':'签名未经核验'
}
const taskState:Record<string,string>={accepted:'已受理',queued:'已排队',started:'正在执行',completed:'已完成执行',failed:'执行失败',cancelled:'已取消',paused:'已暂停','revoked-or-expired':'授权已撤销或到期'}
const eventLabels:Record<string,string>={tool_request:'实际工具请求',tool_result:'实际工具回执',proposal_ready:'提案就绪',progress:'收到 CLI 进度',started:'实际进程启动'}
const terminal=new Set(['completed','failed','cancelled','paused','revoked-or-expired'])
const errorText=(e:unknown)=>e instanceof Error?e.message:'操作未取得实际回执，请重试。'
const live=(a:Authorized|undefined)=>!!a&&a.receipt.grant.state==='active'&&a.receipt.grant.expiresAt*1000>Date.now()
const unique=(items:string[])=>[...new Set(items)]
export const S10ExternalAgentPanel=forwardRef<S10ExternalAgentHandle,S10ExternalAgentProps>(function ExternalPanel(props,ref){
 return <ScopedExternal key={JSON.stringify([props.path,props.workspaceIdentity,props.mode])} {...props} ref={ref}/>
})
const ScopedExternal=forwardRef<S10ExternalAgentHandle,S10ExternalAgentProps>(function ScopedExternal({
 path,token,visible=true,mode,onModeChange,galaxyOptions=[],planetOptions=[],onReadyChange,onOpenDomain,onOpenKnowledgeMap
},ref){
 const [readiness,setReadiness]=useState<CliReady[]>(),[installs,setInstalls]=useState<CliInstallation[]>()
 const [goal,setGoal]=useState<CliGoal>('expand'),[model,setModel]=useState(''),[galaxies,setGalaxies]=useState<string[]>([])
 const [manualTransport,setManualTransport]=useState<CliManualTransport>('http'),[manualChoice,setManualChoice]=useState<ManualInstallChoice>({kind:'initial'})
 const [chars,setChars]=useState(50000),[tokens,setTokens]=useState(4096),[minutes,setMinutes]=useState(10)
 const [billing,setBilling]=useState(false),[domainAllowed,setDomainAllowed]=useState(false),[shareTitles,setShareTitles]=useState(false),[selfRun,setSelfRun]=useState(false)
 const [auth,setAuth]=useState<Authorized>(),[job,setJob]=useState<Running>(),[status,setStatus]=useState<CliStatus>()
 const [busy,setBusy]=useState(false),[notice,setNotice]=useState(''),[error,setError]=useState(''),[statusLost,setStatusLost]=useState(false),[cancelRequested,setCancel]=useState(false),[startUncertain,setStartUncertain]=useState(false)
 const [published,setPublished]=useState<Record<string,number>>({}),[extra,setExtra]=useState<C4Plan[]>([]),[activated,setActivated]=useState<string[]>([])
 const lock=useRef(false),alive=useRef(true),visibleRef=useRef(visible),secret=useRef<string|undefined>(undefined),copyLock=useRef(false),revokedTask=useRef<string|undefined>(undefined)
 const [tokenAvailable,setTokenAvailable]=useState(false),[clock,setClock]=useState(Date.now())
 visibleRef.current=visible
 const access:CliAccess={path,token}
 const manual=isManualCliMode(mode),selectedProvider=cliModeProvider(mode)
 const ready=readiness?.find(r=>r.provider===selectedProvider),installation=installs?.find(r=>r.provider===selectedProvider)
 const manualNative=manualChoice.kind==='native'&&manualChoice.valid&&manualChoice.selection.provider===selectedProvider?manualChoice.selection:undefined
 const manualUsable=manualChoice.kind==='legacy'||!!manualNative
 const holding=live(auth)&&status?.status!=='revoked-or-expired',actualMode=!!selectedProvider&&(manual?manualUsable&&validManualModel(model)&&selfRun:ready?.canStart===true&&!!model&&ready.models?.includes(model))
 const scopeAvailable=galaxies.length>0&&galaxies.length<=100&&galaxies.every(id=>galaxyOptions.some(p=>p.id===id))
 const configValid=actualMode&&scopeAvailable&&billing&&domainAllowed&&Number.isInteger(chars)&&chars>=100&&chars<=500000&&Number.isInteger(tokens)&&tokens>=1&&tokens<=200000&&Number.isInteger(minutes)&&minutes>=1&&minutes<=60
 const canStart=!!actualMode&&scopeAvailable&&!!holding&&!busy&&!job&&!startUncertain&&auth?.input.provider===selectedProvider&&auth?.input.model===model&&auth?.input.goal===goal&&(!!auth.receipt.externalSession===manual)&&auth.receipt.grant.remaining.calls>0&&(!manual||auth?.input.installationId===manualNative?.installationId)
 const running=!!job&&(!status||!terminal.has(status.status))&&!statusLost
 // A task may outlive its endpoint: the two observations are evidence of earlier
 // server-side events, never connectivity, provider identity or a grant.
 const manualEvidenceVisible=!!job?.manual&&holding&&!statusLost
 const manualStage=manualEvidenceVisible&&status?.actualMcp===true?'read':
   manualEvidenceVisible&&status?.mcpInventoryObserved===true?'inventory':'endpoint'
 const finished=job&&status?.status==='completed'&&!statusLost&&!cancelRequested&&holding
 useEffect(()=>{onReadyChange?.(!!canStart)},[canStart,onReadyChange])
 function discardSecret(){secret.current=undefined;setTokenAvailable(false)}
 useEffect(()=>{alive.current=true;return()=>{alive.current=false;secret.current=undefined}},[])
 useEffect(()=>{if(!manual||!auth)return;const timer=setInterval(()=>setClock(Date.now()),1000);return()=>clearInterval(timer)},[manual,auth])
 useEffect(()=>{if(!visible||!holding||statusLost||cancelRequested||status?.actualMcp===true||status&&terminal.has(status.status)||job?.deadline!==undefined&&clock>=job.deadline)discardSecret()},[visible,holding,statusLost,cancelRequested,status,clock,job?.deadline])
 async function copyToken(){
  if(!secret.current||copyLock.current||!visibleRef.current||!holding||!job?.deadline||Date.now()>=job.deadline)return false
  const value=secret.current;copyLock.current=true
  try{await navigator.clipboard.writeText(value);discardSecret();return true}catch{return false}finally{copyLock.current=false}
 }
 function modeChange(value:S10ExternalMode){
  if(holding||running||busy)return
  discardSecret();setModel('');setGalaxies([]);setBilling(false);setDomainAllowed(false);setShareTitles(false);setSelfRun(false);setManualTransport('http');setManualChoice({kind:'initial'})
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
   if(manual){
    try{
     const i=await cliDiscover(access,true)
     if(!alive.current)return
     setInstalls(i)
     // Only preserve an already valid explicit selection on an exact selected
     // metadata match. A disappeared, replaced or ambiguous candidate remains
     // invalidated until a fresh explicit selection or explicit PATH choice.
     setManualChoice(old=>{if(old.kind!=='native'||!old.valid)return old;const current=nativeSelection(i.find(row=>row.provider===selectedProvider));return current&&JSON.stringify(old.selection)===JSON.stringify(current)?old:invalidated(old)})
    }catch(e){if(alive.current){setInstalls(undefined);setManualChoice(invalidated)}throw e}
    return
   }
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
  if(holding||running||!installation?.trusted||manual&&!nativeSelection(installation,false))return
  return work(async()=>{
   let result:CliInstallation
   try{result=await selectCliInstallation(access,installation)}catch(e){if(manual&&alive.current){setInstalls(undefined);setManualChoice(invalidated)}throw e}
   if(!alive.current)return
   if(manual){const picked=nativeSelection(result);if(!picked)throw new Error('可信原生 CLI 选择未取得匹配回执。');setManualChoice({kind:'native',selection:picked,valid:true})}
   setInstalls(old=>old?.map(row=>row.provider===result.provider?result:row))
   setNotice('已选择签名可信的本机安装；选择不等于授权执行或已通过 MCP。')
  })
 }
 async function authorize(){
  if(!selectedProvider||!configValid||holding)return
  return work(async()=>{
   const native=manual?manualNative:undefined
   const input:CliAuthorizationInput={provider:selectedProvider,model,goal,galaxyIds:[...galaxies],noteIds:[],
    maxInputChars:chars,maxOutputTokens:tokens,ttlSeconds:minutes*60,allowUnknownBilling:true,allowDomainPreview:true,...(native?{installationId:native.installationId}:{})}
   let receipt:CliAuthorization
   try{receipt=await (manual?authorizeManualCli:authorizeCli)(access,input)}catch(e){if(native&&alive.current){setInstalls(undefined);setManualChoice(invalidated)}throw e}
   if(!alive.current)return
   setAuth({receipt,input,...(native?{native}:{})});setStartUncertain(false);setJob(undefined);setStatus(undefined);setStatusLost(false);setCancel(false);setPublished({});setExtra([]);setActivated([])
   setNotice(manual?'已取得本次临时外接授权；未启动外部程序。发送现有对话框任务后将提供一次性连接。':'已取得本次独立 CLI 任务授权。只允许候选与预览，最后由你确认。')
  })
 }
 async function start(intent:string):Promise<boolean>{
  if(!canStart||!auth||!selectedProvider||lock.current)return false
  if(!intent.trim()||intent.length>4000){setError('请在当前对话输入框填写 1 至 4000 字符的明确任务。');return false}
  return work(async()=>{
   const input:CliStartInput={requestId:crypto.randomUUID(),grantId:auth.receipt.grantId,grantRevision:auth.receipt.grantRevision,
    scopeId:auth.receipt.scopeId,provider:selectedProvider,model,goal,intent,timeout:manual?Math.min(600,Math.max(1,Math.floor(auth.receipt.grant.expiresAt-Date.now()/1000))):120,shareTitles,allowUnknownBilling:true,...(auth.native?{installationId:auth.native.installationId}:{})}
   try{
    if(manual){
     const started=Date.now(),result=await startManualCliTask(access,input,manualTransport,auth.native,auth.receipt.manualNative)
     if(alive.current){
      if(visibleRef.current){secret.current=result.secret;setTokenAvailable(true)}
      setClock(Date.now());setJob({receipt:result.receipt,input,manual:result.connection,deadline:Math.min(auth.receipt.grant.expiresAt*1000,started+(input.timeout??120)*1000)});setStatus(undefined);setStatusLost(false);setCancel(false);setNotice('本地任务端点已建立。请按步骤自行运行可信 CLI；知穹未启动任何程序。')
     }
    }else{
     const receipt=await startCliTask(access,input)
     if(alive.current){setJob({receipt,input});setStatus(undefined);setStatusLost(false);setCancel(false);setNotice('已取得实际排队回执，等待任务状态。')}
    }
   }catch(e){
    if(manual&&manualTransport==='stdio'&&e instanceof StdioUnavailable)throw e
    // Reservation may have been consumed even if the host failed to start. Do
    // not retry automatically or leave an apparently usable stale grant.
    if(alive.current){if(manual&&auth.native){setInstalls(undefined);setManualChoice(invalidated)}setStartUncertain(true);setNotice('启动未确认；不要重复启动；可刷新实际授权状态并撤销。')}
    throw e
   }
  })
 }
 useImperativeHandle(ref,()=>({start}),[canStart,auth,selectedProvider,manual,manualTransport,manualNative,model,goal,shareTitles,path,token])
 useEffect(()=>{
  if(!job)return
  const controller=new AbortController()
  let timer:ReturnType<typeof setTimeout>|undefined
  async function poll(){
   try{
    const result=await cliTaskStatus({...access,signal:controller.signal},job!.receipt,job!.input)
    if(controller.signal.aborted||revokedTask.current===job!.receipt.taskId)return
    if(result.status==='revoked-or-expired')revokedTask.current=job!.receipt.taskId
    setStatus(previous=>previous?.status==='revoked-or-expired'&&previous.taskId===result.taskId?previous:previous&&'cursor' in previous&&'cursor' in result&&previous.cursor>result.cursor?previous:result)
    setStatusLost(false)
    if(!terminal.has(result.status))timer=setTimeout(()=>void poll(),1400)
   }catch(e){
    if(controller.signal.aborted||revokedTask.current===job!.receipt.taskId)return
    setStatusLost(true);setError(errorText(e))
   }
  }
  void poll()
  return()=>{controller.abort();if(timer)clearTimeout(timer)}
 },[job,path,token])
 async function refreshStatus(){
  if(!job)return
  return work(async()=>{
   try{
    const result=await cliTaskStatus(access,job.receipt,job.input)
    if(!alive.current)return
    if(result.status==='revoked-or-expired')revokedTask.current=job.receipt.taskId
    setStatus(previous=>previous?.status==='revoked-or-expired'&&previous.taskId===result.taskId?previous:result);setStatusLost(false)
   }catch(e){if(alive.current)setStatusLost(true);throw e}
  })
 }
 async function cancel(){
  if(!job||cancelRequested)return
  return work(async()=>{
   await cancelCliTask(access,job.receipt.taskId)
   if(!alive.current)return
   discardSecret();setCancel(true);setNotice('已请求取消；实际状态以主机回执为准。')
   try{const result=await cliTaskStatus(access,job.receipt,job.input);if(alive.current){if(result.status==='revoked-or-expired')revokedTask.current=job.receipt.taskId;setStatus(previous=>previous?.status==='revoked-or-expired'&&previous.taskId===result.taskId?previous:result)}}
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
   discardSecret();setAuth(old=>old?{...old,receipt:{...old.receipt,grantRevision:v.version,grant:v}}:old)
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
 const graphList=finished&&status&&'receipts' in status?latestGraphs(status.receipts.flatMap(r=>r.graph?[r.graph]:[])??[]):[]
 const plans=finished&&status&&'receipts' in status?latestPlans([...(status.receipts.flatMap(r=>r.proposal?[r.proposal]:[])??[]),...extra]):[]
 return <section className="s10-external" data-testid="v2r-s10-external-agent" aria-label="任务执行方式">
  <label>工作执行器<select aria-label="工作执行器" disabled={!!holding||running||busy} value={mode} onChange={e=>modeChange(e.target.value as S10ExternalMode)}>
   <option value="builtin">内置 AI（默认）</option><option value="codex-manual">Codex CLI · 自己运行</option><option value="claude-manual">Claude Code CLI · 自己运行</option><option value="codex">Codex CLI（可信自动执行）</option><option value="claude">Claude Code CLI（可信自动执行）</option>
  </select></label>
  {selectedProvider&&<>
   <p className="s10x-muted">{manual?"由你自行运行已信任、已登录的本机 CLI，无需在知穹填写 API Key。知穹仅提供临时受限任务端点；可显式检测和选择已签名的 Windows 原生安装，不检查账户或替你启动。":"CLI 使用可信独立配置，不需要在知穹填写 API Key。现有授权与内置 AI 不通用。"}</p>
   {!manual&&<>
   <div className="s10x-actions"><button type="button" disabled={busy||running} onClick={()=>void detect()}>检测本机 CLI</button></div>
   <div className="s10x-install">
    <strong>{providers[selectedProvider]}</strong>
    <p data-testid="v2r-s10-cli-readiness">{ready?(providerState[ready.status]??'当前能力尚未验证'): '尚未检测实际服务状态'}</p>
    {installation&&<div data-installation-status={installation.status}><p>{installation.manualAvailable===true?'检测到本机可手动运行的命令；未验证登录或 MCP。 ':''}{installationState[installation.status]??'安装状态未知'}{installation.version?' · '+installation.version:''}</p>
     {installation.trusted&&<button type="button" disabled={busy||holding||installation.selected} onClick={()=>void selectInstallation()}>{installation.selected?'已选择可信安装':'选择可信安装'}</button>}
    </div>}
    {ready?.canStart!==true&&<p role="note">请按本机部署指引设置独立的可信隔离 CLI 配置并登录，再重新检测。不能仅凭发现程序或签名启动任务；你可以继续切换到内置 AI。</p>}
   </div>
   </>}
   {manual&&<div className="s10x-install" aria-label="手动 CLI 原生安装选择">
    <div className="s10x-actions"><button type="button" disabled={busy||holding||running} onClick={()=>void detect()}>检测签名原生 CLI（不运行）</button></div>
    {installation&&<div data-installation-status={installation.status}><p>{installationState[installation.status]??'安装状态未知'}{installation.version?' · '+installation.version:''}</p>
     {nativeSelection(installation,false)&&<><p>{installation.path}</p><p className="s10x-muted">{installation.signer} · 已核验签名与文件哈希；不代表登录或可执行。</p>
      <button type="button" disabled={busy||holding||running||manualNative?.installationId===installation.installId} onClick={()=>void selectInstallation()}>{manualNative?.installationId===installation.installId?'已选择可信原生安装':'使用此可信原生安装'}</button></>}
     {!nativeSelection(installation,false)&&<p role="note">未能唯一核定受支持的 Windows 原生 .exe；请检查官方安装，不要运行命令封装器。</p>}
    </div>}
    {manualNative?<p data-testid="v2r-s10-manual-native-selected">本次任务已选定路径：{manualNative.path}</p>:
     manualChoice.kind==='native'?<p role="alert" data-testid="v2r-s10-manual-native-invalidated">此前选定的原生安装已失效或无法核验，已暂停授权与开始任务。请重新检测并明确选择有效安装，或明确改用原有 PATH 手动入口。</p>:
     manualChoice.kind==='legacy'?<p data-testid="v2r-s10-manual-legacy-selected">已明确选择原有 PATH 手动入口；需要可信 PowerShell PATH 中的原生 .exe，不享有所选原生路径的复核保障。</p>:
     <p className="s10x-muted">请先明确选择可信原生安装，或选择原有 PATH 手动入口后再授权。</p>}
    {manualChoice.kind!=='legacy'&&<button type="button" disabled={busy||holding||running} onClick={()=>setManualChoice({kind:'legacy'})}>改用原有 PATH 手动入口</button>}
   </div>}
   {(manual||ready?.canStart===true)&&<section className="s10x-config" aria-label="独立 CLI 任务授权">
    <p className="s10x-muted">外部 CLI 可能使用订阅或另行计费，知穹无法保证其费用、配额或 Token 硬上限。以下是知穹的本地授权限制。</p>
    {manual&&<><label>手动 CLI 连接方式<select value={manualTransport} disabled={busy||running||startUncertain} onChange={e=>setManualTransport(e.target.value==='stdio'?'stdio':'http')}>
     <option value="http">HTTP（默认，仅限可信本机）</option><option value="stdio">stdio（TLS-PSK）</option>
    </select></label>
    {manualTransport==='stdio'&&<p className="s10x-muted">stdio 需要支持 TLS-PSK 的 Python 3.13 或更新版本及同版适配器。</p>}</>}
    <fieldset disabled={busy||!!holding}>
     <legend>本次任务范围</legend>
     <label>任务类型<select aria-label="CLI 任务类型" value={goal} onChange={e=>setGoal(e.target.value as CliGoal)}><option value="expand">探索与拓展候选图</option><option value="draft">生成建域与知识草案</option></select></label>
     <label>{manual?"本机 CLI 模型名（由你填写）":"实际 CLI 模型"}{manual?<input aria-label="CLI 模型" value={model} maxLength={128} autoComplete="off" spellCheck={false} onChange={e=>setModel(e.target.value)} placeholder={selectedProvider==="codex"?"例如 gpt-5":"例如 sonnet"}/>:<select aria-label="CLI 模型" value={model} onChange={e=>setModel(e.target.value)}><option value="">请选择已配置模型</option>{ready?.models?.map(m=><option key={m} value={m}>{m}</option>)}</select>}</label>
     {manual&&<p className="s10x-muted">模型名仅支持字母、数字及 . _ : -，请填你已获得权限的真实模型，知穹不会核验订阅或账户。</p>}
     <fieldset className="s10x-list"><legend>允许的星系（只授权真实范围）</legend>{galaxyOptions.length?galaxyOptions.map(g=><label className="s10x-check" key={g.id}><input type="checkbox" checked={galaxies.includes(g.id)} onChange={e=>setGalaxies(old=>e.target.checked?unique([...old,g.id]):old.filter(id=>id!==g.id))}/>{g.name}</label>):<p>当前无可选真实星系。</p>}</fieldset>
     <p className="s10x-muted">不授权私人笔记原文。只在所选星系允许共享时，工具才能读取其范围。</p>
     <div className="s10x-grid"><label>本地输入字符预算<input type="number" min={100} max={500000} value={chars} onChange={e=>setChars(+e.target.value)}/></label><label>本地输出预算（Token）<input type="number" min={1} max={200000} value={tokens} onChange={e=>setTokens(+e.target.value)}/></label><label>授权时长（分钟）<input type="number" min={1} max={60} value={minutes} onChange={e=>setMinutes(+e.target.value)}/></label></div>
     {manual&&<label className="s10x-check"><input type="checkbox" checked={selfRun} onChange={e=>setSelfRun(e.target.checked)}/>我会在可信目录自行运行本机 CLI，并自行负责其系统权限；知穹不会启动或沙箱隔离它</label>}
     <label className="s10x-check"><input type="checkbox" checked={billing} onChange={e=>setBilling(e.target.checked)}/>理解外部使用量与计费可能未知，允许这一次 CLI 执行</label>
     <label className="s10x-check"><input type="checkbox" checked={domainAllowed} onChange={e=>setDomainAllowed(e.target.checked)}/>允许生成并预览候选域，正式写入仍由我单独审批</label>
     <button type="button" disabled={!configValid} onClick={()=>void authorize()}>{manual?"确认一次临时外接授权":"确认独立 CLI 任务授权"}</button>
    </fieldset>
    {auth&&<div data-cli-grant-id={auth.receipt.grantId}>
     <p>独立授权：{holding?'有效':'已失效或撤销'} · {job?'本次启动已提交':'尚未启动'} · 范围 {auth.input.galaxyIds.length} 个星系</p>
     <button type="button" disabled={busy} onClick={()=>void refreshGrant()}>刷新 CLI 实际授权</button>{holding&&<button type="button" disabled={busy} onClick={()=>void revoke()}>撤销 CLI 授权</button>}
    </div>}
    {holding&&!job&&<label className="s10x-check"><input type="checkbox" checked={shareTitles} onChange={e=>setShareTitles(e.target.checked)}/>明确允许向此 CLI 分享已授权范围内的标题（仍不附原文）</label>}
    {canStart&&<p role="status">授权准备完成，请在上方现有对话框输入明确任务并发送。{manual?'发送后提供一次性连接，你仍须亲自在终端运行。':ready?.actualMcp!==true?'首次任务将检验实际 MCP 能力。':''}</p>}
   </section>}
  </>}
  {job&&<section className="s10x-task" data-cli-task-id={job.receipt.taskId} aria-label="CLI 任务状态">
   <strong>{providers[job.input.provider]} · {job.input.model}{job.manual?' · 自己运行':''}</strong>
   <p data-testid="v2r-s10-cli-task-status">{statusLost?'实际状态不可用，停止展示候选':manualEvidenceVisible&&status?.status==='started'?(manualStage==='read'?'已观察到真实 MCP 任务读取':manualStage==='inventory'?'已观察到工具清单协商，尚未读取任务':'本地端点已就绪，等待你运行外部 CLI'):taskState[status?.status??'queued']} · 外部用量未知</p>
   {manualEvidenceVisible&&<p className="s10x-muted" data-testid="v2r-s10-manual-observation">{manualStage==='read'?'任务记录：已观察到持有任务授权的 MCP 客户端读取任务。':manualStage==='inventory'?'任务记录：客户端请求过工具清单，未观察到任务读取。':'任务记录：尚未观察到工具清单协商或任务读取。'} 这不是实时连接状态；外部程序身份未核验，知穹未自动启动程序。</p>}
   {job.manual&&visible&&holding&&!busy&&!statusLost&&!cancelRequested&&<S10ManualEvidence key={job.receipt.taskId} access={access} task={job.receipt} input={job.input}/>}
   {job.manual&&visible&&job.deadline!==undefined&&<S10ManualCLIConnection connection={job.manual} tokenAvailable={tokenAvailable} onCopyToken={copyToken} onDiscardToken={discardSecret} deadline={job.deadline} clock={clock} active={!!holding&&!statusLost&&!cancelRequested&&(!status||!terminal.has(status.status))&&clock<job.deadline&&status?.actualMcp!==true}/>}
   {status&&!statusLost&&(!job.manual||holding)&&'cursor' in status&&<p className="s10x-muted">事件 {status.cursor}{eventLabels[status.type]?` · ${job.manual&&status.type==='started'?'本地端点就绪':eventLabels[status.type]}`:''} · 已观察到 {status.receipts.length} 条工具回执；任务剩余工具调用 {status.toolsLeft}</p>}
   <div className="s10x-actions"><button type="button" disabled={busy} onClick={()=>void refreshStatus()}>刷新实际任务状态</button>{!cancelRequested&&(!status||!terminal.has(status.status))&&<button type="button" disabled={busy} onClick={()=>void cancel()}>取消 CLI 任务</button>}</div>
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
