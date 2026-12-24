import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../../A6/three-webgpu/vendor/three-webgpu.r187.mjs';
import {placeAt,planetPoint} from '../../A8/runtime/world.mjs';
import {fixtureRegistry} from '../contract/registry.mjs';
import {createBuildingKit,describeBuilding} from '../generator/building.mjs';
import {createScaleStreamer,createScaleThreeAdapter} from './streaming.mjs';

const fill=(n,planetIds=['test.p1','test.p2','test.p3'])=>fixtureRegistry(n,{planetIds,staged:true}).list();
const pose=(r,altitude=5)=>({...r.plot,altitude});
const timeline=()=>({display:new Map(),begun:[],appended:[],released:0,aborted:0,disposed:0,
  begin(job){const b={job,rows:[],metrics:{renderObjects:0,instancedParts:0}};this.begun.push(b);return b},
  append(h,r){h.rows.push(r.knowledgeId);this.appended.push([h.job.tile.key,r.knowledgeId]);h.metrics.renderObjects++},
  finish(h){h.finished=true;return h},show(h,show){h.visible=show;if(show)this.display.set(h.job.tile.key,h);else if(this.display.get(h.job.tile.key)===h)this.display.delete(h.job.tile.key)},
  release(h){this.show(h,false);h.released=true;this.released++},abort(h){this.abortLast=h;this.aborted++;this.release(h)},dispose(){this.disposed++}
});
function flush(s,camera,max=2500){
  for(let i=0;i<max;i++){
    const m=s.tick(camera);
    if(!m.queued&&!m.inFlight&&!m.retiring)return m;
  }
  throw Error('stream queue did not empty');
}
function sum(x,f){return Object.values(x).reduce((a,b)=>a+b[f],0)}
function findBuilt(records,planet){return records.find(r=>r.planetId===planet&&r.stage>=2)}
const c={maxBuildSteps:4,maxSliceMs:3.5};

for(const n of [100,1000,10000]){
  test('real registry and generators: '+n+' recipes indexed without scanning them per frame',()=>{
    const records=fill(n), frozen=JSON.stringify(records), planet=records[0].planetId,
      adapter=timeline(), streamer=createScaleStreamer({records,planetId:planet,adapter,config:c,now:()=>0});
    const target=findBuilt(records,planet);
    streamer.setTarget(target.knowledgeId);
    const m=flush(streamer,pose(target));
    assert.equal(m.totalRecords,n);
    assert.ok(m.planetRecords>0&&m.planetRecords<n);
    assert.ok(sum(m.visibleByLOD,'assembledRecipes')>0);
    assert.ok(sum(m.visibleByLOD,'representedRecords')>=sum(m.visibleByLOD,'assembledRecipes'));
    assert.ok(m.visibleByLOD.near.tiles>0);
    assert.ok(m.total.scannedTiles<=256);
    assert.ok(m.total.scannedCells<800);
    assert.equal(m.total.plans,1);
    for(let i=0;i<150;i++){
      const q=streamer.tick({...pose(target),x:target.plot.x+(i%2?.02:0)});
      assert.equal(q.frame.scannedTiles,0);assert.equal(q.frame.buildSteps,0);
    }
    const rendered=adapter.begun.flatMap(j=>j.rows).slice(0,100);
    const byId=new Map(records.map(r=>[r.knowledgeId,r]));
    for(const id of rendered){
      const rec=byId.get(id), actual=describeBuilding(rec,{lod:'near'});
      assert.ok(actual.parts.length>=2);
      if(rec.stage===0)assert.ok(!actual.parts.some(p=>p.role==='roof'));
    }
    assert.equal(JSON.stringify(records),frozen);
    assert.deepEqual(streamer.getRecord(target.knowledgeId).plot,target.plot);
    streamer.dispose();assert.equal(adapter.display.size,0);assert.equal(adapter.disposed,1);
  });
}

