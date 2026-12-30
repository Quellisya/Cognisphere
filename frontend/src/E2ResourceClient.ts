/** E2 reads and mutates only resources attached to an authoritative knowledge ID.
 * The browser never uses the address of a recommendation as a fetch target. */
export type ResourceLanguage='zh'|'en'
export type ResourceFee='free'|'paid'|'mixed'
export type ResourceDifficulty='beginner'|'intermediate'|'advanced'
export type ResourcePrerequisite='none'|'met'|'gap'|'unknown'
export type ResourceFeedback='useful'|'not-useful'|'consulted'
export type E2Filters={language?:ResourceLanguage;fee?:ResourceFee;difficulty?:ResourceDifficulty;prerequisite?:ResourcePrerequisite}
export type E2Check={status:'unchecked'|'reachable'|'invalid'|'unverified';checkedAt:string|null;httpStatus:number|null;reason:string|null}
export type E2Resource={
 id:string;kind:'catalog'|'private-link'|'private-file';provider:string;site?:string;title:string;chapter?:string;url?:string|null;
 language?:ResourceLanguage;fee?:ResourceFee;difficulty?:ResourceDifficulty;prerequisite?:{label:string;state:ResourcePrerequisite};
 reason?:string;linkCheck:E2Check;saved:boolean;revision:number;feedback:ResourceFeedback|null
}
export type E2Gap={conditionId:string;label:string;knowledgeId:string;taskId?:string|null;criterionIndex?:number|null;status:string}
export type E2Prerequisite={
 knowledgeId:string;noteId:string;title:string;state:'met'|'gap';taskId?:string|null;criterionIndex?:number|null;definition?:string;
 actions:{continue:true;definition:boolean;resources:true;verify:boolean}
}
export type E2Context={knowledgeId:string;noteId:string;goalId:string|null;title:string;purposes:string[];gaps:E2Gap[];prerequisites:E2Prerequisite[]}
export type E2Recommendations={workspaceId:string;profileInstanceId:string|null;context:E2Context;items:E2Resource[];saved:E2Resource[]}
export type E2Access={path:string;token:string;workspaceId?:string;profileInstanceId?:string|null;knowledgeId:string;noteId?:string;goalId?:string;signal?:AbortSignal}
type E2MutationAccess=E2Access&{workspaceId:string;profileInstanceId:string|null}
const base='/api/v2/learning/resources'
const languages=['zh','en'] as const
const fees=['free','paid','mixed'] as const
const difficulties=['beginner','intermediate','advanced'] as const
const readiness=['none','met','gap','unknown'] as const
const feedbackValues=['useful','not-useful','consulted'] as const
const object=(v:unknown):v is Record<string,unknown>=>typeof v==='object'&&v!==null&&!Array.isArray(v)
const id=(v:unknown):v is string=>typeof v==='string'&&v.length>0&&v.length<=260&&!/[\u0000-\u001f]/.test(v)
const text=(v:unknown):v is string=>typeof v==='string'&&v.trim().length>0
const optionalId=(v:unknown)=>v==null||id(v)
const optionalText=(v:unknown)=>v==null||typeof v==='string'
const count=(v:unknown):v is number=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0
const oneOf=<T extends string>(v:unknown,items:readonly T[]):v is T=>typeof v==='string'&&items.includes(v as T)

