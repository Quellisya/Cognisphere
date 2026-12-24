import test from 'node:test';
import assert from 'node:assert/strict';
import {performance} from 'node:perf_hooks';
import {createRegistry,fixtureRegistry,syntheticRecords,ARCHETYPES,STYLES,SCHEMA} from './registry.mjs';

const row=(knowledgeId,planetId='planet-a',topicId='topic-a',extras={})=>({
  knowledgeId,name:'知识 '+knowledgeId,planetId,topicId,planetName:'甲星球',topicName:'缓存',...extras
});
const code=(name)=>({code:name});
const add=(reg,rows,key)=>reg.commitBatch(reg.previewBatch(rows),{
  approvedKnowledgeIds:rows.map(v=>v.knowledgeId),idempotencyKey:key
});
const layout={originX:120,originZ:-240,plotSpacing:20,districtRows:2,districtColumns:2,streetGap:12};

test('approved subset, duplicate reuse and conflicts are exact and do not write unapproved ideas',()=>{
  const r=createRegistry(),p=r.previewBatch([row('L1'),row('L2'),row('L1')]);
  assert.equal(r.size,0);assert.equal(r.revision,0);assert.equal(p.rows.length,2);
  assert.throws(()=>r.commitBatch(p,{idempotencyKey:'first'}),code('APPROVAL_REQUIRED'));
  assert.throws(()=>r.commitBatch(p,{approvedKnowledgeIds:['absent'],idempotencyKey:'first'}),code('APPROVAL_SCOPE'));
  assert.throws(()=>r.commitBatch({...p},{approvedKnowledgeIds:['L1'],idempotencyKey:'first'}),code('UNKNOWN_PREVIEW'));
  const a=r.commitBatch(p,{approvedKnowledgeIds:['L1','L1'],idempotencyKey:'first'});
  assert.deepEqual(a.created,['L1']);assert.equal(r.size,1);assert.equal(r.get('L2'),null);
  assert.deepEqual(r.commitBatch(p,{approvedKnowledgeIds:['L1'],idempotencyKey:'first'}),a);
  assert.throws(()=>r.commitBatch(p,{approvedKnowledgeIds:['L2'],idempotencyKey:'first'}),code('IDEMPOTENCY_CONFLICT'));
  assert.throws(()=>r.commitBatch(p,{approvedKnowledgeIds:['L2'],idempotencyKey:'another'}),code('STALE_PREVIEW'));
  assert.throws(()=>r.previewBatch([row('L1'),row('L1','planet-b')]),code('DUPLICATE_CONFLICT'));
  const initial=r.get('L1'),reused=add(r,[row('L1','planet-a','topic-a',{name:'不能自动改名',style:'slate'})],'reuse');
  assert.deepEqual(reused.reused,['L1']);assert.deepEqual(r.get('L1'),initial);
  assert.throws(()=>add(r,[row('L1','planet-b')],'wrong'),code('MIGRATION_REQUIRED'));
  assert.deepEqual(r.get('L1'),initial);
});

test('commit is atomic on recipe failure and does not reserve a rejected location',()=>{
  const r=createRegistry({recipeFactory:(v,s)=>v.knowledgeId==='bad'?{version:0}:{
    version:1,seed:s,archetype:'arcade',style:'jade'
  }});
  const before=r.serialize();
  assert.throws(()=>add(r,[row('good'),row('bad')],'might-fail'),code('INVALID_RECIPE'));
  assert.deepEqual(r.serialize(),before);
  add(r,[row('good')],'recovered');
  assert.deepEqual(r.get('good').plot,{x:0,z:0});
});

