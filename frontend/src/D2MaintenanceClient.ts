import type {C3EvidenceSource} from './C3EvidenceReader'

export type D2Access={path:string;token:string;signal?:AbortSignal}
export type D2ScanMode='full'|'incremental'
export type D2JobStatus='indexing'|'running'|'paused'|'cancelled'|'completed'|'failed'
export type D2Job={
 id:string;status:D2JobStatus;revision:number;generation:number;mode:D2ScanMode
 worksetRevision:string|null;cursor:string|number|null;total:number|null
 processed:number;scanned:number;failed:number;skipped:number;pending:number|null;unvisited:number|null
 batchSize:number;maxItems:number;runProcessed:number;reason?:string;createdAt?:number|string;updatedAt?:number|string
 modelCalls:number;affectedIds?:string[];affectedTruncated?:boolean;affectedReasons?:Record<string,string[]|string>;failures?:unknown[];skippedReasons?:unknown[]
}
export type D2Settings={revision:number;autoEnabled:boolean;periodMinutes:number;batchSize:number;maxItemsPerRun:number;
 localOnly:boolean;modelCallsAllowed:boolean;onlineBudget:number}
export type D2SettingsInput=Pick<D2Settings,'autoEnabled'|'periodMinutes'|'batchSize'|'maxItemsPerRun'>
export type D2State={
 workspaceId:string;activeJob:D2Job|null;job:D2Job|null;jobs:D2Job[];settings:D2Settings
 index:{revision:string|null;total:number|null;counts?:Record<string,number>;dirtyCount:number;parsedFiles?:number;statFiles?:number}
 usage:{modelCalls:number;onlineCalls:number;cost:number}
}
export type D2SuggestionStatus='pending'|'snoozed'|'ignored'|'expired'|'reviewed'
export type D2Evidence={noteId:string;sourceVersion:string;offset:number;length:number;independence?:string;reason?:string;canRead?:boolean;sourceIdentity?:string}
export type D2SourceState={proofId?:string;noteId?:string;sourceVersion?:string;currentVersion?:string;offset?:number;length?:number;
 method?:string;originIds?:string[];valid?:boolean;independent?:boolean;withdrawn?:boolean;stance?:string}
export type D2ProofDetails={state?:string;claimSupported?:boolean;required?:boolean;independentSupport?:number;
 sourceStates?:D2SourceState[];unavailableSources?:number;omittedSources?:number;proofRevision?:string}
