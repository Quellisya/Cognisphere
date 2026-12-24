// CPU-only tests: geometry/assembly contract through real loader, no pixel/GPU claims.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from './vendor/three.r187.js';
import {LANES,validateEntry,localUrl,validateGenericInput,partState,equalIdentity,WORLD} from './core.mjs';
import {createWorld} from './scene.mjs';
import {buildGeneric} from '../generic/generate.mjs';
const repo=new URL('../../../../../',import.meta.url), origin='http://127.0.0.1';
const read=(url)=>readFileSync(new URL(new URL(url,origin).pathname.slice(1),repo));
const manifests=LANES.flatMap(lane=>{
 const src=origin+'/docs/v2r/evidence/A7/'+lane+'/manifest.json';
 const v=JSON.parse(read(src));assert.equal(v.schema,'a7.asset.v1');
 return v.entries.map(e=>validateEntry(e,src));
});
const lookup=id=>manifests.find(e=>e.id===id);
test('reject unsafe and malformed A7 inputs, and require stable semantic identity',()=>{
 assert.throws(()=>localUrl('https://example.invalid/test.glb',origin+'/docs/v2r/evidence/A7/runtime/'),/本地/);
 assert.throws(()=>localUrl('/docs/v2r/evidence/A1/test',origin+'/docs/v2r/evidence/A7/runtime/'),/边界/);
 assert.throws(()=>validateGenericInput('  ','7'),/领域/);
 assert.throws(()=>validateGenericInput('任意','Infinity'),/32 位/);
 assert.throws(()=>validateEntry({...lookup(WORLD.planet.id),identity:{id:WORLD.planet.id,kind:'star'}},origin),/行星/);
 const guides=manifests.filter(e=>e.kind==='guide');assert.equal(guides.length,3);
 assert.ok(guides.every(e=>equalIdentity(e,guides[0])));
 assert.equal(manifests.filter(e=>e.kind==='star').length,1);
});
test('phase completion restores true placement; stage/LOD inspect actual groups',()=>{
 const p={stage:5,lod:'both',id:'p'};
 assert.deepEqual(partState(p,{stage:0,lod:'near',explode:0}),{visible:false,offset:1});
 assert.deepEqual(partState(p,{stage:5,lod:'near',explode:0}),{visible:true,offset:0});
 assert.equal(partState({...p,lod:'far'},{stage:5,lod:'near',explode:0}).visible,false);
});
test('same seed byte-exact, unfamiliar domain variation is not a label substitute',()=>{
 const a=buildGeneric('潮间带微生物',73), b=buildGeneric('潮间带微生物',73), c=buildGeneric('版画修复',21);
 assert.deepEqual(a.glb,b.glb);
 assert.notDeepEqual(a.glb,c.glb);
 assert.deepEqual(a.manifest.anchors,c.manifest.anchors);
 assert.deepEqual(a.manifest.parts.map(p=>p.id),c.manifest.parts.map(p=>p.id));
 assert.notDeepEqual(a.manifest.choices,c.manifest.choices);
});
test('real Three GLTFLoader parses all native parts, motions, inspected distances, maturity and transforms',async()=>{
 const org={fetch:globalThis.fetch,createImageBitmap:globalThis.createImageBitmap,self:globalThis.self};
 globalThis.self=globalThis;
 globalThis.createImageBitmap=async blob=>{const v=new DataView(await blob.arrayBuffer());
   if(v.byteLength>=24&&v.getUint32(0)===0x89504e47)return {width:v.getUint32(16),height:v.getUint32(20),close(){}};
   return {width:256,height:256,close(){}}; // Non-PNG images: decode not claimed on CPU.
 };
 globalThis.fetch=async (req,...opts)=>{const url=String(req?.url??req);if(url.startsWith('blob:'))return org.fetch(req,...opts);const buf=read(url);return new Response(buf);};
 const w=createWorld({T,renderer:{},draw(){},describe:()=>({CPUOnly:true}),dispose(){}});
 try {
   const log={};
   for(const e of manifests){
     await w.open(e);const a=w.describe().asset;
     assert.ok(a.visibleMeshes>0,e.id);assert.ok(a.parts.filter(p=>p.visible).length>0,e.id);
     const overview=a.camera.eye;w.setCamera('back');assert.notDeepEqual(overview,w.describe().asset.camera.eye,e.id);
     if(e.cameras.near?.meters){
       w.setCamera('near');
       const hit=w.describe().asset.centerPick;assert.ok(hit,e.id+' first hit');
       assert.ok(Math.abs(hit.meters-e.cameras.near.meters)<.065,e.id+' '+JSON.stringify(hit));
       log[e.id]=hit.meters;
     }
     w.setExploded(true);
     const exploded=w.describe().asset;assert.ok(exploded.parts.some((p,i)=>p.visible&&p.position.some((d,j)=>d!==a.parts[i].position[j])),e.id+' no moving part');
     w.setExploded(false);
     assert.deepEqual(w.describe().asset.parts.map(p=>p.position),a.parts.map(p=>p.position),e.id+' did not restore exactly');
     if(e.models.some(x=>x.lod==='far')){
       w.setLod('far');assert.ok(w.describe().asset.visibleMeshes>0,e.id);assert.notEqual(w.describe().asset.visibleMeshes,a.visibleMeshes,e.id+' LOD ineffective');
     }
     if(e.growth?.length>1){
       const before=w.describe().asset;
       w.setGrowth(e.growth.at(-1).id);const after=w.describe().asset;
       assert.deepEqual(after.identity,before.identity);assert.notEqual(after.visibleMeshes,before.visibleMeshes);
     }
     if(e.variants?.length){
       for(const g of e.variants){const b=w.describe().asset;w.setVariant(g.id,g.options.find(o=>o.id!==g.defaultId).id);const a=w.describe().asset;
        assert.notDeepEqual(a.parts.map(p=>p.visible),b.parts.map(p=>p.visible));assert.deepEqual(a.anchors,b.anchors);
       }
     }
     if(a.clips.length){w.updateMotion(.3);assert.ok(w.describe().asset.motionTime>.25,e.id);}
   }
   console.log('CPU center ray metres:',log);
 }finally{w.dispose();Object.assign(globalThis,org);}
});