test('append fills topic then expands adjacent, does not reposition earlier urban memory',()=>{
  const r=createRegistry({layout});
  add(r,[row('a0'),row('a1'),row('b0','planet-a','topic-b'),row('a2'),row('a3')],'small');
  const before=r.list(),plot0=before[0].plot;
  assert.deepEqual(plot0,{x:120,z:-240});assert.equal(r.districts({planetId:'planet-a',topicId:'topic-a'}).length,1);
  add(r,[row('a4'),row('a5'),row('b1','planet-a','topic-b'),row('other','planet-b','topic-a')],'expand');
  for(const prior of before)assert.deepEqual(r.get(prior.knowledgeId),prior);
  const zones=r.districts({planetId:'planet-a',topicId:'topic-a'});
  assert.deepEqual(zones.map(x=>x.buildingCount),[4,2]);
  assert.equal(Math.abs(zones[0].cell.u-zones[1].cell.u)+Math.abs(zones[0].cell.v-zones[1].cell.v),1);
  assert.equal(r.list({districtId:zones[1].districtId}).length,2);
  assert.equal(r.resolvePlot('planet-a',plot0).knowledgeId,'a0');
  assert.equal(r.resolvePlot('planet-b',plot0).knowledgeId,'other');
  assert.equal(r.resolvePlot('planet-a',{x:121,z:-240}),null);
  assert.equal(r.list({planetId:'planet-b',districtId:zones[1].districtId}).length,0);
});

test('rename, detached read model, serialization, style/version replay and receipts',()=>{
  const custom=(input,seed)=>({version:2,seed,archetype:'future',style:'pack-beta',components:{window:7,roof:4}});
  const r=createRegistry({recipeFactory:custom,layout});
  const receipt=add(r,[row('x','p','t',{aliases:['a','a','甲']})],'original');
  const initial=r.get('x');const updated=r.rename('x','更新后的名字',{expectedVersion:initial.version});
  assert.equal(updated.version,initial.version+1);assert.deepEqual(updated.aliases,['a','甲']);
  assert.deepEqual(updated.recipe,initial.recipe);assert.deepEqual(updated.plot,initial.plot);
  assert.equal(updated.buildingId,initial.buildingId);
  assert.throws(()=>r.rename('x','过时更新',{expectedVersion:initial.version}),code('STALE_RECORD'));
  updated.recipe.components.roof=29;updated.plot.x=0;
  assert.equal(r.get('x').recipe.components.roof,4);assert.equal(r.get('x').plot.x,120);
  const snap=r.serialize(),reopened=createRegistry({snapshot:JSON.stringify(snap),recipeFactory:()=>{throw Error('should not rebuild old recipes');}});
  assert.deepEqual(reopened.serialize(),snap);assert.deepEqual(reopened.getReceipt('original'),receipt);
  const again=r.get('x');assert.deepEqual(reopened.get('x'),again);
  assert.throws(()=>createRegistry({snapshot:snap,layout:{originX:5}}),code('LAYOUT_MISMATCH'));
});

test('migration requires confirmation, rejects collision and stale plans, preserves IDs and former navigation',()=>{
  const r=createRegistry({layout});
  add(r,[row('k'),row('neighbor'),row('destination','planet-b','topic-b',{planetName:'乙星',topicName:'地址'})],'stage');
  const first=r.get('k'),dest=r.get('destination');
  assert.throws(()=>r.previewMigration('k',{planetId:'planet-b',topicId:'topic-b',plot:dest.plot}),code('PLOT_OCCUPIED'));
  assert.throws(()=>r.previewMigration('k',{planetId:'planet-b',topicId:'other',plot:dest.plot}),code('PLOT_WRONG_DISTRICT'));
  const stale=r.previewMigration('k',{planetId:'planet-b',topicId:'topic-b'});
  add(r,[row('while-preview','planet-b','topic-b')],'occupy');
  assert.throws(()=>r.commitMigration(stale,{approved:true,idempotencyKey:'stale'}),code('STALE_PREVIEW'));
  const p=r.previewMigration('k',{planetId:'planet-b',topicId:'topic-b',planetName:'乙星',topicName:'地址'});
  assert.throws(()=>r.commitMigration(p,{idempotencyKey:'move'}),code('APPROVAL_REQUIRED'));
  const m=r.commitMigration(p,{approved:true,idempotencyKey:'move'});
  const moved=r.get('k');
  assert.deepEqual(m.to.plot,p.to.plot);assert.deepEqual(moved.plot,p.to.plot);
  assert.equal(moved.buildingId,first.buildingId);assert.deepEqual(moved.recipe,first.recipe);
  assert.equal(r.resolvePlot(first.planetId,first.plot).former,true);
  assert.equal(r.resolvePlot(moved.planetId,moved.plot).former,false);
  assert.equal(r.get('destination').plot.x,dest.plot.x);
  assert.equal(r.districts({planetId:'planet-a'})[0].buildingCount,1);
  const re=createRegistry({snapshot:r.serialize()});assert.deepEqual(re.resolvePlot(first.planetId,first.plot),r.resolvePlot(first.planetId,first.plot));
  const u=re.previewUndo('move');re.commitUndo(u,{approved:true,idempotencyKey:'undo-move'});
  assert.deepEqual(re.get('k').plot,first.plot);assert.equal(re.get('k').planetName,first.planetName);
  assert.equal(re.resolvePlot(first.planetId,first.plot).former,false);
  assert.equal(re.resolvePlot(moved.planetId,moved.plot).former,true);
  assert.deepEqual(createRegistry({snapshot:re.serialize()}).serialize(),re.serialize());
});

