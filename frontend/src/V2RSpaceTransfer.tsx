import {useEffect,useRef,useState} from 'react'
import * as T from 'three'
import {projectBodies,type SceneBody} from './V2RSceneModel'
import {globalBodyPosition} from './V2ROrbitRouteModel'
import {makeNavigationLayers,routePoints,type NavigationEndpoint} from './V2RNavigationLayers'
import type {NavigationSnapshot,NavigationTransition} from './V2RNavigationClient'

export const planetMapPosition=globalBodyPosition
const labels={relation:'正式知识航道',free:'自由跃迁（临时）',learning:'学习顺序（临时）'}
export function SpaceTransfer({bodies,snapshot,transition,onArrive,onCancel}:{bodies:readonly SceneBody[],snapshot:NavigationSnapshot,transition:NavigationTransition,onArrive:()=>void,onCancel:()=>void}){
  const canvas=useRef<HTMLCanvasElement>(null),container=useRef<HTMLDivElement>(null)
  const skip=useRef(document.documentElement.dataset.cgReducedMotion==='true')
  const [state,report]=useState<'starting'|'travel'|'ready'|'unavailable'>('starting')
  const from=bodies.find(b=>b.id===transition.sourcePlanetId),to=bodies.find(b=>b.id===transition.targetPlanetId)
  const fromPlot=snapshot.plots.find(p=>p.id===transition.sourcePlotId),toPlot=snapshot.plots.find(p=>p.id===transition.targetPlotId)
  const source=planetMapPosition(bodies,transition.sourcePlanetId),destination=planetMapPosition(bodies,transition.targetPlanetId)
  useEffect(()=>{
    if(!source||!destination||!canvas.current||!container.current){report('unavailable');return}
    const el=canvas.current,host=container.current
    let renderer:T.WebGLRenderer
    try{renderer=new T.WebGLRenderer({canvas:el,antialias:true,powerPreference:'low-power'})}catch{report('unavailable');return}
    const scene=new T.Scene();scene.background=new T.Color('#081223')
    const a=new T.Vector3(...source),b=new T.Vector3(...destination),center=a.clone().lerp(b,.5)
    const distance=Math.max(6,a.distanceTo(b));const camera=new T.PerspectiveCamera(48,1,.1,400)
    const endpointA:NavigationEndpoint={position:source,planetId:transition.sourcePlanetId};const endpointB:NavigationEndpoint={position:destination,planetId:transition.targetPlanetId}
    const originId=fromPlot?.knowledgeId??transition.sourcePlanetId,targetId=toPlot?.knowledgeId??transition.targetPlanetId
    const resolve=(id:string)=>id===originId?endpointA:id===targetId?endpointB:undefined
    const layers=makeNavigationLayers({resolve,scale:.48});scene.add(layers.root)
    if(transition.kind==='relation')layers.setRelations(snapshot.links.filter(e=>e.id===transition.edgeId))
    else if(transition.kind==='free')layers.setJump({from:originId,to:targetId})
    else if(transition.routeNumber)layers.setLearningTransfer({from:originId,to:targetId,number:transition.routeNumber})
    const route=routePoints(endpointA,endpointB,.48);if(!route.length){layers.dispose();renderer.dispose();report('unavailable');return}
    const objects:T.Mesh[]=[]
    const planetMarker=(position:[number,number,number],color:number,radius:number)=>{const mesh=new T.Mesh(new T.SphereGeometry(radius,20,12),new T.MeshBasicMaterial({color}));mesh.position.fromArray(position);scene.add(mesh);objects.push(mesh);return mesh}
    for(const galaxy of projectBodies(bodies,'').filter(v=>v.role==='galaxy'))planetMarker(galaxy.xyz,0x35445d,.28)
    planetMarker(source,0x9ccde9,.54);planetMarker(destination,0xf7c68b,.54)
    const traveler=planetMarker(source,0xffffff,.23)
    let frame=0,disposed=false,started=0
    const resize=()=>{const box=host.getBoundingClientRect();renderer.setPixelRatio(Math.min(devicePixelRatio||1,1.5));renderer.setSize(Math.max(1,box.width),Math.max(1,box.height),false);camera.aspect=Math.max(1,box.width)/Math.max(1,box.height);camera.updateProjectionMatrix()}
    resize();window.addEventListener('resize',resize);report('travel')
    const duration=1800
    function draw(now:number){if(disposed)return;if(!started)started=now;const t=skip.current?1:Math.min(1,(now-started)/duration)
      const index=Math.min(route.length-1,Math.floor(t*(route.length-1)));traveler.position.copy(route[index]);
      const focus=center.clone().lerp(traveler.position,.22);camera.position.copy(focus).add(new T.Vector3(distance*.25,distance*.85,distance*1.55).multiplyScalar(Math.max(1,1/camera.aspect)));camera.lookAt(focus)
      layers.clearDrawn();renderer.render(scene,camera);el.dataset.routeDrawn=JSON.stringify(layers.drawn());el.dataset.routeProgress=String(t);el.dataset.routePosition=JSON.stringify(traveler.position.toArray());el.dataset.cameraPosition=JSON.stringify(camera.position.toArray())
      if(t<1)frame=requestAnimationFrame(draw);else report('ready')
    }
    const lost=(event:Event)=>{event.preventDefault();cancelAnimationFrame(frame);report('unavailable')};el.addEventListener('webglcontextlost',lost);frame=requestAnimationFrame(draw)
    return()=>{disposed=true;cancelAnimationFrame(frame);el.removeEventListener('webglcontextlost',lost);window.removeEventListener('resize',resize);layers.dispose();for(const mesh of objects){mesh.geometry.dispose();(mesh.material as T.Material).dispose()}renderer.dispose();queueMicrotask(()=>{if(!el.isConnected)renderer.forceContextLoss()})}
  },[transition])
  return <section data-testid="v2r-space-transfer" data-route-kind={transition.kind} data-route-id={transition.edgeId??transition.routeId??''} data-source-planet={transition.sourcePlanetId} data-target-planet={transition.targetPlanetId} data-source-position={JSON.stringify(source)} data-target-position={JSON.stringify(destination)} data-route-state={state} aria-label="跨域导航">
    <h2>{labels[transition.kind]}</h2><p>{from?.name}{fromPlot?' / '+fromPlot.name:''} → {to?.name}{toPlot?' / '+toPlot.name:''}{transition.routeNumber?' · 学习阶段 '+transition.routeNumber:''}</p>
    <p>{transition.kind==='relation'?'沿已确认的有向关系前往，不创建新关系。':'仅本次导航，不增加或改变正式关系。'}</p>
    <div ref={container} style={{height:'clamp(220px,48vh,520px)',background:'#081223',borderRadius:12}}><canvas ref={canvas} aria-label="实际星球间导航航道" style={{width:'100%',height:'100%',display:'block'}}/></div>
    <p role="status">{state==='ready'?'航道已到达目标星球。':state==='unavailable'?'设备无法绘制航道，可继续打开目标星球或返回。':'沿实际空间航道前往目标…'}</p>
    {state==='travel'&&<button onClick={()=>{skip.current=true}}>跳过动画</button>}<button disabled={state!=='ready'&&state!=='unavailable'} onClick={onArrive}>抵达目标星球</button><button onClick={onCancel}>返回上一处</button>
  </section>
}
