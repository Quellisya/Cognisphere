/* A9 uses the intact A8 spherical landscape and the A6-verified hardware renderer.
 * Layers project already-computed synthetic state; they never write it. */
import {W,H,PLANET_ID,placeAt,planetPoint,planetLocal,tangentAt,worldAPI,need,clamp,smooth} from '../../A8/runtime/world.mjs';
import {startBackend,inspectGLB} from '../../A8/runtime/backend.mjs';
import {createLighting} from '../../A8/runtime/lighting.mjs';
import {buildTerrain,sampleTerrain,shore} from '../../A8/terrain/terrain.mjs';
import {createCity} from '../../A8/city/city.mjs';
import {createAtmosphere} from '../../A8/atmosphere/atmosphere.mjs';
import {createEnvironment} from '../../A8/environment/environment.mjs';
import {createNeighborhood} from '../neighborhood/neighborhood.mjs';
import {createCivilization} from '../civilization/civilization.mjs';
import {SITES} from './site-plan.mjs';
export {SITES};

export {W,H};
const ROOT='/docs/v2r/evidence/';
const height=(x,z)=>sampleTerrain(x,z).height;
const sitePose=({x,z})=>[[x+27,height(x,z)+16,z+37],[x,height(x,z)+5,z]];
const posePreset=id=>{
  if(Object.hasOwn(SITES,id))return sitePose(SITES[id]);
  if(id==='bay')return [[19,133,412],[4,28,-40]];
  if(id==='street')return [[194,42,82],[110,12,-112]];
  if(id==='harbor')return [[-136,29,shore(-136)+71],[-89,3,shore(-89)-17]];
  if(id==='core')return [[-77,45,152],[0,41,0]];
  return [[19,133,412],[4,28,-40]];
};
const blend=(a,b,t)=>a.map((x,i)=>x+(b[i]-x)*t);
const vec=p=>p.map(x=>Math.round(x*1e5)/1e5);
async function digest(bytes){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(n=>n.toString(16).padStart(2,'0')).join('');}

