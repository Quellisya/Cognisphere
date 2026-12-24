/* Keep engine decode bounded to the exact bytes already verified by the common shell. */
export function bytesAt(resources,url){
 const v=resources.get(url);if(!(v instanceof ArrayBuffer))throw Error('公共资源未预取：'+url);return v;
}
export function inspectGLB(bytes){
 const v=new DataView(bytes);
 if(bytes.byteLength<28||v.getUint32(0,true)!==0x46546c67||v.getUint32(4,true)!==2||v.getUint32(8,true)!==bytes.byteLength||v.getUint32(16,true)!==0x4e4f534a)throw Error('需要完整二进制glTF 2.0');
 const n=v.getUint32(12,true),binHeader=20+n;
 if(n<2||n%4||binHeader+8>bytes.byteLength)throw Error('GLB结构不完整');
 const binBytes=v.getUint32(binHeader,true);
 if(binBytes%4||v.getUint32(binHeader+4,true)!==0x004e4942||binHeader+8+binBytes!==bytes.byteLength)throw Error('GLB需要一个完整内嵌BIN块');
 const j=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(new Uint8Array(bytes,20,n)));
 const buffer=j.buffers?.[0];
 if(j.asset?.version!=='2.0'||j.buffers?.length!==1||!Number.isInteger(buffer.byteLength)||buffer.byteLength<1||
  buffer.byteLength>binBytes||binBytes-buffer.byteLength>3||Object.hasOwn(buffer,'uri')||
  (j.images||[]).some(i=>Object.hasOwn(i,'uri')||!Number.isInteger(i.bufferView)||!j.bufferViews?.[i.bufferView]))throw Error('样件额外依赖未被锁定');
 return {nodes:(j.nodes||[]).length,meshes:(j.meshes||[]).length,materials:(j.materials||[]).length,embeddedImages:(j.images||[]).length,bytes:bytes.byteLength};
}
export function probeData(bytes,probe){
 const N=probe.count;if(probe.strideFloats!==4||bytes.byteLength!==16*N||N!==10000)throw Error('10k探针数据布局不符');
 const d=new DataView(bytes),out=new Float32Array(N*4);
 for(let i=0;i<N*4;i++){const v=d.getFloat32(4*i,true);if(!Number.isFinite(v)||((i&3)===3&&v<=0))throw Error('非法探针坐标/半径');out[i]=v;}
 return out;
}