export class E2ResourceError extends Error {
 constructor(readonly status:number,message:string){super(message);this.name='E2ResourceError'}
}
const mismatch=()=>new E2ResourceError(502,'未取得与当前知识点一致的资料回执。请重新读取。')
const invalid=()=>new E2ResourceError(422,'请填写名称和不含登录凭据的公开网页链接。')
function message(status:number){
 if(status===401||status===403)return '当前工作区或知识点不可访问。'
 if(status===404)return '该知识点或资源已不可用。'
 if(status===409)return '资料或工作区实例已变化，请重新读取后再试。'
 if(status===422)return '本次资源参数不符合要求。'
 return '暂时无法完成资料操作，请稍后重试。'
}
function parseCheck(v:unknown):E2Check{
 if(!object(v)||!oneOf(v.status,['unchecked','reachable','invalid','unverified'])||
  (v.checkedAt!==null&&(!text(v.checkedAt)||!Number.isFinite(Date.parse(v.checkedAt))))||
  (v.httpStatus!==null&&(!count(v.httpStatus)||v.httpStatus<100||v.httpStatus>599))||
  (v.reason!==null&&typeof v.reason!=='string')||
  ((v.status==='reachable'||v.status==='invalid')&&v.checkedAt===null))throw mismatch()
 return v as E2Check
}
function parseResource(v:unknown):E2Resource{
 if(!object(v)||!id(v.id)||!oneOf(v.kind,['catalog','private-link','private-file'])||!text(v.title)||
  typeof v.provider!=='string'||!optionalText(v.site)||!optionalText(v.chapter)||!optionalText(v.reason)||!optionalText(v.url)||
  (v.language!=null&&!oneOf(v.language,languages))||(v.fee!=null&&!oneOf(v.fee,fees))||
  (v.difficulty!=null&&!oneOf(v.difficulty,difficulties))||
  (v.prerequisite!=null&&(!object(v.prerequisite)||typeof v.prerequisite.label!=='string'||!oneOf(v.prerequisite.state,readiness)))||
  typeof v.saved!=='boolean'||!count(v.revision)||(v.feedback!=null&&!oneOf(v.feedback,feedbackValues)))throw mismatch()
 return {...v,linkCheck:parseCheck(v.linkCheck)} as E2Resource
}
function parseContext(v:unknown,a:E2Access):E2Context{
 if(!object(v)||v.knowledgeId!==a.knowledgeId||!id(v.noteId)||(a.noteId&&v.noteId!==a.noteId)||
  (v.goalId??null)!==(a.goalId??null)||!text(v.title)||!Array.isArray(v.purposes)||!v.purposes.every(x=>typeof x==='string')||
  !Array.isArray(v.gaps)||!v.gaps.every(x=>object(x)&&id(x.conditionId)&&text(x.label)&&id(x.knowledgeId)&&
   typeof x.status==='string'&&optionalId(x.taskId)&&(x.criterionIndex==null||count(x.criterionIndex)))||
  !Array.isArray(v.prerequisites)||!v.prerequisites.every(x=>object(x)&&id(x.knowledgeId)&&id(x.noteId)&&text(x.title)&&
   oneOf(x.state,['met','gap'])&&optionalId(x.taskId)&&(x.criterionIndex==null||count(x.criterionIndex))&&optionalText(x.definition)&&
   object(x.actions)&&x.actions.continue===true&&x.actions.resources===true&&typeof x.actions.definition==='boolean'&&typeof x.actions.verify==='boolean'))throw mismatch()
 return v as E2Context
}
function parseScope(v:unknown,a:E2Access,mutation?:E2MutationAccess):Record<string,unknown>&{workspaceId:string;profileInstanceId:string|null}{
 if(!object(v)||!id(v.workspaceId)||(v.profileInstanceId!==null&&!id(v.profileInstanceId))||(a.workspaceId&&v.workspaceId!==a.workspaceId)||(a.profileInstanceId!==undefined&&v.profileInstanceId!==a.profileInstanceId)||
  (mutation&&(v.profileInstanceId!==mutation.profileInstanceId||v.knowledgeId!==mutation.knowledgeId)))throw mismatch()
 return v as Record<string,unknown>&{workspaceId:string;profileInstanceId:string|null}
}
async function post(a:E2Access,action:string,body:object){
 const response=await fetch(base+'/'+action,{method:'POST',cache:'no-store',signal:a.signal,
  headers:{'Content-Type':'application/json','X-Session':a.token},body:JSON.stringify({path:a.path,knowledgeId:a.knowledgeId,...body})})
 if(!response.ok)throw new E2ResourceError(response.status,message(response.status))
 try{return await response.json() as unknown}catch{throw mismatch()}
}
export async function recommendE2(a:E2Access,filters:E2Filters={}):Promise<E2Recommendations>{
 const value=parseScope(await post(a,'recommend',{...(a.goalId?{goalId:a.goalId}:{}),...(a.profileInstanceId!==undefined?{expectedProfileInstanceId:a.profileInstanceId}:{}),...(Object.keys(filters).length?{filters}:{})}),a)
 if(!Array.isArray(value.items)||!Array.isArray(value.saved))throw mismatch()
 const items=value.items.map(parseResource),saved=value.saved.map(parseResource)
 if(new Set(items.map(x=>x.id)).size!==items.length||new Set(saved.map(x=>x.id)).size!==saved.length||saved.some(x=>!x.saved))throw mismatch()
 return {workspaceId:value.workspaceId,profileInstanceId:value.profileInstanceId,context:parseContext(value.context,a),items,saved}
}
export async function verifyE2Resource(a:E2MutationAccess,resourceId:string){
 const value=parseScope(await post(a,'verify',{resourceId,expectedProfileInstanceId:a.profileInstanceId}),a,a)
 if(value.resourceId!==resourceId)throw mismatch()
 return parseCheck(value.linkCheck)
}
async function mutate(a:E2MutationAccess,action:'save'|'feedback'|'remove',payload:object,resourceId?:string){
 const value=parseScope(await post(a,action,{...payload,expectedProfileInstanceId:a.profileInstanceId}),a,a)
 const resource=parseResource(value.resource)
 if(resourceId&&resourceId!==resource.id)throw mismatch()
 if(action==='remove'?resource.saved:!resource.saved)throw mismatch()
 return resource
}
export function saveE2Resource(a:E2MutationAccess,resource:Pick<E2Resource,'id'|'revision'>){
 return mutate(a,'save',{resourceId:resource.id,expectedRevision:resource.revision},resource.id)
}
export function feedbackE2Resource(a:E2MutationAccess,resource:Pick<E2Resource,'id'|'revision'>,feedback:ResourceFeedback|null){
 return mutate(a,'feedback',{resourceId:resource.id,expectedRevision:resource.revision,feedback},resource.id)
}
export function removeE2Resource(a:E2MutationAccess,resource:Pick<E2Resource,'id'|'revision'>){
 return mutate(a,'remove',{resourceId:resource.id,expectedRevision:resource.revision},resource.id)
}
/** A link is only a user-initiated navigation. The server independently verifies
 * actual public destinations with its own restrictions and redirect policy. */
export function publicE2Href(value:string|null|undefined){
 if(!value)return undefined
 try{
  const u=new URL(value),host=u.hostname.toLowerCase().replace(/\.$/,'')
  if(!['http:','https:'].includes(u.protocol)||u.username||u.password||!host.includes('.')||
   /(?:^|\.)(localhost|local|internal|invalid|test|onion)$/.test(host))return undefined
  const parts=host.split('.').map(Number)
  if(parts.length===4&&parts.every(x=>Number.isInteger(x)&&x>=0&&x<=255)){
   const [x,y]=parts
   if(x===0||x===10||x===127||x>=224||x===169&&y===254||x===172&&y>=16&&y<=31||x===192&&y===168||x===100&&y>=64&&y<=127)return undefined
  }
  return u.href
 }catch{return undefined}
}
export async function saveE2PrivateLink(a:E2MutationAccess,input:{title:string;url:string}){
 const title=input.title.trim(),url=publicE2Href(input.url.trim())
 if(!title||title.length>160||!url)throw invalid()
 const resource=await mutate(a,'save',{privateLink:{title,url},expectedRevision:0})
 if(resource.kind!=='private-link')throw mismatch()
 return resource
}
