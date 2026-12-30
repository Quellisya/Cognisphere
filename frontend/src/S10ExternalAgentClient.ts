/** Host CLI endpoints. No browser-supplied binary paths, environment variables,
 * credentials or MCP transport tokens. Only verified installed IDs are selected. */
import type {C4Plan} from './C4DomainClient'
export type CliProvider='codex'|'claude'
export type CliGoal='expand'|'draft'
export type CliAccess={path:string;token:string;signal?:AbortSignal}
export type CliReady={provider:CliProvider;status:string;enabled:boolean;canStart:boolean;actualMcp:boolean|null;version?:string|null;models?:string[]}
export type CliInstallation={manualAvailable?:boolean;manualCommandKind?:string|null;sha256?:string|null;signer?:string|null;provider:CliProvider;installed:boolean;kind:string;trusted:boolean;installId:string|null;path:string|null;version:string|null;status:string;actualMcp:boolean|null;canStart:boolean;selected:boolean}
export type CliStartInput={requestId:string;grantId:string;grantRevision:number;scopeId:string;provider:CliProvider;model:string;goal:CliGoal;intent:string;timeout?:number;shareTitles:boolean;allowUnknownBilling:boolean;installationId?:string}
export type CliAccepted={taskId:string;grantRevision:number;usageUnknown:true;status:'queued';externalSession?:boolean}
export type CliNode={id:string;title:string;reason?:string}
export type CliGraph={id:string;goal:string;version:number;nodes:CliNode[];edges:{id:string;sourceId:string;targetId:string;kind:string}[];galaxyIds:string[]}
export type CliReceipt={writesPerformed:0;graph?:CliGraph;proposal?:C4Plan}
export type CliTaskStatus={taskId:string;requestId:string;provider:CliProvider;model:string;type:string;tool?:string;status:'accepted'|'queued'|'started'|'completed'|'failed'|'cancelled'|'paused';cursor:number;grantRevision:number;elapsedMs:number;receipts:CliReceipt[];launchesLeft:number;toolsLeft:number;reason?:string|null;usage?:unknown;externalSession?:boolean;providerVerified?:false;autoLaunch?:false;actualMcp?:true|null;mcpInventoryObserved?:true|null;usageUnknown?:true}
export type CliExternalRevoked={taskId:string;status:'revoked-or-expired';externalSession:true;providerVerified:false;actualMcp:null;mcpInventoryObserved?:null}
export type CliStatus=CliTaskStatus|CliExternalRevoked
export type CliManualInstructions={shell:'PowerShell';tokenSetup:string;command:string;prompt:string;cleanup:string;warning:string}
export type CliManualTransport='http'|'stdio'
export type CliNativeSelection={installationId:string;provider:CliProvider;path:string;sha256:string;version:string;signer:string}
export type CliNativeAuthorization={installationId:string;workspaceBinding:string}
export type CliManualConnection={mcpUrl:string;transport:CliManualTransport;instructions:CliManualInstructions;native?:CliNativeSelection}
export const validManualModel=(model:string)=>/^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/.test(model)
const base='/api/v2/agent/cli/'
export class CliError extends Error {readonly status:number;constructor(status:number,message:string){super(message);this.status=status;this.name='CliError'}}
export class StdioUnavailable extends CliError {}
const fail=()=>new CliError(502,'未取得匹配当前任务的实际 CLI 回执，请重新检测。')
const obj=(v:unknown):v is Record<string,unknown>=>typeof v==='object'&&v!==null&&!Array.isArray(v)
const id=(v:unknown):v is string=>typeof v==='string'&&v.length>0&&v.length<=260&&!/[\u0000-\u001f]/.test(v)
const count=(v:unknown):v is number=>typeof v==='number'&&Number.isInteger(v)&&v>=0
const ids=(v:unknown):v is string[]=>Array.isArray(v)&&v.every(id)&&new Set(v).size===v.length
const provider=(v:unknown):v is CliProvider=>v==='codex'||v==='claude'
const nullableBoolean=(v:unknown)=>v===null||typeof v==='boolean'
const nullableString=(v:unknown)=>v===null||typeof v==='string'
const digest64=(v:unknown):v is string=>typeof v==='string'&&/^[0-9a-f]{64}$/.test(v)
function errorText(status:number,detail:unknown){
 if(detail==='isolation_required'||detail==='CLI execution disabled: trusted isolated provider is not configured')return '尚未配置可信隔离的 CLI 服务，无法执行。'
 if(typeof detail==='string'&&detail.startsWith('manual_installation_'))return '所选可信原生 CLI 已变更或与本次授权不符，请撤销旧授权后重新检测、选择。'
 if(detail==='not_logged_in')return '可信 CLI 还需要在其隔离配置中登录。'
 if(detail==='unsupported')return '当前 CLI 不支持所需工具协议。'
 if(status===401||status===403)return '当前工作区、CLI 权限或模型配置未获允许。'
 if(status===404)return '该任务或安装已不可用。可能已经重启。'
 if(status===409)return '当前授权、任务或服务已变化，请重新读取。'
 if(status===422)return '任务参数或明确费用授权未完整。'
 if(status===429)return '授权预算已不足，须重新授权。'
 return 'CLI 请求未完成，请稍后重新检测。'
}
async function post(a:CliAccess,route:string,body:object={},requireNoStore=false){
 const r=await fetch(base+route,{method:'POST',signal:a.signal,cache:'no-store',headers:{'Content-Type':'application/json','X-Session':a.token},body:JSON.stringify({path:a.path,...body})})
 const result=await r.json().catch(()=>null)
 if(route==='external/start'&&r.status===501&&result?.detail==='stdio_unavailable')
  throw new StdioUnavailable(501,'本机缺少同版适配器或 TLS-PSK 支持，尚未使用本次授权。可在可信本机选择 HTTP。')
 if(!r.ok)throw new CliError(r.status,errorText(r.status,result?.detail))
 if(requireNoStore&&!r.headers.get('Cache-Control')?.split(',').some(d=>d.trim().toLowerCase()==='no-store'))throw fail()
 return result as unknown
}
function parseReady(v:unknown):CliReady{
 if(!obj(v)||!provider(v.provider)||!id(v.status)||typeof v.enabled!=='boolean'||typeof v.canStart!=='boolean'||!nullableBoolean(v.actualMcp)||v.version!==undefined&&!nullableString(v.version)||
  v.models!==undefined&&!ids(v.models)||v.canStart&&!['probe_passed','mcp_observed'].includes(v.status)||v.enabled&&(v.status!=='mcp_observed'||v.actualMcp!==true)||v.status==='mcp_observed'&&(!v.enabled||v.actualMcp!==true))throw fail()
 return v as CliReady
}
function parseInstall(v:unknown):CliInstallation{
 if(!obj(v)||!provider(v.provider)||typeof v.installed!=='boolean'||!id(v.kind)||typeof v.trusted!=='boolean'||!(v.installId===null||id(v.installId))||
  !nullableString(v.path)||!nullableString(v.version)||!id(v.status)||!nullableBoolean(v.actualMcp)||v.canStart!==false||typeof v.selected!=='boolean'||
  v.trusted&&(!v.installed||!v.installId)||v.selected&&!v.trusted||
  v.sha256!==undefined&&v.sha256!==null&&!digest64(v.sha256)||v.signer!==undefined&&!nullableString(v.signer))throw fail()
 return v as CliInstallation
}
function checkRows<T extends {provider:CliProvider}>(v:unknown,parse:(value:unknown)=>T){
 if(!Array.isArray(v))throw fail()
 const result=v.map(parse)
 if(result.length!==2||new Set(result.map(r=>r.provider)).size!==2)throw fail()
 return result
}
export async function cliReady(a:CliAccess){return checkRows(await post(a,'ready'),parseReady)}
export async function cliDiscover(a:CliAccess,refresh=false){return checkRows(await post(a,'discover',{refresh}),parseInstall)}
export async function selectCliInstallation(a:CliAccess,installation:CliInstallation){
 if(!installation.trusted||!installation.installId)throw fail()
 const v=await post(a,'select',{provider:installation.provider,installationId:installation.installId})
 const result=parseInstall(v)
 if(result.provider!==installation.provider||result.installId!==installation.installId||!result.selected||!obj(v)||v.ready!==false)throw fail()
 const expected=nativeSelection(installation,false)
 if(expected&&JSON.stringify(nativeSelection(result))!==JSON.stringify(expected))throw fail()
 return result
}
const safeNativeLiteral=(value:unknown):value is string=>typeof value==='string'&&value.length>0&&value.length<=2048&&!/[\u0000-\u001f\u007f\u0085\u2018-\u201f\u2028\u2029]/.test(value)
const trustedNativeSigner=(value:unknown,p:CliProvider):value is string=>safeNativeLiteral(value)&&(p==='codex'?/^CN="OpenAI OpCo, LLC"(?:,|$)/.test(value):/^CN="?Anthropic(?:,? PBC)?"?(?:,|$)/i.test(value)&&/(?:^|,\s*)O="?Anthropic(?:,? PBC)?"?(?:,|$)/i.test(value))
export function nativeSelection(v:CliInstallation|undefined,requireSelected=true):CliNativeSelection|undefined{
 if(!v?.trusted||requireSelected&&!v.selected||!v.installId||!digest64(v.installId)||!digest64(v.sha256)||!safeManualPath(v.path,v.provider+'.exe')||
  !safeNativeLiteral(v.path)||typeof v.version!=='string'||!/^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$/.test(v.version)||!trustedNativeSigner(v.signer,v.provider))return undefined
 return {installationId:v.installId,provider:v.provider,path:v.path,sha256:v.sha256,version:v.version,signer:v.signer}
}
const psLiteral=(value:string)=>"'"+value.replaceAll("'","''")+"'"
// Fixed source only; QueryDosDeviceW reads the current DOS mapping, not the target.
const localVolumeGuardSource=String.raw`using System;
using System.Runtime.InteropServices;
using System.Text.RegularExpressions;
public static class CognisphereLocalVolumeGuard {
  [DllImport("kernel32.dll", EntryPoint="QueryDosDeviceW", CharSet=CharSet.Unicode, ExactSpelling=true, SetLastError=true)]
  private static extern uint QueryDosDevice(string name, IntPtr target, uint count);
  public static bool IsPhysicalVolume(string name) {
    if (name == null || name.Length != 2 || name[1] != ':') return false;
    const int capacity = 32768;
    IntPtr target = Marshal.AllocHGlobal(capacity * 2);
    try {
      uint count = QueryDosDevice(name, target, (uint)capacity);
      if (count == 0 || count > capacity) return false;
      string mappings = Marshal.PtrToStringUni(target, (int)count);
      int end = mappings.IndexOf('\0');
      if (end <= 0) return false;
      return Regex.IsMatch(mappings.Substring(0, end), @"\A\\Device\\HarddiskVolume[0-9]+\z", RegexOptions.CultureInvariant);
    } finally { Marshal.FreeHGlobal(target); }
  }
}`
function nativeCommand(native:CliNativeSelection,nativeArgv:string){
 // All literals are host-derived and verified; stop-parsing applies only to
 // the existing native argument tail, not to the selected path expression.
 // Recheck file identity in the user's terminal; no PATH/global config change.
 return "& { $PSNativeCommandArgumentPassing='Legacy'; $exe="+psLiteral(native.path)+"; "+
  "$root=[IO.Path]::GetPathRoot([IO.Path]::GetFullPath($exe)); if ([IO.DriveInfo]::new($root).DriveType -ne [IO.DriveType]::Fixed) { throw 'Native CLI is not on a local fixed drive; revoke this task.' }; "+
  "$guardName='CognisphereLocalVolumeGuard'+[Guid]::NewGuid().ToString('N'); $guardSource="+psLiteral(localVolumeGuardSource.replaceAll('\n',' '))+".Replace('CognisphereLocalVolumeGuard',$guardName); "+
  "$guardType=Microsoft.PowerShell.Utility\\Add-Type -TypeDefinition $guardSource -PassThru -ErrorAction Stop; if (-not ($guardType::IsPhysicalVolume($root.Substring(0,2)))) { throw 'Native CLI DOS drive mapping is redirected or unknown; revoke this task.' }; "+
  "$item=Microsoft.PowerShell.Management\\Get-Item -LiteralPath $root -Force -ErrorAction Stop; if (!$item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Native CLI redirected root; revoke this task.' }; "+
  "foreach ($segment in $exe.Substring(3).Split('/')) { if (!$item.PSIsContainer) { throw 'Native CLI parent changed; revoke this task.' }; $item=Microsoft.PowerShell.Management\\Get-Item -LiteralPath ([IO.Path]::Combine($item.FullName,$segment)) -Force -ErrorAction Stop; if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Native CLI redirected; revoke this task.' } }; "+
  "if ($item.PSIsContainer -or $item.Name -ine "+psLiteral(native.provider+'.exe')+") { throw 'Native CLI changed; revoke this task.' }; "+
  "$sig=Microsoft.PowerShell.Security\\Get-AuthenticodeSignature -LiteralPath $exe -ErrorAction Stop; if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -cne "+psLiteral(native.signer)+
  " -or (Microsoft.PowerShell.Utility\\Get-FileHash -LiteralPath $exe -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant() -cne "+psLiteral(native.sha256)+") { throw 'Native CLI signature or hash changed; revoke this task.' }; "+
  "& $exe --% "+nativeArgv+"\n}"
}
export async function startCliTask(a:CliAccess,input:CliStartInput):Promise<CliAccepted>{
 const v=await post(a,'start',input)
 if(!obj(v)||!id(v.taskId)||v.grantRevision!==input.grantRevision+1||v.usageUnknown!==true||v.status!=='queued'||v.externalSession===true||'token' in v)throw fail()
 return {taskId:v.taskId,grantRevision:v.grantRevision,usageUnknown:true,status:'queued'}
}
/** A user-run session never launches an executable or requests an account/key. Its
 * one-time secret is returned separately from receipt/commands and never sent back. */