test('undo last new batch frees its spots only and rejects later dependent edits',()=>{
  const r=createRegistry({layout});
  add(r,[row('retained')],'begin');
  const kept=r.get('retained');add(r,[row('soon-removed')],'temporary');
  const p=r.previewUndo('temporary');
  assert.throws(()=>r.commitUndo(p,{idempotencyKey:'remove'}),code('APPROVAL_REQUIRED'));
  r.commitUndo(p,{idempotencyKey:'remove',approved:true});
  assert.equal(r.get('soon-removed'),null);assert.deepEqual(r.get('retained'),kept);
  add(r,[row('edited')],'edit-source');const stale=r.previewUndo('edit-source');r.rename('edited','新名字');
  assert.throws(()=>r.commitUndo(stale,{idempotencyKey:'unsafe',approved:true}),code('STALE_PREVIEW'));
  assert.throws(()=>r.previewUndo('edit-source'),code('UNDO_CONFLICT'));
});

test('several references preserve the unique base building and same reference id is idempotent',()=>{
  const r=createRegistry();add(r,[row('unique')],'once');
  const pre=r.get('unique'),a={referenceId:'R1',fromPlanetId:'planet-b',fromTopicId:'other'};
  assert.throws(()=>r.addReference('unique',a),code('APPROVAL_REQUIRED'));
  r.addReference('unique',a,{approved:true});
  r.addReference('unique',a,{approved:true});
  r.addReference('unique',{...a,referenceId:'R2',fromPlanetId:'planet-c'},{approved:true});
  assert.throws(()=>r.addReference('unique',{...a,fromPlanetId:'planet-d'},{approved:true}),code('REFERENCE_CONFLICT'));
  assert.equal(r.references('unique').length,2);assert.equal(r.size,1);assert.deepEqual(r.get('unique'),pre);
  assert.deepEqual(createRegistry({snapshot:r.serialize()}).references('unique'),r.references('unique'));
});

test('first verification, duplicate evidence and correction preserve history and cannot be forged',()=>{
  let trusted=false;
  const r=createRegistry({acceptGrowthEvent:x=>trusted&&x.evidenceId.startsWith('approved:')});
  add(r,[row('growth','p','t',{stage:4,verified:true})],'draft');
  const p=r.get('growth');assert.equal(p.stage,0);assert.equal(p.effectiveStage,0);
  const event=(eventId,evidenceId,stage,kind='verification')=>({eventId,evidenceId,stage,kind,knowledgeId:'growth'});
  const first=event('F','approved:first',1),second=event('T','approved:practice',3);
  assert.throws(()=>r.applyGrowthEvent({...first,verified:true}),code('UNVERIFIED_GROWTH'));
  trusted=true;assert.throws(()=>r.applyGrowthEvent(second),code('FIRST_VERIFICATION_REQUIRED'));
  r.applyGrowthEvent(first);r.applyGrowthEvent(second);
  const after=r.get('growth'),revision=r.revision;
  r.applyGrowthEvent(second);r.applyGrowthEvent({...second,eventId:'same-evidence-another-event'});
  assert.equal(r.revision,revision);assert.deepEqual(r.get('growth'),after);
  assert.throws(()=>r.applyGrowthEvent({...second,stage:4}),code('EVENT_CONFLICT'));
  assert.throws(()=>r.applyGrowthEvent({...second,stage:4,eventId:'erroneous'}),code('EVIDENCE_CONFLICT'));
  r.applyGrowthEvent(event('C','approved:correction',0,'correction'));
  const corrected=r.get('growth');assert.equal(corrected.stage,3);assert.equal(corrected.effectiveStage,0);
  assert.deepEqual(corrected.plot,p.plot);assert.deepEqual(corrected.recipe,p.recipe);
  const snapshot=r.serialize();assert.deepEqual(createRegistry({snapshot}).get('growth'),corrected);
  snapshot.records[0].stage=4;assert.throws(()=>createRegistry({snapshot}),code('INVALID_SNAPSHOT'));
  const reopened=createRegistry({snapshot:r.serialize()});
  assert.throws(()=>reopened.applyGrowthEvent(event('N','approved:new',4)),code('UNVERIFIED_GROWTH'));
});

