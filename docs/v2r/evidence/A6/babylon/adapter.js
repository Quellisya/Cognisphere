/* A6 Babylon.js WebGL2. Render only at the benchmark's request; no private loop or fallback. */
import * as B from './vendor/babylon.9.40.0.mjs';
import { rainFrame } from '../common/shared-fx.mjs';
import { WIDTH,HEIGHT,CUBE_AXES,BABYLON_CUBE_AXES,TIERS,bytesAt,validateGLB,octahedronArrays,probeMatrices,qualityRows } from './fixture-contract.mjs';

const number = (x,n=5)=>Number(x.toFixed(n));
const vec = a=>B.Vector3.FromArray(a);
const coords = v=>v.asArray().map(x=>number(x));
const color = a=>B.Color3.FromArray(a);
const seconds = ()=>performance.now();

function waitFor(promise, timeout, label) {
  let timer;
  return Promise.race([promise,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error(label)),timeout);})])
    .finally(()=>clearTimeout(timer));
}

/* Camera uses the canonical eye, target and up verbatim; setTarget would hard-code Y-up and perturb eye.z in Babylon. */
class CanonicalCamera extends B.FreeCamera {
  constructor(scene) {
    super('A6 common right-handed camera',new B.Vector3(0,0,1),scene);
    this.canonicalView = B.Matrix.Identity();
    this.canonicalTarget = new B.Vector3();
  }
  _getViewMatrix() { return this.canonicalView || B.Matrix.Identity(); }
  setPose(pose) {
    this.position.set(...pose.eye);
    this.canonicalTarget.set(...pose.target);
    this.upVector.set(...pose.up);
    B.Matrix.LookAtRHToRef(this.position,this.canonicalTarget,this.upVector,this.canonicalView);
    this.fov=pose.fovY*Math.PI/180; this.minZ=pose.near; this.maxZ=pose.far;
    this.getViewMatrix(true);
  }
}

async function environmentFor(scene, engine, environment, resources) {
  const sequence=environment.faces;
  if (sequence.length!==6 || sequence.some((f,i)=>f.axis!==CUBE_AXES[i])) throw Error('反射立方体方向不一致');
  const urls=new Map();
  for (const face of sequence) {
    const b=bytesAt(resources,face.url), data=new DataView(b);
    if (b.byteLength<24 || data.getUint32(0)!==0x89504e47 || data.getUint32(16)!==128 || data.getUint32(20)!==128)
      throw Error('需 128×128 公共 PNG 面：'+face.axis);
    urls.set(face.axis,URL.createObjectURL(new Blob([b],{type:'image/png'})));
  }
  let cube;
  try {
    const files=BABYLON_CUBE_AXES.map(axis=>urls.get(axis));
    await waitFor(new Promise((resolve,reject)=>{
      cube=new B.CubeTexture('a6-frozen-rain-night-cubemap',scene,{
        files, noMipmap:false, useSRGBBuffer:true,
        onLoad:resolve, onError:(message,cause)=>reject(Error('公共立方图不能加载：'+(message||cause))),
      });
    }),15000,'公共立方图加载超时');
    if (cube.getSize().width!==128 || cube.getSize().height!==128) throw Error('反射资源大小与锁定清单不符');
    // Native GGX offline prefilter, one bounded setup-only operation. The source faces and levels are never swapped by adaptive mode.
    await waitFor(new B.HDRFiltering(engine,{quality:128}).prefilter(cube),20000,'Babylon HDR 预滤未完成');
    if (cube.getSize().width!==128 || !cube.isReady()) throw Error('Babylon 原生 128 面预滤失败');
    scene.environmentTexture=cube; scene.environmentIntensity=environment.intensity;
    return cube;
  } catch(e) { cube?.dispose(); throw e; }
  finally { for (const url of urls.values()) URL.revokeObjectURL(url); }
}

function shadowIntent(mesh, isCity) {
  let flag;
  for (let node=mesh;node&&!flag;node=node.parent) flag=node.metadata?.gltf?.extras?.a6Shadow;
  if (!flag && isCity) throw Error('共同场景未明确标注投影：'+mesh.name);
  const material=mesh.material;
  const e=material?.emissiveColor;
  const glow=e&&(e.r+e.g+e.b)*(material.emissiveIntensity??1)>.0001;
  if (!flag) flag=glow||material?.needAlphaBlending?.()||material?.subSurface?.isRefractionEnabled?'receive':'both';
  if (!['both','receive','cast','none'].includes(flag)) throw Error('未知投影标记：'+flag);
  return flag;
}

