import {useEffect, useMemo, useRef, useState, useId, type KeyboardEvent, type PointerEvent} from 'react'
import * as T from 'three'
import {stableValue,type SceneBody} from './V2RSceneModel'
import {createFlightState, stepFlight, flightPose, MIN_GROUND_CLEARANCE, type FlightState, type FlightInput, type HeightSampler} from './V2RFlightModel'
import {makeFlightTerrain, PLANET_RADIUS, terrainHydrologyStations} from './V2RFlightTerrain'
import {persistedFlightEnvironment} from './V2RFlightEntry'
import type {C4Recipe} from './C4DomainClient'
import type {WaterSample} from './D1Waterfront'
import type {HydrologyProtection} from './V2RHydrology'
import {makeKnowledgeLandscape, plotCoordinate, type LandscapePlot, type LandscapeTarget} from './V2RKnowledgeLandscape'
import {copyFlight, locateFeature, locateOverview, lookAtFeature} from './V2RFeatureFlight'
import {makeNavigationLayers,isFormal,isPending,type NavigationEndpoint} from './V2RNavigationLayers'
import type {BoundCandidateEdge} from './C5CandidateOverlay'
import {resolveHistoricalDestination,readNavigation,authorizeTransition,type NavigationSnapshot,type ReviewRevivalEvent,type NavStep,type NavigationRequest} from './V2RNavigationClient'
import {makeHistoricalMarkers,type MigrationHistory} from './V2RMigrationScene'
import {V2RNoteReader,type ReaderReference} from './V2RNoteReader'
import {LibraryPrivacyCard,LibraryOwnership,LibraryHistory} from './V2RLibraryPanels'
import {readLibraryNote,readerAttachments,downloadLocalAttachment,type LibraryDetail} from './V2RLibraryClient'
import {noteReferences,stableNoteHref} from './StableNoteLink'
import {referenceLabels} from './V2RReferenceLabel'
import {C6GuideBadge} from './C6GuideVisual'
import {E5KnowledgeMasteryPanel} from './E5MasteryOverview'
import {ReviewRevivalFeedback,useReviewRevival} from './E6ReviewFeedback'
import type {E5VerificationTarget} from './E5MasteryPresentation'
import './v2r-flight-scene.css'

type Direction = [number,number,number]
type ChartPoint=[number,number]
type WaterfrontBounds=NonNullable<ReturnType<ReturnType<typeof makeKnowledgeLandscape>['waterfrontBounds']>>
type ViewBounds={x:number;z:number;halfWidth:number;halfDepth:number;maxHeight:number}
type ProtectionAppearance=ReturnType<typeof makeFlightTerrain>['hydrologyProtectionStatus']
const EMPTY_PROTECTION:HydrologyProtection=Object.freeze([])
type HydrologyTrace={water:boolean;bed:number;groundHeight:number;waterSurface:number;waterDepth:number;hydrologyId?:string;groundClearance:number;bedClearance:number;waterSurfaceClearance?:number;surfaceMeshHeight:number}
type WaterfrontTrace={id:string;lod:number;waterId:string;west:ChartPoint;east:ChartPoint;midpoint:ChartPoint;deck:number;span:number;surface:number;waterPoints:number;routePointCount:number;routeStart:ChartPoint;routeEnd:ChartPoint}
const chartPoint=(p:unknown):p is ChartPoint=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)
const sceneLabel=(key:string,family:string)=>key==='spring'?'水源与泉眼':key==='lagoon-source'?'源头湖泊':key==='river'?'河道与河岸':family==='rocky-highland'?'汇入湖泊':family==='wetland-archipelago'?'湿地泻湖':'河口与海岸'
export type FlightLink = {id?:string;node:string;target:string;kind:string;status?:string;state?:string}
type Plot=LandscapePlot & {noteId?:string;sourceNoteId?:string;sourceMissing?:boolean;noteIds?:string[]}
type Props = {planet:SceneBody; onReturn:()=>void; startDirection?:Direction;
  workspacePath?:string; token?:string; profileInstanceId?:string|null; workspaceInstanceScope?:string; onOpenMasteryAssessment?:(target:E5VerificationTarget&{reviewKnowledgeId?:string})=>void; masteryRevision?:number|string; hydrologyProtection?:HydrologyProtection;hydrologyProtectionRevision?:string;plots?:readonly Plot[]; links?:readonly FlightLink[];
  plotRevision?:string|number; initialPlotId?:string; onAdjustPlot?:(plotId:string)=>void;
  navigation?:NavigationSnapshot;candidateEdges?:readonly BoundCandidateEdge[];initialCandidateVisible?:boolean;onRefreshCandidates?:()=>void;restoreNavigation?:FlightNavigationFrame;initialNavigationKind?:FlightNavigationRequest['kind'];initialRelationsVisible?:boolean;initialHistoryId?:string;
  onNavigate?:(request:FlightNavigationRequest,frame:FlightNavigationFrame)=>void;
  onBackNavigation?:()=>void;hasNavigationBack?:boolean;onOpenReaderGuide?:()=>void;onOpenRelationInspect?:(target:{noteId:string;expectedVersion?:string;plotId?:string})=>void;guideName?:string;guideOverlayActive?:boolean}
