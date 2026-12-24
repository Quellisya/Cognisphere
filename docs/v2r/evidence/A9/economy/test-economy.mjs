import test from 'node:test';
import assert from 'node:assert/strict';
import {createGrowthState,reduceGrowth} from '../growth/growth.mjs';
import {
  ECONOMY_FIXTURE_RULES, applyGrowthEconomyEffects, createEconomyState, economyWeekKey,
  projectEconomy, reduceEconomy, restoreEconomy, serializeEconomy,
} from './economy.mjs';
import {compareConversion, fixtureReceipt, runEconomyFixture, FIXTURE_TIME_MS as T} from './fixture.mjs';
const D=86400000;
const action=(s,id,type,atMs=s.atMs,extra={})=>({id,type,atMs,expectedRevision:s.revision,...extra});
const apply=(s,id,type,atMs=s.atMs,extra={})=>reduceEconomy(s,action(s,id,type,atMs,extra));
const award=(s,e,atMs=s.atMs,p={})=>applyGrowthEconomyEffects(s,[fixtureReceipt(e,atMs,p)]);
const view=projectEconomy;
const rejects=(f,code)=>assert.throws(f,error=>error.code===code,error=>String(error));

test('instant balance, finite energy and non-spendable DP/LDP are separate, with original receipt trace',()=>{
  const s=award(createEconomyState(T),'math-output',T,{dp:4,dimension:'understanding'});
  const v=view(s);
  assert.deepEqual([v.balance,v.storedEnergy,v.weekEstimatedDp,v.ldp],[8,48,4,0]);
  assert.equal(v.entries[0].receiptId,'growth-award:math-output');
  assert.equal(v.entries[0].sourceRef,'A9 fixture / math-output');
  assert.equal(v.contributions[0].galaxyId,'sim.math');
  rejects(()=>apply(s,'illegal','buy-mastery'), 'INVALID_ACTION');
  rejects(()=>apply(s,'overrides','buy-style',T,{sku:'style.aurora',galaxyId:'sim.ai',cost:0}), 'INVALID');
});
test('growth bridge ignores unknown and pending effects; non-isolated or unqualified rewards fail closed',()=>{
  const s=createEconomyState(T);
  assert.equal(applyGrowthEconomyEffects(s,[{type:'construction'},{type:'submitted'},{type:'presentation-skip'}]),s);
  rejects(()=>applyGrowthEconomyEffects(s,[{...fixtureReceipt('not-demo',T),simulation:false}]),'UNQUALIFIED');
  rejects(()=>apply(s,'not-qualified','award',T,{receiptId:'r',galaxyId:'sim.math',dp:1,dimension:'practice',qualified:false}),'UNQUALIFIED');
});
test('the same receipt and exact request retry are idempotent; forks cannot reissue one evidence ID',()=>{
  let s=createEconomyState(T);
  const input={receiptId:'receipt:A',galaxyId:'sim.math',dp:2,dimension:'review',qualified:true,evidenceId:'proof-A'};
  const original=action(s,'choice-1','award',T,input);
  s=reduceEconomy(s,original);
  assert.equal(reduceEconomy(s,original),s); // original expected revision remains valid for exact replay
  assert.equal(apply(s,'choice-2','award',T+100,input),s);
  rejects(()=>reduceEconomy(s,{...original,dp:3}),'ID_CONFLICT');
  rejects(()=>apply(s,'choice-3','award',T,{...input,dp:3}),'RECEIPT_CONFLICT');
  rejects(()=>apply(s,'choice-4','award',T,{...input,receiptId:'another-receipt'}),'EVIDENCE_ALREADY_ISSUED');
  assert.equal(view(s).balance,4);
});
test('stale simultaneous sibling writes and request-ID collisions do not change balances or positions',()=>{
  let authority=award(createEconomyState(T),'valid-contribution',T,{dp:10});
  const a=action(authority,'order-style','buy-style',T,{sku:'style.aurora',galaxyId:'sim.ai'});
  const b=action(authority,'order-entity','buy-entity',T,{sku:'entity.obelisk',galaxyId:'sim.ai',quantity:1});
  authority=reduceEconomy(authority,a);
  const after=serializeEconomy(authority);
  rejects(()=>reduceEconomy(authority,b),'STALE_REVISION');
  assert.equal(serializeEconomy(authority),after);
  authority=reduceEconomy(authority,{...b,expectedRevision:authority.revision});
  assert.equal(view(authority).balance,2);
  assert.equal(reduceEconomy(authority,b),authority);
});
test('cross-galaxy apply, purchase, relocate, store and reload do not touch learning contribution amounts',()=>{
  const x=runEconomyFixture();
  assert.deepEqual(x.earned.contributions.map(p=>[p.galaxyId,p.effectiveDp]),[['sim.math',12]]);
  assert.equal(x.style.firstBalance,16);
  assert.equal(x.style.reusedBalance,16);
  assert.deepEqual(x.style.applications.map(p=>p.galaxyId),['sim.ai','sim.math']);
  assert.equal(x.entity.balance,6);
  assert.equal(x.entity.placements.length,1);
  assert.equal(x.entity.placements[0].location.galaxyId,'sim.math');
  assert.equal(x.firstReopen.contributions.find(p=>p.galaxyId==='sim.math').settledDp,12);
  assert.equal(x.firstReopen.contributions.find(p=>p.galaxyId==='sim.ai').spentResources,18);
});
test('separate physical instances count; one instance free-moves instead of cloning, with unique current slot',()=>{
  let s=award(createEconomyState(T),'math-work',T,{dp:15});
  s=apply(s,'pair','buy-entity',T,{sku:'entity.obelisk',galaxyId:'sim.ai',quantity:2});
  const [a,b]=view(s).decorations.entities.map(o=>o.entityId);
  assert.notEqual(a,b);
  s=apply(s,'place-a','move-entity',T,{entityId:a,location:{galaxyId:'sim.ai',targetId:'slot-one'}});
  rejects(()=>apply(s,'place-b-invalid','move-entity',T,{entityId:b,location:{galaxyId:'sim.ai',targetId:'slot-one'}}),'LOCATION_OCCUPIED');
  s=apply(s,'place-b','move-entity',T,{entityId:b,location:{galaxyId:'sim.math',targetId:'slot-one'}});
  s=apply(s,'put-a-away','move-entity',T,{entityId:a,location:null});
  s=apply(s,'put-a-elsewhere','move-entity',T,{entityId:a,location:{galaxyId:'sim.ai',targetId:'slot-two'}});
  s=restoreEconomy(serializeEconomy(s));
  const v=view(s);
  assert.equal(v.balance,10); assert.equal(v.totals.spentResources,20);
  assert.equal(v.decorations.entities.length,2);
  assert.equal(v.decorations.entities[0].location.targetId,'slot-two');
  assert.equal(v.decorations.entities[1].location.targetId,'slot-one');
});
test('negative, huge or fractional quantities, insufficient balance and unknown style cannot mutate',()=>{
  const s=createEconomyState(T);
  for(const quantity of [-1,0,0.5,65,NaN,Infinity]) rejects(()=>apply(s,'bad','buy-entity',T,{sku:'entity.obelisk',galaxyId:'sim.ai',quantity}),'INVALID');
  rejects(()=>apply(s,'cannot-afford','buy-entity',T,{sku:'entity.obelisk',galaxyId:'sim.ai',quantity:1}),'INSUFFICIENT_RESOURCES');
  rejects(()=>apply(s,'fake','buy-style',T,{sku:'style.learn-fast',galaxyId:'sim.ai'}),'INVALID_SKU');
  rejects(()=>apply(s,'free-unowned','apply-style',T,{sku:'style.aurora',galaxyId:'sim.ai',targetId:'parcel'}),'NOT_OWNED');
  assert.equal(view(s).balance,0);assert.equal(view(s).entries.length,0);
});
test('zero-LDP and higher-stage members can directly buy the same decorations, with no gate or knowledge change',()=>{
  for(const initialLdp of [0,500]){
    let s=award(createEconomyState(T,{initialLdp}),'valid',T,{dp:10});
    s=apply(s,'buy','buy-style',T,{sku:'style.aurora',galaxyId:'sim.ai'});
    assert.equal(view(s).balance,12); assert.equal(view(s).ldp,initialLdp);
    assert.equal(view(s).weekEstimatedDp,10);
  }
});
test('identical energy converts to identical currency at two rates and stops when depleted',()=>{
  const x=compareConversion();
  assert.ok(x.sameInput && x.sameOutput);
  assert.deepEqual(x.rows.map(r=>[r.rate,r.inputEnergy,r.elapsedMs,r.outputResources,r.finalBalance,r.finalEnergy]),
    [[1,48,48000,144,152,0],[4,48,12000,144,152,0]]);
});
test('arbitrary fractional wall-time splits, multiple grants and real serialization yield identical totals',()=>{
  const first=award(createEconomyState(T),'shared-a',T,{dp:3});
  let split=apply(first,'split-before-second','advance',T+877);
  let contiguous=award(first,'shared-b',T+1111,{dp:7,galaxyId:'sim.ai'});
  split=award(split,'shared-b',T+1111,{dp:7,galaxyId:'sim.ai'});
  assert.equal(view(split).storedEnergy,view(contiguous).storedEnergy);
  split=restoreEconomy(serializeEconomy(split));
  for(const dt of [1222,1999,10016,35001,200001]) split=apply(split,'step-'+dt,'advance',T+dt);
  contiguous=apply(contiguous,'one-offline','advance',T+200001);
  for(const key of ['balance','storedEnergy','totals','contributions']) assert.deepEqual(view(split)[key],view(contiguous)[key]);
  assert.equal(view(split).balance,380);
  const spent=apply(split,'no-free-time','advance',T+31*D);
  assert.equal(view(spent).balance,380);
  assert.equal(view(spent).storedEnergy,0);
});
test('offline Monday auto settlement splits the conversion rates at the actual boundary',()=>{
  const start=T+7*D-4000, end=T+7*D;
  let s=award(createEconomyState(start),'week-basis',start,{dp:12});
  rejects(()=>apply(s,'too-soon','settle-week',start,{weekKey:economyWeekKey(start)}),'WEEK_OPEN');
  s=apply(restoreEconomy(serializeEconomy(s)),'offline','advance',end+2000);
  const v=view(s);
  assert.equal(v.ldp,12); assert.equal(v.weekEstimatedDp,0); assert.equal(v.lastSettledWeek.dp,12);
  assert.deepEqual(v.entries.filter(e=>e.type==='conversion').map(e=>[e.stage,e.energy,e.fromAtMs,e.activityEndsAtMs]),
    [[0,4,start,end],[1,4,end,end+2000]]);
  assert.equal(apply(s,'duplicate-week','settle-week',s.atMs,{weekKey:economyWeekKey(start)}),s);
  assert.equal(v.balance,24+24);
});
test('correction requires independent evidence, slows only prospectively and records historic visual state',()=>{
  const start=T+7*D-1000, end=T+7*D;
  let s=award(createEconomyState(start),'evidence-A',start,{dp:12,dimension:'review'});
  s=apply(s,'initial-week','advance',end+1000);
  const before=view(s);
  assert.equal(before.stage,1);
  const payload={receiptId:'growth-award:evidence-A',verifiedCorrectionId:'second-assessor',newDp:5,
    reason:'Independent simulation recheck',independent:true};
  rejects(()=>apply(s,'insufficient','correct',s.atMs,{...payload,independent:false}),'UNCONFIRMED');
  rejects(()=>apply(s,'same-proof','correct',s.atMs,{...payload,verifiedCorrectionId:'evidence-A'}),'UNCONFIRMED');
  s=apply(s,'valid-correction','correct',s.atMs,payload);
  const now=view(s);
  assert.equal(now.stage,0);assert.equal(now.historicalStage,1);assert.equal(now.needsRecovery,true);
  assert.deepEqual(now.core.historicalAppearances,[0,1]);assert.deepEqual(now.core.historicalDetails,{review:12});
  assert.equal(now.balance,before.balance); assert.equal(now.storedEnergy,before.storedEnergy);
  assert.deepEqual(now.settlements[0].map(v=>[v.version,v.dp]),[[1,12],[2,5]]);
  assert.equal(view(s,s.atMs+1000).balance,now.balance+3);
  assert.equal(apply(s,'same-correction-other-click','correct',s.atMs,payload),s);
  rejects(()=>apply(s,'same-correction-inconsistent','correct',s.atMs,{...payload,newDp:8}),'ID_CONFLICT');
});
test('normal time passing, replaying growth and skipping the show never downgrade or repeat awards',()=>{
  const x=runEconomyFixture();
  assert.equal(x.firstReopen.stage,1);
  assert.equal(x.corrected.historicalStage,1);
  assert.equal(x.corrected.stage,0);
  assert.equal(x.corrected.balance,x.firstReopen.balance);
  assert.equal(x.noSettlementReplay,true);
  assert.equal(x.correctionReplayNoChange,true);
  assert.equal(x.recovered.stage,1);
  assert.equal(x.recovered.needsRecovery,false);
  assert.equal(x.recovered.entries.filter(e=>e.type==='award').length,4);
});
test('same settled level, differing dimensions; long trajectory reaches bounded phases and keeps learning after cap',()=>{
  let states=['breadth','depth'].map(d=>award(createEconomyState(T),'proof-'+d,T,{dp:12,dimension:d}));
  states=states.map((s,i)=>apply(s,'seal'+i,'advance',T+7*D));
  const [a,b]=states.map(s=>view(s));
  assert.equal(a.ldp,b.ldp); assert.equal(a.stage,b.stage); assert.notDeepEqual(a.core.details,b.core.details);
  let s=createEconomyState(T);
  for(let week=0;week<80;week++){
    for(let i=0;i<5;i++) s=award(s,'trajectory:'+week+':'+i,T+week*7*D,{dp:i+4,dimension:'breadth'});
  }
  const top=view(s,T+80*7*D);
  assert.equal(top.stage,top.core.maxStage); assert.equal(top.core.details.breadth,ECONOMY_FIXTURE_RULES.detailCap);
  s=award(s,'beyond-cap',T+80*7*D,{dp:8,dimension:'breadth'});
  const later=view(s,T+81*7*D);
  assert.ok(later.ldp>top.ldp && later.balance>top.balance);
  assert.equal(later.stage,top.stage); assert.equal(later.ratePerSecond,top.ratePerSecond);
  assert.equal(later.core.details.breadth,top.core.details.breadth);
});
test('backwards project flags time, and backwards mutation never creates memory of a new horizon',()=>{
  let s=award(createEconomyState(T),'clock',T,{dp:4});
  s=apply(s,'advance-clock','advance',T+1000);
  const before=serializeEconomy(s);
  assert.equal(view(s,T+999).clockRollback,true);
  assert.equal(view(s,T+999).balance,view(s).balance);
  rejects(()=>apply(s,'bad-clock','advance',T+999),'CLOCK_ROLLBACK');
  assert.equal(view(s,T+1000).clockRollback,false);
  assert.equal(serializeEconomy(s),before);
});
test('damaged, noncanonical or wrong-version data fails closed; good restores have no new credit',()=>{
  let s=award(createEconomyState(T),'backend-absent',T,{dp:4});
  s=apply(s,'persistent-style','buy-style',T,{sku:'style.aurora',galaxyId:'sim.ai'});
  const data=serializeEconomy(s);
  assert.equal(serializeEconomy(restoreEconomy(data)),data);
  for(const broken of ['{',data.replace('style.aurora','style.tide'),data.replace('fixture.v1','fixture.v0'),data.replace('"checksum":','"checksum":"", "other":'),data.replace('"initialLdp":0','"initialLdp":3000')]) {
    rejects(()=>restoreEconomy(broken),'CORRUPT');
  }
  assert.equal(view(restoreEconomy(data)).balance,0);
  assert.equal(view(s).storedEnergy,48);
});

