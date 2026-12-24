import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../../A6/three-webgpu/vendor/three-webgpu.r187.mjs';
import {createWorkspace} from './workspace.mjs';
import {stageSequence,makeProbes} from './workbench.mjs';
import {offlineComparison} from './offline-review.mjs';
import {SITES} from '../../A9/runtime/site-plan.mjs';
import {placeAt} from '../../A8/runtime/world.mjs';
function shaped(){
 const chart=new T.Scene(),starScene=new T.Scene();
 function row(id,pos,root,role){const group=new T.Group();group.position.fromArray(pos);root.add(group);return {id,label:id,object:group,role}}
 const core=row('CORE',[-10,2,1],chart,'cognition-core'),
  ai=row('G-AI',[8,-1,2],chart,'admitted-galaxy'),math=row('G-MATH',[-12,3,1],chart,'admitted-galaxy'),
  other=row('G-SYSTEMS',[12,7,1],chart,'admitted-galaxy'),
  planet=row('P-ML-01',[13.6,0.32,6.5],starScene,'branch'),star=row('S-AI-00',[0,0,0],starScene,'management-star'),
  extra=row('sample-extra',[-7,0,4],starScene,'sample-planet');
 const g={scene:starScene,camera:new T.PerspectiveCamera(),targets:[planet,star,extra]},atlas={
  universe:{scene:chart,targets:[core,ai,math,other]},
  galaxy:g,galaxies:{'G-AI':g},planet:{id:planet.id,center:planet.object.position.toArray(),radius:2.45},preview:{sharedGeometry:true}};
 const world={previewInto:(parent,r,cfg)=>{assert.equal(cfg.includeCity,false);const m=new T.Mesh(new T.SphereGeometry(r));parent.add(m);return {sharedGeometry:true}}};
 return {atlas,world};
}
test('blank at boot, explicit planet keeps canonical visual identity, only authorized knowledge enters the review projection',async()=>{
 const {atlas,world}=shaped(),x=createWorkspace(T,atlas,world);
 assert.deepEqual(x.describe().visibleGalaxies,[]);
 const domain={id:'P-LOGICAL-1',parentId:'G-LOGICAL-1',starId:'S-LOGICAL-1',name:'机器学习',seed:23};
 await x.accept({domain,scope:'personal',created:[{kind:'planet',id:domain.id}],unselected:['not-admitted']});
 assert.deepEqual(x.describe().visibleGalaxies,['G-AI']);assert.deepEqual(x.filter(atlas.galaxy.targets).map(r=>r.id),['P-ML-01','S-AI-00']);
 await x.accept({domain,scope:'personal',created:[{kind:'knowledge',id:'K-1',parentId:domain.id,name:'线性回归'}],unselected:['K-2']});
 assert.deepEqual(x.planetFor('G-AI').authorizedKnowledge,[{id:'K-1',name:'线性回归'}]);
 assert.equal(x.describe().admitted.length,1);
});
test('new sector has a separately identified genuine 3D scene, one management star, and no duplicate AI node',async()=>{
 const {atlas,world}=shaped(),x=createWorkspace(T,atlas,world);
 const domain={id:'new-planet',parentId:'new-sector',starId:'new-star',name:'光藻种植',seed:8341};
 const d=await x.accept({domain,created:[{id:domain.id,kind:'planet'}],unselected:['candidate']});
 assert.equal(d.template,'generic');assert.deepEqual(x.describe().visibleGalaxies,['new-sector']);
 assert.notEqual(atlas.galaxies['new-sector'].scene,atlas.galaxy.scene);
 assert.deepEqual(atlas.galaxies['new-sector'].targets.map(a=>a.id),['new-star','new-planet']);
 assert.equal(x.planetFor('new-sector').planetId,'new-planet');
 assert.equal(x.planetFor('G-AI'),null);
});
test('true A9 persisted projections and identical site across five phases',()=>{
 for(const t of ['ai','generic']){
  const plots=stageSequence(t).map(v=>v.growth.plots.find(q=>q.siteId===SITES[t].id));
  assert.deepEqual(plots.map(p=>p.phase),[0,1,2,3,4]);
  assert.equal(plots[1].mastery,null);assert.equal(plots[2].mastery,100);
  assert.ok(plots.every(p=>String(p.position)===String(plots[0].position)));
 }
});
test('A9 reopens only eligible completed engineering and never duplicates reward receipt',()=>{
 const {summary:r}=offlineComparison();
 assert.deepEqual(r.rewardReceipts,[2,2,2]);
 assert.deepEqual(r.items.map(x=>x.plotId),[SITES.ai.id]);
 const states=(x)=>[SITES.ai,SITES.matrix,SITES.west].map(y=>x.find(p=>p.id===y.id).status);
 assert.deepEqual(states(r.before),['authorized','pendingAudit','waiting']);
 assert.deepEqual(states(r.reopen),['complete','pendingAudit','waiting']);
 assert.deepEqual(r.after,r.reopen);
});
test('logic scale is actual allocated instancing, never fake full assets or visible pixels',()=>{
 const probes=makeProbes(T,{parent:new T.Scene(),ground:()=>({height:1}),placeAt});
 assert.equal(probes.describe().drawnInstances,0);
 for(const n of [100,1000,10000]){
  assert.equal(probes.set(n),true);assert.equal(probes.mesh.count,n);
  assert.equal(probes.describe().instancedCount,n);assert.equal(probes.describe().drawnInstances,0);
 }
 assert.equal(probes.set(999),false);probes.dispose();
});
