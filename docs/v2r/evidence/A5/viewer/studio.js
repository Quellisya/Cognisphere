import {REVISION,WebGLRenderer,Scene,PerspectiveCamera,Color,Vector2,Vector3,Box3,Raycaster,DataTexture,FloatType,RGBAFormat,EquirectangularReflectionMapping,LinearSRGBColorSpace,SRGBColorSpace,AgXToneMapping,DirectionalLight,PCFShadowMap,PMREMGenerator,GLTFLoader,OrbitControls} from './vendor/three.r187.js';
const $=id=>document.getElementById(id), canvas=$('view'), rim=$('rim'), label=(id,value)=>{$(id).textContent=value;};
const copy=data=>JSON.parse(JSON.stringify(data)), arr=v=>v.toArray().map(n=>+n.toFixed(6)), fixed=n=>n.toFixed(3);
const colorBg='#293b43', sunDir=new Vector3(-5,9,7).normalize(), focus=new Vector3(), raycaster=new Raycaster(), uv=new Vector2();
let renderer,scene,camera,controls,sun,environmentTarget,activeLight={},shadowAudit={},shadowTarget,asset,group,state,planned,lastSlot=0,loadSequence=0,cache=new Map(),ready=false,dirty=true,lastUI=0;
const primitiveBoundsCache=new WeakMap();
let markerRoot=null,markerInfo=null,socketNode=null,markerCache=new Map();
let mark={mode:'center',ndc:[0,0]},sceneFrame=0,fail=null,devInfo={},frameSize=[0,0],catalog;
const perf={firstAssetReadyMs:null,sample:[]};const $buttons=[$('front'),$('oblique')];
function failClosed(e){fail=String(e?.message||e);ready=false;label('status','无法核验：'+fail+'。未使用预制图。');console.error('A5 preview:',fail);}
const defaultLight={direction:[-5,9,7],sunStrength:3,worldRGB:[.75,.78,.79],worldStrength:.48,sourceAngularDeg:6,exposureEV:0,approxCard:null};
function skyProbe(l){
 // Fixed linear HDR world, not a downloaded picture. For the landmark's Cycles studio, project its disk into the reflection probe at the inspection point.
 const W=256,H=128,im=new Float32Array(W*H*4),base=l.worldRGB.map(c=>c*l.worldStrength),card=l.approxCard;
 const u=card?new Vector3().fromArray(card.position).sub(new Vector3().fromArray(card.target)):null;
 const dist=u?.length(),cut=card?Math.cos(Math.atan2(card.diameterM/2,dist)):1,lum=card?card.watts/(Math.PI*Math.PI*(card.diameterM/2)**2):0;
 if(u)u.normalize();
 for(let j=0;j<H;j++)for(let i=0;i<W;i++){const k=(j*W+i)*4,phi=((i+.5)/W-.5)*2*Math.PI,alt=((j+.5)/H-.5)*Math.PI;
  const bright=u&&(Math.cos(alt)*Math.cos(phi)*u.x+Math.sin(alt)*u.y+Math.cos(alt)*Math.sin(phi)*u.z)>=cut?lum:0;
  im[k]=base[0]+bright;im[k+1]=base[1]+bright;im[k+2]=base[2]+bright;im[k+3]=1;
 }const tex=new DataTexture(im,W,H,RGBAFormat,FloatType);tex.mapping=EquirectangularReflectionMapping;tex.colorSpace=LinearSRGBColorSpace;tex.needsUpdate=true;
 const pm=new PMREMGenerator(renderer),out=pm.fromEquirectangular(tex);tex.dispose();pm.dispose();return out;
}
function init(){
 const gl=canvas.getContext('webgl2',{alpha:false,antialias:true,powerPreference:'high-performance',failIfMajorPerformanceCaveat:true});
 if(!gl)throw Error('没有可用的硬件 WebGL 2 上下文');const x=gl.getExtension('WEBGL_debug_renderer_info');
 const display=x?gl.getParameter(x.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER);
 if(/swiftshader|llvmpipe|microsoft basic render|software raster/i.test(display))throw Error('当前为软件渲染：'+display);
 devInfo={engine:'Three.js r'+REVISION,api:gl.getParameter(gl.VERSION),renderer:display,vendor:x?gl.getParameter(x.UNMASKED_VENDOR_WEBGL):null,glsl:gl.getParameter(gl.SHADING_LANGUAGE_VERSION),antialias:gl.getContextAttributes().antialias};
 renderer=new WebGLRenderer({canvas,context:gl,alpha:false,antialias:true});renderer.outputColorSpace=SRGBColorSpace;
 renderer.toneMapping=AgXToneMapping;renderer.toneMappingExposure=1;renderer.setClearColor(new Color(colorBg));renderer.shadowMap.enabled=true;renderer.shadowMap.type=PCFShadowMap;
 scene=new Scene();scene.environmentIntensity=1;
 camera=new PerspectiveCamera(42,1.6,.01,200);controls=new OrbitControls(camera,canvas);controls.enableDamping=false;controls.minDistance=.04;controls.maxDistance=500;controls.zoomToCursor=false;
 controls.addEventListener('change',()=>{dirty=true;});controls.addEventListener('start',()=>{if(!ready)return;state='free';mark={mode:'center',ndc:[0,0]};updateButtons();dirty=true;});
 sun=new DirectionalLight(0xffffff,3.0);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);sun.shadow.normalBias=.0006;sun.shadow.bias=-.000035;scene.add(sun);scene.add(sun.target);shadowTarget=sun.target;
 label('renderer',devInfo.engine+' / '+devInfo.api+' / '+devInfo.renderer);
 window.addEventListener('resize',resize);new ResizeObserver(resize).observe(rim);
 canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();failClosed(Error('WebGL 上下文丢失'));});
 let down;canvas.addEventListener('pointerdown',e=>{down=[e.clientX,e.clientY];});canvas.addEventListener('pointerup',e=>{
  if(!down||e.button!==0||Math.hypot(down[0]-e.clientX,down[1]-e.clientY)>3||!ready)return;const r=canvas.getBoundingClientRect();mark={mode:'pointer',ndc:[2*(e.clientX-r.left)/r.width-1,1-2*(e.clientY-r.top)/r.height]};dirty=true;});
 canvas.addEventListener('keydown',e=>{if(!ready)return;if(e.key.toLowerCase()==='r'){applyPose(lastSlot);e.preventDefault();}});
 for(let i=0;i<2;i++)$buttons[i].addEventListener('click',()=>applyPose(i));$('restore').addEventListener('click',()=>applyPose(lastSlot));$('asset').addEventListener('change',()=>selectAsset($('asset').value).catch(failClosed));
 $('mount-toggle').addEventListener('click',async()=>{if(!ready||!asset.installation)return;try{const seq=loadSequence;if(markerRoot)unmount();else await mount(asset,seq);refreshInstance();dirty=true;}catch(e){failClosed(e);}});
 resize();const tick=now=>{sceneFrame++;if(dirty){renderer.render(scene,camera);if(now-lastUI>50||ready){readout();lastUI=now;}dirty=false;}requestAnimationFrame(tick);};requestAnimationFrame(tick);
}
function resize(){
 if(!renderer)return;const w=Math.max(1,Math.round(rim.clientWidth)),h=Math.max(1,Math.round(rim.clientHeight));
 if(frameSize[0]===w&&frameSize[1]===h)return;frameSize=[w,h];renderer.setPixelRatio(1);renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();dirty=true;label('resolution',w+' × '+h+' px');
}
function updateButtons(){
 $buttons.forEach((b,n)=>b.setAttribute('aria-pressed',String(state==='preset'&&lastSlot===n)));if(!asset)return;
 label('camera-tag',state==='preset'?(lastSlot===0?'正面':'斜侧')+' · 原始机位':'自由视角');}
