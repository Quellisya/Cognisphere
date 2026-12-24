// Stable, synthetic fixture coordinates on A8's land; no product storage.
import {fixtureRegistry} from '../contract/registry.mjs';
export function nearestVisibleOpaque(ray,roots){
 for(const h of ray.intersectObjects(roots,true)){
  let visible=true;for(let k=h.object;k;k=k.parent)if(!k.visible){visible=false;break;}
  if(!visible||!h.object.isMesh)continue;
  const mat=Array.isArray(h.object.material)?h.object.material[h.face?.materialIndex??0]:h.object.material;
  if(mat?.visible===false||mat?.colorWrite===false||(mat?.transparent===true&&mat.opacity<.99))continue;
  return h.distance;
 }
 return Infinity;
}
export const TIERS=Object.freeze([100,1000,10000]);
export const PLANETS=Object.freeze([
 Object.freeze({id:'P-ML-01',galaxy:'G-AI',name:'机器学习',seed:41}),
 Object.freeze({id:'G0S:P-CSAPP',galaxy:'G0S:G-CSAPP',name:'计算机系统试验',seed:19031}),
 Object.freeze({id:'G0S:P-GENERIC',galaxy:'G0S:G-GENERIC',name:'潮汐声学试验',seed:49289})
]);
export const FIXTURE_LAYOUT=Object.freeze({originX:0,originZ:-2100});
const named=['缓存组索引','直接映射缓存','组相联缓存','缓存写策略','局部性','分块转置','虚拟页与页框','页表项','TLB','数据冒险'];
export function createScaleFixtureRegistry(){
 const start=performance.now();
 const registry=fixtureRegistry(10000,{layout:FIXTURE_LAYOUT,planetIds:PLANETS.map(p=>p.id),
  topics:['系统结构','存储与缓存','程序与数据','虚拟内存','并发','流水线'],staged:true});
 // Topic assignment belongs to the record and stays independent of mesh recipes.
 const csapp=registry.list({planetId:'G0S:P-CSAPP'});
 for(const [topic,labels] of [['存储与缓存',named.slice(0,6)],['虚拟内存',named.slice(6,9)],['流水线',named.slice(9)]]){
  const group=csapp.filter(r=>r.topicName===topic);
  labels.forEach((title,i)=>registry.rename(group[i].knowledgeId,title));
 }
 const map=new Map(PLANETS.map(p=>[p.id,p.name+'星球']));
 const records=registry.list().map(r=>({...r,planetName:map.get(r.planetId)}));
 return {registry,records,districts:registry.districts(),elapsedMs:performance.now()-start,count:records.length,synthetic:true,persistentWrites:0};
}
export function buildScaleFixture(){const {registry:_,...fixture}=createScaleFixtureRegistry();return fixture;}
export function plotFoundation(sample,x,z){
 let low=Infinity,high=-Infinity;
 for(const [dx,dz] of [[0,0],[-4.7,-3.7],[-4.7,3.7],[4.7,-3.7],[4.7,3.7],[-4.7,0],[4.7,0],[0,-3.7],[0,3.7]]){
  const y=sample(x+dx,z+dz).height;low=Math.min(low,y);high=Math.max(high,y);
 }
 const elevation=high+.16;
 // Extend below each edge; no detached meshes in hilly cells.
 return {elevation,depth:elevation-low+.24};
}
export function mixedDistrictCamera(T,{district,sample,point,tangent,legacyCenter}){
 const b=district.bounds,cx=(b.minX+b.maxX)/2,cz=(b.minZ+b.maxZ)/2;
 // Approach the existing open southwest field: no changed building/terrain or streaming budgets.
 const x=b.minX-45,z=b.minZ-88,y=sample(x,z).height+112;
 const position=point(x,y,z),districtCenter=[cx,sample(cx,cz).height+4,cz];
 const from=new T.Vector3(...position);
 const oldDirection=new T.Vector3(...legacyCenter).sub(from).normalize();
 const districtDirection=new T.Vector3(...point(...districtCenter)).sub(from).normalize();
 // Aim between the old city and real district, slightly favoring new building detail.
 const target=from.clone().add(oldDirection.lerp(districtDirection,.57).normalize().multiplyScalar(300)).toArray();
 return {position,target,up:tangent(x,z).up,coordinate:[x,y,z],altitude:y,districtCenter,fov:60};
}
export function chooseRepresentative(records,planetId){
 return records.find(r=>(!planetId||r.planetId===planetId)&&r.stage>=3)??records.find(r=>!planetId||r.planetId===planetId)??null;
}
export function terrainRoad(sample,point,d,span=8){
 const {minX,maxX,minZ,maxZ}=d.bounds,coords=[];
 // A second lane can add LOD signs; the exact district footprint does not require rendering every parcel.
 const corners=[[minX-10,minZ-10],[maxX+10,minZ-10],[maxX+10,maxZ+10],[minX-10,maxZ+10],[minX-10,minZ-10]];
 const ribbon=(x0,z0,x1,z1,w)=>{
  const len=Math.hypot(x1-x0,z1-z0),n=Math.ceil(len/span);
  if(!n)return;
  const dx=(z1-z0)*w/(2*len),dz=(x0-x1)*w/(2*len);
  const p=(x,z)=>point(x,sample(x,z).height+1.28,z);
  for(let i=0;i<n;i++){
   const a=i/n,b=(i+1)/n,xa=x0+(x1-x0)*a,xb=x0+(x1-x0)*b,za=z0+(z1-z0)*a,zb=z0+(z1-z0)*b;
   const u=p(xa+dx,za+dz),v=p(xa-dx,za-dz),s=p(xb+dx,zb+dz),t=p(xb-dx,zb-dz);
   coords.push(...u,...v,...s,...v,...t,...s);
  }
 };
 corners.slice(1).forEach(([x,z],i)=>ribbon(...corners[i],x,z,4.8));
 const cy=(minZ+maxZ)/2, cx=(minX+maxX)/2;
 ribbon(minX-10,cy,maxX+10,cy,3.2);
 // Short connector reaches across the contracted inter-district street gap, not through known plots.
 ribbon(cx,minZ-10,cx,minZ-24,4.2);
 ribbon(maxX+10,cy,maxX+28,cy,4.2);
 return coords;
}
