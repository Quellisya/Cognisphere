/** Host CLI endpoints. No browser-supplied binary paths, environment variables,
 * credentials or MCP transport tokens. Only verified installed IDs are selected. */
import type {C4Plan} from './C4DomainClient'
export type CliProvider='codex'|'claude'
export type CliGoal='expand'|'draft'
export type CliAccess={path:string;token:string;signal?:AbortSignal}
export type CliReady={provider:CliProvider;status:string;enabled:boolean;canStart:boolean;actualMcp:boolean|null;version?:string|null;models?:string[]}
export type CliInstallation={provider:CliProvider;installed:boolean;kind:string;trusted:boolean;installId:string|null;path:string|null;version:string|null;status:string;actualMcp:boolean|null;canStart:boolean;selected:boolean}
export type CliStartInput={requestId:string;grantId:string;grantRevision:number;scopeId:string;provider:CliProvider;model:string;goal:CliGoal;intent:string;timeout?:number;shareTitles:boolean;allowUnknownBilling:boolean}
export type CliAccepted={taskId:string;grantRevision:number;usageUnknown:true;status:'queued'}
export type CliNode={id:string;title:string;reason?:string}
export type CliGraph={id:string;goal:string;version:number;nodes:CliNode[];edges:{id:string;sourceId:string;targetId:string;kind:string}[];galaxyIds:string[]}
export type CliReceipt={writesPerformed:0;graph?:CliGraph;proposal?:C4Plan}
export type CliTaskStatus={taskId:string;requestId:string;provider:CliProvider;model:string;type:string;tool?:string;status:'accepted'|'queued'|'started'|'completed'|'failed'|'cancelled'|'paused';cursor:number;grantRevision:number;elapsedMs:number;receipts:CliReceipt[];launchesLeft:number;toolsLeft:number;reason?:string|null;usage?:unknown}
const base='/api/v2/agent/cli/'
export class CliError extends Error {constructor(readonly status:number,message:string){super(message);this.name='CliError'}}
const fail=()=>new CliError(502,'未取得匹配当前任务的实际 CLI 回执，请重新检测。')
const obj=(v:unknown):v is Record<string,unknown>=>typeof v==='object'&&v!==null&&!Array.isArray(v)
const id=(v:unknown):v is string=>typeof v==='string'&&v.length>0&&v.length<=260&&!/[\u0000-\u001f]/.test(v)
const count=(v:unknown):v is number=>typeof v==='number'&&Number.isInteger(v)&&v>=0
const ids=(v:unknown):v is string[]=>Array.isArray(v)&&v.every(id)&&new Set(v).size===v.length
const provider=(v:unknown):v is CliProvider=>v==='codex'||v==='claude'
const nullableBoolean=(v:unknown)=>v===null||typeof v==='boolean'
const nullableString=(v:unknown)=>v===null||typeof v==='string'
function errorText(status:number,detail:unknown){
 if(detail==='isolation_required'||detail==='CLI execution disabled: trusted isolated provider is not configured')return '尚未配置可信隔离的 CLI 服务，无法执行。'
 if(detail==='not_logged_in')return '可信 CLI 还需要在其隔离配置中登录。'
 if(detail==='unsupported')return '当前 CLI 不支持所需工具协议。'
 if(status===401||status===403)return '当前工作区、CLI 权限或模型配置未获允许。'
 if(status===404)return '该任务或安装已不可用。可能已经重启。'
 if(status===409)return '当前授权、任务或服务已变化，请重新读取。'
 if(status===422)return '任务参数或明确费用授权未完整。'
 if(status===429)return '授权预算已不足，须重新授权。'
 return 'CLI 请求未完成，请稍后重新检测。'
}
async function post(a:CliAccess,route:string,body:object={}){
 const r=await fetch(base+route,{method:'POST',signal:a.signal,cache:'no-store',headers:{'Content-Type':'application/json','X-Session':a.token},body:JSON.stringify({path:a.path,...body})})
 const result=await r.json().catch(()=>null)
 if(!r.ok)throw new CliError(r.status,errorText(r.status,result?.detail))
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
  v.trusted&&(!v.installed||!v.installId)||v.selected&&!v.trusted)throw fail()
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
 return result
}
export async function startCliTask(a:CliAccess,input:CliStartInput){
 const v=await post(a,'start',input)
 if(!obj(v)||!id(v.taskId)||v.grantRevision!==input.grantRevision+1||v.usageUnknown!==true||v.status!=='queued')throw fail()
 return v as CliAccepted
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
 if(!obj(v)||v.taskId!==task.taskId||v.requestId!==input.requestId||v.provider!==input.provider||v.model!==input.model||
  v.grantRevision!==task.grantRevision||!count(v.cursor)||!count(v.elapsedMs)||!count(v.launchesLeft)||!count(v.toolsLeft)||
  typeof v.type!=='string'||typeof v.status!=='string'||!['accepted','queued','started','completed','failed','cancelled','paused'].includes(v.status)||
  !Array.isArray(v.receipts))throw fail()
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


export type CliAuthorizationInput={provider:CliProvider;model:string;goal:CliGoal;galaxyIds:string[];noteIds?:string[];maxInputChars?:number;maxOutputTokens?:number;ttlSeconds?:number;allowUnknownBilling:true;allowDomainPreview:true}
export type CliGrantView={id:string;version:number;state:'active'|'revoked'|'expired'|'scope-changed';scopeId:string;purpose:'task';transport:'codex-cli'|'claude-cli';model:string;allowPaid:boolean;expiresAt:number;remaining:{calls:number;inputChars:number;outputTokens:number;feeCents:number|null}}
export type CliAuthorization={scopeId:string;grantId:string;grantRevision:number;scope:{id:string;galaxyIds:string[];noteIds?:string[]};grant:CliGrantView;usageUnknown:true}
function grantView(v:unknown,idExpected:string,scopeId:string,transport:CliGrantView['transport'],model:string):CliGrantView{
 if(!obj(v)||v.id!==idExpected||v.scopeId!==scopeId||v.purpose!=='task'||v.transport!==transport||v.model!==model||v.allowPaid!==true||!count(v.version)||v.version<1||
  !['active','revoked','expired','scope-changed'].includes(String(v.state))||typeof v.expiresAt!=='number'||!Number.isFinite(v.expiresAt)||
  !obj(v.remaining)||!count(v.remaining.calls)||!count(v.remaining.inputChars)||!count(v.remaining.outputTokens)||v.remaining.feeCents!==null&&!count(v.remaining.feeCents))throw fail()
 return v as CliGrantView
}
export async function authorizeCli(a:CliAccess,input:CliAuthorizationInput):Promise<CliAuthorization>{
 const v=await post(a,'authorize',input)
 const scope=obj(v)?v.scope:undefined
 if(!obj(v)||!id(v.scopeId)||!id(v.grantId)||!count(v.grantRevision)||v.usageUnknown!==true||!obj(scope)||scope.id!==v.scopeId||scope.transport!==input.provider+"-cli"||scope.model!==input.model||scope.parentId!==null||scope.active!==true||
  !ids(scope.galaxyIds)||scope.galaxyIds.length!==input.galaxyIds.length||!input.galaxyIds.every(id=>scope.galaxyIds instanceof Array&&scope.galaxyIds.includes(id))||
  (scope.noteIds!==undefined&&(!ids(scope.noteIds)||scope.noteIds.length!==(input.noteIds?.length??0)||!scope.noteIds.every(id=>input.noteIds?.includes(id)))))throw fail()
 const grant=grantView(v.grant,v.grantId,v.scopeId,input.provider+"-cli" as CliGrantView["transport"],input.model)
 if(grant.version!==v.grantRevision||grant.state!=='active'||grant.remaining.feeCents!==null||grant.remaining.calls!==1)throw fail()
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
