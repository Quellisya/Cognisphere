// R17A candidate preparation remains separate from capability-gated R17B atomic publication.
import {ManagedHttpError,type ManagedAccess,type ManagedStatus} from './F2ManagedIndexClient'
export type BulkAction='import'|'refresh'
export type BulkState='capturing'|'preview-ready'|'verifying'|'approved-paused'|'approved-staged'|'publishing'|'publish-paused'|'published'|'recovery-required'|'cancelled'|'failed'|'stale'
export type BulkJob={
  jobId:string;state:BulkState;action:BulkAction;selection:'all';generation:string;baseRevision:number;
  entries:number;scanned:number;selected:number;skipped:number;verified:number;sourceBytes:number;stageBytes:number;
  manifestDigest?:string;approvalReceiptId?:string;authority:boolean;promotionAvailable:boolean;
  publishedGeneration?:string;publishedRevision?:number;publicationReceiptId?:string;publicationProcessed?:number;publicationTotal?:number;recoveryAvailable?:boolean
}
export type BulkManifestItem={sourceNoteId:string;managedId:string;title:string;version:string;digest:string;action:BulkAction}
export type BulkManifest={jobId:string;manifestDigest:string;generation:string;baseRevision:number;items:BulkManifestItem[];nextCursor:string|null}
const prefix='/api/v2/managed-index/bulk'
const obj=(v:unknown):v is Record<string,unknown>=>!!v&&typeof v==='object'&&!Array.isArray(v)
const uuid=(v:unknown):v is string=>typeof v==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v)
const sha=(v:unknown):v is string=>typeof v==='string'&&/^[0-9a-f]{64}$/.test(v)
const count=(v:unknown):v is number=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0
const text=(v:unknown,n:number):v is string=>typeof v==='string'&&v.length>0&&v.length<=n
const states:readonly BulkState[]=['capturing','preview-ready','verifying','approved-paused','approved-staged','publishing','publish-paused','published','recovery-required','cancelled','failed','stale']
const approved=(s:BulkState)=>s==='verifying'||s==='approved-paused'||s==='approved-staged'
const publicationState=(s:BulkState)=>['publishing','publish-paused','published','recovery-required'].includes(s)
export const bulkPolling=(s:BulkState)=>s==='capturing'||s==='verifying'||s==='publishing'
export const bulkTerminal=(s:BulkState)=>s==='cancelled'||s==='failed'||s==='stale'
export const bulkManifestVisible=(s:BulkState)=>['preview-ready','approved-paused','verifying','approved-staged'].includes(s)
export const bulkCancelAvailable=(j:BulkJob)=>!['cancelled','failed','published','recovery-required'].includes(j.state)
function scope(a:ManagedAccess){return {path:a.path,workspaceId:a.workspaceId,profileInstanceId:a.profileInstanceId??null,scopeId:'universe'}}
function query(a:ManagedAccess,s:ManagedStatus,x:Record<string,string>={}){
  const p=new URLSearchParams({path:a.path,workspaceId:a.workspaceId,scopeId:'universe',scopeToken:s.scopeToken,...x})
  if(a.profileInstanceId!=null)p.set('profileInstanceId',a.profileInstanceId)
  return p
}
function safeJob(v:unknown,publication=false):BulkJob {
  if(!obj(v)||!uuid(v.jobId)||!states.includes(v.state as BulkState)||(v.action!=='import'&&v.action!=='refresh')||
    v.selection!=='all'||!uuid(v.generation)||!count(v.baseRevision)||!count(v.entries)||!count(v.scanned)||!count(v.selected)||!count(v.skipped)||
    !count(v.verified)||!count(v.sourceBytes)||!count(v.stageBytes)||
    v.scanned>v.entries||v.selected+v.skipped>v.scanned||v.verified>v.selected||
    typeof v.authority!=='boolean'||typeof v.promotionAvailable!=='boolean'||
    !(v.manifestDigest===undefined||v.manifestDigest===null||sha(v.manifestDigest))||
    !(v.approvalReceiptId===undefined||v.approvalReceiptId===null||uuid(v.approvalReceiptId)))throw Error()
  const state=v.state as BulkState
  if(!publication&&(publicationState(state)||v.authority||v.promotionAvailable)||state!=='published'&&v.authority||state!=='approved-staged'&&v.promotionAvailable)throw Error()
  if((state==='preview-ready'||approved(state))&&(!sha(v.manifestDigest)||v.selected===0)||approved(state)&&!uuid(v.approvalReceiptId)||state==='approved-staged'&&v.verified!==v.selected)throw Error()
  if(v.recoveryAvailable!=null&&typeof v.recoveryAvailable!=='boolean'||v.recoveryAvailable===true&&(!publication||state!=='recovery-required'))throw Error()
  if(publicationState(state)&&(!sha(v.manifestDigest)||!uuid(v.approvalReceiptId)||v.verified!==v.selected||v.selected===0))throw Error()
  if(state==='published'){
    if(!uuid(v.publishedGeneration)||v.publishedGeneration===v.generation||v.publishedRevision!==v.baseRevision+1||!uuid(v.publicationReceiptId))throw Error()
  } else if(v.publishedGeneration!=null||v.publishedRevision!=null||v.publicationReceiptId!=null)throw Error()
  if(v.publicationProcessed!=null&&!count(v.publicationProcessed)||v.publicationTotal!=null&&!count(v.publicationTotal)||
    v.publicationProcessed!=null&&v.publicationTotal!=null&&Number(v.publicationProcessed)>Number(v.publicationTotal))throw Error()
  return {jobId:v.jobId,state,action:v.action,selection:v.selection,generation:v.generation,baseRevision:v.baseRevision,
    entries:v.entries,scanned:v.scanned,selected:v.selected,skipped:v.skipped,verified:v.verified,sourceBytes:v.sourceBytes,stageBytes:v.stageBytes,
    ...(sha(v.manifestDigest)?{manifestDigest:v.manifestDigest}:{}),
    ...(uuid(v.approvalReceiptId)?{approvalReceiptId:v.approvalReceiptId}:{}),authority:v.authority,promotionAvailable:v.promotionAvailable,...(v.recoveryAvailable===true?{recoveryAvailable:true}:{}),
    ...(uuid(v.publishedGeneration)?{publishedGeneration:v.publishedGeneration}:{}),...(count(v.publishedRevision)?{publishedRevision:v.publishedRevision}:{}),
    ...(uuid(v.publicationReceiptId)?{publicationReceiptId:v.publicationReceiptId}:{}),
    ...(count(v.publicationProcessed)?{publicationProcessed:v.publicationProcessed}:{}),...(count(v.publicationTotal)?{publicationTotal:v.publicationTotal}:{})}
}
function wrapper(v:unknown,publication=false){if(!obj(v)||!('job' in v))throw Error();return v.job===null?null:safeJob(v.job,publication)}
function sameScope(s:ManagedStatus,j:BulkJob){
  return s.enabled&&s.generation===j.generation&&s.revision===j.baseRevision
}
export function currentPublication(s:ManagedStatus,j:BulkJob){return j.state==='published'&&j.authority&&s.enabled&&s.generation===j.publishedGeneration&&s.revision===j.publishedRevision}
function sameJob(a:BulkJob,b:BulkJob){
  return a.jobId===b.jobId&&a.action===b.action&&a.generation===b.generation&&a.baseRevision===b.baseRevision
}
export class ManagedBulkPathError extends ManagedHttpError {constructor(){super(409)}}
export class ManagedBulkRetiringError extends ManagedHttpError {constructor(){super(409)}}
async function request(a:ManagedAccess,endpoint:string,signal:AbortSignal,method:'GET'|'POST',data?:unknown){
  const r=await fetch(prefix+endpoint,{method,cache:'no-store',signal,headers:{'X-Session':a.token,
    ...(method==='POST'?{'Content-Type':'application/json'}:{})},...(method==='POST'?{body:JSON.stringify(data)}:{})})
  if(!r.ok){
    if(r.status===409&&method==='POST'&&['/start','/publish','/resume'].includes(endpoint)){
      // Only recognize known codes on their intended operations. Never render server text or paths.
      let detail:unknown
      try{const body:unknown=await r.json();detail=obj(body)?body.detail:undefined}catch{/* Keep generic conflict handling. */}
      if(obj(detail)&&detail.code==='managed-bulk-path-too-long')throw new ManagedBulkPathError()
      if(endpoint==='/start'&&obj(detail)&&detail.code==='managed-bulk-capture-retiring')throw new ManagedBulkRetiringError()
    }
    throw new ManagedHttpError(r.status)
  }
  return await r.json() as unknown
}
export async function readBulkStatus(a:ManagedAccess,s:ManagedStatus,signal:AbortSignal,previous?:BulkJob,publication=false){
  const j=wrapper(await request(a,'/status?'+query(a,s),signal,'GET'),publication)
  if(j&&!bulkTerminal(j.state)&&j.state!=='published'&&j.state!=='recovery-required'&&!sameScope(s,j))throw Error()
  if(previous&&(!j||!sameJob(previous,j)||
    previous.manifestDigest!==undefined&&j.manifestDigest!==previous.manifestDigest||
    previous.approvalReceiptId!==undefined&&j.approvalReceiptId!==previous.approvalReceiptId||
    previous.state==='verifying'&&(j.state==='capturing'||j.state==='preview-ready')||
    previous.state==='publishing'&&!['publishing','publish-paused','published','recovery-required','cancelled','failed','stale'].includes(j.state)))throw Error()
  return j
}
export async function startBulk(a:ManagedAccess,s:ManagedStatus,action:BulkAction,signal:AbortSignal,publication=false){
  if(!s.enabled||!s.generation)throw Error()
  const j=wrapper(await request(a,'/start',signal,'POST',{...scope(a),scopeToken:s.scopeToken,generation:s.generation,
    expectedRevision:s.revision,action,selection:'all'}),publication)
  if(!j||!sameScope(s,j)||j.action!==action||approved(j.state)||publicationState(j.state))throw Error()
  return j
}
export async function readBulkManifest(a:ManagedAccess,s:ManagedStatus,j:BulkJob,after:string|null,signal:AbortSignal):Promise<BulkManifest>{
  if(!sameScope(s,j)||!j.manifestDigest||!['preview-ready','approved-staged','approved-paused','verifying'].includes(j.state)||
    after!==null&&!text(after,8192))throw Error()
  const v=await request(a,'/manifest?'+query(a,s,{jobId:j.jobId,limit:'50',...(after?{after}:{})}),signal,'GET')
  if(!obj(v)||v.jobId!==j.jobId||v.manifestDigest!==j.manifestDigest||v.generation!==j.generation||v.baseRevision!==j.baseRevision||
    !Array.isArray(v.items)||v.items.length>50||v.items.length>j.selected||!(v.nextCursor===null||text(v.nextCursor,8192)))throw Error()
  const items=v.items.map((x):BulkManifestItem=>{
    if(!obj(x)||!uuid(x.sourceNoteId)||!uuid(x.managedId)||!text(x.title,1024)||!sha(x.version)||!sha(x.digest)||x.action!==j.action)throw Error()
    return {sourceNoteId:x.sourceNoteId,managedId:x.managedId,title:x.title,version:x.version,digest:x.digest,action:j.action}
  })
  if(new Set(items.map(x=>x.sourceNoteId)).size!==items.length||new Set(items.map(x=>x.managedId)).size!==items.length)throw Error()
  return {jobId:j.jobId,manifestDigest:j.manifestDigest,generation:j.generation,baseRevision:j.baseRevision,items,nextCursor:v.nextCursor}
}
async function approveOrResume(a:ManagedAccess,s:ManagedStatus,j:BulkJob,kind:'approve'|'resume'|'publish',signal:AbortSignal,publication=false){
  if(!sameScope(s,j)||!j.manifestDigest||(kind==='approve'?j.state!=='preview-ready':kind==='publish'?(!publication||j.state!=='approved-staged'||!j.promotionAvailable):j.state!=='approved-paused'&&(!publication||j.state!=='publish-paused')))throw Error()
  const next=wrapper(await request(a,'/'+kind,signal,'POST',{...scope(a),scopeToken:s.scopeToken,jobId:j.jobId,
    manifestDigest:j.manifestDigest,generation:j.generation,expectedRevision:j.baseRevision}),publication)
  if(!next||!sameJob(j,next)||next.manifestDigest!==j.manifestDigest||
    !(kind==='publish'||j.state==='publish-paused'?['publishing','publish-paused','published','recovery-required','cancelled','failed','stale'].includes(next.state):approved(next.state)||bulkTerminal(next.state))||
    kind!=='approve'&&next.approvalReceiptId!==j.approvalReceiptId)throw Error()
  return next
}
export function approveBulk(a:ManagedAccess,s:ManagedStatus,j:BulkJob,signal:AbortSignal,publication=false){return approveOrResume(a,s,j,'approve',signal,publication)}
export function resumeBulk(a:ManagedAccess,s:ManagedStatus,j:BulkJob,signal:AbortSignal,publication=false){return approveOrResume(a,s,j,'resume',signal,publication)}
export function publishBulk(a:ManagedAccess,s:ManagedStatus,j:BulkJob,signal:AbortSignal){return approveOrResume(a,s,j,'publish',signal,true)}
export async function cancelBulk(a:ManagedAccess,s:ManagedStatus,j:BulkJob,signal:AbortSignal,publication=false){
  if(!bulkCancelAvailable(j)||j.state!=='stale'&&!sameScope(s,j))throw Error()
  const next=wrapper(await request(a,'/cancel',signal,'POST',{...scope(a),scopeToken:s.scopeToken,jobId:j.jobId}),publication)
  if(!next||!sameJob(j,next)||!(next.state==='cancelled'||next.state==='stale'))throw Error()
  return next
}

