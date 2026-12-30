import {useEffect,useRef,useState} from 'react'
import * as T from 'three'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
import {createC5CognitionCore} from './C5CognitionCore'
import {createC5GalaxyArt} from './C5GalaxyArt'
import {createDeepSpaceBackdrop} from './V2RDeepSpace'
import {createOrbitPlanetPreview,createTransferCraft,canReuseCoastalModel,oldPlanetModelURL,disposeC5Visuals} from './C5OrbitArt'
import {transferRouteLayout} from './C5OrbitalPresentation'
import {projectBodies,type SceneBody} from './V2RSceneModel'
import {globalBodyPosition} from './V2ROrbitRouteModel'
import {makeNavigationLayers,routePoints,type NavigationEndpoint,type LayerKey} from './V2RNavigationLayers'
import type {NavigationSnapshot,NavigationTransition} from './V2RNavigationClient'

export const planetMapPosition=globalBodyPosition
const labels={history:'历史位置（不建关系）',relation:'正式知识航道',free:'自由跃迁（临时）',learning:'学习顺序（临时）'}
export function SpaceTransfer({bodies,snapshot,transition,onArrive,onCancel}:{bodies:readonly SceneBody[],snapshot:NavigationSnapshot,transition:NavigationTransition,onArrive:()=>void,onCancel:()=>void}){
  const canvas=useRef<HTMLCanvasElement>(null),container=useRef<HTMLDivElement>(null)
  const skip=useRef(document.documentElement.dataset.cgReducedMotion==='true')
  const [state,report]=useState<'starting'|'travel'|'ready'|'unavailable'>('starting')
  const [failure,setFailure]=useState<'missing-endpoint'|'webgl-unavailable'|'geometry-blocked'|'context-lost'|undefined>()
  const from=bodies.find(b=>b.id===transition.sourcePlanetId),to=bodies.find(b=>b.id===transition.targetPlanetId)
  const fromPlot=snapshot.plots.find(p=>p.id===transition.sourcePlotId),toPlot=snapshot.plots.find(p=>p.id===transition.targetPlotId)
  const source=planetMapPosition(bodies,transition.sourcePlanetId),destination=planetMapPosition(bodies,transition.targetPlanetId)
  useEffect(()=>{
    setFailure(undefined);if(!source||!destination||!canvas.current||!container.current){setFailure('missing-endpoint');report('unavailable');return}
    const el=canvas.current,host=container.current
    let renderer:T.WebGLRenderer
    try{renderer=new T.WebGLRenderer({canvas:el,antialias:true,powerPreference:'low-power'})}catch{setFailure('webgl-unavailable');report('unavailable');return}
    const scene=new T.Scene();scene.background=new T.Color('#040815')
    const sun=new T.DirectionalLight(0xffecd1,2.1);sun.position.set(-10,14,9)
    scene.add(new T.HemisphereLight(0xd9eaff,0x39445a,1.65),sun)
    const sky=createDeepSpaceBackdrop(false);scene.add(sky)
    const a=new T.Vector3(...source),b=new T.Vector3(...destination),center=a.clone().lerp(b,.5)
    const distance=Math.max(6,a.distanceTo(b));const camera=new T.PerspectiveCamera(48,1,.1,400)
    const endpointA:NavigationEndpoint={position:source,planetId:transition.sourcePlanetId,visualRadius:.59};const endpointB:NavigationEndpoint={position:destination,planetId:transition.targetPlanetId,visualRadius:.59}
    const galaxies=projectBodies(bodies,'').filter(v=>v.role==='galaxy').sort((x,y)=>center.distanceTo(new T.Vector3(...x.xyz))-center.distanceTo(new T.Vector3(...y.xyz))||x.id.localeCompare(y.id)).slice(0,12)
    const layout=transferRouteLayout(bodies,galaxies,transition.sourcePlanetId,transition.targetPlanetId,source,destination)
    const routeLayer:LayerKey=transition.kind==='relation'?'relations':transition.kind==='free'||transition.kind==='history'?'jump':'learning'
    const originId=fromPlot?.knowledgeId??transition.sourcePlanetId,targetId=toPlot?.knowledgeId??transition.targetPlanetId
    const resolve=(id:string)=>id===originId?endpointA:id===targetId?endpointB:undefined
    const layers=makeNavigationLayers({resolve,scale:.48,layout,arrowScale:position=>{
      const depth=Math.max(1,position.clone().sub(camera.position).dot(camera.getWorldDirection(new T.Vector3())))
      return 12*2*Math.tan(T.MathUtils.degToRad(camera.fov*.5))*depth/Math.max(1,host.clientHeight)
    }});scene.add(layers.root)
    if(transition.kind==='relation')layers.setRelations(snapshot.links.filter(e=>e.id===transition.edgeId))
    else if(transition.kind==='free'||transition.kind==='history')layers.setJump({from:originId,to:targetId})
    else if(transition.routeNumber)layers.setLearningTransfer({from:originId,to:targetId,number:transition.routeNumber})
    const route=routePoints(endpointA,endpointB,.48,64,{layout,layer:routeLayer,trim:false});if(!route.length){layers.dispose();disposeC5Visuals(scene);renderer.dispose();setFailure('geometry-blocked');report('unavailable');return}
    const removed:T.Object3D[]=[],sources:T.Group[]=[],drawnArt=new Set<string>(),drawnPlanets=new Set<string>()
    const artUpdates:{update:(seconds:number,reducedMotion?:boolean)=>void}[]=[]
    function trace(root:T.Object3D,id:string,group:Set<string>){root.traverse(n=>{if(n instanceof T.Mesh||n instanceof T.Points)n.onAfterRender=()=>group.add(id)})}
    const core=createC5CognitionCore('far');core.root.scale.setScalar(.38);scene.add(core.root);artUpdates.push(core);trace(core.root,'cognition-core:'+core.root.userData.c5Art,drawnArt)
    for(const galaxy of galaxies){
       const art=createC5GalaxyArt(galaxy.id,galaxy.color,'far');art.root.position.fromArray(galaxy.xyz);art.root.scale.setScalar(.38)
       scene.add(art.root);artUpdates.push(art);trace(art.root,galaxy.id+':'+art.root.userData.c5GalaxyForm,drawnArt)
    }
    const planetSlots=[{id:transition.sourcePlanetId,body:from,position:source},{id:transition.targetPlanetId,body:to,position:destination}].map(slot=>{
      const root=new T.Group();root.position.fromArray(slot.position);root.name='actual-transfer-planet:'+slot.id
      const preview=createOrbitPlanetPreview(slot.body,.54,slot.body?.color);root.add(preview);scene.add(root)
      return {...slot,root,preview}
    })
    const traveler=createTransferCraft();traveler.position.copy(route[0]);scene.add(traveler);trace(traveler,'c5-transit-beacon',drawnArt)
    const wakePath=new T.Line(new T.BufferGeometry().setFromPoints(route),new T.LineBasicMaterial({color:0xf3e7c8,transparent:true,opacity:.43,depthWrite:false}));wakePath.geometry.setDrawRange(0,0);wakePath.name='actual-transfer-trail';scene.add(wakePath)
    let frame=0,disposed=false,contextLost=false,started=0
    function queue(){if(!disposed&&!contextLost&&!frame)frame=requestAnimationFrame(draw)}
    if(planetSlots.some(slot=>canReuseCoastalModel(slot.body)))new GLTFLoader().loadAsync(oldPlanetModelURL).then(({scene:model})=>{
      if(disposed||contextLost){disposeC5Visuals(model);return}sources.push(model)
      model.traverse(n=>{if(/settlement|beacon|harbor|harbour|district|colony|lamps|lightgrid/i.test(n.name))n.visible=false})
      for(const slot of planetSlots.filter(s=>canReuseCoastalModel(s.body))){
         const actual=model.clone(true);actual.scale.setScalar(.118);slot.root.remove(slot.preview);removed.push(slot.preview);slot.root.add(actual)
         trace(actual,slot.id,drawnPlanets)
      }
      queue()
    }).catch(()=>{/* Explicit concept proxy remains when a local asset fails. */})
    const resize=()=>{const box=host.getBoundingClientRect();renderer.setPixelRatio(Math.min(devicePixelRatio||1,1.5));renderer.setSize(Math.max(1,box.width),Math.max(1,box.height),false);camera.aspect=Math.max(1,box.width)/Math.max(1,box.height);camera.updateProjectionMatrix()}
    resize();window.addEventListener('resize',resize);report('travel')
    const duration=1800
    function draw(now:number){frame=0;if(disposed||contextLost)return;if(!started)started=now;const t=skip.current?1:Math.min(1,(now-started)/duration)
      const progress=t*(route.length-1),index=Math.min(route.length-2,Math.floor(progress)),alpha=Math.min(1,progress-index)
      traveler.position.copy(route[index]).lerp(route[index+1],alpha)
      traveler.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),route[index+1].clone().sub(route[index]).normalize())
      const start=Math.max(0,index-18);wakePath.geometry.setDrawRange(start,index-start+2)
      for(const art of artUpdates)art.update(now/1000,skip.current)
      const focus=center.clone().lerp(traveler.position,.22);camera.position.copy(focus).add(new T.Vector3(distance*.25,distance*.85,distance*1.55).multiplyScalar(Math.max(1,1/camera.aspect)));camera.lookAt(focus)
      layers.updateVisualScale();layers.clearDrawn();drawnArt.clear();drawnPlanets.clear();renderer.render(scene,camera);el.dataset.c5ArtDrawn=JSON.stringify([...drawnArt]);el.dataset.drawnActualPlanets=JSON.stringify([...drawnPlanets]);el.dataset.routeDrawn=JSON.stringify(layers.drawn());el.dataset.routeProgress=String(t);el.dataset.routePosition=JSON.stringify(traveler.position.toArray());el.dataset.cameraPosition=JSON.stringify(camera.position.toArray())
      if(t<1)queue();else report('ready')
    }
    const lost=(event:Event)=>{event.preventDefault();contextLost=true;cancelAnimationFrame(frame);frame=0;setFailure('context-lost');report('unavailable')};el.addEventListener('webglcontextlost',lost);queue()
    return()=>{disposed=true;cancelAnimationFrame(frame);el.removeEventListener('webglcontextlost',lost);window.removeEventListener('resize',resize);layers.dispose();disposeC5Visuals(scene,...sources,...removed);renderer.dispose();queueMicrotask(()=>{if(!el.isConnected)renderer.forceContextLoss()})}
  },[transition])
  return <section data-testid="v2r-space-transfer" data-route-kind={transition.kind} data-route-id={transition.edgeId??transition.routeId??transition.historyId??''} data-source-planet={transition.sourcePlanetId} data-target-planet={transition.targetPlanetId} data-source-position={JSON.stringify(source)} data-target-position={JSON.stringify(destination)} data-route-state={state} data-route-error={failure} aria-label="跨域导航">
    <h2>{labels[transition.kind]}</h2><p>{from?.name}{fromPlot?' / '+fromPlot.name:''} → {to?.name}{toPlot?' / '+toPlot.name:''}{transition.routeNumber?' · 学习阶段 '+transition.routeNumber:''}</p>
    <p>{transition.kind==='relation'?'沿已确认的有向关系前往，不创建新关系。':'仅本次导航，不增加或改变正式关系。'}</p>
    <div ref={container} style={{height:'clamp(220px,48vh,520px)',background:'#081223',borderRadius:12}}><canvas ref={canvas} aria-label="实际星球间导航航道" style={{width:'100%',height:'100%',display:'block'}}/></div>
    <p role="status">{state==='ready'?'航道已到达目标星球。':state==='unavailable'?(failure==='geometry-blocked'?'当前投影无法生成无遮挡航道，可继续打开真实目标或返回。':failure==='missing-endpoint'?'当前导航端点无法定位，请返回检查。':'设备无法绘制航道，可继续打开目标星球或返回。'):'沿实际空间航道前往目标…'}</p>
    {state==='travel'&&<button onClick={()=>{skip.current=true}}>跳过动画</button>}<button disabled={state!=='ready'&&state!=='unavailable'} onClick={onArrive}>抵达目标星球</button><button onClick={onCancel}>返回上一处</button>
  </section>
}
