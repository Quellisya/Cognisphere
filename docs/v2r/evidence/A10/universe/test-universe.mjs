import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {test} from 'node:test';
import * as T from '../../A8/runtime/vendor/three.r187.js';
import {CENTER,RADIUS,planetPoint} from '../../A8/runtime/world.mjs';
import {anchorXZ,sampleTerrain} from '../../A8/terrain/terrain.mjs';
import {createUniverse,chartPoint,worldPoint,bayPoint,PLANET_CENTER,PLANET_RADIUS} from './universe.mjs';
const dist=(a,b)=>Math.hypot(...a.map((x,i)=>x-b[i]));
// CPU-only: hydrate named nodes from the real GLB JSON, not embedded image textures. Runtime uses official GLTFLoader.
const assets=new Map();
async function cpuGLB(url){
 let buf=await readFile(new URL(url));assert.equal(buf.toString('ascii',0,4),'glTF');assert.equal(buf.readUInt32LE(4),2);assert.equal(buf.readUInt32LE(8),buf.length);
 let j=JSON.parse(buf.toString('utf8',20,20+buf.readUInt32LE(12)));assert.ok(j.meshes.length);assert.ok(j.materials.length);assert.ok(j.images?.length);
 let tree=new T.Group(),nodes=j.nodes.map(n=>{let g=new T.Group();g.name=n.name??'';return g});j.nodes.forEach((n,i)=>{for(const k of n.children??[])nodes[i].add(nodes[k])});j.scenes[j.scene??0].nodes.forEach(i=>tree.add(nodes[i]));assets.set(url,j);return tree
}
const view=await createUniverse({THREE:T,loadGLB:cpuGLB});
test('real archived GLB source references, single management star, distinct stable anchor identities',()=>{
 assert.equal(assets.size,2);assert.equal(view.galaxy.targets.filter(t=>t.role==='management-star').length,1);
 const all=[...view.universe.targets,...view.galaxy.targets],ids=all.map(t=>t.id);
 assert.equal(new Set(ids).size,ids.length);assert.equal(view.planet.id,'P-ML-01');assert.ok(ids.includes('S-AI-00'));assert.ok(ids.includes('DEMO-P-EMBRYO'));
 let before=all.map(t=>t.object.position.toArray());view.update(888);assert.deepEqual(before,all.map(t=>t.object.position.toArray()));assert.equal(view.planet.object.userData.entityId,'P-ML-01');
});
test('actual pointer rays pick each entry at its projected center and do not pick background stars',()=>{
 for(const plate of [view.universe,...Object.values(view.galaxies)]){plate.scene.updateMatrixWorld(true);const ray=new T.Raycaster();
 for(const t of plate.targets){const p=t.object.getWorldPosition(new T.Vector3()).project(plate.camera);assert.ok(Math.abs(p.x)<1&&Math.abs(p.y)<1);ray.setFromCamera(new T.Vector2(p.x,p.y),plate.camera);
 const hits=ray.intersectObjects(plate.targets.map(t=>t.proxy));assert.equal(hits[0]?.object.userData.entityId,t.id,t.id)}
 }
});
test('A8 full globe affine is invertible at the bay, coasts, E17 and the antipode; physical radius preserved',()=>{
 assert.deepEqual(chartPoint(CENTER),[...PLANET_CENTER]);for(const [e,s] of [[0,0],...Object.values(anchorXZ),[Math.PI*RADIUS,0],[-27500,34000]]){
 const h=sampleTerrain(e,s).height,w=planetPoint(e,h,s),p=bayPoint(e,h,s);
 assert.ok(dist(w,worldPoint(p))<1e-9);assert.ok(Math.abs(dist(p,PLANET_CENTER)-PLANET_RADIUS*(RADIUS+h)/RADIUS)<1e-12)}
});
test('A7 bay marker at 24E17N aligns above A8 anchored globe, no mirrored local axes',async()=>{
 const m=JSON.parse(await readFile(new URL('../../A7/celestial/manifest.json',import.meta.url),'utf8'));
 const a=new T.Vector3(...m.entries.find(e=>e.id==='P-ML-01').anchors.bay24E17N).normalize().applyQuaternion(view.planet.asset.quaternion);
 assert.ok(a.distanceTo(new T.Vector3(0,1,0))<1e-6);
 const q=view.planet.asset.quaternion,lon=24*Math.PI/180;
 assert.ok(new T.Vector3(-Math.sin(lon),0,-Math.cos(lon)).applyQuaternion(q).distanceTo(new T.Vector3(1,0,0))<1e-8);
});
test('independent galaxy targets: one star each, separate stable IDs, proximity does not create edges',()=>{
 assert.deepEqual(Object.keys(view.galaxies).sort(),['G-AI','G-MATH','G-SYSTEMS']);assert.equal(view.galaxy,view.galaxies['G-AI']);
 const ids=new Set();for(const [key,plate] of Object.entries(view.galaxies)){
 assert.ok(view.universe.targets.some(t=>t.id===key));assert.equal(plate.targets.filter(t=>t.role==='management-star').length,1);
 for(const t of plate.targets){assert.ok(!ids.has(t.id));ids.add(t.id);assert.equal(t.object.userData.edge,undefined)}
 }
});