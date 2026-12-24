/* A8 single persistent real-time planet. Product workspace storage is never opened. */
import {W,H,need,PLANET_ID,WORLD_ID,planetPoint,planetLocal,tangentAt,placeAt,RADIUS,CENTER,worldAPI,clamp,smooth} from './world.mjs';
import {startBackend,inspectGLB} from './backend.mjs';
import {createLighting} from './lighting.mjs';
import {buildTerrain,sampleTerrain} from '../terrain/terrain.mjs';
import {createCity} from '../city/city.mjs';
import {createAtmosphere} from '../atmosphere/atmosphere.mjs';
import {createFlight} from '../flight/flight.mjs';
import {createEnvironment} from '../environment/environment.mjs';
import {mountEnvironmentControls} from '../environment/controls.mjs';

const $=id=>document.getElementById(id);
const between=(a,b,t)=>a+(b-a)*t, fixed=(x,d=4)=>Number(x.toFixed(d));
const initial={worldId:WORLD_ID,planetId:PLANET_ID,simulation:true,simulationOnly:true,workspacesOpened:0,learningWrites:0,
  rewards:0,simulationEvidenceWrites:0,worldRebuilds:0,positionResets:0,loopback:true};
const worldState=Object.freeze(initial);
const isV3=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite);
let backend=null,scene=null,camera=null,terrain=null,city=null,atmosphere=null,lighting=null,flight=null,environment=null,controls=null;
let ready=false,fault=null,pose=null,frame=null,geometryStart=null,raf=0,started=performance.now(),last=0,renderQueued=0,frames=0,recordId=0;
let nextUi=0,uiVersion=0,modes=[],trace=[],intervals=[],captureShots=0,autos=[],lastMode='',lastBiome='',recordKind='launch';
const sources=new Map(), fetchOnce=new Map(), pressed=new Set(), driveHeld=new Map();
const rules=/^\/docs\/v2r\/evidence\/(A5|A6|A7|A8)\//;
const params=new URLSearchParams(location.search), forced=params.get('backend'), canvas=$('stage'), stageStatus=$('stageStatus');
let manualActions=0,dragged=0,controlsKeyEvents=0,look=[0,0],wheel=0,drag=null,flightPaused=false;
let envStorage=null;
try{envStorage=window.localStorage;}catch{}
function localAsset(source){
  const url=new URL(source,location.href);
  need(url.origin===location.origin&&!url.username&&!url.password&&!url.search&&!url.hash&&rules.test(url.pathname),'不是本地 A8 资源：'+url.pathname);
  return url;
}
async function digest(bytes){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(n=>n.toString(16).padStart(2,'0')).join('');}
function loadGLB(src, expected){
  const url=localAsset(src);
  const key=url.pathname;
  if(!fetchOnce.has(key)){
    fetchOnce.set(key,(async()=>{
      const r=await fetch(url,{cache:'no-store',mode:'same-origin'});need(r.ok,'素材加载失败 '+key);
      const raw=await r.arrayBuffer();
      need(raw.byteLength<=47*1024*1024,'GLB 超出评审容量');
      const sha256=await digest(raw);
      const info=inspectGLB(raw);sources.set(key,{path:key,sha256,bytes:raw.byteLength,...info});
      return raw;
    })());
  }
  return fetchOnce.get(key).then(async raw=>{
    if(typeof expected==='string')need(sources.get(key).sha256===expected.toLowerCase(),'素材版本不符 '+key);
    const l=new backend.T.GLTFLoader();
    l.manager.setURLModifier(v=>v.startsWith('blob:'+location.origin+'/')||v.startsWith('data:')?v:localAsset(v).href);
    const g=await l.parseAsync(raw,'');
    g.sourceFingerprint=sources.get(key);
    return g;
  });
}
const biomeZh=Object.freeze({'deep-ocean':'外海','tidal-shallows':'浅潮水域','civic-lowland':'滨海聚落','salt-marsh':'盐沼岸线','montane-forest':'山麓林坡','alpine-rock':'高山岩脊','inland-meadow':'内陆草甸','ice-cap':'极地冰原'});
const phases=Object.freeze({orbit:'行星轨道',entry:'进入大气',cloud:'穿越云层',bay:'滨海山谷','low-city':'城市低空'});
function envAt(p){
  const [east,height,south]=p.coordinate;
  const surface=sampleTerrain(east,south);
  const e=environment.frame(PLANET_ID,String(surface.biome??'sea'));
  need(e&&isV3(e.sunDirection)&&Number.isFinite(e.daylight),'环境时钟未给出有效光照');
  return {...e,nightFraction:1-e.daylight};
}
function view(p){
  need(p&&isV3(p.position)&&isV3(p.target)&&isV3(p.up)&&isV3(p.coordinate),'飞行器机位数据不完整');
  camera.position.fromArray(p.position);
  camera.up.fromArray(p.up);camera.lookAt(...p.target);
  const alt=p.coordinate[1], near=Math.max(.24,alt*.00032),fov=46+10*smooth(13500,41500,alt);
  if(Math.abs(camera.near-near)>.005||Math.abs(camera.fov-fov)>.0004){camera.near=near;camera.fov=fov;camera.updateProjectionMatrix();}
  camera.updateMatrixWorld();
}
function motionInput(dt){
  const contains=k=>pressed.has(k), axis=(positive,negative)=>(contains(positive)?1:0)-(contains(negative)?1:0),
    touch=(p,n)=>([...driveHeld.values()].includes(p)?1:0)-([...driveHeld.values()].includes(n)?1:0);
  const move={
    forward:clamp(axis('KeyW','KeyS')+touch('forward','forward-')+wheel,-1,1),
    strafe:clamp(axis('KeyD','KeyA')+touch('strafe','strafe-'),-1,1),
    rise:clamp(axis('KeyE','KeyQ')+touch('rise','rise-'),-1,1),
    yaw:look[0]+axis('ArrowRight','ArrowLeft')*dt*.87,
    pitch:look[1]+axis('ArrowUp','ArrowDown')*dt*.73,
    fast:contains('ShiftLeft')||contains('ShiftRight'),
    fine:contains('AltLeft')||contains('AltRight')
  };
  look=[0,0];wheel*=Math.pow(.014,Math.max(dt,.01));if(Math.abs(wheel)<.035)wheel=0;
  return move;
}
function recordPoint(t,force=false){
  const segment=Math.round((t-started)*1000)/1000,key=pose?.phase??'unknown',bio=frame?.biomeId??'unknown';
  const mode=pose?.mode??'manual',changed=key!==lastMode||bio!==lastBiome;
  if(!force&&!changed&&trace.length&&segment-trace.at(-1).ms<28)return;
  if(!pose)return;
  if(trace.length>=6800)trace=trace.slice(1800);
  const cloud=atmosphere?.describe?.();
  trace.push({ms:segment,id:recordId,kind:recordKind,phase:key,mode,local:pose.coordinate.map(x=>fixed(x,5)),
    world:pose.position.map(x=>fixed(x,5)),target:pose.target.map(x=>fixed(x,5)),biome:bio,clearance:fixed(pose.clearance??0),routeSec:pose.routeSeconds??null,routeId:pose.routeId,transitionSerial:pose.transitionSerial,
    insideCloud:typeof cloud?.insideCloud==='number'?fixed(cloud.insideCloud):null,lock:frame.locked===true});
  if(changed){modes.push({phase:key,biome:bio,ms:segment});lastMode=key;lastBiome=bio;}
}
function updateUI(){
  const p=pose,e=frame, coordinates=p.coordinate;
  const h=coordinates[1],hText=h>=1000?(h/1000).toFixed(2)+' km':h.toFixed(1)+' m';
  $('telemetry').textContent='P-ML-01  /  高度 '+hText+'  /  '+Math.round(p.headingDeg??0)+'°';
  $('biomeLabel').textContent=biomeZh[e.biomeId]??p.biomeLabel??terrain.biomeLabels?.[e.biomeId]??e.biomeId;
  $('phaseLabel').textContent=p.phaseLabel??phases[p.phase]??p.phase;
  $('flightpause').setAttribute('aria-pressed',String(flightPaused));$('flightpause').textContent=flightPaused?'继续移动':'暂停移动';
  controls?.sync?.(e);
  const mark=$('orbitalTarget');
  const v=city.anchors?.landmark;
  if(mark&&isV3(v)&&coordinates[1]>4300){
    const p=new backend.T.Vector3(...planetPoint(v[0],v[1]+52,v[2])).project(camera);
    mark.hidden=!(Math.abs(p.x)<.89&&Math.abs(p.y)<.87&&p.z>=0&&p.z<=1);
    if(!mark.hidden){mark.style.left=String((1+p.x)*50)+'%';mark.style.top=String((1-p.y)*50)+'%';}
  }else if(mark)mark.hidden=true;
}
function refresh(t,{dt=0,step=true,forceTrace=false}={}){
  pose=step?flight.step(dt,motionInput(dt)):flight.getPose();
  frame=envAt(pose); view(pose);
  terrain.update?.(frame);
  city.update?.(pose.coordinate,frame,dt);
  lighting.update(frame,pose.coordinate,camera);
  atmosphere.update({elapsed:frame.elapsedSec,dt,altitude:pose.coordinate[1],local:pose.coordinate,world:pose.position,
    camera,environment:frame,sunDirection:frame.sunDirection,nightFraction:frame.nightFraction});
  backend.draw(scene,camera);
  recordPoint(t,forceTrace);
  if(t>=nextUi){updateUI();nextUi=t+140;}
}
function tick(t){
  if(!ready||fault)return;
  try{
    const raw=last?t-last:0;
    if(last){intervals.push(raw);if(intervals.length>6000)intervals=intervals.slice(2000);}
    last=t;frames++;
    refresh(t,{dt:Math.min(.061,Math.max(0,raw/1000))});
    raf=requestAnimationFrame(tick);
  }catch(e){fail(e);}
}
function fail(ex){
  fault=String(ex?.stack??ex??'未知错误');ready=false;cancelAnimationFrame(raf);
  $('fault').textContent='运行中止：'+fault;$('fault').hidden=false;stageStatus.textContent='未通过实机条件，不用静态图替代。';
  console.error(ex);
}
function stopMotion(){if(flight)flight.cancelTour?.();flightPaused=false;flight?.resume?.();manualActions++;}
function userArm(){
  if(flightPaused){flight?.resume?.();flightPaused=false;}
}
function focusCanvas(){canvas.focus({preventScroll:true});}
function register(){
  const keys=new Set(['KeyW','KeyA','KeyS','KeyD','KeyQ','KeyE','ArrowUp','ArrowDown','ArrowLeft','ArrowRight','ShiftLeft','ShiftRight','AltLeft','AltRight']);
  canvas.addEventListener('keydown',e=>{if(!keys.has(e.code))return;e.preventDefault();if(!e.repeat)controlsKeyEvents++;pressed.add(e.code);});
  window.addEventListener('keyup',e=>pressed.delete(e.code));
  canvas.addEventListener('blur',()=>pressed.clear());window.addEventListener('blur',()=>{pressed.clear();driveHeld.clear();look=[0,0];wheel=0;drag=null;});
  canvas.addEventListener('pointerdown',e=>{if(e.button!==0&&e.pointerType==='mouse')return;e.preventDefault();focusCanvas();drag={id:e.pointerId,x:e.clientX,y:e.clientY};canvas.setPointerCapture(e.pointerId);});
  canvas.addEventListener('pointermove',e=>{
    if(!drag||drag.id!==e.pointerId)return;
    const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
    drag.x=e.clientX;drag.y=e.clientY;
    const unit=.00325*(1600/Math.max(530,canvas.clientHeight))*.8;
    look[0]=clamp(look[0]-dx*unit,-.45,.45);look[1]=clamp(look[1]-dy*unit,-.45,.45);
    if(Math.abs(dx)+Math.abs(dy)>0)dragged++;
  });
  for(const type of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(type,e=>{if(e.pointerId===drag?.id)drag=null;});
  canvas.addEventListener('wheel',e=>{e.preventDefault();focusCanvas();wheel=clamp(wheel-Math.sign(e.deltaY)*.63,-1,1);manualActions++;},{passive:false});
  $('tour').addEventListener('click',()=>{
    userArm();recordId++;recordKind='descent';flight.startTour();autos.push({kind:recordKind,id:recordId,start:performance.now()-started});focusCanvas();
  });
  $('manual').addEventListener('click',()=>{stopMotion();recordId++;recordKind='manual';focusCanvas();});
  $('flightpause').addEventListener('click',()=>{
    flightPaused=!flightPaused;
    if(flightPaused)flight.pause();else flight.resume();
    pressed.clear();look=[0,0];wheel=0;updateUI();
  });
  $('speed').addEventListener('change',e=>{flight.setSpeedMultiplier?.(+e.target.value);focusCanvas();});
  if(flight.startEcoTour){
    $('eco').hidden=false;
    $('eco').addEventListener('click',()=>{
      userArm();recordId++;recordKind='ecology';flight.startEcoTour();
      autos.push({kind:recordKind,id:recordId,start:performance.now()-started});focusCanvas();
    });
  }
  for(const b of document.querySelectorAll('button[data-drive]')){
    b.addEventListener('pointerdown',e=>{e.preventDefault();driveHeld.set(e.pointerId,b.dataset.drive);b.setPointerCapture(e.pointerId);manualActions++;});
    for(const type of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(type,e=>driveHeld.delete(e.pointerId));
  }
  window.addEventListener('pagehide',()=>{if(!frame?.locked&&!frame?.paused)environment.checkpoint?.(PLANET_ID,frame?.biomeId);cancelAnimationFrame(raf);},{once:true});
}
function anchorEvidence(){
  if(!camera)return {};
  const out={}, list={...terrain?.landmarks,...city?.anchors};
  for(const [id,p] of Object.entries(list)){
    const a=Array.isArray(p)?p:p?.local;if(!isV3(a))continue;
    const v=planetPoint(...a), pr=new backend.T.Vector3(...v).project(camera);
    out[id]={local:a.map(x=>fixed(x,6)),world:v.map(x=>fixed(x,6)),ndc:pr.toArray().map(x=>fixed(x,6))};
  }
  return out;
}
const safe=fn=>{try{return fn();}catch{return null;}};
function describe(){
  return {ready,fault,world:worldState,plan:{radius:RADIUS,center:CENTER,axis:'+X east, -Z north at datum, outgoing radial +Y'},pose,environment:frame,
    render:backend?.describe(),terrain:terrain?.statistics,atmosphere:atmosphere?.describe?.(),lighting:lighting?.describe?.(),
    city:safe(()=>city?.describe?.()),anchors:anchorEvidence(),sources:[...sources.values()],
    frames,geometry:geometryStart,recordId,recordKind,traceLength:trace.length,captureShots,
    orbits:{autos:autos.slice(),pressed:controlsKeyEvents,pointerMoves:dragged,manualActions},
    viewport:{css:[canvas.clientWidth,canvas.clientHeight],internal:[canvas.width,canvas.height],near:camera?.near,far:camera?.far,fov:camera?.fov,canvasStable:canvas.id==='stage'}};
}
Object.defineProperty(window,'a8',{value:Object.freeze({describe,
  getTrace:(id=null)=>trace.filter(p=>id===null||p.id===id),
  getIntervals:()=>intervals.slice(), getPhases:()=>modes.slice(),
  hideHud:(yes=true)=>document.body.classList.toggle('capture',!!yes),
  saveFrame:async()=>{need(ready&&!fault,'没有可采集的实机帧');captureShots++;refresh(performance.now(),{step:false,forceTrace:true});await backend.finish();return describe();}})});
async function boot(){
  need(!forced||['webgpu','webgl2'].includes(forced),'只能强制 webgpu 或 webgl2');
  let b=forced||'webgpu';
  try{backend=await startBackend(canvas,b);}
  catch(e){
    if(forced||b==='webgl2')throw e;
    b='webgl2';
    // WebGPU context type is sticky. Reopening the explicit selector guarantees a new canvas.
    location.replace(location.pathname+'?backend=webgl2&compat=1');
    return;
  }
  $('backendLabel').textContent=b==='webgpu'?'原生 WebGPU · 离线':'兼容 WebGL2 · 离线';
  const T=backend.T;scene=new T.Scene();scene.name=WORLD_ID;camera=new T.PerspectiveCamera(46,W/H,1,288000);
  lighting=createLighting(T,scene,backend.renderer);
  const reflection=lighting.loadSkyReflection();
  terrain=buildTerrain(T,worldAPI);need(terrain.group?.isObject3D,'地形不是实体绘制对象');
  scene.add(terrain.group);
  city=await createCity({THREE:T,loadGLB,sampleHeight:(x,z)=>sampleTerrain(x,z).height,sampleTerrain,
    planetPoint,tangentAt,placeAt});need(city?.root?.isObject3D,'城市场景缺失');
  scene.add(city.root);
  atmosphere=createAtmosphere(T,{scene,...worldAPI});need(atmosphere.root?.isObject3D,'大气未构成三维场景');scene.add(atmosphere.root);
  if(city.roofHeightAt)atmosphere.setRoofHeightQuery?.(city.roofHeightAt.bind(city));
  geometryStart={worldId:scene.name,terrainId:terrain.group.name,cityId:city.root.name,atmosphereId:atmosphere.root.name,
    beforeFlight:{children:scene.children.length},sphereCenter:CENTER.slice(),planetRadius:RADIUS,stateWrites:0};
  await reflection;
  environment=createEnvironment({storage:envStorage,now:()=>Date.now()});
  flight=createFlight({sampleTerrain,obstacles:city.collisionBoxes??[]});
  controls=mountEnvironmentControls({root:$('environment'),env:environment,getPlanetId:()=>PLANET_ID,
    getBiomeId:()=>frame?.biomeId??'sea',getBiomeName:id=>biomeZh[id]??terrain.biomeLabels?.[id]??id,
    biomeChoices:Object.keys(biomeZh),onChange:()=>{nextUi=0;}});
  const t=performance.now();started=t;
  register();refresh(t,{step:false,forceTrace:true});await backend.finish();
  stageStatus.textContent=params.get('compat')==='1'?'原生 WebGPU 不可用，已切到硬件 WebGL2。离线隔离样板。':
   '同一星球连续场景 · 原生 2560×1600 · 只保存隔离环境配置';
  ready=true;raf=requestAnimationFrame(tick);
}
boot().catch(fail);
