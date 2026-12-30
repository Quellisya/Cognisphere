import {waterfrontPlan,type WaterSample} from './D1Waterfront'
import {townPlan,createTownRenderer} from './D1Town'
import * as T from 'three'
import {makeE7DecorationScene,disposeE7DecorationScene,type E7DecorationAppearance} from './E7DecorationScene'
import {mergeGeometries} from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
// Exact approved G0 implementation; archived source remains canonical.
// @ts-expect-error Archived ESM generator has no TypeScript declarations.
import {createBuildingKit} from '../../docs/v2r/evidence/G0-scale/generator/building.mjs'
import {PLANET_RADIUS,terrainSampler} from './V2RFlightTerrain'
export type Recipe={version:number;artRevision?:number;seed:number;archetype:string;style:string;components?:Record<string,number>}
export type LandscapePlot={id:string;knowledgeId:string;planetId:string;regionId:string;cityId:string;districtId:string;x:number;z:number;recipe:Recipe;stage:number;status:'pending'|'unlocked';name:string;scale?:number;decorations?:E7DecorationAppearance[]}
export type LandscapeTarget={knowledgeId:string;buildingId?:string;plotId:string;regionId:string;cityId:string;districtId:string;state:'pending'|'building';normal:[number,number,number];position:[number,number,number]}
type Height=(normal:readonly [number,number,number])=>number
const R=PLANET_RADIUS
const originalPublicAsset=new URL('../../docs/v2r/evidence/A7/celestial/tidal-walk-far.glb',import.meta.url).href