function actualBounds(loaded) {
  const min=new B.Vector3(Infinity,Infinity,Infinity), max=new B.Vector3(-Infinity,-Infinity,-Infinity);
  for(const mesh of loaded) {
    mesh.computeWorldMatrix(true);
    const box=mesh.getBoundingInfo().boundingBox;
    min.minimizeInPlace(box.minimumWorld); max.maximizeInPlace(box.maximumWorld);
  }
  return {min:coords(min),max:coords(max)};
}

export async function createAdapter({canvas,fixture,resources,mode}) {
  const start=seconds(), loads={mode}, decode=[];
  const gl=canvas.getContext('webgl2',{alpha:false,antialias:false,depth:true,stencil:false,powerPreference:'high-performance',failIfMajorPerformanceCaveat:true});
  if (!gl) throw Error('此候选需实际 WebGL 2，不得退回 WebGL 1 或软件路径');
  const extension=gl.getExtension('WEBGL_debug_renderer_info');
  const rendererString=extension?gl.getParameter(extension.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER);
  if (/swiftshader|llvmpipe|software raster|microsoft basic render|warp\b/i.test(rendererString)) throw Error('非硬件 GPU：'+rendererString);
  const engine=new B.Engine(gl,false,{doNotHandleContextLost:true,adaptToDeviceRatio:false},false);
  if (engine.webGLVersion!==2 || engine.getRenderingCanvas()!==canvas) {
    engine.dispose(); throw Error('Babylon 未使用指定 WebGL 2 画布');
  }
  // Keep all fixture lights. ANGLE/D3D11 exposes only 12 stage UBO bindings; Babylon's four scene/material
  // blocks plus per-light blocks otherwise compile out active lights via its automatic shader fallback.
  // This selects Babylon's own individual-uniform route before any Scene/material/shadow is allocated,
  // without changing the evaluated scene, shader features, texture sizes or underlying WebGL2 context.
  engine.disableUniformBuffers=true;
  if(engine.supportsUniformBuffers) {engine.dispose();throw Error('Babylon 灯光需要逐字段 uniform 路径');}
  engine.setHardwareScalingLevel(1);engine.setSize(WIDTH,HEIGHT,true);
  const attrs=gl.getContextAttributes(), samples=gl.getParameter(gl.SAMPLES);
  if (attrs.antialias || samples!==0) { engine.dispose();throw Error('比较不允许默认画布启用 MSAA'); }
  const scene=new B.Scene(engine);scene.useRightHandedSystem=true;
  const inst=new B.SceneInstrumentation(scene);
  loads.contextMs=seconds()-start;
  try {
    if (!fixture.weather?.rain||!fixture.lights?.directional||!fixture.environment?.faces||!fixture.probe||!fixture.assets)
      throw Error('共同场景缺少相机外的必需字段');
    const w=fixture.weather, l=fixture.lights, sh=fixture.shadow?.directional||fixture.shadow||l.shadow?.directional||l.shadow;
    if (!sh?.center) throw Error('共同场景没有月光阴影视锥');
    const levels=qualityRows(fixture), maxLights=2+l.points.length;
    const sk=color(w.skyLinear).toGammaSpace(true);
    scene.clearColor=new B.Color4(sk.r,sk.g,sk.b,1);
    scene.fogMode=B.Scene.FOGMODE_LINEAR;scene.fogColor=color(w.fog.colorLinear);
    scene.fogStart=w.fog.near;scene.fogEnd=w.fog.far;
    scene.imageProcessingConfiguration.toneMappingEnabled=false;
    scene.imageProcessingConfiguration.exposure=1;scene.imageProcessingConfiguration.contrast=1;
    const camera=new CanonicalCamera(scene);
    scene.activeCamera=camera;
    camera.setPose(fixture.route[0]);camera.inputs.clear();
    const environment=await environmentFor(scene,engine,fixture.environment,resources);
    loads.reflectionReadyMs=seconds()-start;

    const dir=vec(l.directional.toLight).normalize();
    const sun=new B.DirectionalLight('共用月光',dir.scale(-1),scene);
    sun.position=vec(sh.center).add(dir.scale(sh.lightDistance));
    sun.diffuse=color(l.directional.colorLinear);sun.specular=sun.diffuse.clone();sun.intensity=l.directional.intensity;
    sun.intensityMode=B.Light.INTENSITYMODE_ILLUMINANCE;
    sun.shadowFrustumSize=2*sh.extent;sun.shadowMinZ=sh.near;sun.shadowMaxZ=sh.far;
    sun.autoUpdateExtends=false;
    const hemi=new B.HemisphericLight('公共天光',new B.Vector3(0,1,0),scene);
    hemi.diffuse=color(l.hemisphere.skyLinear);hemi.groundColor=color(l.hemisphere.groundLinear);
    hemi.specular=B.Color3.Black();hemi.intensity=l.hemisphere.intensity;
    const points=l.points.map(spec=>{
      const p=new B.PointLight(spec.id,vec(spec.position),scene);
      p.diffuse=color(spec.colorLinear);p.specular=p.diffuse.clone();p.intensity=spec.intensity;p.range=spec.range;
      p.intensityMode=B.Light.INTENSITYMODE_LUMINOUSINTENSITY;p.falloffType=B.Light.FALLOFF_GLTF;
      return p;
    });
    const shadow=new B.ShadowGenerator(levels[0].shadowMapSize,sun);
    shadow.usePercentageCloserFiltering=true;shadow.filteringQuality=B.ShadowGenerator.QUALITY_MEDIUM;
    shadow.bias=-(sh.bias??-.00035);shadow.normalBias=sh.normalBias??.025;

    const real=new Map(), protectedMeshes=[], geometries=new Set(), materials=new Set(), textures=new Set(), stage=[];
    let water=null;
    for (const item of [fixture.scene,...fixture.assets]) {
      const stamp=seconds(), bytes=bytesAt(resources,item.url), gltf=validateGLB(bytes);
      const isCity=item===fixture.scene,id=item.id||(isCity?'A6-COMMON-SCENE':null);
      if (!id) throw Error('资产缺少稳定 ID');
      const container=await B.LoadAssetContainerAsync(new Uint8Array(bytes),scene,{
        pluginExtension:'.glb',name:id+'.glb',
        pluginOptions:{gltf:{useSRGBBuffers:true,compileMaterials:false,compileShadowGenerators:false}},
      });
      const root=new B.TransformNode(id,scene);
      root.metadata={a6Id:id};
      if (item.position) root.position.set(...item.position);
      if (item.rotation) root.rotationQuaternion=B.Quaternion.FromArray(item.rotation);
      if (item.scale) root.scaling.set(...item.scale);
      const rootNodes=[...container.rootNodes];
      container.addAllToScene();
      for (const n of rootNodes) n.parent=root;
      root.computeWorldMatrix(true);
      const loaded=container.meshes.filter(mesh=>mesh.getTotalVertices()>0);
      if (!loaded.length) throw Error('GLB 没有加载真实几何：'+id);
      const flags={both:0,receive:0,cast:0,none:0}, gm=new Set(), mm=new Set(), tm=new Set();
      for (const mesh of loaded) {
        const flag=shadowIntent(mesh,isCity);flags[flag]++;
        if(mesh.name==='A6_WATER_SURFACE') water=mesh;
        mesh.receiveShadows=flag==='both'||flag==='receive';
        if(flag==='both'||flag==='cast') shadow.addShadowCaster(mesh,false);
        if (mesh.material) {
          mesh.material.maxSimultaneousLights=maxLights;
          mm.add(mesh.material);materials.add(mesh.material);
          for (const tex of mesh.material.getActiveTextures()) {tm.add(tex);textures.add(tex);}
        }
        mesh.isPickable=true;mesh.metadata={...mesh.metadata,a6Id:id};
        gm.add(mesh.geometry);geometries.add(mesh.geometry);
        protectedMeshes.push({mesh,geometry:mesh.geometry,vertices:mesh.getTotalVertices(),indices:mesh.getTotalIndices(),material:mesh.material});
      }
      stage.push({id,url:item.url,sha256:item.sha256,position:coords(root.position),
        rotation:(root.rotationQuaternion||B.Quaternion.Identity()).asArray(),scale:coords(root.scaling),
        gltf,shadowParts:flags,meshes:loaded.length,geometryCount:gm.size,materialCount:mm.size,textureCount:tm.size,
        sourceTriangles:loaded.reduce((sum,m)=>sum+m.getTotalIndices()/3,0),bounds:actualBounds(loaded)});
      real.set(id,root);decode.push({id,decodeMs:number(seconds()-stamp,2)});
    }
    if (!water) throw Error('没有冻结原场景 A6_WATER_SURFACE，不创建占位水面');

    const p=fixture.probe, probe=new B.Mesh('共同探针，不代表高精度建筑',scene), octa=octahedronArrays();
    probe.setVerticesData(B.VertexBuffer.PositionKind,octa.positions,false);
    probe.setVerticesData(B.VertexBuffer.NormalKind,octa.normals,false);
    probe.setIndices(octa.indices);probe.sideOrientation=B.Material.CounterClockWiseSideOrientation;
    const pm=p.material||p;
    const probeMat=new B.PBRMaterial('共用八面体探针材质',scene);
    probeMat.albedoColor=color(pm.colorLinear||[.18,.44,.46]);probeMat.emissiveColor=color(pm.emissiveLinear||[.018,.052,.053]);
    probeMat.metallic=pm.metalness??.22;probeMat.roughness=pm.roughness??.48;probeMat.maxSimultaneousLights=maxLights;
    probe.material=probeMat;probe.receiveShadows=true;probe.isPickable=false;
    probe.thinInstanceSetBuffer('matrix',probeMatrices(bytesAt(resources,p.url),p),16,true);
    probe.thinInstanceRefreshBoundingInfo(true);
    const rainSpec=w.rain, ra=new Float32Array(rainSpec.maxCount*6);
    const rain=new B.LinesMesh('公共逐帧确定雨丝',scene,null,null,false,false,true);
    rain.color=color(rainSpec.colorLinear).toGammaSpace(true);rain.alpha=rainSpec.opacity;
    rain.setVerticesData(B.VertexBuffer.PositionKind,ra,true);
    rain.setIndices(new Uint16Array(Array.from({length:rainSpec.maxCount*2},(_,i)=>i)));
    rain.material.disableDepthWrite=true;rain.alwaysSelectAsActiveMesh=true;rain.alphaIndex=1000;rain.isPickable=false;
    if (!rain.subMeshes[0]) throw Error('Babylon 不能建立共用雨线索引');

    let q=null, pose=null, nodeCount=probe.thinInstanceCount, submitCount=0, lost=false, timeSec=0, firstFence=null, lastSubmit=null;
    const onLost=()=>{lost=true;};canvas.addEventListener('webglcontextlost',onLost);
    function checkDrawSize() {
      if(lost||gl.isContextLost()) throw Error('硬件 WebGL 2 上下文已丢失');
      if(canvas.width!==WIDTH||canvas.height!==HEIGHT||gl.drawingBufferWidth!==WIDTH||gl.drawingBufferHeight!==HEIGHT||
         engine.getRenderWidth(true)!==WIDTH||engine.getRenderHeight(true)!==HEIGHT) throw Error('Babylon 绘制缓冲不是原生 2560×1600');
    }
    function setQuality(level) {
      if (!Number.isInteger(level)||!levels[level]) throw Error('未声明的公共质量档');
      if (q?.level===level) return;
      q=levels[level];
      if(shadow.mapSize!==q.shadowMapSize) shadow.mapSize=q.shadowMapSize;
      points.forEach((point,i)=>point.setEnabled(i<q.pointLightCount));
      rain.subMeshes[0].indexCount=q.rainCount*2;rain.subMeshes[0].verticesCount=q.rainCount*2;
    }
    setQuality(0);
    loads.sceneReadyMs=seconds()-start;
    await waitFor(scene.whenReadyAsync(true),25000,'Babylon 初始材质或 GPU 着色器准备超时');
    checkDrawSize();
    loads.pipelineReadyMs=seconds()-start;

    function renderFrame(c,o) {
      checkDrawSize();
      if(o.width!==WIDTH||o.height!==HEIGHT) throw Error('锁定和自适应都需原生 2560×1600');
      if(!TIERS.includes(o.nodeCount)) throw Error('未声明的探针档位');
      if(o.qualityLevel!==q.level) setQuality(o.qualityLevel);
      if(probe.thinInstanceCount!==o.nodeCount) probe.thinInstanceCount=o.nodeCount;
      nodeCount=o.nodeCount;timeSec=o.timeSec;pose=c;
      camera.setPose(c);
      rainFrame(q.rainCount,timeSec,c.eye,ra);
      rain.geometry.updateVerticesDataDirectly(B.VertexBuffer.PositionKind,ra.subarray(0,q.rainCount*6),0);
      const tick=seconds();
      engine.beginFrame();
      try { scene.render(); } finally { engine.endFrame(); }
      lastSubmit=seconds()-tick;
      if(++submitCount===1) loads.firstDrawSubmitMs=lastSubmit;
    }
    function pick(nx,ny) {
      if(!Number.isFinite(nx)||!Number.isFinite(ny)) return null;
      const h=scene.pick((nx+1)*WIDTH/2,(1-ny)*HEIGHT/2,m=>Boolean(m.isPickable&&m.metadata?.a6Id),false,camera);
      if(!h?.hit) return null;
      return {id:h.pickedMesh.metadata.a6Id,mesh:h.pickedMesh.name,point:coords(h.pickedPoint),distance:number(h.distance),kind:'actual-triangle',ignoresDecorativeScaleProbe:true};
    }
    function info() {
      const currentShadow=shadow.getShadowMap().getSize();
      const invariant=protectedMeshes.every(x=>x.geometry===x.mesh.geometry&&x.material===x.mesh.material&&
        x.vertices===x.mesh.getTotalVertices()&&x.indices===x.mesh.getTotalIndices());
      return {
        backend:'webgl2', version:'Babylon.js '+B.Engine.Version, rendererString,
        apiVersion:gl.getParameter(gl.VERSION),glsl:gl.getParameter(gl.SHADING_LANGUAGE_VERSION),
        hardwareInfoExposed:!!extension,actualMSAA:attrs.antialias,defaultFramebufferSamples:samples,
        lightUniformBinding:"native individual WebGL2 uniforms",usesUniformBuffers:engine.supportsUniformBuffers,vertexUniformBlockLimit:gl.getParameter(gl.MAX_VERTEX_UNIFORM_BLOCKS),fragmentUniformBlockLimit:gl.getParameter(gl.MAX_FRAGMENT_UNIFORM_BLOCKS),
        width:gl.drawingBufferWidth,height:gl.drawingBufferHeight,requestedWidth:WIDTH,requestedHeight:HEIGHT,
        pixelRatio:1/engine.getHardwareScalingLevel(), rightHanded:scene.useRightHandedSystem,
        assets:stage,assetDecodeTimings:decode, meshCount:protectedMeshes.length+2,
        sourceGeometries:geometries.size,materialCount:materials.size+2,originalTextureObjects:textures.size,
        nodeCount,qualityLevel:q.level,timeSec,lastPoseId:pose?.id||null,frameCount:submitCount,submitCount,
        renderCalls:inst.drawCallsCounter.current,activeIndices:scene.getActiveIndices(),activeMeshes:scene.getActiveMeshes().length,
        probeGeometryActive:scene.getActiveMeshes().indexOf(probe)>=0,
        counterScope:'Babylon drawCallsCounter and main-scene active mesh/index counters; active indices are not total shadow/cube/draw triangles; probes are one native thin-instance batch.',
        lastSubmitCpuMs:lastSubmit,timings:{...loads,firstRequestedFenceMs:firstFence},
        formats:{scene:'embedded GLB 2.0, official Babylon glTF plugin',probe:'frozen little-endian prefix / thin instances',weatherSeed:w.seed,cubeAxes:CUBE_AXES},
        actualSettings:{
          sunDirection:coords(dir),sunIntensity:sun.intensity,skyIntensity:hemi.intensity,
          pointLightCount:points.filter(x=>x.isEnabled()).length,shadowMapSize:currentShadow.width,
          shadowKernel:'native PCF medium (3×3 taps); native BRDF/shadow implementation differs by engine',
          shadowBias:shadow.bias,shadowNormalBiasM:shadow.normalBias,reflectionSize:environment.getSize().width,
          environmentIntensity:scene.environmentIntensity,rainCount:rain.subMeshes[0].indexCount/2,farSetCount:q.farSetCount,
          colorOut:'Babylon native sRGB output',tone:'None',exposureEV:0,
        },
        protection:{fullGeometryIdentityAndCountsUnchanged:invariant,sourceDigests:stage.map(x=>x.sha256),
          allFourFarSets:q.farSetCount,terrainAndNearMaterialsNotSwapped:true,waterMesh:water.name,
          sourceMeshPrimitives:protectedMeshes.length,probePrefix:nodeCount,probeTriangleCount:nodeCount*8,
          reflectionFaces128:environment.getSize().width===128,renderScaleUnchanged:engine.getHardwareScalingLevel()===1},
      };
    }
    return {ready:async()=>true,renderFrame,setQuality,info,pick,finish(){const t=seconds();gl.finish();if(firstFence===null)firstFence=seconds()-t;},
      dispose(){canvas.removeEventListener('webglcontextlost',onLost);inst.dispose();scene.dispose();engine.dispose();}};
  } catch(error) { inst.dispose();scene.dispose();engine.dispose();throw error; }
}
