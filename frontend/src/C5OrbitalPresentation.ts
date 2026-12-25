import * as T from 'three'
import type {SceneBody,VisibleBody} from './V2RSceneModel'
import type {RouteLayout} from './V2RNavigationLayers'
export const silhouetteRadius=(item:VisibleBody)=>item.role==='core'?1.62:item.role==='galaxy'?1.82:item.role==='management-star'?2.38:item.role==='moon'?.49:1.10
export function orbitRouteLayout(items:readonly VisibleBody[],scopeId:string):RouteLayout{
 return {plane:scopeId?'xz':'xy',obstacles:items.map(v=>({position:v.xyz,radius:silhouetteRadius(v)})),...(scopeId?{view:{back:[4,18,26] as const,distances:[10,13,17,24,36,58]}}:{})}
}
/** The real source and destination are members of actual galaxies. In the
 * cross-world map their illustrative, transparent parent star clouds are
 * departure/arrival space, not solid management stars. Exclude precisely
 * those two real ancestor clouds, not arbitrary nearby objects. The core
 * and all unrelated visual bodies remain hard obstacles. */
export function transferRouteLayout(bodies:readonly SceneBody[],galaxies:readonly VisibleBody[],sourceId:string,targetId:string,source:readonly number[],target:readonly number[]):RouteLayout{
 const byId=new Map(bodies.map(b=>[b.id,b]))
 function rootGalaxy(id:string){
  let row=byId.get(id),root:string|undefined;const visited=new Set<string>()
  while(row&&!visited.has(row.id)){visited.add(row.id);if(row.kind==='星系')root=row.id;if(!row.parent)return root;row=byId.get(row.parent)}
 }
 const docking=new Set([rootGalaxy(sourceId),rootGalaxy(targetId)])
 const dx=target[0]-source[0],dy=target[1]-source[1],dz=target[2]-source[2]
 return {plane:Math.hypot(dx,dy)>=Math.hypot(dx,dz)?'xy':'xz',
  obstacles:[{position:[0,0,0],radius:.63},...galaxies.filter(v=>!docking.has(v.id)).map(v=>({position:v.xyz,radius:.83}))]}
}
/** Fit only the initial explicitly opened chart. Existing return pose and
 * user-driven pan/orbit/zoom are never normalized or re-centered afterwards. */
export function initialOrbitPose(items:readonly VisibleBody[],scopeId:string,aspect:number,fov=46){
 const target=new T.Vector3()
 if(!scopeId&&items.length>1){
  const xs=items.map(v=>v.xyz[0]),ys=items.map(v=>v.xyz[1])
  target.set(T.MathUtils.clamp((Math.min(...xs)+Math.max(...xs))/2,-3,3),T.MathUtils.clamp((Math.min(...ys)+Math.max(...ys))/2,-3,3),0)
 }
 const back=scopeId?new T.Vector3(4,18,26).normalize():new T.Vector3(0,0,1)
 const right=new T.Vector3(0,1,0).cross(back).normalize(),up=back.clone().cross(right).normalize(),v=Math.tan(T.MathUtils.degToRad(fov*.5)),h=v*Math.max(.18,aspect)
 let distance=items.length===1?11.5:12
 for(const item of items){
  const delta=new T.Vector3(...item.xyz).sub(target),r=silhouetteRadius(item),z=delta.dot(back)
  // Slight extra margin leaves room for real names and detouring light rails.
  distance=Math.max(distance,z+(Math.abs(delta.dot(up))+r+.72)*1.04/v,z+(Math.abs(delta.dot(right))+r+.72)*1.04/h)
 }
 return {position:target.clone().addScaledVector(back,Math.min(58,distance)).toArray(),target:target.toArray()}
}
export type LabelAnchor={key:string;x:number;y:number;radius:number;width:number;height:number;priority:number}
export type LabelPlacement={key:string;left:number;top:number;width:number;height:number;anchor:[number,number];leaderFrom:[number,number];leaderTo:[number,number]}
function rectOverlap(a:LabelPlacement,b:{left:number;top:number;width:number;height:number}){
 return a.left-4<b.left+b.width&&a.left+a.width+4>b.left&&a.top-4<b.top+b.height&&a.top+a.height+4>b.top
}
function hitsDisk(rect:{left:number;top:number;width:number;height:number},a:LabelAnchor){
 const x=T.MathUtils.clamp(a.x,rect.left,rect.left+rect.width),y=T.MathUtils.clamp(a.y,rect.top,rect.top+rect.height)
 return Math.hypot(x-a.x,y-a.y)<a.radius+3
}
/** Label slots are independently fitted in CSS pixels. No business or
 * 3D anchor is moved, and every displaced label retains an explicit leader. */
export function placeCelestialLabels(anchors:readonly LabelAnchor[],width:number,height:number){
 const chosen:LabelPlacement[]=[]
 const ordered=[...anchors].sort((a,b)=>a.priority-b.priority||a.key.localeCompare(b.key))
 for(const a of ordered){
  const margin=a.radius+7,w=a.width,h=a.height,W=w/2,H=h/2
  const candidates=[[a.x-W,a.y+margin],[a.x-W,a.y-margin-h],[a.x+margin,a.y-H],[a.x-margin-w,a.y-H],
    [a.x-W+Math.min(45,margin*.7),a.y+margin],[a.x-W-Math.min(45,margin*.7),a.y+margin],
    [a.x-W+Math.min(45,margin*.7),a.y-margin-h],[a.x-W-Math.min(45,margin*.7),a.y-margin-h]]
  for(const [left,top] of candidates){
   if(left<5||top<5||left+w>width-5||top+h>height-5)continue
   const box={left,top,width:w,height:h}
   if(anchors.some(b=>hitsDisk(box,b))||chosen.some(b=>rectOverlap(b,box)))continue
   const endX=T.MathUtils.clamp(a.x,left,left+w),endY=T.MathUtils.clamp(a.y,top,top+h),dx=endX-a.x,dy=endY-a.y,L=Math.hypot(dx,dy)
   const edge=Math.min(Math.max(0,L-1),a.radius*.94)
   const from:[number,number]=L?[a.x+dx/L*edge,a.y+dy/L*edge]:[a.x,a.y]
   chosen.push({key:a.key,...box,anchor:[a.x,a.y],leaderFrom:from,leaderTo:[endX,endY]});break
  }
 }
 return chosen
}
