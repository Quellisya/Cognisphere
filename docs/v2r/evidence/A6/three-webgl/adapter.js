/* Three.js WebGL2 candidate. No timers, frame loop, networking, layout generation or personal data. */
import * as T from './vendor/three.r187.js';
import {buildThreeScene,configureThreeRenderer} from './three-scene.js';
const WIDTH=2560,HEIGHT=1600;
export async function createAdapter({canvas,fixture,resources,mode}){
 if(T.REVISION!=='187'||!['locked','adaptive'].includes(mode)||!(resources instanceof Map))throw Error('A6 WebGL2 版本、模式或资源表不符。');
 const start=performance.now(),loads={start,mode};
 const gl=canvas.getContext('webgl2',{alpha:false,antialias:false,depth:true,stencil:false,powerPreference:'high-performance',failIfMajorPerformanceCaveat:true});
 if(!gl)throw Error('本机无法提供硬件 WebGL 2，本候选不使用软件或另一个后端替代。');
 const e=gl.getExtension('WEBGL_debug_renderer_info'),rendererString=e?gl.getParameter(e.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER);
 const rendererVendor=e?gl.getParameter(e.UNMASKED_VENDOR_WEBGL):gl.getParameter(gl.VENDOR),apiVersion=gl.getParameter(gl.VERSION);
 if(!/^WebGL 2\.0\b/.test(apiVersion)||/swiftshader|llvmpipe|softpipe|software raster|microsoft basic render|\bwarp\b/i.test(rendererString))throw Error('不是实际硬件 WebGL2：'+apiVersion+' / '+rendererString);
 const attrs=gl.getContextAttributes(),framebufferSamples=gl.getParameter(gl.SAMPLES);
 if(!attrs||attrs.antialias||framebufferSamples!==0)throw Error('锁定比较须使用无 MSAA 的默认画布。');
 const renderer=new T.WebGLRenderer({canvas,context:gl,alpha:false,antialias:false});renderer.setPixelRatio(1);renderer.setSize(WIDTH,HEIGHT,false);
 configureThreeRenderer(renderer,T,fixture);
 renderer.info.autoReset=false;loads.contextMs=performance.now()-start;
 let dead=false,disposed=false,submitted=0,firstSubmit=null,lastSubmitCost=null,firstFence=null,lastFence=null,fences=0;
 const lost=()=>{dead=true;};canvas.addEventListener('webglcontextlost',lost);
 const loader=new T.GLTFLoader();let world;
 try{world=await buildThreeScene({T,fixture,resources,parseGLB:bytes=>loader.parseAsync(bytes,'')});}
 catch(e){canvas.removeEventListener('webglcontextlost',lost);renderer.dispose();renderer.forceContextLoss();throw e;}
 loads.sceneReadyMs=performance.now()-start;
 function renderFrame(pose,o){
  if(disposed||dead||gl.isContextLost())throw Error('硬件 WebGL 上下文丢失；本轮不再有效。');
  if(o.width!==WIDTH||o.height!==HEIGHT)throw Error('固定与自动档均须原生 2560×1600。');
  if(gl.drawingBufferWidth!==WIDTH||gl.drawingBufferHeight!==HEIGHT)throw Error('浏览器实际渲染缓冲不为 2560×1600。');
  world.update(pose,o);renderer.info.reset();const t=performance.now();renderer.render(world.scene,world.camera);
  lastSubmitCost=performance.now()-t;submitted++;if(firstSubmit===null){firstSubmit=performance.now()-start;loads.firstDrawSubmitCostMs=lastSubmitCost;}
 }
 function info(){
  return {...world.info(),backend:'webgl2',rendererString,rendererVendor,version:'Three.js r'+T.REVISION,apiVersion,glsl:gl.getParameter(gl.SHADING_LANGUAGE_VERSION),
   width:gl.drawingBufferWidth,height:gl.drawingBufferHeight,pixelRatio:renderer.getPixelRatio(),requestedWidth:WIDTH,requestedHeight:HEIGHT,
   actualMSAA:attrs.antialias,defaultFramebufferSamples:framebufferSamples,hardwareInfoExposed:!!e,contextLost:dead||gl.isContextLost(),
   maxTextureSize:renderer.capabilities.maxTextureSize,renderCalls:renderer.info.render.calls,triangles:renderer.info.render.triangles,lineSegments:renderer.info.render.lines,textureCount:renderer.info.memory.textures,
   allocatedGeometries:renderer.info.memory.geometries,programCount:renderer.info.programs?.length??null,submitCount:submitted,lastSubmitCpuMs:lastSubmitCost,
   timings:{...loads,firstDrawSubmitMs:firstSubmit,firstRequestedFenceMs:firstFence,lastRequestedFenceMs:lastFence,syncFences:fences},counterScope:'renderer.info manually reset once before each measured scene render; counters include any Three GPU submission subpasses. CPU submission is not presented frame time.'};
 }
 return {ready:async()=>!disposed&&!dead,renderFrame,setQuality:n=>world.setQuality(n),info,pick:(...a)=>world.pick(...a),finish(){
   if(disposed||dead||gl.isContextLost())throw Error('WebGL2 上下文已释放或丢失。');
   const t=performance.now();gl.finish();lastFence=performance.now()-t;fences++;if(firstFence===null)firstFence=lastFence;
   if(gl.isContextLost())throw Error('等待 WebGL2 完成时上下文丢失。');
  },dispose(){if(disposed)return;disposed=true;canvas.removeEventListener('webglcontextlost',lost);world.dispose();renderer.dispose();renderer.forceContextLoss();}};
}
