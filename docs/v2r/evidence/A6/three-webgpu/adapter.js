/* The shared harness alone owns RAF and timing; this adapter submits exactly one scene frame. */
import * as T from './vendor/three-webgpu.r187.mjs';
import {buildThreeScene,configureThreeRenderer} from '../three-webgl/three-scene.js';
import {acquireNative,inspectGLB,must,describeDraw,observeQueue,observePresentation} from './native-proof.mjs';

export async function createAdapter({canvas,fixture,resources,mode}) {
 must(T.REVISION==='187','Three 版本与锁文件不一致。');must(canvas instanceof HTMLCanvasElement,'无真实画布。');
 must(resources instanceof Map,'缺少共同预读资源表。');must(['locked','adaptive'].includes(mode),'未知测试模式。');
 const born=performance.now(), {device,context,proof}=await acquireNative(canvas);
 let renderer=null,stage=null,ended=false,lost=null,level=0,submissions=0,last=null,firstSubmit=null,syncCount=0,queueTrace=null,swapTrace=null,nativeFrame=null;
 const errors=[], assets=new Map(), tracked=new Set();const auditStart=performance.now();
 for(const [url,buffer] of resources)if(String(url).toLowerCase().endsWith('.glb'))assets.set(buffer,{url,...inspectGLB(buffer)});
 const assetAuditMs=performance.now()-auditStart;const initStart=performance.now();
 try {
   must(typeof GPUDevice==='function' && device instanceof GPUDevice && typeof GPUCanvasContext==='function' && context instanceof GPUCanvasContext && typeof GPUQueue==='function' && device.queue instanceof GPUQueue,'原生 GPUDevice / GPUCanvasContext / GPUQueue 品牌检查失败。');
   renderer=new T.WebGPURenderer({canvas,context,device,powerPreference:'high-performance',antialias:false,samples:0,alpha:false,forceWebGL:false});
   // r187 public constructor normally auto-selects a WebGL fallback. In this pinned trial retain the first error.
   if('_getFallback' in renderer)renderer._getFallback=null;
   const fault=e=>{const short={type:e?.type??'GPUError',message:String(e?.message??e).slice(0,650)};if(errors.length<12)errors.push(short);console.error('A6 WebGPU',short.type,short.message);};
   renderer.onError=fault;renderer.onDeviceLost=e=>{lost={reason:e?.reason??null,message:String(e?.message??'GPU device lost')};fault(lost);};
   await renderer.init();
   must(renderer.backend?.isWebGPUBackend===true && renderer.backend.device===device && renderer.backend.getContext()===context,'实际后端不是已选 GPUDevice 上的 WebGPUBackend。');
   renderer.setPixelRatio(1);renderer.setSize(2560,1600,false);
   configureThreeRenderer(renderer,T,fixture);renderer.info.autoReset=false;
   const loader=new T.GLTFLoader();
   const parseGLB=async bytes=>{
     const d=assets.get(bytes);must(d,'仅允许加载已由共同运行器核过的 GLB 原字节。');
     const model=await loader.parseAsync(bytes,'');tracked.add(d.url);return model;
   };
   const sceneStart=performance.now();stage=await buildThreeScene({T,fixture,resources,parseGLB});
   must(stage?.scene?.isScene&&stage.camera?.isPerspectiveCamera,'共同场景未返回透视相机与 scene。');
   const built=performance.now(), objectCounts={meshCount:0,uniqueMaterials:0};let mats=new Set();stage.scene.traverse(o=>{if(o.isMesh){objectCounts.meshCount++;for(const m of Array.isArray(o.material)?o.material:[o.material])if(m)mats.add(m);}});objectCounts.uniqueMaterials=mats.size;
   async function finish(){must(!ended,'已关闭。');await device.queue.onSubmittedWorkDone();syncCount++;if(submissions>0)must(nativeFrame?.commandBuffers>0,'未观测到真实 GPUQueue.submit(commandBuffers)。');if(lost||errors.length)throw Error('A6 GPU 错误：'+JSON.stringify({lost,errors}));}
   function setQuality(n){must(Number.isInteger(n)&&n>=0&&n<=3,'未知画质级。');stage.setQuality(n);level=n;}
   function renderFrame(pose,opts={}) {
     must(!ended&&!lost&&!errors.length,'设备或场景不可绘制：'+JSON.stringify(lost||errors));
     if(opts.qualityLevel!==undefined && level!==opts.qualityLevel)setQuality(opts.qualityLevel);
     must((opts.width??2560)===2560&&(opts.height??1600)===1600&&canvas.width===2560&&canvas.height===1600,'固定评测与自适配均必须保持真实 2560×1600。');
     stage.update(pose,opts);renderer.info.reset();const auditFirst=submissions===0;
     if(auditFirst){queueTrace=observeQueue(device.queue);swapTrace=observePresentation(context);}
     const start=performance.now();try { renderer.render(stage.scene,stage.camera); }
     finally {if(auditFirst){nativeFrame={...queueTrace.sample(),swapTexture:swapTrace.sample(),scope:'cold-first-real-frame-only'};swapTrace.stop();queueTrace.stop();}}
     if(auditFirst){must(nativeFrame.commandBuffers>0 && nativeFrame.swapTexture?.width===2560 && nativeFrame.swapTexture.height===1600,'首帧缺少真实 GPUQueue 非空提交或 2560×1600 交换纹理：'+JSON.stringify(nativeFrame));}
     submissions++;
     if(!firstSubmit)firstSubmit={startMs:start-born,cpuSubmitMs:performance.now()-start};
     last={id:pose.id??null,timeSec:opts.timeSec??pose.t,level,nodeCount:opts.nodeCount??null,...describeDraw(renderer)};return last;
   }
   const info=()=>{const s=stage.info?.()||{},dr=last??describeDraw(renderer),id=proof.adapter;
     return {...s,backend:'webgpu',rendererString:['Three.js r'+T.REVISION+' WebGPUBackend',id.vendor,id.architecture,id.description||id.device].filter(Boolean).join(' / '),version:'0.187.0',width:canvas.width,height:canvas.height,pixelRatio:renderer.getPixelRatio(),initialMode:mode,activePolicyOwner:'shared-harness',qualityLevel:level,renderCalls:dr.renderCalls,triangles:dr.triangles,textureCount:dr.textureCount,materialCount:s.materialCount??objectCounts.uniqueMaterials,meshCount:s.meshCount??objectCounts.meshCount,protection:s.protection??{fixedRaster:true,untouchedAssetMaterials:true,sceneAssets:[...tracked]},native:{...proof,deviceBrand:device.constructor.name,contextBrand:context.constructor.name,queueBrand:device.queue.constructor.name,observedQueue:nativeFrame,verifiedBackend:true,actualDeviceMatches:true,actualContextMatches:true,canvasFormat:context.getConfiguration?.()?.format??null,configuredDeviceMatches:context.getConfiguration?context.getConfiguration()?.device===device:null,compatibilityMode:renderer.backend.compatibilityMode,requestedMSAA:false,effectiveMainSampleCount:Math.max(1,renderer.samples??renderer._samples??0),rendererSamples:renderer.samples??renderer._samples??null,outputColorSpace:renderer.outputColorSpace,toneMapping:'None',exposure:renderer.toneMappingExposure,shadowTechnique:'PCF',lost,errors:[...errors]},sharedScene:s,sourceFiles:[...assets.values()],parsedRuntimeGLBs:[...tracked],submissions,finalOrCaptureQueueSyncs:syncCount,firstSubmit,initTotalMs:built-born,assetAuditMs,rendererSetupMs:sceneStart-initStart,sharedSceneDecodeAndAssembleMs:built-sceneStart,lastSubmitted:last,driverTimingNote:'renderFrame 提交一帧，不每帧等 GPU；帧节奏由公共 RAF 原始样本记录；finish 单独同步。'};};
   function dispose(){if(ended)return;ended=true;try{stage.dispose?.();renderer.dispose();}finally{swapTrace?.stop();queueTrace?.stop();device.destroy();}}
   setQuality(0);return {renderFrame,info,setQuality,finish,pick:(...args)=>stage.pick(...args),dispose};
 } catch(e){try{stage?.dispose?.();renderer?.dispose?.();}finally{swapTrace?.stop();queueTrace?.stop();device.destroy();}throw e;}
}
