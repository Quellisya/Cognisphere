import * as T from 'three'
export type NavigationEndpoint={position:readonly [number,number,number];normal?:readonly [number,number,number];planetId?:string;portal?:boolean;label?:string}
export type NavigationEdge={id?:string;node:string;target:string;kind:string;status?:string;state?:string}
type LayerKey='relations'|'jump'|'learning'
type LayerVisibility=Partial<Record<LayerKey,boolean>>
type Resolver=(id:string)=>NavigationEndpoint|undefined
type Jump={from:string;to:string}
export const LEGENDS={
 relations:{label:'正式知识航道',pattern:'双实线 →',color:0xf4cca0},
 jump:{label:'自由跃迁（临时）',pattern:'短虚线 ➤',color:0x9bb8fd},
 learning:{label:'学习顺序',pattern:'长虚线 01',color:0xdaf9dc},
} as const
const inactive=new Set(['invalid','pending','candidate','review','revoked','待复核','失效','待证','候选','未确认'])
export function isFormal(edge:NavigationEdge){
 return !!edge.id&&edge.node!==edge.target&&edge.kind!=='投影'&&!inactive.has(edge.status??'')&&!inactive.has(edge.state??'')
}
function vec(a:readonly [number,number,number]){return new T.Vector3(...a)}
function valid(n:NavigationEndpoint|undefined):n is NavigationEndpoint{
 return !!n&&n.position.length===3&&n.position.every(Number.isFinite)
}
function normalAt(a:NavigationEndpoint,b:NavigationEndpoint,t:number){
 const v=a.normal&&b.normal?vec(a.normal).lerp(vec(b.normal),t):new T.Vector3(0,1,0)
 if(v.lengthSq()<1e-8)v.set(0,1,0)
 return v.normalize()
}
/** Shared route geometry. Spherical endpoints with normals stay above the very
 * same physical planet, while galaxy-map endpoints use their display space. */
