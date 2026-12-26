import * as T from 'three'
import {plotCoordinate} from './V2RKnowledgeLandscape'
import {PLANET_RADIUS,type HeightSampler} from './V2RFlightModel'

/** A historic location is a navigation projection of an actual migration
 * receipt, never another formal knowledge node or selectable building. */
export type MigrationAddress={planetId:string;x:number;z:number}
export type MigrationHistory={
 id:string;changeId:string;at:string;reason:string;knowledgeId:string;plotId:string;noteId:string;
 fromPlanetId:string;from:{x:number;z:number};toPlanetId:string;to:{x:number;z:number};
 current:MigrationAddress|null;status:'available'|'source-missing'|'target-archived'|'target-missing'|'at-current';
 sourceGone:boolean;sourceArchived:boolean
}
export type HistoricalTarget={
 historyId:string;origin:MigrationAddress;destination:MigrationAddress|null;previousDestination:MigrationAddress;
 status:MigrationHistory['status'];
 knowledgeId:string;plotId:string;noteId:string;
 normal:[number,number,number];position:[number,number,number];
 formal:false;decorativeOnly:true
}
const finiteAddress=(p:MigrationAddress|null|undefined):p is MigrationAddress=>
 !!p&&typeof p.planetId==='string'&&p.planetId.length>0&&Number.isFinite(p.x)&&Number.isFinite(p.z)&&Math.hypot(p.x,p.z)<Math.PI*PLANET_RADIUS*.95
const stableCompare=(a:string,b:string)=>a<b?-1:a>b?1:0

export function historicalTarget(planetId:string,history:MigrationHistory,heightAt:HeightSampler):HistoricalTarget|undefined{
 const origin={planetId:history.fromPlanetId,...history.from},previousDestination={planetId:history.toPlanetId,...history.to}
 if(!history.id||!history.knowledgeId||!history.plotId||!history.noteId||history.sourceGone||history.sourceArchived||
    !finiteAddress(origin)||origin.planetId!==planetId||!finiteAddress(previousDestination))return
 if(history.current&&!finiteAddress(history.current))return
 const coordinate=plotCoordinate(origin.x,origin.z,heightAt)
 if(!coordinate.position.every(Number.isFinite))return
 // Only a currently resolvable live address is navigable, never stale "to".
 const destination=(history.status==='available'||history.status==='at-current')&&history.current?{...history.current}:null
 return {historyId:history.id,origin,destination,previousDestination,status:history.status,
  knowledgeId:history.knowledgeId,plotId:history.plotId,noteId:history.noteId,...coordinate,
  formal:false,decorativeOnly:true}
}

/** Same-location histories share one visual beacon without merging historic IDs.
 * All targets are still resolved by their own exact stable receipt ID. */
