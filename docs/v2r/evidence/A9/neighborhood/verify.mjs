// No browser, network, GPU or product writes. Real Three nodes, A8 world transforms, A7 GLTFLoader and GLB meshes.
// Node has no browser image decoder: retain the real GLB geometry, using a texture placeholder only in this non-rendering test.
globalThis.self=globalThis;
globalThis.createImageBitmap=async()=>({width:1,height:1,close(){}});
const T=await import(process.argv.includes('--webgpu')?'../../A6/three-webgpu/vendor/three-webgpu.r187.mjs':'../../A8/runtime/vendor/three.r187.js');
import {readFile,writeFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createCity} from '../../A8/city/city.mjs';
import {planCity} from '../../A8/city/layout.mjs';
import {createNeighborhood,plotSpec} from './neighborhood.mjs';
import {archetypes,parcel} from './district-kit.mjs';
import {worldAPI} from '../../A8/runtime/world.mjs';
import {sampleTerrain} from '../../A8/terrain/terrain.mjs';
const digest=s=>createHash('sha256').update(s).digest('hex');
const canon=x=>digest(JSON.stringify(x));
const parseGLB=b=>new T.GLTFLoader().parseAsync(b instanceof ArrayBuffer?b:b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),'');
const loadGLB=async p=>parseGLB(await readFile(new URL(p)));
const city=await createCity({THREE:T,loadGLB});const stable=canon({anchors:city.anchors,collision:city.collisionBoxes});
const capture=()=>city.root.children.filter(c=>c.isInstancedMesh).map(m=>[m.name,m.count,digest(new Uint8Array(m.instanceMatrix.array.buffer))]);const old=capture();
const inst=await createNeighborhood({THREE:T,loadGLB,parseGLB,city});const desc=inst.describe();
assert.equal(desc.removedE17Parts,4);assert(desc.removedDistrictParts>200);assert.equal(desc.replacedLots,59);assert.equal(desc.linkedPaths,59);assert.equal(desc.localApproachParts,590);assert.deepEqual(new Set(Object.keys(desc.types)),new Set(archetypes));
for(const l of city.layout.lots){const p=parcel(l);assert(p.rows.every(r=>r.slice(3).every(Number.isFinite)));assert.equal(new Set(p.rows.map(r=>r[2])).size>=2,true);for(const [,mat,sh,x,y,z,w,h,d] of p.rows){assert(Math.abs(x)+w/2<=l.w/2+1.1,l.id+' x');assert(Math.abs(z)+d/2<=l.d/2+1.1,l.id+' z');assert(y+h/2<l.h+4,l.id+' h');}}
const [gx,gz]=plotSpec[1].position;for(const l of planCity().lots)assert(Math.abs(l.x-gx)>(l.w+24)/2||Math.abs(l.z-gz)>(l.d+20)/2);
for(const rd of city.layout.arteries){const dx=rd.axis==='x'?rd.len/2:3.2,dz=rd.axis==='z'?rd.len/2:3.2;assert(Math.abs(rd.x-gx)>dx+12||Math.abs(rd.z-gz)>dz+10);}
assert.equal(stable,canon({anchors:city.anchors,collision:city.collisionBoxes}));const phases=[];
const records=p=>plotSpec.map(s=>({...s,phase:p,practice:{count:p===4?1:0,facilities:p===4?[{siteId:s.siteId,classification:'functional',completedAtMs:12000}]:[]}}));
for(let phase=0;phase<5;phase++){
 inst.update({plots:records(phase),cameraLocal:[225,5,-75]});
 const d=inst.describe();const tally=d.plots.map(v=>{const obj=inst.root.getObjectByName(v.siteId);let visibleTriangles=0,visibleMeshes=0;obj.traverseVisible(o=>{if(o.isMesh){visibleMeshes++;const g=o.geometry;visibleTriangles+=(g.index?.count??g.getAttribute('position')?.count??0)/3;}});
 const cl=worldAPI.planetLocal(obj.position);assert(Math.abs(cl[0]-v.position[0])<1e-8&&Math.abs(cl[2]-v.position[1])<1e-8);
 assert.equal(v.phase,phase);assert.equal(v.practiceVisible,phase===4);assert(v.modules);return {...v,visibleMeshes,visibleTriangles};});
 for(let i=0;i<2;i++){if(phase>0)assert(tally[i].visibleTriangles>phases[phase-1][i].visibleTriangles);assert(tally[i].visibleMeshes>0);}
 phases.push(tally);
}
inst.update({plots:plotSpec.map(s=>({...s,phase:4,practice:{count:1,facilities:[]}}))});assert(inst.describe().plots.every(p=>!p.practiceVisible));
// Confirmed evidence alone never shows a building while its individual practice facility is still pending.
inst.update({plots:plotSpec.map(s=>({...s,phase:4,constructionStatus:'authorized',constructionProgress:.9,dormant:true,neighborResponse:true,practice:{count:1,facilities:[]}}))});
assert(inst.describe().plots.every(p=>!p.practiceVisible&&p.visibleScaffold===6&&p.neighborResponse&&p.dormant));
inst.update({plots:plotSpec.map(s=>({...s,phase:4,constructionStatus:'complete',dormant:false,neighborResponse:false,practice:{count:1,facilities:[{siteId:s.siteId,classification:'functional',completedAtMs:2}]}}))});assert(inst.describe().plots.every(p=>p.practiceVisible&&p.visibleScaffold===0&&!p.neighborResponse&&!p.dormant));
const g0=inst.describe();await inst.regenerateGeneric(913,'潮间带器乐',{purpose:'exhibit'});const g1=inst.describe();
assert.notDeepEqual(g0.generic.choices,g1.generic.choices);assert.deepEqual(g0.plots.map(p=>[p.siteId,p.position,p.phase]),g1.plots.map(p=>[p.siteId,p.position,p.phase]));
const q=canon(inst.describe().plots);inst.update({cameraLocal:[0,12000,0],environment:{daylight:0},timeSec:1e8});assert.equal(q,canon(inst.describe().plots));
assert.equal(inst.describe().rewards+inst.describe().learningWrites,0);
const actual=Object.fromEntries(archetypes.map(t=>{const l=desc.lotLedger.find(l=>l.type===t),model=parcel(city.layout.lots.find(a=>a.id===l.id));return[t,{parcel:l.id,anchor:l.position,parts:l.parts,geometries:[...new Set(model.rows.map(p=>p[2]))],materials:[...new Set(model.rows.map(p=>p[1]))],geometrySHA256:canon(model.rows)}]}));
inst.dispose();assert.deepEqual(capture(),old);city.dispose();
const report={kind:'actual CPU scene-graph test, not live GPU or visual review',passed:true,replacedLots:desc.replacedLots,derivedPathsToOriginalRoads:desc.linkedPaths,approachMasonryAndBollardParts:desc.localApproachParts,types:desc.types,structuralInstances:desc.baseParts,nearDetailInstances:desc.smallParts,drawBins:desc.geometryBins,removedDistrictParts:desc.removedDistrictParts,removedE17Parts:desc.removedE17Parts,stableCollisionSHA256:stable,representatives:actual,phases,regenerated:{before:g0.generic,after:g1.generic},learningWrites:0,rewards:0};
if(process.argv.includes('--write'))await writeFile(new URL('cpu-audit.json',import.meta.url),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify({passed:true,...Object.fromEntries(['replacedLots','types','structuralInstances','nearDetailInstances','drawBins','removedDistrictParts','removedE17Parts'].map(k=>[k,report[k]])),geometry:phases.map(row=>row.map(r=>r.visibleTriangles))}));