/* Same scene, camera, originals, weather, quality steps and scale probes for Three WebGL2 and WebGPU.
 * No render loop, fetch, image overlay, custom post-process, CSS scene or synthesized fallback. */
import {rainFrame} from '../common/shared-fx.mjs';
import {bytesAt,inspectGLB,probeData} from './integrity.mjs';

const fixed=(x,d=5)=>Number(x.toFixed(d)),v3=(q)=>q.toArray().map(x=>fixed(x));
function rgb(T,v){if(v.length!==3||!v.every(Number.isFinite))throw Error('线性色值缺失');return new T.Color().setRGB(...v);}
function countAsset(T,root){
 const gs=new Set(),ms=new Set(),ts=new Set();let meshes=0,triangles=0,vertices=0;
 root.traverse(o=>{if(!o.isMesh)return;meshes++;const g=o.geometry;gs.add(g);
 const n=o.isInstancedMesh?o.count:1;triangles+=n*(g.index?g.index.count:g.attributes.position.count)/3;vertices+=g.attributes.position.count*n;
 for(const m of Array.isArray(o.material)?o.material:[o.material]){ms.add(m);for(const x of Object.values(m))if(x?.isTexture)ts.add(x);}});
 root.updateWorldMatrix(true,true);const b=new T.Box3().setFromObject(root,true);
 return {meshes,geometryCount:gs.size,materialCount:ms.size,textureCount:ts.size,sourceTriangles:triangles,vertices,bounds:{min:v3(b.min),max:v3(b.max)}};
}
function materialBindings(mesh){
 const list=Array.isArray(mesh.material)?mesh.material:[mesh.material];
 return list.map(m=>({material:m,textures:Object.entries(m).filter(([,v])=>v?.isTexture)}));
}
function sameBindings(mesh,expected){
 const list=Array.isArray(mesh.material)?mesh.material:[mesh.material];
 if(list.length!==expected.length)return false;
 return list.every((m,i)=>{
  const e=expected[i];return m===e.material&&e.textures.every(([k,v])=>m[k]===v)&&
   Object.values(m).filter(v=>v?.isTexture).length===e.textures.length;
 });
}
function connectedVisibility(o,root){
 for(let q=o;q;q=q.parent){if(!q.visible)return false;if(q===root)return true;}
 return false;
}
function collectNear(o,scene){const g=o.geometry;return {geometry:g,position:g.getAttribute('position'),index:g.index,
 vertices:g.getAttribute('position')?.count,indices:g.index?.count||0,materials:materialBindings(o),visible:connectedVisibility(o,scene)};}