test('route reversals cancel stale jobs, target takes priority, no other-planet residue',()=>{
  const records=fill(1200), first=records[0].planetId, second=records.find(r=>r.planetId!==first).planetId,
    camera=pose(findBuilt(records,first)), adapter=timeline();
  const streamer=createScaleStreamer({records,planetId:first,adapter,config:{...c,maxBuildSteps:1},now:()=>0});
  streamer.tick(camera);
  assert.ok(streamer.stats().inFlight);
  const far=records.filter(r=>r.planetId===first).sort((a,b)=>Math.hypot(b.plot.x-camera.x,b.plot.z-camera.z)-Math.hypot(a.plot.x-camera.x,a.plot.z-camera.z))[0];
  streamer.setTarget(far.knowledgeId);
  const s1=streamer.tick(camera);assert.equal(s1.frame.buildSteps,1);
  assert.equal(adapter.begun.at(-1).job.priority,-1e9);
  streamer.tick(camera);
  assert.equal(adapter.begun.at(-1).rows[0],far.knowledgeId);
  assert.ok(streamer.stats().total.cancelled>0);
  streamer.setPlanet(second);assert.equal(adapter.display.size,0);
  const t=findBuilt(records,second);
  streamer.setTarget(t.knowledgeId);
  const result=flush(streamer,pose(t));
  assert.equal(result.planetId,second);
  assert.ok(adapter.aborted>0);
  assert.ok([...adapter.display.values()].every(row=>row.job.tile.planetId===second));
  assert.equal(result.total.failed,0);
  streamer.dispose();assert.equal(adapter.display.size,0);
});

test('moves recycle old tiles and never exceed per-frame job or retired-buffer budgets',()=>{
  const records=fill(10000,['test.large']), adapter=timeline(), planet=records[0].planetId;
  const streamer=createScaleStreamer({records,planetId:planet,adapter,config:{maxBuildSteps:3,maxRetired:10,maxRetirePerTick:2,maxNearTiles:3},now:()=>0});
  const selected=[records[0],records[2600],records[7300],records[9996],records[0]];
  for(const r of selected){
    for(let i=0;;i++){
      assert.ok(i<2000);
      const m=streamer.tick({...pose(r),targetId:r.knowledgeId});
      assert.ok(m.residentByLOD.near<=3);
      assert.ok(m.frame.buildSteps<=3);
      assert.ok(m.retiring<=10);
      if(!m.queued&&!m.inFlight&&!m.retiring)break;
    }
    assert.ok([...adapter.display.values()].some(p=>p.rows.includes(r.knowledgeId)));
  }
  assert.ok(streamer.stats().total.released>0);
  assert.ok(streamer.stats().total.retireHighWater<=10);
  streamer.dispose();assert.equal(adapter.display.size,0);
});

test('rename keeps render objects; changed data removes outdated projection immediately',()=>{
  const records=fill(80,['test.single']), initial=findBuilt(records,records[0].planetId),adapter=timeline();
  const scale=createScaleStreamer({records,planetId:initial.planetId,adapter,now:()=>0});
  const p=pose(initial), m1=flush(scale,p), object=[...adapter.display.values()].find(j=>j.rows.includes(initial.knowledgeId));
  assert.ok(object);
  scale.setRecords(records.map(r=>r.knowledgeId===initial.knowledgeId?{...r,name:'更新名称'}:r));
  const m2=flush(scale,p);
  assert.equal(m1.total.buildsFinished,m2.total.buildsFinished);assert.equal(scale.getRecord(initial.knowledgeId).name,'更新名称');
  assert.equal(object.visible,true);
  scale.setRecords(records.filter(r=>r.knowledgeId!==initial.knowledgeId));
  assert.ok(!object.visible);assert.equal(scale.getRecord(initial.knowledgeId),null);
  flush(scale,p);assert.ok(![...adapter.display.values()].some(j=>j.rows.includes(initial.knowledgeId)));
  scale.dispose();
});

