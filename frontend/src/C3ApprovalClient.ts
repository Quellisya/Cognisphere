import type {Body} from './BodyEditor'

export type C3RelationKind='依赖'|'应用'|'对比'
export type C3RelationInput={id?:string;node:string;target:string;kind:C3RelationKind}
export type C3EvidenceInput={id?:string;relationId?:string;noteId?:string;sourceVersion?:string;offset?:number;length?:number;claim?:string;conditions?:string;method?:'original'|'derivative';originIds?:string[];stance?:'support'|'contradict'}
export type C3Evidence=C3EvidenceInput&{id:string;valid:boolean;excerpt?:string;conflict?:boolean|string;noteTitle?:string;source?:string;independent?:boolean;currentVersion?:string|null;sourceOffset?:number;withdrawn?:boolean;restoreAvailable?:boolean;independentConflict?:boolean;sourceConflict?:boolean}
export type C3ClaimState={claim:string;conditions:string;supported:boolean;required:boolean;conflict:boolean;independentConflict?:boolean;sourceConflict?:boolean}
export type C3Relation=C3RelationInput&{id:string;status:'confirmed'|'pending'|'legacy';evidence:C3Evidence[];nodeTitle?:string;targetTitle?:string;claimStates?:C3ClaimState[];independentCount?:number;independentConflict?:boolean;sourceConflict?:boolean}
export type C3Operation={id:string;group?:string;reason:string;dependsOn?:string[];kind:'body'|'relation'|'evidence';action:'create'|'reuse'|'move'|'remove'|'update'|'attach'|'withdraw'|'restore';body?:Body;relation?:C3RelationInput;evidence?:C3EvidenceInput}
export type C3Item=Pick<C3Operation,'id'|'kind'|'reason'>&{action:C3Operation['action']|'undo';group:string;dependsOn:string[];before:unknown;after:unknown;allowed:boolean;issue?:string}
export type C3Target={id:string;title:string;planetId?:string;galaxyId?:string}
export type C3Proposal={proposalId:string;version:number;status:'preview'|'paused'|'cancelled'|'committed'|'expired';title:string;origin:'manual'|'native';scopeId:string|null;expiresAt:string|number|null;baseRevision:Record<string,string>;selected:string[];items:C3Item[];blocking:string[];bodiesBefore:Body[];bodiesAfter:Body[];relationsBefore?:C3Relation[];relationsAfter?:C3Relation[];targets?:C3Target[];undoOf?:string|null;summaryOnly?:boolean;resumedManually?:boolean;d2SuggestionId?:string}
export type C3Receipt={changeId:string;proposalId:string;version:number;bodies:Body[];focusId:string;revision:Record<string,string>;relationStates?:C3Relation[];undoAvailable?:boolean}
export type C3History={changeId:string;undoOf?:string|null;actor?:string;title?:string;proposalId?:string;version?:number;origin?:string;items?:C3Item[];operations?:{action:string;body?:Body;reason?:string}[];undoAvailable?:boolean}

export class C3ApprovalError extends Error {
 constructor(message:string, readonly status:number, readonly code?:string, readonly changes:readonly string[]=[]){super(message);this.name='C3ApprovalError'}
}
const BASE='/api/v2/changes', q=(path:string)=>'?'+new URLSearchParams({path})
const segment=(id:string)=>'/'+encodeURIComponent(id)
export type C3Access={path:string;token:string;signal?:AbortSignal}

