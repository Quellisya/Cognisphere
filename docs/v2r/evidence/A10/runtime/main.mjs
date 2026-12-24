import {startBackend,inspectGLB} from '../../A8/runtime/backend.mjs';
import {createPlanetWorld,W,H,PLANET_ID,WORLD_ID,CENTER,RADIUS,SITES,planetPoint,ORBIT_EXIT_ALT} from './planet-scene.mjs';
import {cameraState,setCamera,blendCamera,similarity,bridgePlanet,maxNdcError} from './transitions.mjs';
import {createUniverse} from '../universe/universe.mjs';
import {createManualFlight,makeOrbitEntry,createNavigation,flightReceipt} from '../navigation/navigation.mjs';
import {createKnowledgeSpace} from '../knowledge/knowledge-space.mjs';
import {createRelations,SURFACE_ANCHORS} from '../relations/relations.mjs';
import {mountPanels,demoBuilding,createSyntheticNoteSession} from '../panels/panels.mjs';

const $=id=>document.getElementById(id),canvas=$('stage'),params=new URLSearchParams(location.search);
const title={universe:'宇宙总览',galaxy:'星系',surface:'机器学习星球',building:'知识建筑',knowledge:'知识空间',reading:'专注阅读',note:'稳定笔记',focus:'备考聚焦'};
const names={'G-AI':'人工智能星系','G-MATH':'数学星系','G-SYSTEMS':'计算机系统星系','P-ML-01':'机器学习星球','K-ATTN':'注意力机制','K-MATMUL':'矩阵乘法'};
const need=(x,m)=>{if(!x)throw Error(m);return x;},clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),clone=x=>JSON.parse(JSON.stringify(x));
const eventLog=[],trace=[],transfer=[],frameDt=[],hits=[],labelNodes=new Map(),cache=new Map(),sources=new Map(),keys=new Set(),touch=new Map(),pivots={universe:[0,0,0],'G-AI':[1,0,0]};
let T,gpu,atlas,world,rel,nav,flight,pose,panels,notes,ray,room,rc,roomScene,roomId,roomPivot,bridge;
let ready=false,fault=null,raf,start=performance.now(),last=0,uiAt=0,frames=0,noticeUntil=0,serial=0;
let display='universe',galaxyId='G-AI',selected=null,noteId=null,projection='map',layers={formal:true,free:false,study:false},holo=null,study=null,draft=null,editing=false,readerScrollTop=0;
let pointer=null,look=[0,0],wheel=0,transition=null,cloudReceipt=null,lastFlightFrame=-1;
const at=()=>performance.now()-start;
const gal=(id=galaxyId)=>atlas.galaxies?.[id]??(id==='G-AI'?atlas.galaxy:null);
const atlasCam=()=>display==='universe'?atlas.universe.camera:gal().camera;
const camera=()=>display==='surface'?world.camera:display==='knowledge'?rc:atlasCam();
const drawRoot=()=>display==='surface'?world.scene:display==='knowledge'?roomScene:display==='universe'?atlas.universe.scene:gal().scene;
function log(type,fields={}){eventLog.push({type,ms:at(),...fields});if(eventLog.length>4000)eventLog.shift();}
function msg(s){$('notice').textContent=s;noticeUntil=performance.now()+4500;}
function fail(e){fault=String(e?.stack??e);ready=false;cancelAnimationFrame(raf);$('fault').hidden=false;$('fault').textContent='实时三维运行中止。没有使用静态图或视频替代。 '+fault;console.error(e);}
async function sha(buffer){return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buffer)),x=>x.toString(16).padStart(2,'0')).join('');}
function local(src){
 const u=new URL(src,location.href);
 need(u.origin===location.origin&&!u.username&&!u.password&&!u.search&&!u.hash&&/^\/docs\/v2r\/evidence\/A(?:[4-9]|10)\//.test(u.pathname),'unlisted local asset '+u.pathname);return u;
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
  flight:flight?.snapshot()??null,view:{selected,projection,layers:{...layers},noteId,holo,study,draft,editing,readerScrollTop}};
}
function saveVisit(){nav.replace(here());}
function visit(layer,entityId,causeId){saveVisit();nav.enter({layer,entityId,...here()},{causeId});}
function restore(v){
 display=v.display;galaxyId=v.galaxyId;const q=v.view??{};
 selected=q.selected??null;projection=q.projection??'map';layers={formal:true,free:false,study:false,...q.layers};
 noteId=q.noteId??null;holo=q.holo??null;study=q.study??null;draft=q.draft??null;editing=q.editing===true;readerScrollTop=q.readerScrollTop??0;
 if(v.pivot)pivots[display==='universe'?'universe':galaxyId]=v.pivot;
 if(v.camera)setCamera(camera(),v.camera);
 if(display==='surface'&&v.flight&&flight){
  const f=flight.snapshot();if(JSON.stringify(f.coordinate)!==JSON.stringify(v.flight.coordinate)||f.heading!==v.flight.heading||f.pitch!==v.flight.pitch)pose=flight.restore(v.flight,{hold:true});
 }
 syncOverlay();panel();hud();log('restore',{layer:v.layer,entityId:v.entityId,camera:v.camera,projection,layers});
}
function anchors(){
 const convert=rows=>rows.map(x=>({id:x.id,name:x.label,position:x.object.position.toArray(),status:'formal'}));
 rel.setAnchors('universe',convert(atlas.universe.targets));
 rel.setAnchors('galaxy',convert(atlas.galaxy.targets));
 rel.setAnchors('surface',SURFACE_ANCHORS.map(x=>({...x,position:planetPoint(x.x,world.sampleTerrain(x.x,x.z).height+6,x.z)})));
 rel.mountLabels($('relation-labels'),canvas);
 rel.mountControls($('relation-controls'),{
  onFocusChange:(kind,id)=>{if(kind==='enter')focusMode(id);if(kind==='exit')focusMode(null);},onLayerChange:(id,yes)=>lineToggle(id,yes),
 });
}
function syncOverlay(){
 const parent=display==='surface'?world.scene:display==='universe'?atlas.universe.scene:
  display==='galaxy'&&galaxyId==='G-AI'?atlas.galaxy.scene:null;
 if(parent&&rel.root.parent!==parent)parent.add(rel.root);rel.root.visible=!!parent;
 rel.setScope(display==='surface'?'surface':display==='galaxy'?'galaxy':'universe');
 rel.select(display==='surface'?selected:null);
 for(const [id,yes] of Object.entries(layers))rel.setLayer(id==='free'?'jump':id,yes);
 if(study&&display==='surface')rel.enterFocus(study);else rel.exitFocus();
 const a=rel.inspect();
 world.setFocus(study?a.focus?.relevantIds??null:selected?[selected,...a.relatedIds??[]]:null);
}
function lineToggle(id,yes){
 const k=id==='jump'?'free':id;if(!Object.hasOwn(layers,k))return;
 layers[k]=!!yes;syncOverlay();panel();saveVisit();log('line-visibility',{kind:k,enabled:!!yes});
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
 const d=nav.describe(),layer=d.current.layer,bar=$('breadcrumb'),alt=pose?.altitude??0;
 document.body.dataset.layer=layer;bar.replaceChildren();
 for(const [i,x] of d.trail.entries()){const e=document.createElement(i===d.trail.length-1?'b':'span');e.textContent=(i?' › ':'')+(names[x.entityId]??title[x.layer]??x.layer);bar.append(e);}
 $('back').disabled=!d.canBack||!!transition;$('planet-controls').hidden=layer!=='surface';
 $('layers').hidden=['knowledge','reading','note'].includes(layer)||!!transition;
 $('crosshair').hidden=layer!=='surface'||!!transition;
 const phase=alt>=ORBIT_EXIT_ALT?'行星轨道':alt>=1000?'进入大气':alt>=430?'穿越云层':'滨海低空';
 $('state-chip').textContent=transition?'持续推进观察尺度…':layer==='surface'?phase:title[layer]??'知穹';
 $('telemetry').textContent=phase+' · '+(alt>=1000?(alt/1000).toFixed(2)+' km':alt.toFixed(1)+' m');
 $('pause').textContent=pose?.paused?'恢复飞行':'冻结镜头';$('pause').setAttribute('aria-pressed',String(!!pose?.paused));
 $('hint').textContent=({universe:'拖动平移 · 滚轮缩放 · 点击天体深入',galaxy:'拖动三维环绕 · 滚轮缩放 · 点击星球进入轨道',
  surface:'WASD 移动 · Q 降低高度 / E 上升 · 拖动转向 · Shift 加速 · 点击建筑',building:'点击进入知识空间，或返回真实来处',
  focus:'只改变显示：位置、正式关系和学习状态不变',knowledge:'拖拽观察 · 点击立体全息构件 · 保留可返回的实际来路',reading:'专注阅读 · 编辑仅留在本次样板会话',note:'稳定笔记 · Esc 返回真正来处'})[layer]??'';
}
function morph({scene,c,from,to,duration,center=null,label,end}){
 if(transition)return;
 keys.clear();touch.clear();look=[0,0];wheel=0;
 transition={id:++serial,scene,c,from,to,duration,center,label,end,start:performance.now(),samples:[],last:0};
 log('transition-start',{label,id:serial});hud();
}
function chartToGalaxy(id,cause){
 const g=gal(id),a=atlas.universe.targets.find(x=>x.id===id);if(!g||!a)return;
 const c=atlas.universe.camera,scale=.18,offset=a.object.position.toArray();
 const from=cameraState(c),to=similarity(T,cameraState(g.camera),{offset,scale});
 const mount=new T.Group();mount.name='live-zoom-galaxy-coordinate-bridge';mount.position.fromArray(offset);mount.scale.setScalar(scale);
 atlas.universe.scene.add(mount);mount.add(g.scene);visit('galaxy',id,cause);
 morph({scene:atlas.universe.scene,c,from,to,duration:1250,label:'chart-to-3d-galaxy',end:()=>{
  g.scene.removeFromParent();mount.removeFromParent();setCamera(c,from);display='galaxy';galaxyId=id;
  rel.clearJump();syncOverlay();saveVisit();panel();
 }});
}
function enterPlanet(cause){
 if(galaxyId!=='G-AI')return;
 const seed=makeOrbitEntry({east:-125,south:215,altitude:46000,headingDeg:0,pitchDeg:-88.7});
 flight=createManualFlight({sampleTerrain:world.sampleTerrain,obstacles:world.collisionBoxes,initialSnapshot:seed});
 pose=flight.getPose();lastFlightFrame=-1;world.update(pose,at()/1000,0);
 const c=gal().camera,from=cameraState(c),to=bridgePlanet(T,atlas.planet,cameraState(world.camera),CENTER,RADIUS);
 const test=setCamera(new T.PerspectiveCamera(to.fov,W/H,to.near,to.far),to);
 const error=maxNdcError(T,world.camera,test,[world.identity().landmarkWorld,...Object.values(world.anchors)],atlas.planet.surfacePoint);
 need(error<1e-7,'broken true spherical camera handoff');
 bridge={planetId:PLANET_ID,terrainShared:atlas.preview.sharedGeometry,firstPosition:pose.coordinate.slice(),maxNdcError:error};
 visit('surface',PLANET_ID,cause);
 morph({scene:atlas.galaxy.scene,c,from,to,duration:1550,center:atlas.planet.center,label:'matched-planet-orbital-entry',end:()=>{
  setCamera(c,from);display='surface';$('speed').value='1';syncOverlay();saveVisit();panel();canvas.focus({preventScroll:true});
 }});
}
function choose(id,via,trusted){
 if(transition)return;log('atlas-selection',{id,via,trusted,display});
 if(display==='universe'&&gal(id)){
  if(id==='G-SYSTEMS'&&layers.free){rel.setJump('G-AI',id);log('temporary-jump-start',{from:'G-AI',to:id});}
  chartToGalaxy(id,'user.pick.'+id);
 }else if(display==='galaxy'&&id===PLANET_ID)enterPlanet('user.pick.'+id);
 else msg('隔离预览：此对象没有接入本阶段的下一级。');
}
function focusBuilding(hit,cause){
 if(!hit?.verified||display!=='surface'||transition)return;
 const c=world.camera,from=cameraState(c),to=c.clone();to.lookAt(...world.anchors[hit.id]);to.fov=Math.max(30,from.fov-8);to.updateProjectionMatrix();to.updateMatrixWorld();
 visit('building',hit.id,cause);selected=hit.id;projection='map';noteId=null;syncOverlay();saveVisit();panel();
 morph({scene:world.scene,c,from,to:cameraState(to),duration:630,label:'certified-building-focus',end:()=>{saveVisit();panel();}});
}
function enterRoom(){
 const s=Object.values(SITES).find(x=>x.id===selected);if(!s||transition||nav.current().layer!=='building')return;
 visit('knowledge',s.knowledgeId,'user.enter-independent-knowledge');
 if(room&&roomId!==s.knowledgeId){room.dispose?.();room=null;}
 roomId=s.knowledgeId;
 room??=createKnowledgeSpace(T,{knowledgeId:roomId,domain:roomId==='K-MATMUL'?'math':'machine-learning'});
 roomScene=new T.Scene();roomScene.name='A10.knowledge.'+roomId;roomScene.background=new T.Color(0x081322);roomScene.add(room.root);
 rc=new T.PerspectiveCamera(room.cameraPose.fov??45,W/H,.03,320);rc.position.fromArray(room.cameraPose.position);
 roomPivot=room.cameraPose.target.slice();rc.lookAt(...roomPivot);rc.updateMatrixWorld();room.setFocused?.(false);
 display='knowledge';noteId=null;holo=null;syncOverlay();saveVisit();panel();hud();log('independent-space',{id:roomId,root:room.root.name});
}
function goBack(cause='user.back'){
 if(!nav.describe().canBack||transition)return;
 const before=nav.current(),g=gal();
 if(before.layer==='surface'&&pose.coordinate[1]<ORBIT_EXIT_ALT){msg('请先按 E 升到 22.5 km 以上的轨道。不从低空瞬移。');return;}
 saveVisit();const v=nav.back({causeId:cause});if(!v)return;
 if(before.layer==='surface'&&v.layer==='galaxy'){
  const c=g.camera,from=bridgePlanet(T,atlas.planet,cameraState(world.camera),CENTER,RADIUS);
  setCamera(c,from);morph({scene:g.scene,c,from,to:v.camera,duration:1450,center:atlas.planet.center,label:'actual-orbit-return-to-galaxy',end:()=>restore(v)});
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
 const layer=nav.current().layer,items=display==='universe'?atlas.universe.targets:display==='galaxy'?gal().targets:
  display==='surface'&&pose?.altitude<750?[...world.objects.values()].map(s=>({id:s.id,label:s.label,position:world.anchors[s.id]})):
  layer==='knowledge'?room?.anchors??[]:[];
 for(const x of items){
  const key=display+'-'+x.id,interactive=display==='universe'||display==='galaxy';
  let n=labelNodes.get(key);
  if(!n){
   n=document.createElement(interactive?'button':'span');n.dataset.target=x.id;
   if(interactive){n.type='button';n.addEventListener('click',e=>choose(x.id,'projected-label',e.isTrusted));}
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
function rayAt(x,y,trusted){
 if(transition)return;
 const r=canvas.getBoundingClientRect(),n=new T.Vector2((x-r.left)/r.width*2-1,1-(y-r.top)/r.height*2),layer=nav.current().layer;
 if(display==='surface'&&!['reading','note'].includes(layer)){
  const hit=world.pick(n);
  if(hit&&hit.id!==selected){const d={...hit,screen:[x,y],trusted,layer:'ground'};hits.push(d);log('certified-triangle-pick',d);
   pose=flight.stop?.()??pose;focusBuilding(hit,'user.pick-visible-certified-mesh');}
  return;
 }
 if(!['universe','galaxy','knowledge'].includes(layer))return;
 const items=display==='universe'?atlas.universe.targets:display==='galaxy'?gal().targets:room?.picks??[];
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
  }else choose(a.id,'actual-3d-ray',trusted);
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
  if(!ready||transition||!codes.has(e.code))return;
  const layer=nav.current().layer;
  if(layer==='surface'){e.preventDefault();if(!e.repeat)log('key-down',{code:e.code,trusted:e.isTrusted});keys.add(e.code);}
  else if(e.code.startsWith('Arrow')&&['knowledge','galaxy','universe'].includes(layer)){
   e.preventDefault();const x=e.code==='ArrowLeft'?20:e.code==='ArrowRight'?-20:0,y=e.code==='ArrowUp'?20:e.code==='ArrowDown'?-20:0;
   if(layer==='universe')pan(x,y);else rotate(x,y);
  }
 });
 window.addEventListener('keyup',e=>{if(keys.delete(e.code))log('key-up',{code:e.code,trusted:e.isTrusted});});
 window.addEventListener('keydown',e=>{if(e.key==='Escape'&&ready){e.preventDefault();if(panels.handleEscape?.()!==true)goBack('user.escape');}});
 window.addEventListener('blur',()=>{keys.clear();touch.clear();pointer=null;look=[0,0];wheel=0;});canvas.addEventListener('blur',()=>keys.clear());
 canvas.addEventListener('pointerdown',e=>{if(transition||(e.pointerType==='mouse'&&e.button!==0))return;
  canvas.focus({preventScroll:true});pointer={id:e.pointerId,x:e.clientX,y:e.clientY,moved:0};canvas.setPointerCapture(e.pointerId);});
 canvas.addEventListener('pointermove',e=>{
  if(!pointer||pointer.id!==e.pointerId||transition)return;
  const dx=e.clientX-pointer.x,dy=e.clientY-pointer.y;pointer.x=e.clientX;pointer.y=e.clientY;pointer.moved+=Math.hypot(dx,dy);
  if(pointer.moved<2)return;
  const layer=nav.current().layer;
  if(layer==='surface'){
   const u=.0035*H/Math.max(640,canvas.clientHeight);look[0]=clamp(look[0]-dx*u,-.65,.65);look[1]=clamp(look[1]-dy*u,-.65,.65);
  }else if(layer==='universe')pan(dx,dy);else if(layer==='galaxy'||layer==='knowledge')rotate(dx,dy);
  log('drag',{layer,dx,dy,trusted:e.isTrusted});
 });
 canvas.addEventListener('pointerup',e=>{if(pointer?.id!==e.pointerId)return;
  const p=pointer;pointer=null;if(p.moved<5)rayAt(e.clientX,e.clientY,e.isTrusted);else if(!transition)saveVisit();});
 for(const k of ['pointercancel','lostpointercapture'])canvas.addEventListener(k,e=>{if(pointer?.id===e.pointerId)pointer=null;});
 canvas.addEventListener('wheel',e=>{e.preventDefault();if(transition)return;
  const l=nav.current().layer;if(['universe','galaxy','knowledge'].includes(l))zoom(e.deltaY);
  else if(l==='surface')wheel=clamp(wheel-Math.sign(e.deltaY)*.49,-1,1);
 },{passive:false});
 for(const b of document.querySelectorAll('[data-drive]')){
  b.addEventListener('pointerdown',e=>{if(nav.current().layer!=='surface'||transition)return;e.preventDefault();touch.set(e.pointerId,b.dataset.drive);b.setPointerCapture(e.pointerId);log('touch-drive',{axis:b.dataset.drive,trusted:e.isTrusted});});
  for(const k of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(k,e=>touch.delete(e.pointerId));
 }
 $('speed').addEventListener('change',e=>{flight?.setSpeedMultiplier(+e.target.value);canvas.focus({preventScroll:true});log('throttle',{value:+e.target.value,trusted:e.isTrusted});});
 $('pause').addEventListener('click',()=>{if(!flight)return;pose=pose.paused?flight.resume():flight.pause();keys.clear();touch.clear();hud();canvas.focus({preventScroll:true});});
 $('back').addEventListener('click',()=>goBack());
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
 const layer=nav.current().layer;atlas.update(sec);
 let c;
 if(transition){
  const f=transition,u=clamp((t-f.start)/f.duration,0,1);c=f.c;blendCamera(T,c,f.from,f.to,u,f.center);
  if(t-f.last>=23||u>=1){f.last=t;f.samples.push({u,p:c.position.toArray(),q:c.quaternion.toArray(),fov:c.fov});}
  if(f.scene===world.scene&&pose)world.update(pose,sec,dt,{preserveCamera:true});
  gpu.draw(f.scene,c);frames++;
  if(u>=1){transition=null;transfer.push({id:f.id,name:f.label,durationMs:f.duration,samples:f.samples});f.end();hud();}
 }else{
  c=camera();
  if(display==='surface'){
   if(layer==='surface'&&step)pose=flight.step(dt,flightInput(dt));
   world.update(pose,sec,dt,{preserveCamera:layer!=='surface'});
   if(layer==='surface'&&step&&pose.manualFrame!==lastFlightFrame){
    cloudReceipt=world.cloudDensity();
    trace.push({...flightReceipt(pose,{insideCloud:cloudReceipt}),ms:at(),entryId:nav.describe().entryId,drawFrame:frames});
    lastFlightFrame=pose.manualFrame;if(trace.length>16000)trace.shift();
   }
  }else{gpu.renderer.toneMappingExposure=1.2;if(display==='knowledge'&&layer==='knowledge')room.update?.(sec);}
  gpu.draw(drawRoot(),c);frames++;
 }
 if(t>=uiAt){labels(c);hud();uiAt=t+135;}
 if(noticeUntil&&t>noticeUntil){$('notice').textContent='';noticeUntil=0;}
}
function run(t){if(!ready)return;try{frame(t);raf=requestAnimationFrame(run);}catch(e){fail(e);}}

function state(){
 return {ready,fault,display,transition:transition?.label??null,frames,selected,noteId,holo,study,projection,layers,
  render:gpu?.describe(),viewport:[canvas.width,canvas.height],camera:atlas?cameraState(camera()):null,
  world:world?.describe(),planet:pose??null,bridge:bridge??null,room:room?.describe()??null,
  nav:nav?.describe(),relation:rel?.inspect(),hits:hits.slice(),assets:[...sources.values()],
  panel:panels?.inspect?.(),draft:draft?{id:draft.noteId,version:draft.expectedVersion,length:draft.value?.length}:null,
  authority:{realWorkspaceOpens:0,realLearningWrites:0,formalGraphWrites:0,realRewardWrites:0,modelCalls:0,syntheticNoteStorage:'memory-only'}};
}
function witnesses(){
 const c=camera(),rows=display==='surface'?[...world.objects].map(([o,s])=>({id:s.id,object:o,anchor:world.anchors[s.id]})):
  display==='knowledge'?room.picks:display==='universe'?atlas.universe.targets:gal().targets;
 return Object.fromEntries(rows.map(x=>[x.id,{origin:projected(c,x.object.getWorldPosition(new T.Vector3())),
  center:projected(c,new T.Box3().setFromObject(x.object).getCenter(new T.Vector3())),anchor:x.anchor?projected(c,new T.Vector3(...x.anchor)):null}]));
}
Object.defineProperty(window,'a10',{value:Object.freeze({describe:state,readTrace:()=>clone(trace),readTransfers:()=>clone(transfer),
 events:()=>clone(eventLog),rawFrameMs:()=>frameDt.slice(),projectTargets:witnesses,fingerprints:async()=>rel.fingerprints(),
 hideHud:(yes=true)=>document.body.classList.toggle('clean',!!yes),saveFrame:async()=>{
  need(ready,'No actual GPU receipt');frame(performance.now(),false);await gpu.finish();return state();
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
async function boot(){
 const forced=params.get('backend'),kind=forced??'webgpu';
 try{gpu=await startBackend(canvas,kind);}catch(e){
  if(forced||!String(e?.message??e).match(/GPU|adapter|hardware|graphics|context/i))throw e;
  const p=new URLSearchParams(location.search);p.set('backend','webgl2');p.set('compat','1');location.replace(location.pathname+'?'+p.toString());return;
 }
 T=gpu.T;ray=new T.Raycaster();
 [atlas,world]=await Promise.all([createUniverse({THREE:T,loadGLB,width:W,height:H}),createPlanetWorld({THREE:T,renderer:gpu.renderer,loadGLB,parseGLB})]);
 atlas.planet.asset.visible=false;atlas.preview=world.previewInto(atlas.planet.object,atlas.planet.radius);
 for(const [id,t] of Object.entries(atlas.galaxies??{}))pivots[id]??=t.center??[0,0,0];
 rel=createRelations({THREE:T});anchors();notes=createSyntheticNoteSession();
 nav=createNavigation({workspaceId:'a10.isolated-review',initial:{layer:'universe',entityId:null,...here()}});
 panels=mountPanels({root:$('data-panel'),dispatch:panelIntent});
 layerExtras();bind();syncOverlay();panel();hud();
 $('backend-label').textContent=kind==='webgpu'?'原生 WebGPU · 离线':'硬件 WebGL2 · 兼容';
 frame(performance.now(),false);await gpu.finish();ready=true;start=performance.now();raf=requestAnimationFrame(run);
}
boot().catch(fail);
