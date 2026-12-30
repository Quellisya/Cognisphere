import type {C4VisualType} from './C4DomainClient'
import atlasContract from '../../hydrology_atlas.json'
type Node=readonly [east:number,south:number,water:number,width:number]
type Basin={x:number;z:number;rx:number;rz:number;level:number;depth:number}
type Flow={id:string;nodes:readonly Node[];depth:number}
export type HydrologyProtection=readonly {x:number;z:number}[]
type Island={x:number;z:number;radius:number}
type Watershed={flows:readonly Flow[];basins:readonly Basin[];islands?:readonly Island[];nearSegments?:Map<string,Island[]>;islandTiles?:Map<string,Island[]>}
const watersheds=atlasContract.families as unknown as Partial<Record<C4VisualType,Watershed>>
const clamp=(n:number)=>Math.max(0,Math.min(1,n))
const smooth=(n:number)=>{n=clamp(n);return n*n*(3-2*n)}
const lerp=(a:number,b:number,t:number)=>a+(b-a)*t
// One bounded seed shift keeps joins exact, safe clear of first district.
export function watershed(type:C4VisualType,seedPhase:number,protection:HydrologyProtection=[]):Watershed|undefined{
 const original=watersheds[type]
 if(!original)return
 const dx=atlasContract.protection.seedShift*Math.sin(seedPhase*.77),dz=atlasContract.protection.seedShift*Math.cos(seedPhase*.63)
 const islands=[...new Map(protection.filter(p=>Number.isFinite(p.x)&&Number.isFinite(p.z)).map(p=>[p.x+':'+p.z,{...p,radius:20+Math.max(22,Math.hypot(p.x,p.z)*.04)}])).values()].sort((a,b)=>a.x-b.x||a.z-b.z)
 const flows=original.flows.map(f=>({...f,nodes:f.nodes.map(([e,s,h,w])=>[e+dx,s+dz,h,w] as const)}))
 const nearSegments=new Map<string,Island[]>(),islandTiles=new Map<string,Island[]>()
 for(const f of flows)for(let i=1;i<f.nodes.length;i++){
  const a=f.nodes[i-1],b=f.nodes[i],wx=b[0]-a[0],wz=b[1]-a[1]
  nearSegments.set(f.id+':'+i,islands.filter(island=>{
   const t=clamp(((island.x-a[0])*wx+(island.z-a[1])*wz)/(wx*wx+wz*wz))
   return Math.hypot(island.x-lerp(a[0],b[0],t),island.z-lerp(a[1],b[1],t))<=Math.max(a[3],b[3])+island.radius+100
  }))
 }
 for(const island of islands)for(let x=Math.floor((island.x-island.radius-22)/128);x<=Math.floor((island.x+island.radius+22)/128);x++)for(let z=Math.floor((island.z-island.radius-22)/128);z<=Math.floor((island.z+island.radius+22)/128);z++){
  const key=x+':'+z;if(!islandTiles.has(key))islandTiles.set(key,[]);islandTiles.get(key)!.push(island)
 }
 return {islands,nearSegments,islandTiles,flows,basins:original.basins.map(b=>({...b,x:b.x+dx,z:b.z+dz}))}
}
export function sampleHydrology(atlas:Watershed|undefined,e:number,s:number,native:number){
 // The old plotted city and its entire public apron remain untouched.
 if(!atlas||Math.abs(e)<210&&s>-230&&s<190||Math.abs(e)>1700||Math.abs(s)>1800)return null
 let best:{ratio:number;level:number;depth:number;id:string;axis:[number,number]}|null=null
 const consider=(ratio:number,level:number,depth:number,id:string,axis:[number,number])=>{
  if(ratio<3.5&&(!best||ratio<best.ratio))best={ratio,level,depth,id,axis}
 }
 for(const flow of atlas.flows)for(let i=1;i<flow.nodes.length;i++){
  const a=flow.nodes[i-1],b=flow.nodes[i],dx=b[0]-a[0],dz=b[1]-a[1]
  const t=clamp(((e-a[0])*dx+(s-a[1])*dz)/(dx*dx+dz*dz))
  const baseWidth=lerp(a[3],b[3],t),cx=lerp(a[0],b[0],t),cz=lerp(a[1],b[1],t),d=Math.hypot(e-cx,s-cz)
  const len=Math.hypot(dx,dz),ux=dx/len,uz=dz/len
  let width=baseWidth
  // A widening is local along the flow. Reserve the actual dry island plus
  // an open side corridor; this leaves continuous wet passages around the
  // fixed occupied footprint rather than pinching the original river away.
  for(const island of atlas.nearSegments?.get(flow.id+':'+i)??[]){
   const long=Math.abs((island.x-cx)*ux+(island.z-cz)*uz)
   const across=Math.abs((island.x-cx)*uz-(island.z-cz)*ux)
   if(across>baseWidth+island.radius+45||long>island.radius+85)continue
   const expansion=(Math.min(baseWidth+150,across+island.radius+38)-baseWidth)*smooth((island.radius+85-long)/65)
   width=Math.max(width,baseWidth+expansion)
  }
  consider(d/width,lerp(a[2],b[2],t),flow.depth,flow.id,[ux,uz])
 }
 for(const b of atlas.basins)consider(Math.hypot((e-b.x)/b.rx,(s-b.z)/b.rz),b.level,b.depth,'basin',[1,0])
 if(!best){
  const localIslands=atlas.islandTiles?.get(Math.floor(e/128)+':'+Math.floor(s/128))??[]
  let bed=native
  for(const island of localIslands){const distance=Math.hypot(e-island.x,s-island.z);bed=lerp(bed,Math.max(bed,9),1-smooth((distance-island.radius)/22))}
  return bed===native?null:{bed,waterSurface:0,waterDepth:0,id:'protected-dry-land',flowDirection:[1,0] as [number,number],protectedDry:true}
 }
 const q=best as {ratio:number;level:number;depth:number;id:string;axis:[number,number]}
 // Raised bank shelves locally connect to native slope, never a flat global
 // plane. Smooth depth falls to zero at the genuine wetted boundary.
 const wet=q.ratio<1
 const crest=q.level+5*smooth((q.ratio-1)/.25)
 const lip=lerp(crest,Math.max(crest,native),smooth((q.ratio-1)/.55))
 const bank=lerp(lip,native,smooth((q.ratio-2.3)/1.2))
 let bed=wet?q.level-q.depth*(1-smooth(q.ratio)):bank
 // Fade the outside bank shoulder close to the immutable first-city limit.
 // The selected river centerlines themselves are nowhere near this guard.
 if(!wet){const distance=Math.max(Math.abs(e)-210,-230-s,s-190);bed=lerp(native,bed,smooth(distance/32))}
 // Actual raised dry foundation with a round natural bank shoulder.
 let protectedDry=false
 for(const island of atlas.islandTiles?.get(Math.floor(e/128)+':'+Math.floor(s/128))??[]){
  const distance=Math.hypot(e-island.x,s-island.z)
  if(distance>island.radius+22)continue
  const plateau=Math.max(native,q.level+9)
  bed=lerp(bed,Math.max(bed,plateau),1-smooth((distance-island.radius)/22))
  if(distance<=island.radius)protectedDry=true
 }
 return {bed,waterSurface:q.level,waterDepth:wet&&!protectedDry?Math.max(0,q.level-bed):0,id:q.id,flowDirection:q.axis,protectedDry}
}

