import {mountScaleWorkbench} from './scale-workbench.mjs';
import {plotFoundation,mixedDistrictCamera} from './scale-data.mjs';

import {startBackend,inspectGLB} from '../../A8/runtime/backend.mjs';
import {createPlanetWorld,W,H,PLANET_ID,WORLD_ID,CENTER,RADIUS,SITES,planetPoint,tangentAt,ORBIT_EXIT_ALT} from '../../A2/runtime/planet-scene.mjs';
import {cameraState,setCamera,blendCamera,similarity,bridgePlanet,maxNdcError} from '../../A10/runtime/transitions.mjs';
import {createUniverse} from '../../A10/universe/universe.mjs';
import {createManualFlight,makeOrbitEntry,flightReceipt} from '../../A10/navigation/navigation.mjs';
import {createNavigation} from './nav-scale.mjs';
import {createKnowledgeSpace} from '../../A2/space/knowledge-space.mjs';
import {createRelations,SURFACE_ANCHORS} from '../../A2/space/relations.mjs';
import {mountPanels,demoBuilding,createSyntheticNoteSession} from '../../A10/panels/panels.mjs';

import {mountOfflineComparison} from '../../A2/runtime/offline-review.mjs';
import {createWorkspace} from './workspace.mjs';
import {fixedPose,mountGuideModel} from '../../A2/runtime/workbench.mjs';
import {createGuideView} from '../../A7/guide/guide-view.mjs';
import {createOrbitBackdrop} from '../../A2/visual/visual.mjs';
import {mountGuide} from '../../A2/guide/guide.mjs';
import {mountControls} from '../../A2/controls/controls.mjs';
import {createStartupTrace,warmScenes,browserFrame} from '../../A2/performance/warmup.mjs';
import {createRouteProbe,createSecondaryQuality,snapshotProtectedRender,poseAt} from '../../A2/performance/benchmark.mjs';
import {createRouteProbe as createScaleRouteProbe,makeScaleRoute} from './scale-pressure.mjs';

const $=id=>document.getElementById(id),canvas=$('stage'),params=new URLSearchParams(location.search);
const title={universe:'宇宙总览',galaxy:'星系',surface:'机器学习星球',building:'知识建筑',knowledge:'知识空间',reading:'专注阅读',note:'稳定笔记',focus:'备考聚焦'};
const names={'G-AI':'人工智能星系','G-MATH':'数学星系','G-SYSTEMS':'计算机系统星系','P-ML-01':'机器学习星球','K-ATTN':'注意力机制','K-MATMUL':'矩阵乘法'};
const need=(x,m)=>{if(!x)throw Error(m);return x;},clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),clone=x=>JSON.parse(JSON.stringify(x));
const eventLog=[],trace=[],transfer=[],frameDt=[],hits=[],labelNodes=new Map(),cache=new Map(),sources=new Map(),keys=new Set(),touch=new Map(),pivots={universe:[0,0,0],'G-AI':[1,0,0]};
let T,gpu,atlas,world,rel,nav,flight,pose,panels,notes,ray,room,rc,roomScene,roomId,roomPivot,bridge;
let ready=false,fault=null,raf,start=performance.now(),last=0,uiAt=0,frames=0,noticeUntil=0,serial=0;
let display='universe',galaxyId='G-AI',selected=null,noteId=null,projection='map',layers={formal:true,free:false,study:false},holo=null,study=null,draft=null,editing=false,readerScrollTop=0;
let pointer=null,look=[0,0],wheel=0,transition=null,cloudReceipt=null,lastFlightFrame=-1;
const startup=createStartupTrace();const rooms=new Map(),benchmarkLog=[];
let workspace,controls,guide,guideModel,offline,quality,routeProbe,backdrop,fixed=null,activeWorld=null;
let uiSig='',offlinePrevious=null,nextNormalFrame=0,guideShown=false,controlShown=false,benchmarkBusy=false,enterBusy=false,finishTransfer=null,lastBenchmark=null,lastInput=null,generationSerial=0;
const review={quality:'locked',slow:[],capsVersion:0};
startup.startObservingFrames?.();startup.mark('module-entry');

/* Approved scope: read-only S01–S06 candidate. The source A2 app and evidence remain untouched. */
const scaleReturn=new Map();
let scaleJumpBusy=false,scaleHoverAt=0,holdingAt=null,holdingTransition=null,scaleTransferId=null,scaleTransferFirst=false,scaleTransferDestination=null;
const stagePlanet=()=>activeWorld?.planetId??workspace?.active?.planetId??null;
const scaleOps=mountScaleWorkbench({
 getPlanet:stagePlanet,getBlocked:()=>benchmarkBusy||enterBusy||scaleJumpBusy,
 getRender:()=>gpu?.describe(),getCamera:()=>ready&&atlas?cameraState(camera()):null,
 onOpen(){
  if(benchmarkBusy){if(scalePressure)scalePressure.abort('开启轻量学习中断压力测试');else routeProbe?.abort('开启轻量学习中断压力测试');}
  keys.clear();touch.clear();look=[0,0];wheel=0;pointer=null;
  holdingAt=performance.now();holdingTransition=transition;
  const v=ready&&nav?{...here(),entryId:nav.describe().entryId}:null;
  log('scale-learning-suspend',{nav:v?.entryId??null,drawFrame:frames});
  return v;
 },
 onClose(snapshot,{reason}={}){
  const t=performance.now();
  if(holdingAt!==null&&holdingTransition&&transition===holdingTransition)transition.start+=t-holdingAt;
  holdingAt=null;holdingTransition=null;last=t;nextNormalFrame=0;
  if(snapshot&&ready&&nav.describe().entryId===snapshot.entryId&&!transition&&reason!=='locate'){
   // Learning has no navigation writes. Restore the captured actual camera, not a guessed parent.
   setCamera(camera(),snapshot.camera);
  }
  log('scale-learning-resume',{nav:snapshot?.entryId??null,reason,drawFrame:frames});
 },
 onNavigate:jumpToScalePlot,onInspect:setScaleInspection,onPressure:runScalePressure
});

