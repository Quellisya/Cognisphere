import {useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent} from 'react'
import * as T from 'three'
import type {SceneBody} from './V2RSceneModel'
import {createFlightState, stepFlight, flightPose, type FlightState, type FlightInput, type HeightSampler} from './V2RFlightModel'
import {makeFlightTerrain, terrainSampler, PLANET_RADIUS} from './V2RFlightTerrain'
import {makeKnowledgeLandscape, type LandscapePlot, type LandscapeTarget} from './V2RKnowledgeLandscape'
import {copyFlight, locateFeature, lookAtFeature} from './V2RFeatureFlight'
import './v2r-flight-scene.css'

type Direction = [number,number,number]
export type FlightLink = {id?:string;node:string;target:string;kind:string;status?:string;state?:string}
type Plot=LandscapePlot & {noteId?:string;sourceNoteId?:string;sourceMissing?:boolean;noteIds?:string[]}
type Props = {planet:SceneBody; onReturn:()=>void; startDirection?:Direction;
  workspacePath?:string; token?:string; plots?:readonly Plot[]; links?:readonly FlightLink[];
  plotRevision?:string|number; initialPlotId?:string; onAdjustPlot?:(plotId:string)=>void}
type PlotPick = LandscapeTarget & {
  distance:number;point:Direction;mesh:string;instanceId?:number;
  geometryWorldScale?:Direction;geometryPalette:string[];visualStyle?:string
}
type FlightVisit = {pose:FlightState; selectedId:string; source:'ray'|'locate'|''}
type LocalNote = {id:string;source:string;body:string}
type GroupKind='regionId'|'cityId'|'districtId'
const EMPTY_PLOTS:readonly Plot[]=[]
const EMPTY_LINKS:readonly FlightLink[]=[]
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
  selectedPlotId:string; relatedPlotIds:string[]; renderedPlotIds:string[]; landscapeDraws:number;
  drawnRelationIds:string[]; relationshipDraws:number; landscapeRevision?:string|number;
  input:FlightInput
}
type Runtime = {
  pause(value:boolean):void; wake():void; release():void; steer(x:number,y:number):void
  snapshot():FlightState; restore(pose:FlightState):void; suspend(value:boolean):void
  setLandscape(plots:readonly LandscapePlot[]):void; highlight(id:string):void
  focusPlot(id:string,locate:boolean):boolean; focusGroup(kind:GroupKind,id:string):boolean
  pick(x:number,y:number):PlotPick|undefined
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
export function refreshLandscapeAtPose(rows:readonly LandscapePlot[],pose:FlightState,heightAt:HeightSampler){
  const landscape=makeKnowledgeLandscape(pose.planetId,rows,heightAt)
  try{
    landscape.update(new T.Vector3(...flightPose(pose).position),true)
    return landscape
  }catch(error){landscape.dispose();throw error}
}

export function V2RFlightScene({planet,onReturn,startDirection,workspacePath,plots=EMPTY_PLOTS,links=EMPTY_LINKS,
  plotRevision,initialPlotId,onAdjustPlot}:Props){
  const [status,setStatus]=useState<'starting'|'webgl2'|'unavailable'|'lost'>('starting')
  const [paused,setPaused]=useState(false)
  const [readout,setReadout]=useState<Trace>()
  const host=useRef<HTMLDivElement>(null),canvas=useRef<HTMLCanvasElement>(null)
  const active=useRef(new Map<string,Motion>())
  const runtime=useRef<Runtime|null>(null)
  const initialDirection=useRef(startDirection)
  const pressed=useRef<{id:number;x:number;y:number;distance:number}|null>(null)
  const pausedRef=useRef(false)
  const [selectedId,setSelectedId]=useState('')
  const [selectionSource,setSelectionSource]=useState<'ray'|'locate'|''>('')
  const selectedRef=useRef(''),sourceRef=useRef<'ray'|'locate'|''>('')
  const [history,setHistory]=useState<FlightVisit[]>([])
  const [landError,setLandError]=useState(false)
  const [reading,setReading]=useState(false),readingRef=useRef(false)
  const [note,setNote]=useState<LocalNote>(),[noteFailed,setNoteFailed]=useState(false)
  const [regionFilter,setRegionFilter]=useState(''),[cityFilter,setCityFilter]=useState('')
  const [query,setQuery]=useState(''),[page,setPage]=useState(0)
  const readerHeading=useRef<HTMLHeadingElement>(null),readButton=useRef<HTMLButtonElement>(null)
  const actualPlots=useMemo(()=>plots.filter(p=>p.planetId===planet.id),[plots,planet.id])
  const plotsRef=useRef(actualPlots),linksRef=useRef(links),revisionRef=useRef(plotRevision)
  plotsRef.current=actualPlots;linksRef.current=links;revisionRef.current=plotRevision
  const selected=actualPlots.find(p=>p.id===selectedId)
  const related=useMemo(()=>oneHopPlots(selectedId,actualPlots,links),[selectedId,actualPlots,links])
  const regions=useMemo(()=>[...new Set(actualPlots.map(p=>p.regionId))],[actualPlots])
  const cities=useMemo(()=>[...new Set(actualPlots.filter(p=>!regionFilter||p.regionId===regionFilter).map(p=>p.cityId))],[actualPlots,regionFilter])
  const districtIds=useMemo(()=>[...new Set(actualPlots.filter(p=>(!regionFilter||p.regionId===regionFilter)&&(!cityFilter||p.cityId===cityFilter)).map(p=>p.districtId))],[actualPlots,regionFilter,cityFilter])
  const [districtFilter,setDistrictFilter]=useState('')
  const filtered=useMemo(()=>actualPlots.filter(p=>(!regionFilter||p.regionId===regionFilter)&&(!cityFilter||p.cityId===cityFilter)&&(!districtFilter||p.districtId===districtFilter)&&(!query||p.name.toLowerCase().includes(query.trim().toLowerCase()))),[actualPlots,regionFilter,cityFilter,districtFilter,query])
  const visiblePage=Math.min(page,Math.max(0,Math.ceil(filtered.length/24)-1))
  const suggested=actualPlots.find(p=>p.id===initialPlotId||p.knowledgeId===initialPlotId)

  useEffect(()=>{
    runtime.current?.setLandscape(actualPlots)
    if(selectedRef.current&&!actualPlots.some(p=>p.id===selectedRef.current)){
      selectedRef.current='';setSelectedId('');sourceRef.current='';setSelectionSource('')
    }
  },[actualPlots,plotRevision])
  useEffect(()=>{runtime.current?.highlight(selectedRef.current)},[links])
  useEffect(()=>{
    const controller=new AbortController()
    setNote(undefined);setNoteFailed(false)
    if(!workspacePath||!selected?.noteId||selected.sourceMissing){if(selected)setNoteFailed(true);return}
    const args=new URLSearchParams({path:workspacePath,entityId:selected.noteId!})
    fetch('/api/v2/neighborhood?'+args,{signal:controller.signal,cache:'no-store'})
      .then(async response=>{if(!response.ok)throw Error();return response.json()})
      .then(data=>{
        if(controller.signal.aborted)return
        const original=data.entityId===selected.noteId&&Array.isArray(data.notes)
          ?data.notes.find((n:LocalNote)=>n.id===selected.noteId):undefined
        if(!original||typeof original.body!=='string')throw Error()
        setNote(original)
      }).catch(()=>{if(!controller.signal.aborted)setNoteFailed(true)})
    return ()=>controller.abort()
  },[workspacePath,selected?.noteId,selected?.sourceMissing,plotRevision])
  useEffect(()=>{if(reading)readerHeading.current?.focus({preventScroll:true})},[reading])

  function selectPlot(id:string,source:'ray'|'locate'){
    const rt=runtime.current
    if(!rt)return
    const prior=rt.snapshot()
    if(!rt.focusPlot(id,source==='locate'))return
    setHistory(h=>[...h,{pose:prior,selectedId:selectedRef.current,source:sourceRef.current}])
    selectedRef.current=id;sourceRef.current=source;setSelectedId(id);setSelectionSource(source)
    rt.highlight(id)
  }
  function locateGroup(kind:GroupKind,id:string){
    const rt=runtime.current
    if(!rt||!id)return
    const prior=rt.snapshot()
    if(!rt.focusGroup(kind,id))return
    setHistory(h=>[...h,{pose:prior,selectedId:selectedRef.current,source:sourceRef.current}])
    selectedRef.current='';sourceRef.current='';setSelectedId('');setSelectionSource('')
    rt.highlight('')
  }
  function backPosition(){
    const last=history.at(-1)
    if(!last||!runtime.current)return
    const id=actualPlots.some(p=>p.id===last.selectedId)?last.selectedId:''
    runtime.current.restore(last.pose)
    selectedRef.current=id;sourceRef.current=id?last.source:'';setSelectedId(id);setSelectionSource(sourceRef.current)
    runtime.current.highlight(id);setHistory(history.slice(0,-1))
  }
  function closeDetail(){
    selectedRef.current='';sourceRef.current='';setSelectedId('');setSelectionSource('');runtime.current?.highlight('')
  }
  function startReading(){
    if(!note||note.id!==selected?.noteId)return
    readingRef.current=true;runtime.current?.suspend(true);setReading(true)
  }
  function closeReading(){
    setReading(false)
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
      e.preventDefault();e.stopPropagation();if(readingRef.current)closeReading();else if(selectedRef.current)closeDetail();else if(history.length)backPosition();else onReturn();return
    }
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
    let terrainDraws=0,cloudDraws=0,landscapeDraws=0,relationshipDraws=0
    const drawnAssets=new Set<string>(),drawnPlots=new Set<string>(),drawnRelations=new Set<string>()
    const assetIds=(terrain.root.userData.assetIds ?? []) as string[]
    terrain.root.traverse(n=>{
      if(!(n instanceof T.Mesh))return
      if(n.name==='continuous-radial-terrain'){
        n.onAfterRender=()=>{terrainDraws++;if(assetIds[0])drawnAssets.add(assetIds[0])}
      }else if(n.name==='curved-cloud-banks'){
        n.onAfterRender=()=>{cloudDraws++;if(assetIds[1])drawnAssets.add(assetIds[1])}
      }
    })
    let landscape:ReturnType<typeof makeKnowledgeLandscape>|undefined
    let targetIndex=new Map<string,LandscapeTarget>(),highlightedIds:string[]=[]
    const routeOverlay=new T.Group();routeOverlay.name='confirmed-local-relationship-overlay';scene.add(routeOverlay)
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
        let plotId:string|undefined,decorative=false
        while(parent&&parent!==landscape!.root){
          if(parent.userData.plotId)plotId=parent.userData.plotId
          if(parent.userData.decorativeOnly)decorative=true
          parent=parent.parent
        }
        mesh.onAfterRender=()=>{
          landscapeDraws++
          if(plotId){drawnPlots.add(plotId);if(mesh.name!=='plot-boundary')drawnAssets.add('G0-art-revision-1-2')}
          if(decorative)drawnAssets.add('A7-tidal-walk-far-public')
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
        for(const row of neighbors.slice(0,64)){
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
      dirty=true;wake()
    }
    function setLandscape(rows:readonly LandscapePlot[]){
      landscape?.dispose();landscape=undefined;targetIndex.clear();lastLandscapeInspection=undefined;delete element.dataset.lastPlotPick
      try{
        setLandError(false)
        if(rows.length){
          landscape=refreshLandscapeAtPose(rows,state,heightAt)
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
    function focusGroup(kind:GroupKind,id:string){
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
      const blockers=[terrainMesh,...landscape.root.children.filter(n=>n.name==='district-streets'||n.name==='original-public-environment')].filter((o):o is T.Object3D=>!!o)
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
      if(disposed||contextLost||document.hidden||readingRef.current||frame)return
      frame=requestAnimationFrame(tick)
    }
    function releaseAll(){
      active.current.clear();drag.x=0;drag.y=0;pressed.current=null;dirty=true;wake()
    }
    function pause(next:boolean){
      if(next){active.current.clear();drag.x=0;drag.y=0}
      dirty=true;lastTime=0;wake()
    }
    runtime.current={wake:()=>{dirty=true;wake()},pause,release:releaseAll,
      snapshot:()=>copyFlight(state),restore:(pose)=>{releaseAll();state=copyFlight(pose);lastTime=0;dirty=true;wake()},
      suspend:(value)=>{if(frame)cancelAnimationFrame(frame);frame=0;releaseAll();lastTime=0;if(!value)resize()},
      setLandscape,highlight,focusPlot,focusGroup,pick,steer:(x,y)=>{
      if(pausedRef.current||readingRef.current)return
      drag.x=clamp(drag.x+x/210,-.5,.5)
      drag.y=clamp(drag.y-y/210,-.5,.5)
      wake()
    }}
    setLandscape(plotsRef.current)
    function tick(time:number){
      frame=0
      if(disposed||contextLost||document.hidden||readingRef.current)return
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
        if(landscape){
          landscape.update(camera.position)
          if(!lastLandscapeInspection||lastLandscapeInspection.distanceToSquared(camera.position)>=64*64){
            traceLandscape();lastLandscapeInspection=camera.position.clone()
          }
        }
        terrainDraws=0;cloudDraws=0;landscapeDraws=0;relationshipDraws=0;drawnAssets.clear();drawnPlots.clear();drawnRelations.clear()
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
            selectedPlotId:selectedRef.current,relatedPlotIds:[...highlightedIds],
            renderedPlotIds:[...drawnPlots],landscapeDraws,drawnRelationIds:[...drawnRelations],relationshipDraws,landscapeRevision:revisionRef.current,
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
      disposed=true;cancelAnimationFrame(frame);runtime.current=null;active.current.clear();pressed.current=null
      observer?.disconnect();window.removeEventListener('resize',resize);window.removeEventListener('blur',releaseAll)
      document.removeEventListener('visibilitychange',visibility);element.removeEventListener('webglcontextlost',context)
      clearOverlay();highlightedIds=[];landscape?.dispose();terrain.dispose();stars.geometry.dispose();stars.material.dispose();renderer.dispose()
      delete element.dataset.flightPose;delete element.dataset.lastPlotPick;delete element.dataset.plotScreenPoints
      // On removal only; Strict Effects may immediately reuse the same canvas.
      queueMicrotask(()=>{if(!element.isConnected)renderer.forceContextLoss()})
    }
  },[planet.id])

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
  const motionDisabled=!usable||paused
  return <section className="v2rf" data-v2r-flight-scene data-world-id={planet.id} data-renderer={status} data-flight-active="true" data-reading={reading} data-selected-plot-id={selectedId}
    aria-label="星球自由飞行" onKeyDown={keyDown} onKeyUp={keyUp} onBlur={e=>{
      if(!(e.relatedTarget instanceof Node)||!e.currentTarget.contains(e.relatedTarget))runtime.current?.release()
    }}>
    <div hidden={reading} className="v2rf-live">
    <header className="v2rf-bar">
      <div><h2>{planet.name} · 自由飞行</h2><p>同一球面，从轨道飞往地表</p></div>
      <div className="v2rf-row">
        {history.length>0&&<button type="button" onClick={backPosition}>返回上一位置</button>}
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
    {workspacePath&&<section className="v2rf-settlement" data-v2r-settlement-index aria-label="真实知识聚落">
      <h3>知识聚落索引</h3>
      <p>{actualPlots.length} 个已放置知识地块，{regions.length} 个地区，{new Set(actualPlots.map(p=>p.cityId)).size} 个城市。仅显示当前星球的真实记录。</p>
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
        <p>{selected.status==='pending'?'待建地块：尚未经独立核验解锁。':'已解锁建设：当前阶段 '+selected.stage+'，不等于已全部完工。'}</p>
        <p>固定坐标：{selected.x}, {selected.z} 米</p>
        <p>{selectionSource==='ray'?'实际模型点击选择':'主动定位选择'}</p>
        {related.length>0&&<div className="v2rf-related">
          <strong>当前星球的已有相关知识</strong>
          <p>青色光路为已有一阶关系的只读显示，不创建关系或改变位置。</p>
          {related.length>64&&<p>共 {related.length} 个相关地块，近景光路与快捷入口最多展示 64 个。</p>}
          {related.slice(0,64).map(row=><button key={row.id} type="button" onClick={()=>selectPlot(row.id,'locate')}>{row.name}</button>)}
        </div>}
        {noteFailed?<p role="alert">原笔记已失效或无法读取，请检查工作区。</p>
          : note&&note.id===selected.noteId?<div className="v2rf-note-preview">
            <strong>原始笔记</strong><p>来源 · {note.source||'本地未注明'}</p>
            <pre>{note.body.slice(0,1500)}{note.body.length>1500?'…':''}</pre>
            <button ref={readButton} type="button" onClick={startReading}>专注阅读</button>
          </div>:<p role="status">正在读取原笔记…</p>}
        {onAdjustPlot&&<button type="button" onClick={()=>onAdjustPlot(selected.id)}>调整地块位置</button>}
      </aside>}
    </section>}
    </div>
    {reading&&<article className="v2rf-reader" data-v2r-flight-reader data-note-id={note?.id}
      aria-labelledby="v2rf-reader-title">
      <button type="button" onClick={closeReading}>返回建筑详情</button>
      <h2 ref={readerHeading} id="v2rf-reader-title" tabIndex={-1}>{selected?.name||'原始笔记'}</h2>
      {note&&note.id===selected?.noteId?<><p>来源 · {note.source||'本地未注明'}</p><pre>{note.body}</pre></>
        :<p role="alert">原笔记已失效或无法读取。</p>}
      <p>专注阅读期间不推进飞行，退出恢复原来的视角与选择。</p>
    </article>}
  </section>
}

export default V2RFlightScene
