import test from 'node:test';
import assert from 'node:assert/strict';
import {
  createGrowthState, reduceGrowth, replayGrowth, projectGrowth, serializeGrowth, restoreGrowth,
  getGrowthScenarios, evaluateGrowthTarget, traceGrowthEvidence, DEFAULT_GROWTH_FIXTURE, GROWTH_DEMO
} from './growth.mjs';
const T = 1700000000000;
const aiSite='P-ML-01|E17', genericSite='P-GENERIC-A9|E17';
const att='K-ATTN',mat='K-MATMUL',trans='K-TRANSFORMER',generic='K-GENERIC';
const initial=()=>createGrowthState(T);
const run=(s,...commands)=>replayGrowth(s,commands).state;
const plot=(s,siteId=aiSite,now=s.wallMs)=>projectGrowth(s,now).plots.find(x=>x.siteId===siteId);
const knowledge=(s,id=att)=>projectGrowth(s).knowledge.find(x=>x.id===id);
const cmd=(type,id,atMs,fields={})=>({type,id,atMs,...fields});
const collect=(id,k=att,atMs=T)=>cmd('collect',id,atMs,{knowledgeId:k});
const verify=(id,k=att,score=70,atMs=T+10,evidenceId=id)=>cmd('verify',id,atMs,{knowledgeId:k,score,evidenceId,independent:true,sourceRef:'synthetic/'+evidenceId});
const review=(id,k=att,atMs=T+10,evidenceId=id)=>cmd('review',id,atMs,{knowledgeId:k,evidenceId,independent:true,sourceRef:'synthetic/'+evidenceId});
const practice=(id,k=att,domainId='D-ML',atMs=T+10,evidenceId=id,fields={})=>cmd('practice',id,atMs,{knowledgeId:k,projectId:'practice.X',domainId,evidenceId,independent:true,sourceRef:'synthetic/'+evidenceId,...fields});
const tick=(id,atMs,mode='online')=>cmd('tick',id,atMs,{mode});
function accepted(s,c) {const r=reduceGrowth(s,c);assert.equal(r.accepted,true,JSON.stringify(r));return r;}
function rejected(s,c,reason) {const r=reduceGrowth(s,c);assert.equal(r.accepted,false);assert.equal(r.reason,reason);assert.strictEqual(r.state,s);return r;}
function correction(id,k,targetEvidenceId,correctedScore,atMs) {return cmd('correct',id,atMs,{knowledgeId:k,targetEvidenceId,correctedScore,evidenceId:id,independent:true,sourceRef:'synthetic-correction/'+id});}
const live=(k=att,score=70)=>run(initial(),collect('collect.'+k,k),verify('first.'+k,k,score));

test('both actual template event sequences drive five phases at one stable plot',()=>{
  const cases=getGrowthScenarios(T);
  for (const [template,id] of [['ai',aiSite],['generic',genericSite]]) {
    const states=cases.phases[template].map(seq=>replayGrowth(initial(),seq).state);
    const scenes=states.map(s=>plot(s,id));
    assert.deepEqual(scenes.map(p=>p.phase),[0,1,2,3,4]);
    assert.ok(scenes.every(p=>p.template===template&&p.siteId===id&&p.knowledgeId===scenes[0].knowledgeId));
    assert.ok(scenes.every(p=>JSON.stringify(p.position)===JSON.stringify(scenes[0].position)));
    assert.deepEqual(scenes.map(p=>p.constructionStatus),['natural','waiting','authorized','complete','complete']);
    assert.equal(scenes[4].mastery,100);
    assert.equal(scenes[4].builtLevel,3);
    assert.equal(scenes[4].practice.count,1);
    assert.equal(scenes[4].maturity,2);
  }
});

test('visual recommendation and manual tier cannot build any candidate or merely collected record',()=>{
  const s=run(initial(),cmd('recommend','advise',T,{knowledgeId:att,importance:100,relationshipCount:10,goalAlignment:100}),
    cmd('planTier','design',T,{knowledgeId:att,tier:'specialized'}));
  assert.equal(plot(s).phase,0);
  assert.equal(plot(s).recommendation.tier,'landmark');
  assert.equal(plot(s).planTier,'specialized');
  const c=run(s,collect('collect'));
  assert.equal(plot(c).phase,1);
  assert.equal(plot(c).mastery,null);
  assert.deepEqual(projectGrowth(c).projects,[]);
  assert.equal(projectGrowth(c).contributions.length,0);
  rejected(c,cmd('selfAssess','try',T,{knowledgeId:att,projectId:'mock-audit',trusted:true,score:100}),'firstMasteryRequired');
  rejected(c,cmd('decorate','try-decor',T,{knowledgeId:att}),'unknownGrowthCommand');
});