let scalePressure=null,lastScalePressure=null;
function scaleViewPose(r,{elevation,inspectionAnchor,inspectionRole,mode='near',district}){
 if(mode==='hybrid'&&district?.bounds){
  const mixed=mixedDistrictCamera(T,{district,sample:world.sampleTerrain,point:planetPoint,tangent:tangentAt,legacyCenter:world.identity().landmarkWorld});
  return {...mixed,phase:'scale-fixed-hybrid',inspection:{name:'scale-hybrid',knowledgeId:r.knowledgeId,
   plot:[r.plot.x,r.plot.z],lookAtPart:null,fixtureOnly:true,manualFlight:false,fov:mixed.fov,mixedLegacyAndProcedural:true,
   districtId:district.districtId,districtBounds:{...district.bounds},districtCenter:mixed.districtCenter}};
 }
 const {x,z}=r.plot,[ax,ay,az]=inspectionAnchor;
 const baseView=[x+ax+.62,z+az+4.42];
 const [viewX,viewZ]=mode==='hybrid'?[x+130,z-270]:mode==='overview'?[x+78,z+70]:mode==='side'?[x+9.8,z+11]:baseView;
 const terrainAtView=world.sampleTerrain(viewX,viewZ).height;
 const viewY=Math.max(mode==='hybrid'?terrainAtView+370:mode==='overview'?terrainAtView+48:
   elevation+ay+(mode==='side'?2.9:.59),terrainAtView+2.1);
 const target=mode==='hybrid'?[x*.25,world.sampleTerrain(x*.25,z*.55).height+30,z*.55]:
   mode==='near'?[x+ax,elevation+ay,z+az]:[x,elevation+(mode==='overview'?3.6:2.2),z];
 return {position:planetPoint(viewX,viewY,viewZ),target:planetPoint(...target),up:tangentAt(viewX,viewZ).up,
  coordinate:[viewX,viewY,viewZ],altitude:viewY,phase:'scale-fixed-'+mode,
  inspection:{name:'scale-'+mode,knowledgeId:r.knowledgeId,plot:[x,z],lookAtPart:mode==='near'?inspectionRole:null,
     fixtureOnly:true,manualFlight:false,...(mode==='hybrid'?{fov:58,mixedLegacyAndProcedural:true}:{})}};
}
function applyScaleInspectionFov(){
 if(fixed?.inspection?.mixedLegacyAndProcedural){
  world.camera.fov=fixed.inspection.fov;world.camera.updateProjectionMatrix();world.camera.updateMatrixWorld();
 }
}
function hybridProof(){
 if(!ready||display!=='surface'||stagePlanet()!=='P-ML-01')return null;
 const root=world.scene.getObjectByName('G0 scale · 程序化建筑隔离层');
 const old=world.city.root.getObjectByName('landmark.ai.core'),matrix=world.city.root.getObjectByName('math.matrix-multiplication.research-center');
 const current=scaleOps.focusRecord(),district=scaleOps.focusDistrict(),project=v=>{if(!v)return null;const p=new T.Vector3(...v).project(world.camera);return {ndc:p.toArray(),insideFrustum:Math.abs(p.x)<=1&&Math.abs(p.y)<=1&&Math.abs(p.z)<=1};};
 const visible=o=>{if(!o)return false;for(let p=o;p;p=p.parent)if(!p.visible)return false;return true;};
 const b=district?.bounds,points=b?[[b.minX,b.minZ],[b.maxX,b.minZ],[b.minX,b.maxZ],[b.maxX,b.maxZ]]:[],cx=b?(b.minX+b.maxX)/2:null,cz=b?(b.minZ+b.maxZ)/2:null;
 const districtProjection=b?{id:district.districtId,name:district.districtName,bounds:{...b},buildingCount:district.buildingCount,
  center:[cx,world.sampleTerrain(cx,cz).height+4,cz],centerProjection:project(planetPoint(cx,world.sampleTerrain(cx,cz).height+4,cz)),
  cornerProjections:points.map(([x,z])=>({plot:[x,z],projection:project(planetPoint(x,world.sampleTerrain(x,z).height+4,z))}))}:null;
 return {sameScene:!!root&&root.parent===world.scene&&world.city.root.parent===world.scene,
  legacy:{cityRoot:world.city.root.name,landmarkId:old?.name,landmarkSceneEnabled:visible(old),
   matrixId:matrix?.name,matrixSceneEnabled:visible(matrix),landmarkScreenProjection:project(world.identity().landmarkWorld)},
  procedural:{root:root?.name,sceneEnabled:visible(root),targetId:current?.knowledgeId,
   screenProjection:current?project(planetPoint(current.plot.x,plotFoundation(world.sampleTerrain,current.plot.x,current.plot.z).elevation+3,current.plot.z)):null,
   district:districtProjection,stream:scaleOps.pressureStats().stream},renderer:gpu.describe(),
  disclosure:'Same scene/Frustum coordinates are geometric witnesses, not proof of pixel visibility; real screenshots and actual free route separately required'};
}
function setScaleInspection(r,options){
 if(!ready||transition||benchmarkBusy||enterBusy||scaleJumpBusy||display!=='surface'||stagePlanet()!==r.planetId||nav.current().layer!=='surface')return false;
 if(world.describe().workbench.exploded)world.setParts(false);
 keys.clear();touch.clear();look=[0,0];wheel=0;fixed=scaleViewPose(r,options);
 world.update(fixed,at()/1000,0);applyScaleInspectionFov();saveVisit();hud();
 $('scale-panel').open=false;$('scale-scope-badge').hidden=false;
 $('scale-scope-badge').textContent=({near:'近景',side:'斜侧',overview:'街区全景',hybrid:'旧城与新街区'})[options.mode]+' · '+r.name+' · 固定观察（非实飞）';
 log('scale-inspection-camera',{knowledgeId:r.knowledgeId,mode:options.mode,coordinate:fixed.coordinate,manualFlight:false});
 canvas.focus({preventScroll:true});return true;
}
async function runScalePressure(r,mode){
 if(!ready||transition||benchmarkBusy||enterBusy||scaleJumpBusy||display!=='surface'||stagePlanet()!==r.planetId||scaleOps.pressureStats().recipes!==10000)return false;
 const route=makeScaleRoute(r,world.sampleTerrain);
 const old={e:world.environment(),wd:world.describe().workbench,c:cameraState(world.camera),fixed,pose,quality:quality.read().level,
  count:world.probes.describe().logicalCount,probeVisible:world.probes.mesh.visible};
 benchmarkBusy=true;cancelAnimationFrame(raf);keys.clear();touch.clear();look=[0,0];wheel=0;
 const status=$('scale-pressure-status'),stop=$('scale-pressure-stop'),go=$('scale-pressure-start');
 $('scale-panel').open=true;go.disabled=true;stop.disabled=false;let abort=false,nearestWarm=null;
 const abortFn=()=>{abort=true;scalePressure?.abort('用户停止')};
 stop.onclick=abortFn;
 scalePressure={abort(){abort=true}};
 const drawAt=({pose:p,timeSec,dtSec,rafStamp})=>{
  const {position,target}=p;
  const v={coordinate:position,position:planetPoint(...position),target:planetPoint(...target),
   up:tangentAt(position[0],position[2]).up,altitude:position[1],phase:'scale-pressure-fixed-route'};
  world.update(v,timeSec,Math.min(dtSec,.075));
  scaleOps.tick({raf:rafStamp,visible:true,position:world.camera.position,recordTelemetry:false});
  world.probes.beforeDraw();quality.withFrame(()=>gpu.draw(world.scene,world.camera));
 };
 const observe=()=>({world:world.benchObservation(),stream:scaleOps.pressureStats().stream,roads:scaleOps.pressureStats().roads,
   draw:gpu.describe().draw,actualCamera:cameraState(world.camera),probeCount:world.probes.mesh.count});
 try{
  scaleOps.cancelPresentation('压力测试');
  world.applyEnvironment({type:'lock',locked:false});
  world.applyEnvironment({type:'preset',preset:'night'});
  world.applyEnvironment({type:'weather',weather:'rain'});
  world.applyEnvironment({type:'lock',locked:true});
  world.probes.mesh.visible=false;world.probes.mesh.count=0;quality.setLevel(0);
  const warmAt=performance.now();let frames=0;
  status.textContent='正在逐帧装配首个程序化街区（预热不计入18s）。';
  while(performance.now()-warmAt<4900&&frames<120&&!abort){
   const t=await browserFrame();drawAt({pose:route.poseAt(0),timeSec:0,dtSec:0,rafStamp:t});frames++;
   const s=scaleOps.pressureStats().stream;
   if(s&&!s.inFlight&&!s.queued&&s.visibleByLOD?.near?.structures>0)break;
  }
  await gpu.finish();nearestWarm={frames,elapsedMs:performance.now()-warmAt,state:observe()};
  if(abort)throw Error('用户停止');
  const probe=createScaleRouteProbe({route,drawAt,readQuality:quality.read,applyQuality:quality.setLevel,readBackend:()=>gpu.describe(),
   readFixture:()=>({planetId:r.planetId,knowledgeId:r.knowledgeId,plot:r.plot,scene:world.scene.name,recipeCount:scaleOps.pressureStats().recipes,
    native:[canvas.width,canvas.height],weather:world.describe().environment?.weather,nightFraction:world.describe().environment?.nightFraction,
    originalProbes:world.probes.mesh.count,kind:'actual procedural scale city'}),
   readObservation:observe,finish:()=>gpu.finish(),onState:e=>{status.textContent=e.stage==='timing'?'实测中：程序化雨夜街区 18 秒。':e.stage==='complete'?'路线结束，最低整秒 '+e.stats.minimumFullSecondFps+' FPS。':'程序化城市路线 '+e.stage;}});
  scalePressure=probe;
  status.textContent='开始原生分辨率真实 rAF 采样。';
  lastScalePressure=await probe.run(mode);lastScalePressure.proceduralWarmup=nearestWarm;
  log('scale-pressure-result',{mode,error:lastScalePressure.error,samples:lastScalePressure.frames.length,recipeCount:10000});
  return !lastScalePressure.error;
 }catch(e){lastScalePressure={schema:'cognisphere-g0-scale-route-v1',mode,error:String(e?.message??e),proceduralWarmup:nearestWarm,route:{id:route.id,durationMs:route.durationMs,waypoints:route.waypoints},frames:[]};
  status.textContent='路线未通过：'+lastScalePressure.error;return false;
 }finally{
  world.applyEnvironment({type:'lock',locked:false});world.applyEnvironment({type:'time',phase:old.e.phase});
  world.applyEnvironment({type:'weather',weather:old.e.weatherOverride});world.applyEnvironment({type:'pause',paused:old.e.paused});
  if(old.e.locked)world.applyEnvironment({type:'lock',locked:true});
  quality.setLevel(old.quality);
  if(old.count)world.probes.set(old.count);else world.probes.mesh.count=0;world.probes.mesh.visible=old.probeVisible;
  fixed=old.fixed;pose=old.pose;setCamera(world.camera,old.c);last=performance.now();nextNormalFrame=0;
  scalePressure=null;benchmarkBusy=false;stop.onclick=null;stop.disabled=true;go.disabled=false;settingsChanged();raf=requestAnimationFrame(run);
 }
}

function drawCandidate(scene,c,t,step=true){
 const began=performance.now();
 gpu.draw(scene,c);
 if(step)scaleOps.submitted(t,began,performance.now(),transition?'transfer':display);
}
async function registeredScalePlanet(spec){
 if(spec.id==='P-ML-01')return workspace.scaleKnownPlanet();
 let found=workspace.planetFor(spec.galaxy,spec.id);
 if(!found){
  await workspace.accept({domain:{id:spec.id,parentId:spec.galaxy,starId:spec.galaxy+'-star',name:spec.name,seed:spec.seed},
    created:[{kind:'planet',id:spec.id}],scope:'sample',reviewerSample:true,scaleFixture:true});
  found=workspace.planetFor(spec.galaxy,spec.id);
 }
 if(found){pivots[spec.galaxy]??=[0,0,0];names[spec.galaxy]=spec.name+'星系';names[spec.id]=spec.name+'星球';}
 return found;
}
function gotoSnapshot(){
 const wd=world.describe().workbench;
 return {info:activeWorld,flight,pose,fixed,template:wd.template,stage:wd.stage,
  fixture:wd.mode==='certified-synthetic-fixture',civilization:wd.civilization};
}
async function restoreScaleOrigin(prior,view){
 if(prior.info&&activeWorld?.planetId!==prior.info.planetId){
  await world.usePlanet(prior.info,{fixture:prior.fixture});
 }
 if(prior.info){world.switchProjection(prior.template,{fixture:prior.fixture,phase:prior.stage});world.setSize(prior.civilization);}
 workspace.activate(prior.info);activeWorld=prior.info;flight=prior.flight;pose=prior.pose;fixed=prior.fixed;
 scaleOps.setPlanet(prior.info?.planetId??null);
 restore(view); $('scale-scope-badge').hidden=true; canvas.focus({preventScroll:true});
}
async function returnScalePlot(cause){
 if(scaleJumpBusy||!ready)return;
 const current=nav.describe(), prior=scaleReturn.get(current.entryId);
 if(!prior)return;
 scaleJumpBusy=true;
 try{
  saveVisit();
  const v=nav.back({causeId:cause});if(!v)return;
  scaleReturn.delete(current.entryId);await restoreScaleOrigin(prior,v);
  log('scale-explicit-return',{navigation:nav.describe().entryId,activePlanet:stagePlanet()});
 }catch(e){msg('恢复实际访问位置失败：'+String(e?.message??e));log('scale-return-error',{error:String(e?.message??e)});}
 finally{scaleJumpBusy=false;settingsChanged();}
}
async function jumpToScalePlot(r,{spec,elevation,inspectionAnchor,inspectionRole,source}){
 if(!ready||transition||benchmarkBusy||enterBusy||scaleJumpBusy)return false;
 scaleJumpBusy=true;
 const origin=gotoSnapshot(),actual=here(),originalEntry=nav.describe().entryId;
 const retarget=scaleReturn.has(originalEntry)&&nav.current().layer==='surface';
 let entry=null;
 try{
  const info=await registeredScalePlanet(spec);need(info,'隔离星球未登记');
  // This is an explicit fast locate, not a natural flight or distinct topography.
  saveVisit();await world.usePlanet(info,{fixture:true});
  workspace.activate(info);activeWorld=info;galaxyId=spec.galaxy;
  const {x,z}=r.plot,nextFixed=scaleViewPose(r,{elevation,inspectionAnchor,inspectionRole,mode:'near'});
  const safeZ=z+18,safeY=Math.max(4,nextFixed.altitude,world.sampleTerrain(x,safeZ).height+4.1);
  const init={...makeOrbitEntry(),coordinate:[x,safeY,safeZ],pitch:-.11};
  flight=createManualFlight({sampleTerrain:world.sampleTerrain,obstacles:world.collisionBoxes,initialSnapshot:init});
  pose=flight.getPose();
  fixed=nextFixed;
  fixed.inspection.name='scale-exact-plot';
  display='surface';selected=null;noteId=null;study=null;holo=null;editing=false;draft=null;
  $('core-panel').hidden=true;guide?.close?.();controls?.close?.('scale-location');
  keys.clear();touch.clear();look=[0,0];wheel=0;lastFlightFrame=-1;
  world.update(fixed,at()/1000,0);scaleOps.setPlanet(info.planetId);
  const destination={layer:'surface',entityId:info.planetId,...here()};
  if(retarget){
   need(nav.retargetSurface(destination,{causeId:'user.scale-explicit-retarget',expectEntryId:originalEntry}),'隔离定位重定向失败');
  }else{
   need(nav.enter(destination,{causeId:'user.scale-explicit-locate'}),'隔离返回记录未创建');
   entry=nav.describe().entryId;scaleReturn.set(entry,origin);
  }
  $('scale-scope-badge').hidden=false;$('scale-scope-badge').textContent=r.name+' · '+r.districtName+' · 位置定位（非实飞）';
  syncOverlay();panel();hud();settingsChanged();
  canvas.focus({preventScroll:true});
  log('scale-explicit-locate',{source,knowledgeId:r.knowledgeId,planetId:info.planetId,
   geographicFixture:'same A8 geodetic terrain template, distinct isolated views',authoritativeWrites:0});
  return true;
 }catch(e){
  if(entry){nav.back({causeId:'rollback.failed-scale-locate'});scaleReturn.delete(entry);}
  else if(retarget&&nav.current().entityId!==actual.activeWorld?.planetId){nav.retargetSurface({...nav.current(),...actual,layer:'surface',entityId:origin.info?.planetId??nav.current().entityId},{causeId:'rollback.failed-scale-retarget',expectEntryId:originalEntry});}
  try{await restoreScaleOrigin(origin,{...nav.current(),...actual});}catch{}
  msg('未能定位隔离地块：'+String(e?.message??e));return false;
 }finally{scaleJumpBusy=false;settingsChanged();}
}
Object.defineProperty(window,'g0Scale',{value:Object.freeze({
 describe:()=>({...scaleOps.describe(),ready,fault,display,transition:transition?.label??null,actualNavigation:nav?.describe()??null,hybrid:hybridProof()}),
 startCapture:scaleOps.startCapture,setCapturePhase:scaleOps.setCapturePhase,stopCapture:scaleOps.stopCapture,readCapture:scaleOps.readCapture,pressureResult:()=>lastScalePressure?clone(lastScalePressure):null
})});


