import {useEffect, useRef, useState, type KeyboardEvent, type PointerEvent} from 'react'
import * as T from 'three'
import type {SceneBody} from './V2RSceneModel'
import {createFlightState, stepFlight, flightPose, type FlightState, type FlightInput} from './V2RFlightModel'
import {makeFlightTerrain, terrainSampler, PLANET_RADIUS} from './V2RFlightTerrain'
import './v2r-flight-scene.css'

type Direction = [number,number,number]
type Props = {planet:SceneBody; onReturn:()=>void; startDirection?:Direction}
type Motion = 'forward'|'back'|'left'|'right'|'down'|'up'|'yawLeft'|'yawRight'|'pitchUp'|'pitchDown'
type Drag = {x:number;y:number}
type Trace = {
  planetId:string; frame:number; position:Direction; quaternion:[number,number,number,number];
  forward:Direction; up:Direction; target:Direction;
  normal:Direction; heading:Direction; pitch:number; elapsed:number; travelMeters:number;
  altitude:number; terrainHeight:number; analyticTerrainHeight:number; clearance:number; radius:number; speed:number;
  cloudAltitudeBand:[number,number]; insideCloudBand:boolean; worldGenerationId:string;
  insideCloud:boolean; cloudDensity:number; cloudInsideCount:number; cloudInstanceIds:number[];
  meshGroundHeight:number; meshClearance:number;
  drawCalls:number; triangles:number; terrainDraws:number; cloudDraws:number;
  renderedAssetIds:string[]; drawingBuffer:[number,number]; paused:boolean;
  input:FlightInput
}
type Runtime = {pause(value:boolean):void; wake():void; release():void; steer(x:number,y:number):void}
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

