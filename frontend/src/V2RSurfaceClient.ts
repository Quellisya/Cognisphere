import type {E7DecorationAppearance} from './E7DecorationScene'
export type PlotRecipe={
  version:1;artRevision:2;seed:number;archetype:'arcade'|'terrace'|'rotunda';
  style:'jade'|'copper'|'slate';components?:Record<string,number>
}
export type KnowledgePlot={
  id:string;knowledgeId:string;noteId:string;sourceNoteId:string;noteIds:string[];
  planetId:string;regionId:string;cityId:string;districtId:string;x:number;z:number;
  name:string;scale?:number;status:'pending'|'unlocked';stage:0|1|2|3|4;stageRuleVersion?:string|null;historicalStage?:0|1|2|3|4|null;mastery?:number|null;stageMissingReason?:string;nextStageThreshold?:{stage:2|3|4;minimumMastery:number|string;reason:string}|null;recipe:PlotRecipe;sourceMissing:boolean;evidenceTaskIds?:string[];decorations?:E7DecorationAppearance[]
}
export type SurfaceLink={id:string;node:string;target:string;kind:string}
export type SurfaceView={
  planetId:string;revision:string|number;plots:KnowledgePlot[];links:SurfaceLink[];unplaced:{noteId:string;name:string}[]
}
export type SurfaceScope={path:string;planetId:string}
export type PlaceRequest=SurfaceScope&{noteId:string;name?:string;relatedNoteIds?:string[]}
export type MoveRequest=SurfaceScope&{plotId:string;x:number;z:number}
export type AppearanceRequest=SurfaceScope&{plotId:string;style:PlotRecipe['style'];scale:number}
export type SurfacePreview={previewToken:string;revision:string|number;before:KnowledgePlot|null;after:KnowledgePlot;willLink?:boolean}
async function json<T>(response:Response):Promise<T>{
  if(!response.ok){
    const error=await response.json().catch(()=>null)
    throw Error(typeof error?.detail==='string'?error.detail:typeof error?.detail?.message==='string'?error.detail.message:'无法完成地块操作，请检查当前工作区。')
  }
  return response.json()
}
function checkedView(view:SurfaceView,planetId:string){
  if(view.planetId!==planetId||!Array.isArray(view.plots)||!Array.isArray(view.links)||!Array.isArray(view.unplaced))
    throw Error('地块数据与选定星球不一致，请重试。')
  return view
}
export async function readSurface(scope:SurfaceScope,signal?:AbortSignal):Promise<SurfaceView>{
  return checkedView(await json<SurfaceView>(await fetch('/api/v2/surface?'+new URLSearchParams(scope),
    {signal,cache:'no-store'})),scope.planetId)
}
async function request<T>(action:string,body:PlaceRequest|MoveRequest|AppearanceRequest,token:string,previewToken?:string):Promise<T>{
  return json<T>(await fetch('/api/v2/surface/'+action,{
    method:'POST',headers:{'Content-Type':'application/json','X-Session':token},
    body:JSON.stringify({...body,...(previewToken?{previewToken}:{})})
  }))
}
export const previewPlace=(body:PlaceRequest,token:string)=>request<SurfacePreview>('place-preview',body,token)
export const previewMove=(body:MoveRequest,token:string)=>request<SurfacePreview>('move-preview',body,token)
export const previewAppearance=(body:AppearanceRequest,token:string)=>request<SurfacePreview>('appearance-preview',body,token)
export async function confirmPlace(body:PlaceRequest,token:string,previewToken:string){
  return checkedView(await request<SurfaceView>('place',body,token,previewToken),body.planetId)
}
export async function confirmMove(body:MoveRequest,token:string,previewToken:string){
  return checkedView(await request<SurfaceView>('move',body,token,previewToken),body.planetId)
}
export async function confirmAppearance(body:AppearanceRequest,token:string,previewToken:string){
  return checkedView(await request<SurfaceView>('appearance',body,token,previewToken),body.planetId)
}
export const notePlots=(view:SurfaceView|undefined,noteId:string)=>view?.plots.filter(plot=>
  plot.noteId===noteId||plot.sourceNoteId===noteId||plot.noteIds.includes(noteId))??[]