type PlotPick = LandscapeTarget & {
  distance:number;point:Direction;mesh:string;instanceId?:number;
  geometryWorldScale?:Direction;geometryPalette:string[];visualStyle?:string
}
type OverviewNotice={mode:'full'|'partial'|'blocked';width?:number;depth?:number;included?:number;total?:number}
export type FlightVisit = {pose:FlightState; selectedId:string; source:'ray'|'locate'|'';overviewNotice?:OverviewNotice;historicalReceiptId?:string}
type FlightView='surface'|'reader'|'tree'|'network'|'list'
type LayerState={relations:boolean;jump:boolean;learning:boolean;candidates?:boolean;pending?:boolean}
export type FlightNavigationRequest=NavigationRequest
export type FlightNavigationFrame={
  planetId:string;pose:FlightState;selectedPlotId:string;selectionSource:'ray'|'locate'|'';
  localHistory:FlightVisit[];regionFilter:string;cityFilter:string;districtFilter:string;query:string;page:number;overviewNotice?:OverviewNotice;
  paused:boolean;layers:LayerState;focusRouteIds?:string[];activeView?:FlightView;
  requestedNoteId?:string;readerTrail?:readonly ReaderVisit[];readerScroll?:number;learningRouteId?:string;freeDestination?:string;jumpTargetId?:string;freeQuery?:string;scrollY?:number;plotListScroll?:number;sidebarScroll?:number;
  historicalReceiptId?:string;originRoute?:{kind:string;id?:string;plotId?:string;number?:string}
}
type ReaderVisit={id:string;scroll:number}
const noteHeading=(body:string)=>(body.trim().split(/\r?\n/)[0]??'').replace(/^#{1,6}\s+/,'').trim()||'原始笔记'
type GroupKind='regionId'|'cityId'|'districtId'
type FocusGroupKind=GroupKind|'public'
const EMPTY_PLOTS:readonly Plot[]=[]
const EMPTY_LINKS:readonly FlightLink[]=[]
const EMPTY_HISTORIES:readonly MigrationHistory[]=[]
const EMPTY_CANDIDATES:readonly BoundCandidateEdge[]=[]
type Motion = 'forward'|'back'|'left'|'right'|'down'|'up'|'yawLeft'|'yawRight'|'pitchUp'|'pitchDown'
type Drag = {x:number;y:number}
type Trace = {
  planetId:string; frame:number; position:Direction; quaternion:[number,number,number,number];
  forward:Direction; up:Direction; target:Direction;cameraFov:number;
  normal:Direction; heading:Direction; pitch:number; elapsed:number; travelMeters:number;
  altitude:number; terrainHeight:number; analyticTerrainHeight:number; clearance:number; radius:number; speed:number;
  cloudAltitudeBand:[number,number]; insideCloudBand:boolean; worldGenerationId:string;
  terrainFamily:string; environmentRecipe?:C4Recipe;
  insideCloud:boolean; cloudDensity:number; cloudInsideCount:number; cloudInstanceIds:number[];
  meshGroundHeight:number; meshClearance:number; hydrology:HydrologyTrace;hydrologyProtection:{revision?:string;protectedCount:number;status:ProtectionAppearance['status'];blocked:string[]};
  drawCalls:number; triangles:number; terrainDraws:number; cloudDraws:number;waterTerrainDraws:number;submergedBedDraws:number;
  biomeDraws:number; drawnBiomes:string[]; townDraws:number; drawnTownComponents:string[];
  drawnSettlements:{id:string;lod:number;chartAnchor:[number,number]}[];waterfrontDraws:number;drawnWaterfrontComponents:string[];drawnWaterfronts:WaterfrontTrace[];
  renderedAssetIds:string[]; drawingBuffer:[number,number]; paused:boolean;
  selectedPlotId:string; relatedPlotIds:string[]; renderedPlotIds:string[]; landscapeDraws:number;
  drawnRelationIds:string[]; relationshipDraws:number; landscapeRevision?:string|number;drawnHistoryMarkerIds:string[];selectedHistoryId:string;
  navigationLayers:LayerState;drawnNavigation:{relations:string[];jump:string[];learning:string[];candidates:string[];pending:string[]};
  learningRouteId?:string;activeView:FlightView;
  input:FlightInput
}
type Runtime = {
  pause(value:boolean):void; wake():void; release():void; steer(x:number,y:number):void
  snapshot():FlightState; restore(pose:FlightState):void; suspend(value:boolean,redactRoutes?:boolean):void
  setLandscape(plots:readonly LandscapePlot[]):void; highlight(id:string):void
  focusPlot(id:string,locate:boolean):boolean;focusHistory(id:string):boolean;highlightHistory(id?:string):void; focusGroup(kind:FocusGroupKind,id:string):boolean;focusScenery(id:string):boolean;waterfrontBounds():WaterfrontBounds|undefined
  pick(x:number,y:number):PlotPick|undefined
  syncNavigation():void;setLayers(visibility:LayerState):void;setReviewRevival(event?:ReviewRevivalEvent):void
}
const clamp=(n:number,min:number,max:number)=>Math.max(min,Math.min(max,n))
/** Fog strength is tied to the actual visible cloud geometry, not to a guessed altitude band. */
export function cloudVisualDensity(sample:{inside:boolean;density:number}){
  return sample.inside&&Number.isFinite(sample.density)?clamp(sample.density,0,1):0
}
const keyMap:Record<string,Motion> = {
  w:'forward',s:'back',a:'left',d:'right',q:'down',e:'up',
  arrowleft:'yawLeft',arrowright:'yawRight',arrowup:'pitchUp',arrowdown:'pitchDown'
}
export function flightKey(key:string):Motion|undefined {
  return Object.hasOwn(keyMap,key.toLowerCase()) ? keyMap[key.toLowerCase()] : undefined
}
const axis=(held:ReadonlySet<Motion>, plus:Motion, minus:Motion)=>Number(held.has(plus))-Number(held.has(minus))
export function flightInput(held:ReadonlySet<Motion>, drag:Drag, dt:number):FlightInput {
  const consume=(key:'x'|'y')=>{
    if(!(dt>0))return 0
    const value=clamp(drag[key]/dt,-1,1)
    drag[key]-=value*dt
    if(Math.abs(drag[key])<1e-6)drag[key]=0
    return value
  }
  return {
    forward:axis(held,'forward','back'),strafe:axis(held,'right','left'),lift:axis(held,'up','down'),
    yaw:clamp(axis(held,'yawRight','yawLeft')+consume('x'),-1,1),
    pitch:clamp(axis(held,'pitchUp','pitchDown')+consume('y'),-1,1)
  }
}
const labels:Record<Motion,string> = {
  forward:'前进',back:'后退',left:'左移',right:'右移',down:'下降',up:'上升',
  yawLeft:'左转',yawRight:'右转',pitchUp:'仰视',pitchDown:'俯视'
}

function Hold({motion,disabled,press,release}:{
  motion:Motion; disabled:boolean; press:(source:string,motion:Motion)=>void; release:(source:string)=>void
}) {
  const pointer=(e:PointerEvent<HTMLButtonElement>)=>'touch:'+e.pointerId+':'+motion
  const key='button:'+motion
  return <button type="button" disabled={disabled} aria-label={labels[motion]} data-flight-control={motion}
    onPointerDown={e=>{
      if(e.button!==0)return
      e.preventDefault()
      try{e.currentTarget.setPointerCapture(e.pointerId)}catch{}
      press(pointer(e),motion)
    }}
    onPointerUp={e=>release(pointer(e))} onPointerCancel={e=>release(pointer(e))}
    onLostPointerCapture={e=>release(pointer(e))}
    onKeyDown={e=>{if(e.key===' '||e.key==='Enter'){e.preventDefault();press(key,motion)}}}
    onKeyUp={e=>{if(e.key===' '||e.key==='Enter'){e.preventDefault();release(key)}}}
    onBlur={()=>release(key)}>
    {labels[motion]}
  </button>
}

function backgroundStars(){
  const points:number[]=[]
  // Deterministic visual background, not knowledge objects nor flight waypoints.
  for(let i=0;i<420;i++){
    const y=1-2*(i+.5)/420, a=i*Math.PI*(3-Math.sqrt(5)), r=Math.sqrt(1-y*y)
    points.push(152000*r*Math.cos(a),152000*y,152000*r*Math.sin(a))
  }
  const geometry=new T.BufferGeometry().setAttribute('position',new T.Float32BufferAttribute(points,3))
  const material=new T.PointsMaterial({color:0xc9d9ef,size:68,transparent:true,opacity:.7,depthWrite:false})
  return new T.Points(geometry,material)
}
function formatMeters(n:number){return Math.abs(n)>=1000?(n/1000).toFixed(2)+' km':n.toFixed(1)+' m'}

/** A step's skipped field records its preceding prerequisite, not the current step.
 * Ordinals are the persisted numbers, including gaps after backend filtering. */
export function learningStepAvailable(step:NavStep){
  return !step.missing&&!step.done&&!!step.planetId
}
export function learningGeometryRows(steps:readonly NavStep[]){
  return steps.map(step=>({
    id:learningStepAvailable(step)
      ?step.knowledgeId??(step.planetId?'planet:'+step.planetId:'__missing_step_'+step.number)
      :'__missing_step_'+step.number,
    number:step.number
  }))
}
/** Only existing, non-projection formal links between real plot knowledge identities. */
export function oneHopPlots(id:string,plots:readonly Plot[],links:readonly FlightLink[]){
  const root=plots.find(p=>p.id===id)
  if(!root)return []
  const related=new Set<string>()
  for(const link of links){
    if(link.kind==='投影'||['invalid','pending','待复核','失效','待证'].includes(link.status??'')||
       ['invalid','pending','待复核','失效','待证'].includes(link.state??''))continue
    if(link.node===root.knowledgeId)related.add(link.target)
    if(link.target===root.knowledgeId)related.add(link.node)
  }
  return plots.filter(p=>p.planetId===root.planetId&&p.id!==id&&related.has(p.knowledgeId))
}

/** Rebuild only the world projection at the existing physical camera position, not the flight state. */
export function refreshLandscapeAtPose(rows:readonly LandscapePlot[],pose:FlightState,heightAt:HeightSampler,recipe?:C4Recipe,landAt?:(normal:readonly [number,number,number])=>boolean,townGroundHeight?:HeightSampler,waterAt?:(normal:readonly [number,number,number])=>WaterSample,protection?:HydrologyProtection){
  return makeKnowledgeLandscape(pose.planetId,rows,heightAt,recipe?.visualType,landAt,townGroundHeight,
    new T.Vector3(...flightPose(pose).position),waterAt,protection)
}

export function V2RFlightScene({planet,onReturn,startDirection,workspacePath,token,profileInstanceId,workspaceInstanceScope,onOpenMasteryAssessment,masteryRevision,hydrologyProtection,hydrologyProtectionRevision,plots=EMPTY_PLOTS,links=EMPTY_LINKS,
  plotRevision,initialPlotId,onAdjustPlot,navigation,candidateEdges=EMPTY_CANDIDATES,initialCandidateVisible,onRefreshCandidates,restoreNavigation,initialNavigationKind,initialRelationsVisible,initialHistoryId,onNavigate,onBackNavigation,hasNavigationBack,onOpenReaderGuide,onOpenRelationInspect,guideName,guideOverlayActive=false}:Props){
  // The actual saved recipe determines both visuals and metric geometry. A
  // rename or an edited preview color cannot reinitialize the live world.
  const recipe=useMemo(()=>persistedFlightEnvironment(planet),
    [planet.environmentRecipe?.version,planet.environmentRecipe?.visualType,planet.environmentRecipe?.seed])
  const terrainFamily=recipe?.visualType??'legacy-a8'
  // Only an explicitly read-only demo may use the known empty protection set.
  // The real adapter gates this too; direct personal entry cannot bypass it.
  const protectionReady=!recipe||(workspacePath===undefined&&token===undefined)||
    (hydrologyProtection!==undefined&&typeof hydrologyProtectionRevision==='string'&&/^[a-f0-9]{64}$/i.test(hydrologyProtectionRevision))
  const protectionFootprints=recipe?(hydrologyProtection??EMPTY_PROTECTION):EMPTY_PROTECTION
  const sceneryStations=useMemo(()=>protectionReady?terrainHydrologyStations(planet.id,recipe,protectionFootprints):[],[planet.id,recipe,protectionReady,protectionFootprints])
  const geometryScope=JSON.stringify([planet.id,workspacePath??'',token??'',recipe?.version,recipe?.visualType,recipe?.seed])
  const restored=restoreNavigation?.planetId===planet.id&&restoreNavigation.pose.planetId===planet.id?restoreNavigation:undefined
  const [status,setStatus]=useState<'starting'|'webgl2'|'unavailable'|'lost'>('starting')
  const [paused,setPaused]=useState(restored?.paused??false)
  const [readout,setReadout]=useState<Trace>()
  const [protectionAppearance,setProtectionAppearance]=useState<ProtectionAppearance>()
  const geometryResume=useRef<{scope:string;pose:FlightState}|undefined>(undefined)
  const host=useRef<HTMLDivElement>(null),canvas=useRef<HTMLCanvasElement>(null),rootElement=useRef<HTMLElement>(null)
  const active=useRef(new Map<string,Motion>())
  const runtime=useRef<Runtime|null>(null)
  const initialDirection=useRef(startDirection)
  const pressed=useRef<{id:number;x:number;y:number;distance:number}|null>(null)
  const pausedRef=useRef(restored?.paused??false)
  const [selectedId,setSelectedId]=useState(restored?.selectedPlotId??'')
  const [selectedHistoryId,setSelectedHistoryId]=useState(restored?.historicalReceiptId??'')
  const [historyLocateError,setHistoryLocateError]=useState('')
  const selectedHistoryRef=useRef(restored?.historicalReceiptId??'')
  const [selectionSource,setSelectionSource]=useState<'ray'|'locate'|''>(restored?.selectionSource??'')
  const selectedRef=useRef(restored?.selectedPlotId??''),sourceRef=useRef<'ray'|'locate'|''>(restored?.selectionSource??'')
  const [history,setHistory]=useState<FlightVisit[]>(()=>restored?.localHistory.map(v=>({...v,pose:copyFlight(v.pose)}))??[])
  const [landError,setLandError]=useState(false)
  const [overviewNotice,setOverviewNotice]=useState<OverviewNotice|undefined>(restored?.overviewNotice)
  const [sceneryOpen,setSceneryOpen]=useState(false),[sceneryChoice,setSceneryChoice]=useState('')
  const [waterfront,setWaterfront]=useState<WaterfrontBounds>(),[sceneryStatus,setSceneryStatus]=useState<'blocked'|'located'>()
  const sceneChoice=sceneryChoice==='waterfront'&&waterfront?'waterfront':sceneryStations.find(s=>s.id===sceneryChoice)?.id??sceneryStations[0]?.id??''
  const [activeView,setActiveView]=useState<FlightView>(restored?.activeView??'surface')
  const reading=activeView!=='surface',readingRef=useRef(reading)
  const guideOverlayRef=useRef(guideOverlayActive);guideOverlayRef.current=guideOverlayActive
  useEffect(()=>{runtime.current?.suspend(guideOverlayActive||readingRef.current,guideOverlayActive)},[guideOverlayActive])
  const viewRef=useRef<FlightView>(activeView);viewRef.current=activeView
  const [requestedNoteId,setRequestedNoteId]=useState<string|undefined>(restored?.requestedNoteId)
  const [readerTrail,setReaderTrail]=useState<ReaderVisit[]>(()=>restored?.readerTrail?.map(v=>({...v}))??[])
  const readerArea=useRef<HTMLElement>(null),readerRestore=useRef<{scroll:number;focusedId?:string}|undefined>(restored?.readerScroll!==undefined?{scroll:restored.readerScroll}:undefined)
  const [layers,setLayers]=useState<LayerState>(restored?.layers??{relations:initialRelationsVisible??true,jump:false,learning:false,candidates:initialCandidateVisible??false,pending:true})
  const [learningRouteId,setLearningRouteId]=useState(restored?.learningRouteId??'')
  const [freeDestination,setFreeDestination]=useState(restored?.freeDestination??'')
  const [freeQuery,setFreeQuery]=useState(restored?.freeQuery??'')
  const [jumpTargetId,setJumpTargetId]=useState(restored?.jumpTargetId??'')
  const revival=useReviewRevival(JSON.stringify([workspacePath,workspaceInstanceScope,profileInstanceId,planet.id]),navigation)
  const revivalRef=useRef(revival.event);revivalRef.current=revival.event
  useEffect(()=>{runtime.current?.setReviewRevival(guideOverlayActive||reading?undefined:revival.event)},[revival.event,guideOverlayActive,reading,status])
  const navigationRef=useRef(navigation),candidateRef=useRef(candidateEdges),layerRef=useRef(layers),learningRef=useRef(learningRouteId),jumpRef=useRef(jumpTargetId)
  navigationRef.current=navigation;candidateRef.current=candidateEdges;layerRef.current=layers;learningRef.current=learningRouteId;jumpRef.current=jumpTargetId
  const arrivedRef=useRef(!!restored),scrollRestoredRef=useRef(false),restoreScrollRequest=useRef<number>(0)
  const [library,setLibrary]=useState<LibraryDetail>(),[noteFailed,setNoteFailed]=useState(false),[noteRetry,reloadNote]=useState(0)
  const [regionFilter,setRegionFilter]=useState(restored?.regionFilter??''),[cityFilter,setCityFilter]=useState(restored?.cityFilter??'')
  const [query,setQuery]=useState(restored?.query??''),[page,setPage]=useState(restored?.page??0)
  const readerHeading=useRef<HTMLHeadingElement>(null),readButton=useRef<HTMLButtonElement>(null)
  const actualPlots=useMemo(()=>plots.filter(p=>p.planetId===planet.id),[plots,planet.id])
  const plotsRef=useRef(actualPlots),linksRef=useRef(links),revisionRef=useRef(plotRevision)
  plotsRef.current=actualPlots;linksRef.current=links;revisionRef.current=plotRevision
  const selected=actualPlots.find(p=>p.id===selectedId)
  const related=useMemo(()=>oneHopPlots(selectedId,actualPlots,links),[selectedId,actualPlots,links])
  const localHistories=(navigation?.migrationPorts??EMPTY_HISTORIES).filter(h=>h.fromPlanetId===planet.id&&!h.sourceGone&&!h.sourceArchived)
  const allNavPlots=navigation?.plots??actualPlots
  const navByKnowledge=new Map(allNavPlots.map(p=>[p.knowledgeId,p]))
  const navByPlot=new Map(allNavPlots.map(p=>[p.id,p]))
  const outgoing=(navigation?.links??[]).filter(edge=>isFormal(edge)&&edge.node===selected?.knowledgeId&&navByKnowledge.has(edge.target))
  const pendingEdges=(navigation?.pendingLinks??[]).filter(edge=>isPending(edge)&&!!selected&&(edge.node===selected.knowledgeId||edge.target===selected.knowledgeId))
  const incoming=(navigation?.links??[]).filter(edge=>isFormal(edge)&&edge.target===selected?.knowledgeId&&navByKnowledge.has(edge.node))
  const references=(navigation?.references??[]).filter(reference=>!!selected&&reference.plotIds.includes(selected.id))
  const referenceMeta=referenceLabels(references,navigation),allReferenceMeta=referenceLabels(navigation?.references??[],navigation)
  const referenceDescriptionId=useId()
  const primaryNoteId=selected?.noteId
  const activeReference=requestedNoteId?references.find(r=>r.noteId===requestedNoteId):undefined
  const inlineNoteId=readerTrail.at(-1)?.id
  const activeNoteId=inlineNoteId??requestedNoteId??primaryNoteId
  const inlineRelation=inlineNoteId?references.find(r=>r.noteId===inlineNoteId):undefined
  const noteIsMissing=inlineNoteId?(inlineRelation?.missing??false):requestedNoteId?!activeReference||activeReference.missing:(selected?.sourceMissing??false)
  // A Markdown link explicitly followed by the user may refer to another local
  // note, but only actual building-owned/reference entries carry this plot context.
  const notePlotContext=inlineNoteId&&!inlineRelation&&inlineNoteId!==primaryNoteId?undefined:selected?.id
  const note=library&&library.resolvedId===activeNoteId?library.note:undefined
  const readerReferences=useMemo(()=>{
    if(!note)return []
    const map=new Map<string,ReaderReference>(noteReferences(note.body,navigation?.workspaceId).map(item=>[item.noteId,{...item,title:item.title+' · '+(allReferenceMeta.get(item.noteId)?.detail??'来源与主归属待打开原文确认')}]))
    for(const ref of references)if(ref.noteId!==note.id&&!map.has(ref.noteId))map.set(ref.noteId,{noteId:ref.noteId,title:ref.name+' · '+(referenceMeta.get(ref.noteId)?.detail??'来源未注明'),missing:ref.missing})
    map.delete(note.id);return [...map.values()]
  },[note,navigation?.workspaceId,references,allReferenceMeta,referenceMeta])
  const route=navigation?.routes.find(r=>r.id===learningRouteId)
  const freePlot=navByPlot.get(freeDestination)
  const freePlanet=navigation?.planets.find(p=>'planet:'+p.id===freeDestination)
  const regions=useMemo(()=>[...new Set(actualPlots.map(p=>p.regionId))],[actualPlots])
  const cities=useMemo(()=>[...new Set(actualPlots.filter(p=>!regionFilter||p.regionId===regionFilter).map(p=>p.cityId))],[actualPlots,regionFilter])
  const districtIds=useMemo(()=>[...new Set(actualPlots.filter(p=>(!regionFilter||p.regionId===regionFilter)&&(!cityFilter||p.cityId===cityFilter)).map(p=>p.districtId))],[actualPlots,regionFilter,cityFilter])
  const [districtFilter,setDistrictFilter]=useState(restored?.districtFilter??'')
  const filtered=useMemo(()=>actualPlots.filter(p=>(!regionFilter||p.regionId===regionFilter)&&(!cityFilter||p.cityId===cityFilter)&&(!districtFilter||p.districtId===districtFilter)&&(!query||p.name.toLowerCase().includes(query.trim().toLowerCase()))),[actualPlots,regionFilter,cityFilter,districtFilter,query])
  const visiblePage=Math.min(page,Math.max(0,Math.ceil(filtered.length/24)-1))
  const suggested=actualPlots.find(p=>p.id===initialPlotId||p.knowledgeId===initialPlotId)

  useEffect(()=>{
    runtime.current?.setLandscape(actualPlots)
    if(plotRevision!==undefined&&selectedRef.current&&!actualPlots.some(p=>p.id===selectedRef.current)){
      selectedRef.current='';setSelectedId('');sourceRef.current='';setSelectionSource('')
    }
  },[actualPlots,plotRevision])
  useEffect(()=>{runtime.current?.highlight(selectedRef.current)},[links])
  useEffect(()=>{if(sceneryOpen&&status==='webgl2')setWaterfront(runtime.current?.waterfrontBounds())},[sceneryOpen,status,plotRevision,planet.id,actualPlots])
  useEffect(()=>{
    const controller=new AbortController()
    setLibrary(undefined);setNoteFailed(false)
    if(!workspacePath||!activeNoteId||!selected||noteIsMissing){if(selected)setNoteFailed(true);return}
    readLibraryNote(workspacePath,activeNoteId,controller.signal,notePlotContext)
      .then(data=>{if(controller.signal.aborted)return;if(data.resolvedId!==activeNoteId||typeof data.note.body!=='string')throw Error();setLibrary(data)})
      .catch(()=>{if(!controller.signal.aborted)setNoteFailed(true)})
    return ()=>controller.abort()
  },[workspacePath,activeNoteId,notePlotContext,noteIsMissing,plotRevision,noteRetry])
  useEffect(()=>{if(reading)readerHeading.current?.focus({preventScroll:true})},[reading])
  useEffect(()=>{if(activeView!=='reader'||!note&&!noteFailed)return;const frame=readerRestore.current;readerRestore.current=undefined;if(!frame)return;requestAnimationFrame(()=>{
    if(readerArea.current)readerArea.current.scrollTop=frame.scroll
    if(frame.focusedId)Array.from(readerArea.current?.querySelectorAll<HTMLElement>('[data-reader-reference],[data-reader-reference-card]')??[]).find(el=>(el.dataset.readerReference??el.dataset.readerReferenceCard)===frame.focusedId)?.focus({preventScroll:true})
  })},[activeView,note,noteFailed])

  useEffect(()=>{
    if(navigation&&selectedHistoryRef.current&&!localHistories.some(h=>h.id===selectedHistoryRef.current)){selectedHistoryRef.current='';setSelectedHistoryId('');runtime.current?.highlightHistory()}
    runtime.current?.highlight(selectedRef.current)
  },[navigation])
  useEffect(()=>{runtime.current?.syncNavigation()},[learningRouteId,jumpTargetId,candidateEdges])
  useEffect(()=>{runtime.current?.setLayers(layers)},[layers])
  useEffect(()=>{
    if((!initialNavigationKind&&!initialHistoryId)||arrivedRef.current||status!=='webgl2'||!runtime.current)return
    if(initialHistoryId){
      if(!localHistories.some(h=>h.id===initialHistoryId)||!runtime.current.focusHistory(initialHistoryId))return
      arrivedRef.current=true;setOverviewNotice(undefined)
      selectedRef.current='';sourceRef.current='';setSelectedId('');setSelectionSource('')
      selectedHistoryRef.current=initialHistoryId;setSelectedHistoryId(initialHistoryId);runtime.current.highlight('');runtime.current.highlightHistory(initialHistoryId)
      return
    }
    const target=actualPlots.find(p=>p.id===initialPlotId||p.knowledgeId===initialPlotId)
    if(!target||!runtime.current.focusPlot(target.id,true))return
    arrivedRef.current=true
    setOverviewNotice(undefined)
    selectedRef.current=target.id;sourceRef.current='locate';setSelectedId(target.id);setSelectionSource('locate')
    runtime.current.highlight(target.id)
  },[status,actualPlots,initialNavigationKind,initialPlotId,initialHistoryId,navigation])

  useEffect(()=>{
    if(!restored||scrollRestoredRef.current||plotRevision===undefined||!navigation||(!readingRef.current&&status!=='webgl2'))return
    const first=requestAnimationFrame(()=>{
      const second=requestAnimationFrame(()=>{
        if(scrollRestoredRef.current)return
        scrollRestoredRef.current=true
        const root=rootElement.current
        const route=restored.originRoute
        if(route&&root){
          const button=[...root.querySelectorAll<HTMLButtonElement>('button[data-route-kind]')].find(b=>
            b.dataset.routeKind===route.kind&&b.dataset.routeId===route.id&&b.dataset.targetPlotId===route.plotId&&b.dataset.routeNumber===route.number)
          button?.focus({preventScroll:true})
        }
        if(root&&Number.isFinite(restored.plotListScroll)){
          const list=root.querySelector<HTMLElement>('.v2rf-live .v2rf-plot-list')
          if(list)list.scrollTop=restored.plotListScroll!
        }
        if(root&&Number.isFinite(restored.sidebarScroll)){const side=root.querySelector<HTMLElement>('.v2rf-sidebar');if(side)side.scrollTop=restored.sidebarScroll!}
        if(Number.isFinite(restored.scrollY))window.scrollTo({top:restored.scrollY!,behavior:'instant'})
      })
      restoreScrollRequest.current=second
    })
    return ()=>{cancelAnimationFrame(first);if(restoreScrollRequest.current)cancelAnimationFrame(restoreScrollRequest.current)}
  },[plotRevision,navigation,status])
  function frameSnapshot():FlightNavigationFrame|undefined{
    const pose=runtime.current?.snapshot()
    if(!pose)return
    const focused=document.activeElement instanceof HTMLButtonElement?document.activeElement:undefined
    const originRoute=focused?.dataset.routeKind?{kind:focused.dataset.routeKind,id:focused.dataset.routeId,
      plotId:focused.dataset.targetPlotId,number:focused.dataset.routeNumber}:undefined
    return {planetId:planet.id,pose:copyFlight(pose),selectedPlotId:selectedRef.current,selectionSource:sourceRef.current,
      localHistory:history.map(v=>({...v,pose:copyFlight(v.pose)})),
      regionFilter,cityFilter,districtFilter,query,page,overviewNotice,paused:pausedRef.current,layers:{...layers},
      focusRouteIds:route?.steps.flatMap(s=>learningStepAvailable(s)&&s.knowledgeId?[s.knowledgeId]:[]),
      activeView:viewRef.current,requestedNoteId,readerTrail:readerTrail.map(v=>({...v})),readerScroll:readerArea.current?.scrollTop,learningRouteId,freeDestination,jumpTargetId,freeQuery,
      historicalReceiptId:selectedHistoryRef.current||undefined,scrollY:window.scrollY,sidebarScroll:rootElement.current?.querySelector<HTMLElement>('.v2rf-sidebar')?.scrollTop,plotListScroll:rootElement.current?.querySelector<HTMLElement>('.v2rf-live .v2rf-plot-list')?.scrollTop,originRoute}
  }
  function navigate(request:FlightNavigationRequest){
    if(request.kind==='history'){
      const frame=frameSnapshot()
      if(!frame)return
      if(request.targetPlanetId===planet.id){
        // No invented interplanetary arc for two addresses on one real sphere.
        // A fresh snapshot still checks the actual receipt and existing plot.
        if(!workspacePath||!request.historyId)return
        const rt=runtime.current
        setHistoryLocateError('')
        void readNavigation(workspacePath).then(latest=>{
          if(!rt||runtime.current!==rt)return
          const allowed=authorizeTransition(latest,frame,request)
          if(!allowed)throw Error('stale history')
          if(request.historyTarget==='origin'){void locateHistoricalOrigin(request.historyId!);return}
          const latestPlot=latest.plots.find(p=>p.id===allowed.targetPlotId)
          const currentPlot=actualPlots.find(p=>p.id===allowed.targetPlotId)
          if(!latestPlot||!currentPlot||currentPlot.x!==latestPlot.x||currentPlot.z!==latestPlot.z)throw Error('stale plot')
          if(readingRef.current)closeReading();selectPlot(currentPlot.id,'locate')
        }).catch(()=>{if(runtime.current===rt)setHistoryLocateError('实际地址已变更，请刷新后重试。')})
      }else onNavigate?.(request,frame)
      return
    }
    if(request.targetPlanetId===planet.id){
      if(request.targetPlotId){if(readingRef.current)closeReading();selectPlot(request.targetPlotId,'locate')}
      return
    }
    const frame=frameSnapshot()
    if(frame)onNavigate?.(request,frame)
  }
  function selectLayer(key:keyof LayerState,visible:boolean){setLayers(prior=>({...prior,[key]:visible}))}
  function openView(view:Exclude<FlightView,'surface'>){
    readingRef.current=true;viewRef.current=view;runtime.current?.suspend(true);setActiveView(view)
  }
  function openReference(id:string){
    if(!references.some(r=>r.noteId===id&&!r.missing))return
    setReaderTrail([]);readerRestore.current=undefined;setRequestedNoteId(id);openView('reader')
  }
  function selectPlot(id:string,source:'ray'|'locate'){
    const rt=runtime.current
    if(!rt)return
    const visit:FlightVisit={pose:rt.snapshot(),selectedId:selectedRef.current,source:sourceRef.current,overviewNotice,historicalReceiptId:selectedHistoryRef.current||undefined}
    if(!rt.focusPlot(id,source==='locate'))return
    setHistory(h=>[...h,visit]);setOverviewNotice(undefined);setSceneryStatus(undefined)
    selectedHistoryRef.current='';setSelectedHistoryId('');rt.highlightHistory();selectedRef.current=id;sourceRef.current=source;setSelectedId(id);setSelectionSource(source);setRequestedNoteId(undefined);setReaderTrail([])
    rt.highlight(id)
  }
  function locateGroup(kind:FocusGroupKind,id:string){
    const rt=runtime.current
    if(!rt||(!id&&kind!=='public'))return
    const visit:FlightVisit={pose:rt.snapshot(),selectedId:selectedRef.current,source:sourceRef.current,overviewNotice,historicalReceiptId:selectedHistoryRef.current||undefined}
    setOverviewNotice(undefined)
    if(!rt.focusGroup(kind,id))return
    setHistory(h=>[...h,visit]);setSceneryStatus(undefined)
    selectedHistoryRef.current='';setSelectedHistoryId('');rt.highlightHistory();selectedRef.current='';sourceRef.current='';setSelectedId('');setSelectionSource('');setRequestedNoteId(undefined);setReaderTrail([])
    rt.highlight('')
  }
  function locateScenery(){
    const rt=runtime.current
    if(!rt||!sceneChoice)return
    const visit:FlightVisit={pose:rt.snapshot(),selectedId:selectedRef.current,source:sourceRef.current,overviewNotice,historicalReceiptId:selectedHistoryRef.current||undefined}
    if(!rt.focusScenery(sceneChoice)){setSceneryStatus('blocked');return}
    setSceneryStatus('located');setHistory(h=>[...h,visit]);setOverviewNotice(undefined)
    selectedHistoryRef.current='';setSelectedHistoryId('');rt.highlightHistory();selectedRef.current='';sourceRef.current='';setSelectedId('');setSelectionSource('');setRequestedNoteId(undefined);setReaderTrail([])
    rt.highlight('')
  }
  async function locateHistoricalOrigin(id:string){
    const rt=runtime.current,old=localHistories.find(h=>h.id===id)
    if(!rt||!workspacePath||!navigation||!resolveHistoricalDestination(navigation,id,'origin')||!old)return
    setHistoryLocateError('')
    try{
      const latest=await readNavigation(workspacePath)
      if(runtime.current!==rt)return
      const found=latest.migrationPorts?.find(h=>h.id===id)
      if(!resolveHistoricalDestination(latest,id,'origin')||!found||found.from.x!==old.from.x||found.from.z!==old.from.z)throw Error('stale origin')
    }catch{if(runtime.current===rt)setHistoryLocateError('历史原址已不可用，请刷新后重试。');return}
    const visit:FlightVisit={pose:rt.snapshot(),selectedId:selectedRef.current,source:sourceRef.current,overviewNotice,historicalReceiptId:selectedHistoryRef.current||undefined}
    if(!rt.focusHistory(id))return
    setHistory(h=>[...h,visit]);setOverviewNotice(undefined);setSceneryStatus(undefined)
    selectedRef.current='';sourceRef.current='';setSelectedId('');setSelectionSource('');setRequestedNoteId(undefined);setReaderTrail([])
    selectedHistoryRef.current=id;setSelectedHistoryId(id);rt.highlight('');rt.highlightHistory(id)
  }
  function backPosition(){
    const last=history.at(-1)
    if(!last||!runtime.current)return
    const id=actualPlots.some(p=>p.id===last.selectedId)?last.selectedId:''
    runtime.current.restore(last.pose);setOverviewNotice(last.overviewNotice);setSceneryStatus(undefined)
    selectedRef.current=id;sourceRef.current=id?last.source:'';setSelectedId(id);setSelectionSource(sourceRef.current);setRequestedNoteId(undefined);setReaderTrail([])
    selectedHistoryRef.current=localHistories.some(h=>h.id===last.historicalReceiptId)?last.historicalReceiptId!:'';setSelectedHistoryId(selectedHistoryRef.current);runtime.current.highlightHistory(selectedHistoryRef.current||undefined);runtime.current.highlight(id);setHistory(history.slice(0,-1))
  }
  function closeDetail(){
    selectedRef.current='';sourceRef.current='';setSelectedId('');setSelectionSource('');setRequestedNoteId(undefined);setReaderTrail([]);runtime.current?.highlight('')
  }
  function startReading(){
    if(!note||note.id!==primaryNoteId)return
    setReaderTrail([]);readerRestore.current=undefined;setRequestedNoteId(undefined);openView('reader')
  }
  function followReader(id:string){if(!note||id===note.id||!readerReferences.some(ref=>ref.noteId===id&&!ref.missing))return;setReaderTrail(previous=>[...previous,{id,scroll:readerArea.current?.scrollTop??0}]);readerRestore.current={scroll:0}}
  function backReader(){const last=readerTrail.at(-1);if(!last)return;readerRestore.current={scroll:last.scroll,focusedId:last.id};setReaderTrail(previous=>previous.slice(0,-1))}
  function closeReading(){
    viewRef.current='surface';setActiveView('surface');setRequestedNoteId(undefined);setReaderTrail([]);readerRestore.current=undefined
    requestAnimationFrame(()=>{readingRef.current=false;runtime.current?.suspend(false);readButton.current?.focus({preventScroll:true})})
  }

  function press(source:string,motion:Motion){
    if(pausedRef.current||readingRef.current)return
    active.current.set(source,motion)
    runtime.current?.wake()
  }
  function release(source:string){
    active.current.delete(source)
    runtime.current?.wake()
  }
  function toggle(){
    const next=!pausedRef.current
    pausedRef.current=next
    if(next)runtime.current?.release()
    setPaused(next)
    runtime.current?.pause(next)
  }
  function keyDown(e:KeyboardEvent<HTMLElement>){
    if(e.key==='Escape'){
      e.preventDefault();e.stopPropagation();if(readingRef.current){if(viewRef.current==='reader'&&readerTrail.length)backReader();else closeReading()}else if(selectedRef.current)closeDetail();else if(history.length)backPosition();else if(hasNavigationBack)onBackNavigation?.();else onReturn();return
    }
    if(e.target instanceof HTMLElement&&e.target.closest('.v2rf-sidebar')&&!e.target.closest('[data-flight-control]'))return
    if(readingRef.current||e.altKey||e.metaKey||e.ctrlKey||e.target instanceof HTMLInputElement||e.target instanceof HTMLTextAreaElement||e.target instanceof HTMLSelectElement)return
    const motion=flightKey(e.key)
    if(motion){e.preventDefault();e.stopPropagation();press('key:'+e.key.toLowerCase(),motion)}
  }
  function keyUp(e:KeyboardEvent<HTMLElement>){
    const motion=flightKey(e.key)
    if(motion){e.preventDefault();e.stopPropagation();release('key:'+e.key.toLowerCase())}
  }

  useEffect(()=>{
    const element=canvas.current!,wrapper=host.current!
    if(!element||!wrapper)return
    if(!protectionReady){setStatus('unavailable');setReadout(undefined);setProtectionAppearance(undefined);return}
    const resume=geometryResume.current?.scope===geometryScope?geometryResume.current.pose:undefined
    let renderer:T.WebGLRenderer
    try{renderer=new T.WebGLRenderer({canvas:element,alpha:false,antialias:true,powerPreference:'low-power'})}
    catch{setStatus('unavailable');return}
    if(typeof WebGL2RenderingContext==='undefined'||!(renderer.getContext() instanceof WebGL2RenderingContext)){
      renderer.dispose();renderer.forceContextLoss();setStatus('unavailable');return
    }
    setStatus('starting');setReadout(undefined)
    if(!resume){setPaused(restored?.paused??false);pausedRef.current=restored?.paused??false}
    active.current.clear()
    let terrain:ReturnType<typeof makeFlightTerrain>
    try{terrain=makeFlightTerrain(planet.id,recipe,protectionFootprints);setProtectionAppearance(terrain.hydrologyProtectionStatus)}
    catch{renderer.dispose();renderer.forceContextLoss();setStatus('unavailable');return}
    const heightAt=(normal:readonly [number,number,number])=>terrain.collisionHeight(normal)
    const band=terrain.root.userData.cloudAltitudeBandMeters
    const cloudAltitudeBand:[number,number]=Array.isArray(band)&&band.length===2&&band.every(Number.isFinite)&&band[0]<=band[1]
      ?[band[0],band[1]]:[430,1000]
    const scene=new T.Scene()
    const night=new T.Color('#071021'),day=new T.Color('#667f9b'),background=new T.Color(),mist=new T.Color('#d9e5f0')
    const sky=terrain.root.userData.skyColor
    if(recipe&&typeof sky==='number'&&Number.isFinite(sky)){const air=new T.Color(sky);day.lerp(air,.48);mist.lerp(air,.26)}
    const cloudFog=new T.FogExp2(mist,0)
    // Keep the same fog-enabled shader path both inside and outside banks.
    scene.fog=cloudFog
    const camera=new T.PerspectiveCamera(58,1,1,220000)
    const stars=backgroundStars()
    const sun=new T.DirectionalLight(0xffecd4,2.7)
    sun.position.set(90000,110000,60000)
    scene.add(terrain.root,new T.HemisphereLight(0xdcecff,0x53637b,1.75),sun,stars)
    let state:FlightState=resume?copyFlight(resume):restored?copyFlight(restored.pose):createFlightState(planet.id,{normal:initialDirection.current})
    // Keep the actual camera on a scoped protection refresh. A newly raised
    // historical foundation may only lift the camera to safe ground clearance;
    // it may not move the stored parcel, change travel, or create a new visit.
    const requiredGround=heightAt(state.normal)+MIN_GROUND_CLEARANCE
    if(state.altitude<requiredGround)state={...state,altitude:requiredGround}
    let disposed=false,contextLost=false,dirty=true,rendered=false,frame=0,lastTime=0,lastTrace=-Infinity,drawnFrames=0
    let terrainDraws=0,cloudDraws=0,biomeDraws=0,landscapeDraws=0,townDraws=0,relationshipDraws=0,waterTerrainDraws=0,submergedBedDraws=0,waterfrontDraws=0
    const drawnAssets=new Set<string>(),drawnPlots=new Set<string>(),drawnRelations=new Set<string>(),drawnHistoryIds=new Set<string>()
    const drawnBiomes=new Set<string>(),drawnTownComponents=new Set<string>()
    const drawnSettlements=new Map<string,Trace['drawnSettlements'][number]>()
    const drawnWaterfronts=new Map<string,WaterfrontTrace>(),drawnWaterfrontComponents=new Set<string>()
    const assetIds=(terrain.root.userData.assetIds ?? []) as string[]
    const biomeRoot=terrain.root.getObjectByName('peripheral-biome-belt')
    terrain.root.traverse(n=>{
      if(!(n instanceof T.Mesh))return
      if(n.name==='continuous-radial-terrain'){
        const hasHydrologyGeometry=['landWeight','waterDepth','hydroDepth'].every(a=>!!n.geometry.getAttribute(a))
        n.onAfterRender=()=>{terrainDraws++;if(hasHydrologyGeometry)waterTerrainDraws++;if(assetIds[0])drawnAssets.add(assetIds[0])}
      }else if(n.name==='freshwater-submerged-bed'){
        n.onAfterRender=()=>{submergedBedDraws++}
      }else if(n.name==='curved-cloud-banks'){
        n.onAfterRender=()=>{cloudDraws++;if(assetIds[1])drawnAssets.add(assetIds[1])}
      }else if(biomeRoot&&n.parent===biomeRoot){
        n.onAfterRender=()=>{biomeDraws++;drawnBiomes.add(n.name)}
      }
    })
    let landscape:ReturnType<typeof makeKnowledgeLandscape>|undefined
    let targetIndex=new Map<string,LandscapeTarget>(),highlightedIds:string[]=[]
    const routeOverlay=new T.Group();routeOverlay.name='confirmed-local-relationship-overlay';scene.add(routeOverlay)
    const reviewOverlay=new T.Group();reviewOverlay.name='authenticated-review-revival';scene.add(reviewOverlay)
    const currentEndpoint='__current_flight_position__'
    function resolveNavigation(id:string):NavigationEndpoint|undefined{
      const local=landscape?.coordinates(id)
      if(local)return {position:anchor(local,2),normal:local.normal,planetId:planet.id}
      const origin=landscape?.coordinates(selectedRef.current)
      const pose=flightPose(state)
      if(id===currentEndpoint)return origin
        ?{position:anchor(origin,2),normal:origin.normal,planetId:planet.id}
        :{position:pose.position,normal:state.normal,planetId:planet.id}
      const data=navigationRef.current
      const target=data?.plots.find(p=>p.id===id||p.knowledgeId===id)
      const targetPlanet=data?.planets.find(p=>p.id===id||'planet:'+p.id===id)
      if(!target&&!targetPlanet)return
      if(target?.planetId===planet.id)return undefined
      if(targetPlanet?.id===planet.id&&!target)return {position:pose.position,normal:state.normal,planetId:planet.id}
      // Off-world target is a temporary gateway near this real location, not
      // a fabricated destination building on the origin planet.
      const base=new T.Vector3(...(origin?.normal??state.normal)).normalize()
      const ref=Math.abs(base.y)<.85?new T.Vector3(0,1,0):new T.Vector3(1,0,0)
      const east=new T.Vector3().crossVectors(ref,base).normalize(),north=new T.Vector3().crossVectors(base,east).normalize()
      const angle=stableValue(id)*2*Math.PI
      const side=east.multiplyScalar(Math.cos(angle)).addScaledVector(north,Math.sin(angle))
      const gap=origin?40:115
      const normal=base.multiplyScalar(Math.cos(gap/PLANET_RADIUS)).addScaledVector(side,Math.sin(gap/PLANET_RADIUS)).normalize()
      const elevation=origin?heightAt(normal.toArray())+12:Math.max(heightAt(normal.toArray())+12,state.altitude)
      return {position:normal.clone().multiplyScalar(PLANET_RADIUS+elevation).toArray(),normal:normal.toArray(),
        planetId:planet.id,portal:true,label:target?.name??targetPlanet?.name}
    }
    const navigationLayers=makeNavigationLayers({resolve:resolveNavigation});scene.add(navigationLayers.root)
    let historySource:readonly MigrationHistory[]=EMPTY_HISTORIES
    let historicalMarkers:ReturnType<typeof makeHistoricalMarkers>|undefined
    function syncHistoricalMarkers(){
      const next=navigationRef.current?.migrationPorts??EMPTY_HISTORIES
      if(next===historySource&&historicalMarkers)return
      historySource=next;historicalMarkers?.dispose();historicalMarkers=makeHistoricalMarkers(planet.id,next,terrain.meshGroundHeight)
      scene.add(historicalMarkers.root);historicalMarkers.highlight(selectedHistoryRef.current||undefined)
    }
    function traceHistoryMarkers(){
      if(!historicalMarkers)return
      historicalMarkers.update(camera.position)
      for(const beacon of historicalMarkers.root.children){
        const ids=beacon.userData.historyIds as string[]|undefined
        if(!ids?.length)continue
        beacon.traverse(n=>{
          if(n instanceof T.Mesh&&!n.userData.historyTraceAttached){
            n.userData.historyTraceAttached=true
            n.onAfterRender=()=>{for(const id of ids)drawnHistoryIds.add(id)}
          }
        })
      }
    }
    function syncNavigation(){
      syncHistoricalMarkers()
      const data=navigationRef.current
      const selected=plotsRef.current.find(p=>p.id===selectedRef.current)
      const incident=data&&selected?data.links.filter(e=>isFormal(e)&&(e.node===selected.knowledgeId||e.target===selected.knowledgeId)).slice(0,96):[]
      navigationLayers.setRelations(incident)
      navigationLayers.setPending(data&&selected?(data.pendingLinks??[]).filter(e=>e.node===selected.knowledgeId||e.target===selected.knowledgeId).slice(0,96):[])
      navigationLayers.setCandidates(selected?candidateRef.current.filter(e=>e.node===selected.knowledgeId||e.target===selected.knowledgeId).slice(0,96):[])
      navigationLayers.setJump(jumpRef.current?{from:selected?.knowledgeId??currentEndpoint,to:jumpRef.current}:null)
      const plan=data?.routes.find(r=>r.id===learningRef.current)
      navigationLayers.setLearning(learningGeometryRows(plan?.steps??[]))
      navigationLayers.setVisible(layerRef.current)
      dirty=true;wake()
    }
    function setLayerVisibility(visibility:LayerState){navigationLayers.setVisible(visibility);dirty=true;wake()}

    const traceMeshes=new WeakSet<T.Object3D>()
    let lastLandscapeInspection:T.Vector3|undefined
    const terrainMesh=terrain.root.getObjectByName('continuous-radial-terrain')
    const raycaster=new T.Raycaster()
    function traceLandscape(){
      if(!landscape)return
      landscape.root.traverse(mesh=>{
        if(!(mesh instanceof T.Mesh)||traceMeshes.has(mesh))return
        traceMeshes.add(mesh)
        let parent:T.Object3D|null=mesh
        let plotId:string|undefined,a7Public=false,settlement:Trace['drawnSettlements'][number]|undefined,waterfrontDraw:WaterfrontTrace|undefined
        while(parent&&parent!==landscape!.root){
          if(parent.userData.plotId)plotId=parent.userData.plotId
          if(parent.name==='original-public-environment')a7Public=true
          if(parent.name.startsWith('public-settlement:')&&parent.userData.decorativeOnly){
            const {lod,chartAnchor}=parent.userData
            if(Number.isInteger(lod)&&Array.isArray(chartAnchor)&&chartAnchor.length===2&&chartAnchor.every(Number.isFinite))
              settlement={id:parent.name,lod,chartAnchor:[chartAnchor[0],chartAnchor[1]]}
          }
          if(parent.name.startsWith('public-waterfront:')&&parent.userData.decorativeOnly){
            const {lod,bridge}=parent.userData
            if(Number.isInteger(lod)&&bridge&&typeof bridge.waterId==='string'&&chartPoint(bridge.west)&&chartPoint(bridge.east)&&Array.isArray(bridge.route)&&bridge.route.length>1&&bridge.route.every(chartPoint)&&[bridge.deck,bridge.span,bridge.surface,bridge.waterPoints].every(Number.isFinite)){
              waterfrontDraw={id:parent.name,lod,waterId:bridge.waterId,west:[bridge.west[0],bridge.west[1]],east:[bridge.east[0],bridge.east[1]],midpoint:[(bridge.west[0]+bridge.east[0])/2,(bridge.west[1]+bridge.east[1])/2],deck:bridge.deck,span:bridge.span,surface:bridge.surface,waterPoints:bridge.waterPoints,routePointCount:bridge.route.length,routeStart:[bridge.route[0][0],bridge.route[0][1]],routeEnd:[bridge.route.at(-1)[0],bridge.route.at(-1)[1]]}
            }
          }
          parent=parent.parent
        }
        mesh.onAfterRender=()=>{
          landscapeDraws++
          if(plotId){drawnPlots.add(plotId);if(mesh.name!=='plot-boundary')drawnAssets.add('G0-art-revision-1-2')}
          if(a7Public)drawnAssets.add('A7-tidal-walk-far-public')
          if(settlement){townDraws++;drawnTownComponents.add(mesh.name);drawnSettlements.set(settlement.id,settlement)}
          if(waterfrontDraw){waterfrontDraws++;drawnWaterfrontComponents.add(mesh.name);drawnWaterfronts.set(waterfrontDraw.id,waterfrontDraw)}
        }
      })
    }
    function clearOverlay(){
      for(const object of [...routeOverlay.children]){
        routeOverlay.remove(object)
        if(object instanceof T.Mesh||object instanceof T.Line){
          object.geometry.dispose()
          const mats=Array.isArray(object.material)?object.material:[object.material]
          mats.forEach(m=>m.dispose())
        }
      }
    }
    function clearReviewRevival(){
      for(const child of [...reviewOverlay.children]){
        reviewOverlay.remove(child)
        if(child instanceof T.Mesh){child.geometry.dispose();const materials=Array.isArray(child.material)?child.material:[child.material];materials.forEach(material=>material.dispose())}
      }
    }
    function setReviewRevival(event?:ReviewRevivalEvent){
      clearReviewRevival()
      if(event&&!event.relationId&&!guideOverlayRef.current&&!readingRef.current){
        const direct=new Set(event.directKnowledgeIds),near=new Set(event.neighborKnowledgeIds)
        for(const plot of plotsRef.current.filter(p=>direct.has(p.knowledgeId)||near.has(p.knowledgeId)).slice(0,64)){
          const target=landscape?.coordinates(plot.id)
          if(!target)continue
          const isDirect=direct.has(plot.knowledgeId)
          const ring=new T.Mesh(new T.RingGeometry(isDirect?8.6:8.8,9.2,24),new T.MeshBasicMaterial({color:isDirect?0x8edd98:0x94cde4,transparent:true,opacity:isDirect?.92:.4,depthWrite:false,side:T.DoubleSide}))
          ring.position.fromArray(anchor(target,.75));ring.quaternion.setFromUnitVectors(new T.Vector3(0,0,1),new T.Vector3(...target.normal));reviewOverlay.add(ring)
        }
      }
      dirty=true;wake()
    }
    function anchor(target:LandscapeTarget,lift=0):Direction{
      return [target.position[0]+target.normal[0]*lift,target.position[1]+target.normal[1]*lift,target.position[2]+target.normal[2]*lift]
    }
    function highlight(id:string){
      clearOverlay();highlightedIds=[]
      const origin=landscape?.coordinates(id)
      if(origin){
        const ring=new T.Mesh(new T.RingGeometry(6.7,7.2,48),new T.MeshBasicMaterial({color:0xffd482,side:T.DoubleSide,transparent:true,opacity:.9,depthWrite:false}))
        ring.position.fromArray(anchor(origin,.6))
        ring.quaternion.setFromUnitVectors(new T.Vector3(0,0,1),new T.Vector3(...origin.normal))
        routeOverlay.add(ring)
        const neighbors=oneHopPlots(id,plotsRef.current,linksRef.current);highlightedIds=neighbors.map(p=>p.id)
        for(const row of (navigationRef.current?[]:neighbors.slice(0,64))){
          const target=landscape?.coordinates(row.id)
          if(!target)continue
          const p=new T.Vector3(...origin.position),q=new T.Vector3(...target.position)
          const points:T.Vector3[]=[]
          for(let i=0;i<=18;i++){
            const n=p.clone().lerp(q,i/18).normalize()
            const h=heightAt(n.toArray())
            points.push(n.multiplyScalar(PLANET_RADIUS+h+6+8*Math.sin(Math.PI*i/18)))
          }
          const linkIds=linksRef.current.filter(l=>l.kind!=='投影'&&
            !['invalid','pending','待复核','失效','待证'].includes(l.status??'')&&
            !['invalid','pending','待复核','失效','待证'].includes(l.state??'')&&
            ((l.node===origin.knowledgeId&&l.target===target.knowledgeId)||(l.target===origin.knowledgeId&&l.node===target.knowledgeId)))
            .flatMap(l=>l.id?[l.id]:[])
          const route=new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3(points),30,.28,5,false),
            new T.MeshBasicMaterial({color:0x77ebff,transparent:true,opacity:.95}))
          route.onAfterRender=()=>{relationshipDraws++;linkIds.forEach(id=>drawnRelations.add(id))}
          routeOverlay.add(route)
          const end=new T.Mesh(new T.RingGeometry(6.5,6.95,36),new T.MeshBasicMaterial({color:0x77ebff,side:T.DoubleSide,transparent:true,opacity:.85,depthWrite:false}))
          end.position.fromArray(anchor(target,.5));end.quaternion.setFromUnitVectors(new T.Vector3(0,0,1),new T.Vector3(...target.normal));routeOverlay.add(end)
        }
      }
      syncNavigation()
    }
    function setLandscape(rows:readonly LandscapePlot[]){
      landscape?.dispose();landscape=undefined;targetIndex.clear();lastLandscapeInspection=undefined;delete element.dataset.lastPlotPick
      try{
        setLandError(false)
        if(rows.length||(recipe&&revisionRef.current!==undefined)){
          landscape=refreshLandscapeAtPose(rows,state,heightAt,recipe,normal=>!terrain.sampler(normal).water,terrain.meshGroundHeight,normal=>terrain.sampler(normal),protectionFootprints)
          const current=landscape
          targetIndex=new Map(current.targets().map(t=>[t.plotId,t]))
          scene.add(current.root)
          traceLandscape()
          void current.loadPublicAsset().then(()=>{
            if(!disposed&&landscape===current){traceLandscape();dirty=true;wake()}
          })
        }
      }catch{landscape?.dispose();landscape=undefined;setLandError(true)}
      highlight(selectedRef.current)
      setReviewRevival(revivalRef.current)
    }
    function focusHistory(id:string){
      syncHistoricalMarkers()
      const target=historicalMarkers?.coordinates(id)
      if(!target)return false
      releaseAll();state=locateFeature(state,target.position,heightAt,42,36)
      historicalMarkers?.highlight(id)
      dirty=true;lastTime=0;wake();return true
    }
    function focusPlot(id:string,locate:boolean){
      const t=landscape?.coordinates(id)
      if(!t)return false
      const target=anchor(t,t.state==='building'?1.35:.27)
      releaseAll()
      state=locate?locateFeature(state,target,heightAt,42,36):lookAtFeature(state,target)
      dirty=true;lastTime=0;wake()
      return true
    }
    function candidateScenicView(bounds:ViewBounds):FlightState|undefined{
      const {x,z,halfWidth,halfDepth,maxHeight}=bounds
      if(![x,z,halfWidth,halfDepth,maxHeight].every(Number.isFinite)||halfWidth<0||halfDepth<0||maxHeight<0)return
      const rect=element.getBoundingClientRect(),aspect=rect.width>0&&rect.height>0?rect.width/rect.height:camera.aspect
      const center=plotCoordinate(x,z,terrain.meshGroundHeight),lift=maxHeight*.35
      const target:Direction=[center.position[0]+center.normal[0]*lift,center.position[1]+center.normal[1]*lift,center.position[2]+center.normal[2]*lift]
      const corners:Direction[]=[]
      for(const u of [-1,0,1])for(const v of [-1,0,1]){
        const p=plotCoordinate(x+u*halfWidth,z+v*halfDepth,terrain.meshGroundHeight)
        corners.push(p.position,[p.position[0]+p.normal[0]*maxHeight,p.position[1]+p.normal[1]*maxHeight,p.position[2]+p.normal[2]*maxHeight])
      }
      const targetVector=new T.Vector3(...target)
      return locateOverview(state,target,corners,heightAt,aspect,view=>{
        const eye=new T.Vector3(...flightPose(view).position)
        for(let i=0;i<=8;i++)if(terrain.cloudAt(eye.clone().lerp(targetVector,i/8)).inside)return 1
        return 0
      },cloudAltitudeBand[0]-28)
    }
    function focusScenery(id:string){
      if(!recipe)return false
      let framed:FlightState|undefined
      if(id==='waterfront'){
        const bounds=landscape?.waterfrontBounds()
        if(bounds)framed=candidateScenicView(bounds)
      }else{
        // The same actual seed-resolved wet station and sampler as the sphere,
        // not a title-based landmark or synthetic pose.
        const station=terrain.hydrologyStations().find(s=>s.id===id)
        if(!station)return false
        const sample=terrain.sampler(station.direction)
        if(!sample.water||!sample.hydrologyId||sample.hydrologyId!==station.hydrologyId)return false
        // This is a local camera window, not the catchment's formal boundary.
        framed=candidateScenicView({x:station.x,z:station.z,halfWidth:140,halfDepth:120,maxHeight:4})
      }
      if(!framed)return false
      releaseAll();state=framed;dirty=true;lastTime=0;wake();return true
    }
    function focusGroup(kind:FocusGroupKind,id:string){
      // Actual public group bounds, under the conservative physical cloud floor.
      if(recipe&&kind!=='regionId'){
        function frame(bounds:ReturnType<NonNullable<typeof landscape>['settlementBounds']>){
          if(!bounds)return false
          const framed=candidateScenicView(bounds)
          if(!framed)return false
          releaseAll();state=framed;dirty=true;lastTime=0;wake()
          setOverviewNotice({mode:bounds.isPartial?'partial':'full',width:Math.round(bounds.halfWidth*2),depth:Math.round(bounds.halfDepth*2),included:bounds.includedAnchors,total:bounds.anchorCount})
          return true
        }
        const full=landscape?.settlementBounds(kind,id)
        if(frame(full))return true
        const local=kind==='public'?undefined:landscape?.settlementBounds(kind,id,true)
        if(local?.isPartial&&frame(local))return true
        setOverviewNotice({mode:'blocked'});return false
      }
      if(kind==='public')return false
      const group=landscape?.targets().filter(t=>t[kind]===id)
      if(!group?.length)return false
      const center=new T.Vector3()
      group.forEach(t=>center.add(new T.Vector3(...t.normal)))
      if(center.lengthSq()<1e-6)return false
      center.normalize()
      const h=heightAt(center.toArray())
      const target=center.clone().multiplyScalar(PLANET_RADIUS+h+2)
      const extent=group.reduce((max,t)=>Math.max(max,target.distanceTo(new T.Vector3(...t.position))),70)
      releaseAll()
      state=locateFeature(state,target.toArray(),heightAt,Math.min(2200,extent*1.6),Math.min(2200,Math.max(120,extent*1.7)))
      dirty=true;lastTime=0;wake()
      return true
    }
    function pick(x:number,y:number):PlotPick|undefined{
      if(!landscape||readingRef.current)return undefined
      const rect=element.getBoundingClientRect()
      if(!rect.width||!rect.height||x<rect.left||x>rect.right||y<rect.top||y>rect.bottom)return
      raycaster.setFromCamera(new T.Vector2((x-rect.left)/rect.width*2-1,1-(y-rect.top)/rect.height*2),camera)
      const hit=landscape.pick(raycaster)
      if(!hit)return
      const blockers=[terrainMesh,biomeRoot?.visible?biomeRoot:undefined,...landscape.root.children.filter(n=>n.name==='district-streets'||n.name==='original-public-environment')].filter((o):o is T.Object3D=>!!o)
      const blocked=raycaster.intersectObjects(blockers,true)[0]
      if(blocked&&blocked.distance+0.05<hit.distance)return
      element.dataset.lastPlotPick=JSON.stringify(hit)
      return hit
    }
    function screenPoints(){
      const rect=element.getBoundingClientRect()
      const direction=new T.Vector3();camera.getWorldDirection(direction)
      return [...drawnPlots].slice(0,80).flatMap(id=>{
        const t=targetIndex.get(id);if(!t)return []
        const v=new T.Vector3(...anchor(t,t.state==='building'?1.1:.27))
        if(camera.position.distanceTo(v)>2000||v.clone().sub(camera.position).dot(direction)<=0)return []
        v.project(camera)
        return Math.abs(v.x)<=1&&Math.abs(v.y)<=1&&v.z>=-1&&v.z<=1
          ?[{plotId:t.plotId,knowledgeId:t.knowledgeId,state:t.state,x:(v.x+1)*rect.width/2,y:(1-v.y)*rect.height/2}]
          :[]
      })
    }
    const drag:Drag={x:0,y:0}
    const oldPosition=new T.Vector3(),actualForward=new T.Vector3(),actualUp=new T.Vector3()
    const buffer=new T.Vector2()
    function hasInput(){return active.current.size>0||!!drag.x||!!drag.y}
    function wake(){
      if(disposed||contextLost||document.hidden||readingRef.current||guideOverlayRef.current||frame)return
      frame=requestAnimationFrame(tick)
    }
    function releaseAll(){
      active.current.clear();drag.x=0;drag.y=0;pressed.current=null;dirty=true;wake()
    }
    function pause(next:boolean){
      if(next){active.current.clear();drag.x=0;drag.y=0}
      dirty=true;lastTime=0;wake()
    }
    runtime.current={wake:()=>{dirty=true;wake()},pause,release:releaseAll,setReviewRevival,
      snapshot:()=>copyFlight(state),restore:(pose)=>{releaseAll();state=copyFlight(pose);lastTime=0;dirty=true;wake()},
      suspend:(value,redactRoutes)=>{
        if(frame)cancelAnimationFrame(frame);frame=0;releaseAll();lastTime=0
        if(value&&redactRoutes&&rendered&&!disposed&&!contextLost){
          // Freeze a freshly redacted physical frame before a permission-changing
          // overlay is visible. The camera and all actual geometry remain fixed;
          // only the scoped relation and historic-address projections disappear.
          navigationLayers.setRelations([]);navigationLayers.setPending([]);navigationLayers.setCandidates([])
          clearOverlay();if(historicalMarkers)historicalMarkers.root.visible=false
          navigationLayers.clearDrawn();renderer.render(scene,camera)
        }
        if(!value){syncNavigation();if(historicalMarkers)historicalMarkers.root.visible=true;resize()}
      },
      setLandscape,highlight,focusPlot,focusHistory,highlightHistory:id=>{historicalMarkers?.highlight(id);dirty=true;wake()},focusGroup,focusScenery,waterfrontBounds:()=>landscape?.waterfrontBounds(),pick,syncNavigation,setLayers:setLayerVisibility,steer:(x,y)=>{
      if(pausedRef.current||readingRef.current)return
      drag.x=clamp(drag.x+x/210,-.5,.5)
      drag.y=clamp(drag.y-y/210,-.5,.5)
      wake()
    }}
    setLandscape(plotsRef.current)
    function tick(time:number){
      frame=0
      if(disposed||contextLost||document.hidden||readingRef.current||guideOverlayRef.current)return
      const dt=lastTime?clamp((time-lastTime)/1000,0,.05):0
      lastTime=time
      const motion=hasInput()&&!pausedRef.current
      const input=flightInput(new Set(active.current.values()),drag,dt)
      if(motion&&dt>0)state=stepFlight(state,input,dt,heightAt)
      if(dirty||motion||!rendered){
        dirty=false
        const pose=flightPose(state)
        oldPosition.copy(camera.position)
        camera.position.fromArray(pose.position)
        camera.quaternion.fromArray(pose.quaternion)
        camera.up.fromArray(pose.up)
        camera.near=pose.near;camera.far=pose.far;camera.fov=pose.fov;camera.updateProjectionMatrix()
        camera.updateMatrixWorld(true)
        const altitude=camera.position.length()-PLANET_RADIUS
        const terrainHeight=heightAt(state.normal)
        const cloud=terrain.cloudAt(camera.position)
        const visualDensity=cloudVisualDensity(cloud)
        cloudFog.density=.006*visualDensity
        background.copy(night).lerp(day,1-clamp(altitude/27000,0,1)).lerp(cloudFog.color,.65*visualDensity)
        scene.background=background
        stars.visible=altitude>9000
        terrain.update(camera.position)
        traceHistoryMarkers()
        if(landscape){
          landscape.update(camera.position)
          if(!lastLandscapeInspection||lastLandscapeInspection.distanceToSquared(camera.position)>=64*64){
            traceLandscape();lastLandscapeInspection=camera.position.clone()
          }
        }
        terrainDraws=0;cloudDraws=0;biomeDraws=0;landscapeDraws=0;townDraws=0;relationshipDraws=0;waterTerrainDraws=0;submergedBedDraws=0;waterfrontDraws=0
        drawnAssets.clear();drawnPlots.clear();drawnRelations.clear();drawnHistoryIds.clear();drawnBiomes.clear();drawnTownComponents.clear();drawnSettlements.clear();drawnWaterfrontComponents.clear();drawnWaterfronts.clear()
        navigationLayers.clearDrawn();renderer.render(scene,camera);drawnFrames++
        if(!rendered||time-lastTrace>=85||!motion){
          lastTrace=time
          camera.getWorldDirection(actualForward)
          actualUp.set(0,1,0).applyQuaternion(camera.quaternion)
          renderer.getDrawingBufferSize(buffer)
          const meshGroundHeight=terrain.meshGroundHeight(state.normal),water=terrain.sampler(state.normal)
          const nativeNavigation=navigationLayers.drawn()
          const trace:Trace={
            planetId:planet.id,frame:drawnFrames,position:camera.position.toArray(),quaternion:camera.quaternion.toArray(),
            forward:actualForward.toArray(),up:actualUp.toArray(),target:pose.target,cameraFov:camera.fov,
            normal:[...state.normal],heading:[...state.heading],pitch:state.pitch,elapsed:state.elapsed,travelMeters:state.travelMeters,
            altitude,terrainHeight,analyticTerrainHeight:water.groundHeight,
            clearance:altitude-terrainHeight,radius:PLANET_RADIUS,
            cloudAltitudeBand,insideCloudBand:altitude>=cloudAltitudeBand[0]&&altitude<=cloudAltitudeBand[1],
            insideCloud:cloud.inside,cloudDensity:cloud.density,cloudInsideCount:cloud.instances,
            cloudInstanceIds:[...cloud.instanceIds],meshGroundHeight,meshClearance:altitude-meshGroundHeight,
            hydrology:{water:water.water,bed:water.height,groundHeight:water.groundHeight,waterSurface:water.waterSurface,waterDepth:water.waterDepth,hydrologyId:water.hydrologyId,groundClearance:altitude-terrainHeight,bedClearance:altitude-water.height,waterSurfaceClearance:water.water?altitude-water.waterSurface:undefined,surfaceMeshHeight:meshGroundHeight},
            hydrologyProtection:{revision:recipe?hydrologyProtectionRevision:undefined,protectedCount:protectionFootprints.length,status:terrain.hydrologyProtectionStatus.status,blocked:[...terrain.hydrologyProtectionStatus.blocked]},
            worldGenerationId:'sphere-a8-v2r:'+planet.id,terrainFamily,environmentRecipe:recipe,
            speed:rendered&&dt>0?camera.position.distanceTo(oldPosition)/dt:0,
            drawCalls:renderer.info.render.calls,triangles:renderer.info.render.triangles,
            terrainDraws,cloudDraws,waterTerrainDraws,submergedBedDraws,renderedAssetIds:[...drawnAssets],
            biomeDraws,drawnBiomes:[...drawnBiomes],townDraws,drawnTownComponents:[...drawnTownComponents],drawnSettlements:[...drawnSettlements.values()],waterfrontDraws,drawnWaterfrontComponents:[...drawnWaterfrontComponents],drawnWaterfronts:[...drawnWaterfronts.values()],
            selectedPlotId:selectedRef.current,relatedPlotIds:[...highlightedIds],
            renderedPlotIds:[...drawnPlots],landscapeDraws,drawnRelationIds:[...new Set([...drawnRelations,...nativeNavigation.relations])],relationshipDraws:relationshipDraws+nativeNavigation.relations.length,landscapeRevision:revisionRef.current,
            navigationLayers:{...layerRef.current},drawnNavigation:nativeNavigation,drawnHistoryMarkerIds:[...drawnHistoryIds],selectedHistoryId:selectedHistoryRef.current,learningRouteId:learningRef.current,activeView:viewRef.current,
            drawingBuffer:[buffer.x,buffer.y],paused:pausedRef.current,input
          }
          element.dataset.flightPose=JSON.stringify(trace)
          element.dataset.plotScreenPoints=JSON.stringify(screenPoints())
          setReadout(trace)
        }
        if(!rendered){rendered=true;setStatus('webgl2')}
      }
      if(hasInput()&&!pausedRef.current)wake()
      else lastTime=0
    }
    function resize(){
      if(readingRef.current)return
      const bounds=wrapper.getBoundingClientRect()
      const w=Math.max(1,bounds.width),h=Math.max(1,bounds.height)
      const dpr=Math.min(window.devicePixelRatio||1,1.5,Math.sqrt(3500000/(w*h)))
      renderer.setPixelRatio(dpr);renderer.setSize(w,h,false)
      camera.aspect=w/h;camera.updateProjectionMatrix()
      dirty=true;wake()
    }
    const observer=typeof ResizeObserver!=='undefined'?new ResizeObserver(resize):null
    observer?.observe(wrapper);window.addEventListener('resize',resize);window.addEventListener('blur',releaseAll)
    const visibility=()=>{
      if(document.hidden){if(frame)cancelAnimationFrame(frame);frame=0;lastTime=0;releaseAll()}
      else{lastTime=0;dirty=true;wake()}
    }
    const context=(event:Event)=>{
      event.preventDefault();contextLost=true;cancelAnimationFrame(frame);frame=0;active.current.clear()
      drag.x=0;drag.y=0;setStatus('lost')
    }
    element.addEventListener('webglcontextlost',context)
    document.addEventListener('visibilitychange',visibility)
    element.focus({preventScroll:true});resize()
    return ()=>{
      geometryResume.current={scope:geometryScope,pose:copyFlight(state)}
      disposed=true;cancelAnimationFrame(frame);runtime.current=null;active.current.clear();pressed.current=null
      observer?.disconnect();window.removeEventListener('resize',resize);window.removeEventListener('blur',releaseAll)
      document.removeEventListener('visibilitychange',visibility);element.removeEventListener('webglcontextlost',context)
      clearOverlay();clearReviewRevival();highlightedIds=[];navigationLayers.dispose();historicalMarkers?.dispose();landscape?.dispose();terrain.dispose();stars.geometry.dispose();stars.material.dispose();renderer.dispose()
      delete element.dataset.flightPose;delete element.dataset.lastPlotPick;delete element.dataset.plotScreenPoints
      // On removal only; Strict Effects may immediately reuse the same canvas.
      queueMicrotask(()=>{if(!element.isConnected)renderer.forceContextLoss()})
    }
  },[planet.id,recipe,terrainFamily,geometryScope,protectionReady,protectionFootprints,hydrologyProtectionRevision])

  function pointerDown(e:PointerEvent<HTMLCanvasElement>){
    if(e.button!==0||readingRef.current)return
    if(pressed.current)return
    e.preventDefault();e.currentTarget.focus({preventScroll:true})
    try{e.currentTarget.setPointerCapture(e.pointerId)}catch{}
    pressed.current={id:e.pointerId,x:e.clientX,y:e.clientY,distance:0}
  }
  function pointerMove(e:PointerEvent<HTMLCanvasElement>){
    const previous=pressed.current
    if(!previous||previous.id!==e.pointerId)return
    const x=e.clientX-previous.x,y=e.clientY-previous.y
    pressed.current={id:e.pointerId,x:e.clientX,y:e.clientY,distance:previous.distance+Math.hypot(x,y)}
    if(pressed.current.distance>4)runtime.current?.steer(x,y)
  }
  function pointerEnd(e:PointerEvent<HTMLCanvasElement>){
    const prior=pressed.current
    if(prior?.id!==e.pointerId)return
    pressed.current=null
    if(e.type==='pointerup'&&prior.distance<=5){
      const hit=runtime.current?.pick(e.clientX,e.clientY)
      if(hit)selectPlot(hit.plotId,'ray')
    }
  }
  const usable=status==='webgl2'
  const motionDisabled=!usable||paused||reading
  return <section ref={rootElement} className="v2rf" data-v2r-flight-scene data-world-id={planet.id} data-renderer={status} data-flight-active="true" data-reading={reading} data-selected-plot-id={selectedId} data-flight-view={activeView}
    data-flight-environment-family={terrainFamily} data-flight-environment-seed={recipe?.seed} data-flight-environment-version={recipe?.version}
    aria-label="星球自由飞行" onKeyDown={keyDown} onKeyUp={keyUp} onBlur={e=>{
      if(!(e.relatedTarget instanceof Node)||!e.currentTarget.contains(e.relatedTarget))runtime.current?.release()
    }}>
    <div className="v2rf-live">
    <header className="v2rf-bar">
      <div><h2>{planet.name} · 自由飞行</h2><p>同一球面，从轨道飞往地表</p></div>
      <div className="v2rf-row">
        {history.length>0&&<button type="button" onClick={backPosition}>返回上一位置</button>}
        {usable&&<button type="button" onClick={toggle}>{paused?'继续飞行':'暂停飞行'}</button>}
        {hasNavigationBack&&<button type="button" onClick={onBackNavigation}>返回上一星球</button>}
        <button type="button" onClick={onReturn}>返回轨道视角</button>
      </div>
    </header>
    <div ref={host} className="v2rf-viewport" hidden={reading}>
      <canvas ref={canvas} data-flight-canvas tabIndex={0} aria-label="实时球面飞行画面"
        onPointerDown={pointerDown} onPointerMove={pointerMove} onPointerUp={pointerEnd}
        onPointerCancel={pointerEnd} onLostPointerCapture={pointerEnd}/>
      {readout&&<div className="v2rf-hud" aria-hidden="true">
        <div><small>离地</small><strong>{formatMeters(readout.clearance)}</strong></div>
        <div><small>海拔</small><strong>{formatMeters(readout.altitude)}</strong></div>
        <div><small>地速与升降合计</small><strong>{formatMeters(readout.speed)}/s</strong></div>
        <span>{readout.insideCloud?'穿行云团中':readout.altitude>12000?'轨道':readout.altitude>readout.cloudAltitudeBand[1]?'大气上层':readout.insideCloudBand?'云层高度':'地表上空'}</span>
      </div>}
      {paused&&usable&&<div className="v2rf-pause" role="status">飞行已暂停</div>}
    </div>
    <aside className="v2rf-sidebar" data-testid="v2r-flight-side" aria-label="飞行详情与导航" tabIndex={0}>
    <div className="v2rf-flight-tools" hidden={reading}>
    {protectionAppearance?.status==='blocked'&&<p role="status" data-flight-hydrology-protection="blocked">历史地块保护优先，部分水道暂无法安全连通。{protectionAppearance.blocked.length>0&&<> 受限水系：{protectionAppearance.blocked.join('、')}</>}</p>}
    {status==='starting'&&<p role="status">正在加载当前星球的球面与大气…</p>}
    {(status==='unavailable'||status==='lost')&&<p role="alert">当前设备无法显示实时飞行。可返回轨道或工作台继续学习。</p>}
    <p className="v2rf-help">点击飞行画面后使用键盘：W/S 前后 · A/D 左右平移 · Q/E 下降/上升 · 方向键转向/改变俯仰。拖动画面转向；触屏可长按相应按钮。Esc 返回轨道。</p>
    <div className="v2rf-controls">
      <fieldset><legend>移动</legend>
        <div className="v2rf-row">{(['forward','back','left','right','down','up'] as Motion[]).map(m=>
          <Hold key={m} motion={m} disabled={motionDisabled} press={press} release={release}/>)}</div>
      </fieldset>
      <fieldset><legend>调整方向</legend>
        <div className="v2rf-row">{(['yawLeft','yawRight','pitchUp','pitchDown'] as Motion[]).map(m=>
          <Hold key={m} motion={m} disabled={motionDisabled} press={press} release={release}/>)}</div>
      </fieldset>
    </div>
    {workspacePath&&sceneryStations.length>0&&<details data-v2r-hydrology onToggle={e=>setSceneryOpen(e.currentTarget.open)}>
      <summary>自然景观</summary>
      <div className="v2rf-row">
        <label>景观<select aria-label="自然景观位置" value={sceneChoice} onChange={e=>{setSceneryChoice(e.target.value);setSceneryStatus(undefined)}}>
          {sceneryStations.map((s,i)=><option key={s.id} value={s.id} data-hydrology-station={s.id} data-station-index={i} data-chart-x={s.x} data-chart-z={s.z} data-hydrology-id={s.hydrologyId} data-water-surface={s.waterSurface} data-water-depth={s.waterDepth}>{sceneLabel(s.labelKey,terrainFamily)}</option>)}
          {waterfront&&<option value="waterfront" data-hydrology-station="waterfront" data-chart-x={waterfront.x} data-chart-z={waterfront.z} data-hydrology-id={waterfront.waterId} data-bridge-span={waterfront.span} data-bridge-west={JSON.stringify(waterfront.west)} data-bridge-east={JSON.stringify(waterfront.east)}>河岸与桥梁</option>}
        </select></label>
        <button type="button" data-flight-scenery-locate="true" disabled={!usable||!sceneChoice} onClick={locateScenery}>定位景观</button>
      </div>
      {sceneryStatus&&<small role="status">{sceneryStatus==='located'?'已定位实际自然景观，可继续自由飞行。':'暂无可阅读的云下景观，已保留原位置。'}</small>}
    </details>}
    {workspacePath&&revival.event&&!guideOverlayActive&&!reading&&<ReviewRevivalFeedback event={revival.event} onDismiss={revival.dismiss}/> }
    {workspacePath&&<section className="v2rf-settlement" data-v2r-settlement-index aria-label="真实知识聚落">
      <h3>知识聚落索引</h3>
      <p>{actualPlots.length} 个已放置知识地块，{regions.length} 个地区，{new Set(actualPlots.map(p=>p.cityId)).size} 个城市。仅显示当前星球的真实记录。</p>
      {recipe&&plotRevision!==undefined&&!actualPlots.length&&<p><button type="button" data-flight-public-overview="true" disabled={!usable||landError}
        onClick={()=>locateGroup('public','')}>查看公共城镇</button> <small>公共环境，不计入知识或成长。</small></p>}
      {overviewNotice&&<p role="status" data-flight-overview-status={overviewNotice.mode}>{overviewNotice.mode==='blocked'?'未找到云下可阅读的城镇取景，已保留原位置。可选择实际街区或手动飞行。':<>最近定位：{overviewNotice.mode==='partial'?`范围较大，显示 ${overviewNotice.included}/${overviewNotice.total} 个实际公共聚落片区的局部`:'实际城镇全览'} · 约 {overviewNotice.width} × {overviewNotice.depth} m</>}</p>}
      {landError&&<p role="alert">部分布局未能加载，无法进行实际定位。</p>}
      {suggested&&!selected&&<p>待定位：{suggested.name} <button type="button" disabled={!usable||landError}
        onClick={()=>selectPlot(suggested.id,'locate')}>定位目标</button></p>}
      <div className="v2rf-group-choices">
        <label>地区<select aria-label="地区" value={regionFilter} onChange={e=>{setRegionFilter(e.target.value);setCityFilter('');setDistrictFilter('');setPage(0)}}>
          <option value="">全部地区</option>
          {regions.map((id,i)=><option key={id} value={id}>地区 {i+1}</option>)}
        </select></label>
        <button type="button" disabled={!regionFilter||!usable||landError} onClick={()=>locateGroup('regionId',regionFilter)}>定位地区</button>
        <label>城市<select aria-label="城市" value={cityFilter} onChange={e=>{setCityFilter(e.target.value);setDistrictFilter('');setPage(0)}}>
          <option value="">全部城市</option>
          {cities.map((id,i)=><option key={id} value={id}>城市 {i+1}</option>)}
        </select></label>
        <button type="button" disabled={!cityFilter||!usable||landError} onClick={()=>locateGroup('cityId',cityFilter)}>定位城市</button>
        <label>街区<select aria-label="街区" value={districtFilter} onChange={e=>{setDistrictFilter(e.target.value);setPage(0)}}>
          <option value="">全部街区</option>
          {districtIds.map((id,i)=><option key={id} value={id}>街区 {i+1}</option>)}
        </select></label>
        <button type="button" disabled={!districtFilter||!usable||landError} onClick={()=>locateGroup('districtId',districtFilter)}>定位街区</button>
      </div>
      <label className="v2rf-search-label">搜索地块<input type="search" aria-label="搜索地块" value={query}
        placeholder="知识名称" onChange={e=>{setQuery(e.target.value);setPage(0)}}/></label>
      {!actualPlots.length&&<p>尚无正式地块。可返回工作台，从实际笔记明确放置知识；仅有笔记不等于已建建筑。</p>}
      {!!actualPlots.length&&!filtered.length&&<p>没有符合筛选条件的地块。</p>}
      <ul className="v2rf-plot-list">
        {filtered.slice(visiblePage*24,(visiblePage+1)*24).map(plot=><li key={plot.id}>
          <div><strong>{plot.name}</strong><small>{plot.status==='unlocked'?'已解锁建设':'待建地块'} · {plot.x}, {plot.z} m</small></div>
          <button type="button" aria-label={'定位 · '+plot.name} data-plot-id={plot.id}
            data-knowledge-id={plot.knowledgeId} disabled={!usable||landError} onClick={()=>selectPlot(plot.id,'locate')}>定位</button>
        </li>)}
      </ul>
      {filtered.length>24&&<nav className="v2rf-row" aria-label="地块分页">
        <button type="button" disabled={visiblePage===0} onClick={()=>setPage(visiblePage-1)}>上一页</button>
        <span>{visiblePage+1} / {Math.ceil(filtered.length/24)}</span>
        <button type="button" disabled={(visiblePage+1)*24>=filtered.length} onClick={()=>setPage(visiblePage+1)}>下一页</button>
      </nav>}
      {selected&&<aside className="v2rf-detail" data-v2r-plot-details data-plot-id={selected.id}
        data-knowledge-id={selected.knowledgeId} data-note-id={selected.noteId} data-selection-source={selectionSource}
        data-plot-state={selected.status} aria-label="知识建筑详情">
        <header className="v2rf-bar"><h3>{selected.name}</h3>
          <button type="button" onClick={closeDetail}>关闭详情</button></header>
        <p>{selected.status==='pending'?'待建地块：尚未经独立核验解锁。':'已解锁建设：当前阶段 '+selected.stage+' / 4。'}</p>
        {workspacePath&&token&&navigation?.workspaceId&&<E5KnowledgeMasteryPanel key={selected.knowledgeId} access={{path:workspacePath,token,workspaceId:navigation.workspaceId,profileInstanceId}} knowledgeId={selected.knowledgeId} scopeId={selected.planetId} revision={masteryRevision??plotRevision} onOpenVerification={onOpenMasteryAssessment} onOpenReview={onOpenMasteryAssessment?target=>onOpenMasteryAssessment({...target,reviewKnowledgeId:target.knowledgeId}):undefined}/>}
        <p>固定坐标：{selected.x}, {selected.z} 米</p>
        <p>{selectionSource==='ray'?'实际模型点击选择':'主动定位选择'}</p>
        {related.length>0&&<div className="v2rf-related">
          <strong>当前星球的已有相关知识</strong>
          <p>{navigation?'正式双实线表示当前已有关系方向，显示不创建关系。':'青色光路为已有一阶关系的只读显示，不创建关系或改变位置。'}</p>
          {related.length>64&&<p>共 {related.length} 个相关地块，近景光路与快捷入口最多展示 64 个。</p>}
          {related.slice(0,64).map(row=><button key={row.id} type="button" onClick={()=>selectPlot(row.id,'locate')}>{row.name}</button>)}
        </div>}
        {noteFailed?<p role="alert">原笔记已失效或无法读取，请检查工作区。</p>
          : note&&note.id===selected.noteId?<div className="v2rf-note-preview">
            <strong>原始笔记</strong><p>来源 · {note.source||'未注明来源'}</p>
            <p className="v2rf-note-origin">主归属 · {library?.references.find(ref=>ref.primary)?.name??'暂无主归属'}</p>
            <pre>{note.body.slice(0,1500)}{note.body.length>1500?'…':''}</pre>
            <button ref={readButton} type="button" onClick={startReading}>专注阅读</button>
          </div>:<p role="status">正在读取原笔记…</p>}
        {onAdjustPlot&&<button type="button" onClick={()=>onAdjustPlot(selected.id)}>调整地块位置</button>}
      </aside>}
    </section>}
    </div>
    {navigation&&<section className="v2rf-navigation" data-v2r-flight-navigation aria-label="知识航行">
      <header className="v2rf-bar"><h3>知识航行</h3>
        <div className="v2rf-row">
          {(['tree','network','list'] as const).map(view=><button key={view} type="button"
            aria-pressed={activeView===view} onClick={()=>openView(view)}>{view==='tree'?'知识树':view==='network'?'关系网络':'列表'}</button>)}
        </div>
      </header>
      <p>正式、临时、学习与候选独立显示；切换不会创建正式关系、改变位置或更新学习结果。灰色候选不可航行。</p>
      <div className="v2rf-layer-controls">
        <label><input type="checkbox" checked={layers.relations} onChange={e=>selectLayer('relations',e.target.checked)}/> 正式关系</label>
        <label><input type="checkbox" checked={layers.jump} onChange={e=>selectLayer('jump',e.target.checked)}/> 临时跃迁</label>
        <label><input type="checkbox" checked={layers.learning} onChange={e=>selectLayer('learning',e.target.checked)}/> 学习路线</label>
          <label><input type="checkbox" checked={layers.pending??true} data-testid="v2r-flight-pending-toggle" onChange={e=>selectLayer('pending',e.target.checked)}/> 待复核关系</label>
          <label><input type="checkbox" checked={!!layers.candidates} data-testid="v2r-flight-candidate-toggle" onChange={e=>selectLayer('candidates',e.target.checked)}/> 候选关系（只读）</label>
      </div>
      {(layers.pending??true)&&pendingEdges.length>0&&<section className="v2rf-route-card" aria-label="待复核关系" data-testid="v2r-flight-pending"><h4>灰色中断线 · 不可正式航行</h4><ul>{pendingEdges.slice(0,96).map(edge=><li key={edge.id} data-pending-route-id={edge.id}>{navByKnowledge.get(edge.node)?.name??'知识'} · {navByKnowledge.get(edge.target)?.name??'知识'} · 待复核</li>)}</ul></section>}
      {localHistories.length>0&&<details className="v2rf-route-card" data-testid="v2r-flight-migration-history" open={selectedHistoryId?true:undefined}><summary>历史迁移原址</summary>
        {historyLocateError&&<p role="alert">{historyLocateError}</p>}
        <p>原址是真实历史地址，不是知识节点或正式关系。</p>
        <ul>{localHistories.slice(0,96).map(h=>{
          const dest=navigation&&resolveHistoricalDestination(navigation,h.id,'current')
          return <li key={h.id} data-history-receipt-id={h.id}><span>{h.from.x}, {h.from.z} m</span>
            <button type="button" data-history-origin={h.id} aria-pressed={selectedHistoryId===h.id} onClick={()=>void locateHistoricalOrigin(h.id)}>定位真实原址</button>
            {dest&&onNavigate?<button type="button" data-route-kind="history" data-route-id={h.id} data-target-plot-id={dest.targetPlotId} onClick={()=>navigate(dest)}>查看当前知识位置</button>:<small>当前地址不可用</small>}
          </li>
        })}</ul></details>}
      {layers.candidates&&<section className="v2rf-route-card" aria-label="只读候选关系"><h4>灰色候选 · 不可航行</h4>{onRefreshCandidates&&<button type="button" onClick={onRefreshCandidates}>刷新候选</button>}{selected&&candidateEdges.some(e=>e.node===selected.knowledgeId||e.target===selected.knowledgeId)?<ul>{candidateEdges.filter(e=>e.node===selected.knowledgeId||e.target===selected.knowledgeId).map(e=><li key={e.id} data-candidate-id={e.candidateId}>{e.label} · 待独立审批</li>)}</ul>:<p>当前选中的真实地块没有已绑定两端的候选。</p>}</section>}
        <section className="v2rf-route-card" aria-label="正式关系目标">
        <h4>正式关系 · 已有有向航道</h4>
        {!selected?<p>选择真实知识地块后可查看出发的正式关系。</p>:!outgoing.length?<p>当前知识没有可直接沿行的正式关系；仍可自由前往其他星球。</p>:null}
        <ul>
          {outgoing.slice(0,96).map(edge=>{
            const target=navByKnowledge.get(edge.target)!
            return <li key={edge.id}>
              <button type="button" aria-label={'沿正式关系前往 · '+target.name} data-route-kind="relation" data-route-id={edge.id}
                data-target-plot-id={target.id} disabled={!runtime.current||(!onNavigate&&target.planetId!==planet.id)}
                onClick={()=>navigate({kind:'relation',targetPlanetId:target.planetId,targetPlotId:target.id,knowledgeId:target.knowledgeId,routeId:edge.id})}>
                沿正式关系前往 · {target.name}
              </button>
              <small>{selected?.name} → {target.name} · {edge.kind}{target.planetId!==planet.id?' · 跨星球':''}</small>
            </li>
          })}
        </ul>
      </section>
      <section className="v2rf-route-card" aria-label="自由跃迁">
        <h4>自由跃迁 · 临时路径</h4>
        <label className="v2rf-search-label">搜索自由目的地<input type="search" aria-label="搜索自由目的地" value={freeQuery}
          onChange={e=>setFreeQuery(e.target.value)} placeholder="星球或知识名称"/></label>
        <label>自由目的地<select aria-label="自由目的地" value={freeDestination} onChange={event=>{setFreeDestination(event.target.value);setJumpTargetId('')}}>
          <option value="">选择实际目的地</option>
          {navigation.planets.filter(p=>p.id!==planet.id&&(!freeQuery||p.name.toLowerCase().includes(freeQuery.toLowerCase())||freeDestination==='planet:'+p.id)).slice(0,200)
            .map(p=><option key={p.id} value={'planet:'+p.id}>{p.name}（星球）</option>)}
          {allNavPlots.filter(p=>p.id!==selectedId&&(!freeQuery||p.name.toLowerCase().includes(freeQuery.toLowerCase())||freeDestination===p.id)).slice(0,200)
            .map(p=><option key={p.id} value={p.id}>{p.name} · {navigation.planets.find(q=>q.id===p.planetId)?.name??'知识地块'}</option>)}
        </select></label>
        <div className="v2rf-row">
          <button type="button" disabled={!freePlot&&!freePlanet} onClick={()=>{setJumpTargetId(freeDestination);selectLayer('jump',true)}}>预览自由跃迁</button>
          <button type="button" disabled={(!freePlot&&!freePlanet)||!runtime.current}
            data-route-kind="free" data-target-plot-id={freePlot?.id}
            onClick={()=>{const target=freePlot?.planetId??freePlanet?.id;if(target)navigate({kind:'free',targetPlanetId:target,targetPlotId:freePlot?.id,knowledgeId:freePlot?.knowledgeId})}}>自由前往</button>
          {jumpTargetId&&<button type="button" onClick={()=>setJumpTargetId('')}>清除临时路径</button>}
        </div>
        <p>自由目的地不要求已存在正式关系，预览或前往均不会写入知识关系。</p>
      </section>
      <section className="v2rf-route-card" aria-label="学习路线">
        <h4>学习路线 · 临时顺序标识</h4>
        <label>学习计划<select aria-label="学习计划" value={learningRouteId} onChange={e=>{
          setLearningRouteId(e.target.value);selectLayer('learning',!!e.target.value)
        }}>
          <option value="">不聚焦学习路线</option>
          {navigation.routes.map(r=><option key={r.id} value={r.id}>{r.scope} · {r.scheduled?'已有安排':'未安排'}</option>)}
        </select></label>
        {route&&<ol className="v2rf-learning-route">
          {route.steps.map(step=><li value={step.number} key={step.number+':'+step.nodeId}>
            <span>{step.name}{step.missing?' · 失效':step.done?' · 已完成':step.skipped?' · 先修已跳过':''}</span>
            <button type="button" aria-label={'沿学习路线前往 · '+step.name} data-route-kind="learning" data-route-id={route.id}
              data-route-number={step.number} data-target-plot-id={step.plotId??undefined}
              disabled={!learningStepAvailable(step)||!runtime.current}
              onClick={()=>step.planetId&&navigate({kind:'learning',targetPlanetId:step.planetId,targetPlotId:step.plotId??undefined,knowledgeId:step.knowledgeId??undefined,routeId:route.id,routeNumber:step.number})}>前往此步</button>
          </li>)}
        </ol>}
        <p>序号取自实际保存的目标阶段。切换不会更改计划、领取奖励或自动安排。</p>
      </section>
      {!!references.length&&<section className="v2rf-route-card" aria-label="共享笔记引用">
        <h4>同一原文的引用入口</h4>
        {references.map((ref,index)=>{const label=referenceMeta.get(ref.noteId)!,description=referenceDescriptionId+'-'+index
          return <button type="button" key={ref.noteId} className="v2rf-reference-entry" data-reference-note-id={ref.noteId}
            aria-label={label.accessibleName} aria-describedby={description} title={label.title} disabled={ref.missing} onClick={()=>openReference(ref.noteId)}>
            <span>阅读引用 · {ref.name}{ref.missing?'（失效）':''}</span><small id={description} data-reference-source={label.source} data-reference-owner={label.owner}>{label.detail}</small>
          </button>
        })}
      </section>}
    </section>}
    </aside>
    {activeView==='reader'&&<article ref={readerArea} className="v2rf-reader" data-v2r-flight-reader data-note-id={note?.id} data-reader-plot-context={notePlotContext}
      aria-labelledby="v2rf-reader-title">
      <div className="v2rf-reader-actions"><button type="button" onClick={closeReading}>返回建筑详情</button>{readerTrail.length>0&&<button type="button" onClick={backReader}>返回上一笔记</button>}{onOpenRelationInspect&&note?.id&&<button type="button" data-testid="v2r-d3-open-flight-reader" onClick={()=>onOpenRelationInspect({noteId:note.id!,expectedVersion:note.expected_version,plotId:note.id===primaryNoteId?selected?.id:undefined})}>关系与原始依据</button>}{onOpenReaderGuide&&<button type="button" data-testid="v2r-c6-guide-flight-reader" onClick={onOpenReaderGuide}><C6GuideBadge name={guideName} decorative/>AI 向导</button>}</div>
      <h2 ref={readerHeading} id="v2rf-reader-title" tabIndex={-1}>{note?noteHeading(note.body):activeReference?.name||selected?.name||'原始笔记'}</h2>
      {note&&library&&note.id===activeNoteId&&workspacePath?<>
        <V2RNoteReader key={note.id} note={note} workspaceId={navigation?.workspaceId} hideTitle references={readerReferences} onReference={followReader} attachments={readerAttachments(workspacePath,library)} onAttachment={downloadLocalAttachment}/>
        {stableNoteHref(navigation?.workspaceId,note.id)&&<p><a data-stable-note-link href={stableNoteHref(navigation?.workspaceId,note.id)} target="_blank" rel="noopener">稳定笔记链接</a></p>}
        <LibraryPrivacyCard detail={library}/><LibraryOwnership detail={library}/>{token&&<LibraryHistory key={note.id} path={workspacePath} token={token} detail={library} onRestored={()=>reloadNote(n=>n+1)}/>}
      </>:noteFailed||noteIsMissing?<p role="alert">原笔记已失效或无法读取。</p>:<p role="status">正在读取原笔记…</p>}
      <p>专注阅读期间不推进飞行，退出恢复原来的视角与选择。</p>
    </article>}
    {activeView!=='surface'&&activeView!=='reader'&&<section className="v2rf-reader" data-v2r-nav-view={activeView}
      data-selected-plot-id={selectedId} aria-label={activeView==='tree'?'知识树':activeView==='network'?'关系网络':'列表'}>
      <button type="button" onClick={closeReading}>返回建筑详情</button>
      <h2 ref={readerHeading} tabIndex={-1}>{activeView==='tree'?'知识树':activeView==='network'?'关系网络':'列表'} · {selected?.name??planet.name}</h2>
      {activeView==='tree'&&<>
        <p>从当前真实知识出发的正式依赖层级。</p>
        <ul><li>{selected?.name??planet.name}<ul>
          {outgoing.filter(e=>e.kind==='依赖').slice(0,64).map(e=><li key={e.id} data-relation-id={e.id}>
            → {navByKnowledge.get(e.target)?.name}</li>)}
          {incoming.filter(e=>e.kind==='依赖').slice(0,64).map(e=><li key={e.id} data-relation-id={e.id}>
            ← {navByKnowledge.get(e.node)?.name}</li>)}
        </ul></li></ul>
        {!outgoing.some(e=>e.kind==='依赖')&&!incoming.some(e=>e.kind==='依赖')&&<p>暂无相邻正式依赖。</p>}
      </>}
      {activeView==='network'&&<>
        <p>箭头按正式关系方向绘制，不包含临时跃迁或学习顺序。</p>
        <svg viewBox="0 0 520 300" role="img" aria-label="当前知识的一阶有向关系网络" className="v2rf-network">
          <defs><marker id="v2rf-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8z" fill="#eed09b"/></marker></defs>
          <circle cx="260" cy="150" r="20" fill="#2f5272" stroke="#ffdb9d"/>
          <text x="260" y="183" textAnchor="middle">{selected?.name??planet.name}</text>
          {[...outgoing,...incoming].slice(0,12).map((e,i,array)=>{
            const other=navByKnowledge.get(e.node===selected?.knowledgeId?e.target:e.node)
            const angle=i*2*Math.PI/Math.max(1,array.length),x=260+180*Math.cos(angle),y=150+106*Math.sin(angle)
            const out=e.node===selected?.knowledgeId
            return <g key={e.id} data-relation-id={e.id}>
              <line x1={out?260:x} y1={out?150:y} x2={out?x:260} y2={out?y:150} stroke="#eed09b" markerEnd="url(#v2rf-arrow)"/>
              <circle cx={x} cy={y} r="13" fill="#294766" stroke="#dcecff"/>
              <text x={x} y={y+25} textAnchor="middle">{other?.name}</text>
            </g>
          })}
        </svg>
        <ul>{[...outgoing,...incoming].slice(0,64).map(e=><li key={e.id}>{navByKnowledge.get(e.node)?.name} → {navByKnowledge.get(e.target)?.name}（{e.kind}）</li>)}</ul>
      </>}
      {activeView==='list'&&<ul className="v2rf-plot-list">
        {filtered.slice(visiblePage*24,(visiblePage+1)*24).map(plot=><li key={plot.id} data-plot-id={plot.id}>
          <span>{plot.name}{plot.id===selectedId?' · 当前':''}</span>
          <button type="button" onClick={()=>{closeReading();selectPlot(plot.id,'locate')}}>主动定位</button>
        </li>)}
      </ul>}
      <p>切换视图不会移动三维相机；返回恢复实际之前的位置与选择。</p>
    </section>}
    </div>
  </section>
}

export default V2RFlightScene