function gltfCull(o,isCity){
 let flag=null;for(let q=o;q&&!flag;q=q.parent)flag=q.userData?.a6Shadow||null;
 const mats=Array.isArray(o.material)?o.material:[o.material];
 const glow=mats.some(m=>m.emissive&&(m.emissive.r+m.emissive.g+m.emissive.b)*(m.emissiveIntensity??1)>.0001);
 const trans=mats.some(m=>m.transparent||m.transmission>0);
 if(!flag&&isCity)throw Error('场景实体缺少共用投影标记：'+o.name);
 if(!flag)flag=glow||trans?'receive':'both';
 if(!['both','receive','none','cast'].includes(flag))throw Error('未知投影设置：'+flag);
 o.castShadow=flag==='both'||flag==='cast';o.receiveShadow=flag==='both'||flag==='receive';
 return flag;
}
const disposeShadow=sh=>{sh.map?.dispose();sh.map=null;if(sh.mapPass){sh.mapPass.dispose();sh.mapPass=null;}};
export function configureThreeRenderer(renderer,T,fixture){
 renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.NoToneMapping;renderer.toneMappingExposure=1;
 renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFShadowMap;
}
export async function buildThreeScene({T,fixture,resources,parseGLB}){
 const zero=performance.now(),scene=new T.Scene(),camera=new T.PerspectiveCamera(50,1.6,.1,2400);
 const timing=[],assets=[],pins=[],required=[fixture.scene,...fixture.assets],realAssets=new Map(),protectedRefs=[],farSets=new Map();
 let finalLevel=-1,t=0,frameCount=0,nodeCount=0,lastPose=null,lastSize=null,probeMainDraws=0,probeMainInstances=0;
 const w=fixture.weather,l=fixture.lights,env=fixture.environment,shadow=fixture.shadow||fixture.lights.shadow;
 if(!w?.rain||!l?.directional||!env?.faces||!shadow||!fixture.probe)throw Error('公共场景、光照或天气合同不完整');
 scene.background=rgb(T,w.skyLinear);scene.fog=new T.Fog(rgb(T,w.fog.colorLinear),w.fog.near,w.fog.far);
 const envKeys=['px','nx','py','ny','pz','nz'];if(env.faces.length!==6||env.faces.some((f,i)=>f.axis!==envKeys[i]))throw Error('环境反射立方体方向不一致');
 const images=[];
 for(const f of env.faces){
  const raw=bytesAt(resources,f.url);const bmp=await createImageBitmap(new Blob([raw]),{premultiplyAlpha:'none',colorSpaceConversion:'none',imageOrientation:'from-image'});
  if(bmp.width!==128||bmp.height!==128)throw Error('环境反射未按约定提供六张128像素面');
  images.push(bmp);
 }
 const sky=new T.CubeTexture(images);sky.name='A6 fixed rain-night reflection probe';sky.colorSpace=T.SRGBColorSpace;sky.needsUpdate=true;scene.environment=sky;scene.environmentIntensity=env.intensity;
 const sun=new T.DirectionalLight(rgb(T,l.directional.colorLinear),l.directional.intensity),hemi=new T.HemisphereLight(rgb(T,l.hemisphere.skyLinear),rgb(T,l.hemisphere.groundLinear),l.hemisphere.intensity);
 sun.name='A6 common moon directional';hemi.name='A6 common hemisphere';const sourceDir=new T.Vector3().fromArray(l.directional.toLight).normalize();
 const ss=shadow.directional||shadow;sun.target.position.fromArray(ss.center);sun.position.copy(sun.target.position).addScaledVector(sourceDir,ss.lightDistance);
 sun.castShadow=true;const sh=sun.shadow,sc=sh.camera;
 sc.left=-ss.extent;sc.right=ss.extent;sc.top=ss.extent;sc.bottom=-ss.extent;sc.near=ss.near;sc.far=ss.far;sc.updateProjectionMatrix();
 sh.bias=ss.bias??-.00035;sh.normalBias=ss.normalBias??.025;sh.radius=1;sh.autoUpdate=true;scene.add(sun,sun.target,hemi);
 const points=l.points.map((s,i)=>{const q=new T.PointLight(rgb(T,s.colorLinear),s.intensity,s.range,2);q.position.fromArray(s.position);q.name=s.id||'A6 Point '+i;q.castShadow=false;scene.add(q);return q;});
 const allG=new Set(),allM=new Set(),allT=new Set();let water=null;
 for(const item of required){
  const stamp=performance.now(),raw=bytesAt(resources,item.url),receipt=inspectGLB(raw),g=await parseGLB(raw),root=g.scene;
  const isCity=item===fixture.scene,ident=item.id||(isCity?'A6-COMMON-SCENE':null);if(!ident||!root)throw Error('缺少真实三维层级：'+item.url);
  const holder=new T.Group();holder.name=ident;holder.userData.asset_id=ident;holder.add(root);
  if(item.position)holder.position.fromArray(item.position);if(item.rotation)holder.quaternion.fromArray(item.rotation);if(item.scale)holder.scale.fromArray(item.scale);
  scene.add(holder);holder.updateWorldMatrix(true,true);let flags={both:0,cast:0,receive:0,none:0};
  root.traverse(o=>{
   const name=o.userData.name||o.name;
   if(isCity){
    if(name==='A6_WATER_SURFACE')water=o;
    if(/^A6_FAR_DECOR_[0-3]$/.test(name)){if(farSets.has(name))throw Error('公共远景组重复：'+name);farSets.set(name,o);}
   }
   if(!o.isMesh)return;flags[gltfCull(o,isCity)]++;
   allG.add(o.geometry);const mats=Array.isArray(o.material)?o.material:[o.material];for(const m of mats){allM.add(m);for(const x of Object.values(m))if(x?.isTexture)allT.add(x);}
   protectedRefs.push({mesh:o,ref:collectNear(o,scene)});});
  const stats=countAsset(T,holder);assets.push({id:ident,url:item.url,sha256:item.sha256,position:v3(holder.position),worldRotation:holder.quaternion.toArray().map(x=>fixed(x)),scale:v3(holder.scale),gltf:receipt,shadowParts:flags,...stats});
  pins.push(item.sha256);realAssets.set(ident,holder);timing.push({id:ident,decodeMs:fixed(performance.now()-stamp,3)});
 }
 if(!water)throw Error('没有读到原场景水面节点 A6_WATER_SURFACE（拒绝创建替代平面）。');
 if(farSets.size!==4||[...farSets.values()].some(o=>!connectedVisibility(o,scene)))throw Error('共同场景未提供四个实际可绘制远景组。');
 const floats=probeData(bytesAt(resources,fixture.probe.url),fixture.probe),pm=fixture.probe.material||fixture.probe,pg=new T.OctahedronGeometry(1,0);
 const probeMat=new T.MeshStandardMaterial({color:rgb(T,pm.colorLinear||[.18,.44,.46]),emissive:rgb(T,pm.emissiveLinear||[.018,.052,.053]),metalness:pm.metalness??.22,roughness:pm.roughness??.48});
 const cloud=new T.InstancedMesh(pg,probeMat,fixture.probe.count),m4=new T.Matrix4();cloud.name='10k lightweight octahedron probes';cloud.castShadow=false;cloud.receiveShadow=true;
 for(let i=0;i<fixture.probe.count;i++){const a=4*i,r=floats[a+3];m4.makeScale(r,r,r);m4.setPosition(floats[a],floats[a+1],floats[a+2]);cloud.setMatrixAt(i,m4);}
 cloud.instanceMatrix.needsUpdate=true;cloud.computeBoundingSphere();cloud.computeBoundingBox();cloud.count=fixture.probe.count;scene.add(cloud);
 // Main-camera render callbacks count the submitted instanced draw, not individual
 // visible probes: the engine culls this mesh as a batch and the GPU can clip triangles.
 cloud.onBeforeRender=(_renderer,renderScene,renderCamera)=>{
  if(renderScene===scene&&renderCamera===camera){probeMainDraws++;probeMainInstances+=cloud.count;}
 };
 const wr=w.rain,ra=new Float32Array(wr.maxCount*6),rg=new T.BufferGeometry(),rm=new T.LineBasicMaterial({color:rgb(T,wr.colorLinear),opacity:wr.opacity,transparent:true,depthWrite:false,depthTest:true,linewidth:1});
 const attr=new T.BufferAttribute(ra,3).setUsage(T.DynamicDrawUsage);rg.setAttribute('position',attr);rg.setDrawRange(0,0);
 const rains=new T.LineSegments(rg,rm);rains.name='A6 deterministic rain';rains.renderOrder=2;rains.frustumCulled=false;rains.castShadow=false;rains.receiveShadow=false;scene.add(rains);
 const levelRows=fixture.quality.levels;let quality=null;
 function setQuality(n){
  if(!Number.isInteger(n)||n<0||n>3)throw Error('不支持这个公共质量档：'+n);
  if(finalLevel===n)return;const q=levelRows.find(q=>q.level===n);if(!q)throw Error('未提供质量档：'+n);
  if(q.farSetCount!==4||q.reflectionSize!==128)throw Error('公共对照的远景块或反射图尺寸已变动');
  if(q.rainCount>wr.maxCount||q.pointLightCount>points.length)throw Error('公共负载计数不合理');
  if(sh.mapSize.x!==q.shadowMapSize){disposeShadow(sh);sh.mapSize.set(q.shadowMapSize,q.shadowMapSize);sh.needsUpdate=true;}
  points.forEach((p,i)=>p.visible=i<q.pointLightCount);rg.setDrawRange(0,q.rainCount*2);quality=q;finalLevel=n;
 }
 setQuality(0);
 function update(p,o){
  if(o.qualityLevel!==finalLevel)setQuality(o.qualityLevel);
  if(!fixture.probe.counts.includes(o.nodeCount))throw Error('运行必须使用公共负载档');
  cloud.count=o.nodeCount;nodeCount=o.nodeCount;probeMainDraws=0;probeMainInstances=0;lastSize=[o.width,o.height];
  camera.position.fromArray(p.eye);camera.up.fromArray(p.up||[0,1,0]);camera.lookAt(p.target[0],p.target[1],p.target[2]);
  const ar=o.width/o.height;if(camera.fov!==p.fovY||camera.aspect!==ar||camera.near!==p.near||camera.far!==p.far){camera.fov=p.fovY;camera.aspect=ar;camera.near=p.near;camera.far=p.far;camera.updateProjectionMatrix();}
  camera.updateMatrixWorld(true);t=o.timeSec;rainFrame(quality.rainCount,t,p.eye,ra);attr.clearUpdateRanges();attr.addUpdateRange(0,quality.rainCount*6);attr.needsUpdate=true;frameCount++;lastPose=p;
 }
 const ray=new T.Raycaster(),uv=new T.Vector2();
 function pick(arg,y){let nx,ny;if(Array.isArray(arg)){[nx,ny]=arg;}else if(typeof arg==='object'&&arg){nx=arg.x??arg.ndcX;ny=arg.y??arg.ndcY;}else{nx=arg;ny=y;}
  if(!Number.isFinite(nx)||!Number.isFinite(ny))return null;ray.setFromCamera(uv.set(nx,ny),camera);const h=ray.intersectObjects([...realAssets.values()],true).find(x=>x.object.isMesh);if(!h)return null;let who=h.object;for(;who.parent&&!who.userData.asset_id;who=who.parent);return {id:who.userData.asset_id||null,mesh:h.object.userData.name||h.object.name,point:v3(h.point),distance:fixed(h.distance),kind:'actual-triangle',ignoresDecorativeScaleProbe:true};}
 function protection(){
  const geometryOK=protectedRefs.every(({mesh,ref})=>{const g=mesh.geometry;return g===ref.geometry&&
   g.getAttribute('position')===ref.position&&g.index===ref.index&&g.getAttribute('position')?.count===ref.vertices&&(g.index?.count||0)===ref.indices;});
  const materialOK=protectedRefs.every(({mesh,ref})=>sameBindings(mesh,ref.materials));
  const visibleOK=protectedRefs.every(({mesh,ref})=>connectedVisibility(mesh,scene)===ref.visible);
  const visibleFarSets=[...farSets].filter(([,o])=>connectedVisibility(o,scene)).map(([name])=>name);
  return {fullGeometryIdentityAndCountsUnchanged:geometryOK,sourceDigests:pins,allFourFarSets:visibleFarSets.length,
   actualFarGroupNames:visibleFarSets,terrainAndNearMaterialsNotSwapped:materialOK,sourceMeshVisibilityUnchanged:visibleOK,
   waterMesh:water.userData.name||water.name,sourceMeshPrimitives:protectedRefs.length,probePrefix:nodeCount,
   probeTriangleCount:nodeCount*8,reflectionFaces128:images.every(b=>b.width===128&&b.height===128),
   renderScaleUnchanged:lastSize?lastSize[0]===2560&&lastSize[1]===1600:null};}
 function info(){return {formats:{scene:'embedded GLB 2.0',probe:'indexed by input prefix; implementation uses one in-memory 8-triangle instanced base',weatherSeed:w.seed,cubeAxes:envKeys},assets,assetDecodeTimings:timing,
  timeSinceConstructionMs:fixed(performance.now()-zero,2),materialCount:allM.size+2,meshCount:protectedRefs.length+1,sourceGeometries:allG.size,originalTextureObjects:allT.size,frameCount,timeSec:t,lastPoseId:lastPose?.id||null,
  nodeCount,qualityLevel:finalLevel,
  scaleProbe:{logicalNodePrefix:nodeCount,allocatedInstances:fixture.probe.count,observedMainCameraDraws:probeMainDraws,
   instancesAcrossThoseDraws:probeMainInstances,trianglesAcrossThoseDraws:probeMainInstances*8,
   note:'Observed main-camera mesh draw hook; not per-node visibility, GPU timing or pixel coverage.'},
  actualSettings:{sunDirection:v3(sourceDir),sunIntensity:sun.intensity,skyIntensity:hemi.intensity,pointLightCount:points.filter(s=>s.visible).length,shadowMapSize:sh.mapSize.x,shadowRadius:sh.radius,shadowBias:sh.bias,shadowNormalBiasM:sh.normalBias,shadowKernel:'Three r187 native 5 Vogel-disk comparison taps; not literal square 3x3',reflectionSize:128,environmentIntensity:scene.environmentIntensity,rainCount:quality.rainCount,farSetCount:quality.farSetCount,colorOut:'sRGB',tone:'None',exposureEV:0},protection:protection()};}
 function dispose(){disposeShadow(sh);for(const m of allM)m.dispose();for(const g of allG)g.dispose();for(const tex of allT)tex.dispose();sky.dispose();for(const b of images)b.close();probeMat.dispose();pg.dispose();cloud.dispose();rg.dispose();rm.dispose();}
 return {scene,camera,update,setQuality,info,pick,dispose};
}
