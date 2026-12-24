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
import {createVisualLayer} from '../visual/visual.mjs';
import {stageSequence,makeProbes} from './workbench.mjs';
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
 let genericBytes=null;
 const context={THREE:T,loadGLB,parseGLB:async raw=>{const out=await parseGLB(raw);genericBytes=out.sourceFingerprint;return out;},world:worldAPI,terrain:{sampleTerrain,shore},city,sites:SITES};
 const neighborhood=await createNeighborhood(context);scene.add(neighborhood.root);
 const movement=await createCivilization(context);scene.add(movement.root);await reflect;
 const stages={ai:stageSequence('ai'),generic:stageSequence('generic')};
 let fixture=createSyntheticPreview(), plots=fixture.growth.plots,template='ai',stage=5,civilization='expanded',genKey='',planetKey=PLANET_ID;
 const verifies=new Map(plots.filter(p=>p.mastery!=null&&p.phase>=3).map(p=>[p.siteId,p]));
 const matrix=city.root.getObjectByName('math.matrix-multiplication.research-center');
 need(matrix,'找不到原版矩阵研究中心');
 const att=neighborhood.root.getObjectByName(SITES.ai.id);need(att,'找不到东台建筑');
 matrix.visible=verifies.has(SITES.matrix.id);
 const objects=new Map([[att,SITES.ai],[matrix,SITES.matrix]]);
 let state=null,frame=null,highlight=null;
 const colors=new WeakMap(),raycaster=new T.Raycaster();
 const anchors=Object.fromEntries(Object.values(SITES).filter(s=>s.id.startsWith(PLANET_ID+'|')).map(s=>[s.id,planetPoint(s.x,sampleTerrain(s.x,s.z).height+5.8,s.z)]));
 const env=createEnvironment({storage:null,now:()=>SYNTHETIC_EPOCH+Math.floor(performance.now())});
 const pressureEnv=createEnvironment({storage:null,now:()=>SYNTHETIC_EPOCH});
 for(const a of [{type:'preset',preset:'night'},{type:'weather',weather:'rain'},{type:'lock',locked:true}])
   pressureEnv.apply(PLANET_ID,{...a,biomeId:'civic-lowland'});
 const visual=createVisualLayer(T,{parent:city.root}),probes=makeProbes(T,{parent:scene,ground:sampleTerrain,placeAt});
 const nearSun=scene.children.find(o=>o.isDirectionalLight&&o.castShadow);
 const secondary=[]; // A8 instance batches mix near and far; don't touch protected caster geometry.
 const landmark=city.root.getObjectByName('landmark.ai.core'),genericPlot=neighborhood.root.getObjectByName(SITES.generic.id),originalParts=new Map();let exploded=false,viewLabel='initial',admissionRows=[];const survey=new T.Group();survey.name='A2 approved unverified surveying';scene.add(survey);
 const surveyGeo=new T.BoxGeometry(.27,1.2,.27),surveyMat=new T.MeshStandardMaterial({color:0x4796a1,roughness:.8,metalness:.08});
 env.apply(PLANET_ID,{type:'preset',preset:'noon',biomeId:'civic-lowland'});
 const initialHasMatrix=()=>city.root.visible&&verifies.has(SITES.matrix.id);
 function applyEnvironment(action){
  const a=env.apply(planetKey,{...action,biomeId:'civic-lowland'});
  if(a.ok&&['weather','preset'].includes(action.type))for(const biomeId of ['deep-ocean','tidal-shallows','salt-marsh','inland-meadow','montane-forest','alpine-rock','ice-cap']){
   env.apply(planetKey,{...action,biomeId});
  }
  return a;
 }
 function switchProjection(next,{fixture:sample=false,phase=sample?5:1,data=null}={}){
  template=next;stage=phase;viewLabel=data?'offline-engineering-ledger':sample?'certified-synthetic-fixture':'review-isolated-phase';
  fixture=data??(sample&&next==='ai'?createSyntheticPreview():stages[next][stage-1]);plots=fixture.growth.plots;
  verifies.clear();for(const p of plots)if(p.mastery!=null&&p.phase>=3)verifies.set(p.siteId,p);
  city.root.visible=template==='ai'||(civilization==='expanded'&&stage>=3);
  matrix.visible=template==='ai'&&initialHasMatrix();if(landmark)landmark.visible=template==='ai';att.visible=template==='ai';genericPlot.visible=template==='generic';
  if(!att.visible&&verifies.has(SITES.generic.id))objects.set(genericPlot,SITES.generic);else objects.delete(genericPlot);
  neighborhood.root.visible=template==='ai'||stage>=1;
  for(const o of neighborhood.root.children)if(o.isInstancedMesh)o.visible=template==='ai'||stage>=4;
  movement.root.visible=template==='ai'||stage>=3;
  return describe();
 }
 async function usePlanet(info,{fixture=false}={}){
  if(!info)return;
  planetKey='A2.'+String(info.planetId).replace(/[^A-Za-z0-9._-]/g,'_').slice(0,55);
  if(info.template==='generic'){
   const next=info.seed+'|'+info.name;
   if(genKey!==next){
    need(await neighborhood.regenerateGeneric(info.seed,info.name,{purpose:'instrument'}),'现场构件生成已取消');
    genKey=next;
   }
  }
  switchProjection(info.template,{fixture,phase:fixture?5:info.phase??1});setAdmissions(info.authorizedKnowledge??[]);
 }
 function setAdmissions(rows=[]){
  admissionRows=[];survey.clear();
  for(const [i,row] of rows.entries()){
   const origin=template==='ai'?[230+18*(i%3),-34+15*Math.floor(i/3)]:[264+18*(i%3),-54+15*Math.floor(i/3)];
   const node=new T.Group();node.name=row.id;survey.add(node);
   placeAt(T,node,origin[0],sampleTerrain(...origin).height,origin[1]);
   for(const dx of [-2.9,2.9])for(const dz of [-2.25,2.25]){
    const mon=new T.Mesh(surveyGeo,surveyMat);mon.position.set(dx,.6,dz);node.add(mon);
   }
   admissionRows.push({id:row.id,name:row.name,position:origin,mastery:null,status:'authorized-collected-unverified',picking:false});
  }
 }
 function setSize(value){civilization=value;movement.root.visible=template==='ai'||stage>=3;return civilization;}
 function setParts(on,subjectName=null){
  for(const [o,{v}] of originalParts)o.position.copy(v);
  originalParts.clear();const holder=city.root.getObjectByName(subjectName??'math.matrix-multiplication.research-center');
  holder?.traverse(o=>{
   if(!o.isMesh||!o.name||!isVisible(o)||originalParts.size>=85)return;
   // Geometrical descendants of the actual A7/A5 asset, not a translation of its parent building.
   const count=originalParts.size,v=o.position.clone();
   originalParts.set(o,{v,axis:[((count%7)-3)*.53,1+(count%4)*.44,((count%5)-2)*.63]});
  });
  if(on)for(const [o,{v,axis}] of originalParts){o.position.copy(v).add(new T.Vector3(...axis));}
  exploded=!!on&&originalParts.size>0;
  return {exploded,parts:originalParts.size,subject:holder?.name??null,witnesses:[...originalParts].slice(0,8).map(([o,{v}])=>({mesh:o.name,original:v.toArray(),current:o.position.toArray()}))};
 }
 function update(p,t,dt,opt={}){
  const local=p.coordinate,alt=local[1],near=Math.max(.24,alt*.00032),nominalFov=46+10*smooth(13500,41500,alt),fov=camera.aspect<1&&alt>=ORBIT_EXIT_ALT?Math.min(112,2*Math.atan(Math.tan(nominalFov*Math.PI/360)*1.25/camera.aspect)*180/Math.PI):nominalFov;
  if(opt.preserveCamera!==true){
   camera.position.fromArray(p.position);camera.up.fromArray(p.up);camera.lookAt(...p.target);
   camera.near=near;camera.fov=fov;camera.updateProjectionMatrix();camera.updateMatrixWorld();
  }
  const viewed=sampleTerrain(local[0],local[2]),e=opt.benchmark?pressureEnv.frame(PLANET_ID,'civic-lowland'):env.frame(planetKey,String(viewed.biome));
  frame={...e,elapsedSec:t,scenicTimeSec:t,nightFraction:1-e.daylight};
  terrain.update?.(frame);city.update?.(local,frame,dt);lighting.update(frame,local,camera);
  atmosphere.update({elapsed:t,dt,altitude:alt,local,world:p.position,camera,environment:frame,sunDirection:frame.sunDirection,nightFraction:frame.nightFraction});
  visual.update({distance:Math.hypot(local[0],local[1],local[2]),nightFraction:frame.nightFraction});
  const d={plots,cameraLocal:local,environment:frame,timeSec:t,dt,view:fixture,activeCamera:'A2.live'};
  neighborhood.update?.(d);if(template==='generic'&&stage<4)for(const o of neighborhood.root.children)if(o.isInstancedMesh)o.visible=false;
  if(movement.root.visible)movement.update?.(civilization==='base'?{...d,verifiedGrowthStage:Math.min(1,Math.max(0,...plots.map(x=>x.phase)))}:d);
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
 function previewInto(root,radius,{includeCity=true}={}){
  // Both flight and galaxy are driven by the same explicit geodetic mesh.
  // The preview uses the very same position/normal attributes, with a similarity transform.
  const transform=new T.Group();transform.name='P-ML-01/A2.shared-terrain-preview';
  transform.scale.setScalar(radius/RADIUS);
  const datum=new T.Group();datum.position.set(-CENTER[0],-CENTER[1],-CENTER[2]);
  const globe=terrain.group.clone(true),houses=city.root.clone(true);
  datum.add(globe);if(includeCity)datum.add(houses);transform.add(datum);root.add(transform);
  return {transform,sharedGeometry:terrain.group.children.some((c,i)=>c.geometry&&c.geometry===globe.children[i]?.geometry),hasCity:includeCity};
 }
 const identity=()=>{
  const geometry=terrain.group.children.filter(o=>o.geometry).map(o=>({name:o.name,positionCount:o.geometry.attributes.position.count,indexCount:o.geometry.index?.count??0}));
  return {terrainId:terrain.group.name,sceneId:WORLD_ID,planetId:PLANET_ID,identity:geometry,landmarkLocal:city.anchors.landmark,
    landmarkWorld:planetPoint(...city.anchors.landmark),radius:RADIUS,center:CENTER,plotAnchors:anchors,replacedLots:neighborhood.describe().replacedLots};
 };
 const benchObservation=()=>({local:state?.local?.slice(),weather:frame?.weather,nightFraction:frame?.nightFraction,precipitation:frame?.precipitation,submittedProbes:probes.describe().drawnInstances,wind:frame?.wind,simulationElapsedSec:frame?.elapsedSec});
 const describe=()=>({identity:identity(),state,environment:frame,atmosphere:atmosphere.describe?.(),lighting:lighting.describe(),highlight,
   workbench:{template,stage,civilization,exploded,partsCount:originalParts.size,approvedUnverifiedSurveySites:admissionRows.slice(),planetKey,mode:viewLabel,generation:{...neighborhood.describe().generic,glbSHA256:genericBytes?.sha256??null,slot:SITES.generic.id},plots:neighborhood.describe().plots,probes:probes.describe(),visual:visual.describe?.()},
   previewFixture:{certified:[...verifies].map(([key,p])=>({id:key,mastery:p.mastery,phase:p.phase})),formalWorkspaceReads:0,formalWorkspaceWrites:0},collisionBoxes:city.collisionBoxes.length,movement:movement.describe?.()});
 return {scene,camera,anchors,city,terrain,movement,neighborhood,objects,describe,identity,update,pick,setFocus,previewInto,
  sampleTerrain,isReviewCertified:()=>['certified-synthetic-fixture','offline-engineering-ledger'].includes(viewLabel),benchObservation,applyEnvironment,environment:()=>env.frame(planetKey,'civic-lowland'),switchProjection,setSize,setParts,setAdmissions,usePlanet,probes,visual,nearSun,secondary,cloudDensity:()=>atmosphere.describe?.()?.insideCloud??null,collisionBoxes:city.collisionBoxes,dispose(){surveyGeo.dispose();surveyMat.dispose();probes.dispose();visual.dispose();neighborhood.dispose?.();movement.dispose?.();city.dispose?.();atmosphere.dispose?.();}};
}
