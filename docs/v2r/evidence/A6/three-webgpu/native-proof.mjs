/* Original offline A6 code. Native-only capability checks; no WebGL/CPU emulation. */
export const WEBGPU_FEATURES = Object.freeze(['core-features-and-limits','depth-clip-control','depth32float-stencil8','texture-compression-bc','texture-compression-bc-sliced-3d','texture-compression-etc2','texture-compression-astc','texture-compression-astc-sliced-3d','timestamp-query','indirect-first-instance','shader-f16','rg11b10ufloat-renderable','bgra8unorm-storage','float32-filterable','float32-blendable','clip-distances','dual-source-blending','subgroups','texture-formats-tier1','texture-formats-tier2']);
export function must(v,m){if(!v)throw Error('A6 原生 WebGPU：'+m);return v;}
export function describeAdapter(info,adapter) {
 const get=(k)=>{try{return typeof info?.[k]==='string'&&info[k].length?info[k]:null;}catch{return null;}};
 const flag=(k)=>{try{return typeof info?.[k]==='boolean'?info[k]:typeof adapter?.[k]==='boolean'?adapter[k]:null;}catch{return null;}};
 return {vendor:get('vendor'),architecture:get('architecture'),device:get('device'),description:get('description'),subgroupMinSize:info?.subgroupMinSize??null,subgroupMaxSize:info?.subgroupMaxSize??null,isFallbackAdapter:flag('isFallbackAdapter')};
}
export function selectLimits(limits){const out={};for(const k of ['maxTextureDimension2D','maxBindGroups','maxUniformBufferBindingSize','maxStorageBufferBindingSize','maxBufferSize','maxColorAttachments','maxVertexAttributes'])out[k]=typeof limits?.[k]==='number'?limits[k]:null;return out;}
export function diagnosis() {
 return {secureContext:globalThis.isSecureContext===true,gpuInterface:!!globalThis.navigator?.gpu,requestAdapterImplemented:typeof globalThis.navigator?.gpu?.requestAdapter==='function',powerPreference:'high-performance',fallbackPermitted:false};
}
export async function acquireNative(canvas) {
 const state=diagnosis();must(state.secureContext,'必须通过 localhost/127.0.0.1 等受信上下文运行，不可在普通远程 HTTP 上测试。');
 const gpu=globalThis.navigator?.gpu;must(state.requestAdapterImplemented,'浏览器未暴露 navigator.gpu；不替换 WebGL。');
 const t=performance.now();
 const adapter=await gpu.requestAdapter({powerPreference:'high-performance',forceFallbackAdapter:false});
 must(adapter,'系统未提供高性能首选的原生 GPUAdapter；检查浏览器硬件加速/驱动。');
 const ai=adapter.info??(typeof adapter.requestAdapterInfo==='function'?await adapter.requestAdapterInfo():null);
 const identity=describeAdapter(ai,adapter);
 must(identity.isFallbackAdapter!==true,'浏览器只交付软件/后备适配器，本候选不以软件顶替硬件。');
 const signature=[identity.vendor,identity.architecture,identity.device,identity.description].join(' ');
 must(!/swiftshader|llvmpipe|microsoft basic render|software(?: rasterizer| adapter)|\bwarp\b/i.test(signature),'实际标识是软件适配器：'+signature);
 const nativeFeatures=[...adapter.features].sort();
 const enabled=WEBGPU_FEATURES.filter(f=>adapter.features.has(f));
 const device=await adapter.requestDevice({label:'Cognisphere A6 WebGPU r187',requiredFeatures:enabled});
 const context=canvas.getContext('webgpu');if(!context){device.destroy();throw Error('A6: 无 GPUCanvasContext；拒绝改走 WebGL。');}
 return {device,context,adapter,proof:{...state,adapter:identity,adapterFeatures:nativeFeatures,deviceFeatures:[...device.features].sort(),adapterLimits:selectLimits(adapter.limits),deviceLimits:selectLimits(device.limits),preferredCanvasFormat:gpu.getPreferredCanvasFormat(),adapterAndDeviceMs:performance.now()-t,hardwareModelDeclared:!!identity.description,queue:'GPUQueue',backend:'webgpu'}};
}
// Independent of THREE: inventory the binary actually passed to GLTFLoader, not a renamed picture.
export function inspectGLB(buf) {
 must(buf instanceof ArrayBuffer && buf.byteLength>=20,'无效 GLB ArrayBuffer');
 const v=new DataView(buf);must(v.getUint32(0,true)===0x46546c67&&v.getUint32(4,true)===2&&v.getUint32(8,true)===buf.byteLength,'不是完整 glTF2 二进制');
 const n=v.getUint32(12,true);must(n<=buf.byteLength-20&&v.getUint32(16,true)===0x4e4f534a,'无 JSON chunk');
 const j=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,20,n)));
 // No remote URL or file fetching; embedded image bufferViews only in the shared benchmark assets.
 for(const o of [...(j.buffers||[]),...(j.images||[])])must(!o.uri,'GLB 含外部 URI；拒绝非离线资产。');
 const prim=(j.meshes||[]).flatMap(m=>m.primitives);
 let triangles=0,uv=0,normal=0,tangent=0;
 for(const p of prim){if((p.mode??4)===4)triangles+=(j.accessors[p.indices??p.attributes.POSITION]?.count||0)/3;if(p.attributes.TEXCOORD_0!==undefined)uv++;if(p.attributes.NORMAL!==undefined)normal++;if(p.attributes.TANGENT!==undefined)tangent++;}
 return {meshCount:j.meshes?.length??0,primitiveCount:prim.length,triangles,materials:j.materials?.length??0,embeddedImages:j.images?.length??0,uvPrimitives:uv,normalPrimitives:normal,tangentPrimitives:tangent,normalMappedMaterials:(j.materials||[]).filter(m=>m.normalTexture!==undefined).length,ormMappedMaterials:(j.materials||[]).filter(m=>m.pbrMetallicRoughness?.metallicRoughnessTexture!==undefined).length,bytes:buf.byteLength};
}
export function describeDraw(r){const s=r.info?.render||{},m=r.info?.memory||{};return {renderCalls:s.drawCalls??null,triangles:s.triangles??null,lines:s.lines??null,points:s.points??null,textureCount:m.textures??null,geometryCount:m.geometries??null,programCount:m.programs??null,trackerGpuBytes:m.total??null};}

