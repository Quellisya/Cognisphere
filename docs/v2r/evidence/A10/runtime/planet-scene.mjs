/* Runtime orchestration of the approved A8 spherical terrain and A9 diagnostics.
   A10 does not modify, reload or replace its planet during manual flight. */
import {W,H,PLANET_ID,WORLD_ID,CENTER,RADIUS,placeAt,planetPoint,planetLocal,tangentAt,worldAPI,smooth,need} from '../../A8/runtime/world.mjs';
import {createLighting} from '../../A8/runtime/lighting.mjs';
import {buildTerrain,sampleTerrain,shore} from '../../A8/terrain/terrain.mjs';
import {createCity} from '../../A8/city/city.mjs';
import {createAtmosphere} from '../../A8/atmosphere/atmosphere.mjs';
import {createEnvironment} from '../../A8/environment/environment.mjs';
import {createNeighborhood} from '../../A9/neighborhood/neighborhood.mjs';
import {createCivilization} from '../../A9/civilization/civilization.mjs';
import {SITES} from '../../A9/runtime/site-plan.mjs';
import {createSession,SYNTHETIC_EPOCH} from '../../A9/runtime/session.mjs';
export {W,H,PLANET_ID,WORLD_ID,RADIUS,CENTER,SITES,sampleTerrain,planetPoint,planetLocal,tangentAt};
export const ORBIT_EXIT_ALT=22500;
export const ORBIT_FOV=56;