export type D2Endpoint={knowledgeId?:string;noteId?:string;title:string;planetIds:string[]}
export type D2Suggestion={
 id:string;revision:number;kind:string;status:D2SuggestionStatus;claim:string;conditions:string;reason?:string
 endpoints:D2Endpoint[];evidence:D2Evidence[];sourceRevision?:string|null;fingerprint?:string;sourceVersions?:unknown;relationId?:string;details?:D2ProofDetails
 canPreview:boolean;blocking:string[];changeId?:string;proposalId?:string;
 receipt?:{changeId?:string;proposalId?:string};snoozeUntil?:number|null;expiresAt?:number|null
}
export type D2SuggestionPage={items:D2Suggestion[];nextCursor?:string|null;total:number;totalIsLedgerCount?:boolean}
export type D2SuggestionQuery={status?:D2SuggestionStatus;cursor?:string;limit?:number;id?:string;kind?:string;endpointId?:string}
export type D2SuggestionDraft={claim:string;conditions:string;relationKind?:'依赖'|'应用'|'对比';noteId:string;sourceVersion:string;offset:number;length:number;confirmOriginal:true}
export type D2Preview={proposalId:string;version:number;suggestionId:string;suggestionRevision:number;suggestionFingerprint?:string}
export type D2MaintenanceTarget={suggestionId?:string;jobId?:string;tab?:'scan'|'suggestions'}
export class D2MaintenanceError extends Error{
 constructor(message:string,readonly status:number){super(message);this.name='D2MaintenanceError'}
}
const base='/api/v2/maintenance'
const segment=(value:string)=>'/'+encodeURIComponent(value)
const statuses:readonly D2JobStatus[]=['indexing','running','paused','cancelled','completed','failed']
const suggestionStatuses:readonly D2SuggestionStatus[]=['pending','snoozed','ignored','expired','reviewed']
const validCount=(value:unknown):value is number=>Number.isSafeInteger(value)&&Number(value)>=0
const invalid=(message:string)=>new D2MaintenanceError(message,502)
const record=(value:unknown):value is Record<string,unknown>=>!!value&&typeof value==='object'&&!Array.isArray(value)
function textOf(detail:unknown):string{
 if(typeof detail==='string')return detail
 if(record(detail)){
  if(typeof detail.message==='string')return detail.message
  if(Array.isArray(detail.blocking))return detail.blocking.filter(x=>typeof x==='string').join('；')
 }
 return ''
}
async function post<T>({path,token,signal}:D2Access,route:string,data:Record<string,unknown>={}):Promise<T>{
 const response=await fetch(base+route,{method:'POST',cache:'no-store',signal,
  headers:{'X-Session':token,'Content-Type':'application/json'},body:JSON.stringify({path,...data})})
 const result=await response.json().catch(()=>null)
 if(!response.ok)throw new D2MaintenanceError(textOf(result?.detail)||(response.status===409?'来源、状态或版本已变化，请重新读取。':'未获得实际维护回执，请重新读取。'),response.status)
 if(!record(result))throw invalid('维护服务返回的记录不完整。')
 return result as T
}
function asJob(value:D2Job):D2Job{
 if(!record(value)||typeof value.id!=='string'||!value.id||!validCount(value.revision)||!statuses.includes(value.status)||
    !['full','incremental'].includes(value.mode)||value.total!==null&&!validCount(value.total)||
    ![value.processed,value.scanned,value.failed,value.skipped].every(validCount)||
    value.processed!==value.scanned+value.failed+value.skipped||value.total!==null&&value.processed>value.total)
    throw invalid('任务进度或版本不完整，不宜继续操作。')
 return value
}
function asSuggestion(value:D2Suggestion):D2Suggestion{
 if(!record(value)||typeof value.id!=='string'||!value.id||!validCount(value.revision)||!suggestionStatuses.includes(value.status)||
    typeof value.claim!=='string'||typeof value.conditions!=='string'||!Array.isArray(value.endpoints)||!Array.isArray(value.evidence)||
    !Array.isArray(value.blocking)||typeof value.canPreview!=='boolean')throw invalid('建议缺少真实身份、版本或状态。')
 return value
}
function asState(value:D2State):D2State{
 if(typeof value.workspaceId!=='string'||!Array.isArray(value.jobs)||!record(value.settings)||!validCount(value.settings.revision)||
    !record(value.index)||!record(value.usage))throw invalid('维护中心未返回当前工作区状态。')
 value.jobs.forEach(asJob)
 if(value.activeJob)asJob(value.activeJob)
 if(value.job)asJob(value.job)
 return value
}
export async function readD2State(access:D2Access):Promise<D2State>{
 return asState(await post<D2State>(access,'/state'))
}
export async function startD2Scan(access:D2Access,mode:D2ScanMode,requestId:string){
 const value=asState(await post<D2State>(access,'/scan/start',{mode,requestId}))
 if(!value.job||value.job.mode!==mode)throw invalid('未获得匹配的实际启动任务回执。')
 return value
}
export async function changeD2Scan(access:D2Access,job:D2Job,action:'pause'|'resume'|'cancel'){
 const value=asState(await post<D2State>(access,'/scan'+segment(job.id)+'/'+action,{revision:job.revision}))
 const actual=value.jobs.find(item=>item.id===job.id)??value.job
 if(!actual||actual.id!==job.id||actual.revision<job.revision)throw invalid('返回的任务身份或版本不符，请刷新维护中心。')
 return {...value,job:actual}
}
export async function saveD2Settings(access:D2Access,revision:number,settings:D2SettingsInput){
 return asState(await post<D2State>(access,'/settings',{...settings,revision}))
}
export async function readD2Suggestions(access:D2Access,query:D2SuggestionQuery):Promise<D2SuggestionPage>{
 const value=await post<D2SuggestionPage>(access,'/suggestions/query',query)
 if(!Array.isArray(value.items)||!validCount(value.total))throw invalid('建议目录不完整。')
 value.items.forEach(asSuggestion)
 if(query.id&&value.items.some(item=>item.id!==query.id))throw invalid('返回的建议不属于当前选定身份。')
 return value
}
export async function changeD2Suggestion(access:D2Access,suggestion:D2Suggestion,action:'ignore'|'snooze'|'restore'){
 const value=asSuggestion(await post<D2Suggestion>(access,'/suggestions'+segment(suggestion.id)+'/state',{expectedRevision:suggestion.revision,action}))
 if(value.id!==suggestion.id||value.revision<suggestion.revision)throw invalid('状态回执不属于当前建议。')
 return value
}
export async function previewD2Suggestion(access:D2Access,suggestion:D2Suggestion,draft:D2SuggestionDraft){
 const result=await post<D2Preview>(access,'/suggestions'+segment(suggestion.id)+'/preview',{expectedRevision:suggestion.revision,...draft})
 if(typeof result.proposalId!=='string'||!result.proposalId||!validCount(result.version)||result.suggestionId!==suggestion.id||
    !validCount(result.suggestionRevision)||result.suggestionRevision<suggestion.revision)throw invalid('未取得当前建议匹配的正式审批预览。')
 return result
}
export function sourceD2Evidence(ref:D2Evidence):C3EvidenceSource|undefined{
 return typeof ref.noteId==='string'&&!!ref.noteId&&typeof ref.sourceVersion==='string'&&!!ref.sourceVersion&&validCount(ref.offset)&&validCount(ref.length)&&ref.length>0?
  {version:ref.sourceVersion,offset:ref.offset,length:ref.length}:undefined
}