test('soft time slice yields between units; errors retain recoverable state and retry is explicit',()=>{
  const records=fill(40,['test.single']), r=findBuilt(records,records[0].planetId),adapter=timeline();
  const original=adapter.append;
  let time=0,fail=true;
  adapter.append=function(...arg){time+=6;if(fail){fail=false;throw new Error('test-only allocation rejection')}return original.apply(this,arg)};
  const s=createScaleStreamer({records,planetId:r.planetId,adapter,config:{maxBuildSteps:10,maxSliceMs:2,maxNearTiles:1,maxMidTiles:0,maxFarTiles:0},now:()=>time});
  const m=s.tick(pose(r));
  assert.ok(m.frame.buildSteps<=2&&m.frame.sliceMs===6&&m.total.failed===1);
  assert.match(m.total.lastError,/test-only/);
  assert.equal(s.tick(pose(r)).frame.buildSteps,0);
  s.retryFailed();
  assert.ok(flush(s,pose(r)).visibleByLOD.near.tiles>0);
  s.dispose();
});

test('actual Three r187 CPU geometry, tangent coordinates, mid instances, far aggregates, shared disposal',()=>{
  assert.equal(T.REVISION,'187');
  const records=fill(1600,['test.single']),r=findBuilt(records,records[0].planetId),scene=new T.Scene(), kit=createBuildingKit(T);
  let materialDisposed=0,geoDisposed=0,instanceDisposed=0;
  Object.values(kit.geometry).forEach(g=>g.addEventListener('dispose',()=>geoDisposed++));
  Object.values(kit.material).forEach(m=>m.addEventListener('dispose',()=>materialDisposed++));
  const ad=createScaleThreeAdapter({THREE:T,parent:scene,kit,ownsKit:true,placeRecord:(g,row)=>placeAt(T,g,row.plot.x,22,row.plot.z)});
  const s=createScaleStreamer({records,planetId:r.planetId,adapter:ad,config:{maxNearTiles:3},now:()=>0});
  s.setTarget(r.knowledgeId);
  const m=flush(s,pose(r));
  assert.ok(m.visibleByLOD.near.tiles&&m.visibleByLOD.mid.tiles&&m.visibleByLOD.far.tiles);
  assert.ok(m.visibleByLOD.mid.instancedParts>0&&m.visibleByLOD.far.instancedParts>0);
  const near=ad.root.children.find(g=>g.visible&&g.userData.scaleTile.lod==='near'&&g.children.some(p=>p.userData.scaleRows?.some(x=>x.knowledgeId===r.knowledgeId)));
  assert.ok(near);
  const roof=near.children.find(p=>p.isInstancedMesh&&p.userData.scaleRows?.some(x=>x.knowledgeId===r.knowledgeId&&x.role==='roof'));
  assert.ok(roof);
  const roofIndex=roof.userData.scaleRows.findIndex(x=>x.knowledgeId===r.knowledgeId&&x.role==='roof');
  assert.equal(ad.resolveHit({object:roof,instanceId:roofIndex}).knowledgeId,r.knowledgeId);
  assert.equal(ad.resolveHit({object:roof,instanceId:roofIndex}).role,'roof');
  const g=ad.setExpanded(r.knowledgeId);
  assert.ok(g&&g.children.some(x=>x.name==='roof'));
  const world=new T.Vector3();g.getWorldPosition(world);assert.ok(world.distanceTo(new T.Vector3(...planetPoint(r.plot.x,22,r.plot.z)))<1e-7);
  assert.equal(ad.resolveHit({object:g.children[0]}).knowledgeId,r.knowledgeId);
  assert.ok(!roof.userData.scaleRows.some(x=>x.knowledgeId===r.knowledgeId));
  ad.setExpanded(null);assert.ok(roof.userData.scaleRows.some(x=>x.knowledgeId===r.knowledgeId&&x.role==='roof'));
  const mid=ad.root.children.find(k=>k.visible&&k.userData.scaleTile.lod==='mid');
  const mesh=mid.children.find(k=>k.isInstancedMesh);
  assert.ok(mesh.count>0);
  assert.equal(ad.resolveHit({object:mesh,instanceId:0}).knowledgeId,mesh.userData.scaleRows[0].knowledgeId);
  const far=ad.root.children.find(k=>k.visible&&k.userData.scaleTile.lod==='far');
  assert.equal(ad.resolveHit({object:far.children[0],instanceId:0}).aggregate,true);
  mesh.addEventListener('dispose',()=>instanceDisposed++);
  ad.root.visible=false;
  assert.equal(ad.resolveHit({object:roof,instanceId:0}),null);
  ad.root.visible=true;
  s.setPlanet('unloaded');flush(s,pose(r));
  assert.ok(instanceDisposed>0);assert.equal(materialDisposed,0);assert.equal(geoDisposed,0);assert.equal(ad.root.children.length,0);
  s.dispose();s.dispose();
  assert.equal(materialDisposed,Object.values(kit.material).length);
  assert.equal(geoDisposed,Object.values(kit.geometry).length);
  assert.equal(scene.children.length,0);
});

