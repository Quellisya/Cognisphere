import * as T from 'three'
export type NavigationEndpoint={position:readonly [number,number,number];normal?:readonly [number,number,number];planetId?:string;portal?:boolean;label?:string;visualRadius?:number}
export type NavigationEdge={id?:string;node:string;target:string;kind:string;status?:string;state?:string}
export type LayerKey='relations'|'jump'|'learning'|'candidates'|'pending'
type LayerVisibility=Partial<Record<LayerKey,boolean>>
type Resolver=(id:string)=>NavigationEndpoint|undefined
type Jump={from:string;to:string}
export const LEGENDS={
 pending:{label:'待复核关系',pattern:'灰色中断线 ×',color:0xa9afb9},
 relations:{label:'正式知识航道',pattern:'双实线 →',color:0xf4cca0},
 jump:{label:'自由跃迁（临时）',pattern:'短虚线 ➤',color:0x9bb8fd},
 learning:{label:'学习顺序',pattern:'长虚线 01',color:0xdaf9dc},
 candidates:{label:'候选关系（不可导航）',pattern:'灰色点线 · 不可航行',color:0xb8bec6},
} as const
const inactive=new Set(['invalid','pending','candidate','review','revoked','ignored','dismissed','proposed','待复核','失效','待证','候选','未确认'])
export function isFormal(edge:NavigationEdge){
 return !!edge.id&&edge.node!==edge.target&&edge.kind!=='投影'&&!inactive.has(edge.status??'')&&!inactive.has(edge.state??'')
}
// A durable but unproven relation is neither an admitted route nor a candidate.
export function isPending(edge:NavigationEdge){
 return !!edge.id&&edge.node!==edge.target&&edge.kind!=='投影'&&(edge.status==='pending'||edge.state==='pending')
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
export type RouteLayout={
 plane:'xy'|'xz';
 obstacles?:readonly {position:readonly [number,number,number];radius:number}[]
 // Conservative camera projection checks for a physical central object in
 // the normal tilted galaxy/planet view. World-space obstacles remain active.
 view?:{back:readonly [number,number,number];distances:readonly number[]}
}
export type RouteDisplayOptions={layout:RouteLayout;layer:LayerKey;trim?:boolean}
const laneWeights:Record<LayerKey,number>={relations:1,jump:2,learning:3,candidates:4,pending:5}
function flat(v:T.Vector3,plane:RouteLayout['plane']){return new T.Vector2(v.x,plane==='xy'?v.y:v.z)}
function unflat(v:T.Vector2,height:number,plane:RouteLayout['plane']){return plane==='xy'?new T.Vector3(v.x,v.y,height):new T.Vector3(v.x,height,v.y)}
function segmentClearanceSquared(a:T.Vector2,b:T.Vector2,p:T.Vector2){
 const dx=b.x-a.x,dy=b.y-a.y,d=dx*dx+dy*dy
 const t=d?T.MathUtils.clamp(((p.x-a.x)*dx+(p.y-a.y)*dy)/d,0,1):0
 const ex=a.x+dx*t-p.x,ey=a.y+dy*t-p.y
 return ex*ex+ey*ey
}
function trimEnds(points:T.Vector3[],start:T.Vector3,end:T.Vector3,r0:number,r1:number){
 const result=points.map(p=>p.clone())
 function trim(pts:T.Vector3[],anchor:T.Vector3,radius:number){
  if(radius<=0||pts.length<2)return pts
  const index=pts.findIndex(p=>p.distanceTo(anchor)>=radius)
  if(index<=0)return index===0?pts:[]
  const a=pts[index-1],b=pts[index];let lo=0,hi=1
  for(let j=0;j<16;j++){const mid=(lo+hi)*.5;if(a.clone().lerp(b,mid).distanceTo(anchor)>=radius)hi=mid;else lo=mid}
  return [a.clone().lerp(b,hi),...pts.slice(index)]
 }
 return trim(trim(result,start,r0).reverse(),end,r1).reverse()
}
/** View-only curved lanes run around the true display silhouettes. The
 * movement path uses exactly the same curve, without visual endpoint trim.
 * The true source and destination (including their 3D heights) never move. */
export function planarRoutePoints(a:NavigationEndpoint,b:NavigationEndpoint,scale:number,steps:number,options:RouteDisplayOptions){
 const start=vec(a.position),end=vec(b.position),plane=options.layout.plane,A=flat(start,plane),B=flat(end,plane)
 const axis=B.clone().sub(A),distance=axis.length();if(distance<scale*.01||!Number.isFinite(distance))return []
 axis.normalize();const side=new T.Vector2(-axis.y,axis.x)
 // Keep each family in its own stable lane. Reversed formal directions also
 // receive opposite bends instead of reusing exactly the same directed rail.
 const canonical=axis.x<-.001||(Math.abs(axis.x)<=.001&&axis.y<0)?-1:1
 const tier=laneWeights[options.layer],gap=Math.max(scale*2.05,Math.min(.94,distance*.052))
 const preferred=options.layer==='relations'?1:options.layer==='jump'?-canonical:options.layer==='learning'||options.layer==='pending'?canonical:-canonical
 const amplitude=gap*(.88+.62*(tier-1))
 const obstacles=(options.layout.obstacles??[]).flatMap(o=>{
  if(!Number.isFinite(o.radius)||o.radius<=0)return []
  const world=vec(o.position),pos=flat(world,plane),endpointDistance=Math.min(pos.distanceTo(A),pos.distanceTo(B))
  // An endpoint can lie inside its own parent in projection; don't demand
  // clearing that parent before the true departure/arrival. Otherwise retain
  // EVERY physical radius, but taper only the optional clearance margin near
  // a real endpoint. R06: target distance 1.08799, galaxy radius .83, expanded
  // margin 1.118 made all geometrically valid curves impossible at arrival.
  if(endpointDistance<=o.radius+1e-7)return []
  const expanded=o.radius+Math.max(.15,scale*.6)+gap*.34*(tier-1)
  return [{position:pos,world,physicalRadius:o.radius,radius:Math.max(o.radius,Math.min(expanded,endpointDistance-.014))}]
 })
 function path(amount:number,sign:number){
  const rows:T.Vector2[]=[]
  for(let i=0;i<=steps;i++){const t=i/steps;rows.push(A.clone().lerp(B,t).addScaledVector(side,sign*amount*Math.sin(Math.PI*t)**1.15))}
  return rows
 }
 const h0=plane==='xy'?start.z:start.y,h1=plane==='xy'?end.z:end.y
 const worldRows=(rows:T.Vector2[])=>rows.map((v,i)=>i===0?start.clone():i===steps?end.clone():unflat(v,T.MathUtils.lerp(h0,h1,i/steps),plane))
 // For the tilted XZ chart, the projection is foreshortened. A physical
 // sphere can otherwise appear pierced even when the world-space curve is
 // outside it. Choose a stable physically clear curve which also respects
 // its projected central silhouette at normal near/far viewing distances.
 const view=options.layout.view
 const back=view?vec(view.back).normalize():undefined,right=back?new T.Vector3(0,1,0).cross(back).normalize():undefined,up=back&&right?back.clone().cross(right).normalize():undefined
 function projectedClear(rows:T.Vector2[]){
  if(!view||!back||!right||!up)return true
  const central=obstacles.filter(o=>o.world.lengthSq()<.04);if(!central.length)return true
  const world=worldRows(rows)
  for(const distance of view.distances){
   const project=(p:T.Vector3)=>{const depth=distance-p.dot(back);return depth>.08?new T.Vector2(p.dot(right)/depth,p.dot(up)/depth):undefined}
   const projected=world.map(project),first=projected[0],last=projected.at(-1)
   if(!first||!last)continue
   for(const o of central){
    const c=project(o.world),depth=distance-o.world.dot(back)
    if(!c||depth<=o.radius+.05)continue
    const physical=o.physicalRadius/Math.sqrt(depth*depth-o.physicalRadius*o.physicalRadius)
    const nearEndpoint=Math.min(c.distanceTo(first),c.distanceTo(last))
    if(nearEndpoint<=physical)continue // true endpoint is behind/inside the projected body at this view; physically clear only.
    const radius=Math.max(physical,Math.min(o.radius/Math.sqrt(depth*depth-o.radius*o.radius),nearEndpoint-.0006))
    for(let i=1;i<projected.length;i++){
     const p=projected[i-1],q=projected[i]
     if(p&&q&&segmentClearanceSquared(p,q,c)<radius*radius)return false
    }
   }
  }
  return true
 }
 function clear(rows:T.Vector2[]){
  return obstacles.every(o=>rows.every((p,i)=>i===0||segmentClearanceSquared(rows[i-1],p,o.position)>=o.radius*o.radius))&&projectedClear(rows)
 }
 function attempt(sign:number){
  let amount=amplitude;const limit=Math.max(18*scale,distance*1.45,amplitude+gap*20)
  for(let tries=0;tries<100&&amount<=limit;tries++,amount+=gap*.30){const rows=path(amount,sign);if(clear(rows))return {amount,rows}}
  return undefined
 }
 let chosen=attempt(preferred)
 if(!chosen||chosen.amount>Math.max(distance*.5,amplitude+gap*5)){
  const alternate=attempt(-preferred)
  if(alternate&&(!chosen||alternate.amount+gap*.8<chosen.amount))chosen=alternate
 }
 // If a dense projection genuinely cannot fit a clear path, don't draw a
 // false path through a solid object. The formal row remains inspectable.
 if(!chosen)return []
 const points=worldRows(chosen.rows)
 if(!options.trim)return points
 const extra=options.layer==='candidates'||options.layer==='pending'?scale*.75:0
 return trimEnds(points,start,end,Math.min((a.visualRadius??0)+extra,distance*.23),Math.min((b.visualRadius??0)+extra,distance*.23))
}
/** Shared route geometry. Spherical endpoints with normals stay above the very
 * same physical planet, while galaxy-map endpoints use their display space. */
export function routePoints(a:NavigationEndpoint,b:NavigationEndpoint,scale=1,steps=64,display?:RouteDisplayOptions){
 if(display)return planarRoutePoints(a,b,scale,steps,display)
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
function candidateGlyphTexture(diamond:boolean){
 const side=32,rgba=new Uint8Array(side*side*4)
 for(let y=0;y<side;y++)for(let x=0;x<side;x++){
  const dx=(x+.5)/side*2-1,dy=(y+.5)/side*2-1,r=diamond?Math.abs(dx)+Math.abs(dy):Math.hypot(dx,dy),i=(y*side+x)*4
  // Neutral pale-grey ring with dark outlines, not a luminous star. Keep
  // both ends hollow to show an unconfirmed, non-traversable relationship.
  const border=r<.97&&r>.38
  const white=r<.82&&r>.53
  const value=white?255:22;rgba[i]=rgba[i+1]=rgba[i+2]=value;rgba[i+3]=border?255:0
 }
 const texture=new T.DataTexture(rgba,side,side,T.RGBAFormat);texture.magFilter=T.LinearFilter;texture.minFilter=T.LinearFilter;texture.needsUpdate=true;return texture
}
export function makeNavigationLayers({resolve,scale=1,layout,arrowScale}:{resolve:Resolver;scale?:number;layout?:RouteLayout;arrowScale?:(position:T.Vector3)=>number}){
 if(!Number.isFinite(scale)||scale<=0)throw Error('invalid navigation scale')
 const root=new T.Group();root.name='navigation-layers-read-only'
 const arrows=new Set<T.Mesh>()
 const groups:Record<LayerKey,T.Group>={relations:new T.Group(),jump:new T.Group(),learning:new T.Group(),candidates:new T.Group(),pending:new T.Group()}
 const visible:Record<LayerKey,boolean>={relations:true,jump:true,learning:true,candidates:false,pending:true}
 const rendered:Record<LayerKey,Set<string>>={relations:new Set(),jump:new Set(),learning:new Set(),candidates:new Set(),pending:new Set()}
 const materials=Object.fromEntries(Object.entries(LEGENDS).map(([k,l])=>[k,new T.LineBasicMaterial({color:l.color,depthTest:true,transparent:true,opacity:k==='candidates'?.93:.98})])) as Record<LayerKey,T.LineBasicMaterial>
 const glow=Object.fromEntries(Object.entries(LEGENDS).map(([k,l])=>[k,new T.MeshBasicMaterial({color:l.color,transparent:true,opacity:k==='candidates'?.18:.22,depthWrite:false,side:T.DoubleSide,blending:T.AdditiveBlending})])) as Record<LayerKey,T.MeshBasicMaterial>
 const candidateDotTexture=candidateGlyphTexture(false),candidateEndTexture=candidateGlyphTexture(true)
 const candidateDots=new T.PointsMaterial({color:0xd2d6dc,map:candidateDotTexture,size:5.2,sizeAttenuation:false,transparent:true,alphaTest:.05,depthWrite:false})
 const candidateEnds=new T.PointsMaterial({color:0xd2d6dc,map:candidateEndTexture,size:13,sizeAttenuation:false,transparent:true,alphaTest:.05,depthWrite:false})
 const filled=Object.fromEntries(Object.entries(LEGENDS).map(([k,l])=>[k,new T.MeshBasicMaterial({color:l.color})])) as Record<LayerKey,T.MeshBasicMaterial>
 for(const key of Object.keys(groups) as LayerKey[]){groups[key].name=key+'-navigation-layer';groups[key].visible=visible[key];root.add(groups[key])}
 function clear(key:LayerKey){const g=groups[key];g.traverse(n=>{if(n instanceof T.Mesh)arrows.delete(n);if(n instanceof T.Line||n instanceof T.Mesh||n instanceof T.Points)n.geometry.dispose()});g.clear();rendered[key].clear()}
 function track(obj:T.Object3D,key:LayerKey,id:string){
  obj.userData.navigationId=id;obj.userData.navigationLayer=key
  obj.onAfterRender=()=>{if(groups[key].visible)rendered[key].add(id)}
 }
 function lines(points:T.Vector3[],key:LayerKey,id:string,dashed=false){
  if(points.length<2)return
  const p:T.Vector3[]=[]
  for(let i=0;i<points.length-1;i++){
   const active=key==='pending'?(Math.abs(i-(points.length-1)/2)>3&&i%7<4):!dashed||(key==='candidates'?i%5===0:key==='jump'?i%5<2:i%12<8)
   if(active)p.push(points[i],points[i+1])
  }
  const line=new T.LineSegments(new T.BufferGeometry().setFromPoints(p),materials[key])
  track(line,key,id);groups[key].add(line)
  // Two thin crossed emissive ribbons around each true line segment. One
  // bounded geometry per rail, not a heavy object for every dash. In a
  // grayscale view the original solid/dashed/dotted silhouettes remain clear.
  const width=scale*(key==='candidates'?.075:.10),vertices:number[]=[]
  for(let i=0;i+1<p.length;i+=2){
   const a=p[i],b=p[i+1],t=b.clone().sub(a).normalize()
   const n=t.clone().cross(Math.abs(t.y)<.93?new T.Vector3(0,1,0):new T.Vector3(1,0,0)).normalize()
   for(const side of [n,t.clone().cross(n).normalize()]){
    const d=side.multiplyScalar(width),al=a.clone().add(d),ar=a.clone().sub(d),bl=b.clone().add(d),br=b.clone().sub(d)
    for(const v of [al,ar,bl,ar,br,bl])vertices.push(v.x,v.y,v.z)
   }
  }
  const halo=new T.Mesh(new T.BufferGeometry().setAttribute('position',new T.Float32BufferAttribute(vertices,3)),glow[key]);halo.name='thin-navigation-light';halo.raycast=()=>{};track(halo,key,id);line.add(halo)
  if(key==='candidates'){
   // Consistent chain of open neutral-grey dots and two larger undirected
   // hollow diamonds. Screen-size glyphs stay legible even among star dust.
   const dots=points.filter((_,i)=>i>0&&i<points.length-1&&i%4===0)
   if(dots.length){const marks=new T.Points(new T.BufferGeometry().setFromPoints(dots),candidateDots);marks.name='candidate-grey-open-dot-chain';marks.raycast=()=>{};track(marks,key,id);line.add(marks)}
   const endcaps=new T.Points(new T.BufferGeometry().setFromPoints([points[0],points.at(-1)!]),candidateEnds);endcaps.name='candidate-grey-hollow-endpoints';endcaps.raycast=()=>{};track(endcaps,key,id);line.add(endcaps)
  }
 }
 function arrow(points:T.Vector3[],key:LayerKey,id:string){
  const i=Math.max(1,Math.min(points.length-1,Math.floor(points.length*.73))),p=points[i],forward=p.clone().sub(points[Math.max(0,i-2)]).normalize()
  // An open, slender compass chevron with crossed fins, not a solid
  // navigation cone. Its positive Y axis still represents actual direction.
  const parts:number[]=[],w=layout ? .42 : scale*.36,h=layout ? .50 : scale*.50
  for(const [ux,uz] of [[1,0],[0,1]])for(const sign of [-1,1]){
   const v=(x:number,y:number)=>[ux*x,y,uz*x]
   parts.push(...v(0,h),...v(sign*w,-h),...v(sign*w*.26,-h*.35))
  }
  const g=new T.BufferGeometry().setAttribute('position',new T.Float32BufferAttribute(parts,3));g.computeVertexNormals()
  const cone=new T.Mesh(g,filled[key]);cone.material.side=T.DoubleSide;cone.name='slender-direction-chevron'
  cone.position.copy(p);cone.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),forward)
  track(cone,key,id);groups[key].add(cone);if(layout)arrows.add(cone)
 }
 function portal(endpoint:NavigationEndpoint,key:LayerKey,id:string){
  if(!endpoint.portal)return
  // Off-world marker is explicitly a gateway, never a building or a fake target
  // on the origin planet. It receives no knowledge pick ID.
  const marker=new T.Group();marker.position.fromArray(endpoint.position)
  // Hollow gateway with a fine iris and opposing rings; never a solid
  // octahedron or giant destination block. The true anchor is unchanged.
  for(let j=0;j<3;j++){
   const ring=new T.Mesh(new T.TorusGeometry(scale*(.67+j*.19),scale*(j===1?.055:.036),6,48),j===1?glow[key]:filled[key])
   ring.rotation.set(j===2?Math.PI/2:.25*j,j===2?.25:.45*j,0);ring.raycast=()=>{};track(ring,key,id);marker.add(ring)
  }
  marker.name='off-world-navigation-portal';marker.userData.portal=true;marker.userData.label=endpoint.label??'跨域入口'
  track(marker,key,id);groups[key].add(marker)
 }
 function addRoute(key:LayerKey,id:string,a:NavigationEndpoint,b:NavigationEndpoint){
  const p=routePoints(a,b,scale,64,layout?{layout,layer:key,trim:true}:undefined)
  if(p.length<2)return
  // Real planetary world: keep the original spherical altitude and fan
  // nonformal layers gently sideways between the unchanged endpoint anchors.
  if(!layout&&key!=='relations')for(let i=1;i<p.length-1;i++){
   const t=i/(p.length-1),d=p[Math.min(i+1,p.length-1)].clone().sub(p[Math.max(i-1,0)]),n=normalAt(a,b,t)
   const side=d.cross(n).normalize(),height=p[i].length(),sphere=!!(a.normal&&b.normal&&height>1000)
   const lane=key==='jump'?-1.6:key==='learning'?1.8:key==='pending'?3.9:-3.3
   p[i].addScaledVector(side,Math.sin(Math.PI*t)*scale*lane)
   if(sphere)p[i].normalize().multiplyScalar(height)
  }
  if(key==='relations'){
   // A visible double line is distinguishable even without color.
   const offsets=(sign:number)=>p.map((v,i)=>{
    const tangent=p[Math.min(i+1,p.length-1)].clone().sub(p[Math.max(i-1,0)])
    const normal=layout?(layout.plane==='xy'?new T.Vector3(0,0,1):new T.Vector3(0,1,0)):normalAt(a,b,i/(p.length-1))
    const side=tangent.cross(normal).normalize()
    if(side.lengthSq()<1e-6)side.set(1,0,0)
    return v.clone().addScaledVector(side,sign*scale*(layout ? .43 : .32))
   })
   lines(offsets(1),key,id);lines(offsets(-1),key,id)
  }else lines(p,key,id,true)
  if(key==='pending'){
   // Visible interruption in the actual lane, never an arrow or gateway.
   // Crossed thin bars in the path plane mark unavailable reasoning/travel.
   const i=Math.floor(p.length/2),center=p[i],tangent=p[i+1].clone().sub(p[i-1]).normalize()
   const normal=layout?(layout.plane==='xy'?new T.Vector3(0,0,1):new T.Vector3(0,1,0)):normalAt(a,b,.5)
   const side=tangent.clone().cross(normal).normalize()
   const size=layout?scale*1.6:scale*1.2,spans:T.Vector3[]=[]
   for(const sign of [-1,1]){
    const axis=tangent.clone().addScaledVector(side,sign).normalize().multiplyScalar(size)
    spans.push(center.clone().sub(axis),center.clone().add(axis))
   }
   const stop=new T.LineSegments(new T.BufferGeometry().setFromPoints(spans),materials.pending)
   stop.name='pending-unverified-interruption';stop.raycast=()=>{};track(stop,'pending',id);groups.pending.add(stop)
  }else if(key!=='candidates'){arrow(p,key,id);portal(a,key,id);portal(b,key,id)}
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
 function setPending(edges:readonly NavigationEdge[]){
  clear('pending');const seen=new Set<string>()
  for(const edge of edges){
   if(!isPending(edge)||seen.has(edge.id!))continue
   const a=resolve(edge.node),b=resolve(edge.target)
   if(!valid(a)||!valid(b))continue
   seen.add(edge.id!);addRoute('pending',edge.id!,a,b)
  }
 }
 function setCandidates(edges:readonly NavigationEdge[]){
  clear('candidates');const seen=new Set<string>()
  for(const edge of edges){
   if(!edge.id||edge.status!=='candidate'||edge.node===edge.target||seen.has(edge.id))continue
   const a=resolve(edge.node),b=resolve(edge.target)
   if(!valid(a)||!valid(b))continue
   seen.add(edge.id);addRoute('candidates',edge.id,a,b)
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
  const seen=new Set<number>(),visualCounts=new Map<string,number>()
  for(let i=0;i<steps.length;i++){
   const step=steps[i],n=step.number
   if(!Number.isInteger(n)||n<1||seen.has(n))continue
   seen.add(n)
   const a=resolve(step.id);if(!valid(a))continue
   const id='learning:'+n+':'+step.id
   const mark=new T.LineSegments(digits(n,scale*.8),materials.learning)
   mark.position.fromArray(a.position);const localNormal=a.normal?vec(a.normal).normalize():new T.Vector3(0,1,0)
   mark.position.addScaledVector(localNormal,scale*2.8)
   const duplicate=visualCounts.get(step.id)??0;visualCounts.set(step.id,duplicate+1)
   if(duplicate){const side=localNormal.clone().cross(Math.abs(localNormal.z)<.9?new T.Vector3(0,0,1):new T.Vector3(0,1,0)).normalize();mark.position.addScaledVector(side,scale*1.8*duplicate)}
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
 function updateVisualScale(){if(!arrowScale)return;for(const arrow of arrows){const size=arrowScale(arrow.position);if(Number.isFinite(size)&&size>0)arrow.scale.setScalar(size)}}
 function setVisible(next:LayerVisibility){for(const key of Object.keys(groups) as LayerKey[])if(typeof next[key]==='boolean'){visible[key]=next[key]!;groups[key].visible=visible[key];if(!visible[key])rendered[key].clear()}}
 return {root,setRelations,setCandidates,setPending,setJump,setLearning,setLearningTransfer,setVisible,updateVisualScale,clearDrawn(){for(const ids of Object.values(rendered))ids.clear()},
 drawn(){return {relations:[...rendered.relations],jump:[...rendered.jump],learning:[...rendered.learning],candidates:[...rendered.candidates],pending:[...rendered.pending]}},
 dispose(){for(const key of Object.keys(groups) as LayerKey[]){clear(key);materials[key].dispose();filled[key].dispose();glow[key].dispose()}candidateDots.dispose();candidateEnds.dispose();candidateDotTexture.dispose();candidateEndTexture.dispose();root.removeFromParent()}}
}

