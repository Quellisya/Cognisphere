import fs from 'node:fs';import path from 'node:path';import {fileURLToPath} from 'node:url';import {createHash} from 'node:crypto';import assert from 'node:assert/strict';import {buildGeneric} from './generate.mjs';
const DIR=path.dirname(fileURLToPath(import.meta.url));const digest=x=>createHash('sha256').update(x).digest('hex');
const parse=x=>JSON.parse(new TextDecoder().decode(x.slice(20,20+new DataView(x.buffer,x.byteOffset).getUint32(12,true))));
function evidence(result){let {glb,manifest:m}=result,j=parse(glb);const off=28+new DataView(glb.buffer,glb.byteOffset).getUint32(12,true);
 function floats(i){let a=j.accessors[i],v=j.bufferViews[a.bufferView];return new Float32Array(glb.buffer,glb.byteOffset+off+v.byteOffset,a.count*({VEC3:3,SCALAR:1}[a.type]));}
 // Closest triangle intersected at the inspection camera's (X,Y), along -Z.
 const [cx,cy,cz]=m.entryInspection.eye;let min=Infinity,node=null;
 for(let s of m.slots)for(let p of j.meshes[s.mesh].primitives){let v=floats(p.attributes.POSITION);for(let i=0;i<v.length;i+=9){let [ax,ay,az,bx,by,bz,dx,dy,dz]=Array.from(v.subarray(i,i+9),(a,k)=>a+s.mount[k%3]),D=(by-dy)*(ax-dx)+(dx-bx)*(ay-dy);if(Math.abs(D)<1e-8)continue;
 let u=((by-dy)*(cx-dx)+(dx-bx)*(cy-dy))/D,w=((dy-ay)*(cx-dx)+(ax-dx)*(cy-dy))/D, h=1-u-w;if(Math.min(h,u,w)<-1e-7)continue;let distance=cz-(u*az+w*bz+h*dz);if(distance>0&&distance<min){min=distance;node=s.id}}}
 assert.ok(min>=3&&min<=5);assert.equal(node,'entry.portal');assert.equal(j.animations[0].channels.length,m.slots.length*2);assert(j.meshes.every(m=>m.primitives.length));
 return {sha256:digest(glb),bytes:glb.length,triangles:m.triangles,site:m.bounds,slots:m.slots.length,hit:{node,meters:+min.toFixed(6)}};
}
let args=process.argv.slice(2),check=args.includes('--check');const a=buildGeneric(),rep=buildGeneric(),far=buildGeneric('潮汐声学',41,{lod:'far'}),variants=[['古文字修复',927],['Geothermal hydrology',3],['未预设领域/沉积花粉',513]].map(([d,s])=>buildGeneric(d,s));
assert.equal(digest(a.glb),digest(rep.glb));assert.deepEqual(a.manifest,rep.manifest);
const sets=[a,...variants].map(x=>x.manifest.choices);assert(new Set(sets.map(JSON.stringify)).size===4);
assert(variants.every(v=>v.manifest.slots.map(s=>s.id).join()===a.manifest.slots.map(s=>s.id).join()));
assert(far.manifest.triangles<a.manifest.triangles);assert.deepEqual(far.manifest.entranceAnchor,a.manifest.entranceAnchor);assert(variants.concat([far]).every(x=>JSON.stringify(x.manifest.slots.map(s=>s.mount))===JSON.stringify(a.manifest.slots.map(s=>s.mount))));
const testSwap=buildGeneric('潮汐声学',41,{profile:{modules:{window:(a.manifest.choices.window+1)%3}}});assert.notEqual(digest(a.glb),digest(testSwap.glb));let changes=Object.keys(sets[0]).filter(k=>sets[0][k]!==testSwap.manifest.choices[k]);assert.deepEqual(changes,['window']);
const geoDig=g=>{const js=parse(g.glb),dv=new DataView(g.glb.buffer),off=28+dv.getUint32(12,true),h=createHash('sha256');for(const mesh of js.meshes)for(const p of mesh.primitives){let v=js.bufferViews[js.accessors[p.attributes.POSITION].bufferView];h.update(g.glb.subarray(off+v.byteOffset,off+v.byteOffset+v.byteLength))}return h.digest('hex')};
const all=[a,far,...variants,testSwap];const records=all.map(x=>{let e=evidence(x);return {...e,geometryDigest:geoDig(x),domain:x.manifest.domain,seed:x.manifest.seed,lod:x.manifest.lod,choices:x.manifest.choices,purpose:x.manifest.profile.purpose}});
assert.equal(new Set(records.map(x=>x.geometryDigest)).size,records.length);
const near=a.manifest;near.models=[{id:'building',src:'./foldleaf.glb',lod:'near'},{id:'building.far',src:'./foldleaf-far.glb',lod:'far'}];near.parts=[...near.parts.map(p=>({...p,lod:'near'})),...far.manifest.parts.map(p=>({...p,id:p.id+'.far',model:'building.far',lod:'far'}))];
const manifest={schema:'a7.asset.v1',entries:[near],checksums:{'foldleaf.glb':digest(a.glb),'foldleaf-far.glb':digest(far.glb)}};
const files={'foldleaf.glb':a.glb,'foldleaf-far.glb':far.glb,'manifest.json':JSON.stringify(manifest,null,2)+'\n','checks.json':JSON.stringify({records,deterministicBytes:true,sameSlotIDs:true,samePlacement:true,windowSwapOnly:true,noMastery:true},null,2)+'\n'};
for (let [name,data] of Object.entries(files)){let p=path.join(DIR,name);if(check)assert.equal(digest(fs.readFileSync(p)),digest(data));else fs.writeFileSync(p,data)}
console.log(JSON.stringify({check,near:records[0],far:records[1],distinctGeometry:6},null,2));