test('fresh registry 100, append 1,000 then 10,000 and reopen without collisions or silent replacement',t=>{
  const r=createRegistry({layout}),inputs=syntheticRecords(10000);
  const timings={},start=performance.now();
  let before=0,untouched=[];
  for(const n of [100,1000,10000]){
    const at=performance.now();add(r,inputs.slice(before,n),'accept-'+n);timings['accept'+n+'ms']=Math.round(performance.now()-at);before=n;
    const rows=r.list();assert.equal(rows.length,n);
    assert.equal(new Set(rows.map(x=>x.buildingId)).size,n);
    assert.equal(new Set(rows.map(x=>JSON.stringify([x.planetId,x.plot.x,x.plot.z]))).size,n);
    assert.equal(rows.some(x=>x.stage!==0||x.recipe.version!==1||!ARCHETYPES.includes(x.recipe.archetype)||!STYLES.includes(x.recipe.style)),false);
    for(const x of untouched)assert.deepEqual(r.get(x.knowledgeId),x);
    if(n===100)untouched=rows;
  }
  const full=r.list(),zones=r.districts();
  assert.equal(zones.reduce((n,d)=>n+d.buildingCount,0),10000);
  assert.ok(new Set(zones.map(d=>d.planetId)).size>=3);
  assert.ok(zones.some(d=>d.buildingCount===4));
  const json=JSON.stringify(r.serialize()),at=performance.now();
  const reopen=createRegistry({snapshot:json});
  timings.reopen10000ms=Math.round(performance.now()-at);
  assert.deepEqual(reopen.list(),full);
  for(const i of [0,101,1789,9999])assert.equal(reopen.resolvePlot(full[i].planetId,full[i].plot).knowledgeId,full[i].knowledgeId);
  assert.equal(reopen.getReceipt('accept-10000').created.length,9000);
  t.diagnostic(JSON.stringify({...timings,districts:zones.length,snapshotBytes:Buffer.byteLength(json),totalMs:Math.round(performance.now()-start)}));
});

test('staged fixture actually seeds trusted evidence and reopens with every visual stage',()=>{
  const fixture=fixtureRegistry(100,{staged:true,layout}),rows=fixture.list();
  assert.deepEqual(new Set(rows.map(r=>r.stage)),new Set([0,1,2,3,4]));
  const snap=fixture.serialize();assert.equal(snap.schema,SCHEMA);
  assert.deepEqual(createRegistry({snapshot:snap}).list(),rows);
  const r=createRegistry({snapshot:snap});
  assert.throws(()=>r.applyGrowthEvent({eventId:'fake',knowledgeId:rows[0].knowledgeId,evidenceId:'fake',kind:'verification',stage:1}),
    code('UNVERIFIED_GROWTH'));
});



