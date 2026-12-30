import type {Body} from './BodyEditor'
import type {C4VisualType} from './C4DomainClient'
import type {PlotRecipe} from './V2RSurfaceClient'
import type {F1LearningImpact} from './F1LifecycleImpact'

export type D4Access={path:string;token:string;signal?:AbortSignal}
export type D4Mode='move'|'split'|'merge'
export type D4Tab='classification'|'environment'|'appearance'|'history'
export type D4ReclassificationTarget={planetId?:string;plotId?:string;noteId?:string;tab?:D4Tab}
type Position={x:number;z:number}
export type D4Move={plotId:string;targetPlanetId:string;targetX?:number;targetZ?:number}
export type D4ClassificationRequest={mode:D4Mode;reason:string;requestKey:string;moves:D4Move[];newPlanet?:{galaxyId:string;name:string;visualType:C4VisualType}}
export type D4Migration={knowledgeId:string;plotId:string;noteId:string;name:string;fromPlanetId:string;toPlanetId:string;oldPosition:Position;position:Position;positionChanged:boolean;sourceVersion:string}
export type D4Impact={notes:unknown[];references:unknown[];relationships:unknown[];plans:unknown[];projects:unknown[];evidence:unknown[];relationshipEvidence:unknown[];learningImpact?:F1LearningImpact}
type D4PreviewBase={previewToken:string;blocking:string[];impactRevision?:string}
export type D4ClassificationPreview=D4PreviewBase&{mode:D4Mode;migrations:D4Migration[];impact:D4Impact;newPlanet?:Body|null;preservesHistory:boolean;addsSharedReferences?:{noteId:string;planetId:string}[]}
export type D4EnvironmentRequest={planetId:string;reason:string;requestKey:string;targetVisualType?:C4VisualType;restoreChangeId?:string;seed?:number}
export type D4EnvironmentState={visualType:C4VisualType|null;recipe:Body['environmentRecipe']|null}
export type D4EnvironmentPreview=D4PreviewBase&{planetId:string;before:D4EnvironmentState;after:D4EnvironmentState;positions:{plotId:string;x:number;z:number}[];
 historyRevision:number;portPositions?:{portId:string;x:number;z:number}[];restoreChangeId?:string|null;conflicts:unknown[];preservesCoordinates:boolean;reason:string}
export type D4AppearanceRequest={plotId:string;historySeq:number;version:'before'|'after';reason:string;requestKey:string}
type D4AppearanceState={style:PlotRecipe['style'];scale:number}
export type D4AppearancePreview=D4PreviewBase&{plotId:string;planetId:string;historySeq:number;before:D4AppearanceState;after:D4AppearanceState;position:Position;preservesCoordinates:boolean}
export type D4HistoryPort={id:string;changeId:string;at:string;reason:string;plotId:string;knowledgeId:string;noteId:string;fromPlanetId:string;from:Position;
 toPlanetId:string;to:Position;current:(Position&{planetId:string})|null;sourceGone:boolean;sourceArchived:boolean;status:string}
export type D4EnvironmentHistory=Omit<D4EnvironmentPreview,'previewToken'>&{changeId:string;at:string}
export type D4AppearanceHistory={historySeq:number;at:string;plotId:string;knowledgeId:string;planetId:string;before:D4AppearanceState;after:D4AppearanceState}
export type D4History={ports:D4HistoryPort[];restrictedPortCount?:number;environmentHistory:D4EnvironmentHistory[];appearanceHistory:D4AppearanceHistory[]}
export type D4Receipt={changeId:string;bodies:Body[];mode?:D4Mode;migrations?:D4Migration[];historyId?:string;planetId?:string;plotId?:string;
 recipe?:Body['environmentRecipe']|null;appearance?:D4AppearanceState;impactRevision?:string}
