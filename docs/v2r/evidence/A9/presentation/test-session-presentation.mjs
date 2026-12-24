import test from 'node:test';
import assert from 'node:assert/strict';
import {createSession,PREFIX,SYNTHETIC_EPOCH} from '../runtime/session.mjs';
import {normalisePresentationView,buildCeremonyQueue,createPlayback} from './presentation.mjs';

const SENTINEL='fixture.personal-library-never-access';
const NO_TOUCH='private original bytes must stay here';
function testStore(seed=[]) {
 const writes=[],reads=[],map=new Map([[SENTINEL,NO_TOUCH],...seed]);
 return {map,writes,reads,storage:{
  getItem(k){reads.push(k);assert.ok(k.startsWith(PREFIX),'should not read personal key');return map.get(k)??null;},
  setItem(k,v){writes.push(k);assert.ok(k.startsWith(PREFIX),'should not write personal key');map.set(k,String(v));},
 }};
}
const create=opts=>createSession({clock:()=>SYNTHETIC_EPOCH,...opts});
const act=(session,id)=>{
 const receipt=session.intent(id);
 assert.equal(receipt.id,id);assert.equal(receipt.ok,true,receipt.reason);return session.view();
};
const sites={ai:'P-ML-01|E17',generic:'P-GENERIC-A9|E17',matrix:'P-ML-01|matrix',west:'P-ML-01|west'};
const at=(v,which)=>v.growth.plots.find(p=>p.siteId===sites[which]);

test('real hub tests two sites independently: suggestion and manual grade remain annotations through actual stable phases',()=>{
 const demo=testStore(), session=create({storage:demo.storage,scope:'buildings'});
 for(const k of ['ai','generic']){
  const initial=act(session,'build.'+k);
  assert.equal(at(initial,k).phase,0);
  const guess=act(session,'build.recommend');
  assert.ok(at(guess,k).recommendation);
  const plan=act(session,'build.plan');
  assert.equal(at(plan,k).planTier,'landmark');
  assert.equal(at(plan,k).mastery,null);
  assert.equal(at(plan,k).phase,0);
  const recorded=act(session,'build.collect');assert.equal(at(recorded,k).phase,1);
  const verified=act(session,'build.verify');assert.equal(at(verified,k).phase,2);
  const built=act(session,'time.20s');assert.equal(at(built,k).phase,3);
  act(session,'build.review');act(session,'build.practice');act(session,'build.review');
  const flourishing=act(session,'time.20s');
  assert.equal(at(flourishing,k).phase,4);
  assert.deepEqual(at(flourishing,k).position,at(initial,k).position);
 }
 assert.equal(demo.map.get(SENTINEL),NO_TOUCH);
 const target=session.view().growth.targets.find(x=>x.id==='target.attention');
 assert.equal(target.met,true);
});

test('reopen after elapsed wall time and replay do not let pending/unchecked items complete or write formal data',()=>{
 const demo=testStore(),scope='offline';
 let now=SYNTHETIC_EPOCH;
 const session=create({storage:demo.storage,scope,clock:()=>now});
 const before=act(session,'three.offline');
 assert.equal(at(before,'ai').constructionStatus,'authorized');
 assert.equal(at(before,'west').constructionStatus,'waiting');
 assert.equal(at(before,'matrix').constructionStatus,'pendingAudit');
 const beforeReceipt=before.metrics.receiptCount;
 now+=16500;
 const opened=create({storage:demo.storage,scope,clock:()=>now});
 const after=opened.view();
 assert.equal(at(after,'ai').constructionStatus,'complete');
 assert.equal(at(after,'west').constructionStatus,'waiting');
 assert.equal(at(after,'matrix').constructionStatus,'pendingAudit');
 assert.deepEqual(after.growth.projects.filter(p=>p.completionMode==='reopen').map(p=>p.siteId),[sites.ai]);
 assert.equal(after.recovery.open,true);
 assert.equal(after.recovery.items.length,1);
 assert.equal(after.metrics.receiptCount,beforeReceipt);
 const persisted=opened.saved(), version=after.metrics.revision,writes=demo.writes.length;
 const repeated=create({storage:demo.storage,scope,clock:()=>now});
 assert.equal(repeated.view().metrics.receiptCount,beforeReceipt);
 assert.equal(repeated.view().metrics.revision,version);
 assert.equal(repeated.saved(),persisted);
 assert.equal(repeated.view().recovery.items.length,0);
 assert.equal(demo.writes.length,writes);
 assert.equal(demo.map.get(SENTINEL),NO_TOUCH);
});

test('damaged save is not replaced by generic simulated data; a fresh scope stays separate',()=>{
 const key=PREFIX+'offline',bad='{broken archive',demo=testStore([[key,bad]]);
 const s=create({storage:demo.storage,scope:'offline'});
 assert.match(s.view().audition.warning,/损坏|校验失败/);
 assert.equal(s.intent('three.offline').ok,false);
 assert.equal(demo.map.get(key),bad);
 assert.equal(demo.writes.length,0);
 const other=create({storage:demo.storage,scope:'buildings'});act(other,'build.collect');
 assert.equal(demo.map.get(key),bad);assert.equal(demo.map.get(SENTINEL),NO_TOUCH);
 assert.deepEqual(demo.writes,[PREFIX+'buildings']);
 assert.throws(()=>create({storage:demo.storage,scope:'formal'}),/未知/);
});

test('partial resuscitation is settled before presentation; skip and replay touch no save or receipts',()=>{
 const demo=testStore(),session=create({storage:demo.storage,scope:'offline'});
 act(session,'sleep.prepare');act(session,'time.long');
 const accepted=act(session,'sleep.batch'), view=normalisePresentationView(accepted),before=session.saved(),writes=demo.writes.length;
 assert.deepEqual(view.ceremony.items.map(x=>x.outcome),['pass','pass','fail','uncovered']);
 assert.deepEqual(buildCeremonyQueue(view.ceremony.items).map(x=>x.plotId),[sites.ai,sites.matrix]);
 const cameraRequests=[], timers=[];
 const player=createPlayback({after:fn=>(timers.push(fn),timers.length),cancel:()=>{},focusPlot:id=>cameraRequests.push(id)});
 player.load(view.ceremony);player.play();player.skip();player.play();player.exit();
 timers.forEach(fn=>fn()); // test the generation guard even if a cancelled callback was already queued.
 assert.deepEqual(cameraRequests,[sites.ai,sites.ai]);
 assert.equal(session.saved(),before);assert.equal(demo.writes.length,writes);
 assert.equal(session.view().metrics.receiptCount,accepted.metrics.receiptCount);
 assert.equal(demo.map.get(SENTINEL),NO_TOUCH);
 assert.equal(session.view().growth.knowledge.find(k=>k.id==='K-TRANSFORMER')?.neighborResponse,true);
 player.dispose();
});
