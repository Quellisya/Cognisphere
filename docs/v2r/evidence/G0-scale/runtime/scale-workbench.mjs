import {createBuildingKit,describeBuilding,sampleAssembly} from '../generator/building.mjs';
import {createScaleStreamer,createScaleThreeAdapter} from '../streaming/streaming.mjs';
import {createLearningFixture} from '../learning/fixture.mjs';
import {mountLearning} from '../learning/learning.mjs';
import {createTelemetry,attachBrowserObservers} from '../performance/telemetry.mjs';
import {placeAt,planetLocal,planetPoint} from '../../A8/runtime/world.mjs';
import {TIERS,PLANETS,chooseRepresentative,plotFoundation,terrainRoad,nearestVisibleOpaque,FIXTURE_LAYOUT} from './scale-data.mjs';

const $=id=>document.getElementById(id);
const numeric=n=>Number.isFinite(n)?n:null;
const sum=(s,k)=>Object.values(s?.visibleByLOD??{}).reduce((n,t)=>n+(t[k]??0),0);
const stageLabels=['待建地块','首阶段框架','结构落成','配套扩展','成熟建筑'];
const now=()=>performance.now();

export function mountScaleWorkbench({onOpen,onClose,onNavigate,onInspect,onPressure,getPlanet,getBlocked,getRender,getCamera=()=>null}){
 const baseline=createLearningFixture({count:90000});
 // Capacity examples are clearly differentiated from the named mapped home records.
 const fallback={...baseline,records:{*[Symbol.iterator](){
  let i=0;for(const r of baseline.records){yield i++<12?{...r,name:'索引容量示例 '+i,aliases:['容量样例 '+i]}:r;}
 }}};
 let opened=false,assets=null,workerFault=null,scale=100,setSerial=0,byId=new Map(),ord=new Map(),activeRows=[],activeDistricts=[],
  activePlanet=null,runtime=null,lastStream=null,lastStatusAt=-Infinity,focusedId=null,hoveredId=null,pendingLocate=null,
  statsCapture=false,phaseToken=null,phase=null,counterAt=-Infinity,locationInteraction=null,scopeChange=null,readyToLocate=false,selectionSig='',lastRecipeEditorId=null;
 const capture=createTelemetry(), waiters=new Set(), renderPathLease=()=>runtime?.adapter.root.visible===true;
 const boundedLog=[],learningTelemetry=new Map();
 let replay=null,recipeDraft=null,recipeBusy=false,recipeSerial=0,workerPending=new Map();
 const interactionKinds={search:'search',read:'open-knowledge','review-first':'start-review','review-step':'next-review'};
 const event=(type,value={})=>{boundedLog.push({type,atMs:now(),...value});if(boundedLog.length>350)boundedLog.shift();};
 const status=$('scale-status'),count=$('scale-count'),detail=$('scale-selection'),panel=$('scale-panel'),viewport=$('viewport'),
  scaleAction=$('scale-locate'),read=$('scale-open-focused'),name=$('scale-focused-name'),meta=$('scale-focused-meta');
 const overlay=mountLearning({host:$('scale-learning-host'),...fallback,getActivePlanet:()=>getPlanet?.()??null,
  onOpen:()=>{
   cancelPresentation('进入学习');
   opened=true;document.body.dataset.g0Learning='open';$('scale-scene').inert=true;
   const snap=onOpen?.();event('learning-open',{renderPaused:true});return snap;
  },
  onClose:(snap,why)=>{
   opened=false;delete document.body.dataset.g0Learning;$('scale-scene').inert=false;
   event('learning-close',{reason:why?.reason,hasCamera:!!snap?.camera});onClose?.(snap,why);
   for(const cb of waiters)cb();waiters.clear();
  },
  onLocate:(r,e)=>locate(r.knowledgeId,e,'search'),
  onInteraction:(kind,change,source,detail)=>{
   const use=interactionKinds[kind], id=detail?.id;
   if(!statsCapture||!use||id==null)return;
   if(change==='start'){
    const handle=capture.beginInteraction(use,source);if(!handle)return;
    learningTelemetry.set(id,handle);capture.markInteraction(handle,'input');
   }else{
    const handle=learningTelemetry.get(id);if(!handle)return;
    learningTelemetry.delete(id);
    if(change!=='committed'){capture.cancelInteraction(handle);return;}
    capture.markInteraction(handle,'dom-ready');capture.markInteraction(handle,'complete');
   }
  }
 });
 function clearRoads(){
  if(!runtime)return;
  for(const m of runtime.roads.values()){m.removeFromParent();m.geometry.dispose();}
  runtime.roads.clear();
 }
 function showRoads(x,z,height){
  if(!runtime)return;
  const ext=height>120?460:210,c=runtime.roadAt, mode=height>=600?'off':height>120?'higher':'near';
  if(!c||c.mode!==mode||Math.hypot(c.x-x,c.z-z)>=38){
   // Bounded grid lookup; never rescan all districts when the camera stands still.
   const scoped=runtime.planetDistricts.get(activePlanet);
   const sx=162,sz=114,origin=FIXTURE_LAYOUT,qx=Math.floor((x-origin.originX)/sx),qz=Math.floor((z-origin.originZ)/sz);
   const nx=Math.ceil(ext/sx)+1,nz=Math.ceil(ext/sz)+1,around=[];
   if(scoped&&mode!=='off')for(let u=qx-nx;u<=qx+nx;u++)for(let v=qz-nz;v<=qz+nz;v++){
    const d=scoped.get(u+','+v);if(!d)continue;
    const dist=Math.hypot(x-(d.bounds.minX+d.bounds.maxX)/2,z-(d.bounds.minZ+d.bounds.maxZ)/2);
    if(dist<=ext)around.push([d,dist]);
   }
   around.sort((a,b)=>a[1]-b[1]);
   const visible=around.slice(0,12).map(([d])=>d),chosen=new Set(visible.map(d=>d.districtId));
   runtime.roadAt={x,z,mode,work:visible.filter(d=>!runtime.roads.has(d.districtId))};
   for(const [id,m] of runtime.roads)if(!chosen.has(id)){m.removeFromParent();m.geometry.dispose();runtime.roads.delete(id);}
  }
  const d=runtime.roadAt?.work.shift();
  if(d){
   const positions=terrainRoad(runtime.sample,planetPoint,d);
   const geo=new runtime.T.BufferGeometry();geo.setAttribute('position',new runtime.T.Float32BufferAttribute(positions,3));geo.computeVertexNormals();
   const mesh=new runtime.T.Mesh(geo,runtime.roadMaterial);mesh.name='街道 '+d.districtName;mesh.receiveShadow=true;
   runtime.roadRoot.add(mesh);runtime.roads.set(d.districtId,mesh);
  }
 }
 function withFoundation(core,r){
  const base=runtime.foundation(r);
  return {...core,parts:[{role:'retaining-plinth',shape:'box',material:'stone',position:[0,-base.depth/2,0],scale:[9.8,base.depth,7.6],rotation:[0,0,0]},...core.parts]};
 }
 function makeFoundationDesc(r,lod){return withFoundation(describeBuilding(r,{lod}),r);}
 function connect({T,world}){
  const sourceKit=createBuildingKit(T),cache=new WeakMap(),sample=world.sampleTerrain;
  const roadRoot=new T.Group();roadRoot.name='区块内街巷';world.scene.add(roadRoot);roadRoot.visible=false;
  const roadMaterial=new T.MeshStandardMaterial({color:0x53584e,roughness:.93,metalness:.12,side:T.DoubleSide});
  runtime={T,sample,roadRoot,roadMaterial,roads:new Map(),planetDistricts:new Map(),roadAt:null,
   foundation(r){
    let f=cache.get(r);
    if(!f){f=plotFoundation(sample,r.plot.x,r.plot.z);cache.set(r,f);}
    return f;
   }};
  const kit={...sourceKit,build(r,opts){
   const group=sourceKit.build(r,opts),part=makeFoundationDesc(r,opts?.lod??'near').parts[0],m=new T.Mesh(sourceKit.geometry[part.shape],sourceKit.material[part.material]);
   m.name=part.role;m.position.fromArray(part.position);m.scale.fromArray(part.scale);group.add(m);return group;
  }};
  const adapter=createScaleThreeAdapter({THREE:T,parent:world.scene,kit,ownsKit:true,
   describeBuilding:(r,opts)=>makeFoundationDesc(r,opts?.lod??'near'),
   sampleAssembly:(r,opts)=>withFoundation(sampleAssembly(r,opts),r),
   placeRecord:(g,r)=>placeAt(T,g,r.plot.x,runtime.foundation(r).elevation,r.plot.z)});
  adapter.root.visible=false;
  runtime.adapter=adapter;runtime.stream=createScaleStreamer({records:activeRows,planetId:activePlanet,adapter});
  runtime.ray=new T.Raycaster();
  updateDistrictIndex();
  return true;
 }
 function updateDistrictIndex(){
  if(!runtime)return;
  runtime.roadAt=null;runtime.planetDistricts=new Map();
  for(const d of activeDistricts){
   const grid=runtime.planetDistricts.get(d.planetId)??new Map();
   grid.set(d.cell.u+','+d.cell.v,d);runtime.planetDistricts.set(d.planetId,grid);
  }
 }
 function applyTier(value){
  if(!TIERS.includes(value)||!assets)return Promise.resolve(false);
  let token=++setSerial;
  scale=value;count.value=String(scale);
  activeRows=assets.records.slice(0,scale);
  const topics=new Map();
  for(const r of activeRows)topics.set(r.districtId,(topics.get(r.districtId)??0)+1);
  activeDistricts=assets.districts.filter(d=>topics.has(d.districtId)).map(d=>({...d,buildingCount:topics.get(d.districtId)}));
  event('tier-selected',{recipes:scale,districts:activeDistricts.length});
  if(!runtime){updateStatus(true);return Promise.resolve(true);}
  clearRoads();updateDistrictIndex();
  const s=runtime.stream,rt=runtime;
  status.textContent='正在建立 '+value.toLocaleString('zh-CN')+' 份配方的分区索引，搜索和阅读仍可使用。';
  const p=typeof s.setRecordsAsync==='function'?s.setRecordsAsync(activeRows):Promise.resolve(s.setRecords(activeRows));
  scopeChange=Promise.resolve(p).then(result=>{
   if(token!==setSerial||rt!==runtime)return false;
   event('tier-indexed',{recipes:scale});return result!==false&&result?.ok!==false;
  }).catch(e=>{if(token===setSerial){status.textContent='规模索引失败：'+String(e?.message??e);event('tier-index-failed');}return false;})
   .finally(()=>{if(token===setSerial){scopeChange=null;updateStatus(true);}});
  return scopeChange;
 }
 function setPlanet(id){
  if(id===activePlanet)return;
  cancelPresentation('切换星球');
  activePlanet=id;lastStream=null;clearRoads();
  if(runtime){runtime.stream.setPlanet(id);runtime.roadAt=null;runtime.adapter.root.visible=false;runtime.roadRoot.visible=false;}
  if(focusedId&&byId.get(focusedId)?.planetId!==id)focusedId=null;
  hoveredId=null;updateSelection();
 }
 function tick({raf,visible,position,recordTelemetry=true}){
  if(!runtime)return;
  const enabled=visible&&!!activePlanet&&!!assets&&!opened;
  runtime.adapter.root.visible=enabled;runtime.roadRoot.visible=enabled;
  if(!enabled||!position)return;
  const [x,h,z]=planetLocal(position),height=Math.max(0,h-runtime.sample(x,z).height);
  lastStream=runtime.stream.tick({x,z,altitude:height});
  showRoads(x,z,height);animateReplay();updateStatus();updateSelection();
  if(recordTelemetry&&statsCapture&&raf-counterAt>240){
   counterAt=raf;observeCounters('surface');
  }
 }
 function updateStatus(force=false){
  if(!force&&now()-lastStatusAt<340)return;
  lastStatusAt=now();
  if(workerFault){status.textContent='隔离配方不可用：'+workerFault;return;}
  if(!assets){status.textContent='正在后台构建隔离配方。可先搜索或复习。';return;}
  if(scopeChange)return;
  const s=lastStream;
  status.textContent=scale.toLocaleString('zh-CN')+' 份配方 · '+activeDistricts.length+' 个街区（跨样板空间） · '+(s?
   '当前区已装配 '+sum(s,'assembledRecipes')+' 份 / 本区索引 '+s.planetRecords+' 份 · 远景代表 '+(s.visibleByLOD?.far?.representedRecords??0)+' 份':'未进入含配方地表');
 }
 function updateSelection(){
  const r=byId.get(focusedId??hoveredId);
  const shown=!!r&&renderPathLease(),enabled=!!r&&!!overlay.get(r.knowledgeId),sig=(r?.knowledgeId??'')+'|'+shown+'|'+enabled+'|'+(r?.version??'');
  const editingRecord=byId.get(focusedId);
  if(editingRecord&&editingRecord.knowledgeId!==lastRecipeEditorId){lastRecipeEditorId=editingRecord.knowledgeId;$('scale-style').value=editingRecord.recipe.style;$('scale-art-revision').value=String(editingRecord.recipe.artRevision??1);}
  for(const id of ['scale-near','scale-side','scale-overview'])if($(id).disabled===!!r)$(id).disabled=!r;
  if(!getBlocked?.()){$('scale-pressure-start').disabled=!r||scale!==10000;$('scale-hybrid').disabled=!runtime||!readyToLocate||scale!==10000||!!scopeChange;}
  $('scale-recipe-preview').disabled=!focusedId||recipeBusy; $('scale-recipe-confirm').disabled=!recipeDraft||recipeBusy;
  $('scale-recipe-cancel').disabled=!recipeDraft||recipeBusy; $('scale-replay').disabled=!focusedId||!r||r.stage===0||!!replay||!runtime?.adapter.setReplay;
  $('scale-skip').disabled=!replay;
  if(sig===selectionSig)return;selectionSig=sig;detail.hidden=!shown;
  if(!r)return;
  name.textContent=r.name;meta.textContent=[r.planetName,r.districtName,stageLabels[r.stage],'艺术 V'+(r.recipe.artRevision??1),r.knowledgeId].filter(Boolean).join(' · ');
  read.disabled=!enabled;
 }
 function hitAt(ndc,camera,{hover=false,occluders=[],event:source=null}={}){
  if(!renderPathLease()||!camera||opened||getBlocked?.())return null;
  const ray=runtime.ray;
  ray.setFromCamera(ndc,camera);
  // Three's intersectObjects traverses hidden children; cull the explicitly invisible tile groups up front.
  const tiles=runtime.adapter.root.children.filter(o=>o.visible);
  let obstruction=null;
  for(const hit of ray.intersectObjects(tiles,true)){
   const r=runtime.adapter.resolveHit(hit);if(!r)continue;
   if(obstruction===null)obstruction=nearestVisibleOpaque(ray,[...occluders,runtime.roadRoot]);
   if(hit.distance>obstruction+1e-4)break;
   if(r.aggregate){
    if(!hover){event('aggregate-picked',{tile:r.key,represented:r.count});status.textContent='远景聚合：约 '+r.count+' 份配方；靠近可选择独立建筑。';}
    return r;
   }
   if(hover){hoveredId=r.knowledgeId;updateSelection();return r;}
   focus(r.knowledgeId);
   event('actual-structure-picked',{id:r.knowledgeId,buildingId:r.buildingId,stage:r.stage,mesh:r.role??hit.object.name,instanceBatch:hit.object.name,tri:hit.faceIndex??null,meters:hit.distance,trusted:source?.isTrusted===true});
   return {...r,distance:hit.distance};
  }
  if(hover){hoveredId=null;updateSelection();}
  return null;
 }
 function focus(id){
  if(id!==focusedId){cancelPresentation('改变选择');}
  focusedId=byId.has(id)?id:null; if(runtime)runtime.stream.setTarget(focusedId);updateSelection();
 }
 async function locate(id,ev,source='workbench'){
  if(!readyToLocate||!assets||!runtime||pendingLocate||getBlocked?.())return false;
  const r=byId.get(id);if(!r)return false;
  const p=runtime.foundation(r),spec=PLANETS.find(x=>x.id===r.planetId),parts=describeBuilding(r,{lod:'near'}).parts;
  const anchor=parts.find(x=>x.role==='door-jamb'&&x.position[0]>0)??parts.find(x=>['frame','survey','earth'].includes(x.role))??parts[0];
  const i=capture.beginInteraction('locate-building',ev);
  if(i)capture.markInteraction(i,'input');
  const op={id,planet:r.planetId};
  pendingLocate=op;scaleAction.disabled=true;
  try{
   const needed=(ord.get(id)??Infinity)+1;
   if(needed>scale){
    const t=TIERS.find(val=>val>=needed);
    if(!t||!await applyTier(t))return false;
   }else if(scopeChange&&!await scopeChange)return false;
   if(!await onNavigate(r,{spec,elevation:p.elevation,inspectionAnchor:anchor.position.slice(),inspectionRole:anchor.role,source}))return false;
   setPlanet(r.planetId);focus(id);
   if(i){capture.markInteraction(i,'dom-ready');locationInteraction=i;}
   event('exact-plot-located',{id,buildingId:r.buildingId,planetId:r.planetId,districtId:r.districtId,plot:r.plot,source});
   panel.open=false;updateStatus(true);return true;
  }catch(e){event('locate-failed',{id,error:String(e?.message??e)});return false;}
  finally{
   if(i&&locationInteraction!==i)capture.cancelInteraction(i);
   if(op===pendingLocate)pendingLocate=null;scaleAction.disabled=!assets||!runtime;
  }
 }
 function submitted(raf,start,end,which){
  if(!statsCapture)return;
  capture.frame({rafMs:raf,submitStartMs:start,submitEndMs:end,phase:which});
  if(locationInteraction&&focusedId&&renderPathLease()&&runtime.adapter.root.children.some(tile=>tile.visible&&(tile.userData?.scaleKnowledgeId===focusedId||tile.children.some(c=>c.userData?.scaleKnowledgeId===focusedId||c.userData?.scaleRows?.some(row=>row.knowledgeId===focusedId))))){
   const i=locationInteraction;locationInteraction=null;capture.markInteraction(i,'destination-submit',end);capture.markInteraction(i,'complete',end);
  }
 }
 function renderReady(){readyToLocate=true;scaleAction.disabled=!assets||!runtime;updateStatus(true);}
 function waitUntilClosed(){return !opened?Promise.resolve():new Promise(resolve=>waiters.add(resolve));}
 function observeCounters(which){
  const s=lastStream,r=getRender?.(),lc=overlay.describe().index;
  const d=r?.draw;
  capture.observeCounts({logicalKnowledge:lc.count??lc.records??lc.recordCount,recipeCount:scale,assembledBuildings:sum(s,'structures'),
   aggregatedBuildings:s?.visibleByLOD?.far?.representedRecords??0,
   aggregateProxies:s?.visibleByLOD?.far?.assembledRecipes??0,queuedBuilds:s?.queued??0,
   drawCalls:d?.renderCalls,triangles:d?.triangles,
   textures:d?.textureCount,geometries:d?.geometryCount,indexRecords:lc.count??lc.records??lc.recordCount},which);
 }
 function startCapture(windowPhase='interactive'){
  if(statsCapture)return false;
  const d=getRender?.()??{},dashboard=d.actualSize;
  capture.start({fixture:'G0-programmatic-'+scale,mode:'isolated-browser',backend:d.kind,quality:'candidate',nativeSize:dashboard});
  attachBrowserObservers(capture);
  statsCapture=true;counterAt=-Infinity;phase=windowPhase;phaseToken=capture.beginWindow(windowPhase);observeCounters(windowPhase);
  return phaseToken;
 }
 function setCapturePhase(which){
  if(!statsCapture)return false;
  if(phaseToken)capture.endWindow(phaseToken);
  phase=which;phaseToken=capture.beginWindow(which);observeCounters(which);return phaseToken;
 }
 function stopCapture(){
  if(!statsCapture)return capture.snapshot();
  observeCounters(phase);if(phaseToken)capture.endWindow(phaseToken);
  statsCapture=false;phaseToken=null;learningTelemetry.clear();return capture.stop();
 }
 function describe(){
  return {synthetic:true,fixtureReady:!!assets,fixtureFault:workerFault,authoritativeWrites:0,selectedTier:scale,availableRecipes:assets?.count??0,
   fixtureElapsedMs:assets?.elapsedMs??null,selectedDistricts:activeDistricts.length,projectionPlanet:activePlanet,learning:overlay.describe(),renderPaused:opened,
   stream:lastStream??runtime?.stream.stats()??null,scopeReady:!scopeChange,roads:runtime?.roads.size??0,focusedId,visible:renderPathLease(),
   presentation:{replay:replay?{knowledgeId:replay.id,progress:replay.progress}:null,
    recipeDraft:recipeDraft?{knowledgeId:recipeDraft.knowledgeId,from:recipeDraft.from,to:recipeDraft.to,visual:recipeDraft.visual}:null},
   countersScope:'visibleByLOD is scene-eligible, not pixels or unclipped GPU draw. GPU whole-scene draw counters are independently reported.',
   focused:(()=>{
    const r=byId.get(focusedId);if(!r)return null;
    return {knowledgeId:r.knowledgeId,buildingId:r.buildingId,planetId:r.planetId,districtId:r.districtId,
     stage:r.stage,plot:{...r.plot},name:r.name,topicName:r.topicName,recipe:{...r.recipe}};
   })(),
   position:getCamera?.()??null,render:getRender?.()??null,events:boundedLog.slice()};
 }
 function focusOptions(r,mode){
  const p=runtime.foundation(r),parts=describeBuilding(r,{lod:'near'}).parts;
  const a=parts.find(x=>x.role==='door-jamb'&&x.position[0]>0)??parts.find(x=>['frame','survey','earth'].includes(x.role))??parts[0];
  return {elevation:p.elevation,inspectionAnchor:a.position.slice(),inspectionRole:a.role,mode,...(mode==="hybrid"?{district:activeDistricts.find(d=>d.districtId===r.districtId)}:{})};
 }
 for(const [id,mode] of [['scale-near','near'],['scale-side','side'],['scale-overview','overview']])$(id).addEventListener('click',()=>{
  if(getBlocked?.()||!focusedId||!runtime)return;
  const r=byId.get(focusedId);if(r)onInspect?.(r,focusOptions(r,mode));
 });
 $('scale-pressure-start').addEventListener('click',()=>{
  if(getBlocked?.()||!focusedId||scale!==10000)return;
  const r=byId.get(focusedId);if(r){event('programmatic-pressure-start',{id:focusedId,mode:$('scale-pressure-mode').value});void onPressure?.(r,$('scale-pressure-mode').value);}
 });
 $('scale-hybrid').addEventListener('click',async e=>{
  if(getBlocked?.()||scale!==10000||!runtime)return;
  let best=null,dist=Infinity;
  for(const r of activeRows){
   if(r.planetId!=='P-ML-01'||r.stage<2)continue;
   const d=Math.hypot(r.plot.x,r.plot.z);if(d<dist){dist=d;best=r;}
  }
  if(best&&await locate(best.knowledgeId,e,'hybrid')){
   onInspect?.(best,focusOptions(best,'hybrid'));event('hybrid-inspection',{id:best.knowledgeId,source:'same-planet-mixed-legacy-procedural'});
  }
 });
 function pressureStats(){return {recipes:scale,stream:lastStream??runtime?.stream.stats()??null,roads:runtime?.roads.size??0};}

 function askFixture(kind,payload={}){
  if(!fixtureWorker)return Promise.reject(Error('隔离配方工作线程不可用'));
  const seq=++recipeSerial;
  return new Promise((resolve,reject)=>{
   workerPending.set(seq,{resolve,reject});
   fixtureWorker.postMessage({kind,seq,...payload});
   setTimeout(()=>{const p=workerPending.get(seq);if(p){workerPending.delete(seq);p.reject(Error('隔离配方回执超时'));}},9000);
  });
 }
 let presentationEpoch=0;
 const recipeStatus=$('scale-recipe-status'),growthStatus=$('scale-growth-status');
 function stopReplay(reason){
  if(!replay)return false;
  const old=replay;replay=null;runtime?.adapter.setReplay?.(old.id,null);
  growthStatus.textContent=reason==='finished'?'已复看本阶段真实分件。':reason==='skip'?'已跳过，恢复既有完成外观。':'已结束演出，原有效状态不变。';
  event('growth-replay-end',{id:old.id,stage:old.stage,reason,progress:old.progress,realLearningWrites:0});
  return true;
 }
 function cancelPresentation(reason){
  presentationEpoch++;stopReplay(reason);
  if(recipeDraft){
   const old=recipeDraft;recipeDraft=null;
   runtime?.adapter.setRecipePreview?.(old.knowledgeId,null);
   askFixture('recipe-cancel',{token:old.token}).catch(()=>{});
   recipeStatus.textContent='已取消变体预览，未保存。';
   event('recipe-preview-cancelled',{id:old.knowledgeId,reason,authoritativeWrites:0});
  }
 }
 function animateReplay(){
  if(!replay||!runtime)return;
  const p=Math.max(0,Math.min(1,(now()-replay.at)/5000));replay.progress=p;
  const g=runtime.adapter.setReplay?.(replay.id,p);
  if(!g){stopReplay('target-not-near');return;}
  growthStatus.textContent='施工重放 '+Math.floor(p*100)+'% · 不改变成长记录。';
  if(p===1)stopReplay('finished');
 }
 $('scale-replay').addEventListener('click',()=>{
  if(getBlocked?.()||!focusedId||!runtime?.adapter.setReplay)return;
  const r=byId.get(focusedId);if(!r||r.stage===0)return;
  cancelPresentation('施工演出');
  const g=runtime.adapter.setReplay(r.knowledgeId,0);
  if(!g){growthStatus.textContent='请先进入并等待这栋建筑近景装配。';return;}
  replay={id:r.knowledgeId,stage:r.stage,at:now(),progress:0};
  event('growth-replay-start',{id:r.knowledgeId,stage:r.stage,realLearningWrites:0});updateSelection();
 });
 $('scale-skip').addEventListener('click',()=>{stopReplay('skip');updateSelection();});
 $('scale-recipe-preview').addEventListener('click',async()=>{
  if(getBlocked?.()||!focusedId||recipeBusy||!runtime)return;
  const r=byId.get(focusedId);if(!r)return;
  cancelPresentation('新预览');const epoch=presentationEpoch,style=$('scale-style').value,artRevision=Number($('scale-art-revision').value);
  recipeBusy=true;recipeStatus.textContent='正在生成同一地块的新旧变体对照…';updateSelection();
  try{
   const draft=await askFixture('recipe-preview',{knowledgeId:r.knowledgeId,style,artRevision});
   if(epoch!==presentationEpoch||focusedId!==r.knowledgeId){void askFixture('recipe-cancel',{token:draft.token}).catch(()=>{});return;}
   const visual=!!runtime.adapter.setRecipePreview?.(r.knowledgeId,draft.to);
   recipeDraft={...draft,visual};
   recipeStatus.textContent=(visual?'三维预览：':'配方预览（近景暂未装配）：')+draft.from.style+'（艺术 V'+(draft.from.artRevision??1)+'） → '+draft.to.style+'（艺术 V'+(draft.to.artRevision??1)+'）；地块与成长不变，尚未保存。';
   event('recipe-previewed',{id:r.knowledgeId,from:draft.from,to:draft.to,visual,authoritativeWrites:0});
  }catch(e){recipeStatus.textContent='配方预览不可用：'+String(e?.message??e);}
  finally{recipeBusy=false;updateSelection();}
 });
 $('scale-recipe-cancel').addEventListener('click',()=>{if(!recipeBusy)cancelPresentation('用户取消');updateSelection();});
 $('scale-recipe-confirm').addEventListener('click',async()=>{
  if(getBlocked?.()||recipeBusy||!recipeDraft||!focusedId||recipeDraft.knowledgeId!==focusedId)return;
  const draft=recipeDraft, before=byId.get(draft.knowledgeId);
  recipeBusy=true;updateSelection();
  try{
   const {row,contractReceipt}=await askFixture('recipe-commit',{token:draft.token,approved:true});
   if(row.buildingId!==before.buildingId||row.planetId!==before.planetId||row.districtId!==before.districtId||
      row.stage!==before.stage||JSON.stringify(row.plot)!==JSON.stringify(before.plot))throw Error('配方确认身份不一致');
   runtime.adapter.setRecipePreview?.(before.knowledgeId,null);recipeDraft=null;
   const next={...row,planetName:before.planetName};
   assets.records[ord.get(next.knowledgeId)]=next;byId.set(next.knowledgeId,next);
   await applyTier(scale);
   recipeStatus.textContent='已在本次隔离会话确认 '+row.recipe.style+'（艺术 V'+(row.recipe.artRevision??1)+'）；学习证据与奖励不变，关闭后恢复合成初值。';
   event('recipe-confirmed',{id:next.knowledgeId,buildingId:next.buildingId,plot:next.plot,stage:next.stage,
    recipe:next.recipe,contractReceipt,authoritativeWrites:0});
  }catch(e){recipeStatus.textContent='配方未确认：'+String(e?.message??e);}
  finally{recipeBusy=false;updateSelection();}
 });

 let fixtureWorker=null;
 try{fixtureWorker=new Worker(new URL('./scale-fixture.worker.mjs',import.meta.url),{type:'module'});}
 catch(e){workerFault='本地工作线程不可用';updateStatus(true);}
 fixtureWorker?.addEventListener('message',async ev=>{
  const pending=workerPending.get(ev.data.seq);
  if(pending){workerPending.delete(ev.data.seq);ev.data.error?pending.reject(Error(ev.data.error)):pending.resolve(ev.data.receipt);return;}
  if(ev.data.error){workerFault=String(ev.data.error);updateStatus(true);return;}
  assets=ev.data.fixture;byId=new Map(assets.records.map(r=>[r.knowledgeId,r]));
  ord=new Map(assets.records.map((r,index)=>[r.knowledgeId,index]));
  const projection=createLearningFixture({mappedRecords:assets.records,count:assets.count});
  await applyTier(scale);scaleAction.disabled=!readyToLocate||!runtime;
  const indexed=await overlay.addRecords(projection.records);
  if(indexed.done){overlay.setTasks(projection.tasks);event('index-fixture-complete',{logical:100000,mappable:10000,indexOnly:90000});}
  updateStatus(true);
 });
 fixtureWorker?.addEventListener('error',()=>{workerFault='本地生成工作线程被阻止';updateStatus(true);fixtureWorker.terminate();for(const v of workerPending.values())v.reject(Error(workerFault));workerPending.clear();});
 fixtureWorker?.postMessage('build');
 count.addEventListener('change',async ()=>{cancelPresentation('规模改变');await applyTier(Number(count.value));});
 scaleAction.addEventListener('click',e=>{
  const r=chooseRepresentative(activeRows,$('scale-planet').value);
  if(r)void locate(r.knowledgeId,e);else status.textContent='这个星球在当前规模没有可定位的隔离知识。';
 });
 for(const b of document.querySelectorAll('[data-scale-learning]'))b.addEventListener('click',e=>{
  if(getBlocked?.())return;
  const mode=b.dataset.scaleLearning;
  overlay.open(mode);event(mode==='today'?'open-review-list':'open-learning-tab',{mode,trusted:e.isTrusted});
 });
 read.addEventListener('click',e=>{if(focusedId??hoveredId)overlay.openKnowledge(focusedId??hoveredId,e);});
 $('scale-clear-focused').addEventListener('click',()=>{focus(null);hoveredId=null;updateSelection();});
 window.addEventListener('pagehide',()=>{
  fixtureWorker?.terminate();
  if(statsCapture)stopCapture();
  if(!runtime)return;
  clearRoads();runtime.roadMaterial.dispose();runtime.roadRoot.removeFromParent();runtime.stream.dispose();
 },{once:true});
 return Object.freeze({connect,setPlanet,tick,hitAt,focus,submitted,renderReady,waitUntilClosed,describe,
  startCapture,setCapturePhase,stopCapture,pressureStats,cancelPresentation,focusRecord:()=>byId.get(focusedId)??null,focusDistrict:()=>activeDistricts.find(d=>d.districtId===byId.get(focusedId)?.districtId)??null,readCapture:()=>capture.snapshot(),
  beginInteraction:(kind,e)=>capture.beginInteraction(kind,e),
  markInteraction:(id,k,t)=>id&&capture.markInteraction(id,k,t),
  cancelInteraction:id=>id&&capture.cancelInteraction(id),
  openKnowledge:id=>overlay.openKnowledge(id),get learningOpen(){return opened},get activePlanet(){return activePlanet;}});
}