test('stage zero yields plot but not completed structure in every LOD',()=>{
  const seed=fill(80,['test.stage'])[0];
  const records=[{...seed,stage:0}];
  for(const [tier,altitude] of [['near',3],['mid',135],['far',270]]){
    const scene=new T.Scene(),kit=createBuildingKit(T);
    const a=createScaleThreeAdapter({THREE:T,parent:scene,kit,ownsKit:true});
    const s=createScaleStreamer({records,planetId:seed.planetId,adapter:a,now:()=>0});
    const m=flush(s,pose(seed,altitude));
    assert.equal(m.visibleByLOD[tier].stageZeroPlots,1);
    assert.equal(m.visibleByLOD[tier].structures,0);
    assert.ok(describeBuilding(records[0],{lod:tier}).parts.every(p=>['parcel','earth','survey'].includes(p.role)));
    s.dispose();
  }
});

test('index preparation is sliced and commits only the newest entire detached snapshot',async()=>{
  const initial=fill(20,['test.single']), pending=fill(300,['test.single']), adapter=timeline();
  const s=createScaleStreamer({records:initial,planetId:'test.single',adapter,now:()=>0});
  let resume, yields=0;
  const old=s.setRecordsAsync(pending,{yieldEvery:3,schedule:()=>{yields++;return new Promise(resolve=>{resume=resolve})}});
  assert.equal(yields,1);assert.equal(s.stats().totalRecords,20);
  const next=fill(80,['test.single']);
  assert.equal(await s.setRecordsAsync(next,{yieldEvery:5,schedule:async()=>{yields++}}),80);
  resume();assert.equal(await old,null);
  assert.equal(s.stats().totalRecords,80);
  const stop=new AbortController();
  const cancelled=s.setRecordsAsync(pending,{signal:stop.signal,yieldEvery:4,schedule:async()=>stop.abort()});
  assert.equal(await cancelled,null);assert.equal(s.stats().totalRecords,80);
  assert.ok(yields>5);s.dispose();
});

test('above city use actual far recipes, keep 3D dormant beyond the level horizon',()=>{
  const records=fill(100,['test.sky']), r=findBuilt(records,'test.sky'), adapter=timeline();
  const s=createScaleStreamer({records,planetId:'test.sky',adapter,now:()=>0});
  const sky=flush(s,pose(r,700));
  assert.equal(sky.visibleByLOD.near.tiles,0);assert.equal(sky.visibleByLOD.mid.tiles,0);
  assert.ok(sky.visibleByLOD.far.structures>0);
  const orbit=flush(s,pose(r,46000));
  assert.equal(sum(orbit.visibleByLOD,'tiles'),0);assert.equal(orbit.frame.scannedTiles,0);assert.ok(orbit.total.released>0);
  const invalid=s.tick({x:1e100,z:8,altitude:0});assert.equal(invalid.frame.scannedCells,0);
  s.dispose();
});