test('enclosed topics gain a road-linked child without rearranging surrounding districts',()=>{
  const r=createRegistry({layout});
  add(r,[0,1,2,3,4,5,6,7,8].map(i=>row('original-'+i,'planet-a','topic-'+i)),'ring');
  const base=r.list();
  add(r,[1,2,3,4].map(i=>row('infill-'+i,'planet-a','topic-0')),'extend');
  assert.equal(r.districts({topicId:'topic-0'}).length,2);
  const [primary,child]=r.districts({topicId:'topic-0'});
  assert.deepEqual(child.connection,{kind:'road',fromDistrictId:primary.districtId});
  assert.equal(primary.buildingCount,4);assert.equal(child.buildingCount,1);
  assert.ok(Math.abs(child.cell.u-primary.cell.u)+Math.abs(child.cell.v-primary.cell.v)>1);
  for(const x of base)assert.deepEqual(r.get(x.knowledgeId),x);
  assert.deepEqual(createRegistry({snapshot:r.serialize()}).districts(),r.districts());
});

test('explicit migration can reclaim its own former plot even after other valid operations',()=>{
  const r=createRegistry();
  add(r,[row('remember')],'seed');
  const original=r.get('remember');
  const away=r.previewMigration('remember',{planetId:'planet-b',topicId:'topic-b'});
  r.commitMigration(away,{approved:true,idempotencyKey:'away'});
  const remote=r.get('remember');r.rename('remember','改过的名称');
  const returnHome=r.previewMigration('remember',{planetId:original.planetId,topicId:original.topicId,plot:original.plot});
  r.commitMigration(returnHome,{approved:true,idempotencyKey:'back'});
  assert.deepEqual(r.get('remember').plot,original.plot);assert.equal(r.get('remember').name,'改过的名称');
  assert.equal(r.resolvePlot(original.planetId,original.plot).former,false);
  assert.equal(r.resolvePlot(remote.planetId,remote.plot).former,true);
  assert.deepEqual(createRegistry({snapshot:r.serialize()}).serialize(),r.serialize());
});

test('recipe changes require a scoped preview and explicit approval without touching learning or location',()=>{
  const r=createRegistry({acceptGrowthEvent:e=>e.evidenceId==='S05-approved'});
  add(r,[row('edited'),row('other')],'base');
  r.applyGrowthEvent({eventId:'first:S05',knowledgeId:'edited',evidenceId:'S05-approved',kind:'verification',stage:1});
  r.addReference('edited',{referenceId:'existing-ref',fromPlanetId:'remote',fromTopicId:'reading'},{approved:true});
  const before=r.serialize(),old=r.get('edited'),other=r.get('other');
  const style=STYLES.find(x=>x!==old.recipe.style);
  const shape=ARCHETYPES.find(x=>x!==old.recipe.archetype);
  const component=(old.recipe.components.window+1)%3;
  const preview=r.previewRecipe('edited',{style,archetype:shape,components:{window:component}});
  assert.deepEqual(preview.from,old.recipe);
  assert.equal(preview.to.style,style);assert.equal(preview.to.archetype,shape);
  assert.equal(preview.to.seed,old.recipe.seed);assert.equal(preview.to.version,old.recipe.version);
  assert.deepEqual(preview.to.components,{...old.recipe.components,window:component});
  assert.deepEqual(r.serialize(),before);
  assert.throws(()=>r.commitRecipe(preview,{idempotencyKey:'recipe-edit'}),code('APPROVAL_REQUIRED'));
  assert.throws(()=>r.commitRecipe(preview,{approved:false,idempotencyKey:'recipe-edit'}),code('APPROVAL_REQUIRED'));
  assert.throws(()=>r.commitRecipe({...preview},{approved:true,idempotencyKey:'recipe-edit'}),code('UNKNOWN_PREVIEW'));
  assert.deepEqual(r.serialize(),before);
  const receipt=r.commitRecipe(preview,{approved:true,idempotencyKey:'recipe-edit'});
  assert.deepEqual(r.get('edited'),{...old,version:old.version+1,recipe:preview.to});
  assert.deepEqual(r.get('other'),other);assert.deepEqual(r.serialize().events,before.events);
  assert.deepEqual(r.serialize().references,before.references);assert.deepEqual(r.serialize().districts,before.districts);
  assert.deepEqual(receipt.from,old.recipe);assert.deepEqual(receipt.to,preview.to);
  assert.equal(receipt.kind,'recipe');
  assert.deepEqual(r.commitRecipe(preview,{approved:true,idempotencyKey:'recipe-edit'}),receipt);
  const second=r.previewRecipe('edited',{seed:(old.recipe.seed+1)>>>0});
  assert.throws(()=>r.commitRecipe(second,{approved:true,idempotencyKey:'recipe-edit'}),code('IDEMPOTENCY_CONFLICT'));
});