export function makeHistoricalMarkers(planetId:string,histories:readonly MigrationHistory[],heightAt:HeightSampler){
 const root=new T.Group();root.name='historical-origin-markers'
 root.userData={decorativeOnly:true,formal:false,planetId}
 const targets=new Map<string,HistoricalTarget>(),locations=new Map<string,{target:HistoricalTarget;ids:string[]}>()
 for(const h of [...histories].sort((a,b)=>stableCompare(a.id,b.id))){
  const target=historicalTarget(planetId,h,heightAt);if(!target||targets.has(h.id))continue
  targets.set(h.id,target)
  const key=target.origin.x+':'+target.origin.z
  if(!locations.has(key))locations.set(key,{target,ids:[]})
  locations.get(key)!.ids.push(h.id)
 }
 // A short cool-purple open transit beacon rather than the warm gold real
 // plot boundary. It identifies an address, not a completed/old copied house.
 const baseGeometry=new T.RingGeometry(3.05,3.22,24,1,.22,Math.PI*1.72);baseGeometry.rotateX(-Math.PI/2)
 const outerGeometry=new T.RingGeometry(4.2,4.35,24,1,Math.PI*.14,Math.PI*.68);outerGeometry.rotateX(-Math.PI/2)
 const postGeometry=new T.CylinderGeometry(.12,.16,2.3,10)
 const topGeometry=new T.OctahedronGeometry(.48)
 const ringMaterial=new T.MeshBasicMaterial({color:0x9f9ed0,transparent:true,opacity:.82,side:T.DoubleSide,depthWrite:false})
 const supportMaterial=new T.MeshStandardMaterial({color:0x657b93,metalness:.4,roughness:.52})
 const lampMaterial=new T.MeshBasicMaterial({color:0xc9d8fb})
 const selectedMaterial=new T.MeshBasicMaterial({color:0xe1e4ff,side:T.DoubleSide,depthWrite:false})
 const shown=new Map<string,T.Group>()
 let selected:string|undefined,camera:T.Vector3|undefined,disposed=false
 const normal=new T.Vector3(),up=new T.Vector3(0,1,0)
 function mesh(geometry:T.BufferGeometry,material:T.Material){
  const m=new T.Mesh(geometry,material)
  // Historic marker may coincide with a newly occupied location; it cannot
  // intercept the actual knowledge picker nor act as a physical blocker.
  m.raycast=()=>{}
  m.userData.decorativeOnly=true;m.userData.formal=false
  return m
 }
 function create(key:string){
  const record=locations.get(key)!,t=record.target,g=new T.Group()
  g.name='historic-port:'+t.historyId;g.userData={historyIds:[...record.ids],origin:{...t.origin},decorativeOnly:true,formal:false}
  g.position.fromArray(t.position);g.quaternion.setFromUnitVectors(up,normal.fromArray(t.normal))
  const a=mesh(baseGeometry,ringMaterial),b=mesh(outerGeometry,ringMaterial)
  a.position.y=.24;b.position.y=.25;b.rotation.y=.12
  a.name='historical-address-ring';b.name='historical-address-direction-mark';g.add(a,b)
  for(const side of [-1,1]){
   const post=mesh(postGeometry,supportMaterial);post.position.set(side*2.85,1.18,0)
   const cap=mesh(topGeometry,lampMaterial);cap.position.set(side*2.85,2.45,0)
   g.add(post,cap)
  }
  root.add(g);shown.set(key,g)
 }
 function refresh(){
  if(!camera||disposed)return
  const altitude=camera.length()-PLANET_RADIUS
  const nearby=[...locations.entries()].map(([key,r])=>({key,r,d:camera!.distanceToSquared(new T.Vector3(...r.target.position))}))
   .filter(({r,d})=>d<1400*1400||r.ids.includes(selected??''))
   .sort((a,b)=>Number(b.r.ids.includes(selected??''))-Number(a.r.ids.includes(selected??''))||a.d-b.d||stableCompare(a.key,b.key))
   .slice(0,altitude>9000?0:80)
  const wanted=new Set(nearby.map(v=>v.key))
  for(const [key,g] of shown)if(!wanted.has(key)){g.removeFromParent();shown.delete(key)}
  for(const {key,r} of nearby){if(!shown.has(key))create(key)
   const active=r.ids.includes(selected??'')
   shown.get(key)!.traverse(o=>{if(o instanceof T.Mesh&&(o.name==='historical-address-ring'||o.name==='historical-address-direction-mark'))o.material=active?selectedMaterial:ringMaterial})
  }
  root.updateMatrixWorld(true)
 }
 function update(at:T.Vector3,force=false){
  if(disposed)return
  if(!force&&camera&&camera.distanceToSquared(at)<48*48)return
  camera=at.clone();refresh()
 }
 function highlight(id?:string){selected=id&&targets.has(id)?id:undefined;refresh()}
 return {root,coordinates:(id:string)=>targets.get(id),targets:()=>[...targets.values()],update,highlight,dispose(){
  if(disposed)return;disposed=true;root.removeFromParent();root.clear();shown.clear()
  for(const g of [baseGeometry,outerGeometry,postGeometry,topGeometry])g.dispose()
  for(const m of [ringMaterial,supportMaterial,lampMaterial,selectedMaterial])m.dispose()
 }}
}
