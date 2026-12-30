/**
 * D1 city production brief:
 * 1. Model: shore follows A4 cape, civic centre and terrace; highland climbs a
 * hairpin street; islands branch using timber landings. Dry basin, ice rim
 * and crater have their own circuits. Towns occupy ~250–320m, not whole worlds.
 * 2. Style: retain A9 matte ceramics, copper caps, jade roofs and warm windows.
 * 3. Detail: real A9 kit facades, roof ridges, market halls, furniture, benches,
 * lighting, kerbs, plank seams, approach paths, reeds and slope stones.
 * 4. Motion: static town/public infrastructure never stages a growth event.
 * Only actual knowledge-stage change animates in the separate growth view.
 * 5. Limits: keep the saved 24m parcels clear; surface is opt-in, seeded by
 * persisted map and family; no invocation, external asset, duplicate award or
 * fabricated finished house. Cluster by drawn shape. Strip micro detail at LOD.
 */
import * as T from 'three'
// @ts-expect-error Original, editable A9 architectural kit is archived JS.
import {parcel,palette} from '../../docs/v2r/evidence/A9/neighborhood/district-kit.mjs'

type Pt=[number,number]
export type Piece={x:number;y:number;z:number;w:number;h:number;d:number;shape:string;mat:string;level:number;rx:number;ry:number;rz:number;anchor?:Pt;facility?:string}
type Plot={x:number;z:number}
type Place=(o:T.Object3D,x:number,z:number)=>unknown
// Original A4 harbour study: west cape / fork saddle / civic podium / east terrace.
// Circuit, switchbacks and branching boardwalks are different street graphs, not recolours.
const quay:Pt[]=[[-130,-44],[-82,-30],[-38,-40],[0,-25],[54,-30],[103,-14],[135,12]]
const ridge:Pt[]=[[-128,-62],[-46,-62],[2,-38],[-68,-12],[-9,16],[64,16],[35,52],[122,65]]
const delta:Pt[]=[[-115,-58],[-65,-22],[-19,-5],[20,18],[58,27],[98,66]]
const layouts:Record<string,{spine:Pt[];branches:[number,Pt[]][];kind:string;wood?:boolean}>={
 'temperate-coast':{spine:quay,branches:[[1,[[-81,18],[-39,31],[5,23]]],[3,[[5,23],[49,35]]],[5,[[87,-49],[116,-60]]]],kind:'harbor'},
 'rocky-highland':{spine:ridge,branches:[[2,[[34,-57],[66,-56]]],[4,[[-21,45],[-59,53]]],[6,[[25,81],[63,90]]]],kind:'archive'},
 'wetland-archipelago':{spine:delta,branches:[[1,[[-84,16],[-112,33]]],[2,[[7,-37],[42,-58]]],[3,[[-6,51],[-20,82]]],[4,[[86,6],[115,-2]]]],kind:'market',wood:true},
 'arid-sandstone':{spine:[[-114,38],[-70,-11],[-28,-32],[19,-27],[43,9],[24,43],[-24,50],[-70,-11]],branches:[[1,[[-102,-31]]],[4,[[90,18],[116,44]]]],kind:'courtyard'},
 'polar-ice':{spine:[[-124,43],[-78,28],[-34,16],[4,10],[38,-13],[74,-37],[112,-42]],branches:[[2,[[-43,-20],[-67,-42]]],[3,[[28,44],[66,57]]]],kind:'archive'},
 'volcanic-geothermal':{spine:[[-114,-33],[-56,-66],[6,-58],[56,-20],[68,16],[34,52],[-20,62]],branches:[[1,[[-75,-93]]],[3,[[89,-30],[116,-15]]],[5,[[62,79],[103,70]]]],kind:'workshop'}
}
// Relocate only public intersections, never a saved parcel. All incident streets
// resolve the same junction. Detours must pass swept-width clearance (no gaps).
function routed(paths:Pt[][],pass:(x:number,z:number,r:number)=>boolean):Pt[][]{
 const memo=new Map<string,Pt|null>(),safe=(x:number,z:number)=>pass(x,z,5)
 function nearest(p:Pt):Pt|null{
  const k=p.join(':');if(memo.has(k))return memo.get(k)!
  if(safe(...p)){memo.set(k,p);return p}
  for(let r=1;r<=40;r++)for(let i=-r;i<=r;i++)for(const [dx,dz] of [[i,-r],[i,r],[-r,i],[r,i]]){
   const q:Pt=[p[0]+4*dx,p[1]+4*dz];if(safe(...q)){memo.set(k,q);return q}}
  memo.set(k,null);return null
 }
 function segment(a:Pt,b:Pt){const n=Math.ceil(Math.hypot(b[0]-a[0],b[1]-a[1])/2)||1
  for(let i=0;i<=n;i++)if(!safe(a[0]+(b[0]-a[0])*i/n,a[1]+(b[1]-a[1])*i/n))return false;return true}
 function trace(a:Pt,b:Pt):Pt[]{
  if(segment(a,b))return [a,b]
  const seen=new Set<string>([a.join(':')]),q:{p:Pt;parent:number}[]=[{p:a,parent:-1}]
  for(let i=0;i<q.length&&i<12000;i++){const v=q[i].p
   if(Math.hypot(v[0]-b[0],v[1]-b[1])<12&&segment(v,b)){
    const chain=[b];for(let j=i;j>=0;j=q[j].parent)chain.push(q[j].p);chain.reverse()
    const out=[chain[0]];for(let j=1;j<chain.length;){let t=j;while(t+1<chain.length&&segment(out[out.length-1],chain[t+1]))t++
     out.push(chain[t]);j=t+1}return out}
   for(const [dx,dz] of [[4,0],[0,4],[-4,0],[0,-4]]){const n:Pt=[v[0]+dx,v[1]+dz],k=n.join(':')
    if(seen.has(k)||Math.abs(n[0])>195||Math.abs(n[1])>195||!segment(v,n))continue
    seen.add(k);q.push({p:n,parent:i})}}
  return []
 }
 const result:Pt[][]=[]
 for(const path of paths){let run:Pt[]=[]
  for(let i=1;i<path.length;i++){const a=nearest(path[i-1]),b=nearest(path[i])
   const v=a&&b?trace(a,b):[];if(v.length<2){if(run.length>1)result.push(run);run=[];continue}
   if(!run.length)run.push(v[0]);for(const pt of v.slice(1)){const prev=run[run.length-1];if(prev[0]!==pt[0]||prev[1]!==pt[1])run.push(pt)}}
  if(run.length>1)result.push(run)}
 // On rugged islands an isolated safe patch might exist across an unbridged
 // inlet. It is not part of this town: keep a single physically joined public
 // network. Never claim an inaccessible street or draw it through cliffs.
 const joined=(a:Pt[],b:Pt[])=>a.some(x=>b.some(y=>Math.hypot(x[0]-y[0],x[1]-y[1])<.1))
 let best:Pt[][]=[],bestLength=0;const seen=new Set<number>()
 for(let i=0;i<result.length;i++){if(seen.has(i))continue
  const group=new Set([i]);for(const j of group){seen.add(j);for(let k=0;k<result.length;k++)if(!group.has(k)&&joined(result[j],result[k]))group.add(k)}
  const roads=[...group].map(n=>result[n]),len=roads.reduce((s,r)=>s+r.slice(1).reduce((a,v,k)=>a+Math.hypot(v[0]-r[k][0],v[1]-r[k][1]),0),0)
  if(len>bestLength){best=roads;bestLength=len}}
 return best
}
export function townPlan(family:string,cx:number,cz:number,occupied:(x:number,z:number,r:number)=>boolean,plots:readonly Plot[]=[]){
 const l=layouts[family]??layouts['temperate-coast'],p:Piece[]=[],w=l.wood,high=family==='rocky-highland'
 function item(x:number,y:number,z:number,a:number,b:number,c:number,shape:string,mat:string,level=0,ry=0,rx=0,rz=0){p.push({x:cx+x,y,z:cz+z,w:a,h:b,d:c,shape,mat,level,rx,ry,rz})}
 const clear=(x:number,z:number,r:number)=>!occupied(x+cx,z+cz,r)
 const paths=routed([l.spine,...l.branches.map(([i,pts])=>[l.spine[i],...pts])],clear)
 for(let path=0;path<paths.length;path++){
 const pts=paths[path];for(let i=1;i<pts.length;i++){
 const [x,z]=pts[i-1],[u,v]=pts[i],dx=u-x,dz=v-z,len=Math.hypot(dx,dz),n=Math.ceil(len/6),yaw=Math.atan2(dx,dz),width=path?2.5:4.8,sideX=dz/len,sideZ=-dx/len
 for(let j=0;j<n;j++){
 const a=x+dx*(j+.5)/n,b=z+dz*(j+.5)/n
 if(!clear(a,b,4.5))continue
 item(a,0,b,width,.38,len/n+.13,'lane',w?'wood':'stone',0,yaw)
 for(const side of [-1,1]){
 const sx=a+side*sideX*width*.52,sz=b+side*sideZ*width*.52
 item(sx,.21,sz,.23,.3,len/n+.12,'box',w?'wood':'chalk',1,yaw)
 if(w&&j%2===0){item(sx,.72,sz,.23,1.25,.23,'drum','metal',1);item(sx,1.13,sz,.12,.14,len/n+.13,'box','wood',2,yaw)}
 }
 if(!path&&j%4===1){
 const sx=a+sideX*(width*.5+1),sz=b+sideZ*(width*.5+1)
 item(sx,1.35,sz,.26,2.7,.26,'drum','metal',1);item(sx,2.85,sz,.7,.58,.7,'drum','lamp',1);item(sx,3.23,sz,.84,.23,.84,'gable','copper',2)
 }
 // Cross planking, paving bands and retaining ribs are visible on foot only.
 if(w||high)item(a,.22,b,width*.95,.075,.14,'box',w?'copper':'chalk',2,yaw)
 }
 }}
 const pads:Pt[]=[]
 // Begin with the ends of the streets, then fill a few spaced plots beside
 // intermediate intersections. Steep or occupied sites need no fake terrace.
 const hallSites=[...paths,...paths.flatMap(path=>path.length>3?[path.slice(0,Math.floor(path.length/2)+1)]:[]),...paths.map(path=>path.slice(0,2))]
 for(let i=0;i<hallSites.length;i++){const pts=hallSites[i], [x,z]=pts[pts.length-1],[ax,az]=pts[pts.length-2],len=Math.hypot(x-ax,z-az),dx=(x-ax)/len,dz=(z-az)/len
 for(const flank of [-1,1]){
 const bx=x+dx*6+dz*flank*12,bz=z+dz*6-dx*flank*12;if(pads.length>=14||!clear(bx,bz,11)||pads.some(([a,b])=>Math.hypot(a-bx,b-bz)<18)||p.some(v=>v.shape==='lane'&&Math.hypot(v.x-cx-bx,v.z-cz-bz)<8.5))continue
 pads.push([bx,bz])
 const width=flank<0?13:10, depth=10,kind=l.kind==='market'?'harbor':l.kind
 const parts=parcel({id:'town.'+i+'.'+(flank<0?2:4),type:kind,w:width,d:depth,h:flank<0?11:8}).rows as [number,string,string,number,number,number,number,number,number,number,number,number][]
 item(bx,-.58,bz,width+1.15,1.7,depth+.9,'box','stone');p[p.length-1].anchor=[cx+bx,cz+bz]
 for(const [dt,mat,shape,px,py,pz,a,b,c,ry,rx,rz] of parts){item(bx+px,py,bz+pz,a,b,c,shape,mat,dt,ry,rx,rz);p[p.length-1].anchor=[cx+bx,cz+bz]}
 // Entrances face the path, with public address plates, shared bench seats and
 // warm sheltered reading lights. None gets a knowledge ID or growth stage.
 item(bx-2,.58,bz+4.8,2.4,.19,.56,'box','wood',2)
 for(const k of [-.85,.85])item(bx-2+k,.27,bz+4.8,.21,.55,.46,'box','metal',2)
 item(bx+2.5,1.55,bz+4.8,.76,1.05,.14,'box','copper',2)
 item(bx+2.5,1.63,bz+4.9,.54,.63,.04,'box','chalk',2)
 // A little paved apron links each public hall with the street end.
 item((bx+x)/2,.04,(bz+z)/2,2.2,.2,Math.hypot(bx-x,bz-z),'box','tile',0,Math.atan2(bx-x,bz-z))
 }
 // Tree groves / boulders / reed banks stand beyond the turning plaza, not on parcels.
 for(let j=0;j<6;j++){const a=x+dx*(18+j*2)+dz*((j%3)-1)*4,b=z+dz*(18+j*2)-dx*((j%3)-1)*4;if(!clear(a,b,3))continue
 if(high||family==='polar-ice'||family==='volcanic-geothermal'){item(a,1,b,3+j%3,2+j%2,3,'rock',family==='polar-ice'?'chalk':'stone',1,j*.7)}
 else if(w){for(let k=0;k<3;k++)item(a+k*.28,1,b+k*.18,.2,1.6+k*.3,.2,'drum','leaf',1)}
 else{item(a,1.1,b,.61,2.2,.61,'drum','wood',1);item(a,3.4,b,3.8,3.5,3.2,'dome','leaf',1,j)}
 }}
 // Family-specific civic landmarks, placed beside (not on) an approach lane.
 // Built from functional components, rather than labels or coloured signboards.
 const civicRoles=high?['ridge-lookout','stair-shelter']:w?['ferry-landing','reed-jetty']:family==='temperate-coast'?['tide-crane','fish-market']:family==='polar-ice'?['wind-shelter','ice-observatory']:family==='arid-sandstone'?['cistern-court','shade-bazaar']:['heat-exchange','basalt-watch']
 const used:Pt[]=[]
 for(let k=0;k<civicRoles.length;k++){const road=paths[0];if(!road)break
  for(let j=0;j<road.length-1;j++){
   const idx=(k*3+j)%(road.length-1),[ax,az]=road[idx],[bx,bz]=road[idx+1],len=Math.hypot(bx-ax,bz-az)
   const dx=(bx-ax)/len,dz=(bz-az)/len,sign=k?1:-1,x=(ax+bx)/2+dz*11*sign,z=(az+bz)/2-dx*11*sign
   if(!clear(x,z,10)||used.some(([a,b])=>Math.hypot(a-x,b-z)<21)||p.some(q=>q.anchor&&Math.hypot(q.anchor[0]-cx-x,q.anchor[1]-cz-z)<18)||p.some(q=>q.shape==='lane'&&Math.hypot(q.x-cx-x,q.z-cz-z)<8))continue
   const from=p.length,id=civicRoles[k]
   item(x,.15,z,9,.75,7,'box',w?'wood':'stone')
   item(x-dz*6*sign,.07,z+dx*6*sign,2.4,.22,7,'box','tile',0,Math.atan2(dz,-dx))
   if(id==='tide-crane'||id==='heat-exchange'){
    item(x,2.9,z,1.15,5.5,1.15,'drum','metal');item(x+2.1,5.8,z,5.7,.45,.62,'box','copper');item(x+4.5,4.5,z,.09,2.5,.09,'drum','metal',1);item(x+4.5,3.2,z,.6,.3,.6,'box','copper',1)
    for(let n=0;n<3;n++)item(x-2.8,1+n*.64,z+.65*n,1.4,.67,1.1,'box','wood',1)
   }else if(id==='ridge-lookout'||id==='ice-observatory'||id==='basalt-watch'){
    item(x,1.45,z,5.5,2.8,5.5,'drum','stone');item(x,3.12,z,6.4,.45,6.4,'drum','chalk')
    for(const u of [-1,1])for(const v of [-1,1])item(x+u*1.8,4.4,z+v*1.8,.32,2.7,.32,'drum','copper',1)
    item(x,5.94,z,5.7,1.55,5.7,'dome','roof');for(let n=0;n<5;n++)item(x, .48+n*.44,z+4.7-n*.54,2.5,.55+n*.75,.74,'box','chalk',1)
   }else if(id==='ferry-landing'||id==='reed-jetty'){
    for(const side of [-1,1])for(let i=0;i<3;i++){item(x+3.7*side,1.1,z-2.6+i*2.6,.39,2.2,.39,'drum','wood');item(x+3.7*side,1.8,z-2.6+i*2.6,.65,.2,.65,'drum','copper',1)}
    item(x,1.62,z+2.1,4.6,2.65,2.2,'gable','roof');item(x,.78,z+1.9,3.6,.27,.65,'box','wood',1)
    if(k===0){item(x+2,2.4,z-1.7,.25,4.6,.25,'drum','metal');item(x+2,4.5,z-1.7,.62,.8,.62,'drum','lamp',1)}
   }else{
    for(const u of [-1,1])for(const v of [-1,1])item(x+u*3.3,1.9,z+v*2.3,.34,3.6,.34,'box','metal')
    item(x,4.2,z,8.6,1.8,6.8,'gable',id==='fish-market'?'copper':'roof')
    for(const n of [-1,0,1]){item(x+n*2.2,1,z,.94,1.4,2.5,'box','wood',1);item(x+n*2.2,1.81,z,1.34,.23,2.8,'box','tile',1)}
   }
   for(let n=from;n<p.length;n++)p[n].facility=id;used.push([x,z]);break
  }
 }
 // Route from a free parcel gate onto an actual existing street tile. The
 // walk uses an 4m grid outside reserved squares; blocked urban islands stay
 // unconnected instead of drawing a fictional road through another building.
 const lanes=p.filter(q=>q.shape==='lane')
 const way=new Map<string,Pt>()
 for(const v of lanes){const x=Math.round(v.x/4)*4,z=Math.round(v.z/4)*4;way.set(x+':'+z,[v.x,v.z])}
 const placed=new Set<string>()
 for(const plot of plots){
 const starts:Pt[]=[[16,0],[-16,0],[0,16],[0,-16]].map(([x,z])=>[Math.round((plot.x+x)/4)*4,Math.round((plot.z+z)/4)*4] as Pt).filter(([x,z])=>!occupied(x,z,1.35))
 const seen=new Map<string,number>(),queue=starts.map(([x,z])=>({x,z,parent:-1}));queue.forEach((v,i)=>seen.set(v.x+':'+v.z,i))
 let end=-1
 for(let i=0;i<queue.length&&i<6000;i++){const v=queue[i],key=v.x+':'+v.z
 if(way.has(key)){end=i;break}
 for(const [dx,dz] of [[4,0],[0,-4],[-4,0],[0,4]]){const x=v.x+dx,z=v.z+dz,k=x+':'+z
 if(seen.has(k)||Math.abs(x-cx)>184||Math.abs(z-cz)>184||occupied(x,z,1.35)||occupied((x+v.x)/2,(z+v.z)/2,1.35))continue
 seen.set(k,queue.length);queue.push({x,z,parent:i})}}
 if(end<0)continue
 for(let i=end;i>=0;i=queue[i].parent){const v=queue[i],n=v.parent<0?undefined:queue[v.parent];if(!n)break
 const k=Math.min(n.x,v.x)+':'+Math.min(n.z,v.z)+':'+(v.x!==n.x)
 if(placed.has(k))continue;placed.add(k);item((n.x+v.x)/2-cx,.04,(n.z+v.z)/2-cz,1.75,.22,4.10,'box','tile',0,v.x===n.x?0:Math.PI/2)
 }}
 // Shared courtyards and a continuous green belt at knowledge parcel gates:
 // the 24m squares remain completely empty of public construction.
 // Street trees/planted beds are real geometry, never painted onto a plot.
 const localPlots=plots.slice(0,32).sort((a,b)=>a.z-b.z||a.x-b.x)
 const fixed=p.filter(q=>q.anchor||q.facility||q.shape==='lane'||q.mat==='tile')
 const free=(x:number,z:number,r:number)=>!occupied(x,z,r)&&!fixed.some(q=>
  q.anchor?Math.hypot(q.anchor[0]-x,q.anchor[1]-z)<8+r:Math.hypot(q.x-x,q.z-z)<Math.min(5,.5*Math.hypot(q.w,q.d))+r)
 const usedGarden:Pt[]=[]
 function park(x:number,z:number,style:number,size:number){
  if(!free(x,z,size*.75)||usedGarden.some(([u,v])=>Math.hypot(u-x,v-z)<size+3))return false
  const a=x-cx,b=z-cz,treeColor=high?'pine':'leaf',soil=w?'reedbed':'moss'
  item(a,.01,b,size,.12,size*.72,'box',soil,0)
  item(a,.26,b,size*.97,.4,.4,'box','stone',1);item(a,.26,b-size*.35,size*.97,.4,.4,'box','stone',1)
  for(const side of [-1,1]){
   item(a+side*size*.26,.75,b-size*.17,.65,1.5,.65,'drum','wood',1)
   item(a+side*size*.26,2.05,b-size*.17,3.2,3.0,2.92,high?'cone':'dome',treeColor,1,side*.4)
   item(a+side*size*.3,.42,b+size*.24,1.4,.7,1.3,'dome','leaf',1)
  }
  // Open square center/bench, flowerbed, small brass public notice panel.
  item(a,.54,b+size*.22,2.6,.18,.63,'box','wood',1)
  for(const side of [-1,1])item(a+side*.9,.24,b+size*.22,.24,.48,.55,'box','metal',2)
  item(a+size*.39,1.15,b-size*.13,.22,2.2,.22,'drum','metal',1)
  item(a+size*.39,2.18,b-size*.13,.53,.55,.53,'box','lamp',1)
  for(let j=0;j<4;j++){item(a-size*.36+j*size*.24,.34,b+size*.38,.6,.43,.62,'dome',style%2?'flower':'copper',2)}
  usedGarden.push([x,z]);return true
 }
 for(const plot of localPlots){
  for(const side of [-1,1]){
   for(const x of [plot.x-5,plot.x+5])park(x,plot.z+side*20,side,7)
   // gates flank knowledge site and remain beyond its reserved boundary.
   for(const dx of [-8,8]){const x=plot.x+dx,z=plot.z+side*15.2
    if(free(x,z,1)){item(x-cx,.67,z-cz,.32,1.34,.32,'box','stone',1);item(x-cx,1.39,z-cz,.55,.28,.55,'box','copper',1)}}
  }
 }
 // Tree rows, intermittent rain gardens and pocket squares mark real street
 // progression, allowing the user to read proximity and routes in 3D.
 for(let j=0;j<lanes.length;j+=3){const lane=lanes[j],dx=Math.cos(lane.ry),dz=-Math.sin(lane.ry)
  for(const side of [-1,1]){const x=lane.x+dx*(side*8),z=lane.z+dz*(side*8)
   if(usedGarden.length<54)park(x,z,j,6)
  }}
 // Public pavilion at open edge of the first occupied row, capped at 4 so the
 // neighborhood is not an ownership fiction or a disconnected city copy.
 for(const plot of localPlots.slice(0,4)){
  for(const [dx,dz] of [[0,-32],[0,32],[-32,0],[32,0]]){
   const x=plot.x+dx,z=plot.z+dz;if(!free(x,z,8)||usedGarden.some(([a,b])=>Math.hypot(a-x,b-z)<10))continue
   const a=x-cx,b=z-cz;item(a,.1,b,9,.25,7,'box',w?'wood':'tile',0)
   for(const u of [-1,1])for(const v of [-1,1])item(a+u*3.5,1.8,b+v*2.5,.35,3.4,.35,'box','metal',0)
   item(a,3.9,b,9.3,1.6,7.3,'gable','roof',0)
   item(a,.75,b,3.8,.22,.8,'box','wood',1);item(a,1.15,b-2.6,4,.2,.68,'box','chalk',1)
   usedGarden.push([x,z]);break
  }
 }
 return p.filter(q=>!occupied(q.x,q.z,.5*Math.hypot(q.w,q.d)))
}
function shapes(){
 const dome=new T.SphereGeometry(.5,12,7,0,Math.PI*2,0,Math.PI/2);dome.scale(1,2,1);dome.translate(0,-.5,0)
 const s=new T.Shape();s.moveTo(-.5,-.5);s.lineTo(.5,-.5);s.lineTo(0,.5);s.closePath()
 const roof=new T.ExtrudeGeometry(s,{depth:1,bevelEnabled:false});roof.translate(0,0,-.5)
 return {box:new T.BoxGeometry(),lane:new T.BoxGeometry(),drum:new T.CylinderGeometry(.5,.5,1,12),gable:roof,dome,rock:new T.IcosahedronGeometry(.5,0),cone:new T.ConeGeometry(.5,1,10)}
}
export function createTownRenderer(){
 const geo=shapes(),material=new T.MeshStandardMaterial({roughness:.79}),probe=new T.Object3D(),end1=new T.Object3D(),end2=new T.Object3D(),tint=new T.Color()
 function populate(group:T.Group,pieces:Piece[],level:number,place:Place){
 const bins=new Map<string,Piece[]>();for(const p of pieces){if(p.level>level)continue;const key=p.shape in geo?p.shape:'box';if(!bins.has(key))bins.set(key,[]);bins.get(key)!.push(p)}
 for(const [key,ps] of bins){const m=new T.InstancedMesh(geo[key as keyof typeof geo],material,ps.length);m.name='public-town:'+key;m.userData.decorativeOnly=true
 // Local translations retain centimetre-scale render precision near the 36km globe.
 const origin=new T.Object3D();place(origin,ps[0].x,ps[0].z);m.position.copy(origin.position)
 ps.forEach((p,i)=>{if(p.anchor){place(probe,...p.anchor);probe.translateX(p.x-p.anchor[0]);probe.translateZ(p.z-p.anchor[1])}else{place(probe,p.x,p.z)}probe.translateY(p.y);probe.rotateY(p.ry);
 if(p.shape==='lane'){const dx=Math.sin(p.ry)*p.d*.5,dz=Math.cos(p.ry)*p.d*.5;place(end1,p.x-dx,p.z-dz);place(end2,p.x+dx,p.z+dz);probe.rotateX(-Math.atan2(end2.position.length()-end1.position.length(),p.d))}
 probe.rotateX(p.rx);probe.rotateZ(p.rz);probe.scale.set(p.w,p.h,p.d);probe.position.sub(m.position);probe.updateMatrix();m.setMatrixAt(i,probe.matrix);m.setColorAt(i,tint.setHex(palette[p.mat]?.[0]??({pine:0x3d6254,reedbed:0x788a51,moss:0x83996d,flower:0xc58979} as Record<string,number>)[p.mat]??0x959c88))})
 m.computeBoundingSphere();group.add(m)}
 }
 function clear(g:T.Group){g.traverse(o=>{if(o instanceof T.InstancedMesh)o.dispose()});g.clear()}
 return {populate,clear,dispose(){for(const g of Object.values(geo))g.dispose();material.dispose()}}
}
