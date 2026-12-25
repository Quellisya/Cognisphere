import {Component,useEffect,useMemo,useRef,useState,type ReactNode} from 'react'
import * as T from 'three'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
import {projectBodies,stableValue,type SceneBody,type VisibleBody} from './V2RSceneModel'
import {isFlightPlanet,prepareFlightLaunch,returnOrbitPose,type OrbitPose,type FlightLaunch} from './V2RFlightEntry'
import {WorkspaceFlight} from './V2RWorkspaceFlight'
import {createDeepSpaceBackdrop} from './V2RDeepSpace'
import {planetTypeLabel} from './C4PlanetPicker'
import {SpaceTransfer} from './V2RSpaceTransfer'
import {makeNavigationLayers} from './V2RNavigationLayers'
import {projectFormalRoutes} from './V2ROrbitRouteModel'
import {authorizeTransition,readNavigation,type NavigationRequest,type NavigationSnapshot,type NavigationTransition} from './V2RNavigationClient'
import type {FlightNavigationFrame} from './V2RFlightScene'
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
type Visit={scope:string;page:number;selected:string;pose?:Pose;formalVisible?:boolean;sideScroll?:number}
type FlightContext={initialPlotId?:string;initialNavigationKind?:NavigationRequest['kind'];restoreNavigation?:FlightNavigationFrame}
type TravelVisit={scope:string;page:number;selected:string;history:Visit[];launch:FlightLaunch;frame:FlightNavigationFrame;context?:FlightContext;formalVisible:boolean;orbitScroll?:number}
type Transfer={source:TravelVisit;snapshot?:NavigationSnapshot;transition?:NavigationTransition;error?:string}
type Arrival={planetId:string;plotId?:string;kind:NavigationRequest['kind']}
type Props={bodies:readonly SceneBody[];focusId?:string;onSelect?:(id:string)=>void;onClose:()=>void;workspacePath?:string;token?:string;initialPlotId?:string}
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
function wireShape(item:VisibleBody){
  const group=new T.Group()
  const core=item.role==='core', galaxy=item.role==='galaxy'
  const radius=core?.85:galaxy?.55:item.role==='moon'?.44:item.role==='management-star'?1.4:.91
  const mesh=new T.Mesh(core?new T.IcosahedronGeometry(radius,0):new T.SphereGeometry(radius,22,14),
    core||galaxy||item.role==='management-star'?new T.MeshBasicMaterial({color:core?'#efc985':localShade(item.color)}):
      new T.MeshStandardMaterial({color:localShade(item.color),roughness:.88}))
  group.add(mesh)
  if(core)for(let i=0;i<3;i++){
    const ring=new T.Mesh(new T.TorusGeometry(1.16+i*.2,.023,5,72),new T.MeshBasicMaterial({color:[0xffdc99,0x7eb8c2,0xb68d64][i]}))
    ring.rotation.set(.7+i*.43,.35+i*.62,i*.55);group.add(ring)
  }
  if(galaxy){
    // Two curved, point-filled arms; all decoration inherits the same real galaxy id.
    const xyz:number[]=[],cols:number[]=[],c=new T.Color(),start=new T.Color('#ffd69b'),end=new T.Color(localShade(item.color))
    for(let i=0;i<480;i++){
      const p=stableValue(item.id+':p'+i)**.72
      const a=(i%2)*Math.PI+4.7*p+(stableValue(item.id+':a'+i)-.5)*.52
      xyz.push(2.1*p*Math.cos(a),.88*p*Math.sin(a),(stableValue(item.id+':z'+i)-.5)*.19)
      c.copy(start).lerp(end,p);cols.push(c.r,c.g,c.b)
    }
    const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(xyz,3));g.setAttribute('color',new T.Float32BufferAttribute(cols,3))
    group.add(new T.Points(g,new T.PointsMaterial({size:.1,vertexColors:true,transparent:true,opacity:.9,depthWrite:false})))
  }
  return group
}
export default function V2RUniverseScene({bodies,focusId,onSelect,onClose,workspacePath,token,initialPlotId}:Props){
  const [scope,setScope]=useState(()=>bodies.find(b=>b.id===focusId)?.id??'')
  const [history,setHistory]=useState<Visit[]>([])
  const lastPose=useRef<Pose|undefined>(undefined),restorePose=useRef<Pose|undefined>(undefined)
  const current=bodies.find(b=>b.id===scope)
  const scopeId=current?.id??''
  const allVisible=useMemo(()=>projectBodies(bodies,scopeId),[bodies,scopeId])
  // Keep a bounded number of detailed GLBs live even in a dense real workspace.
  const [requestedPage,pageTo]=useState(0)
  const pages=Math.max(1,Math.ceil((allVisible.length-1)/16))
  const page=Math.min(pages-1,requestedPage)
  const visible=useMemo(()=>[allVisible[0],...allVisible.slice(1+16*page,17+16*page)],[allVisible,page])
  const byId=useMemo(()=>new Map(bodies.map(b=>[b.id,b])),[bodies])
  const [orbitNavigation,setOrbitNavigation]=useState<NavigationSnapshot>()
  const [formalVisible,setFormalVisible]=useState(true)
  const [orbitNavError,setOrbitNavError]=useState('')
  const orbitRoutes=useMemo(()=>orbitNavigation?projectFormalRoutes(orbitNavigation.links,orbitNavigation.plots,bodies,scopeId,visible.map(v=>v.id)):undefined,[orbitNavigation,bodies,scopeId,visible])
  const routeModelRef=useRef(orbitRoutes),formalVisibleRef=useRef(formalVisible)
  routeModelRef.current=orbitRoutes;formalVisibleRef.current=formalVisible
  const syncOrbitRef=useRef<(()=>void)|undefined>(undefined)
  useEffect(()=>{setOrbitNavigation(undefined);setOrbitNavError('');if(!workspacePath||!token)return
    const controller=new AbortController();readNavigation(workspacePath,controller.signal)
      .then(value=>{if(!controller.signal.aborted)setOrbitNavigation(value)})
      .catch(()=>{if(!controller.signal.aborted)setOrbitNavError('无法读取当前工作区的正式航道。')})
    return()=>controller.abort()
  },[workspacePath,token])
  useEffect(()=>{syncOrbitRef.current?.()},[orbitRoutes,formalVisible])
  const [flight,launch]=useState<FlightLaunch>()
  const [flightContext,setFlightContext]=useState<FlightContext>()
  const [crossHistory,setCrossHistory]=useState<TravelVisit[]>([])
  const [transfer,setTransfer]=useState<Transfer>()
  const [arrival,setArrival]=useState<Arrival>()
  const pendingTransfer=useRef<AbortController|undefined>(undefined)
  useEffect(()=>()=>pendingTransfer.current?.abort(),[])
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
    setArrival(undefined);setHistory(h=>[...h,{scope:scopeId,page,selected,pose:lastPose.current,formalVisible,sideScroll:orbitSide.current?.scrollTop}]);pendingOrbitScroll.current=0;restorePose.current=undefined;pageTo(0);setScope(n.ownerId);onSelect?.(n.ownerId)
  }
  activateRef.current=activate
  function startFlight(){
    const next=prepareFlightLaunch(bodies,scopeId,allVisible[0].xyz,lastPose.current,
      rendererStatus==='webgl2'&&paintedFrame.current?.scope===scopeId&&paintedFrame.current?.page===page)
    if(next){lastOrbitScroll.current=orbitSide.current?.scrollTop??0;setFlightContext(arrival?.planetId===scopeId?{initialPlotId:arrival.plotId,initialNavigationKind:arrival.kind}:
      {initialPlotId:scopeId===focusId?initialPlotId:undefined});setArrival(undefined);launch(next)}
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
    const source:TravelVisit={scope:scopeId,page,selected,history:[...history],launch:flight,frame,context:flightContext,formalVisible,orbitScroll:lastOrbitScroll.current}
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
    setScope(visit.scope);pageTo(visit.page);select(visit.selected);setHistory(visit.history);setFormalVisible(visit.formalVisible);lastOrbitScroll.current=visit.orbitScroll??0
    setFlightContext({...visit.context,restoreNavigation:visit.frame});launch(visit.launch)
  }
  function backCross(){const visit=crossHistory.at(-1);if(!visit)return;setCrossHistory(frames=>frames.slice(0,-1));restoreVisit(visit)}
  function arrive(){
    if(!transfer?.transition)return
    const next=transfer.transition;setCrossHistory(frames=>[...frames,transfer.source]);setTransfer(undefined)
    setFlightContext(undefined);launch(undefined);setScope(next.targetPlanetId);pageTo(0);select(bodies.find(b=>b.id===next.targetPlanetId)?.name??'');setHistory([]);pendingOrbitScroll.current=0
    lastPose.current=undefined;restorePose.current=undefined;paintedFrame.current=undefined;status('starting');assets('loading')
    setArrival({planetId:next.targetPlanetId,plotId:next.targetPlotId,kind:next.kind});onSelect?.(next.targetPlanetId)
  }
  useEffect(()=>{
    if(flight||!restoreFlightFocus.current)return
    if(rendererStatus==='webgl2'||rendererStatus==='unavailable'||rendererStatus==='lost'){
      restoreFlightFocus.current=false
      const previous=rendererStatus==='webgl2'?launchButton.current:returnButton.current
      previous?.focus({preventScroll:true})
    }
  },[flight,rendererStatus])
  function goBack(){setArrival(undefined);const last=history[history.length-1];if(!last)return;restorePose.current=last.pose;pendingOrbitScroll.current=last.sideScroll??0;pageTo(last.page);setScope(last.scope);setHistory(h=>h.slice(0,-1));select(last.selected);if(last.formalVisible!==undefined)setFormalVisible(last.formalVisible)}
  useEffect(()=>{
    if(flight)return
    const el=canvas.current!,wrapper=host.current!
    let r:T.WebGLRenderer
    try{r=new T.WebGLRenderer({canvas:el,antialias:true,alpha:false,powerPreference:'low-power'})}
    catch{status('unavailable');assets('not-loaded');return}
    let done=false,frame=0,initial=false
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
    const routeLayers=makeNavigationLayers({resolve:id=>routeModelRef.current?.endpoints.get(id),scale:.35});scene.add(routeLayers.root)
    const drawnIds=new Set<string>(),drawnAssetIds=new Set<string>()
    function trace(object:T.Object3D,id:string,asset:boolean){object.traverse(n=>{if(n instanceof T.Mesh||n instanceof T.Points)n.onAfterRender=()=>{if(id){drawnIds.add(id);if(asset)drawnAssetIds.add(id)}}})}
    const loaders=new Map<string,Promise<T.Group>>(),sources:T.Group[]=[]
    const gl=new GLTFLoader()
    function draw(){
      if(done||frame)return
      frame=requestAnimationFrame(()=>{
        frame=0;if(done)return
        lastPose.current={position:cam.position.toArray(),target:controls.target.toArray()}
        drawnIds.clear();drawnAssetIds.clear();backdropDrawn.clear();routeLayers.clearDrawn();r.render(scene,cam)
        el.dataset.deepSpaceLayers=JSON.stringify([...backdropDrawn])
        el.dataset.orbitRouteDrawn=JSON.stringify(routeLayers.drawn().relations)
        paintedFrame.current={scope:scopeId,page}
        el.dataset.renderedIds=JSON.stringify([...drawnIds]);el.dataset.drawnAssetIds=JSON.stringify([...drawnAssetIds])
        el.dataset.cameraPosition=JSON.stringify(lastPose.current.position)
        el.dataset.cameraTarget=JSON.stringify(lastPose.current.target)
        if(!initial){initial=true;status('webgl2')}
      })
    }
    function syncRoutes(){routeLayers.setRelations(routeModelRef.current?.edges??[]);routeLayers.setVisible({relations:formalVisibleRef.current});draw()}
    syncOrbitRef.current=syncRoutes;syncRoutes()
    const pending:Promise<void>[]=[]
    for(const item of visible){
      const root=new T.Group(),proxy=wireShape(item)
      root.position.fromArray(item.xyz);root.name=item.id||'cognition-core';root.userData.entityId=item.id
      root.userData.role=item.role;trace(proxy,item.id,false);root.add(proxy);scene.add(root);hits.push(root)
      const recipe=byId.get(item.id)?.environmentRecipe
      // Existing planets keep their original A7 model. C4's other family
      // art is a design preview, not yet the D1 full ecology/flight package.
      const src=item.role==='management-star'?starURL:item.role==='planet'&&(!recipe||recipe.visualType==='temperate-coast')?planetURL:null
      if(!src)continue
      if(!loaders.has(src))loaders.set(src,gl.loadAsync(src).then(({scene:g})=>{
        if(done){disposeObjects([g]);throw Error('disposed')}
        // The approved A7 model also includes stage-specific settlements. Never present
        // sample maturity as the personal planet's real state on a new workspace.
        g.traverse(n=>{if(/settlement|beacon|harbor|harbour|district|colony|lamps|lightgrid/i.test(n.name))n.visible=false})
        sources.push(g);return g
      }))
      pending.push(loaders.get(src)!.then(original=>{
        if(done)return
        const model=original.clone(true);model.scale.setScalar(item.role==='management-star'?.34:.215)
        trace(model,item.id,true);root.remove(proxy);removed.push(proxy);root.add(model);draw()
      }))
    }
    Promise.allSettled(pending).then(result=>{
      if(!done){assets(result.some(a=>a.status==='rejected')?'error':pending.length?'loaded':'not-needed');draw()}
    })
    function resize(){
      const rect=wrapper.getBoundingClientRect(),w=Math.max(1,rect.width),h=Math.max(1,rect.height)
      cam.aspect=w/h
      if(!initial&&!cameraRestore)cam.position.set(...(scopeId?[4,18,26]:[0,0,30]) as [number,number,number]).multiplyScalar(Math.max(1,1/cam.aspect))
      cam.updateProjectionMatrix();r.setPixelRatio(Math.min(window.devicePixelRatio||1,1.6));r.setSize(w,h,false);draw()
    }
    cam.position.set(...(scopeId?[4,18,26]:[0,0,30]) as [number,number,number]);cam.lookAt(0,0,0)
    if(cameraRestore){cam.position.fromArray(cameraRestore.position);controls.target.fromArray(cameraRestore.target)}
    controls.update();resize();controls.addEventListener('change',draw)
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
    const lost=(e:Event)=>{e.preventDefault();status('lost')}
    el.addEventListener('webglcontextlost',lost);el.addEventListener('pointerdown',pointerDown);el.addEventListener('pointerup',pointerUp)
    return ()=>{
      done=true;cancelAnimationFrame(frame);obs?.disconnect();window.removeEventListener('resize',resize)
      el.removeEventListener('pointerdown',pointerDown);el.removeEventListener('pointerup',pointerUp);el.removeEventListener('webglcontextlost',lost)
      syncOrbitRef.current=undefined;routeLayers.dispose();controls.dispose();disposeObjects([scene,...sources,...removed]);r.dispose()
      // The browser can recycle this same canvas during scope navigation. Do not
      // forceContextLoss here, which would also erase the next live scene.
      delete el.dataset.renderedIds;delete el.dataset.drawnAssetIds
      delete el.dataset.cameraPosition;delete el.dataset.cameraTarget;delete el.dataset.orbitRouteDrawn;delete el.dataset.deepSpaceLayers
      paintedFrame.current=undefined
      queueMicrotask(()=>{if(!el.isConnected)r.forceContextLoss()})
    }
  },[visible,scopeId,flight])
  if(transfer)return <section className="v2r-flight-entry" data-flight-active="true" data-flight-planet-id={transfer.source.launch.planet.id}>
    {transfer.transition&&transfer.snapshot?<SpaceTransfer bodies={bodies} snapshot={transfer.snapshot} transition={transfer.transition}
      onArrive={arrive} onCancel={()=>restoreVisit(transfer.source)}/>:<div role={transfer.error?'alert':'status'}>
      <p>{transfer.error??'正在核对实际跨域关系与目标…'}</p><button onClick={()=>restoreVisit(transfer.source)}>返回上一处</button></div>}
  </section>
  if(flight)return <section className="v2r-flight-entry" data-flight-active="true" data-flight-planet-id={flight.planet.id}>
    <FlightBoundary back={returnFromFlight}>
      <WorkspaceFlight key={flight.planet.id} planet={flight.planet} startDirection={flight.direction} onReturn={returnFromFlight}
        workspacePath={workspacePath} token={token}
        initialPlotId={flightContext?.initialPlotId} initialNavigationKind={flightContext?.initialNavigationKind}
        restoreNavigation={flightContext?.restoreNavigation} initialRelationsVisible={formalVisible} hasNavigationBack={crossHistory.length>0} onBackNavigation={backCross}
        onNavigate={workspacePath&&token?navigateBetween:undefined}/>
    </FlightBoundary>
  </section>
  return <section data-testid="v2r-universe-scene" data-renderer={rendererStatus} data-asset-state={assetState} data-scope-id={scopeId} aria-label="三维探索">
    <header><h2>{current?current.name:'宇宙总览'}</h2>
      <button ref={returnButton} onClick={onClose}>返回工作台</button>
      {initialPlotId&&scopeId===focusId&&flightAllowed&&<span role="status">已选知识地块；进入自由飞行后可定位。</span>}
      {flightAllowed&&<button type="button" ref={launchButton} disabled={rendererStatus!=='webgl2'||!lastPose.current||paintedFrame.current?.scope!==scopeId||paintedFrame.current?.page!==page}
        onClick={startFlight}>自由飞行</button>}
      {crossHistory.length>0&&<button onClick={backCross}>返回上一处</button>}
      {arrival?.planetId===scopeId&&<p role="status">已抵达目标星球；自由飞行后进入所选知识地块。</p>}
      {history.length>0?<button onClick={goBack}>返回上一视角</button>:scopeId&&<button onClick={()=>{setArrival(undefined);setHistory(h=>[...h,{scope:scopeId,page,selected,pose:lastPose.current,formalVisible,sideScroll:orbitSide.current?.scrollTop}]);pendingOrbitScroll.current=0;restorePose.current=undefined;pageTo(0);setScope('');select('')}}>查看宇宙总览</button>}
    </header>
    <div ref={host} className="v2r-orbit-viewport" data-testid="v2r-orbit-viewport">
      <canvas ref={canvas} data-testid="v2r-space-canvas" aria-label="实时个人宇宙视图" style={{width:'100%',height:'100%',display:'block',touchAction:'none'}}/>
    </div>
    <aside className="v2r-orbit-side" ref={orbitSide} data-testid="v2r-orbit-side" aria-label="星图详情与导航" tabIndex={0}>
    {rendererStatus==='unavailable'||rendererStatus==='lost'?<p role="alert">当前设备无法显示实时三维场景。可以返回工作台继续学习。</p>:<p>{scopeId?'拖动环绕，滚轮或双指缩放。':'拖动平移，滚轮或双指缩放。'}可点击天体或下方名称。{flightAllowed?'选中星球后可从当前观看方向进入真实比例轨道，自主调整航向和高度。':''}</p>}
    {current?.environmentRecipe&&<section aria-label="行星类型配方" data-planet-visual-type={current.environmentRecipe.visualType} data-planet-environment-seed={current.environmentRecipe.seed}>
      <h3>{planetTypeLabel(current.environmentRecipe.visualType)}</h3><img src={'/planet-atlas/'+current.environmentRecipe.visualType+'.svg'} alt={'行星类型概念图：'+planetTypeLabel(current.environmentRecipe.visualType)} style={{width:'100%',maxWidth:'240px'}}/>
      <p>稳定环境配方 v{current.environmentRecipe.version} · {current.environmentRecipe.seed}。</p>
      {current.environmentRecipe.visualType!=='temperate-coast'&&<p>当前轨道基础轮廓和通用试飞环境不是该类型的最终实景；真实地貌、云层和城镇将在后续 D1 制作中接入。</p>}
    </section>}
    {assetState==='error'&&<p role="alert">部分本地模型未能加载；相应位置暂以基础轮廓标出。</p>}
    {orbitNavigation&&<section data-testid="v2r-orbit-route-controls" aria-label="正式星图航道">
      <label><input type="checkbox" checked={formalVisible} onChange={e=>setFormalVisible(e.target.checked)}/> 显示正式航道</label>
      <p>双实线箭头表示已确认的知识关系方向；同向跨域关系在远景合并展示，原关系记录不变。</p>
      {formalVisible&&<ul>{orbitRoutes?.rows.map(row=><li key={row.id} data-orbit-route-id={row.id} data-edge-ids={JSON.stringify(row.edgeIds)}>{row.sourceLabel} → {row.targetLabel} · {row.count} 条正式关系</li>)}</ul>}
      {formalVisible&&!orbitRoutes?.rows.length&&<p>当前视角无可显示的跨域正式航道。</p>}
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

