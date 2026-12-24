import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import * as T from '../../A6/three-webgl/vendor/three.r187.js';
const read=f=>readFileSync(new URL(f,import.meta.url));
for(const e of JSON.parse(read('./manifest.json')).entries){
  const b=read(e.models[0].src),buf=b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength);
  const {scene,animations}=await new T.GLTFLoader().parseAsync(buf,'');
  assert.deepEqual(animations.map(x=>x.name),e.clips.map(x=>x.name));
  for(const part of e.parts)assert.ok(scene.getObjectByName(part.node),part.node);
  const box=new T.Box3().setFromObject(scene),size=box.getSize(new T.Vector3());
  assert.ok(size.x>.4&&size.x<1.1 &&size.y>.09 &&size.z>.045);
  const clip=animations.find(c=>c.name===e.form+'_pulse');
  const tracks=clip.tracks.filter(t=>t.name.endsWith('.scale')); assert.equal(tracks.length,1);
  const t=tracks[0], interp=t.createInterpolant(), initial=Array.from(interp.evaluate(0));
  assert.notDeepEqual(Array.from(interp.evaluate(1)),initial);
  const end=Array.from(interp.evaluate(clip.duration));
  assert.ok(end.every((v,i)=>Math.abs(initial[i]-v)<1e-4));
  console.log(e.form,'actual loader dimensions',size.toArray().map(x=>x.toFixed(3)).join(' × '),'m; moving loop verified.');
}