// Recovery bootstrap is read-only, explicitly requested after managed status cannot be read.
export async function readRecoveryBulk(a:ManagedAccess,signal:AbortSignal){
  const params=new URLSearchParams({path:a.path,workspaceId:a.workspaceId,scopeId:'universe'})
  if(a.profileInstanceId!=null)params.set('profileInstanceId',a.profileInstanceId)
  const v=await request(a,'/recovery-scope?'+params,signal,'GET')
  if(!obj(v)||!sha(v.scopeToken))throw Error()
  const token=v.scopeToken
  params.set('scopeToken',token)
  const j=wrapper(await request(a,'/status?'+params,signal,'GET'),true)
  if(!j||j.state!=='recovery-required')throw Error()
  return {token,job:j}
}
export async function resumeRecovery(a:ManagedAccess,token:string,j:BulkJob,signal:AbortSignal){
  if(!sha(token)||j.state!=='recovery-required'||j.recoveryAvailable!==true||!j.manifestDigest)throw Error()
  const next=wrapper(await request(a,'/resume',signal,'POST',{...scope(a),scopeToken:token,jobId:j.jobId,
    manifestDigest:j.manifestDigest,generation:j.generation,expectedRevision:j.baseRevision}),true)
  if(!next||!sameJob(j,next)||next.manifestDigest!==j.manifestDigest||next.approvalReceiptId!==j.approvalReceiptId||
    !['published','recovery-required','publishing','publish-paused'].includes(next.state))throw Error()
  return next
}
export async function pollRecovery(a:ManagedAccess,token:string,j:BulkJob,signal:AbortSignal){
 const params=new URLSearchParams({path:a.path,workspaceId:a.workspaceId,scopeId:'universe',scopeToken:token})
 if(a.profileInstanceId!=null)params.set('profileInstanceId',a.profileInstanceId)
 const next=wrapper(await request(a,'/status?'+params,signal,'GET'),true)
 if(!next||!sameJob(j,next)||next.manifestDigest!==j.manifestDigest||next.approvalReceiptId!==j.approvalReceiptId||
   !['published','recovery-required','publishing','publish-paused'].includes(next.state))throw Error()
 return next
}
