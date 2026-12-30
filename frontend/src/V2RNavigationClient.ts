import {stageVerificationText,type StageVerification} from "./E1LearningClient"
import type {KnowledgePlot,SurfaceLink,SurfacePreview,SurfaceView} from './V2RSurfaceClient'
import type {SceneBody} from './V2RSceneModel'
import type {MigrationHistory} from './V2RMigrationScene'
export type NavPlanet=Pick<SceneBody,'id'|'name'|'parent'|'kind'|'celestial'>
export type NavReference={noteId:string;name:string;source?:string;missing:boolean;ownerKnowledgeId:string|null;plotIds:string[]}
export type NavStep={stageId?:string;verification?:StageVerification;number:number;nodeId:string;knowledgeId:string|null;plotId:string|null;planetId:string|null;name:string;done:boolean;skipped:string;missing:boolean}
export type NavRoute={goalRevision?:number|string;id:string;scope:string;deadline:string;scheduled:boolean;steps:NavStep[]}
export const routeStepStatus=(step:NavStep)=>step.missing?'失效目标':step.verification?stageVerificationText[step.verification]:step.done?'已完成':'待学习'
export type ReviewRevivalEvent={eventId:string;at?:string;directKnowledgeIds:string[];projectionPlanetIds:string[];neighborKnowledgeIds:string[];relationId:string|null}
export type NavigationSnapshot={workspaceId:string;revision:string|number;planets:NavPlanet[];plots:KnowledgePlot[];links:SurfaceLink[];references:NavReference[];routes:NavRoute[];pendingLinks?:(SurfaceLink&{status:'pending';sourceNoteId?:string;targetNoteId?:string})[];migrationPorts?:MigrationHistory[];reviewRevivalEvents?:ReviewRevivalEvent[]}
export type NavigationRequest={kind:'relation'|'free'|'learning'|'history';targetPlanetId:string;targetPlotId?:string;knowledgeId?:string;routeId?:string;routeNumber?:number;historyId?:string;historyTarget?:'origin'|'current'}
export type NavigationSource={planetId:string;selectedPlotId:string}
export type NavigationTransition={kind:NavigationRequest['kind'];sourcePlanetId:string;targetPlanetId:string;sourcePlotId?:string;targetPlotId?:string;edgeId?:string;routeId?:string;routeNumber?:number;historyId?:string;historyTarget?:'origin'|'current'}
export type ReferenceRequest={path:string;planetId:string;plotId:string;noteId:string;action:'attach'|'detach'}
async function checked<T>(response:Response):Promise<T>{
  if(!response.ok){const data=await response.json().catch(()=>null);throw Error(typeof data?.detail==='string'?data.detail:typeof data?.detail?.message==='string'?data.detail.message:'当前工作区的导航请求失败。')}
  return response.json()
}
export async function readNavigation(path:string,signal?:AbortSignal):Promise<NavigationSnapshot>{
  const data=await checked<NavigationSnapshot>(await fetch('/api/v2/surface/navigation?'+new URLSearchParams({path}),{cache:'no-store',signal}))
  if(!data.workspaceId||!Array.isArray(data.planets)||!Array.isArray(data.plots)||!Array.isArray(data.links)||!Array.isArray(data.references)||!Array.isArray(data.routes)||data.pendingLinks!==undefined&&!Array.isArray(data.pendingLinks)||data.migrationPorts!==undefined&&!Array.isArray(data.migrationPorts))throw Error('导航数据格式不一致，请刷新。')
  if(data.reviewRevivalEvents!==undefined){
    const ids=(v:unknown):v is string[]=>Array.isArray(v)&&v.every(id=>typeof id==='string'&&!!id)&&new Set(v).size===v.length
    if(!Array.isArray(data.reviewRevivalEvents)||!data.reviewRevivalEvents.every(e=>e&&typeof e.eventId==='string'&&!!e.eventId&&ids(e.directKnowledgeIds)&&ids(e.neighborKnowledgeIds)&&ids(e.projectionPlanetIds)&&(e.relationId===null||typeof e.relationId==='string')))throw Error('复习回响记录无法核对。')
  }
  return data
}
async function reference<T>(action:string,body:ReferenceRequest,token:string,previewToken?:string){return checked<T>(await fetch('/api/v2/surface/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Session':token},body:JSON.stringify({...body,...(previewToken?{previewToken}:{})})}))}
export const previewReference=(body:ReferenceRequest,token:string)=>reference<SurfacePreview>('reference-preview',body,token)
export async function confirmReference(body:ReferenceRequest,token:string,previewToken:string){
  const result=await reference<SurfaceView>('reference',body,token,previewToken)
  if(result.planetId!==body.planetId)throw Error('返回的地块数据不属于当前星球。')
  return result
}
/** Resolve only a currently authorized address from actual migration receipts.
 * Earlier 'to' is history, not a present plot or a formal relation. */