function applyPose(slot){
 if(!asset||!group||!asset.poses[slot])return;lastSlot=slot;const q=asset.poses[slot];state='preset';planned=q;
 rim.style.aspectRatio=String(q.aspect);camera.position.fromArray(q.eye);controls.target.fromArray(q.target);
 camera.up.fromArray(q.up||[0,1,0]);camera.fov=q.fovY;camera.near=q.near;camera.far=q.far;
 camera.aspect=q.aspect;camera.updateProjectionMatrix();camera.lookAt(controls.target);camera.updateMatrixWorld();controls.update();resize();mark={mode:'center',ndc:[0,0]};updateButtons();dirty=true;readout();
}
function configureLight(box){
 const l=asset.light||defaultLight;activeLight=l;sunDir.fromArray(l.direction).normalize();sun.intensity=l.sunStrength;renderer.toneMappingExposure=2**l.exposureEV;
 const wc=l.worldRGB.map(c=>c*l.worldStrength);renderer.setClearColor(new Color().setRGB(wc[0],wc[1],wc[2]));scene.environment=null;if(environmentTarget)environmentTarget.dispose();environmentTarget=skyProbe(l);scene.environment=environmentTarget.texture;
 const size=box.getSize(new Vector3()),targets=asset.poses.map(p=>new Vector3().fromArray(p.target)),center=targets[0].clone().add(targets[1]).multiplyScalar(.5);
 const inspection=asset.id==='landmark.ai.core.ring-bay'&&!catalog.fixture;
 const gap=targets[0].distanceTo(targets[1]);let rad,reach,near,far,px,normalBias,bias,profile;
 if(inspection){
  // This is a metre-scale receiver volume, NOT a dark overlay. Every upstream occluder of the source scene
  // fits before its local surfaces; the same fixed frustum is used for both presets and free orbit.
  rad=Math.max(1.75,gap*.55+1.5);px=4096;
  const corners=[];for(const x of [box.min.x,box.max.x])for(const y of [box.min.y,box.max.y])for(const z of [box.min.z,box.max.z])corners.push(new Vector3(x,y,z).sub(center).dot(sunDir));
  reach=Math.max(2,Math.max(...corners)+2);near=.25;far=reach+6;
  normalBias=.00085;bias=-.0024/(far-near);profile='fixed E1 inspection volume / metric bias';
  if(renderer.capabilities.maxTextureSize<px)throw Error('显卡不足以使用本次受检的局部阴影分辨率');
 }else{
  rad=Math.max(2,gap*.55+4);reach=Math.max(rad*3,.8*size.length()+2);near=.1;far=2*reach+12;px=2048;
  normalBias=.0006;bias=-.000035;profile='original entrance / bootstrap volume';
 }
 if(sun.shadow.mapSize.x!==px){if(sun.shadow.map){sun.shadow.map.dispose();sun.shadow.map=null;}if(sun.shadow.mapPass){sun.shadow.mapPass.dispose();sun.shadow.mapPass=null;}sun.shadow.mapSize.set(px,px);}
 sun.shadow.normalBias=normalBias;sun.shadow.bias=bias;shadowTarget.position.copy(center);sun.position.copy(center).addScaledVector(sunDir,reach);
 const c=sun.shadow.camera;c.left=-rad;c.right=rad;c.top=rad;c.bottom=-rad;c.near=near;c.far=far;c.updateProjectionMatrix();sun.target.updateMatrixWorld();sun.updateMatrixWorld();sun.shadow.needsUpdate=true;
 shadowAudit={profile,mapSizePx:px,projectionWidthM:2*rad,worldTexelMm:2*rad/px*1e3,clipNearM:near,clipFarM:far,depthBiasNormalized:bias,depthBiasMm:(far-near)*bias*1e3,normalBiasMm:normalBias*1e3};

}
function inspectGLB(bytes){
 const view=new DataView(bytes);if(view.byteLength<20||view.getUint32(0,true)!==0x46546c67||view.getUint32(4,true)!==2||view.getUint32(8,true)!==bytes.byteLength||view.getUint32(16,true)!==0x4e4f534a)throw Error('不是完整二进制 glTF 2.0');
 const json=JSON.parse(new TextDecoder().decode(new Uint8Array(bytes,20,view.getUint32(12,true))));
 if((json.buffers||[]).some(b=>b.uri)||(json.images||[]).some(i=>i.bufferView===undefined||i.uri))throw Error('样件引用外部资源，拒绝加载');
 return json;
}
function unmount(){if(markerRoot?.parent)markerRoot.parent.remove(markerRoot);markerRoot=null;markerInfo=null;socketNode=null;}
function isMounted(o){for(;o;o=o.parent)if(o===markerRoot)return true;return false;}
function findNode(root,pred){let found=null;root.traverse(o=>{if(found===null&&pred(o))found=o;});return found;}
function refreshInstance(){
 $('installation').hidden=!asset?.installation;if(!asset)return;
 if(asset.installation){label('install-label',markerRoot?'研究中心 / 已装牌':'折页馆 / 裸模板');label('mount-toggle',markerRoot?'对照通用模板':'挂接研究中心标牌');$('mount-toggle').setAttribute('aria-pressed',String(!!markerRoot));}
 if(group&&cache.has(asset.id)){const x=cache.get(asset.id).info;label('tris',(x.triangles+(markerInfo?.triangles||0)).toLocaleString('en-US'));const box=new Box3().setFromObject(group,true);label('dims',arr(box.getSize(new Vector3())).map(fixed).join(' × ')+' m');}
}
async function mount(item,seq){
 const conf=item.installation,att=conf?.marker;if(!att)return;
 const parent=findNode(group,o=>o.name===att.parent_node||o.userData.name===att.parent_node);
 const socket=findNode(group,o=>o.userData.anchor_id===att.socket_id||o.userData.stable_id===att.socket_id);
 if(!parent||!socket)throw Error('GLB 中缺少实际安装父节点或插槽');
 let data=markerCache.get(att.sha256);if(!data){const res=await fetch(att.url,{cache:'no-store'});if(!res.ok)throw Error('标牌 GLB 读取失败');const bytes=await res.arrayBuffer(),j=inspectGLB(bytes),dig=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');
  if(dig!==att.sha256)throw Error('标牌文件不匹配');const gltf=await new GLTFLoader().parseAsync(bytes,location.origin+'/');let tri=0;const names=[];gltf.scene.traverse(o=>{if(o.isMesh){tri+=(o.geometry.index?.count||o.geometry.attributes.position.count)/3*(o.count||1);o.castShadow=true;o.receiveShadow=true;names.push(o.userData.name||o.name);}});if(!tri)throw Error('没有标牌几何');
  const nn=j.nodes.map(o=>o.name||'');if(!nn.some(n=>/MatrixObservationPlate/i.test(n))||!nn.some(n=>/MatrixCell/i.test(n)))throw Error('真实矩阵牌或矩阵单元缺失');
  data={scene:gltf.scene,info:{triangles:tri,nodesWithGeometry:names,sourceNodes:nn,sha256:dig,bytes:bytes.byteLength,embeddedImages:(j.images||[]).length}};markerCache.set(att.sha256,data);
 }
 if(seq!==loadSequence||asset?.id!==item.id)return;
 unmount();markerRoot=data.scene;markerInfo=data.info;socketNode=socket;markerRoot.position.fromArray(att.translation_gltf_m);
 markerRoot.quaternion.fromArray(att.quaternion_gltf);markerRoot.scale.fromArray(att.scale);parent.add(markerRoot);group.updateMatrixWorld(true);
}
function probeInstance(){
 if(!asset?.installation)return null;const x=asset.installation;
 if(!markerRoot)return {mounted:false,instanceId:x.instanceId,templateId:x.templateId,markerMeshCount:0};
 const att=x.marker;const box=new Box3().setFromObject(markerRoot,true),center=box.getCenter(new Vector3()),pr=center.clone().project(camera);const min=new Vector2(100,100),max=new Vector2(-100,-100);
 for(const xx of [box.min.x,box.max.x])for(const yy of [box.min.y,box.max.y])for(const zz of [box.min.z,box.max.z]){const v=new Vector3(xx,yy,zz).project(camera);min.min(new Vector2(v.x,v.y));max.max(new Vector2(v.x,v.y));}
 let seen=null;const test=(x,y)=>{if(seen||Math.abs(x)>=1||Math.abs(y)>=1)return;const v=hitAt([x,y]);if(v?.isResearchMarker)seen={ndc:[x,y],hit:v};};test(pr.x,pr.y);
 if(!seen&&max.x>=-1&&min.x<=1&&max.y>=-1&&min.y<=1)for(const a of [.45,.55,.25,.75,.08,.92])for(const b of [.5,.33,.66,.15,.85])test(min.x+(max.x-min.x)*a,min.y+(max.y-min.y)*b);
 return {mounted:true,instanceId:x.instanceId,templateId:x.templateId,presetSource:x.presetSource,presetSHA256:x.presetSHA256,markerSource:att.document,marker:markerInfo,declaredMount:att.parent_node,actualMount:markerRoot.parent.userData.name||markerRoot.parent.name,actualParentStableId:markerRoot.parent.userData.stable_id||null,socket:socketNode.userData.anchor_id,realSocketWorld:arr(socketNode.getWorldPosition(new Vector3())),parentWorld:arr(markerRoot.parent.getWorldPosition(new Vector3())),localPosition:arr(markerRoot.position),localQuaternion:arr(markerRoot.quaternion),localScale:arr(markerRoot.scale),worldPosition:arr(markerRoot.getWorldPosition(new Vector3())),worldBounds:{min:arr(box.min),max:arr(box.max)},projectedBoundsNDC:{min:arr(min),max:arr(max)},visibleSurfaceTrace:seen};
}
async function selectAsset(id){
 const seq=++loadSequence;const item=catalog.assets.find(a=>a.id===id);if(!item)throw Error('未知样件');ready=false;fail=null;label('status','正在从本地读取 '+item.name+'…');$('asset').value=item.id;
 unmount();let data=cache.get(id);if(!data){const r=await fetch(item.url,{cache:'no-store'});if(!r.ok)throw Error('样件加载失败 '+r.status);
  const bytes=await r.arrayBuffer(),j=inspectGLB(bytes),digest=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(b=>b.toString(16).padStart(2,'0')).join('');
  if(digest!==item.sha256)throw Error('运行样件摘要与本次合同不符');const gltf=await new GLTFLoader().parseAsync(bytes,location.origin+'/');
  let nMesh=0,tris=0;const mats=new Set();gltf.scene.traverse(o=>{if(o.isMesh){nMesh++;tris+=Math.floor((o.geometry.index?.count||o.geometry.attributes.position.count)/3)*(o.count||1);const ms=Array.isArray(o.material)?o.material:[o.material];ms.forEach(m=>mats.add(m));o.castShadow=ms.every(m=>!m.transparent);o.receiveShadow=true;}});
  if(!nMesh||!tris)throw Error('GLB 不含可测量三角面');gltf.scene.updateMatrixWorld(true);const box=new Box3().setFromObject(gltf.scene,true);
  const bmin=arr(box.min),bmax=arr(box.max),size=arr(box.getSize(new Vector3()));
  const materialInventory=(j.materials||[]).map(m=>({name:m.name||null,baseColorMap:m.pbrMetallicRoughness?.baseColorTexture?.index??null,ormMap:m.pbrMetallicRoughness?.metallicRoughnessTexture?.index??null,occlusion:m.occlusionTexture?.index??null,normalMap:m.normalTexture?.index??null,alphaMode:m.alphaMode||'OPAQUE'}));
  data={group:gltf.scene,box,info:{sha256:digest,bytes:bytes.byteLength,meshes:nMesh,triangles:tris,materials:mats.size,loadedMaterials:[...mats].map(m=>({name:m.name,type:m.type,baseColorSpace:m.map?.colorSpace??null,normalColorSpace:m.normalMap?.colorSpace??null,usesRoughnessMap:!!m.roughnessMap,usesMetalnessMap:!!m.metalnessMap,usesAOMap:!!m.aoMap,transparent:m.transparent})),gltfMaterials:materialInventory,gltfImages:(j.images||[]).length,gltfTextures:(j.textures||[]).length,bounds:{min:bmin,max:bmax,size:size},externalResources:0}};cache.set(id,data);
 }
 if(seq!==loadSequence)return;if(group)scene.remove(group);asset=item;group=data.group;scene.add(group);scene.updateMatrixWorld(true);if(item.installation)await mount(item,seq);if(seq!==loadSequence)return;configureLight(data.box);ready=true;$('asset').value=id;applyPose(0);
 label('asset-tag',item.ident+' / '+item.short);label('asset-provenance',data.info.sha256+' · '+(data.info.bytes/1048576).toFixed(2)+' MiB · 内嵌 GLB');
 label('dims',data.info.bounds.size.map(fixed).join(' × ')+' m');label('tris',data.info.triangles.toLocaleString('en-US'));
 label('status',(catalog.fixture?'合成管线样本，非交付。':'原始导出文件已核对。')+' 拖动画布可检视真实结构；点击构件可读取该处距离。');if(perf.firstAssetReadyMs===null)perf.firstAssetReadyMs=performance.now();
 refreshInstance();dirty=true;renderer.render(scene,camera);readout();
}
function measuredPrimitive(o,instanceId){
 const world=o.matrixWorld.clone();if(Number.isInteger(instanceId)&&o.isInstancedMesh){const per=world.clone();o.getMatrixAt(instanceId,per);world.multiply(per);}
 const signature=world.elements.join(',');let m=primitiveBoundsCache.get(o);if(m&&m.signature===signature)return m.bounds;
 const g=o.geometry,pos=g.getAttribute('position'),index=g.index,indices=index?new Set(index.array):Array.from({length:pos.count},(_,i)=>i);
 const box=new Box3(),v=new Vector3();for(const i of indices){o.getVertexPosition(i,v);box.expandByPoint(v.applyMatrix4(world));}
 const bounds={min:arr(box.min),max:arr(box.max),size:arr(box.getSize(new Vector3()))};primitiveBoundsCache.set(o,{signature,bounds});return bounds;
}
function hitAt(pt){
 if(!ready||!group)return null;camera.updateMatrixWorld(true);raycaster.setFromCamera(uv.fromArray(pt),camera);raycaster.near=camera.near;raycaster.far=camera.far;
 const hit=raycaster.intersectObject(group,true).find(h=>h.object.isMesh);if(!hit)return null;const ancestry=[];for(let o=hit.object;o&&o!==group.parent;o=o.parent)ancestry.push(o.userData.name||o.name||'(unnamed)');const record={name:hit.object.name||'(unnamed mesh)',sourceNodePath:ancestry,hitMeshWorldAABB:measuredPrimitive(hit.object,hit.instanceId),isResearchMarker:!!markerRoot&&isMounted(hit.object),distance:+hit.distance.toFixed(6),point:arr(hit.point),faceIndex:hit.faceIndex,uv:hit.uv?arr(hit.uv):null};return record;
}
function readout(){
 if(!ready)return;const h=hitAt(mark.ndc);label('ray',mark.mode==='center'?'画面中心':'点击位置');label('mesh',h?h.name:'未命中几何');label('mesh-dims',h?h.hitMeshWorldAABB.size.map(fixed).join(' × ')+' m':'—');$('distance').replaceChildren(document.createTextNode(h?fixed(h.distance)+' ':'— '),Object.assign(document.createElement('small'),{textContent:'m'}));
}
function snapshot(){
 const d=asset?cache.get(asset.id):null;return {ready,error:fail,fixture:catalog?.fixture??null,mode:state,assetId:asset?.id,poseId:planned?.id,eye:camera?arr(camera.position):null,target:controls?arr(controls.target):null,up:camera?arr(camera.up):null,fovY:camera?.fov,near:camera?.near,far:camera?.far,aspect:camera?.aspect,displayCSS:frameSize,renderBuffer:renderer?[renderer.domElement.width,renderer.domElement.height]:null,pixelRatio:renderer?.getPixelRatio(),frame:sceneFrame,gpu:copy(devInfo),selected:copy(mark),hit:hitAt(mark.ndc),centerHit:hitAt([0,0]),installation:probeInstance(),asset:d?copy(d.info):null,light:{directionToSun:arr(sunDir),color:'#ffffff',intensity:sun?.intensity,worldLinearRGB:activeLight.worldRGB,worldStrength:activeLight.worldStrength,sourceSunAngularDiameterDeg:activeLight.sourceAngularDeg,sourceDiskApproximation:activeLight.approxCard?'fixed HDR disk projected from source card at inspection point':null,webGLShadowFilter:'fixed world-space PCF, not Cycles area shadow integration',shadow:copy(shadowAudit),toneMapping:'AgX',exposureEV:activeLight.exposureEV,shadowMapPx:shadowAudit.mapSizePx},draw:renderer?{calls:renderer.info.render.calls,triangles:renderer.info.render.triangles}:null};}
window.a5=Object.freeze({snapshot,hitAt,proof(flag){document.body.dataset.proof=String(!!flag);resize();dirty=true;},presets(){return catalog?copy(catalog.assets.map(a=>({id:a.id,poses:a.poses}))):[];}});
(async()=>{try{init();const r=await fetch('./catalog.json',{cache:'no-store'});if(!r.ok)throw Error('没有可用的本地样件目录');catalog=await r.json();
 for(const a of catalog.assets){const o=document.createElement('option');o.value=a.id;o.textContent=a.name;$('asset').appendChild(o);}await selectAsset(catalog.assets[0].id);}catch(e){failClosed(e);}})();