export class D4Error extends Error{constructor(message:string,readonly status:number){super(message);this.name='D4Error'}}
const root='/api/v2/reclassification'
function details(value:unknown):string{
 if(typeof value==='string')return value
 if(value&&typeof value==='object'){
  const obj=value as {message?:string;blocking?:unknown[]}
  if(typeof obj.message==='string')return obj.message
  if(Array.isArray(obj.blocking))return obj.blocking.filter(x=>typeof x==='string').join('；')
 }
 return ''
}
async function post<T>(access:D4Access,suffix:string,body:object):Promise<T>{
 const response=await fetch(root+suffix,{method:'POST',signal:access.signal,cache:'no-store',
  headers:{'Content-Type':'application/json','X-Session':access.token},body:JSON.stringify({path:access.path,...body})})
 const result=await response.json().catch(()=>null)
 if(!response.ok)throw new D4Error(details(result?.detail)||(response.status===409?'当前预览已过期，请重新核对影响。':'未取得真实迁移回执。'),response.status)
 if(!result||typeof result!=='object'||Array.isArray(result))throw new D4Error('服务未返回完整迁移记录。',502)
 return result as T
}
function preview<T extends D4PreviewBase>(value:T):T{
 if(typeof value.previewToken!=='string'||!value.previewToken||!Array.isArray(value.blocking))throw new D4Error('预览未取得确认令牌或真实阻止原因。',502)
 return value
}
function receipt(value:D4Receipt){
 if(!value.changeId||!Array.isArray(value.bodies))throw new D4Error('未取得匹配的正式确认回执，请刷新。',502)
 return value
}
export async function readD4History(access:D4Access,planetId?:string){
 const value=await post<D4History>(access,'/history',planetId?{planetId}:{})
 if(!Array.isArray(value.ports)||!Array.isArray(value.environmentHistory)||!Array.isArray(value.appearanceHistory))throw new D4Error('历史记录不完整。',502)
 return value
}
export async function previewD4Classification(access:D4Access,request:D4ClassificationRequest){
 const value=preview(await post<D4ClassificationPreview>(access,'/preview',request))
 if(value.mode!==request.mode||!Array.isArray(value.migrations)||!value.impact||!value.preservesHistory||(value.impact.learningImpact&&!value.impactRevision))throw new D4Error('归类预览与当前方案或实际影响版本不一致。',502)
 return value
}
export async function confirmD4Classification(access:D4Access,request:D4ClassificationRequest,previewToken:string,expectedImpactRevision?:string){
 const value=receipt(await post<D4Receipt>(access,'/confirm',{...request,previewToken}))
 if(value.mode!==request.mode||!Array.isArray(value.migrations)||(expectedImpactRevision&&value.impactRevision!==expectedImpactRevision))throw new D4Error('归类回执与当前方案或实际影响版本不一致。',502)
 return value
}
export async function previewD4Environment(access:D4Access,request:D4EnvironmentRequest){
 const value=preview(await post<D4EnvironmentPreview>(access,'/environment/preview',request))
 if(value.planetId!==request.planetId||!Array.isArray(value.positions)||!value.preservesCoordinates)throw new D4Error('环境预览未能核对当前行星和原坐标。',502)
 return value
}
export async function confirmD4Environment(access:D4Access,request:D4EnvironmentRequest,previewToken:string){
 const value=receipt(await post<D4Receipt>(access,'/environment/confirm',{...request,previewToken}))
 if(value.planetId!==request.planetId)throw new D4Error('环境回执不属于选定行星。',502)
 return value
}
export async function previewD4Appearance(access:D4Access,request:D4AppearanceRequest){
 const value=preview(await post<D4AppearancePreview>(access,'/appearance/preview',request))
 if(value.plotId!==request.plotId||value.historySeq!==request.historySeq||!value.preservesCoordinates)throw new D4Error('外观预览无法核对当前地块和历史。',502)
 return value
}
export async function confirmD4Appearance(access:D4Access,request:D4AppearanceRequest,previewToken:string){
 const value=receipt(await post<D4Receipt>(access,'/appearance/confirm',{...request,previewToken}))
 if(value.plotId!==request.plotId)throw new D4Error('外观回执不属于选定地块。',502)
 return value
}
export async function cancelD4Preview(access:D4Access,requestKey:string,previewToken:string){
 const value=await post<{cancelled:boolean;requestKey:string}>(access,'/cancel',{requestKey,previewToken})
 if(!value.cancelled||value.requestKey!==requestKey)throw new D4Error('没有得到取消预览的真实回执。',502)
 return value
}