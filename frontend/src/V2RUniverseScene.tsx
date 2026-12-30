import {Component,useEffect,useLayoutEffect,useMemo,useRef,useState,type ReactNode} from 'react'
import * as T from 'three'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
import {projectBodies,type SceneBody,type VisibleBody} from './V2RSceneModel'
import {isFlightPlanet,persistedFlightEnvironment,prepareFlightLaunch,returnOrbitPose,type OrbitPose,type FlightLaunch} from './V2RFlightEntry'
import {WorkspaceFlight} from './V2RWorkspaceFlight'
import {createDeepSpaceBackdrop} from './V2RDeepSpace'
import {planetTypeLabel} from './C4PlanetPicker'
import {SpaceTransfer} from './V2RSpaceTransfer'
import {makeNavigationLayers} from './V2RNavigationLayers'
import {projectFormalRoutes,projectCandidateRoutes,projectPendingRoutes} from './V2ROrbitRouteModel'
import {createC5CognitionCore} from './C5CognitionCore'
import {createC5GalaxyArt} from './C5GalaxyArt'
import {createOrbitPlanetPreview,createOrbitalRails,canReuseCoastalModel} from './C5OrbitArt'
import {initialOrbitPose,orbitRouteLayout,placeCelestialLabels,silhouetteRadius,type LabelAnchor} from './C5OrbitalPresentation'
import {boundCandidateEdges,readCandidateTasks} from './C5CandidateOverlay'
import {readD2Suggestions,type D2Suggestion} from './D2MaintenanceClient'
import {boundMaintenanceEdges} from './V2RD2CandidateOverlay'
import type {C5Task} from './C5Client'
import {authorizeTransition,readNavigation,type NavigationRequest,type NavigationSnapshot,type NavigationTransition} from './V2RNavigationClient'
import {activeWorkbenchBodies} from './V2RActiveCelestials'
import type {FlightNavigationFrame} from './V2RFlightScene'
import type {E5VerificationTarget} from './E5MasteryPresentation'
import './v2r-universe-scene.css'

