// Explicit, local-only managed snapshots. No legacy known-note fallback.
export type ManagedAccess={path:string;token:string;workspaceId:string;profileInstanceId?:string|null}
export type ManagedStatus={enabled:boolean;generation:string|null;revision:number;scopeToken:string;activeCount:number;mode:'external-markdown'|'managed-snapshots'}
export type ManagedAction='enable'|'disable'|'import'|'refresh'|'withdraw'
export type ManagedChoice={id:string;title:string}
export type ManagedSource={sourceNoteId:string;title:string;version:string;digest:string;registered:boolean;selectable:boolean}
type ManagedDescription={sourceNoteId:string;title:string;version:string;digest:string;state:'active'|'withdrawn'}
export type ManagedItem=ManagedDescription&{managedId:string;receiptId:string}
export type ManagedPage={generation:string;revision:number;items:ManagedItem[];nextCursor:string|null}
export type ManagedPreview={previewToken:string;action:ManagedAction;generation:string|null;revision:number;expiresInSeconds:number;items:(ManagedDescription&{managedId?:string})[];warning:'managed-snapshot-not-live-source'}
export type ManagedReceipt=ManagedStatus&{receiptId:string}
export type ManagedSnapshot={managedId:string;sourceNoteId:string;title:string;version:string;digest:string;body:string;sourceState:'confirmed-managed-snapshot';receiptId:string;generation:string;revision:number}