const at=()=>performance.now()-start;
const gal=(id=galaxyId)=>atlas.galaxies?.[id]??(id==='G-AI'?atlas.galaxy:null);
const atlasCam=()=>display==='universe'?atlas.universe.camera:gal().camera;
const camera=()=>display==='surface'?world.camera:display==='knowledge'?rc:atlasCam();
const drawRoot=()=>display==='surface'?world.scene:display==='knowledge'?roomScene:display==='universe'?atlas.universe.scene:gal().scene;
function log(type,fields={}){eventLog.push({type,ms:at(),...fields});if(eventLog.length>4000)eventLog.shift();}
function msg(s){$('notice').textContent=s;noticeUntil=performance.now()+4500;}
function fail(e){startup.stopObservingFrames?.();fault=String(e?.stack??e);ready=false;cancelAnimationFrame(raf);$('fault').hidden=false;$('fault').textContent='实时三维运行中止。没有使用静态图或视频替代。 '+fault;console.error(e);}
async function sha(buffer){return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buffer)),x=>x.toString(16).padStart(2,'0')).join('');}
function local(src){
 const u=new URL(src,location.href);
 need(u.origin===location.origin&&!u.username&&!u.password&&!u.search&&!u.hash&&/^\/docs\/v2r\/evidence\/A(?:[2-9]|10)\//.test(u.pathname),'unlisted local asset '+u.pathname);return u;
}
async function parseGLB(src,meta={}){
 const raw=src instanceof ArrayBuffer?src:src.buffer.slice(src.byteOffset,src.byteOffset+src.byteLength);
 need(raw.byteLength>24&&raw.byteLength<48*1024*1024,'GLB buffer out of bounds');
 const parser=new T.GLTFLoader();
 parser.manager.setURLModifier(s=>s.startsWith('blob:'+location.origin+'/')||s.startsWith('data:')?s:local(s).href);
 const obj=await parser.parseAsync(raw,'');
 if(!meta.file)obj.sourceFingerprint={sha256:await sha(raw),bytes:raw.byteLength,...inspectGLB(raw)};return obj;
}
async function loadGLB(src,hash){
 const u=local(src),p=u.pathname;
 if(!cache.has(p))cache.set(p,(async()=>{
  const r=await fetch(u,{cache:'no-store',mode:'same-origin'});need(r.ok,'missing local GLB '+p);
  const raw=await r.arrayBuffer();sources.set(p,{path:p,sha256:await sha(raw),bytes:raw.byteLength,...inspectGLB(raw)});return raw;
 })());
 const raw=await cache.get(p),f=sources.get(p);
 if(typeof hash==='string')need(hash.toLowerCase()===f.sha256,'invalid local GLB '+p);
 const g=await parseGLB(raw,{file:p});g.sourceFingerprint=f;return g;
}
function here(){
 return {display,galaxyId,camera:cameraState(camera()),pivot:pivots[display==='universe'?'universe':galaxyId]??null,
  flight:flight?.snapshot()??null,view:{selected,projection,layers:{...layers},noteId,holo,study,draft,editing,readerScrollTop,fixed}};
}
function saveVisit(){nav.replace(here());}
function visit(layer,entityId,causeId){saveVisit();nav.enter({layer,entityId,...here()},{causeId});}
function restore(v){
 display=v.display;galaxyId=v.galaxyId;const q=v.view??{};
 selected=q.selected??null;projection=q.projection??'map';layers={formal:true,free:false,study:false,...q.layers};
 noteId=q.noteId??null;holo=q.holo??null;study=q.study??null;draft=q.draft??null;editing=q.editing===true;readerScrollTop=q.readerScrollTop??0;fixed=q.fixed??null;
 if(v.pivot)pivots[display==='universe'?'universe':galaxyId]=v.pivot;
 if(v.camera)setCamera(camera(),v.camera);
 if(display==='surface'&&v.flight&&flight){
  const f=flight.snapshot();if(JSON.stringify(f.coordinate)!==JSON.stringify(v.flight.coordinate)||f.heading!==v.flight.heading||f.pitch!==v.flight.pitch)pose=flight.restore(v.flight,{hold:true});
 }
 syncOverlay();panel();hud();log('restore',{layer:v.layer,entityId:v.entityId,camera:v.camera,projection,layers});
}
function anchors(mount=true){
 if(!mount){syncOverlay();return;}
 const convert=rows=>rows.map(x=>({id:x.id,name:x.label,position:x.object.position.toArray(),status:'formal'}));
 rel.setAnchors('universe',convert(atlas.universe.targets));
 rel.setAnchors('galaxy',convert(atlas.galaxy.targets));
 rel.setAnchors('surface',SURFACE_ANCHORS.map(x=>({...x,position:planetPoint(x.x,world.sampleTerrain(x.x,x.z).height+6,x.z)})));
 if(!mount)return;
 rel.mountLabels($('relation-labels'),canvas);
 rel.mountControls($('relation-controls'),{
  onFocusChange:(kind,id)=>{if(kind==='enter')focusMode(id);if(kind==='exit')focusMode(null);},onLayerChange:(id,yes)=>lineToggle(id,yes),
 });
}
function syncOverlay(){
 const canLink=workspace.mode==='sample'||(display==='surface'&&workspace.active?.template==='ai'&&world.isReviewCertified());
 const parent=!canLink?null:display==='surface'?world.scene:display==='universe'?atlas.universe.scene:
  display==='galaxy'&&galaxyId==='G-AI'?atlas.galaxy.scene:null;
 if(parent&&rel.root.parent!==parent)parent.add(rel.root);rel.root.visible=!!parent;
 if(display==='surface'&&workspace.active?.template==='generic')rel.root.visible=false;
 rel.setScope(display==='surface'?'surface':display==='galaxy'?'galaxy':'universe');
 rel.select(display==='surface'?selected:null);
 for(const [id,yes] of Object.entries(layers))rel.setLayer(id==='free'?'jump':id,yes);
 if(study&&display==='surface')rel.enterFocus(study);else rel.exitFocus();
 const a=rel.inspect();
 world.setFocus(study?a.focus?.relevantIds??null:selected?[selected,...a.relatedIds??[]]:null);
}
function lineToggle(id,yes){
 const k=id==='jump'?'free':id;if(!Object.hasOwn(layers,k))return;
 layers[k]=!!yes;syncOverlay();panel();saveVisit();settingsChanged();log('line-visibility',{kind:k,enabled:!!yes});
}
function buildingData(){
 const site=Object.values(SITES).find(s=>s.id===selected);
 if(!site)return null;
 const rr=rel.relationsFor(selected).map(e=>({id:e.id,targetId:e.targetId??e.toId??e.to,
  title:e.title??e.label??e.targetName??e.targetId??e.to,type:e.type??'关联',status:e.status??'confirmed'}));
 return demoBuilding(site.knowledgeId,notes,rr);
}
function panel(){
 if(!panels)return;const d=nav.describe(),v=d.current;
 const mode=({building:'detail',knowledge:'knowledge',reading:'reading',note:'reading',focus:selected?'detail':'tools'})[v.layer]??'hidden';
 panels.update({mode,building:buildingData(),noteId,note:noteId?notes.get(noteId):null,holoNode:holo,editable:true,editing,draft,
  readerScrollTop,projection,layerVisibility:layers,focus:study?{id:study,title:'考前复习 · 相关建筑和顺序'}:null,historyDepth:d.historyDepth,showTools:v.layer==='building',allowKnowledge:v.layer==='building'});
}

function hud(){
 const d=nav.describe(),layer=d.current.layer,bar=$('breadcrumb'),alt=(fixed??pose)?.altitude??0;
 document.body.dataset.layer=layer;bar.replaceChildren();
 for(const [i,x] of d.trail.entries()){const e=document.createElement(i===d.trail.length-1?'b':'span');e.textContent=(i?' › ':'')+(scaleReturn.has(x.entryId)?'隔离地块 · '+(names[x.entityId]??x.entityId):(names[x.entityId]??title[x.layer]??x.layer));bar.append(e);}
 $('back').disabled=!d.canBack||!!transition;$('planet-controls').hidden=layer!=='surface';
 $('layers').hidden=['knowledge','reading','note'].includes(layer)||!!transition||!workspace.describe().visibleGalaxies.length;
 $('crosshair').hidden=layer!=='surface'||!!transition;
 const phase=alt>=ORBIT_EXIT_ALT?'行星轨道':alt>=1000?'进入大气':alt>=430?'穿越云层':'滨海低空';
 $('state-chip').textContent=transition?'持续推进观察尺度…':layer==='surface'?(fixed?'固定机位 · '+phase:phase):title[layer]??'知穹';
 $('telemetry').textContent=phase+' · '+(alt>=1000?(alt/1000).toFixed(2)+' km':alt.toFixed(1)+' m');
 $('pause').textContent=pose?.paused?'恢复飞行':'冻结镜头';$('pause').setAttribute('aria-pressed',String(!!pose?.paused));
 $('hint').textContent=({universe:'拖动平移 · 滚轮缩放 · 点击天体深入',galaxy:'拖动三维环绕 · 滚轮缩放 · 点击星球进入轨道',
  surface:'WASD 移动 · Q 降低高度 / E 上升 · 拖动转向 · Shift 加速 · 点击建筑',building:'点击进入知识空间，或返回真实来处',
  focus:'只改变显示：位置、正式关系和学习状态不变',knowledge:'拖拽观察 · 点击立体全息构件 · 保留可返回的实际来路',reading:'专注阅读 · 编辑仅留在本次样板会话',note:'稳定笔记 · Esc 返回真正来处'})[layer]??'';
 const f=$('hint');if(fixed&&layer==='surface')f.textContent+=' · 固定机位不算自由飞行';reportUI();
}
function morph({scene,c,from,to,duration,center=null,label,end}){
 if(transition)return;
 keys.clear();touch.clear();look=[0,0];wheel=0;
 transition={id:++serial,scene,c,from,to,duration,center,label,end,start:performance.now(),samples:[],last:0};
 const perfKind={'chart-to-3d-galaxy':'enter-galaxy','matched-planet-orbital-entry':'enter-planet','actual-orbit-return-to-galaxy':'return-galaxy','galaxy-to-recorded-chart':'return-universe'}[label];
 scaleTransferId=perfKind&&scaleOps.beginInteraction(perfKind,lastInput?{isTrusted:lastInput.trusted,timeStamp:lastInput.inputEventTime}:null);scaleTransferFirst=false;
 if(scaleTransferId)scaleOps.markInteraction(scaleTransferId,'input');
 startup.beginTransfer(serial,label,{...(lastInput??{}),kind:label.includes('return')?'return':'enter'});lastInput=null;
 log('transition-start',{label,id:serial});hud();
}
function chartToGalaxy(id,cause){
 const g=gal(id),a=workspace.filter(atlas.universe.targets).find(x=>x.id===id);if(!g||!a)return;
 $('core-panel').hidden=true;
 const c=atlas.universe.camera,scale=.18,offset=a.object.position.toArray();
 const from=cameraState(c),to=similarity(T,cameraState(g.camera),{offset,scale});
 const mount=new T.Group();mount.name='live-zoom-galaxy-coordinate-bridge';mount.position.fromArray(offset);mount.scale.setScalar(scale);
 atlas.universe.scene.add(mount);mount.add(g.scene);visit('galaxy',id,cause);
 morph({scene:atlas.universe.scene,c,from,to,duration:1250,label:'chart-to-3d-galaxy',end:()=>{
  g.scene.removeFromParent();mount.removeFromParent();setCamera(c,from);display='galaxy';galaxyId=id;
  rel.clearJump();syncOverlay();saveVisit();panel();
 }});
}
async function enterPlanet(cause,pid){
 if(enterBusy||transition||benchmarkBusy||scaleJumpBusy||scaleOps.learningOpen)return;
 const info=workspace.planetFor(galaxyId,pid);if(!info)return;
 enterBusy=true;const acceptedInput=lastInput;settingsChanged();
 try{
  await world.usePlanet(info,{fixture:workspace.mode==='sample'||info.reviewerSample===true});workspace.activate(info);
  activeWorld=info;fixed=null;lastInput=acceptedInput;
  const seed=makeOrbitEntry({east:-125,south:215,altitude:46000,headingDeg:0,pitchDeg:-88.7});
  flight=createManualFlight({sampleTerrain:world.sampleTerrain,obstacles:world.collisionBoxes,initialSnapshot:seed});
  pose=flight.getPose();lastFlightFrame=-1;world.update(pose,at()/1000,0);
  const c=gal().camera,from=cameraState(c),to=bridgePlanet(T,info.planet,cameraState(world.camera),CENTER,RADIUS);
  const test=setCamera(new T.PerspectiveCamera(to.fov,world.camera.aspect,to.near,to.far),to);
  const error=maxNdcError(T,world.camera,test,[world.identity().landmarkWorld,...Object.values(world.anchors)],info.planet.surfacePoint);
  need(error<1e-7,'broken true spherical camera handoff');
  bridge={planetId:info.planetId,terrainShared:info.preview.sharedGeometry,firstPosition:pose.coordinate.slice(),maxNdcError:error};
  visit('surface',info.planetId,cause);
  morph({scene:gal().scene,c,from,to,duration:1550,center:info.planet.center,label:'matched-planet-orbital-entry',end:()=>{
   setCamera(c,from);display='surface';$('speed').value='1';syncOverlay();saveVisit();panel();canvas.focus({preventScroll:true});
  }});
 }catch(e){msg('进入行星失败：'+String(e?.message??e));log('entry-error',{detail:String(e?.stack??e)});}
 finally{enterBusy=false;settingsChanged();}
}
function choose(id,via,trusted,inputEventTime=null){
 if(transition||benchmarkBusy||enterBusy||scaleJumpBusy||scaleOps.learningOpen)return;lastInput={trusted,inputEventTime};log('atlas-selection',{id,via,trusted,display});
 if(display==='universe'&&id==='CORE'){makeCorePanel();return;}
 if(display==='universe'&&gal(id)&&workspace.isVisible(id)){
  if(id==='G-SYSTEMS'&&layers.free){rel.setJump('G-AI',id);log('temporary-jump-start',{from:'G-AI',to:id});}
  chartToGalaxy(id,'user.pick.'+id);
 }else if(display==='galaxy'&&workspace.hasPlanet(galaxyId,id))void enterPlanet('user.pick.'+id,id);
 else if(display==='galaxy'&&gal().targets.find(x=>x.id===id)?.role==='management-star'){msg('领域管理恒星 · 由当前星系的行星组成，不增加待核验知识。');log('management-star-open',{id});}
 else msg('隔离预览：此对象没有接入本阶段的下一级。');
}
function focusBuilding(hit,cause){
 if(!hit?.verified||display!=='surface'||transition)return;
 const c=world.camera,from=cameraState(c),to=c.clone();to.lookAt(...(hit.point??world.anchors[hit.id]));to.fov=Math.max(30,from.fov-8);to.updateProjectionMatrix();to.updateMatrixWorld();
 visit('building',hit.id,cause);selected=hit.id;projection='map';noteId=null;syncOverlay();saveVisit();panel();
 morph({scene:world.scene,c,from,to:cameraState(to),duration:630,label:'certified-building-focus',end:()=>{saveVisit();panel();}});
}
function enterRoom(){
 const s=Object.values(SITES).find(x=>x.id===selected);if(!s||transition||nav.current().layer!=='building')return;
 visit('knowledge',s.knowledgeId,'user.enter-independent-knowledge');
 roomId=s.knowledgeId;const cacheRoom=rooms.get(roomId);
 room=cacheRoom?.r??createKnowledgeSpace(T,{knowledgeId:roomId,domain:roomId==='K-MATMUL'?'math':'machine-learning'});
 roomScene=cacheRoom?.s??new T.Scene();roomScene.name='A2.knowledge.'+roomId;roomScene.background=new T.Color(0x081322);if(room.root.parent!==roomScene)roomScene.add(room.root);
 rc=cacheRoom?.c??new T.PerspectiveCamera(room.cameraPose.fov??45,canvas.clientWidth/Math.max(1,canvas.clientHeight),.03,320);rc.position.fromArray(room.cameraPose.position);
 roomPivot=room.cameraPose.target.slice();rc.lookAt(...roomPivot);rc.updateMatrixWorld();room.setFocused?.(false);
 display='knowledge';noteId=null;holo=null;syncOverlay();saveVisit();panel();hud();log('independent-space',{id:roomId,root:room.root.name});
}
function goBack(cause='user.back'){
 if(!nav.describe().canBack||transition||benchmarkBusy||enterBusy||scaleJumpBusy||scaleOps.learningOpen)return;
 const before=nav.current(),g=gal();
 if(scaleReturn.has(nav.describe().entryId)){void returnScalePlot(cause);return;} if(before.layer==='surface'&&(fixed??pose).coordinate[1]<ORBIT_EXIT_ALT){msg('请先按 E 升到 22.5 km 以上的轨道。不从低空瞬移。');return;}
 saveVisit();const v=nav.back({causeId:cause});if(!v)return;
 if(before.layer==='surface'&&v.layer==='galaxy'){
  const pl=activeWorld?.planet??atlas.planet;
   const c=g.camera,from=bridgePlanet(T,pl,cameraState(world.camera),CENTER,RADIUS);
  setCamera(c,from);morph({scene:g.scene,c,from,to:v.camera,duration:1450,center:pl.center,label:'actual-orbit-return-to-galaxy',end:()=>restore(v)});
 }else if(before.layer==='galaxy'&&v.layer==='universe'){
  const c=atlas.universe.camera,offset=atlas.universe.targets.find(x=>x.id===before.entityId).object.position.toArray(),scale=.18;
  const from=similarity(T,cameraState(g.camera),{offset,scale}),mount=new T.Group();mount.position.fromArray(offset);mount.scale.setScalar(scale);
  atlas.universe.scene.add(mount);mount.add(g.scene);setCamera(c,from);
  morph({scene:atlas.universe.scene,c,from,to:v.camera,duration:1250,label:'galaxy-to-recorded-chart',end:()=>{
   g.scene.removeFromParent();mount.removeFromParent();restore(v);
  }});
 }else{restore(v);if(v.layer==='knowledge')room?.setFocused?.(false);}
 canvas.focus({preventScroll:true});
}
function focusMode(id){
 if(display!=='surface'||transition)return;
 if(id&&!study){
  visit('focus',nav.current().entityId??PLANET_ID,'user.study-overlay');
  study='exam-review';layers.study=true;syncOverlay();saveVisit();panel();hud();log('study-enter',{id:study});
 }else if(!id&&study&&nav.current().layer==='focus'){goBack('user.exit-study-overlay');}
}
function panelIntent(q){
 if(!q?.type)return;const id=q.noteId??q.id??q.targetId??null;log('panel-ui',{type:q.type,id});
 if(q.type==='enterKnowledge')enterRoom();
 else if(q.type==='back'||q.type==='close')goBack('user.panel-'+q.type);
 else if(q.type==='projection'){projection=q.id;saveVisit();panel();}
 else if(q.type==='toggleLayer')lineToggle(q.id,q.enabled);
 else if(q.type==='focusGoal')focusMode('exam-review');
 else if(q.type==='exitFocus')focusMode(null);
 else if(q.type==='selectRelation'){
  const match=[...world.objects.values()].find(s=>[s.id,s.knowledgeId].includes(q.targetId));
  if(match)focusBuilding({id:match.id,verified:true},'user.view-related-projection');
  else msg('此关系仍待复核或不是本场景中的可访问投影。');
 }else if(['reading','openNote','editNote'].includes(q.type)){
  const n=notes.get(q.noteId??buildingData()?.notes?.find(a=>a.kind==='personal')?.id);
  if(!n){msg('稳定笔记不存在或不可用；不会改跳相似记录。');return;}
  if(noteId!==n.id||!['reading','note'].includes(nav.current().layer)){
   visit(q.type==='openNote'?'note':'reading',n.id,'user.'+q.type);noteId=n.id;editing=false;draft=null;readerScrollTop=0;
  }
  if(q.type==='editNote'&&n.kind==='personal'){
   editing=true;draft={noteId,value:n.body,selectionStart:0,selectionEnd:0,scrollTop:0,expectedVersion:n.version};
  }
  room?.setFocused?.(true);saveVisit();panel();hud();
 }else if(q.type==='notePosition'){readerScrollTop=q.scrollTop;saveVisit();}
 else if(q.type==='noteDraft'){
  if(q.noteId!==noteId)return;const {type,...d}=q;draft=d;saveVisit();
 }else if(q.type==='saveNote'){
  const r=notes.save(q);if(r.ok){editing=false;draft=null;saveVisit();panel();log('synthetic-note-saved',{noteId,changed:r.changed});}
  else msg('未更新本次会话模拟笔记。');
 }else if(q.type==='discardDraft'){editing=false;draft=null;saveVisit();panel();}
}

function projected(c,v){
 const r=canvas.getBoundingClientRect(),p=v.clone().project(c);
 return {xyz:p.toArray(),xy:[r.left+(1+p.x)*r.width*.5,r.top+(1-p.y)*r.height*.5]};
}
function labels(c){
 for(const n of labelNodes.values())n.hidden=true;
 document.getElementById("relation-labels").hidden=!rel.root.visible||!!transition;
 if(transition)return;
 const layer=nav.current().layer,items=display==='universe'?workspace.filter(atlas.universe.targets):display==='galaxy'?workspace.filter(gal().targets):
  display==='surface'&&(fixed??pose)?.altitude<750?[...world.objects].filter(([o,s])=>o.visible&&world.anchors[s.id]).map(([,s])=>({id:s.id,label:s.label,position:world.anchors[s.id]})):
  layer==='knowledge'?room?.anchors??[]:[];
 for(const x of items){
  const key=display+'-'+x.id,interactive=display==='universe'||display==='galaxy';
  let n=labelNodes.get(key);
  if(!n){
   n=document.createElement(interactive?'button':'span');n.dataset.target=x.id;
   if(interactive){n.type='button';n.addEventListener('click',e=>choose(x.id,'projected-label',e.isTrusted,e.timeStamp));}
   else n.className='caption';
   $('labels').append(n);labelNodes.set(key,n);
  }
  n.textContent=x.label;
  const [a,b,d]=projected(c,x.object?x.object.getWorldPosition(new T.Vector3()):new T.Vector3(...x.position)).xyz;
  n.hidden=Math.abs(a)>.94||Math.abs(b)>.82||d< -1||d>1;
  if(!n.hidden){n.style.left=((a+1)*50)+'%';n.style.top=((1-b)*50)+'%';}
 }
 if(rel.root.visible)rel.updateLabels(c);
}
function rayAt(x,y,trusted,inputEventTime){
 if(transition||scaleJumpBusy||scaleOps.learningOpen)return;
 const r=canvas.getBoundingClientRect(),n=new T.Vector2((x-r.left)/r.width*2-1,1-(y-r.top)/r.height*2),layer=nav.current().layer;
 if(display==='surface'&&!['reading','note'].includes(layer)){
  const scaleHit=scaleOps.hitAt(n,camera(),{occluders:[world.city.root,world.terrain.group,world.neighborhood.root],event:{isTrusted:trusted,timeStamp:inputEventTime}});
  if(scaleHit)return;
  const hit=world.pick(n);
  if(hit&&hit.id!==selected){const d={...hit,screen:[x,y],trusted,layer:'ground'};hits.push(d);log('certified-triangle-pick',d);
   pose=flight.stop?.()??pose;focusBuilding(hit,'user.pick-visible-certified-mesh');}
  return;
 }
 if(!['universe','galaxy','knowledge'].includes(layer))return;
 const items=display==='universe'?workspace.filter(atlas.universe.targets):display==='galaxy'?workspace.filter(gal().targets):room?.picks??[];
 const by=new Map(items.map(a=>[a.proxy??a.object,a]));
 ray.setFromCamera(n,camera());
 for(const h of ray.intersectObjects([...by.keys()],true)){
  let obj=h.object;
  while(obj&&!by.has(obj))obj=obj.parent;
  if(!obj)continue;const a=by.get(obj);
  if(display==='knowledge'){
   room.select(a.id);const d=room.describe(),node=[...(d.nodes??[]),...(d.relations??[])].find(x=>x.id===a.id||x.pickId===a.id);
   holo={id:a.id,title:node?.title??node?.label??a.id,description:node?.description??'真实三维构件已选中。'};
   const q={id:a.id,mesh:h.object.name,faceIndex:h.faceIndex,distance:h.distance,trusted,layer:'hologram'};hits.push(q);log('hologram-triangle-pick',q);
   saveVisit();panel();
  }else choose(a.id,'actual-3d-ray',trusted,inputEventTime);
  return;
 }
}
function rotate(dx,dy){
 const c=camera(),p=new T.Vector3(...(display==='knowledge'?roomPivot:pivots[galaxyId]??[0,0,0]));
 const s=new T.Spherical().setFromVector3(c.position.clone().sub(p));
 s.theta-=dx*.0048;s.phi=clamp(s.phi-dy*.0046,.1,Math.PI-.1);
 c.position.copy(p).add(new T.Vector3().setFromSpherical(s));c.up.set(0,1,0);c.lookAt(p);c.updateMatrixWorld();
}
function pan(dx,dy){const c=camera(),p=pivots.universe,s=.00063*c.position.distanceTo(new T.Vector3(...p));
 c.position.add(new T.Vector3(-dx*s,dy*s,0));pivots.universe=[p[0]-dx*s,p[1]+dy*s,p[2]];c.updateMatrixWorld();}
function zoom(d){
 const c=camera(),p=new T.Vector3(...(display==='knowledge'?roomPivot:pivots[display==='universe'?'universe':galaxyId]));
 const v=c.position.clone().sub(p),r=clamp(v.length()*Math.exp(d*.0011),display==='knowledge'?4:8,display==='knowledge'?32:108);
 c.position.copy(p).add(v.normalize().multiplyScalar(r));c.updateMatrixWorld();
}
const codes=new Set(['KeyW','KeyA','KeyS','KeyD','KeyQ','KeyE','ArrowLeft','ArrowRight','ArrowUp','ArrowDown','ShiftLeft','ShiftRight','AltLeft','AltRight']);
function bind(){
 canvas.addEventListener('keydown',e=>{
  if(!ready||transition||scaleJumpBusy||scaleOps.learningOpen||!codes.has(e.code))return;
  const layer=nav.current().layer;
  if(layer==='surface'){e.preventDefault();releaseFixed();if(!e.repeat)log('key-down',{code:e.code,trusted:e.isTrusted});keys.add(e.code);}
  else if(e.code.startsWith('Arrow')&&['knowledge','galaxy','universe'].includes(layer)){
   e.preventDefault();const x=e.code==='ArrowLeft'?20:e.code==='ArrowRight'?-20:0,y=e.code==='ArrowUp'?20:e.code==='ArrowDown'?-20:0;
   if(layer==='universe')pan(x,y);else rotate(x,y);
  }
 });
 window.addEventListener('keyup',e=>{if(keys.delete(e.code))log('key-up',{code:e.code,trusted:e.isTrusted});});
 window.addEventListener('keydown',e=>{if(e.key==='Escape'&&ready){e.preventDefault();if(benchmarkBusy){if(scalePressure)scalePressure.abort('用户停止');else routeProbe?.abort('user escape');return;}if(offline?.visible){offline.close();return;}if(guideShown){guide.close();return;}if(controlShown){controls.close('escape');return;}if(!$('core-panel').hidden){$('core-panel').hidden=true;return;}if(panels.handleEscape?.()!==true){lastInput={trusted:e.isTrusted,inputEventTime:e.timeStamp};goBack('user.escape');}}});
 window.addEventListener('blur',()=>{keys.clear();touch.clear();pointer=null;look=[0,0];wheel=0;});canvas.addEventListener('blur',()=>keys.clear());
 canvas.addEventListener('pointerdown',e=>{if(transition||scaleJumpBusy||scaleOps.learningOpen||(e.pointerType==='mouse'&&e.button!==0))return;
  canvas.focus({preventScroll:true});pointer={id:e.pointerId,x:e.clientX,y:e.clientY,moved:0};canvas.setPointerCapture(e.pointerId);});
 canvas.addEventListener('pointermove',e=>{
  if(!pointer&&!transition&&!scaleJumpBusy&&!scaleOps.learningOpen&&display==='surface'&&performance.now()-scaleHoverAt>105){
   scaleHoverAt=performance.now();const b=canvas.getBoundingClientRect();
   scaleOps.hitAt(new T.Vector2((e.clientX-b.left)/b.width*2-1,1-(e.clientY-b.top)/b.height*2),camera(),{hover:true,occluders:[world.city.root,world.terrain.group,world.neighborhood.root]});
  }
  if(!pointer||pointer.id!==e.pointerId||transition||scaleJumpBusy||scaleOps.learningOpen)return;
  const dx=e.clientX-pointer.x,dy=e.clientY-pointer.y;pointer.x=e.clientX;pointer.y=e.clientY;pointer.moved+=Math.hypot(dx,dy);
  if(pointer.moved<2)return;
  const layer=nav.current().layer;
  if(layer==='surface'){
    releaseFixed();const u=.0035*H/Math.max(640,canvas.clientHeight);look[0]=clamp(look[0]-dx*u,-.65,.65);look[1]=clamp(look[1]-dy*u,-.65,.65);
  }else if(layer==='universe')pan(dx,dy);else if(layer==='galaxy'||layer==='knowledge')rotate(dx,dy);
  log('drag',{layer,dx,dy,trusted:e.isTrusted});
 });
 canvas.addEventListener('pointerup',e=>{if(pointer?.id!==e.pointerId)return;
  const p=pointer;pointer=null;if(p.moved<5)rayAt(e.clientX,e.clientY,e.isTrusted,e.timeStamp);else if(!transition)saveVisit();});
 for(const k of ['pointercancel','lostpointercapture'])canvas.addEventListener(k,e=>{if(pointer?.id===e.pointerId)pointer=null;});
 canvas.addEventListener('wheel',e=>{e.preventDefault();if(transition)return;
  const l=nav.current().layer;if(['universe','galaxy','knowledge'].includes(l))zoom(e.deltaY);
  else if(l==='surface'){releaseFixed();wheel=clamp(wheel-Math.sign(e.deltaY)*.49,-1,1);}
 },{passive:false});
 for(const b of document.querySelectorAll('[data-drive]')){
  b.addEventListener('pointerdown',e=>{if(nav.current().layer!=='surface'||transition)return;e.preventDefault();releaseFixed();touch.set(e.pointerId,b.dataset.drive);b.setPointerCapture(e.pointerId);log('touch-drive',{axis:b.dataset.drive,trusted:e.isTrusted});});
  for(const k of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(k,e=>touch.delete(e.pointerId));
 }
 $('speed').addEventListener('change',e=>{flight?.setSpeedMultiplier(+e.target.value);canvas.focus({preventScroll:true});log('throttle',{value:+e.target.value,trusted:e.isTrusted});});
 $('pause').addEventListener('click',()=>{if(!flight)return;pose=pose.paused?flight.resume():flight.pause();keys.clear();touch.clear();hud();canvas.focus({preventScroll:true});});
 $('guide-toggle').addEventListener('click',()=>{if(!ready||quietMode()||benchmarkBusy)return;if(guideShown)guide.close();else guide.open('dialogue');});
 $('back').addEventListener('click',e=>{lastInput={trusted:e.isTrusted,inputEventTime:e.timeStamp};goBack();});
}
function flightInput(dt){
 const k=(a,b)=>Number(keys.has(a))-Number(keys.has(b)),v=[...touch.values()],m=(a,b)=>Number(v.includes(a))-Number(v.includes(b)),
 val={forward:clamp(k('KeyW','KeyS')+m('forward','forward-')+wheel,-1,1),strafe:clamp(k('KeyD','KeyA')+m('strafe','strafe-'),-1,1),
 rise:clamp(k('KeyE','KeyQ')+m('rise','rise-'),-1,1),yaw:look[0]+k('ArrowRight','ArrowLeft')*dt*1.26,pitch:look[1]+k('ArrowUp','ArrowDown')*dt*1.11,
 fast:keys.has('ShiftLeft')||keys.has('ShiftRight'),fine:keys.has('AltLeft')||keys.has('AltRight')};
 look=[0,0];wheel*=Math.pow(.025,dt);if(Math.abs(wheel)<.03)wheel=0;return val;
}
function frame(t,step=true){
 const raw=last?t-last:0,dt=clamp(raw/1000,0,.075),sec=Math.max(0,(t-start)/1000);
 if(step){last=t;if(raw>0){frameDt.push(raw);if(frameDt.length>38000)frameDt.shift();}}
 if(benchmarkBusy||scaleOps.learningOpen||scaleJumpBusy)return;
 const layer=nav.current().layer;atlas.update(sec);guideModel?.frame(dt,sec);
 let c;
 if(transition){
  const f=transition,u=clamp((t-f.start)/f.duration,0,1);c=f.c;blendCamera(T,c,f.from,f.to,u,f.center);
  if(t-f.last>=23||u>=1){f.last=t;f.samples.push({u,p:c.position.toArray(),q:c.quaternion.toArray(),fov:c.fov});}
  if(f.scene===world.scene&&pose)world.update(fixed??pose,sec,dt,{preserveCamera:true});
  scaleOps.tick({raf:t,visible:false});world.probes.beforeDraw();quality.withFrame(()=>drawCandidate(f.scene,c,t,step));
  if(step&&scaleTransferId&&!scaleTransferFirst){scaleTransferFirst=true;scaleOps.markInteraction(scaleTransferId,'first-submit');}frames++;if(step)startup.transferFrame(f.id,t);
  if(u>=1){scaleTransferDestination=scaleTransferId;scaleTransferId=null;finishTransfer=f.id;transition=null;transfer.push({id:f.id,name:f.label,durationMs:f.duration,samples:f.samples});f.end();hud();}
 }else{
  c=camera();
  if(display==='surface'){
   if(layer==='surface'&&step&&!fixed)pose=flight.step(dt,flightInput(dt));
   world.update(fixed??pose,sec,dt,{preserveCamera:layer!=='surface'});applyScaleInspectionFov();
   if(layer==='surface'&&step&&pose.manualFrame!==lastFlightFrame){
    cloudReceipt=world.cloudDensity();
    trace.push({...flightReceipt(pose,{insideCloud:cloudReceipt}),ms:at(),entryId:nav.describe().entryId,drawFrame:frames});
    lastFlightFrame=pose.manualFrame;if(trace.length>16000)trace.shift();
   }
  }else{gpu.renderer.toneMappingExposure=1.2;if(display==='knowledge'&&layer==='knowledge')room.update?.(sec);}
  if(step&&display==='surface'&&review.quality==='adaptive'&&raw>0){
   review.slow.push(raw);if(review.slow.length>60)review.slow.shift();
   if(review.slow.length>=50&&review.slow.filter(v=>v>33.4).length>22&&quality.read().level<quality.read().maxLevel){
    quality.setLevel(quality.read().level+1);review.slow=[];log('normal-adaptive-degrade',quality.read());settingsChanged();
   }
  }
  scaleOps.setPlanet(stagePlanet());scaleOps.tick({raf:t,visible:display==='surface',position:display==='surface'?c.position:null});
  world.probes.beforeDraw();quality.withFrame(()=>drawCandidate(drawRoot(),c,t,step));frames++;
  if(step&&scaleTransferDestination){scaleOps.markInteraction(scaleTransferDestination,'destination-submit');scaleOps.markInteraction(scaleTransferDestination,'complete');scaleTransferDestination=null;}
  if(step&&finishTransfer!==null){startup.transferFrame(finishTransfer,t,{destination:true});startup.endTransfer(finishTransfer,{fields:{display,layer}});finishTransfer=null;}
 }
 if(t>=uiAt){labels(c);hud();uiAt=t+135;}
 if(noticeUntil&&t>noticeUntil){$('notice').textContent='';noticeUntil=0;}
}
// Normal interactive preview targets 60 Hz to avoid needless thermal load.
// The independent pressure probe uses unmodified raw rAF and does not call run().
function run(t){
 if(!ready||benchmarkBusy)return;const step=1000/60;
 try{
  if(!scaleOps.learningOpen&&!scaleJumpBusy&&t>=nextNormalFrame-.25){
   nextNormalFrame=nextNormalFrame&&t-nextNormalFrame<step?nextNormalFrame+step:t+step;
   frame(t);
  }
  raf=requestAnimationFrame(run);
 }catch(e){fail(e);}
}

function state(){
 return {ready,fault,display,transition:transition?.label??null,frames,selected,noteId,holo,study,projection,layers,
  workspace:workspace?.describe(),guide:guide?.inspect(),guideModel:guideModel?.describe(),controls:controls?.describe(),offlineComparison:offline?.inspect(),inspection:fixed?.inspection??null,quality:quality?.read(),benchmarkBusy,
   render:gpu?.describe(),viewport:[canvas.width,canvas.height],camera:atlas?cameraState(camera()):null,
  world:world?.describe(),planet:pose??null,bridge:bridge??null,room:room?.describe()??null,
  nav:nav?.describe(),relation:rel?.inspect(),hits:hits.slice(),assets:[...sources.values()],
  panel:panels?.inspect?.(),draft:draft?{id:draft.noteId,version:draft.expectedVersion,length:draft.value?.length}:null,
  authority:{realWorkspaceOpens:0,realLearningWrites:0,formalGraphWrites:0,realRewardWrites:0,modelCalls:0,syntheticNoteStorage:'memory-only'}};
}
function witnesses(){
 const c=camera(),rows=display==='surface'?[...world.objects].filter(([o])=>o.visible).map(([o,s])=>({id:s.id,object:o,anchor:world.anchors[s.id]})):
  display==='knowledge'?room.picks:display==='universe'?workspace.filter(atlas.universe.targets):workspace.filter(gal().targets);
 return Object.fromEntries(rows.map(x=>[x.id,{origin:projected(c,x.object.getWorldPosition(new T.Vector3())),
  center:projected(c,new T.Box3().setFromObject(x.object).getCenter(new T.Vector3())),anchor:x.id===SITES.matrix.id&&fixed?.inspection.subject==='math.matrix-multiplication.research-center'?projected(c,new T.Vector3(...fixed.target)):x.anchor?projected(c,new T.Vector3(...x.anchor)):null}]));
}
Object.defineProperty(window,'a2',{value:Object.freeze({describe:state,readTrace:()=>clone(trace),readTransfers:()=>clone(transfer),
 flags:()=>({ready,fault,display,layer:nav?.current()?.layer,transition:transition?.label??null}),events:()=>clone(eventLog),startup:()=>startup.snapshot(),benchmarkResult:()=>clone(lastBenchmark),allBenchmarks:()=>clone(benchmarkLog),rawFrameMs:()=>frameDt.slice(),projectTargets:witnesses,fingerprints:async()=>rel.fingerprints(),
 hideHud:(yes=true)=>document.body.classList.toggle('clean',!!yes),saveFrame:async()=>{
  need(ready&&!benchmarkBusy,'No actual GPU receipt or independent benchmark in progress');frame(performance.now(),false);await gpu.finish();return state();
 }})});
function layerExtras(){
 const p=$('relation-controls'),preview=document.createElement('button'),gray=document.createElement('button');
 preview.id='preview-jump';preview.type='button';preview.textContent='查看临时路线';
 gray.id='gray-view';gray.type='button';gray.textContent='灰度辨识';gray.setAttribute('aria-pressed','false');
 preview.addEventListener('click',()=>{
  if(transition||!['surface','universe','galaxy'].includes(display))return;
  const edge=display==='surface'?[SITES.generic.id,SITES.west.id]:display==='universe'?['G-AI','G-SYSTEMS']:[PLANET_ID,'DEMO-P-REASON'];
  lineToggle('free',true);rel.setJump(...edge);saveVisit();log('preview-temporary-route',{from:edge[0],to:edge[1]});
 });
 gray.addEventListener('click',()=>{
  const on=gray.getAttribute('aria-pressed')!=='true';gray.setAttribute('aria-pressed',String(on));
  $('viewport').classList.toggle('a10-color-neutral-view',on);rel.setGrayscale(on);log('grayscale',{enabled:on});
 });
 p.append(preview,gray);
}

// All workbench surfaces operate this app's same scene and backend. None mutates product state.
function quietMode(){return !!study||['reading','note'].includes(nav?.current()?.layer);}
function visibleGuideScope(){
 return {workspace:workspace.mode,selectionId:selected??workspace.active?.planetId??(display==='galaxy'?galaxyId:''),
  selectionLabel:names[selected]??workspace.active?.name??names[galaxyId]??'',level:quietMode()?'reading':nav.current().layer,focused:quietMode()};
}
function reportUI(force=false){
 if(!controls||!ready)return;
 const sig=JSON.stringify([display,nav.current().layer,review.capsVersion,study,selected,transition?.id,guideShown,world.probes.describe().drawnInstances,world.environment().hhmm]);
 if(!force&&sig===uiSig)return;
 uiSig=sig;
 const env=world.environment(),wd=world.describe().workbench,p=world.probes.describe(),busy=!!transition||benchmarkBusy||enterBusy;
 const surface=display==='surface', game=!!workspace.active, flightView=surface&&nav.current().layer==='surface';
 const shown=(name)=>!busy&&name;
 const prep=$('prepare-review');if(prep)prep.hidden=!flightView||workspace.active?.template!=='ai'||wd.mode==='certified-synthetic-fixture';
 const off=$('show-offline');if(off)off.hidden=!flightView||workspace.active?.template!=='ai';
 const modes={
  goto:shown(display==='universe'?['galaxy']:display==='galaxy'?['universe',...(workspace.hasPlanet(galaxyId)?['orbital']:[])]:surface?['universe','galaxy','surface',...(nav.current().layer==='building'?['interior']:[])]:['building']),
  camera:shown(flightView?['orbit','cloud','terrain','street','walk',...(workspace.active?.template==='ai'?['landmark',...(world.objects.get(world.city.root.getObjectByName('math.matrix-multiplication.research-center'))&&wd.mode==='certified-synthetic-fixture'?['door','research']:[])]:[])]:false),
  layers:shown(!quietMode()),focus:shown(surface),sample:shown(display==='universe'&&nav.describe().historyDepth===0?['ai','generic']:false),
  generate:shown(display==='universe'&&nav.describe().historyDepth===0),growth:shown(flightView&&game),civilization:shown(flightView),
  parts:shown(flightView&&workspace.active?.template==='ai'&&fixed?.inspection?.name&&['door','research','landmark'].includes(fixed.inspection.name)),
  time:shown(flightView),weather:shown(flightView?['auto','clear','cloudy','rain','after-rain']:false),preset:shown(flightView),
  lock:shown(flightView),quality:shown(flightView),scale:shown(flightView)
 };
 controls.render({quiet:quietMode(),controls:{capabilities:modes,level:nav.current().layer,camera:fixed?.inspection?.name??'walk',
  layers:{navigation:layers.free,knowledge:layers.formal,route:layers.study},focus:!!study,sample:workspace.active?.template??'ai',
  growth:wd.stage,civilization:wd.civilization,parts:wd.exploded,time:env.phase*24,weather:env.weatherOverride,locked:env.locked,
  quality:review.quality,qualityLevel:quality.read().level,qualityChanges:quality.read().activeEffects,scale:p.logicalCount||100,
  probe:p,backend:gpu.describe().kind,buffer:[canvas.width,canvas.height],generation:wd.generation}});
 guide?.setFocused?.(quietMode());guide?.update?.(visibleGuideScope());
 if(quietMode())controls.close('quiet');$('core-panel').hidden=$('core-panel').hidden||quietMode();
}
function settingsChanged(){review.capsVersion++;reportUI(true);}
const yes=(message,extra={})=>({ok:true,message,...extra}),no=reason=>({ok:false,reason});
function makeCorePanel(){
 const h=document.createElement('strong');h.textContent='认知核心 · 隔离宇宙';
 const p=document.createElement('p');p.textContent='由你确认后才创建天体。未选择的知识会留在提案或建议区。';
 const row=document.createElement('div');row.className='a2-core-actions';
 [['创建星球','new-planet',()=>guide?.open('manual')],['向导对话','open-guide',()=>guide?.open('dialogue')],
  ['维护建议','open-suggestions',()=>guide?.open('suggestions')],['载入独立已有样板','load-sample',()=>loadSample('ai')]]
 .forEach(([name,id,run])=>{const b=document.createElement('button');b.type='button';b.id=id;b.textContent=name;
  b.onclick=()=>{if(!ready||transition||benchmarkBusy)return;if(!guide&&id!=='load-sample'){msg('向导模块尚未接入。');return;}run();if(id!=='load-sample')$('core-panel').hidden=true;};row.append(b);});
 $('core-panel').replaceChildren(h,p,row);$('core-panel').hidden=false;
}
async function rememberCreation(r){
 const result=await workspace.accept(r);if(!result)return;
 if(workspace.active?.planetId===result.planetId)world.setAdmissions(result.authorizedKnowledge);
 pivots[result.galaxyId]??=[0,0,0];names[result.galaxyId]=result.template==='ai'?'人工智能星系':result.name+'星系';
 names[result.planetId]=result.name+'星球';log('isolated-graph-create',{id:result.id,galaxy:result.galaxyId,planet:result.planetId,created:r.created?.map(x=>x.id)??[],unselected:r.unselected?.map(x=>x.id)??[],synthetic:true});
 if(result.template==='generic'&&r.created?.some(x=>x.kind==='planet')){
  // Possess real generated bytes before reporting a finished receipt.
  await world.usePlanet({...result,phase:1});log('generation-live',{planet:result.planetId,...world.describe().workbench.generation});
 }
 anchors(false);settingsChanged();msg('隔离样板已添加「'+result.name+'」；原知识库未访问。');
}
async function loadSample(kind){
 if(display!=='universe'||transition) return false;
 workspace.sample();$('core-panel').hidden=true;anchors(false);
 log('isolated-fixture-loaded',{kind});settingsChanged();
 if(kind==='generic'){
  const d=await makeGenerated('潮汐声学',41,true);
  msg('已载入通用构件样板。点选「'+d.name+'星系」进入。');
 }else msg('已载入独立已有星系；不是个人库。');
 return true;
}
async function makeGenerated(domain,seed,sample=false){
 const short=String(domain??'').trim().slice(0,30);if(!short||/机器学习|人工智能|machine learning/iu.test(short))throw Error('请填写未预设领域，人工智能由专属样板提供。');
 if(!Number.isSafeInteger(seed)||seed<0||seed>0xffffffff)throw Error('种子必须是非负 32 位整数。');
 const tag='review-'+(++generationSerial)+'-'+seed;
 const model={domain:{id:'P-'+tag,parentId:'G-'+tag,starId:'S-'+tag,name:short,seed},created:[{kind:'planet',id:'P-'+tag}],unselected:[],reviewerSample:sample};
 const a=await workspace.accept(model);need(a?.template==='generic','通用现场生成不能使用专属模板领域名');
 await world.usePlanet({...a,phase:sample?5:1},{fixture:sample});pivots[a.galaxyId]??=[0,0,0];names[a.galaxyId]=short+'星系';names[a.planetId]=short+'星球';
 log('generation-live',{planet:a.planetId,domain:short,...world.describe().workbench.generation,approvedVia:'explicit-workbench-sample'});anchors(false);return a;
}
function guideLocate(q){
 const roots=workspace.describe().admitted;
 const a=roots.find(x=>[x.id,x.planetId,x.galaxyId].includes(q.id));
 if(a&&display==='universe'){
  guide?.close?.();chartToGalaxy(a.galaxyId,'user.guide-locate');return;
 }msg('此条是候选或未载入可定位的投影，未改地图。');
}
function activateFixed(value){
 if(!flight||display!=='surface'||nav.current().layer!=='surface')return false;
 const p=fixedPose(T,world,value,workspace.active?.template);if(!p)return false;
 keys.clear();touch.clear();look=[0,0];wheel=0;
 if(world.describe().workbench.exploded)world.setParts(false);
 fixed=p;
 world.update(fixed,at()/1000,0);
 saveVisit();hud();log('fixed-inspection-camera',{...fixed.inspection,position:fixed.position});
 return true;
}
function releaseFixed(keep=true){
 if(!fixed||!flight)return;
 const p=fixed;fixed=null;
 if(keep){
  // Recreate a legal nearby free-flight pose when leaving a collision-inspection camera.
  const d=new T.Vector3(...p.target).sub(new T.Vector3(...p.position)).normalize();
  const [e,h,s]=p.coordinate,{east,up,south}=tangentAt(e,s);
  const dot=v=>d.dot(new T.Vector3(...v));
  const raw=flight.snapshot(),heading=(Math.atan2(dot(east),-dot(south))+2*Math.PI)%(2*Math.PI);
  try{pose=flight.restore({...raw,coordinate:[e,Math.max(4,h),s],heading,pitch:Math.max(-1.549,Math.min(1.549,Math.asin(dot(up)))),velocity:[0,0,0],paused:false},{hold:true});}
  catch{pose=flight.getPose();}
 }
 settingsChanged();
}
async function applyIntent(q){
 if(!ready||transition||benchmarkBusy||enterBusy)return no('实时画面准备中，请稍后。');
 const v=q.value;
 try {
  if(q.type==='goto'){
   if(v==='galaxy'&&display==='universe'){const row=workspace.filter(atlas.universe.targets).find(x=>x.id!=='CORE');if(!row)return no('先创建星球或载入已有样板。');chartToGalaxy(row.id,'user.controls-galaxy');}
   else if(v==='orbital'&&display==='galaxy'){if(!workspace.hasPlanet(galaxyId))return no('这是未接入地表的对照星系。');await enterPlanet('user.controls-orbital');}
   else if(v==='surface'&&display==='surface'&&nav.current().layer!=='surface')goBack('user.controls-ground');
   else if(v==='interior'){enterRoom();}else if(v==='building'||v==='universe'||v==='galaxy'){goBack('user.controls-back');}
   else return no('当前层没有该入口。');
  }else if(q.type==='camera'){if(!activateFixed(v))return no('该机位必须从实际地表进入。');}
  else if(q.type==='layers'){const m={navigation:'free',knowledge:'formal',route:'study'};if(!m[v])return no('未知显示层');lineToggle(m[v],q.enabled);}
  else if(q.type==='focus'){focusMode(v?'exam-review':null);}
  else if(q.type==='sample'){if(!await loadSample(v))return no('从宇宙总览加载独立样板。');}
  else if(q.type==='generate'){const a=await makeGenerated(q.domain,Number(q.seed));settingsChanged();return yes('现场已生成「'+a.name+'」的真实构件。');}
  else if(q.type==='growth'){
   if(!Number.isInteger(v)||v<1||v>5||!workspace.active)return no('需先进入星球。');
   world.switchProjection(workspace.active.template,{phase:v});syncOverlay();log('review-phase',{phase:v,site:workspace.active.template,noFormalWrite:true});
  }else if(q.type==='civilization'){if(!['base','expanded'].includes(v))return no('未知规模');world.setSize(v);}
  else if(q.type==='parts'){const r=world.setParts(!!v,fixed?.inspection?.subject);if(!r.parts)return no('当前没有可见的拆件目标。');log('visible-parts',r);}
  else if(q.type==='quality'){if(!['locked','adaptive'].includes(v))return no('未知画质');review.quality=v;quality.setLevel(0);review.slow=[];}
  else if(q.type==='scale'){if(!world.probes.set(v))return no('探针数须为 100、1000 或 10000。');}
  else if(['time','lock','weather','preset'].includes(q.type)){
   const value={time:{phase:v/24},lock:{locked:!!v},weather:{weather:v},preset:{preset:v}}[q.type];
   const a=world.applyEnvironment({type:q.type,...value});if(!a.ok)return no(a.reason==='locked'?'请先解除环境锁定。':'此环境参数无效。');
  }else return no('不支持该命令。');
  settingsChanged();return yes('已同步到实时样板。');
 }catch(e){log('intent-rejected',{type:q.type,reason:String(e?.message??e)});return no(String(e?.message??e));}
}
function attachReviewTools(){
 quality=createSecondaryQuality({scene:world.scene,secondaryShadowCasters:world.secondary});
 controls=mountControls({root:$('control-panel'),toggle:$('control-toggle'),onIntent:applyIntent,
  onSurface:({open})=>{controlShown=open;document.body.classList.toggle('control-shown',open);if(open){if(guideShown)guide?.close?.();$('core-panel').hidden=true;}settingsChanged();}});
 document.querySelector('#control-panel').setAttribute('aria-label','知穹验收控制台');
 offline=mountOfflineComparison({root:$('offline-panel'),applyView(v){
  world.switchProjection('ai',{data:v,phase:v.growth.plots.find(x=>x.siteId===SITES.ai.id)?.phase+1||1});
  world.update(fixed??pose,at()/1000,0);settingsChanged();log('isolated-offline-reopen',{items:v.recovery.items,creditCount:v.metrics.receiptCount});
 },onClose(){
  if(!offlinePrevious)return;
  world.switchProjection('ai',{fixture:offlinePrevious.wd.mode==='certified-synthetic-fixture',phase:offlinePrevious.wd.stage});
  fixed=offlinePrevious.fixed;offlinePrevious=null;world.update(fixed??pose,at()/1000,0);settingsChanged();
 }});
 const openOffline=document.createElement('button');openOffline.id='show-offline';openOffline.type='button';openOffline.textContent='离线工程对照';openOffline.hidden=true;
 openOffline.onclick=()=>{
  if(display!=='surface'||workspace.active?.template!=='ai'||quietMode()||benchmarkBusy)return;
  if(offline.visible){offline.close();return;}
  offlinePrevious={wd:world.describe().workbench,fixed};activateFixed('walk');offline.open();
 };
 const box=$('benchmark-panel'),status=document.createElement('p');status.id='benchmark-status';status.textContent='独立雨夜性能测试，非自由飞行；在原生 2560×1600 上运行。';
 const tools=document.createElement('div');tools.append(...['locked','adaptive','stop'].map((mode,i)=>{
  const b=document.createElement('button');b.id='bench-'+mode;b.textContent=['锁最高 · 18 秒','自动适配 · 18 秒','停止测试'][i];b.onclick=()=>mode==='stop'?routeProbe?.abort('user stop'):benchmark(mode);return b;
 }));box.replaceChildren(status,tools);
 const show=document.createElement('button');show.id='show-benchmark';show.type='button';show.textContent='性能对照';show.onclick=()=>{if(quietMode())return;box.hidden=!box.hidden;};
 const prep=document.createElement('button');prep.id='prepare-review';prep.type='button';prep.textContent='载入隔离核验演示';prep.hidden=true;
 prep.onclick=()=>{
  if(display!=='surface'||workspace.active?.template!=='ai'||quietMode()||benchmarkBusy)return;
  world.switchProjection('ai',{fixture:true});world.update(fixed??pose,at()/1000,0);syncOverlay();
  log('simulation-evidence-loaded',{sites:[SITES.ai.id,SITES.matrix.id],formalWrites:0});
  settingsChanged();msg('注意力机制和矩阵乘法已加载合成核验证据；未修改个人笔记与图。');
 };
 $('relation-controls').append(show,prep,openOffline);
 routeProbe=createRouteProbe({
  drawAt:drawPressure,readQuality:quality.read,applyQuality:quality.setLevel,readBackend:()=>gpu.describe(),
  readFixture:()=>({scene:world.scene.name,weather:world.describe().environment?.weather,nightFraction:world.describe().environment?.nightFraction,
   native:[canvas.width,canvas.height],logicalProbes:world.probes.describe().logicalCount,submittedProbes:world.probes.describe().drawnInstances,
   core:{planet:'P-ML-01',template:'ai',fixture:'synthetic-a2',sceneSeed:41,inventory:snapshotProtectedRender({roots:{terrain:world.terrain.group,city:world.city.root,neighborhood:world.neighborhood.root},renderer:gpu.renderer})}}),
  readObservation:()=>world.benchObservation(),
  finish:()=>gpu.finish(),onState:e=>{status.textContent=e.stage==='timing'?'正在测量：不采图、不改镜头或场景。':e.stage==='complete'?'已测量，最低完整秒 '+e.stats.minimumFullSecondFps+' FPS。':'性能对照 '+e.stage+(e.error?'：'+e.error:'');}
 });
}
function drawPressure({pose:route,timeSec,dtSec}){
 const p={coordinate:route.position,position:planetPoint(...route.position),target:planetPoint(...route.target),up:tangentAt(route.position[0],route.position[2]).up,altitude:route.position[1],phase:'benchmark-low-flight'};
 world.update(p,timeSec,Math.min(dtSec,.075),{benchmark:true});world.probes.beforeDraw();quality.withFrame(()=>gpu.draw(world.scene,world.camera));
}
function fitDisplay(){
 const aspect=canvas.clientWidth/Math.max(1,canvas.clientHeight);
 function fit(c,base=null){if(!c)return;c.aspect=aspect;
  if(base!==null)c.fov=aspect<1?Math.min(112,2*Math.atan(Math.tan(base*Math.PI/360)*1.37/aspect)*180/Math.PI):base;
  c.updateProjectionMatrix();
 }
 fit(atlas.universe.camera,36);for(const x of Object.values(atlas.galaxies))fit(x.camera,43);
 for(const x of rooms.values())fit(x.c,x.r.cameraPose.fov??45);
 fit(world.camera);if(fixed&&display==='surface')world.update(fixed,at()/1000,0,{preserveCamera:nav.current().layer!=='surface'});
}
async function benchmark(mode){
 if(benchmarkBusy||transition||enterBusy||!ready)return;
 if(display!=='surface'||workspace.active?.template!=='ai'){$('benchmark-status').textContent='请先进入人工智能样板的星球。';return;}
 const old=world.environment(),oldCount=world.probes.describe().logicalCount;
 const oldCamera=cameraState(world.camera),oldWd=world.describe().workbench;
 benchmarkBusy=true;cancelAnimationFrame(raf);keys.clear();touch.clear();$('benchmark-panel').classList.add('a2-benchmark-live');
 try{
  world.switchProjection('ai',{fixture:true});world.setSize('expanded');world.applyEnvironment({type:'lock',locked:false});
  world.applyEnvironment({type:'preset',preset:'night'});world.applyEnvironment({type:'weather',weather:'rain'});world.applyEnvironment({type:'lock',locked:true});world.probes.set(10000);
  lastBenchmark=await routeProbe.run(mode);
  benchmarkLog.push(lastBenchmark);
  const inspections=[];for(let level=0;level<=quality.read().maxLevel;level++){
   quality.setLevel(level);await browserFrame();drawPressure({pose:poseAt(9000),timeSec:9,dtSec:0});await gpu.finish();
   inspections.push({level,quality:quality.read(),actualSize:gpu.describe().actualSize,draw:gpu.describe().draw,observation:world.benchObservation()});
  }
  lastBenchmark.manualTierInspections={timing:false,explanation:'Same actual camera. Manual sample outside timed run.',inspections};quality.setLevel(review.quality==='locked'?0:Math.min(quality.read().level,oldWd.level??0));
 }catch(e){$('benchmark-status').textContent='性能测试停止：'+String(e?.message??e);log('benchmark-failed',{reason:String(e)});}
 finally{
  world.applyEnvironment({type:'lock',locked:false});world.applyEnvironment({type:'time',phase:old.phase});world.applyEnvironment({type:'weather',weather:old.weatherOverride});world.applyEnvironment({type:'pause',paused:old.paused});if(old.locked)world.applyEnvironment({type:'lock',locked:true});
  if(oldCount)world.probes.set(oldCount);else{world.probes.mesh.visible=false;world.probes.mesh.count=0;}
  world.switchProjection('ai',{fixture:oldWd.mode==='certified-synthetic-fixture',phase:oldWd.stage});world.setSize(oldWd.civilization);
  setCamera(world.camera,oldCamera);last=performance.now();benchmarkBusy=false;$('benchmark-panel').classList.remove('a2-benchmark-live');settingsChanged();raf=requestAnimationFrame(run);
 }
}
function prepareWarmup(){
 const temporarilyVisible=list=>{const seen=list.map(x=>[x.object,x.object.visible]);for(const [obj] of seen)obj.visible=true;return ()=>{for(const [obj,value] of seen)obj.visible=value;}};
 const plans=[{id:'current-chart',scene:atlas.universe.scene,camera:atlas.universe.camera,
   prepare:()=>temporarilyVisible(atlas.universe.targets)}];
 for(const [id,g] of Object.entries(atlas.galaxies)){
  plans.push({id:id+'.direct',scene:g.scene,camera:g.camera,prepare:()=>temporarilyVisible(g.targets)});
  const c=atlas.universe.camera.clone();const target=atlas.universe.targets.find(x=>x.id===id).object.position.toArray();
  setCamera(c,similarity(T,cameraState(g.camera),{offset:target,scale:.18}));
  plans.push({id:id+'.real-chart-bridge',scene:atlas.universe.scene,camera:c,prepare(){
   const mount=new T.Group();mount.position.fromArray(target);mount.scale.setScalar(.18);
   atlas.universe.scene.add(mount);mount.add(g.scene);const restore=temporarilyVisible([...atlas.universe.targets,...g.targets]);
   return ()=>{restore();g.scene.removeFromParent();mount.removeFromParent();};
  }});
 }
 const restore=()=>{world.switchProjection('ai',{fixture:true});world.setParts(false);};
 for(const name of ['orbit','cloud','terrain','street','door','landmark']){
  plans.push({id:'A2.surface.'+name,scene:world.scene,camera:world.camera,prepare(){
   world.update(fixedPose(T,world,name),0,0);return restore;
  }});
 }
 // Preload the same room module/materials that enterRoom will use. Reuse the objects on entry.
 for(const id of ['K-ATTN','K-MATMUL']) {
  const r=createKnowledgeSpace(T,{knowledgeId:id,domain:id==='K-MATMUL'?'math':'machine-learning'});
  const s=new T.Scene();s.name='A2.knowledge.'+id;s.background=new T.Color(0x081322);s.add(r.root);
  const c=new T.PerspectiveCamera(r.cameraPose.fov??45,canvas.clientWidth/Math.max(1,canvas.clientHeight),.03,320);
  c.position.fromArray(r.cameraPose.position);c.lookAt(...r.cameraPose.target);c.updateMatrixWorld();
  rooms.set(id,{r,s,c});plans.push({id:'A2.room.'+id,scene:s,camera:c});
 }
 return plans;
}

async function boot(){
 if(params.get('learning-only')==='1'){
  startup.stopObservingFrames?.();$('backend-label').textContent='轻量学习 · 不启用三维';
  $('state-chip').textContent='三维未启动。打开搜索、复习或索引。';return;
 }
 await scaleOps.waitUntilClosed();
 const forced=params.get('backend'),kind=forced??'webgpu';
 try{gpu=await startBackend(canvas,kind);startup.mark('hardware-ready',{kind});}catch(e){
  if(forced||!String(e?.message??e).match(/GPU|adapter|hardware|graphics|context/i))throw e;
  const p=new URLSearchParams(location.search);p.set('backend','webgl2');p.set('compat','1');location.replace(location.pathname+'?'+p.toString());return;
 }
 T=gpu.T;ray=new T.Raycaster();
 [atlas,world]=await Promise.all([createUniverse({THREE:T,loadGLB,width:W,height:H}),createPlanetWorld({THREE:T,renderer:gpu.renderer,loadGLB,parseGLB})]);
 scaleOps.connect({T,world}); startup.mark('decoded-scene-assets',{count:sources.size});
 atlas.planet.asset.visible=false;atlas.preview=world.previewInto(atlas.planet.object,atlas.planet.radius);
 for(const [id,t] of Object.entries(atlas.galaxies??{}))pivots[id]??=t.center??[0,0,0];
 workspace=createWorkspace(T,atlas,world);backdrop=createOrbitBackdrop(T,{parent:atlas.universe.scene});backdrop.update({strength:.86});
 guideModel=mountGuideModel(T,{atlas,loadGLB,createGuideView});await guideModel.pending;
 rel=createRelations({THREE:T});anchors();notes=createSyntheticNoteSession();
 nav=createNavigation({workspaceId:'g0-scale.isolated-review',initial:{layer:'universe',entityId:null,...here()}});
 panels=mountPanels({root:$('data-panel'),dispatch:panelIntent});layerExtras();attachReviewTools();
 guide=mountGuide({root:$('guide-panel'),trigger:$('guide-toggle'),getScope:visibleGuideScope,
  onChange:(g)=>{const was=guideShown;guideShown=!!g.activeView;guideModel.show(g.guide?.appearance);document.body.classList.toggle('guide-shown',guideShown);
   if(guideShown&&!was){controls.close('guide');$('core-panel').hidden=true;}if(guideShown!==was)settingsChanged();},
  onCreate:r=>rememberCreation(r).catch(e=>{msg('场景同步失败：'+String(e?.message??e));log('creation-projection-failed',{reason:String(e)});throw e;}),onLocate:guideLocate});
 bind();fitDisplay();window.addEventListener('resize',()=>{if(!benchmarkBusy&&atlas)fitDisplay();});syncOverlay();panel();makeCorePanel();hud();
 $('backend-label').textContent=kind==='webgpu'?'原生 WebGPU · 离线':'硬件 WebGL2 · 兼容';
 $('state-chip').textContent='正在准备实时场景 · 暂不可操作';
 await scaleOps.waitUntilClosed();gpu.draw(atlas.universe.scene,atlas.universe.camera);startup.mark('first-app-submit');await gpu.finish();startup.mark('first-app-drained');
 await warmScenes({gpu,plans:prepareWarmup(),trace:startup,nextFrame:async()=>{await scaleOps.waitUntilClosed();await browserFrame();await scaleOps.waitUntilClosed();},onProgress:p=>{
  $('state-chip').textContent='准备实时场景 '+(p.index+1)+' / '+p.count+' · '+(p.id.includes('surface')?'星球与城市':p.id.includes('room')?'独立知识空间':'宇宙导航');
 }});
 world.switchProjection('ai',{fixture:true});workspace.sync();gpu.renderer.toneMappingExposure=1.2;
 await scaleOps.waitUntilClosed();gpu.draw(atlas.universe.scene,atlas.universe.camera);await gpu.finish();await browserFrame();
 startup.mark('interactive',{assets:sources.size,backend:kind});startup.stopObservingFrames?.();
 ready=true;scaleOps.renderReady();$('guide-toggle').disabled=false;$('control-toggle').disabled=false;hud();settingsChanged();raf=requestAnimationFrame(run);
}
boot().catch(error=>{
 fail(error);$('backend-label').textContent='三维不可用 · 轻量学习可用';
});