export function routePoints(a:NavigationEndpoint,b:NavigationEndpoint,scale=1,steps=64){
 const start=vec(a.position),end=vec(b.position),distance=start.distanceTo(end)
 if(!Number.isFinite(distance)||distance<scale*.01)return []
 const lift=Math.min(60*scale,Math.max(2.6*scale,distance*.085))
 const sphere=!!(a.normal&&b.normal&&start.length()>1000&&end.length()>1000&&(!a.planetId||!b.planetId||a.planetId===b.planetId))
 const points:T.Vector3[]=[]
 for(let i=0;i<=steps;i++){
  const t=i/steps,p=start.clone().lerp(end,t),up=normalAt(a,b,t)
  if(sphere&&p.lengthSq()>1e-9)p.normalize().multiplyScalar(T.MathUtils.lerp(start.length(),end.length(),t))
  p.addScaledVector(up,scale*.8+Math.sin(t*Math.PI)*lift)
  points.push(p)
 }
 return points
}
const segmentKeys:Record<string,string>={'0':'abcdef','1':'bc','2':'abged','3':'abgcd','4':'fgbc','5':'afgcd','6':'afgecd','7':'abc','8':'abcdefg','9':'abfgcd'}
const digitLines:Record<string,[number,number,number,number]>={a:[0,1,1,1],b:[1,1,1,.5],c:[1,.5,1,0],d:[1,0,0,0],e:[0,0,0,.5],f:[0,.5,0,1],g:[0,.5,1,.5]}
function digits(n:number,scale:number){
 const rows:number[]=[],str=String(n).padStart(2,'0')
 Array.from(str).forEach((d,i)=>{for(const k of segmentKeys[d]){const [x,y,u,v]=digitLines[k]
  rows.push((x+i*1.3-str.length*.65)*scale,y*scale,0,(u+i*1.3-str.length*.65)*scale,v*scale,0)}})
 return new T.BufferGeometry().setAttribute('position',new T.Float32BufferAttribute(rows,3))
}
export function makeNavigationLayers({resolve,scale=1}:{resolve:Resolver;scale?:number}){
 if(!Number.isFinite(scale)||scale<=0)throw Error('invalid navigation scale')
 const root=new T.Group();root.name='navigation-layers-read-only'
 const groups:Record<LayerKey,T.Group>={relations:new T.Group(),jump:new T.Group(),learning:new T.Group()}
 const visible:Record<LayerKey,boolean>={relations:true,jump:true,learning:true}
 const rendered:Record<LayerKey,Set<string>>={relations:new Set(),jump:new Set(),learning:new Set()}
 const materials=Object.fromEntries(Object.entries(LEGENDS).map(([k,l])=>[k,new T.LineBasicMaterial({color:l.color,depthTest:true,transparent:true,opacity:.98})])) as Record<LayerKey,T.LineBasicMaterial>
 const filled=Object.fromEntries(Object.entries(LEGENDS).map(([k,l])=>[k,new T.MeshBasicMaterial({color:l.color})])) as Record<LayerKey,T.MeshBasicMaterial>
 for(const key of Object.keys(groups) as LayerKey[]){groups[key].name=key+'-navigation-layer';root.add(groups[key])}
 function clear(key:LayerKey){const g=groups[key];g.traverse(n=>{if(n instanceof T.Line||n instanceof T.Mesh)n.geometry.dispose()});g.clear();rendered[key].clear()}
 function track(obj:T.Object3D,key:LayerKey,id:string){
  obj.userData.navigationId=id;obj.userData.navigationLayer=key
  obj.onAfterRender=()=>{if(groups[key].visible)rendered[key].add(id)}
 }
 function lines(points:T.Vector3[],key:LayerKey,id:string,dashed=false){
  if(points.length<2)return
  const p:T.Vector3[]=[]
  for(let i=0;i<points.length-1;i++){
   const active=!dashed||(key==='jump'?i%4<2:i%10<7)
   if(active)p.push(points[i],points[i+1])
  }
  const line=new T.LineSegments(new T.BufferGeometry().setFromPoints(p),materials[key])
  track(line,key,id);groups[key].add(line)
 }
 function arrow(points:T.Vector3[],key:LayerKey,id:string){
  const i=Math.max(2,Math.floor(points.length*.78)),p=points[i],forward=p.clone().sub(points[i-2]).normalize()
  const cone=new T.Mesh(new T.ConeGeometry(scale*.58,scale*1.7,6),filled[key])
  cone.position.copy(p);cone.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),forward)
  track(cone,key,id);groups[key].add(cone)
 }
 function portal(endpoint:NavigationEndpoint,key:LayerKey,id:string){
  if(!endpoint.portal)return
  // Off-world marker is explicitly a gateway, never a building or a fake target
  // on the origin planet. It receives no knowledge pick ID.
  const marker=new T.Mesh(new T.OctahedronGeometry(scale*1.8),filled[key]);marker.position.fromArray(endpoint.position)
  marker.name='off-world-navigation-portal';marker.userData.portal=true;marker.userData.label=endpoint.label??'跨域入口'
  track(marker,key,id);groups[key].add(marker)
 }
 function addRoute(key:LayerKey,id:string,a:NavigationEndpoint,b:NavigationEndpoint){
  const p=routePoints(a,b,scale)
  if(p.length<2)return
  if(key==='relations'){
   // A visible double line is distinguishable even without color.
   const offsets=(sign:number)=>p.map((v,i)=>{
    const tangent=p[Math.min(i+1,p.length-1)].clone().sub(p[Math.max(i-1,0)])
    const side=tangent.cross(normalAt(a,b,i/(p.length-1))).normalize()
    if(side.lengthSq()<1e-6)side.set(1,0,0)
    return v.clone().addScaledVector(side,sign*scale*.32)
   })
   lines(offsets(1),key,id);lines(offsets(-1),key,id)
  }else lines(p,key,id,true)
  arrow(p,key,id);portal(a,key,id);portal(b,key,id)
 }
 function setRelations(edges:readonly NavigationEdge[]){
  clear('relations');const seen=new Set<string>()
  for(const edge of edges){
   if(!isFormal(edge)||seen.has(edge.id!))continue
   const a=resolve(edge.node),b=resolve(edge.target)
   if(!valid(a)||!valid(b))continue
   seen.add(edge.id!);addRoute('relations',edge.id!,a,b)
  }
 }
 function setJump(route:Jump|null){
  clear('jump');if(!route||route.from===route.to)return
  const a=resolve(route.from),b=resolve(route.to)
  if(valid(a)&&valid(b))addRoute('jump','jump:'+route.from+'→'+route.to,a,b)
 }
 function setLearning(ids:readonly (string|{id:string;number:number})[]){
  clear('learning')
  const steps=ids.map((entry,i)=>typeof entry==='string'?{id:entry,number:i+1}:entry)
  const seen=new Set<number>()
  for(let i=0;i<steps.length;i++){
   const step=steps[i],n=step.number
   if(!Number.isInteger(n)||n<1||seen.has(n))continue
   seen.add(n)
   const a=resolve(step.id);if(!valid(a))continue
   const id='learning:'+n+':'+step.id
   const mark=new T.LineSegments(digits(n,scale*.8),materials.learning)
   mark.position.fromArray(a.position);mark.position.addScaledVector(a.normal?vec(a.normal).normalize():new T.Vector3(0,1,0),scale*2.8)
   // Upright in the local frame for both map and planetary route; no text
   // texture/download needed. Preserve actual backend ordinal and missing gaps.
   if(a.normal)mark.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),vec(a.normal).normalize())
   mark.name='learning-ordinal:'+String(n);mark.userData.ordinal=n
   track(mark,'learning',id);groups.learning.add(mark)
   const next=steps[i+1],b=next?.number===n+1?resolve(next.id):undefined
   if(valid(b)&&step.id!==next.id)addRoute('learning',id,a,b)
  }
 }
 /** Explicit travel to one actual learning stage, preserving its saved ordinal even
  * if the current location is not the preceding plan stage. */
 function setLearningTransfer(route:{from:string;to:string;number:number}){
  clear('learning')
  if(!Number.isInteger(route.number)||route.number<1)return
  const a=resolve(route.from),b=resolve(route.to)
  if(!valid(a)||!valid(b))return
  const id='learning:'+route.number+':'+route.to
  if(route.from!==route.to)addRoute('learning',id,a,b)
  const mark=new T.LineSegments(digits(route.number,scale*.8),materials.learning)
  mark.position.fromArray(b.position);mark.position.addScaledVector(b.normal?vec(b.normal).normalize():new T.Vector3(0,1,0),scale*2.8)
  if(b.normal)mark.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),vec(b.normal).normalize())
  mark.name='learning-ordinal:'+String(route.number);mark.userData.ordinal=route.number
  track(mark,'learning',id);groups.learning.add(mark)
 }
 function setVisible(next:LayerVisibility){for(const key of Object.keys(groups) as LayerKey[])if(typeof next[key]==='boolean'){visible[key]=next[key]!;groups[key].visible=visible[key];if(!visible[key])rendered[key].clear()}}
 return {root,setRelations,setJump,setLearning,setLearningTransfer,setVisible,clearDrawn(){for(const ids of Object.values(rendered))ids.clear()},
 drawn(){return {relations:[...rendered.relations],jump:[...rendered.jump],learning:[...rendered.learning]}},
 dispose(){for(const key of Object.keys(groups) as LayerKey[]){clear(key);materials[key].dispose();filled[key].dispose()}root.removeFromParent()}}
}

