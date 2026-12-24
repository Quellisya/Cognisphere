// Self-contained exhibition GLB for Blender inspection. The same parcel() is instanced by the actual runtime.
import {archetypes,parcel,palette} from './district-kit.mjs';
import {planCity} from '../../A8/city/layout.mjs';
import * as T from '../../A8/runtime/vendor/three.r187.js';
import {writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
const matNames=Object.keys(palette);
const gbox=new T.BoxGeometry(1,1,1),gcyl=new T.CylinderGeometry(.5,.5,1,12),gdome=new T.SphereGeometry(.5,12,5,0,Math.PI*2,0,Math.PI*.5);
gdome.scale(1,2,1).translate(0,-.5,0);
const v=[[-.5,-.5,.5],[.5,-.5,.5],[0,.5,.5],[-.5,-.5,-.5],[.5,-.5,-.5],[0,.5,-.5]],tx=[0,1,2,5,4,3,3,4,1,3,1,0,2,1,4,2,4,5,0,2,5,0,5,3];
const gable=new T.BufferGeometry();gable.setAttribute('position',new T.Float32BufferAttribute(tx.flatMap(k=>v[k]),3));gable.computeVertexNormals();
const shapes=Object.fromEntries(Object.entries({box:gbox,drum:gcyl,dome:gdome,gable}).map(([k,g])=>[k,g.index?g.toNonIndexed():g]));
const cat=archetypes.map(ty=>{const l=planCity().lots.find(l=>parcel(l).type===ty);return {source:l,model:parcel(l)};});
const nodes=[],meshes=[],accessors=[],bufferViews=[],buffers=[],materials=matNames.map(name=>{const c=new T.Color(palette[name][0]);const [v,r,m]=palette[name];return {name,pbrMetallicRoughness:{baseColorFactor:[c.r,c.g,c.b,1],metallicFactor:m,roughnessFactor:r},...(name==='lamp'?{emissiveFactor:[.36,.22,.10]}:{})};});let offset=0;
function add(l){let v=new Float32Array(l);buffers.push(Buffer.from(v.buffer));const bi=bufferViews.length;bufferViews.push({buffer:0,byteOffset:offset,byteLength:v.byteLength,target:34962});offset+=v.byteLength;const mn=[Infinity,Infinity,Infinity],mx=[-Infinity,-Infinity,-Infinity];for(let i=0;i<v.length;i++){let j=i%3;mn[j]=Math.min(mn[j],v[i]);mx[j]=Math.max(mx[j],v[i]);}accessors.push({bufferView:bi,componentType:5126,count:v.length/3,type:'VEC3',min:mn,max:mx});return accessors.length-1;}
const meshCache=new Map();
function mesh(shape,mat){let key=shape+'|'+mat;if(!meshCache.has(key)){let g=shapes[shape];const prim={attributes:{POSITION:add(g.attributes.position.array),NORMAL:add(g.attributes.normal.array)},material:matNames.indexOf(mat),mode:4};meshCache.set(key,meshes.length);meshes.push({name:key,primitives:[prim]});}return meshCache.get(key);}
const roots=[];for(const [i,{source,model}] of cat.entries()){const idx=nodes.length;roots.push(idx);let origin={name:model.type,translation:[(i%3)*45,0,-Math.floor(i/3)*45],children:[],extras:{sourceParcel:source.id,lotWidth:source.w,lotDepth:source.d,lotHeight:source.h}};nodes.push(origin);for(const [n,r] of model.rows.entries()){const [detail,material,shape,x,y,z,w,h,d,ry,rx,rz]=r;const q=new T.Quaternion().setFromEuler(new T.Euler(rx,ry,rz));origin.children.push(nodes.length);nodes.push({name:model.type+'.'+String(n).padStart(3,'0')+'.'+material,translation:[x,y,z],rotation:q.toArray(),scale:[w,h,d],mesh:mesh(shape,material),extras:{detail,sourceParcel:source.id}});}}
const gltf={asset:{version:'2.0',generator:'Cognisphere A9 source district-kit.mjs'},scene:0,scenes:[{name:'Six A9 representative buildings; not new knowledge objects',nodes:roots}],nodes,meshes,materials,accessors,bufferViews,buffers:[{byteLength:offset}]};
const j=Buffer.from(JSON.stringify(gltf)),jl=Math.ceil(j.length/4)*4,b=Buffer.alloc(28+jl+offset);b.writeUInt32LE(0x46546c67);b.writeUInt32LE(2,4);b.writeUInt32LE(b.length,8);b.writeUInt32LE(jl,12);b.write('JSON',16);b.fill(32,20,20+jl);j.copy(b,20);b.writeUInt32LE(offset,20+jl);b.writeUInt32LE(0x004e4942,24+jl);Buffer.concat(buffers).copy(b,28+jl);
const sha=createHash('sha256').update(b).digest('hex');if(process.argv.includes('--write'))await writeFile(new URL('six-buildings.glb',import.meta.url),b);console.log(JSON.stringify({sha,bytes:b.length,buildings:roots.length,parts:nodes.length-roots.length,materialShapePrototypes:meshes.length}));