test('candidate and unindependent/hinted reports never start construction or count',()=>{
  const s=initial(), c=run(s,collect('collect'));
  rejected(s,verify('v1'),'notCollected');
  rejected(c,{...verify('v2'),independent:false},'independentEvidenceRequired');
  const low=run(c,verify('low',att,42));
  assert.equal(plot(low).mastery,null);
  assert.equal(projectGrowth(low).projects.length,0);
  assert.equal(projectGrowth(low).contributions.length,0);
  assert.equal(low.history.at(-1).outcomes[0].outcome,'fail');
  assert.equal(projectGrowth(low).coverage.verified,0);
});

test('read-only progress nears 1 but an explicit due clock commits',()=>{
  const s=live(); const before=JSON.stringify(s);
  const due=s.wallMs+GROWTH_DEMO.durationMs.foundation;
  const seen=plot(s,aiSite,due+100);
  assert.equal(seen.phase,2);
  assert.equal(seen.constructionStatus,'authorized');
  assert.ok(seen.constructionProgress>0.99&&seen.constructionProgress<1);
  assert.equal(JSON.stringify(s),before);
  const r=accepted(s,tick('done',due));
  assert.equal(plot(r.state).phase,3);
  assert.equal(r.effects.filter(e=>e.type==='construction-completed').length,1);
  assert.equal(r.effects.filter(e=>e.type==='contribution').length,0);
  assert.equal(projectGrowth(r.state).completedProjectCount,1);
});

test('actual serialize/restore plus wall resume completes only preauthorized due work',()=>{
  const story=getGrowthScenarios(T).offline;
  const state=replayGrowth(initial(),story.before).state, durable=serializeGrowth(state);
  // Project future state read cannot finish K-ATTN or K-MATMUL audit.
  assert.deepEqual(plot(state,aiSite,story.reopen.atMs).projects.map(p=>p.status),['authorized']);
  const reloaded=restoreGrowth(durable);
  assert.deepEqual(reloaded,state);
  const result=accepted(reloaded,story.reopen);
  const completed=result.effects.filter(e=>e.type==='construction-completed');
  assert.deepEqual(completed.map(e=>[e.knowledgeId,e.completionMode,e.observedAtMs]),[[att,'reopen',story.reopen.atMs]]);
  assert.equal(plot(result.state).phase,3);
  assert.equal(plot(result.state,'P-ML-01|west').phase,1);
  const audit=projectGrowth(result.state).projects.find(p=>p.id===story.auditProjectId);
  assert.equal(audit.status,'pendingAudit'); assert.equal(audit.finishAtMs,null); assert.equal(audit.completedAtMs,null);
  assert.equal(projectGrowth(result.state).contributions.length,projectGrowth(state).contributions.length);
  const repeated=accepted(restoreGrowth(serializeGrowth(result.state)),tick('later',story.reopen.atMs+3600000,'reopen'));
  assert.deepEqual(repeated.effects,[]);
  assert.equal(projectGrowth(repeated.state).projects.find(p=>p.id===audit.id).status,'pendingAudit');
  assert.deepEqual(projectGrowth(repeated.state).contributions,projectGrowth(result.state).contributions);
});

test('environment clock, retrograde wall time and command identity collisions fail closed',()=>{
  const s=live();
  assert.strictEqual(rejected(s,{...tick('environment',s.wallMs+50000),planetTime:8},'environmentClockIsNotConstructionClock').state,s);
  rejected(s,tick('ย้อน',s.wallMs-1),'invalidGrowthCommand');
  rejected(s,tick('time-travel',s.wallMs-1),'wallClockReversed');
  rejected(s,cmd('collect','collect.K-ATTN',s.wallMs,{knowledgeId:generic}),'conflictingOperationId');
  rejected(s,cmd('forecast','weather',s.wallMs,{knowledgeId:att}),'unknownGrowthCommand');
  assert.equal(plot(s).phase,2);
});

