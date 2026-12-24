import assert from 'node:assert/strict';
import {performance} from 'node:perf_hooks';
import {writeFileSync} from 'node:fs';
import {createKnowledgeIndex,getTodayQueue} from './knowledge-index.mjs';
import {createLearningFixture,fixtureContent,FIXTURE_CLOCK} from './fixture.mjs';
import {fixtureRegistry} from '../contract/registry.mjs';

const checks=[];
function check(name,fn){fn();checks.push(name);}
const reg=fixtureRegistry(10000,{staged:false}),before=JSON.stringify(reg.list()),fixture=createLearningFixture({mappedRecords:reg.list(),count:100000});
const start=performance.now(),index=createKnowledgeIndex(fixture.records),buildMs=performance.now()-start;
const count=index.describe();
check('100000 independent IDs / 10000 real registry projections / 90000 index-only',()=>{
 assert.deepEqual(count,{records:100000,mapped:10000,indexOnly:90000,ignored:0,duplicates:0,revision:100000});
 assert.equal(fixture.recordCount,100000);
 assert.equal(fixture.indexOnlyCount,90000);
 const records=reg.list();
 for(const ordinal of [0,1,41,999,9999]){
  const x=records[ordinal],r=index.get(x.knowledgeId);
  assert.equal(r.knowledgeId,x.knowledgeId);
  assert.equal(r.buildingId,x.buildingId);
  assert.deepEqual(r.plot,{x:x.plot.x,z:x.plot.z});
  assert.equal(r.districtId,x.districtId);
  assert.equal(r.planetId,x.planetId);
 }
 assert.equal(index.get('G0-IDX-090000').plot,null);
 assert.equal(index.get('G0-IDX-090000').canLocate,false);
});
check('exact title, FTS aliases, NFKC case, ranking, ID, bounded pages',()=>{
 assert.equal(index.search({query:'组相联缓存'}).items[0].knowledgeId,'G0-IDX-000003');
 assert.equal(index.search({query:'　ＣＡＣＨＥ　ＳＥＴ　ＩＮＤＥＸ　'}).items[0].knowledgeId,'G0-IDX-000001');
 assert.equal(index.search({query:'cache index'}).items[0].knowledgeId,'G0-IDX-000001');
 assert.equal(index.search({query:'g0s:k10000'}).items[0].knowledgeId,'G0S:k10000');
 assert.equal(index.search({query:'纯无匹配'}).total,0);
 const a=index.search({page:2,pageSize:12}),b=index.search({page:3,pageSize:12});
 assert.equal(a.total,100000);
 assert.equal(a.items.length,12);
 assert.equal(a.items.some(x=>b.items.some(y=>x.knowledgeId===y.knowledgeId)),false);
 assert.equal(index.search({page:99999,pageSize:12}).items.length,4);
 assert.equal(index.search({pageSize:99999}).items.length,50);
});
check('same topic names across multiple planets still filter correctly',()=>{
 const r=index.get('G0-IDX-090000'),{planetId,topicId,districtId}=r;
 const match=index.search({planetId,topicId,districtId,query:r.name});
 assert.equal(match.total,1);
 assert.equal(match.items[0].knowledgeId,r.knowledgeId);
 assert.equal(index.search({planetId:'not-found',districtId}).total,0);
 assert.equal(index.search({mappedOnly:true}).total,10000);
 assert(index.facets({planetId,topicId}).districts.some(d=>d.id===districtId));
 const split=createKnowledgeIndex([{knowledgeId:'X',name:'同名',planetId:'a',topicId:'t',districtId:'d/a'},{knowledgeId:'Y',name:'同名',planetId:'b',topicId:'t',districtId:'d/b'}]);
 assert.equal(split.search({planetId:'b',topicId:'t',query:'同名'}).items[0].knowledgeId,'Y');
 const conflicting=createKnowledgeIndex([
  {knowledgeId:'A',name:'p 的 x',planetId:'p',topicId:'x',districtId:'valid'},
  {knowledgeId:'B',name:'p 的 y',planetId:'p',topicId:'y',districtId:'e'},
  {knowledgeId:'C',name:'q 的 x',planetId:'q',topicId:'x',districtId:'e'}]);
 const districtFacets=conflicting.facets({planetId:'p',topicId:'x'}).districts;
 assert.deepEqual(districtFacets.map(f=>[f.id,f.count]),[['valid',1]]);
 assert.equal(conflicting.search({planetId:'p',topicId:'x',districtId:'e'}).total,0);
 const both=createKnowledgeIndex([
  {knowledgeId:'A',name:'p 的 x',planetId:'p',topicId:'x',districtId:'e'},
  {knowledgeId:'B',name:'p 的 y',planetId:'p',topicId:'y',districtId:'e'},
  {knowledgeId:'C',name:'q 的 x',planetId:'q',topicId:'x',districtId:'e'}]);
 assert.equal(both.facets({planetId:'p',topicId:'x'}).districts[0].count,1);
 assert.equal(both.search({planetId:'p',topicId:'x',districtId:'e'}).total,1);
});
check('missing, archived, denied, deleted, candidate do not surface; duplicate cannot replace',()=>{
 const r={knowledgeId:'same',name:'原始',aliases:['原别名']},sub=createKnowledgeIndex([r,{...r,name:'不能覆盖'},{knowledgeId:'private',name:'私密',access:'denied'},{knowledgeId:'old',name:'旧',archived:true},{knowledgeId:'deleted',name:'已删除',deleted:true},{knowledgeId:'cand',name:'候选',formal:false},{name:'缺少ID'}]);
 assert.equal(sub.describe().records,1);assert.equal(sub.describe().duplicates,1);
 assert.equal(sub.describe().ignored,5);assert.equal(sub.get('same').name,'原始');
 assert.equal(sub.search({query:'私密'}).total,0);
 assert.equal(sub.get('cand'),null);
});
check('today uses authorized due tasks, stable order, active-goal deduplication; no writeback',()=>{
 const t0=fixture.tasks[0],back=JSON.stringify(fixture.tasks),plans=getTodayQueue([...fixture.tasks,
  {...t0,knowledgeId:'G0S:k800',taskId:'paused',targetStatus:'paused'},
  {...t0,knowledgeId:'G0S:k801',taskId:'future',dueAt:FIXTURE_CLOCK+1},
  {...t0,knowledgeId:'G0S:k802',taskId:'done',status:'done'},
  {...t0,knowledgeId:'G0S:k803',taskId:'denied',access:'denied'},
  {...t0,knowledgeId:'absent',taskId:'absent'}],index,{at:FIXTURE_CLOCK});
 assert.equal(plans.length,10);assert.equal(plans[0].knowledgeId,t0.knowledgeId);assert.equal(plans[0].activeTargets.length,2);
 assert.equal(new Set(plans.map(x=>x.knowledgeId)).size,10);
 for(const row of plans)assert(index.get(row.knowledgeId));
 assert.equal(JSON.stringify(fixture.tasks),back);
 assert.equal(JSON.stringify(reg.list()),before);
 const item=fixtureContent('G0-IDX-000009',index.get('G0-IDX-000009'));
 assert.equal(item.title,'TLB');assert.match(item.reference,/不是/);
});
const timings=[];
for(let i=0;i<42;i++){
 const entries=[{query:'索引'},{query:'编号 080000'},{query:'no such feature'},{query:'缓存'},{query:'G0S:k10000'},
  {query:'存储层次',planetId:'IDX-P1'},{query:'',districtId:'IDX-P3/IDX-T0/D4'},{query:'IDX',page:5400}];
 const t=performance.now(),r=index.search(entries[i%entries.length]); timings.push(performance.now()-t);
 assert(r.items.length<=12);
}
const ordered=timings.slice().sort((a,b)=>a-b),per=p=>Number(ordered[Math.max(0,Math.ceil(ordered.length*p)-1)].toFixed(3));
const summary={fixture:'isolated G0 S-E CPU index; not geometry',engine:process.version,checks,count,buildMs:Number(buildMs.toFixed(3)),
 search:{runs:timings.length,p50Ms:per(.5),p95Ms:per(.95),maxMs:per(1)},persistedWrites:0};
if(process.argv[2])writeFileSync(process.argv[2],JSON.stringify(summary,null,2)+'\n');
console.log(JSON.stringify(summary,null,2));