// Observe the real renderer's queue, not renderer.render() or a synthetic empty command.
// Shadow only this device's method; never touch GPUQueue.prototype or enqueue extra work.
export function observeQueue(queue) {
 const real=queue.submit, previous=Object.getOwnPropertyDescriptor(queue,'submit');
 must(typeof real==='function','GPUQueue.submit 不存在。');
 let calls=0, commandBuffers=0, active=true;
 function counted(batch) {
   const result=Reflect.apply(real,this,arguments);
   // r187 submits arrays and recycles them; sample synchronously after a successful native call.
   calls++;if(Array.isArray(batch))commandBuffers+=batch.length;
   return result;
 }
 Object.defineProperty(queue,'submit',{value:counted,configurable:true,writable:true});
 return {sample:()=>({calls,commandBuffers}),stop(){if(!active)return;active=false;if(previous)Object.defineProperty(queue,'submit',previous);else delete queue.submit;}};
}

export function observePresentation(context) {
 const key='getCurrentTexture',real=context[key],previous=Object.getOwnPropertyDescriptor(context,key);let value=null,active=true;
 must(typeof real==='function','GPUCanvasContext.getCurrentTexture 不存在。');
 Object.defineProperty(context,key,{configurable:true,writable:true,value:function(){
   const texture=Reflect.apply(real,this,arguments);value={width:texture.width,height:texture.height,format:texture.format};return texture;
 }});
 return {sample:()=>value,stop(){if(!active)return;active=false;if(previous)Object.defineProperty(context,key,previous);else delete context[key];}};
}