test('operation, evidence, cross-projection and cross-action replays do not double-count',()=>{
  const first=verify('first',mat);
  const s=run(initial(),collect('collect-matrix',mat),first);
  assert.equal(projectGrowth(s).plots.filter(p=>p.knowledgeId===mat&&p.phase===2).length,2);
  const exact=accepted(s,first);
  assert.equal(exact.reason,'duplicateOperation'); assert.strictEqual(exact.state,s);
  const relabeled=accepted(s,verify('replay-elsewhere',mat,100,T+11,first.evidenceId));
  assert.equal(relabeled.reason,'duplicateEvidence'); assert.strictEqual(relabeled.state,s);
  const switched=accepted(s,review('as-review',mat,T+11,first.evidenceId));
  assert.equal(switched.reason,'duplicateEvidence'); assert.strictEqual(switched.state,s);
  assert.equal(projectGrowth(s).contributions.length,1);
  assert.equal(knowledge(s,mat).maturity,0);
});

test('practice is separate, preserves one shared project, and unlocks only the independently tested local facility',()=>{
  const s=live(mat,100);
  const pending=practice('pending-application',mat,'D-GENERIC',T+20,'generic-scope-1',{outcome:'pending',independent:false,projectId:'one.project'});
  const after=run(s,pending,practice('real-use',mat,'D-ML',T+21,'ml-application',{projectId:'one.project'}),tick('built-math',T+50000));
  const projected=projectGrowth(after);
  assert.equal(projected.practiceProjects.length,1);
  assert.equal(projected.practiceProjects[0].claims.length,2);
  const ml=plot(after,'P-ML-01|matrix'), alt=plot(after,'P-GENERIC-A9|matrix');
  assert.equal(ml.practice.count,1); assert.equal(alt.practice.count,0);
  assert.equal(ml.practice.facilities.length,1); assert.equal(alt.practice.facilities.length,0);
  assert.equal(ml.practice.facilities[0].classification,'functional');
  assert.equal(ml.mastery,100); assert.equal(alt.mastery,100);
  assert.equal(projected.coverage.total,1);
  assert.equal(projected.contributions.length,2);
});

test('early approved practice stays a distinct fact but cannot bypass first mastery',()=>{
  const s=run(initial(),collect('collect'),practice('actual-lab'));
  assert.equal(knowledge(s).mastery,null);
  assert.equal(knowledge(s).practice.count,1);
  assert.equal(projectGrowth(s).projects.length,0);
  const w=run(s,tick('offline-without-master',T+50000,'reopen'));
  assert.equal(plot(w).phase,1);
  const p=run(w,verify('actual-mastery',att,70,T+50001));
  assert.equal(plot(p).projects.filter(q=>q.status==='authorized').length,2);
});

test('review maturity at full score never creates practice facilities or changes the capped structure',()=>{
  const s=run(live(att,100),review('rv1',att,T+30),review('rv2',att,T+40),tick('built',T+50000));
  const p=plot(s);
  assert.equal(p.phase,3); assert.equal(p.mastery,100); assert.equal(p.builtLevel,3);
  assert.equal(p.effectiveLevel,3); assert.equal(p.maturity,2);
  assert.equal(p.practice.count,0); assert.deepEqual(p.practice.facilities,[]);
  assert.equal(projectGrowth(s).projects.filter(p=>p.kind==='practice').length,0);
  const target=evaluateGrowthTarget(s,'target.attention');
  assert.deepEqual(target.conditions.map(c=>[c.metric,c.met]),[['mastery',true],['practice',false],['maturity',true]]);
  assert.equal(target.met,false);
});