const detailedPublicAsset=new URL('../../docs/v2r/evidence/A7/celestial/tidal-walk.glb',import.meta.url).href
// Same original Blender mesh and materials, statically batched per material for
// near-ground inspection. No silhouette substitution or added knowledge object.
function batchAuthoredAsset(scene:T.Group){
 scene.updateMatrixWorld(true)
 const buckets=new Map<T.Material,T.BufferGeometry[]>(),source=new Set<T.BufferGeometry>()
 scene.traverse(o=>{if(o instanceof T.Mesh&&!Array.isArray(o.material)){
  const g=o.geometry.index?o.geometry.toNonIndexed():o.geometry.clone();g.applyMatrix4(o.matrixWorld)
  if(!buckets.has(o.material))buckets.set(o.material,[]);buckets.get(o.material)!.push(g);source.add(o.geometry)}})
 const group=new T.Group();group.userData.originalMeshCount=[...buckets.values()].reduce((a,b)=>a+b.length,0)
 for(const [mat,geos] of buckets){const merged=mergeGeometries(geos,false)
  if(merged){group.add(new T.Mesh(merged,mat));for(const g of geos)g.dispose()}
  else{for(const g of geos)group.add(new T.Mesh(g,mat))}}
 for(const g of source)g.dispose()
 return group
}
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
export function makeKnowledgeLandscape(planetId:string,plots:readonly LandscapePlot[],heightAt?:Height,family?:string,landAt?:(n:readonly [number,number,number])=>boolean,townGroundHeight?:Height,initialCamera?:T.Vector3,waterAt?:(n:readonly [number,number,number])=>WaterSample,protection:readonly {x:number;z:number}[]=[]){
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
 const town=createTownRenderer()
 const legacyRoadGeo=new T.BoxGeometry(20,.17,2.4)
 const legacyRoadMat=new T.MeshStandardMaterial({color:0x586272,roughness:.9})
 roads.userData.decorativeOnly=true;roads.userData.family=family
 // Every parcel (even one outside the current LOD) is a protected 24m square.
 const cells=new Map<string,{x:number;z:number}[]>()
 const reserves=new Map<string,{x:number;z:number}>()
 for(const r of [...rows.values(),...(family?protection:[])]){
  if(!Number.isFinite(r.x)||!Number.isFinite(r.z)||Math.hypot(r.x,r.z)>=Math.PI*R*.95)continue
  reserves.set(r.x+':'+r.z,{x:r.x,z:r.z})
 }
 for(const r of reserves.values()){const k=Math.floor(r.x/48)+':'+Math.floor(r.z/48);if(!cells.has(k))cells.set(k,[]);cells.get(k)!.push(r)}
 function reserved(x:number,z:number,r:number){
  for(let i=Math.floor((x-12-r)/48);i<=Math.floor((x+12+r)/48);i++)
   for(let j=Math.floor((z-12-r)/48);j<=Math.floor((z+12+r)/48);j++)
    if(cells.get(i+':'+j)?.some(a=>Math.abs(x-a.x)<12+r&&Math.abs(z-a.z)<12+r))return true
  return false
 }
 const anchorCells=new Map<string,{x:number,z:number,plots:LandscapePlot[]}>()
 for(const r of rows.values()){const x=Math.round(r.x/320)*320,z=Math.round(r.z/320)*320;const key=x+':'+z;if(!anchorCells.has(key))anchorCells.set(key,{x,z,plots:[]});anchorCells.get(key)!.plots.push(r)}
 // A real typed planet can have public infrastructure before the first
 // personal note. No fixture is inserted in legacy/untyped empty worlds.
 if(family&&!anchorCells.size)anchorCells.set('0:0',{x:0,z:0,plots:[]})
 const physicalHeight=townGroundHeight??height
 const surveyCache=new Map<string,{land:boolean,h:number}>()
 function survey(x:number,z:number){const i=Math.round(x/4),j=Math.round(z/4),key=i+':'+j,cached=surveyCache.get(key)
  if(cached)return cached;const n=plotNormal(i*4,j*4),v={land:landAt?landAt(n):true,h:physicalHeight(n)}
  if(surveyCache.size<24000)surveyCache.set(key,v);return v}
 // Check the footprint (not just its centre) against water and grade.
 function unstable(x:number,z:number,r:number){
  const a=survey(x,z);if(!a.land)return true
  const rad=Math.max(6,r),limit=.22*rad+.65
  for(const [dx,dz] of [[rad,rad],[rad,-rad],[-rad,rad],[-rad,-rad]]){
   const b=survey(x+dx,z+dz);if(!b.land||Math.abs(b.h-a.h)>limit)return true}
  return false
 }
 const positionCache=new Map<string,{p:T.Vector3,q:T.Quaternion}>()
 function placeTown(o:T.Object3D,x:number,z:number){
  const k=x.toFixed(3)+':'+z.toFixed(3),v=positionCache.get(k)
  if(v){o.position.copy(v.p);o.quaternion.copy(v.q);return}
  place(o,x,z,physicalHeight);if(positionCache.size<14000)positionCache.set(k,{p:o.position.clone(),q:o.quaternion.clone()})
 }
 const cachedPlans=new Map<string,ReturnType<typeof townPlan>>()
 const anchors=[...anchorCells.values()].map(a=>({...a,pos:new T.Vector3(...plotCoordinate(a.x,a.z,height).position)}))
 let streetStamp=''
 const markerMaterial=new T.MeshBasicMaterial({color:0x6b9fa6,side:T.DoubleSide})
 const accentMaterial=new T.MeshBasicMaterial({color:0xf5cb80,side:T.DoubleSide})
 const markerGeo=new T.RingGeometry(5.8,6.12,4);markerGeo.rotateX(-Math.PI/2);markerGeo.rotateY(Math.PI/4)

 const shown=new Map<string,T.Group>()
 let lastCamera:T.Vector3|undefined,disposed=false
 let nearTidal:T.Group|undefined,farTidal:T.Object3D|undefined,loadingNear=false
 function tidalLod(cam:T.Vector3){
  if(!family||!farTidal)return
  const close=cam.distanceToSquared(farTidal.position)<110*110
  if(nearTidal){
   for(const [obj,on] of [[nearTidal,close],[farTidal,!close]] as const){
    if(obj.userData.activeLod!==on){obj.userData.activeLod=on;obj.visible=on;obj.traverse(n=>n.layers.set(on?0:1))}
   }return
  }
  if(!close||loadingNear)return;loadingNear=true
  void new GLTFLoader().loadAsync(detailedPublicAsset).then(({scene})=>{
   if(disposed||!farTidal){disposeModel(scene);return}
   nearTidal=batchAuthoredAsset(scene);nearTidal.name='A7-original-tidal-walk-detail'
   nearTidal.userData.decorativeOnly=true;nearTidal.userData.asset='A7/celestial/tidal-walk.glb'
   nearTidal.position.copy(farTidal.position);nearTidal.quaternion.copy(farTidal.quaternion);publicScenery.add(nearTidal)
   tidalLod(lastCamera??cam);root.updateMatrixWorld(true)
  }).catch(()=>{/* Far authored fallback remains visible if near resource fails. */})
 }
 const activeDistricts=new Map<string,{x:number;z:number}>()
 for(const row of rows.values())if(!activeDistricts.has(row.districtId))activeDistricts.set(row.districtId,{x:row.x,z:row.z})
 // Scope bounded runtime instances to the active region; world coordinates stay
 // fixed independently of camera, sort, display name and later neighbors.
 function addRow(row:LandscapePlot,lod:'near'|'mid'|'far'){
  const t=targets.get(row.knowledgeId)!
  const obj=new T.Group();obj.name=row.id;obj.userData.plotId=row.id;obj.userData.target=t;obj.userData.lod=lod
  place(obj,row.x,row.z,height)
  const display={...row,stage:row.status==='unlocked'?Math.max(1,Math.min(4,row.stage)):0}
  // Stage follows the authoritative persisted/rule-projected value; the kit only renders 0–4.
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
   // Only explicit, receipt-backed decoration projection; not part of the
   // building kit, identity, free palette or mastery stage.
   if(Array.isArray(row.decorations)&&row.decorations.length){const decor=makeE7DecorationScene(row.decorations);if(decor.children.length)obj.add(decor)}
  const mark=new T.Mesh(markerGeo,t.state==='building'?accentMaterial:markerMaterial)
  mark.name='plot-boundary';mark.position.y=.105;obj.add(mark)
  models.add(obj);shown.set(row.knowledgeId,obj)
 }
 function removeRow(id:string){
  const obj=shown.get(id);if(!obj)return;obj.removeFromParent()
   const decor=obj.getObjectByName('purchased-knowledge-decorations');if(decor)disposeE7DecorationScene(decor)
  obj.traverse(n=>{if(n instanceof T.InstancedMesh){n.dispose();(n.userData.privateMaterial as T.Material|undefined)?.dispose()}});shown.delete(id)
 }
 function planFor(a:{x:number;z:number;plots:LandscapePlot[]}){
  if(!family)return []
  const keepTidal=activeDistricts.size>0&&!reserved(0,35,0)&&!unstable(0,35,10)
  const key=a.x+':'+a.z
  let pieces=cachedPlans.get(key)
  if(!pieces){pieces=townPlan(family,a.x,a.z,(x,z,r)=>reserved(x,z,r)||unstable(x,z,r)||(keepTidal&&Math.abs(x)<10+r&&Math.abs(z-35)<7+r),a.plots.slice(0,32))
   if(cachedPlans.size>=12)cachedPlans.delete(cachedPlans.keys().next().value!);cachedPlans.set(key,pieces)}
  return pieces
 }
 function settlementBounds(kind:'regionId'|'cityId'|'districtId'|'public',id:string,localOnly=false){
  if(!family)return undefined
  const associated=kind==='public'?(rows.size===0&&id===''?anchors:[]):anchors.filter(a=>a.plots.some(r=>r[kind]===id))
  if(!associated.length||(!localOnly&&associated.length>8))return undefined
  // A very large real group can exceed the practical camera range. Prefer
  // one genuine generated neighborhood nearest its chart-space group center;
  // this is a local framing choice, never a new business district or ID.
  let selected=associated
  if(localOnly&&associated.length>1){
   const matches=associated.flatMap(a=>a.plots.filter(r=>kind!=='public'&&r[kind]===id))
   const centerX=matches.reduce((sum,r)=>sum+r.x,0)/matches.length
   const centerZ=matches.reduce((sum,r)=>sum+r.z,0)/matches.length
   selected=[...associated].sort((a,b)=>Math.hypot(a.x-centerX,a.z-centerZ)-Math.hypot(b.x-centerX,b.z-centerZ)||a.x-b.x||a.z-b.z).slice(0,1)
  }
  let minX=Infinity,maxX=-Infinity,minZ=Infinity,maxZ=-Infinity,maxHeight=0
  function include(x:number,z:number,r:number,h:number){minX=Math.min(minX,x-r);maxX=Math.max(maxX,x+r);minZ=Math.min(minZ,z-r);maxZ=Math.max(maxZ,z+r);maxHeight=Math.max(maxHeight,h)}
  for(const a of selected){for(const r of a.plots.filter(r=>kind!=='public'&&r[kind]===id))include(r.x,r.z,12,12)
   for(const p of planFor(a))include(p.x,p.z,Math.hypot(p.w,p.d)/2,p.y+p.h/2)}
  return Number.isFinite(minX)?{x:(minX+maxX)/2,z:(minZ+maxZ)/2,halfWidth:(maxX-minX)/2,halfDepth:(maxZ-minZ)/2,maxHeight,anchorCount:associated.length,includedAnchors:selected.length,isPartial:selected.length<associated.length}:undefined
 }
 let waterfront:ReturnType<typeof waterfrontPlan>,waterfrontReady=false
 function getWaterfront(){
  if(waterfrontReady)return waterfront;waterfrontReady=true
  if(!family||!waterAt)return undefined
  const base=anchors.find(a=>a.x===0&&a.z===0)
  if(!base)return undefined
  waterfront=waterfrontPlan(family,planFor(base),(x,z)=>{const n=plotNormal(x,z);return {...waterAt(n),height:physicalHeight(n)}},reserved)
  return waterfront
 }
 function waterfrontBounds(){
  const plan=getWaterfront()
  if(!plan)return undefined
  const b=plan.bridge,center=(b.west[0]+b.east[0])/2
  return {x:center,z:b.west[1],halfWidth:b.span*.58,halfDepth:45,maxHeight:20,waterId:b.waterId,span:b.span,west:b.west,east:b.east}
 }
 function streets(cam:T.Vector3,changed:boolean){
  if(!family){if(changed){roads.clear();for(const id of shown.keys()){
   const r=rows.get(id)!,group=new T.Group();place(group,r.x,r.z+10,height)
   group.add(new T.Mesh(legacyRoadGeo,legacyRoadMat));roads.add(group)
  }}return changed}
  const nearby=(cam.length()-R>13000?[]:anchors.map(a=>({...a,d:cam.distanceTo(a.pos)})))
   .sort((a,b)=>a.d-b.d||a.x-b.x||a.z-b.z).slice(0,8).filter(a=>a.d<12000)
   .map(a=>({...a,lod:a.d<320?2:a.d<1500?1:0})).sort((a,b)=>a.x-b.x||a.z-b.z)
  const waterPlan=cam.length()-R<12000?getWaterfront():undefined
  const waterDistance=waterPlan?cam.distanceTo(new T.Vector3(...plotCoordinate((waterPlan.bridge.west[0]+waterPlan.bridge.east[0])/2,waterPlan.bridge.west[1],physicalHeight).position)):Infinity
  const waterLod=waterDistance<320?2:waterDistance<1500?1:waterDistance<10000?0:-1
  const stamp=nearby.map(a=>[a.x,a.z,a.lod].join(':')).join('/')+':water:'+waterLod
  if(stamp===streetStamp)return false
  streetStamp=stamp;town.clear(roads)
  for(const a of nearby){const g=new T.Group();g.name='public-settlement:'+a.x+':'+a.z
   g.userData={decorativeOnly:true,family,lod:a.lod,chartAnchor:[a.x,a.z]}
   const pieces=planFor(a)
   g.userData.publicHallCount=new Set(pieces.filter(p=>p.anchor).map(p=>p.anchor!.join(':'))).size
   g.userData.publicFacilities=[...new Set(pieces.map(p=>p.facility).filter(Boolean))];g.userData.sourceAssets=['A9/district-kit:parcel','A4/city:bay-study-layout-reference']
   g.userData.roadWidths=[4.8,2.5,1.75]
   town.populate(g,pieces,a.lod,placeTown);roads.add(g)}
  if(waterPlan&&waterLod>=0){const g=new T.Group();g.name='public-waterfront:'+family
   g.userData={decorativeOnly:true,family,lod:waterLod,bridge:waterPlan.bridge}
   town.populate(g,waterPlan.pieces,waterLod,placeTown);roads.add(g)}
  return true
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
  if(streets(cameraPosition,changed)||changed)root.updateMatrixWorld(true);tidalLod(cameraPosition)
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
   if(family&&(unstable(x,z,10)||reserved(x,z,10))){disposeModel(scene);return false}
   const authored=family?batchAuthoredAsset(scene):scene
   place(authored,x,z,family?physicalHeight:height);authored.userData.decorativeOnly=true;authored.userData.asset='A7/celestial/tidal-walk-far.glb';publicScenery.add(authored);farTidal=authored;if(lastCamera)tidalLod(lastCamera);return true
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
   while(object&&object!==models){if(object.userData.decorativeOnly)break;const target=object.userData.target as LandscapeTarget|undefined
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
 update(initialCamera??new T.Vector3(0,R+200,0),true)
 return {root,coordinates,pick,update,loadPublicAsset,settlementBounds,waterfrontBounds,targets:()=>[...targets.values()],dispose(){
  disposed=true;root.removeFromParent();for(const id of [...shown.keys()])removeRow(id);kit.dispose();town.clear(roads);town.dispose();legacyRoadGeo.dispose();legacyRoadMat.dispose();markerGeo.dispose();markerMaterial.dispose();accentMaterial.dispose();disposeModel(publicScenery)
 }}
}