test('art2 near batches preserve every real triangle transform and opaque shadow, transparent sorting and door role',()=>{
  const records=fill(4,['test.art2']).map((r,i)=>({...r,recipe:{...r.recipe,artRevision:2},plot:{x:24*(i%2),z:24*Math.floor(i/2)},stage:4}));
  const scene=new T.Scene(),kit=createBuildingKit(T),
    a=createScaleThreeAdapter({THREE:T,parent:scene,kit,ownsKit:true,placeRecord:(g,row)=>placeAt(T,g,row.plot.x,27,row.plot.z)});
  const s=createScaleStreamer({records,planetId:records[0].planetId,adapter:a,now:()=>0});
  const m=flush(s,{x:12,z:12,altitude:4}), near=m.visibleByLOD.near;
  assert.equal(near.assembledRecipes,4);
  const byPart=new Map(),peers=[];
  for(const tile of a.root.children){
    if(!tile.visible||tile.userData.scaleTile.lod!=='near')continue;
    for(const mesh of tile.children){
      if(mesh.isInstancedMesh){
        assert.equal(mesh.material.transparent,false);
        assert.equal(mesh.castShadow,true);
        for(const [i,row] of mesh.userData.scaleRows.entries()){
          assert.equal(byPart.has(row.knowledgeId+'|'+row.partIndex),false);
          byPart.set(row.knowledgeId+'|'+row.partIndex,{mesh,i,row});
        }
        peers.push(mesh);
      }else{
        const row=mesh.userData.scalePart;
        assert.ok(row&&mesh.isMesh&&mesh.material.transparent&&!mesh.castShadow);
        byPart.set(row.knowledgeId+'|'+row.partIndex,{mesh,i:null,row});
      }
    }
  }
  a.root.updateMatrixWorld(true);
  const expect=new T.Object3D(),base=new T.Object3D(),found=new T.Matrix4(),actualWorld=new T.Matrix4();
  let total=0,glass=0,door=null;
  for(const rec of records){
    placeAt(T,base,rec.plot.x,27,rec.plot.z);base.updateMatrix();
    const {parts}=describeBuilding(rec,{lod:'near'});
    assert.ok(parts.length>100);
    total+=parts.length;
    for(let i=0;i<parts.length;i++){
      const p=parts[i],key=rec.knowledgeId+'|'+i,k=byPart.get(key);
      assert.ok(k,'missing real part '+key);
      assert.equal(k.row.role,p.role);assert.equal(k.row.stage,4);
      assert.equal(k.mesh.geometry,kit.geometry[p.shape]);assert.equal(k.mesh.material,kit.material[p.material]);
      expect.position.fromArray(p.position);expect.rotation.set(...p.rotation);expect.scale.fromArray(p.scale);expect.updateMatrix();
      const wanted=expect.matrix.clone().premultiply(base.matrix);
      if(k.i==null){glass++;actualWorld.copy(k.mesh.matrixWorld)}
      else{k.mesh.getMatrixAt(k.i,found);actualWorld.copy(found).premultiply(k.mesh.matrixWorld)}
      assert.ok(wanted.elements.every((v,j)=>Math.abs(v-actualWorld.elements[j])<2e-4),key+' transform changed');
      if(!door&&p.role==='door-jamb')door={...k,matrix:actualWorld.clone()};
    }
  }
  assert.equal(byPart.size,total);
  assert.equal(near.assembledParts,total);assert.equal(near.presentedParts,total);
  assert.equal(near.transparentParts,glass);
  assert.ok(near.renderObjects<total*.5,'near should save at least half of the pre-batch object count');
  assert.ok(peers.some(mesh=>new Set(mesh.userData.scaleRows.map(r=>r.knowledgeId)).size>1),'batch cross-building parts');
  assert.ok(door&&door.i!=null);
  const point=new T.Vector3(0,0,.5).applyMatrix4(door.matrix);
  const normal=new T.Vector3(0,0,1).transformDirection(door.matrix);
  const ray=new T.Raycaster(point.clone().addScaledVector(normal,.45),normal.clone().negate());
  const exact=ray.intersectObject(door.mesh).find(h=>h.instanceId===door.i);
  assert.ok(exact&&Number.isInteger(exact.faceIndex),'real portal jamb triangle');
  assert.equal(a.resolveHit(exact).knowledgeId,door.row.knowledgeId);
  assert.equal(a.resolveHit(exact).role,'door-jamb');
  assert.equal(a.resolveHit({object:door.mesh,instanceId:door.mesh.count}),null);
  s.dispose();
});