test('stable dormant neighborhood, direct two-item revival and temporary unrelated response',()=>{
  const c=run(initial(),collect('c.attn'),collect('c.matrix',mat),collect('c.transform',trans),
     verify('v.attn'),verify('v.matrix',mat),verify('v.transform',trans),tick('older',T+70000));
  const before=projectGrowth(c);
  assert.ok([att,mat,trans].every(id=>before.knowledge.find(k=>k.id===id).dormant));
  const batch=cmd('verifyBatch','revive',T+70001,{items:[
    {...review('unused-a',att,T+70001,'rv.attn'),type:'review'},
    {...review('unused-b',mat,T+70001,'rv.matrix'),type:'review'},
    {type:'review',knowledgeId:trans,outcome:'uncovered'}
  ]});
  const r=accepted(c,batch);
  assert.deepEqual(r.outcomes.map(o=>o.outcome),['pass','pass','uncovered']);
  assert.equal(knowledge(r.state,att).dormant,false); assert.equal(knowledge(r.state,mat).dormant,false);
  assert.equal(knowledge(r.state,trans).dormant,true);
  assert.equal(knowledge(r.state,trans).neighborResponse,true);
  assert.equal(knowledge(r.state,trans).lastVerifiedAtMs,knowledge(c,trans).lastVerifiedAtMs);
  assert.equal(knowledge(r.state,trans).maturity,0);
  assert.equal(knowledge(r.state,trans).mastery,70);
  const late=run(r.state,tick('after-response',T+70002+GROWTH_DEMO.responseMs));
  assert.equal(knowledge(late,trans).neighborResponse,false);
  assert.equal(knowledge(late,trans).dormant,true);
});

test('batch separates passed, failed and unverified items; one qualified root does not duplicate rewards',()=>{
  const s=run(initial(),collect('collect.attn'),collect('collect.mat',mat),collect('collect.other',trans));
  const fields={evidenceId:'one-valid-document-item',sourceRef:'synthetic/batch/item',independent:true};
  const r=accepted(s,cmd('verifyBatch','bundle',T+55,{items:[
    {type:'verify',knowledgeId:att,score:81,...fields},
    {type:'verify',knowledgeId:mat,score:77,...fields},
    {type:'verify',knowledgeId:trans,score:34,independent:true,evidenceId:'fail-proof',sourceRef:'synthetic/batch/fail'},
    {type:'verify',knowledgeId:trans,score:100,independent:false,evidenceId:'hinted-proof',sourceRef:'synthetic/batch/hint'}
  ]}));
  assert.deepEqual(r.outcomes.map(o=>o.outcome),['pass','pass','fail','pending']);
  assert.equal(r.effects.filter(e=>e.type==='contribution').length,1);
  assert.equal(knowledge(r.state,att).mastery,81);
  assert.equal(knowledge(r.state,mat).mastery,77);
  assert.equal(knowledge(r.state,trans).mastery,null);
  assert.equal(projectGrowth(r.state).coverage.total,3);
  assert.equal(projectGrowth(r.state).coverage.verified,2);
  const trace=traceGrowthEvidence(r.state,fields.evidenceId);
  assert.equal(trace.proofs.length,2);
  assert.equal(trace.history.length,1);
  assert.equal(trace.contributions.length,1);
});


test('spot checks are bound to exact pending row and evidence, not independent work elsewhere',()=>{
  const c=run(live(att,70),collect('collect.matrix',mat,T+20),verify('unrelated-verify',mat,100,T+21),
    cmd('selfAssess','pending',T+22,{knowledgeId:att,projectId:'draft.attention',trusted:true,score:100}));
  rejected(c,cmd('spotCheck','wrong',T+23,{knowledgeId:mat,projectId:'draft.attention',evidenceId:'other-whole',independent:true,score:100,sourceRef:'synthetic/wrong'}),'wrongOrAlreadyResolvedAudit');
  const other=run(c,tick('later',T+100000,'reopen'));
  const pending=projectGrowth(other).projects.find(x=>x.id==='draft.attention');
  assert.equal(pending.status,'pendingAudit');
  assert.equal(pending.stageProgress,0.35);
  assert.equal(pending.finishAtMs,null);
  assert.equal(knowledge(other).mastery,70);
  const v=accepted(other,cmd('spotCheck','right',T+100001,{knowledgeId:att,projectId:'draft.attention',evidenceId:'attention-checked',independent:true,score:82,sourceRef:'synthetic/right'}));
  const checked=projectGrowth(v.state).projects.find(x=>x.id==='draft.attention');
  assert.equal(checked.auditResolution,'verified');
  assert.equal(checked.status,'cancelled');
  assert.equal(checked.completedAtMs,null);
  assert.equal(knowledge(v.state).mastery,82);
  assert.equal(plot(v.state).effectiveLevel,2);
  assert.ok(v.effects.some(e=>e.type==='construction-authorized'&&e.targetLevel===2));
  const once=accepted(v.state,tick('complete-verified-expansion',T+140000,'reopen'));
  assert.equal(plot(once.state).builtLevel,2);
  assert.equal(projectGrowth(once.state).projects.find(x=>x.id==='draft.attention').status,'cancelled');
});

