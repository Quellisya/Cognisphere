import {W,H,need} from './world.mjs';
import {acquireNative,observeQueue,observePresentation,describeDraw,inspectGLB} from '../../A6/three-webgpu/native-proof.mjs';
export {inspectGLB};
const soft=/swiftshader|llvmpipe|softpipe|software raster|microsoft basic render|\bwarp\b/i;
export async function startBackend(canvas,kind){
  let renderer,T,device,gl,context,first=null,lost=false,backendProof,dispose,frames=0;
  const errors=[];
  if(kind==='webgpu'){
    T=await import('../../A6/three-webgpu/vendor/three-webgpu.r187.mjs');
    const native=await acquireNative(canvas);({device,context}=native);
    try {
      need(device instanceof GPUDevice&&context instanceof GPUCanvasContext&&device.queue instanceof GPUQueue,'缺少原生 WebGPU 对象');
      renderer=new T.WebGPURenderer({canvas,context,device,alpha:false,antialias:false,samples:0,logarithmicDepthBuffer:true});
      if('_getFallback' in renderer)renderer._getFallback=null;
      renderer.onError=e=>errors.push(String(e?.message??e));
      renderer.onDeviceLost=e=>{lost=true;errors.push(String(e?.message??'设备丢失'));};
      await renderer.init();
      need(renderer.backend?.isWebGPUBackend===true&&renderer.backend.device===device&&renderer.backend.getContext()===context,'非原生 WebGPU 绘制后端');
      backendProof={kind,version:T.REVISION,adapter:native.proof.adapter,device:device.constructor.name,queue:device.queue.constructor.name,context:context.constructor.name};
      dispose=()=>{renderer.dispose();device.destroy();};
    } catch(e){renderer?.dispose();device.destroy();throw e;}
  } else {
    need(kind==='webgl2','未知渲染路径');
    T=await import('./vendor/three.r187.js');
    gl=canvas.getContext('webgl2',{alpha:false,antialias:false,powerPreference:'high-performance',failIfMajorPerformanceCaveat:true});
    need(gl,'无法取得硬件 WebGL2');
    const e=gl.getExtension('WEBGL_debug_renderer_info');
    const hardware=gl.getParameter(e?e.UNMASKED_RENDERER_WEBGL:gl.RENDERER);
    need(!soft.test(hardware)&&/^WebGL 2\.0\b/.test(gl.getParameter(gl.VERSION)),'拒绝软件渲染或 WebGL1');
    renderer=new T.WebGLRenderer({canvas,context:gl,alpha:false,antialias:false,logarithmicDepthBuffer:true});
    backendProof={kind,version:T.REVISION,hardware,debugInfoExposed:!!e,context:gl.constructor.name};
    const onLoss=()=>{lost=true;errors.push('WebGL2 上下文丢失');};
    canvas.addEventListener('webglcontextlost',onLoss);
    dispose=()=>{canvas.removeEventListener('webglcontextlost',onLoss);renderer.dispose();renderer.forceContextLoss();};
  }
  need(T.REVISION==='187','非 A6 锁定 Three.js 版本');
  renderer.setPixelRatio(1);renderer.setSize(W,H,false);
  renderer.outputColorSpace=T.SRGBColorSpace;
  renderer.toneMapping=T.ACESFilmicToneMapping;
  renderer.toneMappingExposure=1.18;
  renderer.info.autoReset=false;
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFShadowMap;
  const size=()=>gl?[gl.drawingBufferWidth,gl.drawingBufferHeight]:[canvas.width,canvas.height];
  function draw(scene,camera){
    need(!lost&&!errors.length&&(!gl||!gl.isContextLost()),'渲染设备错误：'+errors.join('; '));
    const [w,h]=size();need(w===W&&h===H,'实际绘制缓冲不为原生 2560×1600');
    renderer.info.reset();
    if(device&&!first){
      const q=observeQueue(device.queue),s=observePresentation(context);
      try{renderer.render(scene,camera);}finally{first={...q.sample(),swapTexture:s.sample()};s.stop();q.stop();}
      need(first.commandBuffers>0&&first.swapTexture?.width===W&&first.swapTexture.height===H,'缺少真实 GPUQueue 非空提交/交换纹理');
    } else {renderer.render(scene,camera);if(!first)first={drawingBuffer:[w,h]};}
    frames++;
  }
  return {T,renderer,draw,dispose,finish:async()=>{if(device)await device.queue.onSubmittedWorkDone();else gl.finish();need(!lost&&!errors.length,'GPU 错误：'+errors.join('; '));},
    describe:()=>({...backendProof,actualSize:size(),first,frames,logDepth:!!(renderer.logarithmicDepthBuffer??renderer.capabilities?.logarithmicDepthBuffer),errors:errors.slice(),lost,
      draw:device?describeDraw(renderer):{renderCalls:renderer.info.render.calls,triangles:renderer.info.render.triangles,textureCount:renderer.info.memory.textures}})};
}
