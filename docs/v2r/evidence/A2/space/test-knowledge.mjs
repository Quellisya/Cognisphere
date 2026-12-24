import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createKnowledgeSpace,getKnowledgeContent} from './knowledge-space.mjs';
const vendor=new URL('../../A8/runtime/vendor/three.r187.js',import.meta.url);
const T=await import('data:text/javascript;base64,'+(await readFile(vendor)).toString('base64'));
for(const id of ['K-ATTN','K-MATMUL','K-OTHER']){
 const room=createKnowledgeSpace(T,{knowledgeId:id}),spec=getKnowledgeContent(id),cam=new T.PerspectiveCamera(49,1.6,.1,100);
 cam.position.fromArray(room.cameraPose.position);cam.lookAt(...room.cameraPose.target);cam.updateMatrixWorld();room.root.updateMatrixWorld(true);
 let meshes=0;room.root.traverse(o=>{if(o.isMesh)meshes++;});assert(meshes>100);
 let seen=new Set();
 for(let p of room.picks){if(seen.has(p.id))continue;seen.add(p.id);let world=p.object.getWorldPosition(new T.Vector3()),ndc=world.clone().project(cam),ray=new T.Raycaster();ray.setFromCamera({x:ndc.x,y:ndc.y},cam);assert(ray.intersectObject(p.object).length);assert.equal(ray.intersectObjects(room.picks.map(q=>q.object),false)[0].object.userData.pickId,p.id);assert(Math.abs(ndc.x)<1 && Math.abs(ndc.y)<1);assert.equal(room.select(p.id).id,p.id);}
 assert.equal(seen.size,7);assert.equal(room.select('not-an-id'),null);
 room.setFocused(true);assert(room.describe().focused);let a=room.describe().selected.id;room.update(77);room.setFocused(false);assert.equal(room.describe().selected.id,a);room.update(78);assert.equal(room.describe().knowledgeId,id);
 console.log(id,spec.theme,'mesh parts',meshes,'distinct ray-tested semantic targets',seen.size);room.dispose();room.dispose();
}