test('a low independent spot check closes only its proposal without score/award or automatic expansion',()=>{
  const s=run(live(),cmd('selfAssess','pending',T+11,{knowledgeId:att,projectId:'wrong-prediction',trusted:true,score:100}));
  const r=accepted(s,cmd('spotCheck','actual',T+12,{knowledgeId:att,projectId:'wrong-prediction',evidenceId:'checked-but-failed',independent:true,score:30,sourceRef:'synthetic/mismatch'}));
  assert.equal(r.effects.length,0);
  assert.equal(projectGrowth(r.state).projects.find(p=>p.id==='wrong-prediction').status,'rejected');
  assert.equal(knowledge(r.state).mastery,70); assert.equal(knowledge(r.state).effectiveLevel,1);
});

test('only independent correction reduces effective level, preserves historical thriving plot and already issued history',()=>{
  const cs=getGrowthScenarios(T).phases.ai[4];
  const high=replayGrowth(initial(),cs).state, before=plot(high);
  const backup=serializeGrowth(high);
  const oldViews=JSON.stringify(projectGrowth(high).contributions);
  assert.equal(before.phase,4);
  const passedLower=run(high,verify('independent-but-ordinary-recheck',att,65,high.wallMs+10));
  assert.equal(knowledge(passedLower).mastery,100);
  assert.equal(plot(passedLower).effectiveLevel,3);
  rejected(high,{...correction('not-confirmed',att,'phase.ai.deep',55,high.wallMs+1),independent:false},'independentEvidenceRequired');
  const afterSleep=run(high,tick('sleep',high.wallMs+3600000,'reopen'));
  assert.equal(plot(afterSleep).dormant,true);
  assert.equal(plot(afterSleep).mastery,100);
  assert.equal(plot(afterSleep).phase,4);
  assert.equal(JSON.stringify(projectGrowth(afterSleep).contributions),oldViews);
  const corrected=accepted(restoreGrowth(backup),correction('valid-correction',att,'phase.ai.deep',55,high.wallMs+20));
  const p=plot(corrected.state), ev=corrected.effects.filter(e=>e.type==='contribution-correction');
  assert.equal(p.mastery,70); assert.equal(p.effectiveLevel,1); assert.equal(p.builtLevel,3);
  assert.equal(p.phase,4); assert.equal(p.phaseCurrent,3); assert.equal(p.maintenance,true);
  assert.deepEqual(p.position,before.position); assert.deepEqual(p.practice.facilities,before.practice.facilities);
  assert.equal(ev.length,1); assert.equal(ev[0].newDp,2);
  assert.equal(projectGrowth(corrected.state).contributions.length,projectGrowth(high).contributions.length);
  const trace=traceGrowthEvidence(corrected.state,'phase.ai.deep',att);
  assert.equal(trace.proofs[0].originalScore,100); assert.equal(trace.proofs[0].score,55);
  assert.equal(trace.proofs[0].revisions[0].evidenceId,'valid-correction');
  assert.equal(trace.contributions[0].dp,4);
  const replay=accepted(corrected.state,verify('rerun-old-master',att,100,corrected.state.wallMs+1,'phase.ai.deep'));
  assert.strictEqual(replay.state,corrected.state);
  assert.equal(replay.reason,'duplicateEvidence'); assert.deepEqual(replay.effects,[]);
});

test('correction before the finish stops only unfinished now-unauthorized work',()=>{
  const s=live(att,100);
  assert.equal(plot(s).projects.filter(p=>p.status==='authorized').length,2);
  const r=accepted(s,correction('withdraw-proof',att,'first.K-ATTN',null,T+11));
  assert.equal(plot(r.state).phase,1);
  assert.equal(knowledge(r.state).mastery,null);
  assert.equal(r.effects.filter(e=>e.type==='construction-cancelled').length,2);
  const later=accepted(r.state,tick('reopen-no-authorization',T+90000,'reopen'));
  assert.deepEqual(later.effects,[]);
  assert.equal(plot(later.state).phase,1);
  assert.equal(projectGrowth(later.state).completedProjectCount,0);
});

