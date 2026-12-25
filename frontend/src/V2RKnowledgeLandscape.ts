import * as T from 'three'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
// Exact approved G0 implementation; archived source remains canonical.
// @ts-expect-error Archived ESM generator has no TypeScript declarations.
import {createBuildingKit} from '../../docs/v2r/evidence/G0-scale/generator/building.mjs'
import {PLANET_RADIUS,terrainSampler} from './V2RFlightTerrain'
export type Recipe={version:number;artRevision?:number;seed:number;archetype:string;style:string;components?:Record<string,number>}
export type LandscapePlot={id:string;knowledgeId:string;planetId:string;regionId:string;cityId:string;districtId:string;x:number;z:number;recipe:Recipe;stage:number;status:'pending'|'unlocked';name:string;scale?:number}
export type LandscapeTarget={knowledgeId:string;buildingId?:string;plotId:string;regionId:string;cityId:string;districtId:string;state:'pending'|'building';normal:[number,number,number];position:[number,number,number]}
type Height=(normal:readonly [number,number,number])=>number
const R=PLANET_RADIUS
const originalPublicAsset=new URL('../../docs/v2r/evidence/A7/celestial/tidal-walk-far.glb',import.meta.url).href

export function plotNormal(x:number,z:number):[number,number,number]{
 const d=Math.hypot(x,z),s=d?Math.sin(d/R)/d:1/R
 return [x*s,Math.cos(d/R),z*s]
}
export function plotCoordinate(x:number,z:number,height:Height){
 const normal=plotNormal(x,z),radial=new T.Vector3(...normal)
 const position=radial.multiplyScalar(R+height(normal)+.18)
 return {normal,position:position.toArray()}
}
function place(group:T.Object3D,x:number,z:number,height:Height){
 const p=plotCoordinate(x,z,height)
 group.position.fromArray(p.position)
 // Parallel transported orientation of tangent chart from +Y; avoids independently
 // random rotations and matches the original A8 chart/planet radius.
 group.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),new T.Vector3(...p.normal))
 return p
}
function disposeModel(root:T.Object3D){
 const g=new Set<T.BufferGeometry>(),m=new Set<T.Material>(),t=new Set<T.Texture>()
 root.traverse(o=>{if(o instanceof T.Mesh){g.add(o.geometry);for(const a of Array.isArray(o.material)?o.material:[o.material])m.add(a)}})
 for(const mat of m)for(const v of Object.values(mat))if(v instanceof T.Texture)t.add(v)
 for(const a of g)a.dispose();for(const a of m)a.dispose();for(const a of t)a.dispose()
}
/** All positions and recipes come from the trusted backend. No DB mutation, note
 * generation, reward, growth nor inferred achievement. Reference IDs are ignored
 * by canonical identity dedup. Asset is original public scenery, not a target. */
