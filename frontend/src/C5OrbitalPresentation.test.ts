import {expect,test} from 'vitest'
import * as T from 'three'
import {initialOrbitPose,orbitRouteLayout,placeCelestialLabels} from './C5OrbitalPresentation'
import {routePoints,makeNavigationLayers,type LayerKey,type NavigationEndpoint} from './V2RNavigationLayers'
import {projectBodies,type SceneBody} from './V2RSceneModel'
const a:NavigationEndpoint={position:[-7,5,.12],visualRadius:1.65},b:NavigationEndpoint={position:[7,-5,-.12],visualRadius:1.65}
const core={position:[0,0,0] as const,radius:1.64}
const layout={plane:'xy' as const,obstacles:[core]}
const layers:LayerKey[]=['relations','jump','learning','candidates']
test('four view lanes detour a solid core and remain separate without changing actual source/destination',()=>{
 const original=JSON.stringify([a,b,layout])
 const paths=layers.map(layer=>routePoints(a,b,.35,64,{layout,layer,trim:false}))
 for(const path of paths){
   expect(path.length).toBe(65);expect(path[0].toArray()).toEqual(a.position);expect(path.at(-1)!.toArray()).toEqual(b.position)
   for(const v of path)expect(Math.hypot(v.x,v.y)).toBeGreaterThan(core.radius+.15)
 }
 for(let i=0;i<paths.length;i++)for(let j=0;j<i;j++)expect(paths[i][32].distanceTo(paths[j][32])).toBeGreaterThan(.43)
 const reversed=routePoints(b,a,.35,64,{layout,layer:'relations',trim:false})
 expect(reversed[32].distanceTo(paths[0][32])).toBeGreaterThan(3.3)
 expect(JSON.stringify([a,b,layout])).toBe(original)
 const shown=routePoints(a,b,.35,64,{layout,layer:'relations',trim:true})
 expect(shown[0].distanceTo(new T.Vector3(...a.position))).toBeCloseTo(1.65,3)
 expect(shown.at(-1)!.distanceTo(new T.Vector3(...b.position))).toBeCloseTo(1.65,3)
})
test('orbital XZ keeps real 3D height; visual rails, thin arrows and pixel scaling independent',()=>{
 const from:NavigationEndpoint={position:[-6,.35,5]},to:NavigationEndpoint={position:[6,-.5,-5]}
 const around={plane:'xz' as const,obstacles:[{position:[0,0,0] as const,radius:1.5}]}
 let s=.5
 const routes=makeNavigationLayers({resolve:id=>id==='a'?from:to,layout:around,scale:.35,arrowScale:()=>s})
 routes.setRelations([{id:'real',node:'a',target:'b',kind:'关联'}])
 const rel=routes.root.getObjectByName('relations-navigation-layer')!
 expect(rel.children).toHaveLength(3)
 const left=(rel.children[0] as T.LineSegments).geometry.attributes.position,right=(rel.children[1] as T.LineSegments).geometry.attributes.position
 expect(Math.hypot(left.getX(20)-right.getX(20),left.getZ(20)-right.getZ(20))).toBeGreaterThan(.2)
 routes.updateVisualScale();expect(rel.children[2].scale.x).toBe(.5)
 s=.92;routes.updateVisualScale();expect(rel.children[2].scale.x).toBe(.92)
 const points=routePoints(from,to,.35,64,{layout:around,layer:'relations',trim:false})
 expect(points[0].toArray()).toEqual(from.position);expect(points.at(-1)!.toArray()).toEqual(to.position)
 expect(points.every(p=>Math.hypot(p.x,p.z)>1.65)).toBe(true);routes.dispose()
})
test('initial fit uses real display positions without moving them, and labels avoid their model disks and each other',()=>{
 const bodies:SceneBody[]=[
  {id:'g1',name:'计算机系统',kind:'星系',parent:'',x:25,y:38,color:'#99bbcc'},
  {id:'g2',name:'数学',kind:'星系',parent:'',x:72,y:47,color:'#99bbcc'},
 ]
 const visible=projectBodies(bodies,''),before=JSON.stringify(visible)
 const pose=initialOrbitPose(visible,'',970/614)
 const camera=new T.PerspectiveCamera(46,970/614,.1,320);camera.position.fromArray(pose.position);camera.lookAt(new T.Vector3(...pose.target));camera.updateMatrixWorld()
 for(const v of visible){const projected=new T.Vector3(...v.xyz).project(camera);expect(Math.abs(projected.x)).toBeLessThan(.94);expect(Math.abs(projected.y)).toBeLessThan(.94)}
 expect(orbitRouteLayout(visible,'').obstacles?.map(v=>v.position)).toEqual(visible.map(v=>v.xyz))
 expect(JSON.stringify(visible)).toBe(before)
 const anchors=[{key:'core',x:180,y:160,radius:26,width:80,height:23,priority:0},{key:'g1',x:95,y:154,radius:19,width:85,height:23,priority:2},{key:'g2',x:247,y:145,radius:30,width:95,height:23,priority:2}]
 const beforeLabels=JSON.stringify(anchors),placed=placeCelestialLabels(anchors,370,300)
 expect(placed).toHaveLength(3);expect(placed[0].key).toBe('core')
 for(const p of placed){const a=anchors.find(x=>x.key===p.key)!;expect(p.anchor).toEqual([a.x,a.y]);expect(p.left).toBeGreaterThanOrEqual(5);expect(p.top).toBeGreaterThanOrEqual(5)}
 for(let i=0;i<placed.length;i++)for(let j=0;j<i;j++){const a=placed[i],b=placed[j];expect(a.left>=b.left+b.width||b.left>=a.left+a.width||a.top>=b.top+b.height||b.top>=a.top+a.height).toBe(true)}
 expect(JSON.stringify(anchors)).toBe(beforeLabels)
})