// These are the approved A7 local assets, not the A10 scene containing sample entities.
// Vite resolves the two literal URLs at build time; neither is fetched on the light desk.
const starURL=new URL('../../docs/v2r/evidence/A7/celestial/management-star.glb',import.meta.url).href
const planetURL=new URL('../../docs/v2r/evidence/A7/celestial/ml-planet.glb',import.meta.url).href
type Pose=OrbitPose
class FlightBoundary extends Component<{children:ReactNode,back:()=>void},{failed:boolean}>{
  state={failed:false}
  static getDerivedStateFromError(){return {failed:true}}
  render(){return this.state.failed?<div role="alert">
    <p>无法载入星球飞行，轨道和学习数据仍保留。</p>
    <button onClick={this.props.back}>返回轨道视角</button>
  </div>:this.props.children}
}
type OrbitOverlay={jumpFrom:string;jumpTo:string;jumpVisible:boolean;learningRouteId:string;learningVisible:boolean;candidateVisible:boolean;pendingVisible?:boolean}
const emptyOrbitOverlay:OrbitOverlay={jumpFrom:'',jumpTo:'',jumpVisible:false,learningRouteId:'',learningVisible:false,candidateVisible:false,pendingVisible:true}
type OrbitOwner={path:string;token:string}
type CandidateRead={owner:OrbitOwner;revision:number}
type CandidateResult={request:CandidateRead;status:'ready';tasks:C5Task[]}|{request:CandidateRead;status:'error';message:string}
const NO_CANDIDATE_TASKS:readonly C5Task[]=[]
type Visit={scope:string;page:number;selected:string;pose?:Pose;formalVisible?:boolean;sideScroll?:number;overlay?:OrbitOverlay}
type FlightContext={initialPlotId?:string;initialHistoryId?:string;initialNavigationKind?:NavigationRequest['kind'];restoreNavigation?:FlightNavigationFrame}
type TravelVisit={scope:string;page:number;selected:string;history:Visit[];launch:FlightLaunch;frame:FlightNavigationFrame;context?:FlightContext;formalVisible:boolean;orbitScroll?:number;overlay:OrbitOverlay}
type Transfer={source:TravelVisit;snapshot?:NavigationSnapshot;transition?:NavigationTransition;error?:string}
type Arrival={planetId:string;plotId?:string;kind:NavigationRequest['kind'];historyId?:string}
type Props={bodies:readonly SceneBody[];focusId?:string;onSelect?:(id:string)=>void;onClose:()=>void;workspacePath?:string;token?:string;workspaceId?:string;profileInstanceId?:string|null;workspaceInstanceScope?:string;onOpenMasteryAssessment?:(target:E5VerificationTarget&{reviewKnowledgeId?:string})=>void;initialPlotId?:string;initialHistoryId?:string;initialHistoryDestination?:boolean;onOpenReaderGuide?:()=>void;onOpenRelationInspect?:(target:{noteId:string;expectedVersion?:string;plotId?:string})=>void;guideName?:string;guideOverlayActive?:boolean;navigationRevision?:number;onOpenMaintenanceSuggestion?:(suggestionId:string)=>void}
const textFor={core:'认知核心',galaxy:'星系','management-star':'管理恒星',planet:'行星',moon:'卫星'}
const localShade=(s:string)=>/^#[0-9a-f]{6}$/i.test(s)?s:'#8dbbdc'
function disposeObjects(objects:T.Object3D[]){
  const geos=new Set<T.BufferGeometry>(),mats=new Set<T.Material>(),tex=new Set<T.Texture>()
  objects.forEach(root=>root.traverse(o=>{
    if(o instanceof T.InstancedMesh)o.dispose()
    const mesh=o as T.Mesh
    if(mesh.geometry)geos.add(mesh.geometry)
    if(mesh.material)for(const mat of (Array.isArray(mesh.material)?mesh.material:[mesh.material]))mats.add(mat)
  }))
  for(const mat of mats)for(const v of Object.values(mat))if(v instanceof T.Texture)tex.add(v)
  for(const g of geos)g.dispose()
  for(const m of mats)m.dispose()
  for(const t of tex){
    const data=t.source?.data
    if(typeof ImageBitmap!=='undefined'&&data instanceof ImageBitmap)data.close()
    t.dispose()
  }
}
function wireShape(item:VisibleBody,body?:SceneBody){
  if(item.role==='management-star'){
    const group=new T.Group()
    group.add(new T.Mesh(new T.SphereGeometry(1.4,40,28),new T.MeshStandardMaterial({color:'#ffce83',emissive:0xbe7828,emissiveIntensity:.6,roughness:.55})))
    return group
  }
  return createOrbitPlanetPreview(body,item.role==='moon'?.44:.91,localShade(item.color))
}
export default function V2RUniverseScene({bodies:storedBodies,focusId,onSelect,onClose,workspacePath,token,workspaceId,profileInstanceId,workspaceInstanceScope,onOpenMasteryAssessment,initialPlotId,initialHistoryId,initialHistoryDestination,onOpenReaderGuide,onOpenRelationInspect,guideName,guideOverlayActive=false,navigationRevision=0,onOpenMaintenanceSuggestion}:Props){
  // Archive removes a branch from active exploration, never from the stored
  // roster or its explicitly opened historical references.
  const bodies=useMemo(()=>activeWorkbenchBodies(storedBodies),[storedBodies])
  const [scope,setScope]=useState(()=>bodies.find(b=>b.id===focusId)?.id??'')
  const [history,setHistory]=useState<Visit[]>([])
  const lastPose=useRef<Pose|undefined>(undefined),restorePose=useRef<Pose|undefined>(undefined)
  const current=bodies.find(b=>b.id===scope)
  const environmentRecipe=persistedFlightEnvironment(current)
  const scopeId=current?.id??''
  const allVisible=useMemo(()=>projectBodies(bodies,scopeId),[bodies,scopeId])
  // Keep a bounded number of detailed GLBs live even in a dense real workspace.
  const [requestedPage,pageTo]=useState(0)
  const pages=Math.max(1,Math.ceil((allVisible.length-1)/16))
  const page=Math.min(pages-1,requestedPage)
  const visible=useMemo(()=>[allVisible[0],...allVisible.slice(1+16*page,17+16*page)],[allVisible,page])
  const byId=useMemo(()=>new Map(bodies.map(b=>[b.id,b])),[bodies])
  const orbitOwner=useMemo(()=>workspacePath&&token?{path:workspacePath,token}:undefined,[workspacePath,token,bodies,workspaceInstanceScope])
  const [orbitNavRefresh,refreshOrbitNavigation]=useState(0)
  const orbitNavRequest=useMemo(()=>orbitOwner&&!guideOverlayActive?{owner:orbitOwner,revision:navigationRevision,refresh:orbitNavRefresh}:undefined,
    [orbitOwner,guideOverlayActive,navigationRevision,orbitNavRefresh])
  const [orbitNavResult,setOrbitNavigation]=useState<{request:NonNullable<typeof orbitNavRequest>;value:NavigationSnapshot}>()
  const orbitNavigation=orbitNavResult?.request===orbitNavRequest?orbitNavResult?.value:undefined
  const [formalVisible,setFormalVisible]=useState(true)
  const [orbitOverlay,setOrbitOverlay]=useState<OrbitOverlay>(emptyOrbitOverlay)
  const [candidateRevision,refreshCandidates]=useState(0)
  // Visibility alone changes only the display layer. A different owner, explicit
  // refresh or return from the authority-changing guide creates a new read identity.
  // An earlier result must never render through a changed or ABA-returned identity.
  const candidateRead=useMemo<CandidateRead|undefined>(()=>orbitOwner&&!guideOverlayActive?{owner:orbitOwner,revision:candidateRevision}:undefined,[orbitOwner,candidateRevision,guideOverlayActive])
  const [candidateResult,setCandidateResult]=useState<CandidateResult>()
  const currentCandidates=candidateResult?.request===candidateRead?candidateResult:undefined
  const candidateStatus=!candidateRead?'suspended':currentCandidates?.status==='error'?'error':!orbitNavigation?'loading':currentCandidates?.status??'loading'
  const candidateTasks=currentCandidates?.status==='ready'?currentCandidates.tasks:NO_CANDIDATE_TASKS
  const candidateError=currentCandidates?.status==='error'?currentCandidates.message:''
  const maintenanceRead=useMemo(()=>orbitOverlay.candidateVisible&&candidateRead&&onOpenMaintenanceSuggestion?candidateRead:undefined,
    [orbitOverlay.candidateVisible,candidateRead,!!onOpenMaintenanceSuggestion])
  const [maintenanceResult,setMaintenanceResult]=useState<{request:CandidateRead;items:D2Suggestion[];truncated:boolean;error?:boolean}>()
  const maintenanceCurrent=maintenanceResult?.request===maintenanceRead?maintenanceResult:undefined
  const maintenanceSuggestions=maintenanceCurrent?.items??[]
  const maintenanceEdges=useMemo(()=>orbitNavigation?boundMaintenanceEdges(maintenanceSuggestions,orbitNavigation):[],[maintenanceCurrent,orbitNavigation])
  const candidateEdges=useMemo(()=>orbitNavigation?[...boundCandidateEdges(candidateTasks,orbitNavigation),...maintenanceEdges]:[],[candidateTasks,orbitNavigation,maintenanceEdges])
  const [orbitNavError,setOrbitNavError]=useState('')
  const orbitRoutes=useMemo(()=>orbitNavigation?projectFormalRoutes(orbitNavigation.links,orbitNavigation.plots,bodies,scopeId,visible.map(v=>v.id)):undefined,[orbitNavigation,bodies,scopeId,visible])
  const orbitPending=useMemo(()=>orbitNavigation?projectPendingRoutes(orbitNavigation.pendingLinks??[],orbitNavigation.plots,bodies,scopeId,visible.map(v=>v.id)):undefined,[orbitNavigation,bodies,scopeId,visible])
  const orbitCandidates=useMemo(()=>orbitNavigation?projectCandidateRoutes(candidateEdges,orbitNavigation.plots,bodies,scopeId,visible.map(v=>v.id)):undefined,[candidateEdges,orbitNavigation,bodies,scopeId,visible])
  const orbitLearning=useMemo(()=>{
    if(!orbitRoutes||!orbitOverlay.learningRouteId)return []
    const plan=orbitNavigation?.routes.find(x=>x.id===orbitOverlay.learningRouteId)
    return (plan?.steps??[]).filter(row=>!row.done&&!row.missing).flatMap(row=>{
      const id=row.knowledgeId?orbitRoutes.endpointForKnowledge(row.knowledgeId):row.planetId?orbitRoutes.endpointForBody(row.planetId):undefined
      return id?[{id,number:row.number}]:[]
    })
  },[orbitRoutes,orbitNavigation,orbitOverlay.learningRouteId])
  const routeModelRef=useRef(orbitRoutes),formalVisibleRef=useRef(formalVisible),candidateModelRef=useRef(orbitCandidates),pendingModelRef=useRef(orbitPending),overlayRef=useRef(orbitOverlay),learningRef=useRef(orbitLearning)
  routeModelRef.current=orbitRoutes;formalVisibleRef.current=formalVisible;candidateModelRef.current=orbitCandidates;pendingModelRef.current=orbitPending;overlayRef.current=orbitOverlay;learningRef.current=orbitLearning
  const syncOrbitRef=useRef<(()=>void)|undefined>(undefined)
  const guideOverlayRef=useRef(guideOverlayActive);guideOverlayRef.current=guideOverlayActive
  useEffect(()=>{if(!guideOverlayActive)syncOrbitRef.current?.()},[guideOverlayActive])
  useEffect(()=>{setOrbitNavigation(undefined);setOrbitNavError('');if(!orbitNavRequest)return
    const controller=new AbortController();readNavigation(orbitNavRequest.owner.path,controller.signal)
      .then(value=>{if(!controller.signal.aborted)setOrbitNavigation({request:orbitNavRequest,value})})
      .catch(()=>{if(!controller.signal.aborted)setOrbitNavError('无法读取当前工作区的正式航道。')})
    return()=>controller.abort()
  },[orbitNavRequest])
  useEffect(()=>{
    if(!candidateRead){setCandidateResult(undefined);return}
    const controller=new AbortController()
    readCandidateTasks(candidateRead.owner.path,candidateRead.owner.token,controller.signal)
      .then(tasks=>{if(!controller.signal.aborted)setCandidateResult({request:candidateRead,status:'ready',tasks})})
      .catch(()=>{if(!controller.signal.aborted)setCandidateResult({request:candidateRead,status:'error',message:'无法读取候选分析；正式航道不受影响。'})})
    return()=>controller.abort()
  },[candidateRead])
  useEffect(()=>{
    if(!maintenanceRead){setMaintenanceResult(undefined);return}
    const controller=new AbortController()
    readD2Suggestions({...maintenanceRead.owner,signal:controller.signal},{status:'pending',kind:'cross-domain-reference',limit:100})
      .then(page=>{if(!controller.signal.aborted)setMaintenanceResult({request:maintenanceRead,items:page.items,truncated:!!page.nextCursor})})
      .catch(()=>{if(!controller.signal.aborted)setMaintenanceResult({request:maintenanceRead,items:[],truncated:false,error:true})})
    return()=>controller.abort()
  },[maintenanceRead])
  const shownMaintenance=new Set((orbitCandidates?.rows??[]).flatMap(row=>row.edgeIds).filter(id=>id.startsWith('d2:')).map(id=>id.slice(3)))
  // A return from another window/tab can follow a permission withdrawal outside
  // this viewer. Close the old read immediately and re-check the current server.
  useEffect(()=>{
    if(!orbitOwner||guideOverlayActive)return
    const recheck=()=>{if(!document.hidden){refreshCandidates(n=>n+1);refreshOrbitNavigation(n=>n+1)}}
    window.addEventListener('focus',recheck);document.addEventListener('visibilitychange',recheck)
    return()=>{window.removeEventListener('focus',recheck);document.removeEventListener('visibilitychange',recheck)}
  },[orbitOwner,guideOverlayActive])
  useLayoutEffect(()=>{syncOrbitRef.current?.()},[orbitRoutes,formalVisible,orbitCandidates,orbitPending,orbitOverlay,orbitLearning])
  function clearLocalJump(){setOrbitOverlay(old=>({...old,jumpFrom:'',jumpTo:'',jumpVisible:false}))}
  const [requestedFlight,launch]=useState<FlightLaunch>()
  const flight=requestedFlight&&byId.has(requestedFlight.planet.id)?requestedFlight:undefined
  const [flightContext,setFlightContext]=useState<FlightContext>()
  const [crossHistory,setCrossHistory]=useState<TravelVisit[]>([])
  const [requestedTransfer,setTransfer]=useState<Transfer>()
  const transfer=requestedTransfer&&byId.has(requestedTransfer.source.launch.planet.id)?requestedTransfer:undefined
  const backVisit=crossHistory.filter(visit=>byId.has(visit.launch.planet.id)).at(-1)
  const [arrival,setArrival]=useState<Arrival>()
  const pendingTransfer=useRef<AbortController|undefined>(undefined)
  useEffect(()=>()=>pendingTransfer.current?.abort(),[])
  useEffect(()=>{
    if(requestedFlight&&!flight){launch(undefined);setFlightContext(undefined)}
    if(requestedTransfer&&!transfer){pendingTransfer.current?.abort();setTransfer(undefined)}
  },[requestedFlight,flight,requestedTransfer,transfer])
  const launchButton=useRef<HTMLButtonElement>(null),returnButton=useRef<HTMLButtonElement>(null)
  const restoreFlightFocus=useRef(false)
  const paintedFrame=useRef<{scope:string,page:number}|undefined>(undefined)
  const flightAllowed=isFlightPlanet(bodies,scopeId)
  const [rendererStatus,status]=useState('starting')
  const [assetState,assets]=useState('loading')
  const [selected,select]=useState('')
  const management=!!current&&current.kind==='星系'&&selected==='management-star:'+current.id
  const planets=management?bodies.filter(b=>b.parent===current!.id&&b.kind==='天体'&&b.celestial!=='卫星'):[]
  const planetIds=new Set(planets.map(b=>b.id))
  const moons=management?bodies.filter(b=>planetIds.has(b.parent)&&b.kind==='天体'&&b.celestial!=='行星'):[]
  const canvas=useRef<HTMLCanvasElement>(null),host=useRef<HTMLDivElement>(null),orbitSide=useRef<HTMLElement>(null)
  const lastOrbitScroll=useRef(0),pendingOrbitScroll=useRef<number|undefined>(undefined)
  useEffect(()=>{if(!flight&&pendingOrbitScroll.current!==undefined){const value=pendingOrbitScroll.current;pendingOrbitScroll.current=undefined;requestAnimationFrame(()=>{if(orbitSide.current)orbitSide.current.scrollTop=value})}},[scopeId,page,flight])
  const activateRef=useRef<(n:VisibleBody)=>void>(()=>{})
  function activate(n:VisibleBody){
    select(n.role==='management-star'?n.id:n.name)
    if(!n.ownerId||n.role==='management-star'||n.ownerId===scopeId)return
    setArrival(undefined);setHistory(h=>[...h,{scope:scopeId,page,selected,pose:lastPose.current,formalVisible,sideScroll:orbitSide.current?.scrollTop,overlay:orbitOverlay}]);pendingOrbitScroll.current=0;restorePose.current=undefined;pageTo(0);clearLocalJump();setScope(n.ownerId);onSelect?.(n.ownerId)
  }
  activateRef.current=activate
  function startFlight(){
    const next=prepareFlightLaunch(bodies,scopeId,allVisible[0].xyz,lastPose.current,
      rendererStatus==='webgl2'&&paintedFrame.current?.scope===scopeId&&paintedFrame.current?.page===page)
    if(next){lastOrbitScroll.current=orbitSide.current?.scrollTop??0;setFlightContext(arrival?.planetId===scopeId?{initialPlotId:arrival.plotId,initialHistoryId:arrival.historyId,initialNavigationKind:arrival.kind}:
      {initialPlotId:scopeId===focusId?initialPlotId:undefined,initialHistoryId:scopeId===focusId?initialHistoryId:undefined,initialNavigationKind:scopeId===focusId&&initialHistoryDestination?'history':undefined});setArrival(undefined);launch(next)}
  }
  function returnFromFlight(){
    if(!flight)return
    restorePose.current=returnOrbitPose(flight);pendingOrbitScroll.current=lastOrbitScroll.current
    lastPose.current=undefined;paintedFrame.current=undefined
    status('starting');assets('loading')
    restoreFlightFocus.current=true
    launch(undefined);setFlightContext(undefined)
  }
  async function navigateBetween(request:NavigationRequest,frame:FlightNavigationFrame){
    if(!flight||!workspacePath||!token||frame.planetId!==flight.planet.id||transfer)return
    const source:TravelVisit={scope:scopeId,page,selected,history:[...history],launch:flight,frame,context:flightContext,formalVisible,orbitScroll:lastOrbitScroll.current,overlay:orbitOverlay}
    const controller=new AbortController();pendingTransfer.current?.abort();pendingTransfer.current=controller
    setTransfer({source})
    try{
      const snapshot=await readNavigation(workspacePath,controller.signal)
      const transition=authorizeTransition(snapshot,frame,request)
      if(!transition||!isFlightPlanet(bodies,transition.targetPlanetId))throw Error('目标或正式关系已失效，请返回原处后重试。')
      if(!controller.signal.aborted)setTransfer({source,snapshot,transition})
    }catch(error){if(!controller.signal.aborted)setTransfer({source,error:error instanceof Error?error.message:'无法校验跨域导航。'})}
  }
  function restoreVisit(visit:TravelVisit){
    pendingTransfer.current?.abort();setTransfer(undefined);setArrival(undefined)
    setScope(visit.scope);pageTo(visit.page);select(visit.selected);setHistory(visit.history);setFormalVisible(visit.formalVisible);setOrbitOverlay(visit.overlay);lastOrbitScroll.current=visit.orbitScroll??0
    setFlightContext({...visit.context,restoreNavigation:visit.frame});launch(visit.launch)
  }
  function backCross(){if(!backVisit)return;const index=crossHistory.indexOf(backVisit);setCrossHistory(frames=>frames.slice(0,index));restoreVisit(backVisit)}
  function arrive(){
    if(!transfer?.transition)return
    if(!byId.has(transfer.transition.targetPlanetId)){setTransfer({source:transfer.source,error:'目的地已归档或不再可用，请返回上一处。'});return}
    const next=transfer.transition;setCrossHistory(frames=>[...frames,transfer.source]);setTransfer(undefined)
    setFlightContext(undefined);launch(undefined);setScope(next.targetPlanetId);pageTo(0);select(bodies.find(b=>b.id===next.targetPlanetId)?.name??'');setHistory([]);clearLocalJump();pendingOrbitScroll.current=0
    lastPose.current=undefined;restorePose.current=undefined;paintedFrame.current=undefined;status('starting');assets('loading')
    setArrival({planetId:next.targetPlanetId,plotId:next.targetPlotId,kind:next.kind,historyId:next.historyTarget==='origin'?next.historyId:undefined});onSelect?.(next.targetPlanetId)
  }
  useEffect(()=>{
    if(flight||!restoreFlightFocus.current)return
    if(rendererStatus==='webgl2'||rendererStatus==='unavailable'||rendererStatus==='lost'){
      restoreFlightFocus.current=false
      const previous=rendererStatus==='webgl2'?launchButton.current:returnButton.current
      previous?.focus({preventScroll:true})
    }
  },[flight,rendererStatus])
  function goBack(){setArrival(undefined);const last=history[history.length-1];if(!last)return;restorePose.current=last.pose;pendingOrbitScroll.current=last.sideScroll??0;pageTo(last.page);setScope(last.scope);setHistory(h=>h.slice(0,-1));select(last.selected);if(last.formalVisible!==undefined)setFormalVisible(last.formalVisible);if(last.overlay)setOrbitOverlay(last.overlay)}
  useEffect(()=>{
    if(flight)return
    const el=canvas.current!,wrapper=host.current!
    let r:T.WebGLRenderer
    try{r=new T.WebGLRenderer({canvas:el,antialias:true,alpha:false,powerPreference:'low-power'})}
    catch{status('unavailable');assets('not-loaded');return}
    let done=false,lostContext=false,frame=0,initial=false
    const cameraRestore=restorePose.current;restorePose.current=undefined
    status('starting');assets('loading')
    const scene=new T.Scene();scene.background=new T.Color('#040815')
    const cam=new T.PerspectiveCamera(46,1,.1,320)
    const controls=new OrbitControls(cam,el);controls.enableDamping=false;controls.minDistance=4;controls.maxDistance=58
    controls.enableRotate=!!scopeId;controls.enablePan=true
    const sunlight=new T.DirectionalLight(0xffecd1,2.2);sunlight.position.set(-10,14,9)
    const background=createDeepSpaceBackdrop(!scopeId);scene.add(new T.HemisphereLight(0xd9eaff,0x39445a,1.9),sunlight,background)
    const backdropDrawn=new Set<string>()
    background.traverse(n=>{if(n instanceof T.Mesh||n instanceof T.Points)n.onAfterRender=()=>backdropDrawn.add(n.name)})
    const hits:T.Group[]=[],removed:T.Object3D[]=[]
    const rails=createOrbitalRails(visible,scopeId);scene.add(rails)
    const drawnRails=new Set<string>(),drawnArt=new Set<string>()
    rails.traverse(n=>{if(n instanceof T.Line||n instanceof T.Mesh)n.onAfterRender=()=>drawnRails.add(n.name)})
    const animations:{update:(seconds:number,reducedMotion?:boolean)=>void}[]=[]
    const viewLayout=orbitRouteLayout(visible,scopeId)
    const routeLayers=makeNavigationLayers({resolve:id=>routeModelRef.current?.endpoints.get(id)??candidateModelRef.current?.endpoints.get(id)??pendingModelRef.current?.endpoints.get(id),scale:.35,layout:viewLayout,
      arrowScale:position=>{
        const depth=Math.max(1,position.clone().sub(cam.position).dot(cam.getWorldDirection(new T.Vector3())))
        return 12*2*Math.tan(T.MathUtils.degToRad(cam.fov*.5))*depth/Math.max(1,wrapper.clientHeight)
      }})
    scene.add(routeLayers.root)
    const drawnIds=new Set<string>(),drawnAssetIds=new Set<string>()
    function trace(object:T.Object3D,id:string,asset:boolean,art?:string){object.traverse(n=>{if(n instanceof T.Mesh||n instanceof T.Points)n.onAfterRender=()=>{if(id){drawnIds.add(id);if(asset)drawnAssetIds.add(id)}if(art)drawnArt.add(art)}})}
    const loaders=new Map<string,Promise<T.Group>>(),sources:T.Group[]=[]
    const gl=new GLTFLoader()
    const labelNodes=new Map(Array.from(wrapper.querySelectorAll<HTMLElement>('[data-c5-celestial-label]')).map(node=>[node.dataset.c5CelestialLabel!,node]))
    const leaderNodes=new Map(Array.from(wrapper.querySelectorAll<SVGLineElement>('[data-c5-label-leader]')).map(node=>[node.dataset.c5LabelLeader!,node]))
    let labelStamp='',lastDrawAt=0,paintedScopedRoutes=false
    function fitLabels(){
      const width=wrapper.clientWidth,height=wrapper.clientHeight
      if(!width||!height)return
      const stamp=cam.position.toArray().join(',')+'|'+controls.target.toArray().join(',')+'|'+width+','+height
      if(stamp===labelStamp)return;labelStamp=stamp
      const backward=cam.getWorldDirection(new T.Vector3()),anchors:LabelAnchor[]=[]
      for(const item of visible){
        const key=item.role+':'+item.id,node=labelNodes.get(key);if(!node)continue
        const world=new T.Vector3(...item.xyz),ndc=world.clone().project(cam),depth=world.clone().sub(cam.position).dot(backward)
        if(depth<.1||ndc.z < -1||ndc.z>1||Math.abs(ndc.x)>1.12||Math.abs(ndc.y)>1.12)continue
        const radius=silhouetteRadius(item)*height/(2*Math.tan(T.MathUtils.degToRad(cam.fov*.5))*depth)
        anchors.push({key,x:(ndc.x*.5+.5)*width,y:(.5-ndc.y*.5)*height,radius:Math.max(4,radius),width:node.offsetWidth||Math.min(154,item.name.length*12+15),height:node.offsetHeight||22,
          priority:item.role==='core'?0:item.role==='management-star'?1:2})
      }
      const placed=placeCelestialLabels(anchors,width,height),byKey=new Map(placed.map(p=>[p.key,p]))
      for(const [key,node] of labelNodes){
        const p=byKey.get(key),leader=leaderNodes.get(key)
        node.style.visibility=p?'visible':'hidden'
        if(leader)leader.style.visibility=p?'visible':'hidden'
        if(!p){delete node.dataset.anchor;continue}
        node.style.transform='translate3d('+p.left+'px,'+p.top+'px,0)';node.dataset.anchor=JSON.stringify(p.anchor)
        if(leader){leader.setAttribute('x1',String(p.leaderFrom[0]));leader.setAttribute('y1',String(p.leaderFrom[1]));leader.setAttribute('x2',String(p.leaderTo[0]));leader.setAttribute('y2',String(p.leaderTo[1]))}
      }
      el.dataset.orbitLabelsDrawn=JSON.stringify(placed.map(p=>p.key))
    }
    function draw(){scheduleDraw(false)}
    function scheduleDraw(eraseCandidate:boolean){
      if(done||lostContext||!eraseCandidate&&guideOverlayRef.current||frame)return
      frame=requestAnimationFrame(now=>{
        frame=0;if(done||lostContext||!eraseCandidate&&guideOverlayRef.current)return
        lastDrawAt=now;const reduced=document.documentElement.dataset.cgReducedMotion==='true';if(!eraseCandidate)for(const art of animations)art.update(now/1000,reduced)
        lastPose.current={position:cam.position.toArray(),target:controls.target.toArray()}
        routeLayers.updateVisualScale();drawnIds.clear();drawnAssetIds.clear();backdropDrawn.clear();drawnArt.clear();drawnRails.clear();routeLayers.clearDrawn();r.render(scene,cam);fitLabels()
        const drawnNavigation=routeLayers.drawn();paintedScopedRoutes=!!(drawnNavigation.candidates.length||drawnNavigation.relations.length||drawnNavigation.pending.length)
        el.dataset.c5ArtDrawn=JSON.stringify([...drawnArt]);el.dataset.orbitRailsDrawn=JSON.stringify([...drawnRails]);el.dataset.orbitNavigationDrawn=JSON.stringify(drawnNavigation)
        el.dataset.deepSpaceLayers=JSON.stringify([...backdropDrawn])
        el.dataset.orbitRouteDrawn=JSON.stringify(routeLayers.drawn().relations)
        paintedFrame.current={scope:scopeId,page}
        el.dataset.renderedIds=JSON.stringify([...drawnIds]);el.dataset.drawnAssetIds=JSON.stringify([...drawnAssetIds])
        el.dataset.cameraPosition=JSON.stringify(lastPose.current.position)
        el.dataset.cameraTarget=JSON.stringify(lastPose.current.target)
        if(!initial){initial=true;status('webgl2')}
      })
    }
    let priorRelations:typeof routeModelRef.current,priorCandidates:typeof candidateModelRef.current,priorPending:typeof pendingModelRef.current,priorLearning:typeof learningRef.current|undefined,priorJump=''
    function syncRoutes(){
      const overlay=overlayRef.current
      const relationsChanged=priorRelations!==routeModelRef.current
      if(relationsChanged){priorRelations=routeModelRef.current;routeLayers.setRelations(priorRelations?.edges??[])}
      // The Guide normally freezes the last GPU frame. When opening its
      // permission-changing surface, erase any previously painted candidate
      // once, instead of freezing now-unconfirmed gray paths behind it.
      const eraseCandidate=guideOverlayRef.current&&paintedScopedRoutes&&!candidateModelRef.current?.edges.length&&!routeModelRef.current?.edges.length&&!pendingModelRef.current?.edges.length
      if(priorCandidates!==candidateModelRef.current){priorCandidates=candidateModelRef.current;routeLayers.setCandidates(priorCandidates?.edges??[])}
      if(priorPending!==pendingModelRef.current){priorPending=pendingModelRef.current;routeLayers.setPending(priorPending?.edges??[])}
      const jumpKey=JSON.stringify([overlay.jumpFrom,overlay.jumpTo])
      if(priorJump!==jumpKey||relationsChanged){priorJump=jumpKey;routeLayers.setJump(overlay.jumpFrom&&overlay.jumpTo?{from:overlay.jumpFrom,to:overlay.jumpTo}:null)}
      if(priorLearning!==learningRef.current){priorLearning=learningRef.current;routeLayers.setLearning(priorLearning)}
      routeLayers.setVisible({relations:formalVisibleRef.current,jump:overlay.jumpVisible,learning:overlay.learningVisible,candidates:overlay.candidateVisible,pending:overlay.pendingVisible??true})
      if(eraseCandidate){cancelAnimationFrame(frame);frame=0;scheduleDraw(true)}else draw()
    }
    syncOrbitRef.current=syncRoutes;syncRoutes()
    const pending:Promise<void>[]=[]
    for(const item of visible){
      const root=new T.Group(),detailed=item.role==='core'||item.role==='galaxy'
      const proxy=detailed?new T.Group():wireShape(item,byId.get(item.id))
      root.position.fromArray(item.xyz);root.name=item.id||'cognition-core';root.userData.entityId=item.id
      root.userData.role=item.role
      if(detailed){
        type LOD='near'|'far'
        const variants=new Map<LOD,{root:T.Group;update:(seconds:number,reducedMotion?:boolean)=>void}>()
        let level:LOD=item.role==='core'?'near':'far'
        function variant(lod:LOD){
          let art=variants.get(lod)
          if(!art){
            art=item.role==='core'?createC5CognitionCore(lod):createC5GalaxyArt(item.id,item.color,lod)
            const tag=(item.id||'cognition-core')+':'+art.root.userData.c5Art+(art.root.userData.c5GalaxyForm?':'+art.root.userData.c5GalaxyForm:'')+':'+lod
            trace(art.root,item.id,false,tag);proxy.add(art.root);variants.set(lod,art)
          }
          return art
        }
        variant(level)
        animations.push({update(seconds,reducedMotion){
          const distance=cam.position.distanceTo(root.position)
          const next:LOD=level==='near'?(distance>35?'far':'near'):(distance<30?'near':'far')
          if(next!==level){variant(level).root.visible=false;level=next;variant(level).root.visible=true}
          variant(level).update(seconds,reducedMotion)
        }})
        const hit=new T.Mesh(new T.SphereGeometry(item.role==='core'?1.35:.82,16,12),new T.MeshBasicMaterial({transparent:true,opacity:0,colorWrite:false,depthWrite:false}));hit.name='real-entity-hit-volume';root.add(hit)
      }else trace(proxy,item.id,false)
      root.add(proxy);scene.add(root);hits.push(root)
      const originalBody=byId.get(item.id)
      // Keep the original A7 orbital iconography where appropriate. These
      // scaled overview models are distinct from a live metric flight world.
      const src=item.role==='management-star'?starURL:item.role==='planet'&&canReuseCoastalModel(originalBody)?planetURL:null
      if(!src)continue
      if(!loaders.has(src))loaders.set(src,gl.loadAsync(src).then(({scene:g})=>{
        if(done||lostContext){disposeObjects([g]);throw Error('disposed')}
        // The approved A7 model also includes stage-specific settlements. Never present
        // sample maturity as the personal planet's real state on a new workspace.
        g.traverse(n=>{if(/settlement|beacon|harbor|harbour|district|colony|lamps|lightgrid/i.test(n.name))n.visible=false})
        sources.push(g);return g
      }))
      pending.push(loaders.get(src)!.then(original=>{
        if(done||lostContext)return
        const model=original.clone(true);model.scale.setScalar(item.role==='management-star'?.34:.215)
        trace(model,item.id,true);root.remove(proxy);removed.push(proxy);root.add(model);draw()
      }))
    }
    Promise.allSettled(pending).then(result=>{
      if(!done){assets(result.some(a=>a.status==='rejected')?'error':pending.length||animations.length?'loaded':'not-needed');draw()}
    })
    function resize(){
      const rect=wrapper.getBoundingClientRect(),w=Math.max(1,rect.width),h=Math.max(1,rect.height)
      cam.aspect=w/h
      if(!initial&&!cameraRestore){
        const fitted=initialOrbitPose(visible,scopeId,cam.aspect,cam.fov)
        cam.position.fromArray(fitted.position);controls.target.fromArray(fitted.target);controls.update()
      }
      cam.updateProjectionMatrix();r.setPixelRatio(Math.min(window.devicePixelRatio||1,1.6));r.setSize(w,h,false);draw()
    }
    cam.position.set(...(scopeId?[4,18,26]:[0,0,30]) as [number,number,number]);cam.lookAt(0,0,0)
    if(cameraRestore){cam.position.fromArray(cameraRestore.position);controls.target.fromArray(cameraRestore.target)}
    controls.update();resize();controls.addEventListener('change',draw)
    // Motion is intentionally low-frequency and only while this explicit
    // visible 3D view is mounted; reduced-motion stops background redraws.
    const artTimer=window.setInterval(()=>{if(animations.length&&!document.hidden&&document.documentElement.dataset.cgReducedMotion!=='true'&&performance.now()-lastDrawAt>260)draw()},280)
    const obs=typeof ResizeObserver==='undefined'?null:new ResizeObserver(resize)
    obs?.observe(wrapper);window.addEventListener('resize',resize)
    let down:{x:number;y:number}|null=null
    function pointerDown(e:PointerEvent){down={x:e.clientX,y:e.clientY}}
    function pointerUp(e:PointerEvent){
      const start=down;down=null
      if(!start||Math.hypot(e.clientX-start.x,e.clientY-start.y)>5||e.button!==0)return
      const rect=el.getBoundingClientRect()
      if(!rect.width||!rect.height)return
      const ray=new T.Raycaster()
      ray.setFromCamera(new T.Vector2((e.clientX-rect.left)/rect.width*2-1,1-(e.clientY-rect.top)/rect.height*2),cam)
      for(const hit of ray.intersectObjects(hits,true)){
        let obj:T.Object3D|null=hit.object,blocked=false,found:VisibleBody|undefined
        while(obj){if(!obj.visible)blocked=true;if(Object.hasOwn(obj.userData,'entityId'))found=visible.find(v=>v.id===obj!.userData.entityId);obj=obj.parent}
        if(found&&!blocked){activateRef.current(found);break}
      }
    }
    const lost=(e:Event)=>{e.preventDefault();lostContext=true;cancelAnimationFrame(frame);frame=0;status('lost')}
    el.addEventListener('webglcontextlost',lost);el.addEventListener('pointerdown',pointerDown);el.addEventListener('pointerup',pointerUp)
    return ()=>{
      done=true;cancelAnimationFrame(frame);window.clearInterval(artTimer);obs?.disconnect();window.removeEventListener('resize',resize)
      el.removeEventListener('pointerdown',pointerDown);el.removeEventListener('pointerup',pointerUp);el.removeEventListener('webglcontextlost',lost)
      syncOrbitRef.current=undefined;routeLayers.dispose();controls.dispose();disposeObjects([scene,...sources,...removed]);r.dispose()
      // The browser can recycle this same canvas during scope navigation. Do not
      // forceContextLoss here, which would also erase the next live scene.
      delete el.dataset.renderedIds;delete el.dataset.drawnAssetIds
      delete el.dataset.cameraPosition;delete el.dataset.cameraTarget;delete el.dataset.orbitRouteDrawn;delete el.dataset.deepSpaceLayers;delete el.dataset.c5ArtDrawn;delete el.dataset.orbitRailsDrawn;delete el.dataset.orbitNavigationDrawn;delete el.dataset.orbitLabelsDrawn
      paintedFrame.current=undefined
      queueMicrotask(()=>{if(!el.isConnected)r.forceContextLoss()})
    }
  },[visible,scopeId,flight])
  if(transfer)return <section className="v2r-flight-entry" data-flight-active="true" data-flight-planet-id={transfer.source.launch.planet.id}>
    {transfer.transition&&transfer.snapshot&&byId.has(transfer.transition.targetPlanetId)?<SpaceTransfer bodies={bodies} snapshot={transfer.snapshot} transition={transfer.transition}
      onArrive={arrive} onCancel={()=>restoreVisit(transfer.source)}/>:<div role={transfer.error?'alert':'status'}>
      <p>{transfer.error??(transfer.transition?'目的地已归档或不再可用，请返回上一处。':'正在核对实际跨域关系与目标…')}</p><button onClick={()=>restoreVisit(transfer.source)}>返回上一处</button></div>}
  </section>
  if(flight)return <section className="v2r-flight-entry" data-flight-active="true" data-flight-planet-id={flight.planet.id}>
    <FlightBoundary back={returnFromFlight}>
      <WorkspaceFlight key={flight.planet.id} planet={flight.planet} startDirection={flight.direction} onReturn={returnFromFlight}
        workspacePath={workspacePath} token={token} workspaceId={workspaceId} profileInstanceId={profileInstanceId} workspaceInstanceScope={workspaceInstanceScope} onOpenMasteryAssessment={onOpenMasteryAssessment} candidateTasks={candidateTasks} initialCandidateVisible={orbitOverlay.candidateVisible} onRefreshCandidates={()=>refreshCandidates(n=>n+1)}
        initialPlotId={flightContext?.initialPlotId} initialHistoryId={flightContext?.initialHistoryId} initialNavigationKind={flightContext?.initialNavigationKind}
        restoreNavigation={flightContext?.restoreNavigation} initialRelationsVisible={formalVisible} hasNavigationBack={!!backVisit} onBackNavigation={backCross}
        onNavigate={workspacePath&&token?navigateBetween:undefined} onOpenReaderGuide={onOpenReaderGuide} onOpenRelationInspect={onOpenRelationInspect} guideName={guideName} guideOverlayActive={guideOverlayActive} navigationRevision={navigationRevision}/>
    </FlightBoundary>
  </section>
  return <section data-testid="v2r-universe-scene" data-renderer={rendererStatus} data-asset-state={assetState} data-scope-id={scopeId} aria-label="三维探索">
    <header><h2>{current?current.name:'宇宙总览'}</h2>
      <button ref={returnButton} onClick={onClose}>返回工作台</button>
      {initialHistoryId&&scopeId===focusId&&flightAllowed&&<span role="status">历史原址，降落后定位真实地址。</span>}
      {initialPlotId&&scopeId===focusId&&flightAllowed&&<span role="status">已选知识地块；进入自由飞行后可定位。</span>}
      {flightAllowed&&<button type="button" ref={launchButton} disabled={rendererStatus!=='webgl2'||!lastPose.current||paintedFrame.current?.scope!==scopeId||paintedFrame.current?.page!==page}
        onClick={startFlight}>自由飞行</button>}
      {backVisit&&<button onClick={backCross}>返回上一处</button>}
      {arrival?.planetId===scopeId&&<p role="status">已抵达目标星球；自由飞行后进入所选知识地块。</p>}
      {history.length>0?<button onClick={goBack}>返回上一视角</button>:scopeId&&<button onClick={()=>{setArrival(undefined);setHistory(h=>[...h,{scope:scopeId,page,selected,pose:lastPose.current,formalVisible,sideScroll:orbitSide.current?.scrollTop,overlay:orbitOverlay}]);pendingOrbitScroll.current=0;restorePose.current=undefined;pageTo(0);clearLocalJump();setScope('');select('')}}>查看宇宙总览</button>}
    </header>
    <div ref={host} className="v2r-orbit-viewport" data-testid="v2r-orbit-viewport">
      <canvas ref={canvas} data-testid="v2r-space-canvas" aria-label="实时个人宇宙视图" style={{width:'100%',height:'100%',display:'block',touchAction:'none'}}/>
      <div className="c5-celestial-labels" aria-hidden="true">
        <svg aria-hidden="true">{visible.map(n=><line key={n.role+':'+n.id} data-c5-label-leader={n.role+':'+n.id}/>)}</svg>
        {visible.map(n=><span key={n.role+':'+n.id} data-c5-celestial-label={n.role+':'+n.id} data-role={n.role}>{n.name}</span>)}
      </div>
    </div>
    <aside className="v2r-orbit-side" ref={orbitSide} data-testid="v2r-orbit-side" aria-label="星图详情与导航" tabIndex={0}>
    {rendererStatus==='unavailable'||rendererStatus==='lost'?<p role="alert">当前设备无法显示实时三维场景。可以返回工作台继续学习。</p>:<p>{scopeId?'拖动环绕，滚轮或双指缩放。':'拖动平移，滚轮或双指缩放。'}可点击天体或下方名称。{flightAllowed?'选中星球后可从当前观看方向进入真实比例轨道，自主调整航向和高度。':''}</p>}
    {environmentRecipe&&<section aria-label="行星类型配方" data-planet-visual-type={environmentRecipe.visualType} data-planet-environment-seed={environmentRecipe.seed} data-planet-environment-version={environmentRecipe.version}>
      <h3>{planetTypeLabel(environmentRecipe.visualType)}</h3><img src={'/planet-atlas/'+environmentRecipe.visualType+'.svg'} alt={'行星类型概念图：'+planetTypeLabel(environmentRecipe.visualType)} style={{width:'100%',maxWidth:'240px'}}/>
      <p>稳定环境配方 v{environmentRecipe.version} · {environmentRecipe.seed}。</p>
      <p>此图仅为概念参考。自由飞行将载入这颗行星的真实比例地貌与云层，城镇随实际知识地块展开。</p>
    </section>}
    {assetState==='error'&&<p role="alert">部分本地模型未能加载；相应位置暂以基础轮廓标出。</p>}
    {orbitOwner&&<section data-testid="v2r-orbit-route-controls" aria-label="正式星图航道">
      <div className="c5-orbit-layer-switches"><label><input type="checkbox" checked={formalVisible} onChange={e=>setFormalVisible(e.target.checked)}/> 显示正式航道</label>
      <label><input type="checkbox" checked={orbitOverlay.jumpVisible} onChange={e=>setOrbitOverlay(o=>({...o,jumpVisible:e.target.checked}))}/> 显示临时跃迁</label>
      <label><input type="checkbox" checked={orbitOverlay.learningVisible} onChange={e=>setOrbitOverlay(o=>({...o,learningVisible:e.target.checked}))}/> 显示学习路线</label>
      <label><input type="checkbox" data-testid="v2r-orbit-pending-toggle" checked={orbitOverlay.pendingVisible??true} onChange={e=>setOrbitOverlay(o=>({...o,pendingVisible:e.target.checked}))}/> 待复核关系</label>
      <label><input type="checkbox" data-testid="v2r-orbit-candidate-toggle" checked={orbitOverlay.candidateVisible} onChange={e=>setOrbitOverlay(o=>({...o,candidateVisible:e.target.checked}))}/> 显示候选关系（不可航行）</label></div>
      <p>双实线方向标为已确认关系；短虚线为临时跃迁，长虚线和序号为学习路线；灰色点线仅为候选，不进入航行。</p>
      {orbitOverlay.jumpVisible&&<fieldset><legend>临时跃迁预览（不写入关系）</legend>
        {(['jumpFrom','jumpTo'] as const).map((key,i)=><label key={key}>{i?'预览目的地':'预览起点'}<select value={orbitOverlay[key]} onChange={e=>setOrbitOverlay(o=>({...o,[key]:e.target.value}))}><option value="">选择实际天体</option>{visible.filter(n=>n.id&&n.ownerId===n.id).map(n=><option key={n.id} value={n.id}>{n.name}</option>)}</select></label>)}
        <button type="button" onClick={clearLocalJump}>清除临时路径</button>
      </fieldset>}
      {orbitOverlay.learningVisible&&<><label>聚焦实际学习计划<select value={orbitOverlay.learningRouteId} onChange={e=>setOrbitOverlay(o=>({...o,learningRouteId:e.target.value}))}><option value="">不聚焦</option>{(orbitNavigation?.routes??[]).map(r=><option key={r.id} value={r.id}>{r.scope}</option>)}</select></label>{orbitOverlay.learningRouteId&&<ul aria-label="真实学习顺序">{orbitNavigation?.routes.find(r=>r.id===orbitOverlay.learningRouteId)?.steps.filter(s=>!s.done&&!s.missing).slice(0,32).map(s=><li key={s.number}>{s.number}. {s.name}</li>)}</ul>}</>}
      {orbitOverlay.candidateVisible&&<section aria-label="只读候选关系" data-testid="v2r-orbit-candidates" data-candidate-status={candidateStatus} aria-busy={candidateStatus==='loading'}><h4>候选关系 · 只读</h4><button type="button" onClick={()=>refreshCandidates(n=>n+1)}>刷新候选</button>{candidateStatus==='loading'||candidateStatus==='suspended'?<p role="status">正在核对当前工作区的候选及资料权限…</p>:candidateError?<p role="status">{candidateError}</p>:orbitCandidates?.rows.length?<ul>{orbitCandidates.rows.map(row=><li key={row.id} data-candidate-orbit-id={row.id}>{row.sourceLabel} ··· {row.targetLabel} · {row.count} 项待审</li>)}</ul>:<p>当前视角无可分辨的已绑定候选路径。同一显示天体内或未归属的候选请在候选分析台查看。</p>}</section>}
      {orbitOverlay.candidateVisible&&onOpenMaintenanceSuggestion&&<section aria-label="巡检候选建议" data-testid="v2r-d2-orbit-candidates">
        {maintenanceCurrent?.error?<p role="status">未能读取巡检建议；正式航道不受影响。</p>:!maintenanceCurrent?<p role="status">核对当前建议…</p>:<ul>{maintenanceSuggestions.filter(s=>shownMaintenance.has(s.id)).map(s=><li key={s.id}><button type="button" data-suggestion-id={s.id} onClick={()=>onOpenMaintenanceSuggestion(s.id)}>{s.endpoints.map(e=>e.title).join(' ↔ ')} · 查看建议</button></li>)}</ul>}
        {maintenanceCurrent?.truncated&&<p>仅显示最近 100 条候选，完整记录在统一建议区。</p>}
      </section>}
      {(orbitOverlay.pendingVisible??true)&&!!orbitPending?.rows.length&&<section aria-label="待复核关系" data-testid="v2r-orbit-pending"><h4>灰色中断线 · 不可正式航行</h4><ul>{orbitPending.rows.map(row=><li key={row.id} data-pending-route-id={row.id} data-edge-ids={JSON.stringify(row.edgeIds)}>{row.sourceLabel} · {row.targetLabel} · {row.count} 条待复核</li>)}</ul></section>}
      {formalVisible&&<ul>{orbitRoutes?.rows.map(row=><li key={row.id} data-orbit-route-id={row.id} data-edge-ids={JSON.stringify(row.edgeIds)}>{row.sourceLabel} → {row.targetLabel} · {row.count} 条正式关系</li>)}</ul>}
      {!orbitNavigation?<p role="status">正在核对当前正式与待复核关系，暂不显示旧航道。</p>:formalVisible&&!orbitRoutes?.rows.length&&<p>当前视角无可显示的跨域正式航道。</p>}
    </section>}
    {orbitNavError&&<p role="alert">{orbitNavError}</p>}

    <nav aria-label="当前可见天体">{visible.map(n=><button key={n.role+':'+n.id} data-body-id={n.ownerId===n.id?n.id:undefined} data-body-x={n.ownerId===n.id?byId.get(n.id)?.x:undefined} data-body-y={n.ownerId===n.id?byId.get(n.id)?.y:undefined} data-scene-x={n.xyz[0]} data-scene-y={n.xyz[1]} data-scene-z={n.xyz[2]} data-role={n.role} data-projection-id={n.id} onClick={()=>activate(n)}>{n.name}{n.role==='galaxy'||n.role==='planet'||n.role==='moon'?' · '+textFor[n.role]:''}</button>)}</nav>
    {pages>1&&<nav aria-label="同层天体分页"><button disabled={!page} onClick={()=>pageTo(page-1)}>上一页</button> {page+1} / {pages} <button disabled={page+1>=pages} onClick={()=>pageTo(page+1)}>下一页</button></nav>}
    {management?<aside aria-label="管理恒星详情" data-testid="v2r-management-details">
      <h3>{current!.name} · 管理恒星</h3>
      <p>管理恒星是当前星系的管理入口，不属于独立的知识或学习成果。</p>
      <dl><dt>管理恒星</dt><dd>1</dd><dt>行星</dt><dd data-stat="planets">{planets.length}</dd><dt>卫星</dt><dd data-stat="moons">{moons.length}</dd></dl>
      {planets.length>0&&<p>所属行星：{planets.map(b=>b.name).join('、')}</p>}
      <button onClick={()=>select('')}>收起管理详情</button>
    </aside>:<p aria-live="polite">{selected?'已选：'+selected:''}</p>}
    </aside>
  </section>
}

