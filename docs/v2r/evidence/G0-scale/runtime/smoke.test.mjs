import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../../A6/three-webgpu/vendor/three-webgpu.r187.mjs';
import {createBuildingKit,describeBuilding} from '../generator/building.mjs';
import {createScaleStreamer,createScaleThreeAdapter} from '../streaming/streaming.mjs';
import {createLearningFixture} from '../learning/fixture.mjs';
import {placeAt,planetPoint,tangentAt} from '../../A8/runtime/world.mjs';
import {createNavigation} from './nav-scale.mjs';
import {makeScaleRoute} from './scale-pressure.mjs';
import {sampleTerrain} from '../../A8/terrain/terrain.mjs';
import {buildScaleFixture,TIERS,PLANETS,plotFoundation,terrainRoad,nearestVisibleOpaque} from './scale-data.mjs';

const fixture=buildScaleFixture(),kit=createBuildingKit(T);
test('Real programmatic recipes × routes; independent 90k capacity plus 10k projected read-only records',()=>{
 assert.equal(fixture.persistentWrites,0);
 assert.deepEqual(TIERS.map(n=>fixture.records.slice(0,n).length),[100,1000,10000]);
 assert.equal(new Set(fixture.records.map(r=>r.knowledgeId)).size,10000);
 assert.equal(new Set(fixture.records.map(r=>JSON.stringify([r.planetId,r.plot]))).size,10000);
 assert.deepEqual(new Set(fixture.records.map(r=>r.planetId)),new Set(PLANETS.map(p=>p.id)));
 assert.ok(fixture.records.every(r=>!sampleTerrain(r.plot.x,r.plot.z).water&&r.recipe.version===1));
 const named=fixture.records.find(r=>r.name==='缓存组索引');
 assert.deepEqual([named.knowledgeId,named.planetId,named.topicName],['G0S:k6','G0S:P-CSAPP','存储与缓存']);
 assert.equal(createLearningFixture({count:90000}).recordCount,90000);
 assert.equal(createLearningFixture({mappedRecords:fixture.records,count:10000}).mappedInputCount,10000);
 for(const d of fixture.districts.slice(0,10)){
  const road=terrainRoad(sampleTerrain,planetPoint,d);
  assert.ok(road.length>100&&road.length%9===0&&road.every(Number.isFinite));
 }
});
test('Actual structured geometry hit at generated door; real opaque obstruction and hidden/clear controls',()=>{
 const target=fixture.records.find(r=>r.knowledgeId==='G0S:k6');
 const scope=new T.Scene();
 const y=r=>plotFoundation(sampleTerrain,r.plot.x,r.plot.z).elevation;
 const body=(obj,r)=>placeAt(T,obj,r.plot.x,y(r),r.plot.z);
 const adapter=createScaleThreeAdapter({THREE:T,parent:scope,kit,placeRecord:body});
 const r=createScaleStreamer({records:fixture.records.slice(0,100),planetId:target.planetId,adapter,
  config:{maxSliceMs:8,maxBuildSteps:10}});
 const [ax,ay,az]=describeBuilding(target,{lod:'near'}).parts.find(p=>p.role==='door-jamb'&&p.position[0]>0).position;
 const {x,z}=target.plot,e=y(target),ex=x+ax+.62,ez=z+az+4.42,ey=Math.max(e+ay+.59,sampleTerrain(ex,ez).height+2.1);
 const at=new T.Vector3(...planetPoint(ex,ey,ez)),goal=new T.Vector3(...planetPoint(x+ax,e+ay,z+az)),dir=goal.clone().sub(at).normalize();
 r.setTarget(target.knowledgeId);
 for(let i=0;i<90;i++)r.tick({x:ex,z:ez,altitude:ey-sampleTerrain(ex,ez).height});
 scope.updateMatrixWorld(true);
 const sorter=new T.Raycaster(at,dir);
 const entries=sorter.intersectObjects(adapter.root.children.filter(o=>o.visible),true);
 const witness=entries.find(x=>adapter.resolveHit(x)?.knowledgeId===target.knowledgeId&&(adapter.resolveHit(x)?.role??x.object.name)==='door-jamb');
 assert.ok(witness,'expected actual near door geometry');
 assert.ok(witness.distance>=3&&witness.distance<=5,'real triangle distance '+witness.distance);
 assert.equal(adapter.resolveHit(witness)?.buildingId,target.buildingId);
 const blocker=new T.Mesh(new T.BoxGeometry(.9,.9,.9),new T.MeshStandardMaterial());
 blocker.position.copy(at).addScaledVector(dir,2.5);scope.add(blocker);
 scope.updateMatrixWorld(true);
 assert.ok(nearestVisibleOpaque(sorter,[blocker])<witness.distance);
 blocker.visible=false;assert.equal(nearestVisibleOpaque(sorter,[blocker]),Infinity);
 blocker.visible=true;blocker.material.transparent=true;blocker.material.opacity=.2;
 assert.equal(nearestVisibleOpaque(sorter,[blocker]),Infinity);
 blocker.geometry.dispose();blocker.material.dispose();r.dispose();kit.dispose();
});
test('Retarget an explicit scale inspection without stacking duplicate location layers; true original is preserved',()=>{
 const n=createNavigation({workspaceId:'isolated',initial:{layer:'universe',entityId:null,display:'universe',camera:{x:0}}});
 n.enter({layer:'surface',entityId:'planet-a',display:'surface',camera:{x:1}},{causeId:'explicit-location'});
 const id=n.describe().entryId;
 for(let i=1;i<6;i++)n.retargetSurface({layer:'surface',entityId:'planet-'+i,display:'surface',camera:{x:i}},{causeId:'explicit-retarget',expectEntryId:id});
 assert.equal(n.describe().historyDepth,1);assert.equal(n.describe().entryId,id);
 assert.equal(n.current().entityId,'planet-5');assert.equal(n.describe().events.filter(e=>e.kind==='retarget').length,5);
 assert.equal(n.back({causeId:'return'}).camera.x,0);
});
test('18-second dense programmed city loop retains distinct poses and actual ground clearance',()=>{
 const r=fixture.records.find(r=>r.knowledgeId==='G0S:k6'),route=makeScaleRoute(r,sampleTerrain);
 assert.equal(route.durationMs,18000);
 assert.equal(route.waypoints.length,7);
 const a=route.poseAt(0),b=route.poseAt(9000);assert.ok(Math.hypot(a.position[0]-b.position[0],a.position[2]-b.position[2])>100);
 for(let ms=0;ms<=18000;ms+=120){
  const {position:[x,h,z],target}=route.poseAt(ms);assert.ok(h>sampleTerrain(x,z).height+30);assert.ok(target.every(Number.isFinite));
 }
});

