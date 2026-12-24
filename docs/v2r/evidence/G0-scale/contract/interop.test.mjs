import test from 'node:test';
import assert from 'node:assert/strict';
import {fixtureRegistry,createRegistry} from './registry.mjs';
import {describeBuilding,VERSION} from '../generator/building.mjs';

test('S-B serialized v1 records feed the real S-C module without rewriting identity or geometry',t=>{
  const source=fixtureRegistry(10000,{staged:true,planetIds:['test.p1','test.p2','test.p3']});
  const reopened=createRegistry({snapshot:JSON.stringify(source.serialize())});
  const hashes=new Set(),byStage=[0,0,0,0,0];
  let nearParts=0;
  for(const row of reopened.list()){
    assert.equal(row.recipe.version,VERSION);
    const d=describeBuilding(row,{lod:'near'});
    assert.equal(d.knowledgeId,row.knowledgeId);assert.equal(d.stage,row.stage);
    assert.ok(d.parts.some(p=>p.role==='parcel'));
    assert.equal(d.parts.some(p=>p.role==='foundation'),row.stage>0);
    assert.equal(d.parts.some(p=>p.role==='roof'),row.stage>=2);
    assert.equal(d.parts.some(p=>p.role==='beacon'),row.stage===4);
    byStage[row.stage]++;nearParts+=d.parts.length;
    if(row.stage>=2&&hashes.size<256)hashes.add(JSON.stringify(d.parts));
  }
  assert.equal(byStage.reduce((a,b)=>a+b,0),10000);
  assert.ok(byStage.every(v=>v>0)&&hashes.size>=128);
  assert.equal(source.size,reopened.size);
  t.diagnostic(JSON.stringify({records:reopened.size,byStage,nearPartDescriptors:nearParts,distinctPartCombinations:hashes.size,
    districtConnections:reopened.districts().filter(d=>d.connection).length,actualGpuObjects:0,meaning:'CPU building descriptors, not browser meshes'}));
});


test('explicit approved appearance change reaches S-C; undo restores the same descriptor',()=>{
  const r=fixtureRegistry(12,{staged:true}),row=r.list().find(x=>x.stage>=2);
  const before=describeBuilding(row,{lod:'near'}),key='S05_INTEROP';
  const nextStyle=['jade','copper','slate'].find(s=>s!==row.recipe.style);
  const draft=r.previewRecipe(row.knowledgeId,{style:nextStyle,components:{window:(row.recipe.components.window+1)%3}});
  assert.deepEqual(describeBuilding(r.get(row.knowledgeId),{lod:'near'}),before);
  r.commitRecipe(draft,{approved:true,idempotencyKey:key});
  const current=r.get(row.knowledgeId);
  const after=describeBuilding(current,{lod:'near'});
  assert.notDeepEqual(after.parts,before.parts);
  assert.equal(after.stage,before.stage);assert.equal(after.knowledgeId,before.knowledgeId);
  assert.deepEqual(current.plot,row.plot);
  const restored=createRegistry({snapshot:r.serialize()});
  assert.deepEqual(describeBuilding(restored.get(row.knowledgeId),{lod:'near'}),after);
  restored.commitUndo(restored.previewUndo(key),{approved:true,idempotencyKey:key+':undo'});
  assert.deepEqual(describeBuilding(restored.get(row.knowledgeId),{lod:'near'}),before);
});


test('original unversioned S-C art is unchanged on restoration; explicit artRevision 2 then applies and is reversible',()=>{
  const source=fixtureRegistry(12,{staged:true,recipeFactory:(row,seed)=>({
    version:1,artRevision:1,seed,archetype:'rotunda',style:'jade',components:{window:0,roof:0,equipment:0}
  })});
  const row=source.list().find(x=>x.stage===4);
  const oldSnapshot=source.serialize();
  for(const recorded of oldSnapshot.records)delete recorded.recipe.artRevision;
  const legacyRow=oldSnapshot.records.find(x=>x.knowledgeId===row.knowledgeId);
  const before=describeBuilding(legacyRow,{lod:'near'});
  const r=createRegistry({snapshot:oldSnapshot});
  assert.equal(r.get(row.knowledgeId).recipe.artRevision,1);
  assert.deepEqual(describeBuilding(r.get(row.knowledgeId),{lod:'near'}),before);
  const draft=r.previewRecipe(row.knowledgeId,{artRevision:2});
  r.commitRecipe(draft,{approved:true,idempotencyKey:'art2'});
  const upgraded=r.get(row.knowledgeId),after=describeBuilding(upgraded,{lod:'near'});
  assert.equal(upgraded.recipe.artRevision,2);assert.notDeepEqual(after.parts,before.parts);
  assert.deepEqual(upgraded.plot,row.plot);assert.equal(upgraded.stage,row.stage);
  const reopened=createRegistry({snapshot:r.serialize()});
  assert.deepEqual(describeBuilding(reopened.get(row.knowledgeId),{lod:'near'}),after);
  reopened.commitUndo(reopened.previewUndo('art2'),{approved:true,idempotencyKey:'art1'});
  assert.deepEqual(describeBuilding(reopened.get(row.knowledgeId),{lod:'near'}),before);
});