export function V2RFlightScene({planet,onReturn,startDirection}:Props){
  const [status,setStatus]=useState<'starting'|'webgl2'|'unavailable'|'lost'>('starting')
  const [paused,setPaused]=useState(false)
  const [readout,setReadout]=useState<Trace>()
  const host=useRef<HTMLDivElement>(null),canvas=useRef<HTMLCanvasElement>(null)
  const active=useRef(new Map<string,Motion>())
  const runtime=useRef<Runtime|null>(null)
  const initialDirection=useRef(startDirection)
  const pressed=useRef<{id:number;x:number;y:number}|null>(null)
  const pausedRef=useRef(false)

  function press(source:string,motion:Motion){
    if(pausedRef.current)return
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
      e.preventDefault();e.stopPropagation();onReturn();return
    }
    if(e.altKey||e.metaKey||e.ctrlKey||e.target instanceof HTMLInputElement||e.target instanceof HTMLTextAreaElement)return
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
    let renderer:T.WebGLRenderer
    try{renderer=new T.WebGLRenderer({canvas:element,alpha:false,antialias:true,powerPreference:'low-power'})}
    catch{setStatus('unavailable');return}
    if(typeof WebGL2RenderingContext==='undefined'||!(renderer.getContext() instanceof WebGL2RenderingContext)){
      renderer.dispose();renderer.forceContextLoss();setStatus('unavailable');return
    }
    setStatus('starting');setReadout(undefined);setPaused(false);pausedRef.current=false
    active.current.clear()
    const sample=terrainSampler(planet.id)
    let terrain:ReturnType<typeof makeFlightTerrain>
    try{terrain=makeFlightTerrain(planet.id)}
    catch{renderer.dispose();renderer.forceContextLoss();setStatus('unavailable');return}
    const heightAt=(normal:readonly [number,number,number])=>terrain.collisionHeight(normal)
    const scene=new T.Scene()
    const night=new T.Color('#071021'),day=new T.Color('#667f9b'),background=new T.Color()
    const cloudFog=new T.FogExp2('#d9e5f0',0)
    // Keep the same fog-enabled shader path both inside and outside banks.
    scene.fog=cloudFog
    const camera=new T.PerspectiveCamera(58,1,1,220000)
    const stars=backgroundStars()
    const sun=new T.DirectionalLight(0xffecd4,2.7)
    sun.position.set(90000,110000,60000)
    scene.add(terrain.root,new T.HemisphereLight(0xdcecff,0x53637b,1.75),sun,stars)
    let state:FlightState=createFlightState(planet.id,{normal:initialDirection.current})
    let disposed=false,contextLost=false,dirty=true,rendered=false,frame=0,lastTime=0,lastTrace=-Infinity,drawnFrames=0
    let terrainDraws=0,cloudDraws=0
    const drawnAssets=new Set<string>()
    const assetIds=(terrain.root.userData.assetIds ?? []) as string[]
    terrain.root.traverse(n=>{
      if(!(n instanceof T.Mesh))return
      if(n.name==='continuous-radial-terrain'){
        n.onAfterRender=()=>{terrainDraws++;if(assetIds[0])drawnAssets.add(assetIds[0])}
      }else if(n.name==='curved-cloud-banks'){
        n.onAfterRender=()=>{cloudDraws++;if(assetIds[1])drawnAssets.add(assetIds[1])}
      }
    })
    const drag:Drag={x:0,y:0}
    const oldPosition=new T.Vector3(),actualForward=new T.Vector3(),actualUp=new T.Vector3()
    const buffer=new T.Vector2()
    function hasInput(){return active.current.size>0||!!drag.x||!!drag.y}
    function wake(){
      if(disposed||contextLost||document.hidden||frame)return
      frame=requestAnimationFrame(tick)
    }
    function releaseAll(){
      active.current.clear();drag.x=0;drag.y=0;pressed.current=null;dirty=true;wake()
    }
    function pause(next:boolean){
      if(next){active.current.clear();drag.x=0;drag.y=0}
      dirty=true;lastTime=0;wake()
    }
    runtime.current={wake:()=>{dirty=true;wake()},pause,release:releaseAll,steer:(x,y)=>{
      if(pausedRef.current)return
      drag.x=clamp(drag.x+x/210,-.5,.5)
      drag.y=clamp(drag.y-y/210,-.5,.5)
      wake()
    }}
    function tick(time:number){
      frame=0
      if(disposed||contextLost||document.hidden)return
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
        terrainDraws=0;cloudDraws=0;drawnAssets.clear()
        renderer.render(scene,camera);drawnFrames++
        if(!rendered||time-lastTrace>=85||!motion){
          lastTrace=time
          camera.getWorldDirection(actualForward)
          actualUp.set(0,1,0).applyQuaternion(camera.quaternion)
          renderer.getDrawingBufferSize(buffer)
          const meshGroundHeight=terrain.meshGroundHeight(state.normal)
          const trace:Trace={
            planetId:planet.id,frame:drawnFrames,position:camera.position.toArray(),quaternion:camera.quaternion.toArray(),
            forward:actualForward.toArray(),up:actualUp.toArray(),target:pose.target,
            normal:[...state.normal],heading:[...state.heading],pitch:state.pitch,elapsed:state.elapsed,travelMeters:state.travelMeters,
            altitude,terrainHeight,analyticTerrainHeight:sample(state.normal).groundHeight,
            clearance:altitude-terrainHeight,radius:PLANET_RADIUS,
            cloudAltitudeBand:[430,1000],insideCloudBand:altitude>=430&&altitude<=1000,
            insideCloud:cloud.inside,cloudDensity:cloud.density,cloudInsideCount:cloud.instances,
            cloudInstanceIds:[...cloud.instanceIds],meshGroundHeight,meshClearance:altitude-meshGroundHeight,
            worldGenerationId:'sphere-a8-v2r:'+planet.id,
            speed:rendered&&dt>0?camera.position.distanceTo(oldPosition)/dt:0,
            drawCalls:renderer.info.render.calls,triangles:renderer.info.render.triangles,
            terrainDraws,cloudDraws,renderedAssetIds:[...drawnAssets],
            drawingBuffer:[buffer.x,buffer.y],paused:pausedRef.current,input
          }
          element.dataset.flightPose=JSON.stringify(trace)
          setReadout(trace)
        }
        if(!rendered){rendered=true;setStatus('webgl2')}
      }
      if(hasInput()&&!pausedRef.current)wake()
      else lastTime=0
    }
    function resize(){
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
      disposed=true;cancelAnimationFrame(frame);runtime.current=null;active.current.clear();pressed.current=null
      observer?.disconnect();window.removeEventListener('resize',resize);window.removeEventListener('blur',releaseAll)
      document.removeEventListener('visibilitychange',visibility);element.removeEventListener('webglcontextlost',context)
      terrain.dispose();stars.geometry.dispose();stars.material.dispose();renderer.dispose()
      delete element.dataset.flightPose
      // On removal only; Strict Effects may immediately reuse the same canvas.
      queueMicrotask(()=>{if(!element.isConnected)renderer.forceContextLoss()})
    }
  },[planet.id])

  function pointerDown(e:PointerEvent<HTMLCanvasElement>){
    if(e.button!==0||pausedRef.current)return
    if(pressed.current)return
    e.preventDefault();e.currentTarget.focus({preventScroll:true})
    try{e.currentTarget.setPointerCapture(e.pointerId)}catch{}
    pressed.current={id:e.pointerId,x:e.clientX,y:e.clientY}
  }
  function pointerMove(e:PointerEvent<HTMLCanvasElement>){
    const previous=pressed.current
    if(!previous||previous.id!==e.pointerId)return
    const x=e.clientX-previous.x,y=e.clientY-previous.y
    pressed.current={id:e.pointerId,x:e.clientX,y:e.clientY}
    runtime.current?.steer(x,y)
  }
  function pointerEnd(e:PointerEvent<HTMLCanvasElement>){
    if(pressed.current?.id===e.pointerId)pressed.current=null
  }
  const usable=status==='webgl2'
  const motionDisabled=!usable||paused
  return <section className="v2rf" data-v2r-flight-scene data-world-id={planet.id} data-renderer={status} data-flight-active="true"
    aria-label="星球自由飞行" onKeyDown={keyDown} onKeyUp={keyUp} onBlur={e=>{
      if(!(e.relatedTarget instanceof Node)||!e.currentTarget.contains(e.relatedTarget))runtime.current?.release()
    }}>
    <header className="v2rf-bar">
      <div><h2>{planet.name} · 自由飞行</h2><p>同一球面，从轨道飞往地表</p></div>
      <div className="v2rf-row">
        {usable&&<button type="button" onClick={toggle}>{paused?'继续飞行':'暂停飞行'}</button>}
        <button type="button" onClick={onReturn}>返回轨道视角</button>
      </div>
    </header>
    <div ref={host} className="v2rf-viewport">
      <canvas ref={canvas} data-flight-canvas tabIndex={0} aria-label="实时球面飞行画面"
        onPointerDown={pointerDown} onPointerMove={pointerMove} onPointerUp={pointerEnd}
        onPointerCancel={pointerEnd} onLostPointerCapture={pointerEnd}/>
      {readout&&<div className="v2rf-hud" aria-hidden="true">
        <div><small>离地</small><strong>{formatMeters(readout.clearance)}</strong></div>
        <div><small>海拔</small><strong>{formatMeters(readout.altitude)}</strong></div>
        <div><small>地速与升降合计</small><strong>{formatMeters(readout.speed)}/s</strong></div>
        <span>{readout.insideCloud?'穿行云团中':readout.altitude>12000?'轨道':readout.altitude>1300?'大气上层':readout.insideCloudBand?'云层高度':'地表上空'}</span>
      </div>}
      {paused&&usable&&<div className="v2rf-pause" role="status">飞行已暂停</div>}
    </div>
    {status==='starting'&&<p role="status">正在加载当前星球的球面与大气…</p>}
    {(status==='unavailable'||status==='lost')&&<p role="alert">当前设备无法显示实时飞行。可返回轨道或工作台继续学习。</p>}
    <p className="v2rf-help">键盘：W/S 前后 · A/D 左右平移 · Q/E 下降/上升 · 方向键转向/改变俯仰。拖动画面转向；触屏可长按相应按钮。Esc 返回轨道。</p>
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
  </section>
}

export default V2RFlightScene