export async function startManualCliTask(a:CliAccess,input:CliStartInput,transport:CliManualTransport='http',native?:CliNativeSelection,authNative?:CliNativeAuthorization){
 if(!validManualModel(input.model))throw fail()
 if(input.installationId?(!native||!authNative||native.installationId!==input.installationId||authNative.installationId!==input.installationId||native.provider!==input.provider||
  !digest64(native.installationId)||!digest64(native.sha256)||!digest64(authNative.workspaceBinding)||!safeManualPath(native.path,native.provider+'.exe')||!safeNativeLiteral(native.path)||typeof native.version!=='string'||!/^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$/.test(native.version)||!trustedNativeSigner(native.signer,native.provider)):(native||authNative))throw fail()
 const v=await post(a,'external/start',{...input,userRunsAgent:true,...(transport==='stdio'?{transport}:{})},true)
 if(!obj(v)||!id(v.taskId)||v.grantRevision!==input.grantRevision+1||v.usageUnknown!==true||v.status!=='queued'||
  v.externalSession!==true||v.providerVerified!==false||v.actualMcp!==null||v.mcpInventoryObserved!=null||v.autoLaunch!==false||
  typeof v.token!=='string'||!/^[A-Za-z0-9_-]{43}$/.test(v.token)||typeof v.mcpUrl!=='string'||!obj(v.instructions))throw fail()
 const match=/^http:\/\/127\.0\.0\.1:([1-9][0-9]{0,4})\/mcp$/.exec(v.mcpUrl)
 if(!match||Number(match[1])>65535)throw fail()
 const token=v.token,url=v.mcpUrl,i=v.instructions
 if(native&&authNative){
  const b={installationId:native.installationId,path:native.path,sha256:native.sha256,version:native.version,signer:native.signer,
   workspaceBinding:authNative.workspaceBinding,taskId:v.taskId,requestId:input.requestId,grantId:input.grantId,
   grantRevision:v.grantRevision,scopeId:input.scopeId,provider:input.provider,model:input.model,goal:input.goal}
  const descriptor=v.manualNative
  if(!obj(descriptor)||Object.keys(descriptor).length!==Object.keys(b).length||Object.entries(b).some(([key,value])=>descriptor[key]!==value)||Object.values(b).some(x=>typeof x==='string'&&x.includes(token)))throw fail()
 }else if('manualNative' in v)throw fail()
 const tools=input.goal==='expand'?['knowledge_query','knowledge_expand','knowledge_graph_list','proposal_preview']:['universe_list','universe_draft_create','proposal_preview']
 const codex=input.provider==='codex'
 const model=['--model',input.model]
 const allowedTools=[...tools,'external_task_read','external_task_finish'].map(n=>'mcp__sky__'+n).join(',')
 const flags=codex?['--sandbox','read-only','--ask-for-approval','never',...model]:
  [...model,'--tools','','--permission-mode','dontAsk','--allowedTools',allowedTools,'--strict-mcp-config']
 let config:string[]
 let expectedCommand=''
 if(transport==='stdio'){
  const stdio=v.stdio
  const binding={taskId:v.taskId,requestId:input.requestId,grantId:input.grantId,scopeId:input.scopeId,provider:input.provider,model:input.model,goal:input.goal}
  if(!obj(stdio)||Object.keys(stdio).length!==Object.keys(binding).length+2||Object.entries(binding).some(([key,value])=>stdio[key]!==value)||
   !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v.taskId)||
   !safeManualPath(stdio.python,'python.exe')||!safeManualPath(stdio.adapter,'cli_mcp_stdio.py'))throw fail()
  const args=['-I','-B',stdio.adapter,match[1],v.taskId]
  config=codex?['-c','mcp_servers.sky.command='+JSON.stringify(stdio.python),'-c','mcp_servers.sky.args='+JSON.stringify(args),'-c','mcp_servers.sky.env_vars=["SKY_MCP_TOKEN"]']:
   ['--mcp-config',JSON.stringify({mcpServers:{sky:{type:'stdio',command:stdio.python,args}}})]
 }else{
  if('stdio' in v)throw fail()
  config=codex?['-c','mcp_servers.sky.url='+JSON.stringify(url),'-c','mcp_servers.sky.bearer_token_env_var="SKY_MCP_TOKEN"']:
   ['--mcp-config',JSON.stringify({mcpServers:{sky:{type:'http',url,headers:{Authorization:'Bearer ${SKY_MCP_TOKEN}'}}}})]
  // Pin the legacy instruction wire format, including which argv values are quoted.
  const quoted=['--model','--tools','--allowedTools','--mcp-config','-c']
  const argv=[...flags,...config]
  const legacy=argv.map((value,index)=>quoted.includes(argv[index-1])?"'"+value+"'":value)
  expectedCommand=[input.provider,...legacy].join(' ')
 }
 const expected:CliManualInstructions={shell:'PowerShell',tokenSetup:'$env:SKY_MCP_TOKEN = [System.Net.NetworkCredential]::new("", (Read-Host "Paste this expiring task token" -AsSecureString)).Password',
  command:expectedCommand,prompt:'Call sky external_task_read first. Use only its allowed sky tools to complete this task. Call external_task_finish after all required tool receipts.',
  cleanup:'Remove-Item Env:SKY_MCP_TOKEN',warning:'Run yourself in a trusted signed-in CLI. Product does not start, inspect or sandbox this process; its local permissions and billing are yours. Do not share the token.'}
 if(Object.keys(expected).some(k=>i[k]!==expected[k as keyof CliManualInstructions])||Object.values(i).some(x=>typeof x!=='string'||x.includes(token)))throw fail()
 const receipt:CliAccepted={taskId:v.taskId,grantRevision:v.grantRevision,usageUnknown:true,status:'queued',externalSession:true}
 // --% passes a Win32 argument tail without legacy PowerShell dropping
 // empty arguments or mangling embedded quotes. Reject % expansion and all
 // backslashes rather than incompletely escaping future argument shapes.
 const argv=[...flags,...config]
 if(argv.some(value=>/[\\%\r\n\0]/.test(value)||value.includes(token)))throw fail()
 const nativeArgv=argv.map(value=>'"'+value.replaceAll('"',String.fromCharCode(92)+'"')+'"').join(' ')
 const executable=input.provider==='codex'?'codex.exe':'claude.exe'
 const command=native?nativeCommand(native,nativeArgv):"& { $PSNativeCommandArgumentPassing='Legacy'; & (Get-Command -Name '"+executable+"' -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source --% "+nativeArgv+"\n}"
 const connection:CliManualConnection={mcpUrl:url,transport,instructions:{...expected,command},...(native?{native}:{})}
 return {receipt,connection,secret:token}
}
function safeManualPath(value:unknown,filename:string):value is string{
 if(typeof value!=='string'||value.length>1024||!(/^[A-Za-z]:\//.test(value))||/[\\%<>:"|?*&$`;\u0000-\u001f\u007f\u0085\u2028\u2029]/.test(value.slice(3)))return false
 const parts=value.slice(3).split('/')
 return parts.at(-1)?.toLowerCase()===filename&&parts.every(part=>part.length>0&&!/[. ]$/.test(part)&&!(/^(?:CON|PRN|AUX|NUL|COM[1-9\u00b9\u00b2\u00b3]|LPT[1-9\u00b9\u00b2\u00b3])(?:\.|$)/i.test(part)))
}
function graph(value:unknown):CliGraph{
 if(!obj(value)||!id(value.id)||typeof value.goal!=='string'||!count(value.version)||value.version<1||
  !ids(value.galaxyIds)||!Array.isArray(value.nodes)||!value.nodes.every(n=>obj(n)&&id(n.id)&&typeof n.title==='string')||
  !Array.isArray(value.edges)||!value.edges.every(e=>obj(e)&&id(e.id)&&id(e.sourceId)&&id(e.targetId)&&typeof e.kind==='string')||
  !ids(value.nodes.map(n=>n.id))||!ids(value.edges.map(e=>e.id)))throw fail()
 const all=new Set(value.nodes.map(n=>n.id))
 if(value.edges.some(e=>e.sourceId===e.targetId||!all.has(e.sourceId)||!all.has(e.targetId)))throw fail()
 return value as CliGraph
}
function plan(value:unknown,scopeId:string):C4Plan{
 if(!obj(value)||!id(value.proposalId)||!count(value.version)||value.version<1||value.status!=='preview'||
  value.scopeId!==scopeId||value.mode!=='domain'||value.origin!=='native'||!ids(value.selected)||
  !Array.isArray(value.items)||!Array.isArray(value.blocking)||!Array.isArray(value.bodiesBefore)||!Array.isArray(value.bodiesAfter)||
  typeof value.title!=='string')throw fail()
 return value as C4Plan
}
function receipt(value:unknown,scopeId:string):CliReceipt{
 if(!obj(value)||value.writesPerformed!==0)throw fail()
 return {writesPerformed:0,...(value.graph?{graph:graph(value.graph)}:{}),...(value.proposal?{proposal:plan(value.proposal,scopeId)}:{})}
}
const taskRoute=(taskId:string,action:string)=>encodeURIComponent(taskId)+'/'+action
export async function cliTaskStatus(a:CliAccess,task:CliAccepted,input:CliStartInput){
 const v=await post(a,taskRoute(task.taskId,'status'))
 if(obj(v)&&task.externalSession&&v.status==='revoked-or-expired'&&v.taskId===task.taskId&&v.externalSession===true&&v.providerVerified===false&&v.actualMcp===null&&v.mcpInventoryObserved==null&&!('receipts' in v)&&!('token' in v))return v as CliExternalRevoked
 if(!obj(v)||v.taskId!==task.taskId||v.requestId!==input.requestId||v.provider!==input.provider||v.model!==input.model||
  v.grantRevision!==task.grantRevision||!count(v.cursor)||!count(v.elapsedMs)||!count(v.launchesLeft)||!count(v.toolsLeft)||
  typeof v.type!=='string'||typeof v.status!=='string'||!['accepted','queued','started','completed','failed','cancelled','paused'].includes(v.status)||
  !Array.isArray(v.receipts)||'token' in v||'instructions' in v||'mcpUrl' in v||
  (task.externalSession?(v.externalSession!==true||v.providerVerified!==false||v.autoLaunch!==false||v.usageUnknown!==true||(v.mcpInventoryObserved!=null&&v.mcpInventoryObserved!==true)||v.actualMcp!==true&&v.actualMcp!==null||v.status==='completed'&&v.actualMcp!==true):v.externalSession===true))throw fail()
 return {...v,receipts:v.receipts.map(r=>receipt(r,input.scopeId))} as CliTaskStatus
}
export async function cancelCliTask(a:CliAccess,taskId:string){
 const v=await post(a,taskRoute(taskId,'cancel'))
 if(!obj(v)||v.taskId!==taskId||v.status!=='cancel-requested')throw fail()
 return v
}
export async function publishCliGraph(a:CliAccess,taskId:string,candidate:CliGraph){
 const v=graph(await post(a,taskRoute(taskId,'publish'),{graphId:candidate.id,version:candidate.version}))
 if(v.id!==candidate.id||v.version!==candidate.version||v.nodes.length!==candidate.nodes.length||v.edges.length!==candidate.edges.length||
  candidate.nodes.some(n=>!v.nodes.some(m=>m.id===n.id&&m.title===n.title))||
  candidate.edges.some(e=>!v.edges.some(m=>m.id===e.id&&m.sourceId===e.sourceId&&m.targetId===e.targetId&&m.kind===e.kind)))throw fail()
 return v
}
export async function previewCliSelection(a:CliAccess,taskId:string,scopeId:string,candidate:CliGraph,selected:string[],planetId:string){
 if(!ids(selected)||!selected.length||selected.length>100||selected.some(id=>!candidate.nodes.some(n=>n.id===id)))throw fail()
 const result=plan(await post(a,taskRoute(taskId,'preview'),{graphId:candidate.id,version:candidate.version,selected,planetId}),scopeId)
 if(selected.some(id=>!result.selected.includes(id))||result.selected.some(id=>!selected.includes(id)&&id!=='galaxy'&&id!=='planet'))throw fail()
 return result
}
export async function activateCliProposal(a:CliAccess,taskId:string,scopeId:string,candidate:C4Plan){
 const result=plan(await post(a,taskRoute(taskId,'activate'),{proposalId:candidate.proposalId,version:candidate.version}),scopeId)
 if(result.proposalId!==candidate.proposalId||result.version!==candidate.version||result.selected.length!==candidate.selected.length||
  candidate.selected.some(id=>!result.selected.includes(id)))throw fail()
 return result
}


export type CliAuthorizationInput={provider:CliProvider;model:string;goal:CliGoal;galaxyIds:string[];noteIds?:string[];maxInputChars?:number;maxOutputTokens?:number;ttlSeconds?:number;allowUnknownBilling:true;allowDomainPreview:true;installationId?:string}
export type CliGrantView={id:string;version:number;state:'active'|'revoked'|'expired'|'scope-changed';scopeId:string;purpose:'task';transport:'codex-cli'|'claude-cli';model:string;allowPaid:boolean;expiresAt:number;remaining:{calls:number;inputChars:number;outputTokens:number;feeCents:number|null}}
export type CliAuthorization={scopeId:string;grantId:string;grantRevision:number;scope:{id:string;galaxyIds:string[];noteIds?:string[]};grant:CliGrantView;usageUnknown:true;externalSession?:boolean;manualNative?:CliNativeAuthorization}
function grantView(v:unknown,idExpected:string,scopeId:string,transport:CliGrantView['transport'],model:string):CliGrantView{
 if(!obj(v)||v.id!==idExpected||v.scopeId!==scopeId||v.purpose!=='task'||v.transport!==transport||v.model!==model||v.allowPaid!==true||!count(v.version)||v.version<1||
  !['active','revoked','expired','scope-changed'].includes(String(v.state))||typeof v.expiresAt!=='number'||!Number.isFinite(v.expiresAt)||
  !obj(v.remaining)||!count(v.remaining.calls)||!count(v.remaining.inputChars)||!count(v.remaining.outputTokens)||v.remaining.feeCents!==null&&!count(v.remaining.feeCents))throw fail()
 return v as CliGrantView
}
export async function authorizeCli(a:CliAccess,input:CliAuthorizationInput):Promise<CliAuthorization>{return authorizeTransport(a,input,false)}
export async function authorizeManualCli(a:CliAccess,input:CliAuthorizationInput):Promise<CliAuthorization>{if(!validManualModel(input.model)||input.installationId!==undefined&&!digest64(input.installationId))throw fail();return authorizeTransport(a,input,true)}
async function authorizeTransport(a:CliAccess,input:CliAuthorizationInput,manual:boolean):Promise<CliAuthorization>{
 const v=await post(a,manual?'external/authorize':'authorize',manual?{...input,userRunsAgent:true}:input)
 const scope=obj(v)?v.scope:undefined
 if(!obj(v)||!id(v.scopeId)||!id(v.grantId)||!count(v.grantRevision)||v.usageUnknown!==true||(manual?v.externalSession!==true:v.externalSession===true)||'token' in v||!obj(scope)||scope.id!==v.scopeId||scope.transport!==input.provider+"-cli"||scope.model!==input.model||scope.parentId!==null||scope.active!==true||
  !ids(scope.galaxyIds)||scope.galaxyIds.length!==input.galaxyIds.length||!input.galaxyIds.every(id=>scope.galaxyIds instanceof Array&&scope.galaxyIds.includes(id))||
  (scope.noteIds!==undefined&&(!ids(scope.noteIds)||scope.noteIds.length!==(input.noteIds?.length??0)||!scope.noteIds.every(id=>input.noteIds?.includes(id)))))throw fail()
 const grant=grantView(v.grant,v.grantId,v.scopeId,input.provider+"-cli" as CliGrantView["transport"],input.model)
 if(grant.version!==v.grantRevision||grant.state!=='active'||grant.remaining.feeCents!==null||grant.remaining.calls!==1)throw fail()
 const mn=v.manualNative
 if(manual&&input.installationId){if(!obj(mn)||Object.keys(mn).length!==2||mn.installationId!==input.installationId||!digest64(mn.workspaceBinding))throw fail()}
 else if('manualNative' in v)throw fail()
 return {...v,grant} as CliAuthorization
}
export async function revokeCliAuthorization(a:CliAccess,auth:CliAuthorization,version:number){
 const r=await fetch('/api/v2/agent/grants/'+encodeURIComponent(auth.grantId)+'/revoke',{method:'POST',signal:a.signal,cache:'no-store',
  headers:{'Content-Type':'application/json','X-Session':a.token},body:JSON.stringify({path:a.path,version})})
 const result=await r.json().catch(()=>null)
 if(!r.ok)throw new CliError(r.status,errorText(r.status,result?.detail))
 const receipt=grantView(result,auth.grantId,auth.scopeId,auth.grant.transport,auth.grant.model)
 if(receipt.state==='active')throw fail()
 return receipt
}


export async function queryCliAuthorization(a:CliAccess,auth:CliAuthorization){
 const r=await fetch('/api/v2/agent/grants/'+encodeURIComponent(auth.grantId)+'/query',{method:'POST',signal:a.signal,cache:'no-store',
  headers:{'Content-Type':'application/json','X-Session':a.token},body:JSON.stringify({path:a.path})})
 const result=await r.json().catch(()=>null)
 if(!r.ok)throw new CliError(r.status,errorText(r.status,result?.detail))
 return grantView(result,auth.grantId,auth.scopeId,auth.grant.transport,auth.grant.model)
}
