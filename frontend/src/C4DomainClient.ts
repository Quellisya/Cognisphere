import type {Body} from './BodyEditor'
import type {C3RelationKind} from './C3ApprovalClient'

export const visualTypes=['temperate-coast','rocky-highland','wetland-archipelago','arid-sandstone','polar-ice','volcanic-geothermal'] as const
export type C4VisualType=typeof visualTypes[number]
export type C4Recipe={version:1;visualType:C4VisualType;seed:number}
export type C4Knowledge={id:string;name:string;noteId?:string;definition?:string;dependsOn?:string[]}
export type C4Evidence={noteId:string;sourceVersion:string;offset:number;length:number;claim:string;conditions:string}
export type C4Relation={id:string;source:string;target:string;kind:C3RelationKind;evidence?:C4Evidence}
export type C4Draft={mode:'planet'|'domain';title?:string;galaxyName:string;galaxyId?:string|null;planetName:string;planetId?:string|null;visualType?:C4VisualType;definition?:string;scope?:string;route?:string;knowledge:C4Knowledge[];relations:C4Relation[]}
export type C4MaterialPurpose='material'|'historical'|'inbox'|'unknown'
export type C4MaterialDraft={purpose:C4MaterialPurpose;body?:string;source?:string;noteId?:string|null;planetId?:string|null}
export type C4Item={id:string;kind:string;name:string;action:'create'|'reuse'|'project'|'review'|string;dependsOn:string[];allowed:boolean;issue?:string;before?:unknown;after?:unknown}
export type C4Plan={proposalId:string;version:number;status:'preview'|'paused'|'cancelled'|'committed'|'expired';mode:string;origin?:'manual'|'native';scopeId?:string|null;title:string;selected:string[];items:C4Item[];blocking:string[];bodiesBefore:Body[];bodiesAfter:Body[];visualType?:C4VisualType;environmentRecipe?:C4Recipe;expiresAt?:number|string;draft?:C4Draft;summaryOnly?:boolean;[key:string]:unknown}
export type C4Receipt={changeId:string;proposalId?:string;version?:number;bodies:Body[];focusId:string;revision?:Record<string,string>;createdKnowledge?:unknown[];reusedKnowledge?:unknown[];remainingCandidates?:unknown[];publicMetadataCount?:number;resources?:number;routes?:number;noteId?:string;[key:string]:unknown}
export type C4Access={path:string;token:string;signal?:AbortSignal}
export type C4Resume={proposalId:string;expectedVersion:number;selected?:string[]}
export class C4Error extends Error {constructor(message:string,readonly status:number,readonly code?:string){super(message);this.name='C4Error'}}
const ROOT='/api/v2/domain', route=(uid:string)=>'/'+encodeURIComponent(uid)
async function request<T>(access:C4Access,endpoint:string,method:'GET'|'POST',body?:object){
 const r=await fetch(ROOT+endpoint,{method,signal:access.signal,cache:'no-store',headers:{'X-Session':access.token,...(body?{'Content-Type':'application/json'}:{})},...(body?{body:JSON.stringify(body)}:{})})
 const data=await r.json().catch(()=>null)
 if(!r.ok)throw new C4Error(typeof data?.detail==='string'?data.detail:typeof data?.detail?.message==='string'?data.detail.message:'请求未完成，请检查工作区并重试。',r.status,data?.detail?.code)
 if(!data||typeof data!=='object')throw new C4Error('服务未给出可核对的回执。',502)
 return data as T
}
const asPreview=(p:C4Plan,summary=false):C4Plan=>{
 if(typeof p.proposalId!=='string'||!Number.isInteger(p.version)||!Array.isArray(p.selected))throw new C4Error('提案身份无法核对。',502)
 if(!Array.isArray(p.items)||!Array.isArray(p.blocking)||!Array.isArray(p.bodiesBefore)||!Array.isArray(p.bodiesAfter)){
  if(!summary)throw new C4Error('服务没有返回完整实际差异，不能确认。',502)
  return {...p,summaryOnly:true,items:[],blocking:['须重新读取当前工作区并预览。'],bodiesBefore:[],bodiesAfter:[]}
 }
 return p
}
export const previewDomain=async(access:C4Access,input:Partial<C4Draft>&Partial<C4Resume>)=>asPreview(await request<C4Plan>(access,'/preview','POST',{path:access.path,...input}))
export const previewMaterial=async(access:C4Access,input:Partial<C4MaterialDraft>&Partial<C4Resume>)=>asPreview(await request<C4Plan>(access,'/material-preview','POST',{path:access.path,...input}))
export const previewPublic=async(access:C4Access,input:{template?:unknown;selected?:string[]}&Partial<C4Resume>)=>asPreview(await request<C4Plan>(access,'/public-preview','POST',{path:access.path,...input}))
export async function listDomain(access:C4Access){
 const result=await request<{proposals:C4Plan[]}|C4Plan[]>(access,'/proposals?'+new URLSearchParams({path:access.path}),'GET'),rows=Array.isArray(result)?result:result.proposals
 if(!Array.isArray(rows))throw new C4Error('建域目录不完整。',502)
 return rows.map(p=>asPreview(p,true))
}
export async function changeDomainStatus(access:C4Access,plan:C4Plan,action:'pause'|'cancel'){
 const status=action==='pause'?'paused':'cancelled',result=await request<Pick<C4Plan,'proposalId'|'version'|'status'>>(access,route(plan.proposalId)+'/'+action,'POST',{path:access.path,version:plan.version})
 if(result.proposalId!==plan.proposalId||!Number.isInteger(result.version)||result.status!==status)throw new C4Error('未取得匹配状态，请重新读取。',502)
 return {...plan,version:result.version,status,summaryOnly:true,draft:undefined,items:[],blocking:[],bodiesBefore:[],bodiesAfter:[]} as C4Plan
}
export async function confirmDomain(access:C4Access,plan:C4Plan){
 const result=await request<C4Receipt>(access,route(plan.proposalId)+'/confirm','POST',{path:access.path,version:plan.version,requestKey:'c4-'+plan.proposalId+'-'+plan.version})
 if(typeof result.changeId!=='string'||!Array.isArray(result.bodies)||(result.proposalId&&result.proposalId!==plan.proposalId)||result.version!==undefined&&result.version!==plan.version)throw new C4Error('没有匹配的真实回执，请先查记录再重试。',502)
 return result
}
export function toggleC4Selection(plan:C4Plan,id:string,t:(text:string)=>string=s=>s):{selected:string[];message?:string;blocked?:boolean}{
 const item=plan.items.find(x=>x.id===id),selected=new Set(plan.selected)
 if(!item)return {selected:plan.selected,blocked:true,message:t('当前预览没有该项。')}
 if(selected.has(id)){
  const excluded=new Set([id]);let change=true
  while(change){change=false;for(const row of plan.items)if(selected.has(row.id)&&!excluded.has(row.id)&&(row.dependsOn??[]).some(d=>excluded.has(d))){excluded.add(row.id);change=true}}
  return {selected:plan.selected.filter(x=>!excluded.has(x)),message:excluded.size>1?t("已同时撤选 {n} 项依赖该项的候选。").replace("{n}",String(excluded.size-1)):undefined}
 }
 if(!item.allowed)return {selected:plan.selected,blocked:true,message:item.issue||t('此项仍待复核。')}
 // Knowledge selections may bring their necessary dependencies into the
 // visible preview, never into the committed graph until final approval.
 if(item.kind==='knowledge'&&(plan.mode==='planet'||plan.mode==='domain')){
  const include=new Set(selected),visiting=new Set<string>()
  function add(row:C4Item):boolean{
   if(include.has(row.id))return true
   if(visiting.has(row.id)||!row.allowed||!['knowledge','planet','galaxy'].includes(row.kind))return false
   visiting.add(row.id)
   for(const id of row.dependsOn??[]){const dep=plan.items.find(x=>x.id===id);if(!dep||!add(dep))return false}
   visiting.delete(row.id);include.add(row.id);return true
  }
  if(!add(item))return {selected:plan.selected,blocked:true,message:t('必要依赖尚不可选，请查看候选原因。')}
  const extra=include.size-selected.size-1
  return {selected:[...include],message:extra>0?t('已在预览中补选 {n} 项必要依赖，确认前可审阅。').replace('{n}',String(extra)):undefined}
 }
 if((item.dependsOn??[]).some(d=>plan.items.some(x=>x.id===d)&&!selected.has(d)))return {selected:plan.selected,blocked:true,message:t('请先明确选择依赖的项目；系统不会替你勾选。')}
 return {selected:[...selected,id]}
}
export const c4Expired=(p:C4Plan)=>p.status==='expired'||(p.status==='preview'&&typeof p.expiresAt==='number'&&p.expiresAt*1000<=Date.now())
