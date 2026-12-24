import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { CUBE_AXES, BABYLON_CUBE_AXES, HEIGHT, WIDTH, bytesAt, qualityRows, validateGLB, octahedronArrays, probeMatrices } from './fixture-contract.mjs';
import * as B from './vendor/babylon.9.40.0.mjs';

const here=path.dirname(fileURLToPath(import.meta.url)),repo=path.resolve(here,'../../../../..');
const pick=(f)=>readFileSync(path.join(repo,f.replace(/^\//,'')));
const hex=b=>createHash('sha256').update(b).digest('hex');
const ab=b=>b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength);
const fixture=JSON.parse(readFileSync(path.join(here,'../common/fixture.json'),'utf8'));
const vendor=JSON.parse(readFileSync(path.join(here,'vendor/provenance.json'),'utf8'));
const stats=[];
{
  const dep=vendor.packages;
  assert.equal(B.Engine.Version,'9.40.0');
  for (const k of ['@babylonjs/core','@babylonjs/loaders']) {
    assert.equal(dep[k].version,B.Engine.Version);
    assert.equal(dep[k].license,'Apache-2.0');
    assert.match(dep[k].url,/^https:\/\/registry\.npmjs\.org\/@babylonjs\//u);
    assert.match(dep[k].integrity,/^sha512-/u);
  }
  const js=readFileSync(path.join(here,'vendor',vendor.bundle));
  assert.equal(vendor.sha256,hex(js)); assert.equal(vendor.bytes,js.byteLength);assert.deepEqual(vendor.externalImports,[]);
  for(const name of ['core-LICENSE.txt','loaders-LICENSE.txt']) assert.match(readFileSync(path.join(here,'vendor',name),'utf8'),/Apache License\s+Version 2\.0/u);
  assert.match(readFileSync(path.join(here,'vendor','core-NOTICE.txt'),'utf8'),/Babylon/iu);
  // Real signed-in user/browser is not needed for registration checks.
  assert.doesNotMatch(B.Scene.prototype.pick.toString(),/WarnImport|We\("Ray"/u);
  assert.equal(typeof B.Mesh.prototype.thinInstanceSetBuffer,'function');
}
{
  assert.equal(fixture.resolution.width,WIDTH);assert.equal(fixture.resolution.height,HEIGHT);
  const rs=new Map();
  for (const d of [fixture.scene,...fixture.assets,...fixture.environment.faces,fixture.probe]) {
    const data=pick(d.url);
    assert.equal(hex(data),d.sha256,d.url);assert.equal(data.byteLength,d.bytes,d.url);rs.set(d.url,ab(data));
  }
  for(const d of [fixture.scene,...fixture.assets]) {
    const receipt=validateGLB(bytesAt(rs,d.url));
    assert.ok(receipt.meshes>0);if (d!==fixture.assets.at(-1)) assert.ok(receipt.embeddedImages>0); stats.push({id:d.id,glb:receipt});
  }
  assert.deepEqual(fixture.environment.faces.map(f=>f.axis),CUBE_AXES);
  assert.deepEqual(BABYLON_CUBE_AXES,['px','py','pz','nx','ny','nz']);
  const bytes=bytesAt(rs,fixture.probe.url),m=probeMatrices(bytes,fixture.probe),dv=new DataView(bytes);
  assert.equal(m.length,16*10000);
  for(let i=0;i<10000;i++) {
    const b=16*i,r=dv.getFloat32(b+12,true),v=[...m.slice(b,b+16)];
    assert.deepEqual(v,[r,0,0,0,0,r,0,0,0,0,r,0,dv.getFloat32(b,true),dv.getFloat32(b+4,true),dv.getFloat32(b+8,true),1]);
  }
  assert.deepEqual(qualityRows(fixture).map(q=>[q.rainCount,q.shadowMapSize,q.pointLightCount,q.reflectionSize,q.farSetCount]),[
    [2048,2048,12,128,4],[1024,2048,12,128,4],[1024,1024,12,128,4],[1024,1024,5,128,4]
  ]);
  const invalid=structuredClone(fixture);invalid.quality.levels[3].farSetCount=3;
  assert.throws(()=>qualityRows(invalid),/非公平/);
  const oct=octahedronArrays();assert.equal(oct.indices.length,24);assert.equal(oct.positions.length,72);
  for(let p=0;p<oct.positions.length;p+=3) {
    const v=oct.positions.subarray(p,p+3), n=oct.normals.subarray(p,p+3);
    assert.ok(Math.abs(Math.hypot(...n)-1)<1e-6);
    assert.ok(v[0]*n[0]+v[1]*n[1]+v[2]*n[2]>0,'outward winding');
  }
  assert.throws(()=>validateGLB(new ArrayBuffer(28)),/glTF/);
}
console.log('Babylon A6 CPU integrity: engine/loader 9.40.0, 11 frozen resources, 4 GLBs, 10,000 transforms, 8 outward faces, 4 quality tiers; GPU not claimed.');
console.log(JSON.stringify(stats));