export function makeKnowledgeLandscape(planetId:string,plots:readonly LandscapePlot[],heightAt?:Height){
 const sample=terrainSampler(planetId),height=heightAt??((n)=>sample(n).groundHeight)
 const root=new T.Group();root.name='knowledge-landscape:'+planetId;root.userData.planetId=planetId
 root.userData.assetIds=['G0-art-revision-1-2','A7-tidal-walk-far-public']
 const rows=new Map<string,LandscapePlot>(),targets=new Map<string,LandscapeTarget>()
 const occupied=new Set<string>()
 for(const row of plots){
  if(row.planetId!==planetId||rows.has(row.knowledgeId))continue
  if(!Number.isFinite(row.x)||!Number.isFinite(row.z)||Math.hypot(row.x,row.z)>=Math.PI*R*.95)continue
  const slot=row.x+':'+row.z
  if(occupied.has(slot))throw Error('overlapping durable plots')
  occupied.add(slot);rows.set(row.knowledgeId,row)
  targets.set(row.knowledgeId,{knowledgeId:row.knowledgeId,buildingId:row.status==='unlocked'?'building:'+row.knowledgeId:undefined,plotId:row.id,regionId:row.regionId,cityId:row.cityId,districtId:row.districtId,state:row.status==='unlocked'?'building':'pending',...plotCoordinate(row.x,row.z,height)})
 }
 const kit=createBuildingKit(T) as {build:(record:LandscapePlot,options:{lod:string,batchNear:boolean})=>T.Group;dispose:()=>void}
 const markers=new T.Group(),models=new T.Group(),roads=new T.Group(),publicScenery=new T.Group()
 root.add(markers,roads,models,publicScenery)
 markers.name='real-plot-markers';models.name='real-plot-meshes';roads.name='district-streets';publicScenery.name='original-public-environment'
 const roadMaterial=new T.MeshStandardMaterial({color:0x586272,roughness:.9})
 const markerMaterial=new T.MeshBasicMaterial({color:0x6b9fa6,side:T.DoubleSide})
 const accentMaterial=new T.MeshBasicMaterial({color:0xf5cb80,side:T.DoubleSide})
 const markerGeo=new T.RingGeometry(5.8,6.12,4);markerGeo.rotateX(-Math.PI/2);markerGeo.rotateY(Math.PI/4)
 const roadGeo=new T.BoxGeometry(20,.17,2.4)
 const shown=new Map<string,T.Group>()
 let lastCamera:T.Vector3|undefined,disposed=false
 const activeDistricts=new Map<string,{x:number;z:number}>()
 for(const row of rows.values())if(!activeDistricts.has(row.districtId))activeDistricts.set(row.districtId,{x:row.x,z:row.z})
 // Scope bounded runtime instances to the active region; world coordinates stay
 // fixed independently of camera, sort, display name and later neighbors.
 function addRow(row:LandscapePlot,lod:'near'|'mid'|'far'){
  const t=targets.get(row.knowledgeId)!
  const obj=new T.Group();obj.name=row.id;obj.userData.plotId=row.id;obj.userData.target=t;obj.userData.lod=lod
  place(obj,row.x,row.z,height)
  const display={...row,stage:row.status==='unlocked'?Math.max(1,Math.min(4,row.stage)):0}
  // Stages 0–1 are the approved survey / foundation forms; no finished house.
  const body=kit.build(display,{lod,batchNear:true})
  const scale=row.scale??1
  if(!Number.isFinite(scale)||scale<.8||scale>1.2)throw Error('invalid durable visual scale')
  body.scale.setScalar(scale)
  body.userData.style=row.recipe.style
  body.userData.visualScale=scale
  // Original kit applies chosen roof material at stage >=2. A pending survey
  // or unlocked foundation has no roof to paint, so the very same style is
  // represented on actual survey pegs or construction frame, without promoting
  // the stage or adding completed building geometry.
  if(display.stage<2){
   const tint=({jade:0x396e75,copper:0xaf875d,slate:0x38505a} as Record<string,number>)[row.recipe.style]
   body.traverse(node=>{
    if(!(node instanceof T.InstancedMesh)||!Array.isArray(node.userData.roles))return
    if(!node.userData.roles.some((r:string)=>r==='survey'||r==='frame')||!(node.material instanceof T.MeshStandardMaterial))return
    const material=node.material.clone();material.color.setHex(tint);node.material=material;node.userData.privateMaterial=material
   })
  }
  body.name='knowledge-building-kit';obj.add(body)
  const mark=new T.Mesh(markerGeo,t.state==='building'?accentMaterial:markerMaterial)
  mark.name='plot-boundary';mark.position.y=.105;obj.add(mark)
  models.add(obj);shown.set(row.knowledgeId,obj)
 }
 function removeRow(id:string){
  const obj=shown.get(id);if(!obj)return;obj.removeFromParent()
  obj.traverse(n=>{if(n instanceof T.InstancedMesh){n.dispose();(n.userData.privateMaterial as T.Material|undefined)?.dispose()}});shown.delete(id)
 }
 function streets(){
  // Place a short public lane beside each visible durable plot, never over
  // the occupied area or as a knowledge building. Road segments are shared.
  roads.clear()
  for(const id of shown.keys()){
   const row=rows.get(id)!,m=new T.Mesh(roadGeo,roadMaterial)
   const group=new T.Group();place(group,row.x,row.z+10,height);group.add(m);roads.add(group)
  }
 }
 function update(cameraPosition:T.Vector3,force=false){
  if(disposed)return
  const altitude=cameraPosition.length()-R
  if(!force&&lastCamera&&lastCamera.distanceToSquared(cameraPosition)<64*64)return
  lastCamera=cameraPosition.clone()
  // At orbit keep a small scene; at close range use exact detailed meshes.
  const list=[...rows.values()].map(row=>({row,d:cameraPosition.distanceToSquared(new T.Vector3(...targets.get(row.knowledgeId)!.position))}))
   .sort((a,b)=>a.d-b.d||a.row.knowledgeId.localeCompare(b.row.knowledgeId)).slice(0,altitude>9000?18:80)
  const wanted=new Set(list.map(v=>v.row.knowledgeId))
  let changed=false
  for(const id of shown.keys())if(!wanted.has(id)){removeRow(id);changed=true}
  for(const {row,d} of list){
   const lod=d<260*260?'near':d<2000*2000?'mid':'far'
   if(shown.get(row.knowledgeId)?.userData.lod!==lod){removeRow(row.knowledgeId);addRow(row,lod);changed=true}
  }
  if(changed){streets();root.updateMatrixWorld(true)}
 }
 let pendingAsset:Promise<boolean>|undefined
 function loadPublicAsset(){
  if(pendingAsset)return pendingAsset
  // One public amenity at a designated outside-lane coordinate; no scene
  // fixture, authored research knowledge, unlocked building or reward.
  // Place only if a real district exists.
  if(!activeDistricts.size)return Promise.resolve(false)
  pendingAsset=new GLTFLoader().loadAsync(originalPublicAsset).then(({scene})=>{
   if(disposed){disposeModel(scene);return false}
   const x=0,z=35
   // keep all durable knowledge parcels clear
   if([...rows.values()].some(r=>Math.hypot(x-r.x,z-r.z)<12)){disposeModel(scene);return false}
   place(scene,x,z,height);scene.userData.decorativeOnly=true;publicScenery.add(scene);return true
  }).catch(()=>false)
  return pendingAsset
 }
 function coordinates(id:string){
  return targets.get(id)??[...targets.values()].find(t=>t.plotId===id||t.buildingId===id)
 }
 function pick(raycaster:T.Raycaster){
  root.updateMatrixWorld(true)
  // Terrain/foreground occlusion checked by caller via distance; public
  // scenery is never selectable as formal knowledge.
  for(const hit of raycaster.intersectObjects(models.children,true)){
   let object:T.Object3D|null=hit.object
   while(object&&object!==models){const target=object.userData.target as LandscapeTarget|undefined
    if(target){
     const kitRoot=object.getObjectByName('knowledge-building-kit')
     const colors=new Set<string>()
     kitRoot?.traverse(n=>{if(n instanceof T.Mesh){for(const m of Array.isArray(n.material)?n.material:[n.material])if(m instanceof T.MeshStandardMaterial)colors.add(m.color.getHexString())}})
     return {...target,distance:hit.distance,point:hit.point.toArray(),mesh:hit.object.name,instanceId:hit.instanceId,
      geometryWorldScale:kitRoot?.getWorldScale(new T.Vector3()).toArray(),geometryPalette:[...colors].sort(),
      visualStyle:kitRoot?.userData.style as string|undefined}
    }
    object=object.parent
   }
  }
  return undefined
 }
 update(new T.Vector3(0,R+200,0),true)
 return {root,coordinates,pick,update,loadPublicAsset,targets:()=>[...targets.values()],dispose(){
  disposed=true;root.removeFromParent();for(const id of [...shown.keys()])removeRow(id);kit.dispose();roadGeo.dispose();roadMaterial.dispose();markerGeo.dispose();markerMaterial.dispose();accentMaterial.dispose();disposeModel(publicScenery)
 }}
}