export function createSyntheticPreview(){
 const mem=new Map(),storage={getItem:k=>mem.get(k)??null,setItem:(k,v)=>mem.set(k,v)};
 const s=createSession({storage,clock:()=>SYNTHETIC_EPOCH});
 for(const action of ['sleep.prepare','time.20s','build.ai','build.practice','build.review','build.review','time.20s','build.shared.practice']){
  const r=s.intent(action);need(r?.ok,'隔离城市准备失败: '+action+' '+(r?.reason??''));
 }
 return s.view();
}
function isVisible(o){for(let q=o;q;q=q.parent)if(!q.visible)return false;return true;}
function buildingAncestor(m,allowed){
 for(let n=m;n;n=n.parent)if(allowed.has(n))return allowed.get(n);
 return null;
}
function matDim(o,scale,base){
 o.traverse(n=>{
  if(!n.isMesh||Array.isArray(n.material))return;
  if(!base.has(n)){
   const original=n.material;n.material=original.clone();base.set(n,{color:original.color?.clone(),emissive:original.emissiveIntensity});
  }
  const x=base.get(n);
  if(x.color&&n.material.color)n.material.color.copy(x.color).multiplyScalar(scale);
  if(x.emissive!=null)n.material.emissiveIntensity=x.emissive*scale;
 });
}
export async function createPlanetWorld({THREE:T,renderer,loadGLB,parseGLB}){
 const scene=new T.Scene();scene.name=WORLD_ID;
 const camera=new T.PerspectiveCamera(ORBIT_FOV,W/H,.24,288000);
 const terrain=buildTerrain(T,worldAPI);scene.add(terrain.group);
 const lighting=createLighting(T,scene,renderer),reflect=lighting.loadSkyReflection();
 const city=await createCity({THREE:T,loadGLB,placeAt});scene.add(city.root);
 const atmosphere=createAtmosphere(T,{scene,...worldAPI});scene.add(atmosphere.root);
 if(city.roofHeightAt)atmosphere.setRoofHeightQuery?.(city.roofHeightAt.bind(city));
 const context={THREE:T,loadGLB,parseGLB,world:worldAPI,terrain:{sampleTerrain,shore},city,sites:SITES};
 const neighborhood=await createNeighborhood(context);scene.add(neighborhood.root);
 const movement=await createCivilization(context);scene.add(movement.root);await reflect;
 const fixture=createSyntheticPreview(), plots=fixture.growth.plots;
 const verifies=new Map(plots.filter(p=>p.mastery!=null&&p.phase>=3).map(p=>[p.siteId,p]));
 const matrix=city.root.getObjectByName('math.matrix-multiplication.research-center');
 need(matrix,'找不到原版矩阵研究中心');
 const att=neighborhood.root.getObjectByName(SITES.ai.id);need(att,'找不到东台建筑');
 matrix.visible=verifies.has(SITES.matrix.id);
 const objects=new Map([[att,SITES.ai],[matrix,SITES.matrix]]);
 let state=null,frame=null,highlight=null;
 const colors=new WeakMap(),raycaster=new T.Raycaster();
 const anchors=Object.fromEntries(Object.values(SITES).filter(s=>s.id.startsWith(PLANET_ID+'|')).map(s=>[s.id,planetPoint(s.x,sampleTerrain(s.x,s.z).height+5.8,s.z)]));
 const env=createEnvironment({storage:null,now:()=>SYNTHETIC_EPOCH});
 env.apply(PLANET_ID,{type:'preset',preset:'noon',biomeId:'civic-lowland'});
 function update(p,t,dt,opt={}){
  const local=p.coordinate,alt=local[1],near=Math.max(.24,alt*.00032),fov=46+10*smooth(13500,41500,alt);
  if(opt.preserveCamera!==true){
   camera.position.fromArray(p.position);camera.up.fromArray(p.up);camera.lookAt(...p.target);
   camera.near=near;camera.fov=fov;camera.updateProjectionMatrix();camera.updateMatrixWorld();
  }
  const viewed=sampleTerrain(local[0],local[2]),e=env.frame(PLANET_ID,String(viewed.biome));
  frame={...e,elapsedSec:t,scenicTimeSec:t,nightFraction:1-e.daylight};
  terrain.update?.(frame);city.update?.(local,frame,dt);lighting.update(frame,local,camera);
  atmosphere.update({elapsed:t,dt,altitude:alt,local,world:p.position,camera,environment:frame,sunDirection:frame.sunDirection,nightFraction:frame.nightFraction});
  const d={plots,cameraLocal:local,environment:frame,timeSec:t,dt,view:fixture,activeCamera:'A10.live'};
  neighborhood.update?.(d);movement.update?.(d);
  state={local:local.slice(),phase:p.phase};
 }
 function pick(ndc){
  if(!state||state.local[1]>900)return null;
  raycaster.setFromCamera(ndc,camera);
  // Unverified plots/ornaments and the central mechanical landmark are not knowledge entrances.
  // Raycast displayed geometry; reject hidden descendants and nearer remaining city or terrain.
  const hits=raycaster.intersectObjects([city.root,terrain.group,neighborhood.root],true);
  let best=null;
  for(const h of hits){
   if(!h.object.isMesh||!isVisible(h.object))continue;
   const s=buildingAncestor(h.object,objects);
   if(!s)break;
   if(verifies.has(s.id)){
    best={id:s.id,key:s.knowledgeId,name:s.label,mesh:h.object.name||h.object.uuid,distance:h.distance,point:h.point.toArray(),verified:true,
      faceIndex:h.faceIndex??null};break;
   }
  }
  return best;
 }
 function setFocus(ids=null){
  highlight=ids==null?null:[...ids];
  for(const [o,s] of objects)matDim(o,ids==null||ids.includes(s.id)?1:.32,colors);
 }
 function previewInto(root,radius){
  // Both flight and galaxy are driven by the same explicit geodetic mesh.
  // The preview uses the very same position/normal attributes, with a similarity transform.
  const transform=new T.Group();transform.name='P-ML-01/A10.shared-terrain-preview';
  transform.scale.setScalar(radius/RADIUS);
  const datum=new T.Group();datum.position.set(-CENTER[0],-CENTER[1],-CENTER[2]);
  const globe=terrain.group.clone(true),houses=city.root.clone(true);
  datum.add(globe,houses);transform.add(datum);root.add(transform);
  return {transform,sharedGeometry:terrain.group.children.some((c,i)=>c.geometry&&c.geometry===globe.children[i]?.geometry),hasCity:true};
 }
 const identity=()=>{
  const geometry=terrain.group.children.filter(o=>o.geometry).map(o=>({name:o.name,positionCount:o.geometry.attributes.position.count,indexCount:o.geometry.index?.count??0}));
  return {terrainId:terrain.group.name,sceneId:WORLD_ID,planetId:PLANET_ID,identity:geometry,landmarkLocal:city.anchors.landmark,
    landmarkWorld:planetPoint(...city.anchors.landmark),radius:RADIUS,center:CENTER,plotAnchors:anchors,replacedLots:neighborhood.describe().replacedLots};
 };
 const describe=()=>({identity:identity(),state,environment:frame,atmosphere:atmosphere.describe?.(),lighting:lighting.describe(),highlight,
   previewFixture:{certified:[...verifies].map(([key,p])=>({id:key,mastery:p.mastery,phase:p.phase})),formalWorkspaceReads:0,formalWorkspaceWrites:0},collisionBoxes:city.collisionBoxes.length});
 return {scene,camera,anchors,city,terrain,movement,neighborhood,objects,describe,identity,update,pick,setFocus,previewInto,
  sampleTerrain,cloudDensity:()=>atmosphere.describe?.()?.insideCloud??null,collisionBoxes:city.collisionBoxes,dispose(){neighborhood.dispose?.();movement.dispose?.();city.dispose?.();atmosphere.dispose?.();}};
}