async function request<T>({token,signal}:C3Access,route:string,method:'GET'|'POST',data?:object):Promise<T>{
 const response=await fetch(BASE+route,{method,signal,cache:'no-store',headers:{'X-Session':token,...(data?{'Content-Type':'application/json'}:{})},...(data?{body:JSON.stringify(data)}:{})})
 const result=await response.json().catch(()=>null)
 if(!response.ok){
  const detail=result?.detail, changes=Array.isArray(detail?.changes)?detail.changes.filter((x:unknown):x is string=>typeof x==='string'):[]
  throw new C3ApprovalError(typeof detail==='string'?detail:typeof detail?.message==='string'?detail.message:changes.length?changes.join('、')+'已变化，请重新预览。':'无法完成此操作。',response.status,typeof detail?.code==='string'?detail.code:undefined,changes)
 }
 if(!result||typeof result!=='object')throw new C3ApprovalError('本地服务未返回有效回执，请刷新后重试。',502)
 return result as T
}
function proposal(value:C3Proposal,allowSummary=false):C3Proposal{
 if(typeof value.proposalId!=='string'||!Number.isInteger(value.version)||!['preview','paused','cancelled','committed','expired'].includes(value.status)||!Array.isArray(value.selected))throw new C3ApprovalError('本地服务返回的预览不完整，请重新读取。',502)
 if(!Array.isArray(value.items)||!Array.isArray(value.blocking)||!Array.isArray(value.bodiesBefore)||!Array.isArray(value.bodiesAfter)){
  if(!allowSummary)throw new C3ApprovalError('缺少正式预览细节，不能确认。',502)
  // A paused checkpoint correctly returns state only after a restart. It is
  // not a new preview and has no authoritative before/after contents yet.
  return {...value,summaryOnly:true,items:[],bodiesBefore:[],bodiesAfter:[],baseRevision:{},blocking:['须根据当前工作区重新预览。']}
 }
 return value
}
export async function readC3Proposals(access:C3Access){
 const result=await request<{proposals:C3Proposal[]}|C3Proposal[]>(access,'/proposals'+q(access.path),'GET')
 const rows=Array.isArray(result)?result:result.proposals
 if(!Array.isArray(rows))throw new C3ApprovalError('提案目录不完整，请重新读取。',502)
 return rows.map(value=>proposal(value,true))
}
export async function readC3Relations(access:C3Access){
 const result=await request<{relations:C3Relation[]}>(access,'/relations'+q(access.path),'GET')
 if(!Array.isArray(result.relations))throw new C3ApprovalError('关系目录不完整，请重新读取。',502)
 return result.relations
}
export async function readC3History(access:C3Access){
 const result=await request<{history:C3History[]}>(access,'/read'+q(access.path),'POST')
 if(!Array.isArray(result.history))throw new C3ApprovalError('变更记录不完整，请重新读取。',502)
 return result.history
}
export async function previewC3(access:C3Access,data:{title:string;operations:C3Operation[];selected?:string[]}|{proposalId:string;expectedVersion:number;selected?:string[];title?:string;operations?:C3Operation[]}){
 return proposal(await request<C3Proposal>(access,'/preview','POST',{path:access.path,...data}))
}
export async function updateC3Status(access:C3Access,plan:C3Proposal,action:'pause'|'cancel'){
 const status=action==='pause'?'paused':'cancelled',result=await request<Pick<C3Proposal,'proposalId'|'version'|'status'>>(access,segment(plan.proposalId)+'/'+action,'POST',{path:access.path,version:plan.version})
 if(result.proposalId!==plan.proposalId||!Number.isInteger(result.version)||result.version<plan.version||result.status!==status)throw new C3ApprovalError('没有取得匹配的提案状态，请重新读取。',502)
 return proposal({proposalId:plan.proposalId,version:result.version,status,title:plan.title,origin:plan.origin,scopeId:plan.scopeId,expiresAt:0,selected:plan.selected,undoOf:plan.undoOf} as C3Proposal,true)
}
export async function confirmC3(access:C3Access,plan:C3Proposal,requestKey:string){
 const result=await request<C3Receipt>(access,segment(plan.proposalId)+'/confirm','POST',{path:access.path,version:plan.version,requestKey})
 if(result.proposalId!==plan.proposalId||result.version!==plan.version||typeof result.changeId!=='string'||!Array.isArray(result.bodies))throw new C3ApprovalError('未获得匹配的确认回执，请查阅变更记录，不要重复建立。',502)
 return result
}
export async function previewC3Undo(access:C3Access,changeId:string,reason:string){
 return proposal(await request<C3Proposal>(access,segment(changeId)+'/undo-preview','POST',{path:access.path,reason}))
}

export function c3Object(value:unknown):Record<string,unknown>{return value&&typeof value==='object'&&!Array.isArray(value)?value as Record<string,unknown>:{} }
export const c3String=(value:unknown)=>typeof value==='string'?value:''
export function c3Value(item:C3Item, side:'before'|'after'){
 const raw=c3Object(item[side]),nested=c3Object(raw[item.kind]);return Object.keys(nested).length?nested:raw
}
export function c3ToggleSelection(plan:C3Proposal, id:string):{selected:string[];blocked?:string;removed?:string[]} {
 const item=plan.items.find(x=>x.id===id), selected=new Set(plan.selected)
 if(!item)return {selected:plan.selected,blocked:'此次预览里没有这个项目。'}
 if(!selected.has(id)){
  if(!item.allowed)return {selected:plan.selected,blocked:item.issue||'此项目须先处理权限或冲突。'}
  if((item.dependsOn??[]).some(dep=>!selected.has(dep)))return {selected:plan.selected,blocked:'请先勾选所需的上游项目。不会代为勾选。'}
  selected.add(id);return {selected:plan.items.map(x=>x.id).filter(x=>selected.has(x))}
 }
 const removed=new Set([id]);let changed=true
 while(changed){changed=false;for(const x of plan.items)if(selected.has(x.id)&&!removed.has(x.id)&&(x.dependsOn??[]).some(dep=>removed.has(dep))){removed.add(x.id);changed=true}}
 return {selected:plan.selected.filter(x=>!removed.has(x)),removed:[...removed].filter(key=>key!==id)}
}
