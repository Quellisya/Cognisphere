// CPU contract tests only. PNG decoding is intentionally a header-only shim;
// the common benchmark, not this test, verifies native browser rendering.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import * as T from './vendor/three.r187.js';
import {createAdapter} from './adapter.js';
import {bytesAt,inspectGLB,probeData} from './integrity.mjs';
import {buildThreeScene} from './three-scene.js';
import {descriptors,validateRoute} from '../benchmark/shared.mjs';

const repo=new URL('../../../../../',import.meta.url);
const read=path=>readFileSync(new URL(path.replace(/^\//,''),repo));
const hash=data=>createHash('sha256').update(data).digest('hex');
const exact=b=>b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength);
const fixture=JSON.parse(read('/docs/v2r/evidence/A6/common/fixture.json'));
const inputs=new Map([...descriptors(fixture)].map(([url,sha])=>{
 const b=read(url);assert.equal(hash(b),sha,url);return [url,exact(b)];
}));
const glbs=[fixture.scene,...fixture.assets];
const settings=f=>[f.rainCount,f.shadowMapSize,f.pointLightCount,f.farSetCount,f.reflectionSize];
const tierSettings=[[2048,2048,12,4,128],[1024,2048,12,4,128],[1024,1024,12,4,128],[1024,1024,5,4,128]];
const targetHashes=[
 '9ef4b25d42c9d16a037ae932186da6c0ccb2c5b0d172551aeb464862056b8ea3',
 'eeb43663b474580341a59b642ce5759cd02bc3e2e87b754c566379de453982a6',
 'f28d6058346454f9ce572e6e4b6678e5d814edbab5d96381f5f6a7ae6ee1834a'
];
test('offline facade uses the exact locked version, bundle and MIT notice',()=>{
 const lock=JSON.parse(read('/frontend/package-lock.json')).packages;
 assert.equal(T.REVISION,'187');assert.equal(lock['node_modules/three'].version,'0.187.0');
 assert.equal(lock['node_modules/rolldown'].version,'1.5.1');
 const file=x=>readFileSync(new URL('./vendor/'+x,import.meta.url));
 assert.equal(hash(file('three.r187.js')),'938be065778bc656022d277ffb4aa1ea5b5085b9a8f6548ea6f9c9b83072e0a7');
 assert.equal(hash(file('THREE-LICENSE.txt')),'8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc');
});

test('all shared load inputs match exact SHA-256; A5 is not regenerated or replaced',()=>{
 assert.deepEqual(fixture.assets.map(a=>a.sha256),targetHashes);
 const facts=glbs.map(a=>inspectGLB(bytesAt(inputs,a.url)));
 assert.deepEqual(facts.map(a=>a.embeddedImages),[4,27,18,0]);
 assert.equal(facts[1].meshes,44);
 assert.equal(facts[3].meshes,47);
 assert.equal(fixture.route.at(-1).t,16.5);
 assert.strictEqual(validateRoute(fixture.route),fixture.route);
});

test('strict GLB auditor rejects truncation, wrong chunk type and external references',()=>{
 const valid=bytesAt(inputs,glbs[0].url),copy=()=>valid.slice(0);
 assert.throws(()=>inspectGLB(valid.slice(0,-1)),/glTF/);
 const badType=copy(),v=new DataView(badType);
 v.setUint32(24+v.getUint32(12,true),0x11111111,true);
 assert.throws(()=>inspectGLB(badType),/BIN/);
 // A short synthetic negative: an image URI is never allowed, even alongside a buffer view.
 const withUri=Buffer.from(JSON.stringify({asset:{version:'2.0'},buffers:[{byteLength:4}],images:[{uri:'https://invalid.test/texture.png',bufferView:0}],bufferViews:[{buffer:0,byteLength:4}]}));
 const n=(withUri.length+3)&~3,body=Buffer.alloc(28+n+4);
 body.write('glTF',0);body.writeUInt32LE(2,4);body.writeUInt32LE(body.length,8);
 body.writeUInt32LE(n,12);body.write('JSON',16);body.fill(0x20,20,20+n);withUri.copy(body,20);
 body.writeUInt32LE(4,20+n);body.writeUInt32LE(0x004e4942,24+n);
 assert.throws(()=>inspectGLB(exact(body)),/依赖/);
 assert.throws(()=>bytesAt(inputs,'/missing'),/预取/);
});

test('probe prefixes share 40k finite Float32 inputs; invalid bytes cannot become a scene',()=>{
 const raw=bytesAt(inputs,fixture.probe.url),packed=probeData(raw,fixture.probe);
 assert.equal(packed.length,40000);assert.deepEqual(fixture.probe.counts,[100,1000,10000]);
 assert.throws(()=>probeData(raw.slice(0,64),fixture.probe),/布局/);
 const bad=raw.slice(0);new DataView(bad).setFloat32(12,NaN,true);
 assert.throws(()=>probeData(bad,fixture.probe),/非法/);
});

test('missing WebGL2 and explicit SwiftShader are failures rather than software fallbacks',async()=>{
 const args={fixture,resources:inputs,mode:'locked'};
 await assert.rejects(()=>createAdapter({...args,canvas:{getContext(kind,attrs){
  assert.equal(kind,'webgl2');assert.equal(attrs.failIfMajorPerformanceCaveat,true);return null;
 }}}),/不使用软件/);
 await assert.rejects(()=>createAdapter({...args,canvas:{getContext(){return {
  VERSION:1,RENDERER:2,VENDOR:3,getExtension(){return null;},
  getParameter(k){return k===1?'WebGL 2.0 (OpenGL ES 3.0)':'ANGLE SwiftShader';}
 };}}}),/不是实际硬件 WebGL2/);
});

test('real GLTFLoader CPU assembly preserves scene, PBR bindings and far sets over all tiers',async()=>{
 const prev={self:globalThis.self,createImageBitmap:globalThis.createImageBitmap,fetch:globalThis.fetch};
 let external=0,decoded=0;
 globalThis.self=globalThis;
 globalThis.createImageBitmap=async blob=>{
  const v=new DataView(await blob.arrayBuffer());
  assert.equal(v.getUint32(0),0x89504e47);assert.equal(v.getUint32(4),0x0d0a1a0a);
  decoded++;
  return {width:v.getUint32(16),height:v.getUint32(20),close(){}};
 };
 globalThis.fetch=(req,...opts)=>{
  if(!String(req?.url??req).startsWith('blob:')){external++;throw Error('non-local scene dependency');}
  return prev.fetch(req,...opts);
 };
 let world;
 try {
  const loader=new T.GLTFLoader();
  world=await buildThreeScene({T,fixture,resources:inputs,parseGLB:raw=>loader.parseAsync(raw,'')});
  assert.equal(decoded,55);assert.equal(external,0);
  const opts=(level,count,p)=>({timeSec:p.t,qualityLevel:level,nodeCount:count,width:2560,height:1600});
  for(const level of [0,1,2,3,0]){
   for(const count of fixture.probe.counts){
    const p=fixture.route[2];world.update(p,opts(level,count,p));
    const actual=world.info(),lock=actual.protection;
    assert.deepEqual(settings(actual.actualSettings),tierSettings[level]);
    assert.equal(actual.nodeCount,count);
    assert.equal(actual.scaleProbe.logicalNodePrefix,count);
    assert.equal(actual.scaleProbe.observedMainCameraDraws,0,'No GPU was called by this CPU test');
    assert.equal(lock.probeTriangleCount,8*count);
    assert.equal(lock.reflectionFaces128,true);
    assert.equal(lock.sourceMeshPrimitives,252);
    assert.equal(actual.originalTextureObjects,49);
    assert.equal(lock.fullGeometryIdentityAndCountsUnchanged,true);
    assert.equal(lock.terrainAndNearMaterialsNotSwapped,true);
    assert.equal(lock.sourceMeshVisibilityUnchanged,true);
    assert.equal(lock.allFourFarSets,4);
    assert.deepEqual(lock.sourceDigests.slice(1),targetHashes);
   }
  }
  assert.throws(()=>world.update(fixture.route[0],opts(0,17,fixture.route[0])),/公共负载档/);
  // Verify checks detect changes instead of reporting hardcoded "true".
  const far=world.scene.getObjectByName('A6_FAR_DECOR_0');
  far.visible=false;assert.equal(world.info().protection.allFourFarSets,3);
  assert.equal(world.info().protection.sourceMeshVisibilityUnchanged,false);far.visible=true;
  let textured,textureKey;
  world.scene.traverse(obj=>{
   if(!obj.isMesh||textured)return;
   const map=Object.entries(obj.material).find(([,value])=>value?.isTexture);
   if(map){textured=obj;textureKey=map[0];}
  });
  assert.ok(textured);const originalGeo=textured.geometry,originalTex=textured.material[textureKey];
  textured.geometry=originalGeo.clone();assert.equal(world.info().protection.fullGeometryIdentityAndCountsUnchanged,false);
  textured.geometry.dispose();textured.geometry=originalGeo;
  textured.material[textureKey]=null;assert.equal(world.info().protection.terrainAndNearMaterialsNotSwapped,false);
  textured.material[textureKey]=originalTex;
  const p=fixture.route.find(p=>p.id==='e1-1m');world.update(p,opts(0,10000,p));
  const hit=world.pick(0,0);assert.equal(hit?.id,fixture.assets[0].id);assert.equal(hit.kind,'actual-triangle');
  assert.equal(hit.ignoresDecorativeScaleProbe,true);
 }finally{world?.dispose();Object.assign(globalThis,prev);}
});

