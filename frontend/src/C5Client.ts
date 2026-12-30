import type {C4Plan} from './C4DomainClient'
import type {GuideScope} from './V2RGuideAccess'
import type {GuideSettings} from './GuideClient'
import type {SkillRegistry} from './V2RSkillEditor'
export type C5Access={path:string;token:string;signal?:AbortSignal}
export type C5Mode='chapters'|'analogy'|'planning'
export type C5Fragment={noteId:string;sourceVersion:string;offset:number;length:number;title?:string;excerpt?:string}
export type C5BranchInput={id:string;label:string;query:string;model?:string;fragments:C5Fragment[]}
export type C5Input={scopeId:string;skillId:string;skillVersion:number;prompt:string;mode:C5Mode;galaxyId?:string;planetId?:string;galaxyName?:string;planetName?:string;branches:C5BranchInput[];maxConcurrent:number;maxCalls:number;maxInputChars:number;maxOutputTokens:number;timeoutSeconds:number;allowPaid:boolean;maxFeeCents?:number|null}
export type C5Preview=Omit<C5Input,'branches'>&{previewToken:string;model:string;service:string;expiresAt:number;branches:(C5BranchInput&{model:string;nativeProbeRequired?:boolean})[];recommendation?:C5Recommendation;[key:string]:unknown}
export type C5Usage={calls?:number;inputChars?:number;outputTokens?:number;feeUnknown?:boolean;fee?:number;estimatedFeeCents?:number|null;outputEstimated?:boolean;[key:string]:unknown}
export type C5Branch={id:string;label:string;model:string;status:'queued'|'running'|'ready'|'failed'|'timeout'|'cancelled'|'invalidated'|'paused';reason?:string;candidateIds:string[];usage?:C5Usage}
export type C5Match={noteId:string;title:string;planetIds:string[];galaxyIds:string[];sourceVersion?:string}
export type C5Level='galaxy'|'planet'|'chapter'|'concept'|'operation'|'cross-domain'
export type C5Item={id:string;kind:'knowledge'|'relation'|'analogy'|'plan'|'recommendation';level?:C5Level;title:string;reason:string;dependsOn:string[];branchId:string;evidence:C5Fragment[];matches:C5Match[];binding?:string|null;status:'candidate'|'ambiguous'|'blocked'|'ignored'|'accepted'|'applied'|'review';basisStatus?:'source-located'|'no-original';issue?:string;sourceId?:string;targetId?:string;[key:string]:unknown}
export type C5Receipt={changeId:string;proposalId:string;selected:string[];mappings:{itemId:string;noteId:string;knowledgeId?:string;plotId?:string;planetId?:string}[]}
export type C5Recommendation={direction:'expand'|'consolidate'|'clarify';reason:string;reviewDue?:number;reviewMinutes?:number;verifiedUnits?:number;prerequisiteGaps?:number;activeGoals?:number;repeatedSources?:number;budgetConfigured?:boolean;dailyBudgetMinutes?:number|null;scheduledMinutes?:number;remainingMinutes?:number|null;restDay?:boolean;scopeOnly?:boolean;writesPerformed?:number;[key:string]:unknown}
export type C5Task={id:string;status:'running'|'ready'|'partial'|'failed'|'cancelled'|'invalidated'|'paused';version:number;scopeId:string;skillId:string;skillVersion:number;mode:C5Mode;prompt?:string;galaxyId?:string;planetId?:string;galaxyName?:string;planetName?:string;branches:C5Branch[];items:C5Item[];missing:unknown[];usage?:C5Usage;galaxyIds?:string[];handoffs?:{proposalId:string;selected:string[]}[];applied?:string[];receipts?:C5Receipt[];recommendation?:C5Recommendation;[key:string]:unknown}
export type C5Scope=GuideScope&{active?:boolean;maxCalls?:number;maxInputChars?:number}
export type C5Material={id:string;noteId:string;title?:string;source:string;sourceVersion:string;version:string;strict?:boolean;agentReadable?:boolean;shareEligible?:boolean;galaxyIds:string[];planetIds?:string[];excerpt?:string}
export class C5Error extends Error{constructor(message:string,readonly status:number){super(message);this.name='C5Error'}}
const q=(s:string)=>'/'+encodeURIComponent(s)
async function request<T>(access:C5Access,endpoint:string,method:'GET'|'POST'='GET',data?:object,base='/api/v2/analysis'){
 const r=await fetch(base+endpoint+(method==='GET'?(endpoint.includes('?')?'&':'?')+new URLSearchParams({path:access.path}):''),{method,signal:access.signal,cache:'no-store',headers:{'X-Session':access.token,...(data?{'Content-Type':'application/json'}:{})},...(data?{body:JSON.stringify({path:access.path,...data})}:{})})
 const payload=await r.json().catch(()=>null),detail=payload?.detail
 if(!r.ok)throw new C5Error(typeof detail==='string'?detail:typeof detail?.message==='string'?detail.message:Array.isArray(detail)?detail.map(x=>x?.msg).filter(Boolean).join('；'):'当前工作区任务未完成。',r.status)
 if(!payload||typeof payload!=='object')throw new C5Error('未取得真实服务端回执。',502)
 return payload as T
}
function checkedTask(value:C5Task){if(typeof value.id!=='string'||!Number.isInteger(value.version)||!Array.isArray(value.branches)||!Array.isArray(value.items)||!Array.isArray(value.missing))throw new C5Error('任务记录不完整，请重新读取。',502);return value}
export const readC5Profile=(a:C5Access)=>request<GuideSettings>(a,'/settings','GET',undefined,'/api/v2/guide')
export const readC5Skills=(a:C5Access)=>request<SkillRegistry>(a,'/skills','GET',undefined,'/api/v2/guide')
export const readC5Scope=(a:C5Access,id:string)=>request<C5Scope>(a,'/scopes'+q(id),'GET',undefined,'/api/v2/guide')
export const createC5Scope=(a:C5Access,input:{label:string;galaxyIds:string[];noteIds?:string[];maxCalls:number;maxInputChars:number})=>request<C5Scope>(a,'/scopes','POST',input,'/api/v2/guide')
export async function readC5Materials(a:C5Access,scopeId?:string){const value=await request<C5Material[]>(a,'/materials'+(scopeId?'?'+new URLSearchParams({scopeId}):''),'GET',undefined,'/api/v2/guide');if(!Array.isArray(value))throw new C5Error('无法读取限定范围的资料目录。',502);return value}
export async function previewC5(a:C5Access,input:C5Input){const value=await request<C5Preview>(a,'/preview','POST',input);if(typeof value.previewToken!=='string'||value.scopeId!==input.scopeId||!Array.isArray(value.branches))throw new C5Error('分析预览与任务不匹配。',502);return value}
export async function startC5(a:C5Access,preview:C5Preview){return checkedTask(await request<C5Task>(a,'/start','POST',{previewToken:preview.previewToken}))}
export async function listC5(a:C5Access){const value=await request<{tasks:C5Task[]}|C5Task[]>(a,'/tasks'),rows=Array.isArray(value)?value:value.tasks;if(!Array.isArray(rows))throw new C5Error('工作区分析任务目录不完整。',502);return rows.map(checkedTask)}
export async function readC5(a:C5Access,id:string){const value=checkedTask(await request<C5Task>(a,'/tasks'+q(id)));if(value.id!==id)throw new C5Error('任务身份不匹配。',502);return value}
export async function changeC5(a:C5Access,task:C5Task,action:'resolve'|'ignore'|'cancel',itemId?:string,noteId?:string){const value=checkedTask(await request<C5Task>(a,'/tasks'+q(task.id)+'/'+action,'POST',action==='cancel'?{}:{version:task.version,itemId,...(noteId?{noteId}:{})}));if(value.id!==task.id||value.version<task.version)throw new C5Error('任务修改回执不匹配。',502);return value}
export async function c5DomainPreview(a:C5Access,task:C5Task,selected:string[],target?:{galaxyId?:string;planetId?:string;galaxyName?:string;planetName?:string}){const value=await request<C4Plan>(a,'/tasks'+q(task.id)+'/domain-preview','POST',{version:task.version,selected,...target});if(typeof value.proposalId!=='string'||!Number.isInteger(value.version)||!Array.isArray(value.items)||!Array.isArray(value.selected))throw new C5Error('没有取得实际 C4 变更预览。',502);return value}
export const c5Selectable=(item:C5Item)=>item.kind==='knowledge'&&item.status==='candidate'&&!['galaxy','planet'].includes(item.level??'')
export const c5Requires=(items:C5Item[],item:C5Item)=>item.dependsOn.filter(id=>!items.some(p=>p.id===id&&(p.status==='applied'||p.status==='accepted'||p.status==='candidate'&&['galaxy','planet'].includes(p.level??''))))
export function c5Toggle(items:C5Item[],selected:string[],id:string){const item=items.find(x=>x.id===id);if(!item)return {selected,error:'候选身份不存在。'};const keep=new Set(selected);if(keep.has(id)){const removed=new Set([id]);let changed=true;while(changed){changed=false;for(const row of items)if(keep.has(row.id)&&!removed.has(row.id)&&c5Requires(items,row).some(d=>removed.has(d))){removed.add(row.id);changed=true}}return {selected:selected.filter(key=>!removed.has(key))}}if(!c5Selectable(item))return {selected,error:'须先处理对应冲突或独立正式审批。'};if(c5Requires(items,item).some(dep=>!keep.has(dep)))return {selected,error:'先选择所需上游候选；系统不会擅自勾选。'};return {selected:[...selected,id]}}
export function c5All(items:C5Item[]){const ids=new Set<string>();let progress=true;while(progress){progress=false;for(const row of items)if(c5Selectable(row)&&!ids.has(row.id)&&c5Requires(items,row).every(d=>ids.has(d))){ids.add(row.id);progress=true}}return [...ids]}