test('invalid recipe versions, shapes, materials and component values are never silently substituted',()=>{
  const r=createRegistry();add(r,[row('k')],'seed');
  const before=r.serialize();
  for(const patch of [
    {version:2}, {style:'unknown-material'}, {archetype:'unsupported-template'},
    {components:{window:3}}, {components:{roof:2,equipment:9}},
    {components:{uninstalledProp:0}}
  ]) assert.throws(()=>r.previewRecipe('k',patch),code('UNSUPPORTED_RECIPE'));
  for(const patch of [{stage:4},{knowledgeId:'other'},{components:null},{seed:-1},{seed:undefined},{}])
    assert.throws(()=>r.previewRecipe('k',patch),code('INVALID_RECIPE'));
  assert.throws(()=>r.previewRecipe('k',{style:r.get('k').recipe.style}),code('UNCHANGED_RECIPE'));
  assert.deepEqual(r.serialize(),before);
  const archived=createRegistry({recipeFactory:(row,seed)=>({version:2,seed,archetype:'future',style:'oldPack'})});
  add(archived,[row('archived')],'archived');
  const reopened=createRegistry({snapshot:archived.serialize()});
  assert.throws(()=>reopened.previewRecipe('archived',{style:'jade'}),code('UNSUPPORTED_RECIPE'));
  assert.deepEqual(reopened.get('archived'),archived.get('archived'));
});

test('concurrent recipe previews and later changes invalidate stale authorization and undo',()=>{
  const r=createRegistry();add(r,[row('k')],'seed');
  const p1=r.previewRecipe('k',{seed:(r.get('k').recipe.seed+1)>>>0});
  const p2=r.previewRecipe('k',{seed:(r.get('k').recipe.seed+2)>>>0});
  r.commitRecipe(p1,{approved:true,idempotencyKey:'winning'});
  const after=r.serialize();
  assert.throws(()=>r.commitRecipe(p2,{approved:true,idempotencyKey:'loser'}),code('STALE_PREVIEW'));
  assert.deepEqual(r.serialize(),after);
  const plannedUndo=r.previewUndo('winning');
  assert.equal(plannedUndo.knowledgeId,'k');
  assert.deepEqual(plannedUndo.from,p1.to);assert.deepEqual(plannedUndo.to,p1.from);
  r.rename('k','新名称');
  const afterOtherChange=r.serialize();
  assert.throws(()=>r.commitUndo(plannedUndo,{approved:true,idempotencyKey:'stale-undo'}),code('STALE_PREVIEW'));
  assert.throws(()=>r.previewUndo('winning'),code('UNDO_CONFLICT'));
  assert.deepEqual(r.serialize(),afterOtherChange);
});

test('recipe receipt and explicit reversal survive snapshot restore without retaining confirmation authority',()=>{
  const r=createRegistry();add(r,[row('k')],'seed');
  const initial=r.get('k'),preview=r.previewRecipe('k',{seed:(initial.recipe.seed+17)>>>0});
  const receipt=r.commitRecipe(preview,{approved:true,idempotencyKey:'recipe'});
  const snap=r.serialize(),restored=createRegistry({snapshot:JSON.stringify(snap)});
  assert.deepEqual(restored.serialize(),snap);
  assert.deepEqual(restored.getReceipt('recipe'),receipt);
  assert.throws(()=>restored.commitRecipe(preview,{approved:true,idempotencyKey:'recipe'}),code('UNKNOWN_PREVIEW'));
  const undo=restored.previewUndo('recipe');
  assert.deepEqual(undo.from,receipt.to);assert.deepEqual(undo.to,receipt.from);
  assert.throws(()=>restored.commitUndo(undo,{idempotencyKey:'undo'}),code('APPROVAL_REQUIRED'));
  assert.deepEqual(restored.serialize(),snap);
  restored.commitUndo(undo,{approved:true,idempotencyKey:'undo'});
  assert.deepEqual(restored.get('k'),{...initial,version:initial.version+2});
  assert.deepEqual(createRegistry({snapshot:restored.serialize()}).serialize(),restored.serialize());
  const bad=r.serialize();
  bad.receipts.find(v=>v.receipt.kind==='recipe').receipt.to.components.window=12;
  assert.throws(()=>createRegistry({snapshot:bad}),code('INVALID_SNAPSHOT'));
});


