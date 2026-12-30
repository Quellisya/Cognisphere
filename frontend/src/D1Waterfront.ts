/** Waterfront is an optional projection of actual terrain, never a fake water decal.
 * Three families share construction primitives, but separate siting and civic details. */
import type {Piece} from './D1Town'
type Pt=[number,number]
export type WaterSample={water:boolean;waterSurface:number;waterDepth:number;hydrologyId?:string}
type Survey=(x:number,z:number)=>WaterSample&{height:number}
type Reserved=(x:number,z:number,r:number)=>boolean
const crossing:Record<string,Pt>={
 'temperate-coast':[470,80],'rocky-highland':[455,30],'wetland-archipelago':[430,-130]
}
export function waterfrontPlan(family:string,town:readonly Piece[],survey:Survey,reserved:Reserved){
 const c=crossing[family];if(!c)return undefined
 const lanes=town.filter(p=>p.shape==='lane')
 if(!lanes.length)return undefined
 const cached=new Map<string,ReturnType<Survey>>()
 function at(x:number,z:number){const k=x+':'+z;if(!cached.has(k))cached.set(k,survey(x,z));return cached.get(k)!}
 const good=(x:number,z:number,r=2)=>!reserved(x,z,r)&&!at(x,z).water&&!at(x-r,z).water&&!at(x+r,z).water&&!at(x,z-r).water&&!at(x,z+r).water
 const wet=(x:number,z:number)=>at(x,z).water&&at(x,z).waterDepth>.01&&!!at(x,z).hydrologyId
 type Transect={west:Pt;east:Pt;deck:number;span:number;waterPoints:number;surface:number;id:string}
 const transects:Transect[]=[];let transect:Transect|undefined
 for(const offset of [0,20,-20,40,-40,60,-60,100,-100]){
  const z=c[1]+offset,points:number[]=[]
  for(let x=c[0]-130;x<=c[0]+130;x+=3)if(wet(x,z))points.push(x)
  if(!points.length)continue
  const left=points[0],right=points.at(-1)!
  if(right-left<30||right-left>150||points.some((v,i)=>i&&v-points[i-1]>3))continue
  const a=left-9,b=right+9,west:Pt=[a,z],east:Pt=[b,z]
  if(!good(...west,4)||!good(...east,4)||Array.from({length:Math.ceil((b-a)/4)+1},(_,i)=>reserved(Math.min(b,a+i*4),z,3)).some(Boolean))continue
  const wa=at(a,z),ea=at(b,z),surface=Math.max(...points.map(x=>at(x,z).waterSurface))
  const deck=Math.max(surface+2,wa.height+.45,ea.height+.45)
  // No floating bridge when river cliffs are too steep: try another crossing.
  if(Math.max(deck-wa.height,deck-ea.height)>18)continue
  const candidate={west,east,deck,span:b-a,waterPoints:points.length,surface,id:at(points[Math.floor(points.length/2)],z).hydrologyId!}
  transects.push(candidate)
 }
 if(!transects.length)return undefined
 transects.sort((a,b)=>Math.abs(at(...a.west).height-at(...a.east).height)-Math.abs(at(...b.west).height-at(...b.east).height)||a.span-b.span)
 function findRoute(t:Transect){
 const {west}=t
 // Route from actual nearest town road to west abutment by land, following
 // contours with stepwise sloping sections rather than a straight floating slab.
 const source=[...lanes].sort((a,b)=>Math.hypot(a.x-west[0],a.z-west[1])-Math.hypot(b.x-west[0],b.z-west[1]))[0]
 const start:Pt=[source.x,source.z],end=west
 const queue:{p:Pt;parent:number}[]=[{p:start,parent:-1}],visited=new Set([start.map(n=>n.toFixed(1)).join(':')])
 let finish=-1
 const step=9
 const canWalk=(a:Pt,b:Pt)=>{const len=Math.hypot(a[0]-b[0],a[1]-b[1]),count=Math.ceil(len/2)
  let prev=at(...a).height
  for(let i=1;i<=count;i++){const x=a[0]+(b[0]-a[0])*i/count,z=a[1]+(b[1]-a[1])*i/count,h=at(x,z).height
   if(!good(x,z,1.5)||Math.abs(h-prev)>len/count*.8+.35)return false;prev=h}
  return true}
 for(let i=0;i<queue.length&&i<9000;i++){
  const a=queue[i].p
  if(Math.hypot(a[0]-end[0],a[1]-end[1])<step*1.5&&canWalk(a,end)){finish=i;break}
  // Consistent order, and exploration bounded to the one civic corridor.
  for(const [dx,dz] of [[step,0],[0,step],[0,-step],[-step,0],[step,step],[step,-step],[-step,step],[-step,-step]]){
   const b:Pt=[a[0]+dx,a[1]+dz],key=b.map(n=>n.toFixed(1)).join(':')
   if(visited.has(key)||b[0]<Math.min(start[0],end[0])-60||b[0]>end[0]+25||
      b[1]<Math.min(start[1],end[1])-200||b[1]>Math.max(start[1],end[1])+200)continue
   visited.add(key);if(canWalk(a,b))queue.push({p:b,parent:i})
  }
 }
 if(finish<0)return undefined
 const route:Pt[]=[end];for(let i=finish;i>=0;i=queue[i].parent)route.push(queue[i].p);route.reverse()
 return {route,source,start}
 }
 let found:ReturnType<typeof findRoute>
 for(const t of transects){found=findRoute(t);if(found){transect=t;break}}
 if(!found||!transect)return undefined
 const {west,east,deck,span}=transect,{route,source,start}=found
 const pieces:Piece[]=[],id=family==='temperate-coast'?'river-mouth-quay':family==='rocky-highland'?'spring-valley-crossing':'tidal-channel-boardwalk'
 const add=(x:number,y:number,z:number,w:number,h:number,d:number,shape:string,mat:string,level=0,ry=0,rx=0,rz=0)=>{
  const p:Piece={x,y,z,w,h,d,shape,mat,level,ry,rx,rz,facility:id};pieces.push(p)
 }
 // Land connector sections align to actual surface; no blue path or fake water.
 for(let i=1;i<route.length;i++){const a=route[i-1],b=route[i],len=Math.hypot(b[0]-a[0],b[1]-a[1]),n=Math.ceil(len/4)
  for(let j=0;j<n;j++){const t=(j+.5)/n,x=a[0]+(b[0]-a[0])*t,z=a[1]+(b[1]-a[1])*t
   if(!good(x,z,1.25))continue;add(x,.04,z,2,.22,len/n+.1,'lane','tile',0,Math.atan2(b[0]-a[0],b[1]-a[1]))}
 }
 // Bridge connects both banks at sample-constrained absolute deck height;
 // support posts are visibly immersed to waterline, with bank abutments.
 const count=Math.ceil(span/5.5),dx=span/count,width=family==='wetland-archipelago'?3.2:4.2
 for(let i=0;i<count;i++){const x=west[0]+dx*(i+.5),z=west[1],h=at(x,z).height,y=deck-h-.18
  add(x,y,z,dx+.09,.38,width,'box',family==='wetland-archipelago'?'wood':'stone',0)
  for(const s of [-1,1]){add(x,y+.64,z+s*width/2,dx+.1,.16,.19,'box','metal',1)
   if(i%2===0)add(x,y+.6,z+s*width/2,.24,1.04,.24,'drum','copper',1)}
  if(i%3===0){const foot=at(x,z);if(foot.water){
   const rise=Math.max(.4,deck-foot.waterSurface-.19)
   add(x,foot.waterSurface-foot.height-.18+rise/2,z,1.3,rise,1.6,'box','stone',0)
  }}
 }
 for(const [x,z] of [west,east]){
  const h=at(x,z).height,dy=deck-h-.18
  add(x,Math.max(.3,dy/2),z,4.5,Math.max(.6,dy),4.8,'box','stone',0)
  const sign=x===west[0]?-1:1
  const approach=Math.max(8,Math.ceil(Math.max(0,dy)*4))
  // Each riser is grounded at the actual sampled elevation and proceeds to
  // the deck. Never allow an approach spanning water or reserved parcels.
  for(let k=0;k<approach;k+=2){const xx=x+sign*(k+1)
   if(!good(xx,z,2))break
   const ah=at(xx,z).height,top=deck+(ah+.25-deck)*((k+1)/approach),rise=Math.max(.3,top-ah)
   add(xx,rise/2-.15,z,2.08,rise,3.8,'box','stone',0)
  }
  // Family-specific shelters on the dry embankment; an open sightline across
  // the real river remains. Their placement is tested independently of deck.
  const shelterX=x+sign*9,shelterZ=z-11
  if(good(shelterX,shelterZ,5)){
   add(shelterX,.12,shelterZ,8.3,.27,6.4,'box',family==='wetland-archipelago'?'wood':'stone')
   if(family==='rocky-highland'){
    add(shelterX,1.6,shelterZ,2.8,3.2,2.8,'drum','stone');add(shelterX,3.6,shelterZ,4.1,.85,4.1,'dome','roof')
    add(shelterX,1.15,shelterZ+2.1,3.8,1.05,1.25,'box','chalk',1)
    add(shelterX,1.5,shelterZ+2.6,1.1,.32,.43,'box','copper',1)
   }else{
    for(const u of [-1,1])for(const v of [-1,1])add(shelterX+u*3.2,1.5,shelterZ+v*2.1,.29,3,.29,'drum',family==='wetland-archipelago'?'wood':'metal')
    add(shelterX,3.4,shelterZ,8,1.4,6,'gable','roof')
    for(const q of [-1,1])add(shelterX+q*1.9,.7,shelterZ,2,.22,1.1,'box','wood',1)
    if(family==='temperate-coast'){
     // Dock cargo winch, wooden bollards and fish-market stall.
     add(shelterX+2.8,2,shelterZ+1.6,.55,4,.55,'drum','copper',1)
     add(shelterX+1.8,3.8,shelterZ+1.6,2.8,.25,.4,'box','metal',1)
    }
   }
  }
  // Paved embarkation area, route/backed board, lamp and low reed/boulder bank.
  for(const side of [-1,1]){const pz=z+side*7
   if(!good(x,pz,3))continue
   add(x,.12,pz,5.2,.27,4.2,'box',family==='wetland-archipelago'?'wood':'tile',0)
   add(x-1.4,1.4,pz,.3,2.8,.3,'drum','metal',1);add(x-1.4,2.8,pz,.7,.5,.7,'box','lamp',1)
   if(family==='rocky-highland')add(x+1.4,.85,pz,2.2,1.7,1.5,'rock','stone',1)
   else for(let j=0;j<4;j++)add(x+1.4+j*.21,.7,pz,.19,1.4,.18,'drum','leaf',1)
  }
 }
 // Include diagonal footprint bounds for every final bridge/step/amenity
 // piece, not only its centre. A conflict with an anonymous historical
 // reserve conservatively suppresses this optional public waterfront.
 if(pieces.some(p=>reserved(p.x,p.z,Math.hypot(p.w,p.d)/2)))return undefined
 return {pieces,bridge:{...transect,route,source,start,waterId:transect.id}}
}