/** A coarse but real connected witness (16 m sections with wet midpoints).
 * A missing witness is surfaced, never silently called a successful bypass. */
export function protectedFlowStatus(atlas:Watershed|undefined,wet:(e:number,s:number)=>boolean){
 const blocked:string[]=[]
 if(!atlas?.islands?.length)return {status:'unchanged' as const,blocked}
 for(const f of atlas.flows){
  if(!f.nodes.some((_,i)=>!!atlas.nearSegments?.get(f.id+':'+i)?.length))continue
  let previous:number[][]|null=null
  outer:for(let j=1;j<f.nodes.length;j++){
   const a=f.nodes[j-1],b=f.nodes[j],dx=b[0]-a[0],dz=b[1]-a[1],length=Math.hypot(dx,dz),n=Math.ceil(length/16)
   for(let i=0;i<=n;i++){
    const t=i/n,e=lerp(a[0],b[0],t),s=lerp(a[1],b[1],t),width=lerp(a[3],b[3],t)+150
    const section:number[][]=[]
    for(let offset=-width;offset<=width;offset+=12){
     const x=e+offset*dz/length,z=s-offset*dx/length
     if(!wet(x,z))continue
     if(!previous||previous.some(p=>Math.hypot(x-p[0],z-p[1])<=55&&wet((x+p[0])/2,(z+p[1])/2)))section.push([x,z])
    }
    if(!section.length){blocked.push(f.id);break outer}
    previous=section
   }
  }
 }
 return {status:blocked.length?'blocked' as const:'witnessed' as const,blocked}
}