test('legacy missing art revision remains 1, new records persist 2, and explicit migration alone may change legacy art',()=>{
  // Simulate bytes authored before artRevision was part of the persisted schema.
  const historic=createRegistry({recipeFactory:(input,seed)=>({
    version:1,artRevision:1,seed,archetype:'arcade',style:'jade',components:{window:2,roof:1}
  })});
  add(historic,[row('legacy')],'old');
  const previous=historic.get('legacy'),oldSnapshot=historic.serialize();
  delete oldSnapshot.records[0].recipe.artRevision;
  const oldBytes=JSON.stringify(oldSnapshot);
  const restored=createRegistry({snapshot:oldSnapshot});
  assert.equal(JSON.stringify(oldSnapshot),oldBytes);assert.equal(restored.revision,historic.revision);
  assert.deepEqual(restored.get('legacy'),previous);
  assert.equal(restored.serialize().records[0].recipe.artRevision,1);
  add(restored,[row('new')],'new-v2');
  assert.equal(restored.get('new').recipe.artRevision,2);
  assert.deepEqual(restored.get('legacy'),previous);
  const before=restored.serialize(),draft=restored.previewRecipe('legacy',{artRevision:2});
  assert.equal(draft.from.artRevision,1);assert.equal(draft.to.artRevision,2);
  assert.throws(()=>restored.commitRecipe(draft,{idempotencyKey:'art-upgrade'}),code('APPROVAL_REQUIRED'));
  assert.throws(()=>restored.previewRecipe('legacy',{artRevision:3}),code('UNSUPPORTED_RECIPE'));
  assert.throws(()=>restored.previewRecipe('legacy',{artRevision:null}),code('UNSUPPORTED_RECIPE'));
  assert.deepEqual(restored.serialize(),before);
  restored.commitRecipe(draft,{approved:true,idempotencyKey:'art-upgrade'});
  assert.deepEqual(restored.get('legacy'),{...previous,version:previous.version+1,
    recipe:{...previous.recipe,artRevision:2}});
  const again=createRegistry({snapshot:restored.serialize()});
  assert.equal(again.get('legacy').recipe.artRevision,2);
  again.commitUndo(again.previewUndo('art-upgrade'),{approved:true,idempotencyKey:'restore-old-art'});
  assert.deepEqual(again.get('legacy'),{...previous,version:previous.version+2});
  assert.equal(again.get('new').recipe.artRevision,2);
});

test('legacy recipe audit snapshots without artRevision remain undoable as original art',()=>{
  const r=createRegistry({recipeFactory:(input,seed)=>({version:1,artRevision:1,seed,archetype:'terrace',style:'copper'})});
  add(r,[row('k')],'seed');
  const initial=r.get('k'),draft=r.previewRecipe('k',{style:'jade'});
  r.commitRecipe(draft,{approved:true,idempotencyKey:'historic-edit'});
  const legacy=r.serialize();delete legacy.records[0].recipe.artRevision;
  const audit=legacy.receipts.find(x=>x.receipt.kind==='recipe').receipt;
  delete audit.from.artRevision;delete audit.to.artRevision;
  const restored=createRegistry({snapshot:legacy});
  const receipt=restored.getReceipt('historic-edit');
  assert.equal(receipt.from.artRevision,1);assert.equal(receipt.to.artRevision,1);
  restored.commitUndo(restored.previewUndo('historic-edit'),{approved:true,idempotencyKey:'revert-historic'});
  assert.deepEqual(restored.get('k'),{...initial,version:initial.version+2});
});