test('a shared receipt with another independently established item survives a correction of one item',()=>{
  const s=run(initial(),collect('c.attn'),collect('c.mat',mat));
  const c=cmd('verifyBatch','shared',T+1,{items:[
    {type:'verify',knowledgeId:att,score:80,evidenceId:'real-shared-item',independent:true,sourceRef:'synthetic/shared/attn'},
    {type:'verify',knowledgeId:mat,score:83,evidenceId:'real-shared-item',independent:true,sourceRef:'synthetic/shared/matrix'}
  ]});
  const both=accepted(s,c);
  assert.equal(both.effects.filter(e=>e.type==='contribution').length,1);
  const corrected=accepted(both.state,correction('attn-open-proof',att,'real-shared-item',null,T+2));
  assert.equal(knowledge(corrected.state,att).mastery,null);
  assert.equal(knowledge(corrected.state,mat).mastery,83);
  assert.deepEqual(corrected.effects.filter(e=>e.type==='contribution-correction'),[]);
});

test('storage restores deterministic journal only, rejects foreign namespace or corrupted replay and does not trust injected values',()=>{
  const s=replayGrowth(initial(),getGrowthScenarios(T).phases.ai[4]).state;
  const raw=serializeGrowth(s);
  assert.equal(serializeGrowth(restoreGrowth(raw)),raw);
  const second=JSON.parse(raw);
  second.wallMs+=999999; second.contributions=[{dp:99_999}]; second.projects={'fake':{phase:4}};
  const proof=restoreGrowth(second);
  assert.deepEqual(projectGrowth(proof),projectGrowth(s));
  assert.throws(()=>restoreGrowth('{"schema":"the-real-user-db","simulation":false,"journal":[]}'),/notGrowthArchive/);
  assert.throws(()=>restoreGrowth('{incomplete'),SyntaxError);
  const bad=JSON.parse(raw);
  bad.journal.push({...bad.journal.at(-1),atMs:T});
  assert.throws(()=>restoreGrowth(bad),/invalidGrowthArchive/);
});

test('projection objects are detached from authority and deterministic fixture IDs remain fixed',()=>{
  const s=live();
  const view=projectGrowth(s);
  view.plots[0].position[0]+=8000;view.history[0].outcomes[0].status='fake';
  view.contributions[0].proofKeys.push('fake');view.projects[0].sourceRef='fake';
  assert.equal(plot(s).position[0],225);
  assert.notEqual(projectGrowth(s).history[0].outcomes[0].status,'fake');
  assert.notEqual(projectGrowth(s).projects[0].sourceRef,'fake');
  const forged=structuredClone(DEFAULT_GROWTH_FIXTURE);
  forged.sites[0].siteId=forged.sites[1].siteId;
  assert.throws(()=>createGrowthState(T,forged),/invalidSiteFixture/);
});

test('maturity cap prevents indefinite decorative progression, empty time never raises it',()=>{
  const actions=Array.from({length:9},(_,i)=>review('review'+i,att,T+101+i));
  const s=run(live(att,100),...actions,tick('far',T+80000,'reopen'));
  assert.equal(knowledge(s).maturity,GROWTH_DEMO.maturityLimit);
  assert.equal(plot(s).mastery,100);
  assert.equal(plot(s).practice.count,0);
  assert.deepEqual(plot(s).practice.facilities,[]);
});

test('weighted mastery and coverage reflect official knowledge, never candidate, projections or auxiliary objects',()=>{
  const s=run(initial(),collect('a'),collect('m',mat),verify('av',att,90),verify('mv',mat,70),
    practice('p',mat,'D-ML',T+11),tick('wait',T+45000));
  assert.equal(projectGrowth(s).coverage.weightedMastery,(90*2+70)/3);
  assert.equal(projectGrowth(s).coverage.total,2);
  assert.equal(projectGrowth(s).coverage.verified,2);
  const withPending=run(s,collect('trans',trans,T+45001));
  assert.equal(projectGrowth(withPending).coverage.weightedMastery,(90*2+70)/3);
  assert.equal(projectGrowth(withPending).coverage.total,3);
  assert.equal(projectGrowth(withPending).coverage.pending,1);
});