test('single-target replay and recipe preview suspend only target parts without rewriting data or exposing stale identity',()=>{
  const records=fill(4,['test.art2']).map((r,i)=>({...r,recipe:{...r.recipe,artRevision:2},plot:{x:24*(i%2),z:24*Math.floor(i/2)},stage:i===0?3:i===1?0:4}));
  const scene=new T.Scene(),kit=createBuildingKit(T),a=createScaleThreeAdapter({THREE:T,parent:scene,kit,ownsKit:true}),
    s=createScaleStreamer({records,planetId:records[0].planetId,adapter:a,now:()=>0});
  const original=s.getRecord(records[0].knowledgeId), id=original.knowledgeId, pending=records[1].knowledgeId;
  const m=flush(s,{x:12,z:12,altitude:3}), initial=m.visibleByLOD.near;
  const matches=target=>a.root.children.flatMap(tile=>tile.children.filter(m=>m.isInstancedMesh).flatMap(m=>m.userData.scaleRows??[])).filter(row=>row.knowledgeId===target);
  const initialMatches=matches(id);
  assert.ok(initialMatches.length>90);assert.ok(matches(records[2].knowledgeId).length>90);
  const g=a.setReplay(id,0);
  assert.ok(g?.userData.scaleExpanded);assert.equal(matches(id).length,0);
  const first=g.children.filter(m=>m.visible);
  assert.ok(first.length>0);
  assert.ok(first.every(m=>a.resolveHit({object:m})?.knowledgeId===id));
  assert.equal(s.stats().visibleByLOD.near.expandedParts,first.length);
  assert.equal(a.setReplay(id,1),g,'group reused through frames');
  const full=g.children.filter(m=>m.visible);
  assert.equal(full.length,describeBuilding(original,{lod:'near'}).parts.length);
  assert.ok(full.length>=first.length);
  assert.equal(matches(id).length,0);
  assert.ok(matches(records[2].knowledgeId).length>90);
  a.setReplay(id,null);
  assert.equal(g.parent,null);
  assert.deepEqual(matches(id),initialMatches);
  assert.equal(s.stats().visibleByLOD.near.renderObjects,initial.renderObjects);
  const recipe={...original.recipe,archetype:original.recipe.archetype==='rotunda'?'terrace':'rotunda'};
  const alt=a.setRecipePreview(id,recipe);
  assert.ok(alt?.userData.scaleExpanded);assert.equal(matches(id).length,0);
  assert.equal(JSON.stringify(s.getRecord(id)),JSON.stringify(original));
  assert.throws(()=>a.setRecipePreview(id,{...recipe,version:999}),/Unsupported/);
  assert.equal(alt.parent?.visible,true);
  a.setRecipePreview(id,null);assert.deepEqual(matches(id),initialMatches);
  const pendingGroup=a.setReplay(pending,.9);
  assert.ok(pendingGroup.children.filter(m=>m.visible).every(m=>['parcel','earth','survey'].includes(m.name)));
  a.setReplay(pending,null);assert.equal(s.getRecord(pending).stage,0);
  s.dispose();
});

test('persisted artRevision remains stable until explicit approved recipe replacement',()=>{
  const old=fill(1,['test.legacy'])[0], record={...old,stage:4,recipe:{...old.recipe,artRevision:1}},
    scene=new T.Scene(),kit=createBuildingKit(T),ad=createScaleThreeAdapter({THREE:T,parent:scene,kit,ownsKit:true});
  const s=createScaleStreamer({records:[record],planetId:record.planetId,adapter:ad,now:()=>0});
  const before=flush(s,pose(record)),parts=describeBuilding(record,{lod:'near'}).parts.length;
  assert.equal(before.visibleByLOD.near.assembledParts,parts);
  assert.ok(parts<100);
  s.setRecords([{...record,name:'仅改标题'}]);const renamed=flush(s,pose(record));
  assert.equal(renamed.total.buildsFinished,before.total.buildsFinished);
  assert.equal(renamed.visibleByLOD.near.assembledParts,parts);
  const next={...record,recipe:{...record.recipe,artRevision:2}};
  s.setRecords([next]);const after=flush(s,pose(record));
  assert.ok(after.visibleByLOD.near.assembledParts>100);
  assert.equal(after.visibleByLOD.near.assembledParts,describeBuilding(next,{lod:'near'}).parts.length);
  assert.deepEqual(s.getRecord(record.knowledgeId).plot,record.plot);s.dispose();
});
