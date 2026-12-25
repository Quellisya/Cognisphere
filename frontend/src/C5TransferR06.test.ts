import {expect,test} from 'vitest'
import {globalBodyPosition,projectFormalRoutes} from './V2ROrbitRouteModel'
import {projectBodies,type SceneBody} from './V2RSceneModel'
import {routePoints,type RouteLayout,type LayerKey} from './V2RNavigationLayers'
import {orbitRouteLayout,transferRouteLayout} from './C5OrbitalPresentation'
import * as T from 'three'
const specs=[['galaxy-test-0','a875588c-3c08-4280-ace2-83af284349c6',24,40,42,60],['galaxy-test-1','c745b569-d506-4c5f-9397-d0ff5cf10e54',68,25,54,42],['galaxy-test-4','583437cd-7dfe-425c-a764-c1de070af04e',82,75,48,55]] as const
const bodies:SceneBody[]=specs.flatMap(([gid,pid,gx,gy,px,py])=>[{id:gid,name:gid,kind:'星系',parent:'',x:gx,y:gy,color:'#88ccff'},{id:pid,name:pid,kind:'天体',celestial:'行星',parent:gid,x:px,y:py,color:'#88ccff'}])
test('R06 exact recorded source and target: parent cloud clearance is not a hard solid docking obstacle',()=>{
 const src=globalBodyPosition(bodies,specs[0][1])!,dest=globalBodyPosition(bodies,specs[2][1])!,dx=dest[0]-src[0],dy=dest[1]-src[1],dz=dest[2]-src[2]
 const galaxies=projectBodies(bodies,'').filter(v=>v.role==='galaxy')
 const previous:RouteLayout={plane:Math.hypot(dx,dy)>=Math.hypot(dx,dz)?'xy':'xz',obstacles:[{position:[0,0,0],radius:.63},...galaxies.map(v=>({position:v.xyz,radius:.83}))]}
 const priorTarget=previous.obstacles!.at(-1)!
 expect(Math.hypot(priorTarget.position[0]-dest[0],priorTarget.position[1]-dest[1])).toBeCloseTo(1.0879956549643486,9)
 expect(Math.hypot(priorTarget.position[0]-dest[0],priorTarget.position[1]-dest[1])).toBeLessThan(.83+.48*.6)
 const original=JSON.stringify([bodies,src,dest])
 const layout=transferRouteLayout(bodies,galaxies,specs[0][1],specs[2][1],src,dest)
 expect(layout.obstacles?.map(o=>o.position)).toEqual([[0,0,0],galaxies.find(g=>g.id===specs[1][0])!.xyz])
 for(const layer of ['relations','jump','learning'] as LayerKey[]){
  const p=routePoints({position:src,visualRadius:.59},{position:dest,visualRadius:.59},.48,64,{layout,layer,trim:false})
  expect(p.length).toBe(65);expect(p[0].toArray()).toEqual(src);expect(p.at(-1)!.toArray()).toEqual(dest)
  expect(p.every(v=>Math.hypot(v.x,v.y)>.63)).toBe(true)
 }
 expect(JSON.stringify([bodies,src,dest])).toBe(original)
})
test('R06 tilted actual local management star projection keeps physical A7 photosphere clear in near/desktop/mobile',()=>{
 const local=projectBodies(bodies,specs[0][0]),layout=orbitRouteLayout(local,specs[0][0])
 expect(layout.obstacles?.find(o=>o.position.every(x=>x===0))?.radius).toBeGreaterThan(2.35)
 const plots=specs.map(([gid,pid],i)=>({knowledgeId:'k'+i,planetId:pid}))
 const model=projectFormalRoutes([{id:'actual-formal',kind:'关联',node:'k0',target:'k2'},{id:'preceding-learning',kind:'关联',node:'k1',target:'k0'}],plots,bodies,specs[0][0])
 const formal=model.edges.find(e=>e.id==='actual-formal')!,preceding=model.edges.find(e=>e.id==='preceding-learning')!
 for(const [edge,layer] of [[formal,'relations'],[preceding,'learning'],[formal,'learning']] as const){
  const a=model.endpoints.get(edge.node)!,b=model.endpoints.get(edge.target)!
  const path=routePoints(a,b,.35,64,{layout,layer,trim:false})
  expect(path.length).toBe(65);expect(path[0].toArray()).toEqual(a.position);expect(path.at(-1)!.toArray()).toEqual(b.position)
  expect(path.every(p=>Math.hypot(p.x,p.z)>2.38)).toBe(true)
  for(const size of [[970,613],[376,320]] as const){
   const [w,h]=size,cam=new T.PerspectiveCamera(46,w/h,.1,320);cam.position.set(4,18,26).normalize().multiplyScalar(13);cam.lookAt(0,0,0);cam.updateMatrixWorld()
   const starRadius=2.04 / Math.sqrt(13*13-2.04*2.04) * (h/2)/Math.tan(T.MathUtils.degToRad(23))
   const clear=(point:T.Vector3)=>{const ndc=point.clone().project(cam);return Math.hypot(ndc.x*w/2,ndc.y*h/2)}
   expect(Math.min(...path.map(clear))).toBeGreaterThan(starRadius+1)
  }
 }
})