export function resolveHistoricalDestination(snapshot:NavigationSnapshot,historyId:string,target:'origin'|'current'):NavigationRequest|undefined{
 const matches=(snapshot.migrationPorts??[]).filter(port=>port.id===historyId)
 if(matches.length!==1)return
 const port=matches[0]
 if(!port.id||!port.plotId||!port.knowledgeId||!port.noteId)return
 if(target==='origin'){
  if(port.sourceGone||port.sourceArchived||!snapshot.planets.some(p=>p.id===port.fromPlanetId)||!Number.isFinite(port.from.x)||!Number.isFinite(port.from.z))return
  return {kind:'history',historyId,historyTarget:'origin',targetPlanetId:port.fromPlanetId}
 }
 if(!port.current||!['available','at-current'].includes(port.status)||!snapshot.planets.some(p=>p.id===port.current?.planetId))return
 const plot=snapshot.plots.find(p=>p.id===port.plotId&&p.knowledgeId===port.knowledgeId&&p.noteId===port.noteId&&p.planetId===port.current?.planetId&&p.x===port.current.x&&p.z===port.current.z&&!p.sourceMissing)
 if(!plot)return
 return {kind:'history',historyId,historyTarget:'current',targetPlanetId:plot.planetId,targetPlotId:plot.id,knowledgeId:plot.knowledgeId}
}
/** Validate the action against the actual latest scoped resource; never create an edge or infer a target. */
export function authorizeTransition(snapshot:NavigationSnapshot,source:NavigationSource,request:NavigationRequest):NavigationTransition|undefined{
  if(!snapshot.planets.some(p=>p.id===source.planetId)||!snapshot.planets.some(p=>p.id===request.targetPlanetId))return
  const origin=snapshot.plots.find(p=>p.id===source.selectedPlotId&&p.planetId===source.planetId)
  const destination=request.targetPlotId?snapshot.plots.find(p=>p.id===request.targetPlotId&&p.planetId===request.targetPlanetId):undefined
  if(request.targetPlotId&&!destination||request.knowledgeId&&request.knowledgeId!==destination?.knowledgeId)return
  const common={kind:request.kind,sourcePlanetId:source.planetId,targetPlanetId:request.targetPlanetId,
    sourcePlotId:origin?.id,targetPlotId:destination?.id}
  if(request.kind==='history'){
    if(!request.historyId||!request.historyTarget)return
    const allowed=resolveHistoricalDestination(snapshot,request.historyId,request.historyTarget)
    if(!allowed||allowed.targetPlanetId!==request.targetPlanetId||allowed.targetPlotId!==request.targetPlotId||allowed.knowledgeId!==request.knowledgeId)return
    return {...common,historyId:request.historyId,historyTarget:request.historyTarget}
  }
  if(request.kind==='free')return common
  if(request.kind==='relation'){
    const denied=new Set(['invalid','pending','candidate','review','revoked','ignored','dismissed','proposed','待复核','失效','待证','候选','未确认'])
    const edge=snapshot.links.find(e=>e.id===request.routeId&&e.node===origin?.knowledgeId&&e.target===destination?.knowledgeId&&e.kind!=='投影'&&!denied.has((e as SurfaceLink&{status?:string}).status??'')&&!denied.has((e as SurfaceLink&{state?:string}).state??''))
    return origin&&destination&&edge?{...common,edgeId:edge.id}:undefined
  }
  const route=snapshot.routes.find(r=>r.id===request.routeId)
  // `skipped` identifies the preceding prerequisite, never the current stage.
  // The backend retains original ordinals after filtering completed/skipped predecessors.
  const matches=route?.steps.filter(s=>!s.missing&&!s.done&&Number.isInteger(s.number)&&s.number>0&&
    s.planetId===request.targetPlanetId&&s.plotId===(destination?.id??null)&&
    (s.knowledgeId??null)===(destination?.knowledgeId??null)&&
    (request.routeNumber===undefined||s.number===request.routeNumber))??[]
  const step=matches.length===1?matches[0]:undefined
  return route&&step?{...common,routeId:route.id,routeNumber:step.number}:undefined
}