test('real growth reducer, not fabricated UI, supplies only verified reward and correction effects',()=>{
  const start=T+7*D-4000, end=T+7*D;
  let g=createGrowthState(start);
  let s=createEconomyState(start);
  let i=0;
  function issue(type,fields,atMs=start){
    const answer=reduceGrowth(g,{id:'growth-'+(++i),type,...fields,atMs});
    assert.equal(answer.accepted,true,answer.reason);
    g=answer.state;
    s=applyGrowthEconomyEffects(s,answer.effects);
    return answer;
  }
  for(const knowledgeId of ['K-ATTN','K-MATMUL','K-GENERIC']){
    issue('collect',{knowledgeId});
    issue('verify',{knowledgeId,evidenceId:'accepted@'+knowledgeId,score:90,independent:true,sourceRef:'isolated source '+knowledgeId});
  }
  assert.equal(view(s).weekEstimatedDp,12);
  assert.equal(view(s).entries.filter(e=>e.type==='award').length,3);
  assert.equal(view(s).entries[0].knowledgeId,'K-ATTN');
  s=apply(s,'open-next','advance',end+1000);
  assert.equal(view(s).stage,1);
  const balance=view(s).balance;
  const answer=issue('correct',{knowledgeId:'K-ATTN',targetEvidenceId:'accepted@K-ATTN',evidenceId:'recheck+attention',correctedScore:null,
    independent:true,sourceRef:'independent simulated recheck'},end+1000);
  assert.equal(answer.effects.filter(e=>e.type==='contribution-correction').length,1);
  assert.deepEqual([view(s).stage,view(s).historicalStage,view(s).balance],[0,1,balance]);
  assert.equal(view(s).entries.at(-1).verifiedCorrectionId,'recheck+attention');
  assert.equal(applyGrowthEconomyEffects(s,answer.effects),s);
  // Slot IDs with "|" are also the actual stable A9 plot IDs, not display names.
  s=apply(s,'real-galaxy-decoration','buy-entity',s.atMs,{sku:'entity.obelisk',galaxyId:'S-AI-00',quantity:1});
  const entityId=view(s).decorations.entities[0].entityId;
  s=apply(s,'real-plot-decoration','move-entity',s.atMs,{entityId,location:{galaxyId:'S-GENERIC-A9',targetId:'P-GENERIC-A9|E17'}});
  assert.equal(view(s).decorations.entities[0].location.targetId,'P-GENERIC-A9|E17');
  assert.equal(serializeEconomy(restoreEconomy(serializeEconomy(s))),serializeEconomy(s));
});
