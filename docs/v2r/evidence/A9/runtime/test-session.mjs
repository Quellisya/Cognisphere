import assert from 'node:assert/strict';
import {test} from 'node:test';
import {createSession,SYNTHETIC_EPOCH,PREFIX} from './session.mjs';
const store=(map=new Map())=>({map,getItem:k=>map.get(k)??null,setItem:(k,v)=>map.set(k,v)});
const now=()=>1700000000000;
const scope=(name,ls=store(),time=now)=>createSession({scope:name,storage:ls,clock:time});
const plot=(s,id)=>s.view().growth.plots.find(p=>p.siteId===id);
const AI='P-ML-01|E17', GEN='P-GENERIC-A9|E17', MATRIX='P-ML-01|matrix', WEST='P-ML-01|west';
const run=(s,...ids)=>ids.map(id=>{const v=s.intent(id);assert.equal(v.ok,true,JSON.stringify(v));return v;});
const krow=(s,id)=>s.view().growth.knowledge.find(k=>k.id===id);
test('five real phases, same positions, initial material grade does not unlock',()=>{
 const s=scope('buildings');
 for(const [id,select] of [[AI,'build.ai'],[GEN,'build.generic']]){
   run(s,select);
   const pos=plot(s,id).position;
   const phases=[plot(s,id).phase];
   run(s,'build.collect');phases.push(plot(s,id).phase);
   run(s,'build.recommend','build.plan');assert.equal(plot(s,id).mastery,null);assert.equal(plot(s,id).phase,1);
   run(s,'build.verify');phases.push(plot(s,id).phase);
   run(s,'time.20s');phases.push(plot(s,id).phase);
   run(s,'build.practice','build.review','build.review','time.20s');phases.push(plot(s,id).phase);
   assert.deepEqual(phases,[0,1,2,3,4]);assert.deepEqual(plot(s,id).position,pos);
   assert.equal(plot(s,id).mastery,100);
   assert.ok(krow(s,plot(s,id).knowledgeId).practice.count>0);
   assert.equal(krow(s,plot(s,id).knowledgeId).maturity,2);
 }
});
test('offline window authorizes only a known funded job, two negatives remain',()=>{
 let wall=now(), ls=store(), s=scope('offline',ls,()=>wall);
 const sentinel='foreign-workspace.sentinel';ls.setItem(sentinel,'unchanged');
 run(s,'three.offline');const receipt=s.view().metrics.receiptCount;
 assert.equal(plot(s,AI).constructionStatus,'authorized');assert.equal(plot(s,WEST).constructionStatus,'waiting');assert.equal(plot(s,MATRIX).constructionStatus,'pendingAudit');
 wall+=16000;
 s=scope('offline',ls,()=>wall);
 assert.equal(plot(s,AI).constructionStatus,'complete');assert.equal(plot(s,WEST).constructionStatus,'waiting');assert.equal(plot(s,MATRIX).constructionStatus,'pendingAudit');
 assert.equal(s.view().recovery.items.length,1);assert.equal(s.view().recovery.items[0].plotId,AI);
 wall+=31000;s=scope('offline',ls,()=>wall);assert.equal(s.view().metrics.receiptCount,receipt);
 assert.equal(s.view().recovery.items.length,0);assert.equal(ls.getItem(sentinel),'unchanged');
});
test('shared scope project precondition and active response without rewriting historical mastery',()=>{
 const s=scope('offline');
 run(s,'three.offline','time.20s','build.shared.practice','time.20s','sleep.prepare','time.long');
 const old=krow(s,'K-TRANSFORMER');assert.equal(old.dormant,true);assert.equal(old.mastery,70);
 const matrix=s.view().growth.plots.filter(p=>p.knowledgeId==='K-MATMUL');
 assert.equal(matrix.length,2);assert.equal(matrix[0].mastery,matrix[1].mastery);
 const practiceIds=p=>p.practice.facilities.map(f=>f.projectId);
 assert.ok(practiceIds(matrix.find(p=>p.domainId==='D-ML')).length>0);
 assert.equal(practiceIds(matrix.find(p=>p.domainId==='D-GENERIC')).length,0);
 run(s,'sleep.batch');const v=s.view();
 assert.deepEqual(v.ceremony.items.map(x=>x.outcome),['pass','pass','fail','uncovered']);
 assert.deepEqual(v.ceremony.items.map(x=>x.changed),[true,true,false,false]);
 assert.ok(!krow(s,'K-ATTN').dormant&&!krow(s,'K-MATMUL').dormant&&krow(s,'K-TRANSFORMER').dormant);
 assert.equal(krow(s,'K-TRANSFORMER').mastery,old.mastery);assert.equal(krow(s,'K-TRANSFORMER').lastVerifiedAtMs,old.lastVerifiedAtMs);assert.ok(krow(s,'K-TRANSFORMER').neighborResponse);
});
test('simulate resource ledger and appearance retention; observers cannot accumulate credit',()=>{
 const ls=store(), s=scope('ledger',ls);
 const old=s.saved();run(s,'economy.compare');assert.equal(s.saved(),old);assert.ok(s.view().comparison.sameOutput);
 run(s,'economy.prepare','economy.next-week');
 const b=s.view().economy.balance;assert.equal(s.view().economy.stage,1);
 run(s,'economy.style.buy','economy.style.ai','economy.style.generic','economy.entity.buy','economy.entity.move','economy.entity.move');
 assert.equal(s.view().economy.balance,b-18);assert.equal(s.view().economy.decorations.applications.length,2);
 assert.equal(s.view().economy.decorations.entities.length,1);
 let raw=s.saved();assert.equal(s.intent('economy.entity.duplicate').ok,false);assert.equal(s.saved(),raw);
 run(s,'economy.correct');assert.equal(s.view().economy.historicalStage,1);assert.equal(s.view().economy.stage,0);assert.equal(s.view().economy.balance,b-18);
 run(s,'economy.recover','economy.next-week');assert.equal(s.view().economy.stage,1);assert.equal(s.view().economy.needsRecovery,false);
 assert.equal(scope('ledger',ls).view().economy.decorations.entities.length,1);
});
test('storage corruption and stale writer fail closed; domain names are isolated',()=>{
 let ls=store(), s=scope('main',ls), stale=scope('main',ls);
 run(s,'build.collect');assert.equal(stale.intent('build.collect').ok,false);
 assert.equal(scope('buildings',ls).view().metrics.receiptCount,0);
 ls.setItem(PREFIX+'compat','INVALID');
 const damaged=scope('compat',ls);assert.equal(damaged.intent('build.collect').ok,false);
 assert.equal(ls.getItem(PREFIX+'compat'),'INVALID');
});