export const MANAGED_BATCH=32
export const MANAGED_PAGE_SIZE=20
const prefix='/api/v2/managed-index'
const obj=(v:unknown):v is Record<string,unknown>=>!!v&&typeof v==='object'&&!Array.isArray(v)
const uuid=(v:unknown):v is string=>typeof v==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v)
const id=uuid
const sha=(v:unknown):v is string=>typeof v==='string'&&/^[0-9a-f]{64}$/.test(v)
const int=(v:unknown):v is number=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0
const bounded=(v:unknown,max:number):v is string=>typeof v==='string'&&v.length>0&&v.length<=max
const generation=(v:unknown):v is string|null=>v===null||id(v)
function safeStatus(v:unknown):ManagedStatus {
  if(!obj(v)||typeof v.enabled!=='boolean'||!generation(v.generation)||!int(v.revision)||!sha(v.scopeToken)||!int(v.activeCount)||
    (v.enabled?(v.mode!=='managed-snapshots'||v.generation===null):v.mode!=='external-markdown'))throw Error()
  return {enabled:v.enabled,generation:v.generation,revision:v.revision,scopeToken:v.scopeToken,activeCount:v.activeCount,mode:v.mode as ManagedStatus['mode']}
}
function description(v:unknown):ManagedDescription {
  if(!obj(v)||!uuid(v.sourceNoteId)||!bounded(v.title,1024)||!sha(v.version)||!sha(v.digest)||
    (v.state!=='active'&&v.state!=='withdrawn'))throw Error()
  return {sourceNoteId:v.sourceNoteId,title:v.title,version:v.version,digest:v.digest,state:v.state}
}
function sameIds(actual:string[],expected:readonly string[]) {
  return actual.length===expected.length&&new Set(actual).size===actual.length&&actual.every(x=>expected.includes(x))
}
function scope(a:ManagedAccess){return {path:a.path,workspaceId:a.workspaceId,profileInstanceId:a.profileInstanceId??null,scopeId:'universe'}}
function params(a:ManagedAccess,x:Record<string,string>={}){
  const q=new URLSearchParams({path:a.path,workspaceId:a.workspaceId,scopeId:'universe',...x})
  if(a.profileInstanceId!=null)q.set('profileInstanceId',a.profileInstanceId)
  return q
}
export class ManagedHttpError extends Error {constructor(readonly status:number){super('Managed request unavailable')}}
async function request(a:ManagedAccess,endpoint:string,signal:AbortSignal,method:'GET'|'POST',data?:unknown){
  const r=await fetch(prefix+endpoint,{method,cache:'no-store',signal,headers:{'X-Session':a.token,
    ...(method==='POST'?{'Content-Type':'application/json'}:{})},...(method==='POST'?{body:JSON.stringify(data)}:{})})
  if(!r.ok)throw new ManagedHttpError(r.status)
  return await r.json() as unknown
}
export async function readManagedStatus(a:ManagedAccess,signal:AbortSignal){
  return safeStatus(await request(a,'/status?'+params(a),signal,'GET'))
}
export async function readManagedItems(a:ManagedAccess,s:ManagedStatus,after:string|null,signal:AbortSignal):Promise<ManagedPage>{
  if(!s.enabled||!s.generation||after!==null&&!bounded(after,8192))throw Error()
  const v=await request(a,'/items?'+params(a,{generation:s.generation,scopeToken:s.scopeToken,limit:String(MANAGED_PAGE_SIZE),...(after?{after}:{})}),signal,'GET')
  if(!obj(v)||v.generation!==s.generation||v.revision!==s.revision||!Array.isArray(v.items)||v.items.length>MANAGED_PAGE_SIZE||
    !(v.nextCursor===null||bounded(v.nextCursor,8192)))throw Error()
  const items=v.items.map((x):ManagedItem=>{
    if(!obj(x)||!id(x.managedId)||!uuid(x.receiptId))throw Error()
    return {...description(x),managedId:x.managedId,receiptId:x.receiptId}
  })
  if(new Set(items.map(x=>x.managedId)).size!==items.length)throw Error()
  return {generation:s.generation,revision:s.revision,items,nextCursor:v.nextCursor}
}
export async function readManagedSources(a:ManagedAccess,s:ManagedStatus,query:string,signal:AbortSignal):Promise<{items:ManagedSource[];truncated:boolean}>{
  if(!s.enabled||!s.generation||query.length>160)throw Error()
  const v=await request(a,'/sources',signal,'POST',{...scope(a),generation:s.generation,expectedRevision:s.revision,scopeToken:s.scopeToken,query,limit:50})
  if(!obj(v)||v.generation!==s.generation||v.revision!==s.revision||typeof v.truncated!=='boolean'||!Array.isArray(v.items)||v.items.length>50)throw Error()
  const items=v.items.map((x):ManagedSource=>{
    if(!obj(x)||!uuid(x.sourceNoteId)||!bounded(x.title,1024)||!sha(x.version)||!sha(x.digest)||typeof x.registered!=='boolean'||
      typeof x.selectable!=='boolean'||x.registered&&x.selectable)throw Error()
    return {sourceNoteId:x.sourceNoteId,title:x.title,version:x.version,digest:x.digest,registered:x.registered,selectable:x.selectable}
  })
  if(new Set(items.map(x=>x.sourceNoteId)).size!==items.length)throw Error()
  return {items,truncated:v.truncated}
}
export async function previewManaged(a:ManagedAccess,s:ManagedStatus,action:ManagedAction,ids:readonly string[],signal:AbortSignal):Promise<ManagedPreview>{
  const selection=action==='import'||action==='refresh'||action==='withdraw'
  if((selection&&(!s.enabled||!ids.length||ids.length>MANAGED_BATCH||new Set(ids).size!==ids.length||ids.some(x=>action==='import'?!uuid(x):!id(x))))||
    !selection&&ids.length!==0||action==='enable'&&s.enabled||action==='disable'&&!s.enabled)throw Error()
  const v=await request(a,'/preview',signal,'POST',{...scope(a),action,expectedRevision:s.revision,generation:s.generation,scopeToken:s.scopeToken,
    ...(action==='import'?{sourceNoteIds:ids}:action==='refresh'||action==='withdraw'?{managedIds:ids}:{})})
  if(!obj(v)||v.action!==action||v.generation!==s.generation||v.revision!==s.revision||!bounded(v.previewToken,32768)||
    !int(v.expiresInSeconds)||v.expiresInSeconds<1||v.expiresInSeconds>86400||v.warning!=='managed-snapshot-not-live-source'||
    !Array.isArray(v.items)||v.items.length>MANAGED_BATCH)throw Error()
  const items=v.items.map(x=>{
    if(!obj(x)||!(x.managedId===undefined||x.managedId===null||id(x.managedId)))throw Error()
    return {...description(x),...(typeof x.managedId==='string'?{managedId:x.managedId}:{})}
  })
  if(action==='import'&&!sameIds(items.map(x=>x.sourceNoteId),ids)||
    (action==='refresh'||action==='withdraw')&&(!items.every(x=>!!x.managedId)||!sameIds(items.map(x=>x.managedId!),ids))||
    !selection&&items.length!==0)throw Error()
  return {action,generation:s.generation,revision:s.revision,previewToken:v.previewToken,expiresInSeconds:v.expiresInSeconds,items,warning:v.warning}
}
export async function confirmManaged(a:ManagedAccess,p:ManagedPreview,signal:AbortSignal):Promise<ManagedReceipt>{
  const v=await request(a,'/confirm',signal,'POST',{...scope(a),previewToken:p.previewToken})
  if(!obj(v)||!uuid(v.receiptId))throw Error()
  const s=safeStatus(v)
  if(s.revision!==p.revision+1||s.enabled!==(p.action!=='disable')||
    (p.action==='enable'&&p.generation===null?s.generation===null:s.generation!==p.generation))throw Error()
  return {...s,receiptId:v.receiptId}
}
export async function readManagedSnapshot(a:ManagedAccess,s:ManagedStatus,item:ManagedItem,signal:AbortSignal):Promise<ManagedSnapshot>{
  if(!s.enabled||!s.generation||item.state!=='active')throw Error()
  const v=await request(a,'/note/'+encodeURIComponent(item.managedId)+'?'+params(a,{generation:s.generation,scopeToken:s.scopeToken}),signal,'GET')
  if(!obj(v)||v.generation!==s.generation||v.revision!==s.revision||v.managedId!==item.managedId||v.sourceNoteId!==item.sourceNoteId||
    v.title!==item.title||v.version!==item.version||v.digest!==item.digest||v.sourceState!=='confirmed-managed-snapshot'||
    v.receiptId!==item.receiptId||typeof v.body!=='string'||v.body.length>256*1024||new TextEncoder().encode(v.body).byteLength>256*1024)throw Error()
  return {managedId:item.managedId,sourceNoteId:item.sourceNoteId,title:item.title,version:item.version,digest:item.digest,
    body:v.body,sourceState:v.sourceState,receiptId:item.receiptId,generation:s.generation,revision:s.revision}
}
