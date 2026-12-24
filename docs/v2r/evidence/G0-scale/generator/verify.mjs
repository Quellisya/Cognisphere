import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {sampleAssembly,describeBuilding,createBuildingKit,ARCHETYPES,STYLES} from './building.mjs';
// Import the exact tree-shaken bundle shipped to the browser, even on Node treating .js as CJS.
const bytes=await readFile(new URL('../../A6/three-webgl/vendor/three.r187.js',import.meta.url));
const T=await import('data:text/javascript;base64,'+bytes.toString('base64'));
const legacy=[];for(const archetype of ARCHETYPES)for(const style of STYLES)for(let stage=0;stage<=4;stage++)for(const lod of ['near','mid','far']){const r={knowledgeId:'k',stage,recipe:{version:1,archetype,style,seed:734}};const old=describeBuilding(r,{lod});assert.deepEqual(old,describeBuilding({...r,recipe:{...r.recipe,artRevision:1}},{lod}));legacy.push(old)}
assert.equal(createHash('sha256').update(JSON.stringify(legacy)).digest('hex'),'e82bd5d050f5bdd09bdf8b21a85176a7c788bc02604a8ca13de78e3ff11eab7a');
console.log('PASS locked legacy revision1 snapshot (135 combos)');
const kit=createBuildingKit(T);let count=0,min=999,max=0;
for(const archetype of ARCHETYPES)for(const style of STYLES)for(const stage of [0,1,2,3,4]){
 const r={knowledgeId:'k',stage,recipe:{version:1,artRevision:2,archetype,style,seed:734}};
 const snapshot=describeBuilding(r);assert.deepEqual(snapshot,describeBuilding({...structuredClone(r),title:'Renamed',domain:'new'}));
 const [far,mid,near]=['far','mid','near'].map(lod=>{const d=describeBuilding(r,{lod}),g=kit.build(r,{lod});assert(g.isGroup);assert.equal(g.children.length,d.parts.length);count++;let i=0;
 for(const m of g.children){const p=d.parts[i++];assert.equal(m.geometry,kit.geometry[p.shape]);assert.equal(m.material,kit.material[p.material]);assert(p.scale.every(x=>x>0));assert(p.position.every(Number.isFinite));}
 const roles=d.parts.map(p=>p.role);assert.equal(roles.includes('roof'),stage>=2);assert.equal(roles.includes('service-core'),stage>=3);assert.equal(roles.includes('beacon'),stage===4);
 if(lod==='near'&&stage>=2)assert(roles.includes('folio')&&roles.includes('window'));
 return roles.length;});assert(far<=mid&&mid<=near);min=Math.min(min,far);max=Math.max(max,near);}
const base={knowledgeId:'k',stage:4,recipe:{version:1,artRevision:2,archetype:'arcade',style:'jade',seed:0}};
assert(new Set(Array.from({length:100},(_,seed)=>JSON.stringify(describeBuilding({...base,recipe:{...base.recipe,seed}}).parts))).size>75);
for(const g of Object.values(kit.geometry)){assert(g.boundingSphere.radius>0);const a=g.attributes.normal.array;for(let i=0;i<a.length;i+=3)assert(Math.hypot(a[i],a[i+1],a[i+2])>.99);}
assert.throws(()=>describeBuilding({...base,recipe:{...base.recipe,version:9}}));assert.throws(()=>describeBuilding({...base,stage:-1}));kit.dispose();assert.throws(()=>kit.build(base));console.log('PASS '+count+' real Three r'+T.REVISION+' groups, 100 seeds; parts per group '+min+'..'+max+'; CPU only');
for(let stage=1;stage<=4;stage++){const r={...base,stage};assert.deepEqual(sampleAssembly(r,{progress:0}),describeBuilding({...r,stage:stage-1}));assert.deepEqual(sampleAssembly(r,{progress:1}),describeBuilding(r));assert.deepEqual(sampleAssembly(r,{progress:.55}),sampleAssembly(r,{progress:.55}));}
console.log('PASS 4 stage transitions, absolute-progress sampling, skip and replay');
const k2=createBuildingKit(T),p2=describeBuilding(base),p1=describeBuilding(base,{revision:1});
assert(p2.parts.length>p1.parts.length);
for(const value of [0,3,'2',NaN]){const invalid={...base,recipe:{...base.recipe,artRevision:value}};assert.throws(()=>describeBuilding(invalid));assert.throws(()=>describeBuilding(invalid,{revision:2}));assert.throws(()=>sampleAssembly(invalid));assert.throws(()=>k2.build(invalid,{batchNear:true}));}
const old={...base,recipe:{version:1,archetype:'arcade',style:'jade',seed:0}};assert.deepEqual(describeBuilding(old),p1);assert.deepEqual(describeBuilding(JSON.parse(JSON.stringify(base))),p2);assert.deepEqual(sampleAssembly(old,{progress:.5}),sampleAssembly(base,{revision:1,progress:.5}));
const group=k2.build(base,{batchNear:true});assert(group.children.length<35);assert.equal(group.children.reduce((s,m)=>s+m.count,0),p2.parts.length);
assert(group.children.every(m=>m.isInstancedMesh&&m.userData.roles.length===m.count));
group.children.forEach(m=>m.dispose());k2.dispose();console.log('PASS art rev2 '+p2.parts.length+' parts, per-building batching '+group.children.length+' draw objects; rev1 '+p1.parts.length);