export async function openScene({canvas,kind,onView=()=>{},onError=()=>{}}){
  const backend=await startBackend(canvas,kind),{T,renderer}=backend;
  const scene=new T.Scene();scene.name='cognisphere.v2.a9.tidebay.shared-sphere';
  const camera=new T.PerspectiveCamera(48,W/H,.35,288000);
  const lighting=createLighting(T,scene,renderer),reflection=lighting.loadSkyReflection();
  const terrain=buildTerrain(T,worldAPI);scene.add(terrain.group);
  const files=new Map(),loaded=new Map(),memoryAssets=new Map();
  const allowed=/^\/docs\/v2r\/evidence\/(A5|A6|A7|A8|A9)\//;
  function localAsset(source){
    const url=new URL(source,location.href);
    need(url.origin===location.origin&&!url.username&&!url.password&&!url.search&&!url.hash&&allowed.test(url.pathname),'未知的本地模型路径');
    return url;
  }
  async function parseGLB(source,meta={}){
    const raw=source instanceof ArrayBuffer?source:ArrayBuffer.isView(source)?source.buffer.slice(source.byteOffset,source.byteOffset+source.byteLength):null;
    need(raw&&raw.byteLength>24&&raw.byteLength<=47*1024*1024,'无效模型缓冲或资产超限');
    const loader=new T.GLTFLoader();
    loader.manager.setURLModifier(v=>v.startsWith('blob:'+location.origin+'/')||v.startsWith('data:')?v:localAsset(v).href);
    const gltf=await loader.parseAsync(raw,'');
    // Generated variant receipts cover actual buffer data, not a title or UI selection.
    if(!meta.file){
      const name=typeof meta==='string'?meta:(meta.id??meta.label??'generated');
      const sha256=await digest(raw);
      const record={id:String(name).slice(0,100),sha256,bytes:raw.byteLength,...inspectGLB(raw)};
      memoryAssets.set(sha256,record);gltf.sourceFingerprint=record;
    }
    return gltf;
  }
  function loadGLB(value,expected){
    const url=localAsset(value),key=url.pathname;
    if(!loaded.has(key))loaded.set(key,(async()=>{
      const r=await fetch(url,{cache:'no-store',mode:'same-origin'});need(r.ok,'加载本地模型失败 '+key);
      const raw=await r.arrayBuffer();need(raw.byteLength<=47*1024*1024,'模型超过工作台限额');
      files.set(key,{path:key,sha256:await digest(raw),bytes:raw.byteLength,...inspectGLB(raw)});return raw;
    })());
    return loaded.get(key).then(async data=>{
      if(typeof expected==='string')need(files.get(key).sha256===expected.toLowerCase(),'模型版本未固定 '+key);
      const res=await parseGLB(data,{file:key});res.sourceFingerprint=files.get(key);return res;
    });
  }
  let city, neighborhood, civilization, atmosphere;
  try{
    city=await createCity({THREE:T,loadGLB,placeAt});scene.add(city.root);
    atmosphere=createAtmosphere(T,{scene,...worldAPI});scene.add(atmosphere.root);
    if(city.roofHeightAt)atmosphere.setRoofHeightQuery?.(city.roofHeightAt.bind(city));
    const lanes={THREE:T,loadGLB,parseGLB,world:worldAPI,terrain:{sampleTerrain,shore},city,sites:SITES};
    neighborhood=await createNeighborhood(lanes);need(neighborhood?.root?.isObject3D,'完整街区未生成');scene.add(neighborhood.root);
    civilization=await createCivilization(lanes);need(civilization?.root?.isObject3D,'动态文明未生成');scene.add(civilization.root);
    await reflection;
  }catch(ex){backend.dispose();throw ex;}
  // Only placed inventory entries and already-purchased style applications are seen.
  // One scene object per stable entity ID; visuals cannot create a second inventory entry.
  const ornamentRoot=new T.Group();ornamentRoot.name='A9.Decorations.ReadOnly';scene.add(ornamentRoot);
  const styleGroups={},entityGroups=new Map();
  const gemMat=new T.MeshStandardMaterial({color:0x74c9c1,roughness:.27,metalness:.36,emissive:0x2b766f,emissiveIntensity:.60});
  const stoneMat=new T.MeshStandardMaterial({color:0xb3b9a4,roughness:.64,metalness:.12});
  const copperMat=new T.MeshStandardMaterial({color:0xc3834f,roughness:.42,metalness:.62});
  const prismGeo=new T.CylinderGeometry(.50,.75,2.4,5), stoneGeo=new T.CylinderGeometry(1.05,1.32,.35,8);
  const capGeo=new T.IcosahedronGeometry(.68,0), railGeo=new T.BoxGeometry(4.6,.11,.15);
  const pebbleGeo=new T.CylinderGeometry(.19,.22,1.2,6);
  const mesh=(geom,material,x,y,z)=>{
    const m=new T.Mesh(geom,material);m.position.set(x,y,z);m.castShadow=true;m.receiveShadow=true;return m;
  };
  for(const [key,site] of Object.entries({ai:SITES.ai,generic:SITES.generic})){
    const group=new T.Group(); group.name='style.aurora.'+key;
    const x=site.x,z=site.z+9;placeAt(T,group,x,height(x,z),z);
    for(const i of [-1,1]){
      group.add(mesh(railGeo,gemMat,0,.95,1.6*i),mesh(pebbleGeo,copperMat,-2.26,.62,1.6*i),mesh(pebbleGeo,copperMat,2.26,.62,1.6*i));
    }
    group.visible=false;ornamentRoot.add(group); styleGroups[key]=group;
  }
  let lastDecor='';
  function decorate(view){
    const data=view.economy?.decorations??{},sig=JSON.stringify(data);
    if(lastDecor===sig)return;
    lastDecor=sig;
    for(const [key,g] of Object.entries(styleGroups)){
      const id=key==='ai'?'P-ML-01':'P-GENERIC-A9';
      g.visible=(data.applications??[]).some(a=>a.sku==='style.aurora'&&a.targetId===id);
    }
    const ids=new Set();
    for(const e of data.entities??[]){
      if(e.sku!=='entity.obelisk'||!e.entityId||ids.has(e.entityId))continue;
      ids.add(e.entityId);
      let m=entityGroups.get(e.entityId);
      if(!m){
        m=new T.Group();m.name=e.entityId;
        m.add(mesh(stoneGeo,stoneMat,0,.16,0),mesh(prismGeo,copperMat,0,1.45,0),mesh(capGeo,gemMat,0,2.82,0));
        entityGroups.set(e.entityId,m);ornamentRoot.add(m);
      }
      const site=Object.values(SITES).find(s=>s.id===e.location?.targetId);
      m.visible=!!site;
      if(site){const x=site.x-7,z=site.z+7;placeAt(T,m,x,height(x,z),z);}
    }
    for(const [id,m] of entityGroups)if(!ids.has(id)){m.removeFromParent();entityGroups.delete(id);}
  }
  const ornaments=()=>({styles:Object.values(styleGroups).filter(g=>g.visible).map(g=>g.name),
    entities:[...entityGroups].map(([id,g])=>({id,visible:g.visible,position:vec(g.position.toArray())}))});

  /* A8's test hall was originally always loaded. In A9 it is an asset, not a
   * verified achievement. Only the built projection exposes the complete mesh. */
  const proofGeometry=new T.Group();proofGeometry.name='A9.ProjectionStateGeometry';scene.add(proofGeometry);
  const proofViews=[];
  const witnessBox=new T.BoxGeometry(1,1,1),witnessBase=new T.CylinderGeometry(.62,.7,1,8);
  const witnessChalk=new T.MeshStandardMaterial({color:0xafb9ac,roughness:.74});
  const witnessMetal=new T.MeshStandardMaterial({color:0x546975,roughness:.45,metalness:.35});
  const witnessFlag=new T.MeshStandardMaterial({color:0xc78448,roughness:.59,emissive:0x89491b,emissiveIntensity:.22});
  const witnessCool=new T.MeshStandardMaterial({color:0x315763,roughness:.34,metalness:.38,emissive:0x253c47,emissiveIntensity:.21});
  const matrixHall=city.root.children.find(x=>x.name==='math.matrix-multiplication.research-center');
  need(matrixHall,'无法绑定原 A8 矩阵研究中心的实体');
  function makePiece(parent,geom,mat,x,y,z,w,h,d){
    const mesh=new T.Mesh(geom,mat);mesh.position.set(x,y,z);mesh.scale.set(w,h,d);mesh.receiveShadow=true;mesh.castShadow=true;parent.add(mesh);return mesh;
  }
  for(const id of ['matrix','west','genericMatrix']){
    const p=SITES[id],root=new T.Group();root.name='A9.state.'+p.id;
    placeAt(T,root,p.x,height(p.x,p.z),p.z);proofGeometry.add(root);
    const marks=new T.Group(), foundation=new T.Group(), building=new T.Group(), pending=new T.Group(), facility=new T.Group();
    marks.name='wait.survey-stakes';foundation.name='authorized.structure';building.name='built.facade';pending.name='pending-audit.request-marker';facility.name='completed.practice-annex';
    root.add(marks,foundation,building,pending,facility);
    for(const x of [-4.5,4.5])for(const z of [-4,4]){
      makePiece(marks,witnessBase,witnessMetal,x,.33,z,.25,.66,.25);
      makePiece(marks,witnessBox,witnessFlag,x,.76,z,.48,.14,.36);
      makePiece(foundation,witnessBox,witnessMetal,x,1.78,z,.38,3.2,.38);
    }
    makePiece(foundation,witnessBox,witnessChalk,0,.19,0,10,.36,8.8);
    makePiece(pending,witnessBase,witnessMetal,6,.48,4.4,.24,.96,.24);
    makePiece(pending,witnessBox,witnessFlag,6.35,1.15,4.4,.98,.60,.29);
    makePiece(facility,witnessBox,witnessChalk,-8,.40,2,3.4,.8,2.4);
    makePiece(facility,witnessBox,witnessCool,-8,1.15,2,2.0,.66,1.5);
    const lamp=makePiece(facility,witnessBase,witnessFlag,-8,1.64,2,.29,.38,.29);
    if(id==='genericMatrix'){
      const g=await loadGLB(new URL('../../A7/generic/foldleaf-far.glb',import.meta.url).href);
      g.scene.name='A7.generic.matrix-reuse';g.scene.scale.setScalar(.55);building.add(g.scene);
    }else if(id==='west'){
      makePiece(building,witnessBox,witnessChalk,0,1.2,0,7.6,2.35,5.5);
      makePiece(building,witnessBox,witnessCool,0,2.54,-.3,8.1,.35,5.95);
      for(const x of [-2.2,0,2.2])makePiece(building,witnessBox,witnessCool,x,1.35,2.8,1.55,.8,.2);
      for(const x of [-2.7,2.7])makePiece(building,witnessBase,witnessMetal,x,3.12,-.37,.44,1.2,.44);
      makePiece(building,witnessBox,witnessFlag,0,3.68,-.37,5.5,.28,.17);
    }
    proofViews.push({id:p.id,root,marks,foundation,building,pending,facility,lamp,staticA8:id==='matrix'?matrixHall:null});
  }
  function projectVisuals(plots,elapsed){
    for(const v of proofViews){
      const p=plots.find(x=>x.siteId===v.id), phase=p?.phase??0;
      v.marks.visible=phase===1;v.foundation.visible=phase===2;v.building.visible=phase>=3;
      v.pending.visible=phase>=2&&p?.constructionStatus==='pendingAudit';
      v.facility.visible=phase>=3&&(p?.practice?.facilities?.length??0)>0;
      v.lamp.scale.y=.38*(p?.dormant?.6:1+(p?.neighborResponse?.25*Math.sin(elapsed*8):0));
      if(v.staticA8)v.staticA8.visible=phase>=3;
    }
  }
  const observed=()=>proofViews.map(v=>({siteId:v.id,waitingStakes:v.marks.visible,foundation:v.foundation.visible,
    full:v.staticA8?v.staticA8.visible:v.building.visible,pendingAuditMarker:v.pending.visible,verifiedFacility:v.facility.visible,position:vec(v.root.position.toArray())}));

  // Environment is deliberately transient; A9 business clock is independently owned.
  const env=createEnvironment({storage:null,now:()=>Date.now()});
  let weather='dusk',local=posePreset('bay'),active='bay',jump=null,drag=null,frame=null,next=0,last=0,raf=0,fault=null,degraded=false;
  let snapshot={growth:{plots:[]},economy:{}},renderFrames=0,start=performance.now(),runtimePoints=[];
  env.apply(PLANET_ID,{type:'preset',preset:weather,biomeId:'civic-lowland'});
  const fixKey=id=>Object.keys(SITES).find(k=>SITES[k].id===id)??id;
  function focus(id,{smooth:animate=true}={}){
    const key=fixKey(id);
    if(!Object.hasOwn(SITES,key)&&!['bay','street','harbor','core'].includes(key))return false;
    const p=posePreset(key);
    active=key;
    jump=animate?{from:local.map(a=>a.slice()),to:p,at:performance.now()}:null;
    if(!jump)local=p;
    onView(active);return true;
  }
  function setWeather(preset){
    if(!['noon','dusk','night','after-rain'].includes(preset))return false;
    weather=preset;
    env.apply(PLANET_ID,{type:'preset',preset:weather,biomeId:'civic-lowland'});return true;
  }
  function draw(t){
    if(fault)return;
    if(jump){
      const a=clamp((t-jump.at)/720,0,1),f=a*a*(3-2*a);
      local=jump.from.map((p,i)=>blend(p,jump.to[i],f));
      if(a>=1)jump=null;
    }
    const [p,target]=local;
    const timeSec=(t-start)/1000,dt=clamp((t-last)/1000,0,.054);
    last=t;
    const coords=planetPoint(...p),aim=planetPoint(...target),basis=tangentAt(p[0],p[2]);
    camera.position.fromArray(coords);camera.up.fromArray(basis.up);camera.lookAt(...aim);camera.updateMatrixWorld();
    const e=env.frame(PLANET_ID,'civic-lowland');
    frame={...e,elapsedSec:timeSec,scenicTimeSec:timeSec,nightFraction:1-e.daylight};
    terrain.update?.(frame);city.update?.(p,frame,dt);lighting.update(frame,p,camera);
    atmosphere.update({elapsed:timeSec,dt,altitude:p[1],local:p,world:coords,camera,environment:frame,sunDirection:frame.sunDirection,nightFraction:frame.nightFraction});
    const plots=snapshot.growth?.plots??[];
    const visual={plots,cameraLocal:p,environment:frame,timeSec,dt,view:snapshot,activeCamera:active};
    neighborhood.update?.(visual);
    civilization.update?.(visual);
    projectVisuals(plots,timeSec);
    decorate(snapshot);
    backend.draw(scene,camera);renderFrames++;
    if(dt&&runtimePoints.length<4200)runtimePoints.push(dt*1000);
    if(t>=next){onView(active);next=t+500;}
  }
  function tick(t){
    try{draw(t);if(!fault)raf=requestAnimationFrame(tick);}
    catch(ex){fault=String(ex?.stack??ex);onError(ex);}
  }
  function describe(){
    const site=Object.fromEntries(Object.entries(SITES).map(([k,v])=>[k,{...v,position:[v.x,height(v.x,v.z),v.z],world:vec(planetPoint(v.x,height(v.x,v.z),v.z))}]));
    return {world:scene.name,terrain:terrain.statistics,city:{name:city.root.name,anchors:city.anchors,seed:city.layout?.seed,woodland:city.woodland},activeCamera:active,
      camera:{local:local.map(vec),world:vec(camera.position.toArray()),fov:camera.fov,stableCanvas:canvas.id==='stage',moving:!!jump},
      environment:frame,sites:site,lighting:lighting.describe(),render:backend.describe(),sourceFiles:[...files.values()],generated:[...memoryAssets.values()],
      roots:{terrain:terrain.group.name,city:city.root.name,neighborhood:neighborhood.root.name,dynamics:civilization.root.name,children:scene.children.length},
      neighborhood:neighborhood.describe?.(),civilization:civilization.describe?.(),decorations:ornaments(),observedProjections:observed(),renderFrames,transitionSerial:0,degraded,fault};
  }
  function dragTo(dx,dy){
    jump=null;const [p,a]=local;
    const off=p.map((x,i)=>x-a[i]),r=Math.hypot(off[0],off[2]),th=Math.atan2(off[0],off[2])-.0042*dx;
    const x=a[0]+Math.sin(th)*r,z=a[2]+Math.cos(th)*r, y=Math.max(height(x,z)+3,a[1]+clamp(off[1]+dy*.22,6,280));
    local=[[x,y,z],a];
  }
  const events=new AbortController(),options={signal:events.signal};
  canvas.addEventListener('pointerdown',e=>{if(e.button!==0)return;canvas.focus({preventScroll:true});drag=[e.pointerId,e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId);},options);
  canvas.addEventListener('pointermove',e=>{if(drag?.[0]===e.pointerId){dragTo(e.clientX-drag[1],e.clientY-drag[2]);drag=[e.pointerId,e.clientX,e.clientY];}},options);
  for(const type of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(type,e=>{if(drag?.[0]===e.pointerId)drag=null;},options);
  canvas.addEventListener('wheel',e=>{
    e.preventDefault();jump=null;
    const [p,a]=local;
    const d=p.map((x,i)=>x-a[i]),r=Math.hypot(...d),n=clamp(r*(e.deltaY>0?1.09:.91),20,850)/Math.max(r,.1);
    const q=d.map((x,i)=>a[i]+x*n);q[1]=Math.max(q[1],height(q[0],q[2])+3);
    local=[q,a];
  },{...options,passive:false});
  canvas.addEventListener('keydown',e=>{if(e.code==='ArrowLeft'||e.code==='ArrowRight'){e.preventDefault();dragTo(e.code==='ArrowLeft'?-16:16,0);}},options);
  draw(performance.now());await backend.finish();raf=requestAnimationFrame(tick);
  return {focus,setWeather,weather:()=>weather,update:view=>{snapshot=view;},describe,
    regenerate:(n,d)=>neighborhood.regenerateGeneric(n,d,{purpose:'exhibit'}), frameSample:()=>runtimePoints.slice(-300),save:async()=>{draw(performance.now());await backend.finish();return describe();},
    dispose(){cancelAnimationFrame(raf);events.abort();neighborhood.dispose?.();civilization.dispose?.();backend.dispose();}};
}
