/**
 * A9 isolated growth simulator (issue #121). No I/O, ambient time, credentials,
 * network, or product database. Numbers are scenario parameters, not product policy.
 */
export const GROWTH_SCHEMA = 'cognisphere-v2r/a9-growth@1';
export const GROWTH_DEMO = Object.freeze({
  threshold: 60, levels: Object.freeze([60, 80, 100]),
  maturityForThriving: 2, maturityLimit: 6, sleepAfterMs: 60000, responseMs: 4500,
  durationMs: Object.freeze({ foundation: 15000, upgrade: 18000, practice: 14000 }),
  dp: Object.freeze({ verify: 4, review: 2, practice: 3 })
});
export const PHASE_NAMES = Object.freeze(['natural', 'collected', 'foundation', 'established', 'thriving']);
const PLANS = Object.freeze(['standard', 'specialized', 'landmark']);
const DAY_MS = 86400000;
const MAX_JOURNAL = 10000;
const ID = /^[A-Za-z0-9][A-Za-z0-9._:@/|+\-]{0,158}$/;
const UNSAFE_ID = new Set(['__proto__', 'constructor', 'prototype']);
const copy = value => JSON.parse(JSON.stringify(value));
const own = (o, k) => Object.hasOwn(o, k);
const validId = value => typeof value === 'string' && ID.test(value) && !UNSAFE_ID.has(value);
const validClock = value => Number.isSafeInteger(value) && value >= 0 && value <= Number.MAX_SAFE_INTEGER - DAY_MS;
const int = (value, from, to) => Number.isSafeInteger(value) && value >= from && value <= to;
const stringLabel = value => typeof value === 'string' && value.trim() === value && value.length > 0 &&
  value.length <= 240 && !/[\x00-\x1f<>]/.test(value);
const byId = (a,b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
const linkKey = (a,b) => [a,b].sort().join('\u0000');
const keyOf = (k, knowledgeId, evidenceId) => [k,knowledgeId,evidenceId].join('\u0000');
const error = (reason) => { throw new RangeError(reason); };
const fixtureSample = {
  id:'demo.a9.tidebay',
  knowledge:[
    {id:'K-ATTN',name:'注意力机制',galaxyId:'S-AI-00',weight:2},
    {id:'K-MATMUL',name:'矩阵乘法',galaxyId:'S-MATH-00',weight:1},
    {id:'K-TRANSFORMER',name:'Transformer',galaxyId:'S-AI-00',weight:1},
    {id:'K-GENERIC',name:'陌生领域通用样板',galaxyId:'S-GENERIC-A9',weight:1}
  ],
  sites:[
    {siteId:'P-ML-01|E17',knowledgeId:'K-ATTN',planetId:'P-ML-01',galaxyId:'S-AI-00',domainId:'D-ML',template:'ai',position:[225,-75]},
    {siteId:'P-ML-01|matrix',knowledgeId:'K-MATMUL',planetId:'P-ML-01',galaxyId:'S-AI-00',domainId:'D-ML',template:'ai',position:[165,-75]},
    {siteId:'P-ML-01|west',knowledgeId:'K-TRANSFORMER',planetId:'P-ML-01',galaxyId:'S-AI-00',domainId:'D-ML',template:'ai',position:[-145,-22]},
    {siteId:'P-GENERIC-A9|E17',knowledgeId:'K-GENERIC',planetId:'P-GENERIC-A9',galaxyId:'S-GENERIC-A9',domainId:'D-GENERIC',template:'generic',position:[254,-72]},
    {siteId:'P-GENERIC-A9|matrix',knowledgeId:'K-MATMUL',planetId:'P-GENERIC-A9',galaxyId:'S-GENERIC-A9',domainId:'D-GENERIC',template:'generic',position:[268,16]}
  ],
  links:[
    ['K-ATTN','K-TRANSFORMER'],['K-ATTN','K-MATMUL']
  ],
  targets:[
    {id:'target.attention',name:'注意力机制：深入理解并实践',conditions:[
      {metric:'mastery',knowledgeId:'K-ATTN',minimum:100},
      {metric:'practice',knowledgeId:'K-ATTN',domainId:'D-ML',minimum:1},
      {metric:'maturity',knowledgeId:'K-ATTN',minimum:2}
    ]}
  ]
};
function freezeObject(value) {
  if (value && typeof value === 'object' && !Object.isFrozen(value)) {
    for (const v of Object.values(value)) freezeObject(v);
    Object.freeze(value);
  }
  return value;
}
export const DEFAULT_GROWTH_FIXTURE = freezeObject(fixtureSample);

function normalizeFixture(fixture) {
  if (!fixture || !validId(fixture.id) || !Array.isArray(fixture.knowledge) || !Array.isArray(fixture.sites) ||
      !int(fixture.knowledge.length,1,200) || !int(fixture.sites.length,1,400)) error('invalidFixture');
  const ids=new Set(), siteIds=new Set(), sitePairs=new Set(), linkIds=new Set(), targetIds=new Set();
  const knowledge=fixture.knowledge.map(k=>{
    if (!k || !validId(k.id) || ids.has(k.id) || !validId(k.galaxyId) || !stringLabel(k.name) || !int(k.weight??1,1,20)) error('invalidKnowledgeFixture');
    ids.add(k.id); return {id:k.id,name:k.name,galaxyId:k.galaxyId,weight:k.weight??1};
  });
  const sites=fixture.sites.map(p=>{
    if (!p || !validId(p.siteId) || siteIds.has(p.siteId) || !ids.has(p.knowledgeId) ||
        !validId(p.planetId) || !validId(p.galaxyId) || !validId(p.domainId) ||
        !['ai','generic'].includes(p.template) || !Array.isArray(p.position) || p.position.length!==2 ||
        !p.position.every(v=>Number.isFinite(v)&&Math.abs(v)<=2e6)) error('invalidSiteFixture');
    const pair=keyOf(p.planetId,p.knowledgeId,p.domainId);
    if (sitePairs.has(pair)) error('duplicateSiteProjection');
    siteIds.add(p.siteId); sitePairs.add(pair);
    return {siteId:p.siteId,knowledgeId:p.knowledgeId,planetId:p.planetId,galaxyId:p.galaxyId,domainId:p.domainId,template:p.template,position:[...p.position]};
  });
  if (knowledge.some(k=>!sites.some(p=>p.knowledgeId===k.id))) error('missingSiteProjection');
  if (!Array.isArray(fixture.links??[]) || (fixture.links??[]).length>1000 || !Array.isArray(fixture.targets??[]) || (fixture.targets??[]).length>100) error('invalidFixtureLists');
  const links=(fixture.links??[]).map(l=>{
    if (!Array.isArray(l)||l.length!==2||!l.every(k=>ids.has(k))||l[0]===l[1]||linkIds.has(linkKey(...l))) error('invalidConfirmedLink');
    linkIds.add(linkKey(...l)); return [...l];
  });
  const targets=(fixture.targets??[]).map(t=>{
    if (!t || !validId(t.id) || targetIds.has(t.id) || !stringLabel(t.name) || !Array.isArray(t.conditions) || !int(t.conditions.length,1,20)) error('invalidTarget');
    targetIds.add(t.id);
    const conditions=t.conditions.map(c=>{
      if (!c || !ids.has(c.knowledgeId) || !['mastery','practice','maturity'].includes(c.metric) ||
          !int(c.minimum,1,c.metric==='mastery'?100:(c.metric==='maturity'?GROWTH_DEMO.maturityLimit:200))) error('invalidTargetCondition');
      if (c.metric==='practice' && !sites.some(p=>p.knowledgeId===c.knowledgeId && p.domainId===c.domainId)) error('missingTargetPracticeDomain');
      return {metric:c.metric,knowledgeId:c.knowledgeId,minimum:c.minimum,...(c.metric==='practice'?{domainId:c.domainId}:{})};
    });
    return {id:t.id,name:t.name,conditions};
  });
  return {id:fixture.id,knowledge,sites,links,targets};
}
export function createGrowthState(atMs=0, fixture=DEFAULT_GROWTH_FIXTURE) {
  if (!validClock(atMs)) error('invalidWallClock');
  fixture=normalizeFixture(fixture);
  return {
    schema:GROWTH_SCHEMA, simulation:true, initialWallMs:atMs, wallMs:atMs, fixture,
    knowledge:Object.fromEntries(fixture.knowledge.map(k=>[k.id,{
      id:k.id,name:k.name,galaxyId:k.galaxyId,weight:k.weight,collectedAtMs:null,mastery:null,
      effectiveLevel:0,hadVerified:false,lastVerifiedAtMs:null,maturity:0,respondUntilMs:0,
      recommendation:null,manualTier:null,assessmentKeys:[],practiceClaims:{},maintenance:false
    }])),
    sites:Object.fromEntries(fixture.sites.map(p=>[p.siteId,{...p,builtLevel:0,historicPhase:0,facilities:[]} ])),
    projects:{}, practiceProjects:{}, proofs:{}, contributions:{}, operations:{}, journal:[], history:[]
  };
}
function stateOk(state) {
  if (!state || state.schema!==GROWTH_SCHEMA || state.simulation!==true ||
      !validClock(state.wallMs) || !Array.isArray(state.journal)) error('notGrowthSandbox');
}
function checkedKnowledge(state,id, collected=false) {
  if (!validId(id)||!own(state.knowledge,id)) error('unknownKnowledge');
  const k=state.knowledge[id];
  if (collected && k.collectedAtMs===null) error('notCollected');
  return k;
}
function getSites(state,kid) { return Object.values(state.sites).filter(p=>p.knowledgeId===kid); }
function sourceRef(c) { if (!stringLabel(c.sourceRef)) error('missingSourceRef'); return c.sourceRef; }
function evidenceBase(c, independent=true) {
  if (!validId(c.evidenceId)) error('invalidEvidenceId');
  if (independent && c.independent!==true) error('independentEvidenceRequired');
  return sourceRef(c);
}
function normalizeScore(value) { if (!int(value,0,100)) error('badMastery'); return value; }
function levelOf(score) { return score===null?0:GROWTH_DEMO.levels.filter(x=>score>=x).length; }
function mathNote(n) { return Math.max(0,Math.min(1,n)); }
export function recommendComponentTier({importance,relationshipCount,goalAlignment}) {
  if (!int(importance,0,100)||!int(relationshipCount,0,10000)||!int(goalAlignment,0,100)) error('badRecommendationFactors');
  const score=(importance*45+Math.min(relationshipCount,8)*100/8*15+goalAlignment*40)/100;
  return {tier:score>=82?'landmark':score>=53?'specialized':'standard',
    factors:{importance,relationshipCount,goalAlignment},simulationScore:score,
    reason:'合成规则：体系重要性、已确认关联、目标贴合度；仅规划外观，不授予核验或开工许可。'};
}
function emitOutcome(outcomes,type,command,fields={}) {
  outcomes.push({action:type,knowledgeId:command.knowledgeId??null,evidenceId:command.evidenceId??null,
    sourceRef:command.sourceRef??null,...fields});
}
function projectRows(state,siteId=null) {
  return Object.values(state.projects).filter(p=>siteId===null||p.siteId===siteId).sort(byId);
}
function setPracticeClaim(k,p) {
  const prior=k.practiceClaims[p.domainId]??[];
  k.practiceClaims[p.domainId]=prior.filter(c=>c.projectId!==p.projectId).concat(copy(p));
}
function practiceCount(k,domainId) {
  const all=domainId?(k.practiceClaims[domainId]??[]):Object.values(k.practiceClaims).flat();
  return new Set(all.filter(c=>c.outcome==='pass').map(c=>c.projectId)).size;
}
function planFor(k) { return k.manualTier??k.recommendation?.tier??'standard'; }


function traceFor(proof) { return {evidenceId:proof.evidenceId,sourceRef:proof.sourceRef,action:proof.type}; }
function authorizedFor(state, site, kind) {
  return projectRows(state,site.siteId).filter(p=>p.kind===kind && p.status==='authorized');
}
function schedule(state,k,site,kind,startAtMs,targetLevel,proof,effects,practiceProjectId=null) {
  const sequence=projectRows(state,site.siteId).filter(x=>x.kind===kind).length+1;
  const id=site.siteId+'|'+kind+'|'+sequence;
  if (own(state.projects,id)) error('projectIdCollision');
  const project={id,siteId:site.siteId,knowledgeId:k.id,kind,status:'authorized',targetLevel,
    authorizedAtMs:state.wallMs,startsAtMs:startAtMs,finishAtMs:startAtMs+GROWTH_DEMO.durationMs[kind],
    completedAtMs:null,observedAtMs:null,...traceFor(proof),practiceProjectId,
    classification:kind==='practice'?'functional':'knowledge'};
  state.projects[id]=project;
  effects.push({type:'construction-authorized',simulation:true,...copy(project)});
  return project;
}
function recomputeMastery(state,k) {
  const p=supportCurrent(state,k);
  k.mastery=p?.score??null;
  k.effectiveLevel=levelOf(k.mastery);
  k.maintenance=getSites(state,k.id).some(site=>site.builtLevel>k.effectiveLevel);
  return p;
}
function supportCurrent(state,k) {
  return k.assessmentKeys.map(key=>state.proofs[key]).filter(row=>row.valid&&row.outcome==='pass').reduce((best,p)=>(!best||p.score>=best.score)?p:best, null);
}
function syncProjects(state,k,effects) {
  const master=supportCurrent(state,k);
  for (const site of getSites(state,k.id)) {
    // A correction can stop unfinished work. Already completed objects are never destroyed.
    for (const p of projectRows(state,site.siteId)) {
      if(p.status!=='authorized') continue;
      if ((p.kind!=='practice' && p.targetLevel>k.effectiveLevel) ||
          (p.kind==='practice' && !site.builtLevel && !k.effectiveLevel)) {
        p.status='cancelled';
        p.cancelledAtMs=state.wallMs;
        effects.push({type:'construction-cancelled',id:p.id,siteId:site.siteId,knowledgeId:k.id,simulation:true});
      }
    }
    if (!k.effectiveLevel||!master) continue;
    let foundation=authorizedFor(state,site,'foundation')[0];
    if (site.builtLevel===0 && !foundation) foundation=schedule(state,k,site,'foundation',state.wallMs,1,master,effects);
    const start=Math.max(state.wallMs,foundation?.finishAtMs??state.wallMs);
    const upgrades=authorizedFor(state,site,'upgrade');
    const highTarget=Math.max(site.builtLevel,1,...upgrades.map(p=>p.targetLevel));
    if (highTarget<k.effectiveLevel) {
      const afterUpgrades=Math.max(start,...upgrades.map(p=>p.finishAtMs));
      schedule(state,k,site,'upgrade',afterUpgrades,k.effectiveLevel,master,effects);
    }
    if (!site.facilities.length && !authorizedFor(state,site,'practice').length) {
      const claim=(k.practiceClaims[site.domainId]??[]).find(p=>p.outcome==='pass');
      if (claim) schedule(state,k,site,'practice',start,0,claim,effects,claim.projectId);
    }
  }
}
function currentPhase(state,site) {
  const k=state.knowledge[site.knowledgeId];
  if (k.collectedAtMs===null) return 0;
  if (site.builtLevel>0) {
    return site.builtLevel>=3 && k.mastery===100 && k.maturity>=GROWTH_DEMO.maturityForThriving && site.facilities.length>0 ? 4 : 3;
  }
  return authorizedFor(state,site,'foundation').length ? 2 : 1;
}
function updateHistoric(state) {
  for (const site of Object.values(state.sites)) if (site.builtLevel>0) site.historicPhase=Math.max(site.historicPhase,currentPhase(state,site));
}
function advanceWall(state, atMs, effects, mode='online') {
  state.wallMs=atMs;
  const due=projectRows(state).filter(p=>p.status==='authorized'&&p.finishAtMs<=atMs)
    .sort((a,b)=>a.finishAtMs-b.finishAtMs||byId(a,b));
  for(const p of due) {
    const site=state.sites[p.siteId];
    // Only existing authorizations advance. Pending audits never have a finish time.
    p.status='completed'; p.completedAtMs=p.finishAtMs; p.observedAtMs=atMs; p.completionMode=mode;
    if (p.kind==='practice') {
      const id=site.siteId+'|practice-lab';
      if (!site.facilities.some(f=>f.id===id)) site.facilities.push({
        id,classification:'functional',siteId:site.siteId,projectId:p.practiceProjectId,
        evidenceId:p.evidenceId,sourceRef:p.sourceRef,completedAtMs:p.completedAtMs
      });
    } else {
      site.builtLevel=Math.max(site.builtLevel,p.targetLevel);
    }
    effects.push({type:'construction-completed',simulation:true,...copy(p)});
  }
  for(const k of Object.values(state.knowledge)) if (k.hadVerified) {
    k.maintenance=getSites(state,k.id).some(site=>site.builtLevel>k.effectiveLevel);
  }
  updateHistoric(state);
}
function refreshNeighborResponse(state,k,atMs) {
  for (const link of state.fixture.links) {
    const i=link.indexOf(k.id);
    if (i!==-1) {
      const neighbor=state.knowledge[link[1-i]];
      if (neighbor.collectedAtMs!==null) neighbor.respondUntilMs=Math.max(neighbor.respondUntilMs,atMs+GROWTH_DEMO.responseMs);
    }
  }
}
function proofUnique(state,type,knowledgeId,evidenceId) {
  return !own(state.proofs,keyOf(type,knowledgeId,evidenceId));
}
function alreadySupported(state,knowledgeId,evidenceId) { return ['verify','review','practice'].some(type=>state.proofs[keyOf(type,knowledgeId,evidenceId)]?.outcome==='pass'); }
function addProof(state,k,type,c,fields={}) {
  const key=keyOf(type,k.id,c.evidenceId);
  const proof={key,type,knowledgeId:k.id,evidenceId:c.evidenceId,sourceRef:c.sourceRef,
    independent:c.independent===true,atMs:state.wallMs,valid:true,...fields};
  state.proofs[key]=proof;
  return proof;
}
function award(state,k,proof,kind,effects,galaxyId=k.galaxyId) {
  const contributionId='growth-award:'+proof.evidenceId;
  if (own(state.contributions,contributionId)) {
    const award=state.contributions[contributionId];
    if (!award.proofKeys.includes(proof.key)) award.proofKeys.push(proof.key);
    return;
  }
  const dp=GROWTH_DEMO.dp[kind];
  const dimension=kind==='verify'?'understanding':kind;
  const entry={type:'contribution',contributionId,receiptId:contributionId,evidenceId:proof.evidenceId,
    knowledgeId:k.id,galaxyId,dp,newDp:dp,dimension,atMs:state.wallMs,sourceRef:proof.sourceRef,simulation:true,
    proofKeys:[proof.key],originalScore:kind==='verify'?proof.score:null,corrections:[]};
  state.contributions[contributionId]=entry;
  const {proofKeys, originalScore, corrections, newDp, ...receipt}=entry;
  effects.push(receipt);
}
function correctionAward(state,proof,c,effects) {
  const entry=state.contributions['growth-award:'+proof.evidenceId];
  if (!entry||!entry.proofKeys.includes(proof.key)) return;
  const originalScore=entry.originalScore;
  const proposed=Math.max(...entry.proofKeys.map(key=>{
    const p=state.proofs[key];
    if (!p?.valid||p.outcome!=='pass') return 0;
    if (!p.revisions?.length || p.type!=='verify' || !(originalScore>0)) return entry.dp;
    return Math.floor(entry.dp*Math.min(1,p.score/originalScore));
  }),0);
  if (proposed>=entry.newDp) return;
  entry.newDp=proposed;
  const event={type:'contribution-correction',contributionId:entry.contributionId,receiptId:entry.receiptId,
    verifiedCorrectionId:c.evidenceId,independent:true,newDp:proposed,atMs:state.wallMs,
    sourceRef:c.sourceRef,simulation:true};
  entry.corrections.push(copy(event)); effects.push(event);
}
function resolveMastery(state,k,c,effects,outcomes,outcome='pass') {
  const score=normalizeScore(c.score);
  const good=outcome==='pass' && score>=GROWTH_DEMO.threshold;
  if (!proofUnique(state,'verify',k.id,c.evidenceId)||alreadySupported(state,k.id,c.evidenceId)) return 'duplicateEvidence';
  const proof=addProof(state,k,'verify',c,{outcome:good?'pass':'fail',score,originalScore:score,revisions:[]});
  if (good) {
    k.assessmentKeys.push(proof.key);
    k.hadVerified=true; k.lastVerifiedAtMs=state.wallMs;
    recomputeMastery(state,k); syncProjects(state,k,effects); award(state,k,proof,'verify',effects);
  }
  emitOutcome(outcomes,'verify',c,{outcome:proof.outcome,score,independent:true});
  return proof.outcome;
}
function assignAudit(state,k,c,proof,effects,passed) {
  const audit=state.projects[c.projectId];
  audit.status=passed?'cancelled':'rejected';
  audit.auditResolution=passed?'verified':'failed';
  audit.resolvedAtMs=state.wallMs;
  audit.auditEvidenceId=proof;
  if (passed) audit.authorizedProjectIds=effects.filter(x=>x.type==='construction-authorized'&&x.knowledgeId===k.id).map(p=>p.id);
}


const LEARNING_TYPES = new Set(['verify','review','practice']);
function applyLearning(state,c,effects,outcomes) {
  const outcome=c.outcome??'pass';
  const k=checkedKnowledge(state,c.knowledgeId,outcome!=='uncovered');
  if (!['pass','fail','pending','uncovered'].includes(outcome)) error('badOutcome');
  if (outcome==='uncovered') {
    emitOutcome(outcomes,c.type,c,{outcome,reason:'item-not-covered'});
    return 'recorded';
  }
  if (outcome==='pending'&&c.type!=='practice') {
    evidenceBase(c,false);
    const key=keyOf(c.type+'-pending',k.id,c.evidenceId);
    if(own(state.proofs,key)) return 'duplicateEvidence';
    addProof(state,k,c.type+'-pending',c,{outcome:'pending'});
    emitOutcome(outcomes,c.type,c,{outcome,reason:'not-verified'});
    return 'recorded';
  }
  if (c.type==='verify') {
    evidenceBase(c);
    return resolveMastery(state,k,c,effects,outcomes,outcome);
  }
  if (c.type==='review') {
    evidenceBase(c);
    if (!k.hadVerified || !k.effectiveLevel) error('firstMasteryRequired');
    if (!proofUnique(state,'review',k.id,c.evidenceId)||alreadySupported(state,k.id,c.evidenceId)) return 'duplicateEvidence';
    const proof=addProof(state,k,'review',c,{outcome});
    if (outcome==='pass') {
      k.lastVerifiedAtMs=state.wallMs;
      k.maturity=Math.min(GROWTH_DEMO.maturityLimit,k.maturity+1);
      refreshNeighborResponse(state,k,state.wallMs);
      award(state,k,proof,'review',effects);
    }
    emitOutcome(outcomes,'review',c,{outcome,independent:true,reviewMaturity:k.maturity});
    return outcome;
  }
  if (c.type==='practice') {
    evidenceBase(c,outcome!=='pending');
    if (!validId(c.projectId)||!validId(c.domainId)) error('badPracticeIds');
    const site=getSites(state,k.id).find(p=>p.domainId===c.domainId);
    if (!site) error('practiceScopeNotOnThisDomain');
    const realType=outcome==='pending'?'practice-pending':'practice';
    if(!proofUnique(state,realType,k.id,c.evidenceId)||(outcome==='pass'&&alreadySupported(state,k.id,c.evidenceId))) return 'duplicateEvidence';
    const oldProject=state.practiceProjects[c.projectId];
    const version=c.version??Math.max(1,oldProject?.version??1);
    if (!int(version,1,10000)||(oldProject&&version<oldProject.version)) error('stalePracticeProjectVersion');
    const proof=addProof(state,k,realType,c,{outcome,domainId:c.domainId,projectId:c.projectId,version});
    const item={projectId:c.projectId,version,outcome,domainId:c.domainId,knowledgeId:k.id,
      ...traceFor(proof),claimedAtMs:state.wallMs,independent:c.independent===true};
    const project=oldProject??{id:c.projectId,name:stringLabel(c.projectName)?c.projectName:c.projectId,version,claims:[]};
    project.version=Math.max(project.version,version); project.claims.push(item); state.practiceProjects[c.projectId]=project;
    const current=(k.practiceClaims[c.domainId]??[]).find(x=>x.projectId===c.projectId);
    // A pending new version or failed extension does not erase previous verified applications.
    if (outcome==='pass'||!current||current.outcome!=='pass') setPracticeClaim(k,item);
    if (outcome==='pass') {
      syncProjects(state,k,effects); award(state,k,proof,'practice',effects,site.galaxyId);
    }
    emitOutcome(outcomes,'practice',c,{outcome,projectId:c.projectId,domainId:c.domainId,version,independent:c.independent===true});
    return outcome;
  }
  error('unknownLearningCommand');
}
function applyOne(state,c,effects,outcomes) {
  if (LEARNING_TYPES.has(c.type)) return applyLearning(state,c,effects,outcomes);
  if (c.type==='tick') {
    if (c.mode!==undefined&&!['online','reopen'].includes(c.mode)) error('badWallClockMode');
    return 'recorded';
  }
  const k=checkedKnowledge(state,c.knowledgeId,['selfAssess','spotCheck','correct'].includes(c.type));
  switch(c.type) {
    case 'collect':
      if (k.collectedAtMs!==null) return 'alreadyCollected';
      k.collectedAtMs=state.wallMs;
      emitOutcome(outcomes,c.type,c,{outcome:'recorded',status:'collected-not-verified'});
      return 'recorded';
    case 'recommend': {
      k.recommendation={...recommendComponentTier(c),atMs:state.wallMs,origin:'simulation-ai-advice'};
      emitOutcome(outcomes,c.type,c,{outcome:'recorded',tier:k.recommendation.tier});
      return 'recorded';
    }
    case 'planTier':
      if (!PLANS.includes(c.tier)) error('badConstructionTier');
      k.manualTier=c.tier;
      emitOutcome(outcomes,c.type,c,{outcome:'recorded',tier:c.tier});
      return 'recorded';
    case 'selfAssess': {
      if (!k.hadVerified||!k.effectiveLevel) error('firstMasteryRequired');
      if (c.trusted!==true) error('trialTrustNotEstablished');
      if (!validId(c.projectId)||own(state.projects,c.projectId)) error('badOrRepeatedAuditProjectId');
      const score=normalizeScore(c.score);
      if (score<=k.mastery||levelOf(score)<=k.effectiveLevel) error('selfAssessmentAddsNoConstructionTier');
      if (projectRows(state).some(p=>p.knowledgeId===k.id&&p.status==='pendingAudit')) error('activeAuditAlreadyExists');
      const site=c.siteId===undefined?getSites(state,k.id)[0]:state.sites[c.siteId];
      if(!site||site.knowledgeId!==k.id) error('wrongPlotForAudit');
      const source=stringLabel(c.sourceRef)?c.sourceRef:'simulated-self-assessment';
      state.projects[c.projectId]={id:c.projectId,siteId:site.siteId,knowledgeId:k.id,kind:'upgrade',
        status:'pendingAudit',targetLevel:levelOf(score),proposedScore:score,
        authorizedAtMs:null,startsAtMs:null,finishAtMs:null,completedAtMs:null,observedAtMs:null,
        evidenceId:null,sourceRef:source,createdAtMs:state.wallMs,classification:'knowledge'};
      emitOutcome(outcomes,c.type,c,{outcome:'pending',projectId:c.projectId,proposedScore:score,sourceRef:source});
      return 'recorded';
    }
    case 'spotCheck': {
      evidenceBase(c);
      const audit=own(state.projects,c.projectId)?state.projects[c.projectId]:null;
      if (!audit||audit.knowledgeId!==k.id||audit.status!=='pendingAudit') error('wrongOrAlreadyResolvedAudit');
      const checkOutcome=c.outcome??'pass';
      if (!['pass','fail'].includes(checkOutcome)) error('badAuditOutcome');
      const score=normalizeScore(c.score);
      const verdict=resolveMastery(state,k,c,effects,outcomes,checkOutcome);
      if (verdict==='duplicateEvidence') return verdict;
      assignAudit(state,k,c,c.evidenceId,effects,verdict==='pass');
      emitOutcome(outcomes,c.type,c,{outcome:verdict,projectId:c.projectId,score,independent:true});
      return verdict;
    }
    case 'correct': {
      evidenceBase(c);
      if (!validId(c.targetEvidenceId)||c.targetEvidenceId===c.evidenceId) error('badCorrectionTarget');
      const target=state.proofs[keyOf('verify',k.id,c.targetEvidenceId)];
      if (!target||target.outcome!=='pass') error('noPreviousIndependentAssessment');
      if (!proofUnique(state,'correct',k.id,c.evidenceId)) return 'duplicateEvidence';
      const corrected=c.correctedScore===null?null:normalizeScore(c.correctedScore);
      if (corrected!==null&&corrected>target.score) error('upwardScoreNeedsNewIndependentEvidence');
      if (!target.valid || (corrected!==null&&target.score===corrected)) error('noNewCorrection');
      const record=addProof(state,k,'correct',c,{outcome:'confirmed',targetEvidenceId:c.targetEvidenceId,correctedScore:corrected});
      target.revisions.push({evidenceId:c.evidenceId,sourceRef:c.sourceRef,priorScore:target.score,correctedScore:corrected,atMs:state.wallMs});
      if (corrected===null) target.valid=false; else target.score=corrected;
      recomputeMastery(state,k); syncProjects(state,k,effects); correctionAward(state,target,record,effects);
      emitOutcome(outcomes,c.type,c,{outcome:'confirmed',targetEvidenceId:c.targetEvidenceId,mastery:k.mastery,independent:true});
      return 'recorded';
    }
    default: error('unknownGrowthCommand');
  }
}
function canonicalJSON(value) {
  return JSON.stringify(value, (_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
}
function readCommand(input) {
  if (!input||Array.isArray(input)||typeof input!=='object'||!validId(input.id)||
      !validClock(input.atMs)||typeof input.type!=='string') error('invalidGrowthCommand');
  if (!['collect','recommend','planTier','verify','review','practice','selfAssess','spotCheck','correct','tick','verifyBatch'].includes(input.type)) error('unknownGrowthCommand');
  if (['environmentMs','environmentAtMs','planetTime','timeScale','weather','environmentClock'].some(k=>own(input,k))) error('environmentClockIsNotConstructionClock');
  const bytes=JSON.stringify(input);
  if (!bytes||bytes.length>64000) error('commandTooLarge');
  return JSON.parse(bytes);
}
function result(state, accepted, reason, effects=[], outcomes=[]) { return {state,accepted,reason,effects,outcomes}; }
export function reduceGrowth(state,input) {
  stateOk(state);
  try {
    const c=readCommand(input);
    const sig=canonicalJSON(c);
    if (own(state.operations,c.id)) return state.operations[c.id]===sig ?
      result(state,true,'duplicateOperation') : result(state,false,'conflictingOperationId');
    if (c.atMs<state.wallMs) return result(state,false,'wallClockReversed');
    if (state.journal.length>=MAX_JOURNAL) return result(state,false,'sandboxJournalFull');
    // A round trip after offline only advances clocks through tick/reopen or another committed real-time action.
    let next=copy(state);
    let effects=[]; const outcomes=[];
    advanceWall(next,c.atMs,effects,c.type==='tick' && c.mode==='reopen'?'reopen':'online');
    if (c.type==='verifyBatch') {
      if (!Array.isArray(c.items)||!int(c.items.length,1,60)) error('badBatchSize');
      for (const item of c.items) {
        if (!item || !LEARNING_TYPES.has(item.type)) error('badBatchItemType');
        if (['environmentMs','environmentAtMs','planetTime','timeScale','weather','environmentClock'].some(k=>own(item,k))) error('environmentClockIsNotConstructionClock');
      }
      for (const item of c.items) {
        const line={...item,sourceRef:item.sourceRef??c.sourceRef,atMs:c.atMs};
        const candidate=copy(next), extra=[];
        try {
          const verdict=applyLearning(candidate,line,extra,outcomes);
          if (verdict==='duplicateEvidence') emitOutcome(outcomes,line.type,line,{outcome:'duplicate',reason:verdict});
          else { next=candidate; effects.push(...extra); }
        } catch (err) {
          if (!(err instanceof RangeError)) throw err;
          emitOutcome(outcomes,line.type,line,{outcome:'pending',reason:err.message});
        }
      }
    } else {
      const verdict=applyOne(next,c,effects,outcomes);
      if (verdict==='duplicateEvidence'||verdict==='alreadyCollected') return result(state,true,verdict);
    }
    updateHistoric(next);
    next.operations[c.id]=sig; next.journal.push(c);
    next.history.push({id:c.id,type:c.type,atMs:c.atMs,sourceRef:c.sourceRef??null,outcomes,
      refs:effects.map(e=>e.contributionId??e.id).filter(Boolean),simulation:true});
    return result(next,true,'recorded',effects,outcomes);
  } catch (err) {
    if (!(err instanceof RangeError)) throw err;
    return result(state,false,err.message);
  }
}


function viewClock(state,atMs) {
  if (!validClock(atMs)) error('invalidObservationClock');
  return Math.max(state.wallMs,atMs);
}
function projectWork(p,atMs) {
  let stageProgress=0;
  if (p.status==='completed') stageProgress=1;
  else if (p.status==='pendingAudit') stageProgress=0.35; // fixed visual scaffold, never elapsed work
  else if (p.status==='authorized') stageProgress=Math.min(0.999999,mathNote((atMs-p.startsAtMs)/(p.finishAtMs-p.startsAtMs)));
  return {...copy(p),stageProgress,remainingMs:p.status==='authorized'?Math.max(0,p.finishAtMs-atMs):null};
}
function practiceView(k) {
  return {count:practiceCount(k),byDomain:Object.fromEntries(Object.keys(k.practiceClaims).map(domainId=>[domainId,{
    count:practiceCount(k,domainId),claims:copy(k.practiceClaims[domainId])
  }]))};
}
function sleepState(k,atMs) {
  const dormant=k.lastVerifiedAtMs!==null&&atMs-k.lastVerifiedAtMs>=GROWTH_DEMO.sleepAfterMs;
  return {dormant,neighborResponse:dormant&&k.respondUntilMs>atMs};
}
function knowledgeView(state,k,atMs) {
  const sites=getSites(state,k.id);
  return {id:k.id,knowledgeId:k.id,name:k.name,galaxyId:k.galaxyId,weight:k.weight,
    collectedAtMs:k.collectedAtMs,registered:k.collectedAtMs!==null,mastery:k.mastery,
    effectiveLevel:k.effectiveLevel,builtLevel:Math.max(0,...sites.map(site=>site.builtLevel)),
    lastVerifiedAtMs:k.lastVerifiedAtMs,maturity:k.maturity,maintenance:k.maintenance,
    ...sleepState(k,atMs),practice:practiceView(k),planTier:planFor(k),
    manualTier:k.manualTier,recommendation:copy(k.recommendation)};
}
function plotView(state,site,work,atMs) {
  const k=state.knowledge[site.knowledgeId];
  const phaseCurrent=currentPhase(state,site), phase=Math.max(phaseCurrent,site.historicPhase);
  const jobs=work.filter(p=>p.siteId===site.siteId);
  const active=jobs.filter(p=>p.status==='authorized').sort((a,b)=>a.startsAtMs-b.startsAtMs||byId(a,b));
  // All projections share basic growth and may display the same pending self-assessment,
  // but a domain-specific practice project must not leak into other projections.
  const audit=work.find(p=>p.knowledgeId===k.id&&p.status==='pendingAudit');
  const primary=active[0]??audit;
  const constructionStatus=primary?.status??(k.collectedAtMs===null?'natural':
    (site.builtLevel===0?'waiting':(site.builtLevel>k.effectiveLevel?'maintenance':'complete')));
  return {siteId:site.siteId,knowledgeId:k.id,planetId:site.planetId,galaxyId:site.galaxyId,
    domainId:site.domainId,template:site.template,position:[...site.position],
    phase,phaseName:PHASE_NAMES[phase],phaseCurrent,historicPhase:site.historicPhase,
    collectedAtMs:k.collectedAtMs,lastVerifiedAtMs:k.lastVerifiedAtMs,mastery:k.mastery,
    effectiveLevel:k.effectiveLevel,builtLevel:site.builtLevel,maturity:k.maturity,
    practice:{...practiceView(k),count:practiceCount(k,site.domainId),facilities:copy(site.facilities)},
    ...sleepState(k,atMs),maintenance:site.builtLevel>k.effectiveLevel,
    constructionStatus,constructionProgress:primary?.stageProgress??(site.builtLevel>0?1:0),
    activeProjectId:active[0]?.id??null,pendingAuditProjectId:audit?.id??null,projects:jobs,
    planTier:planFor(k),recommendation:copy(k.recommendation)};
}
function coverageFor(state) {
  const registered=Object.values(state.knowledge).filter(k=>k.collectedAtMs!==null);
  const verified=registered.filter(k=>k.mastery!==null);
  const weight=verified.reduce((s,k)=>s+k.weight,0);
  const total=registered.length, verifiedCount=verified.length;
  return {total,verified:verifiedCount,pending:total-verifiedCount,
    candidates:Object.keys(state.knowledge).length-total,numeratorWeight:weight,
    weightedMastery:weight?verified.reduce((s,k)=>s+k.mastery*k.weight,0)/weight:null};
}
export function evaluateGrowthTarget(state,target) {
  stateOk(state);
  const chosen=typeof target==='string'?state.fixture.targets.find(t=>t.id===target):target;
  if (!chosen||!Array.isArray(chosen.conditions)||!int(chosen.conditions.length,1,20)) error('unknownGrowthTarget');
  const conditions=chosen.conditions.map(c=>{
    if(!c||!['mastery','maturity','practice'].includes(c.metric)||!int(c.minimum,1,200)) error('badTargetCondition');
    const k=checkedKnowledge(state,c.knowledgeId);
    if (c.metric==='practice'&&!getSites(state,k.id).some(p=>p.domainId===c.domainId)) error('missingTargetPracticeDomain');
    const value=c.metric==='mastery'?k.mastery:c.metric==='maturity'?k.maturity:practiceCount(k,c.domainId);
    return {...copy(c),value,met:value!==null&&value>=c.minimum};
  });
  return {id:chosen.id??null,name:chosen.name??null,conditions,met:conditions.every(c=>c.met)};
}
export function traceGrowthEvidence(state,evidenceId,knowledgeId=null) {
  stateOk(state);
  if(!validId(evidenceId)||(knowledgeId!==null&&!validId(knowledgeId))) error('badEvidenceTrace');
  return copy({
    proofs:Object.values(state.proofs).filter(p=>p.evidenceId===evidenceId&&(knowledgeId===null||p.knowledgeId===knowledgeId)),
    projects:projectRows(state).filter(p=>(p.evidenceId===evidenceId||p.auditEvidenceId===evidenceId)&&(knowledgeId===null||p.knowledgeId===knowledgeId)),
    contributions:Object.values(state.contributions).filter(c=>(c.evidenceId===evidenceId||c.corrections.some(x=>x.verifiedCorrectionId===evidenceId))&&(knowledgeId===null||c.proofKeys.some(key=>state.proofs[key]?.knowledgeId===knowledgeId))),
    history:state.history.filter(h=>h.outcomes.some(o=>o.evidenceId===evidenceId&&(knowledgeId===null||o.knowledgeId===knowledgeId)))
  });
}
export function projectGrowth(state,atMs=state.wallMs) {
  stateOk(state);
  atMs=viewClock(state,atMs);
  const projects=projectRows(state).map(p=>projectWork(p,atMs));
  return {schema:GROWTH_SCHEMA,simulation:true,fixtureId:state.fixture.id,wallMs:state.wallMs,observedAtMs:atMs,
    knowledge:Object.values(state.knowledge).map(k=>knowledgeView(state,k,atMs)),
    plots:Object.values(state.sites).map(p=>plotView(state,p,projects,atMs)),
    projects,practiceProjects:copy(Object.values(state.practiceProjects)),
    contributions:copy(Object.values(state.contributions)),history:copy(state.history),
    coverage:coverageFor(state),targets:state.fixture.targets.map(t=>evaluateGrowthTarget(state,t)),
    completedProjectCount:projects.filter(p=>p.status==='completed').length};
}
export function serializeGrowth(state) {
  stateOk(state);
  return JSON.stringify({schema:GROWTH_SCHEMA,simulation:true,initialWallMs:state.initialWallMs,fixture:state.fixture,journal:state.journal});
}
export function restoreGrowth(raw) {
  const packet=typeof raw==='string' ? JSON.parse(raw) : raw;
  if (!packet||packet.schema!==GROWTH_SCHEMA||packet.simulation!==true||!Array.isArray(packet.journal)||packet.journal.length>MAX_JOURNAL) error('notGrowthArchive');
  let state=createGrowthState(packet.initialWallMs,packet.fixture);
  for (const entry of packet.journal) {
    const r=reduceGrowth(state,entry);
    if (!r.accepted||r.reason!=='recorded') error('invalidGrowthArchive:'+r.reason);
    state=r.state;
  }
  return state;
}
export function replayGrowth(initialState,commands) {
  let resultState=initialState; const effects=[];
  for (const command of commands) {
    const r=reduceGrowth(resultState,command);
    if (!r.accepted) error('growthReplayRejected:'+r.reason);
    resultState=r.state; effects.push(...r.effects);
  }
  return {state:resultState,effects};
}
export function getGrowthScenarios(atMs=0) {
  if (!validClock(atMs)) error('invalidDemoClock');
  const phases=(template,knowledgeId,domainId)=>{
    const key='phase.'+template, proof=(name)=>key+'.'+name, ref='synthetic-a9/'+template+'/';
    const collect={id:key+'.collect',type:'collect',atMs:atMs+10,knowledgeId};
    const first={id:key+'.first',type:'verify',atMs:atMs+1000,knowledgeId,evidenceId:proof('v1'),sourceRef:ref+'first-probe',score:70,independent:true};
    const foundationEnds=first.atMs+GROWTH_DEMO.durationMs.foundation;
    const firstFinish={id:key+'.foundation-tick',type:'tick',atMs:foundationEnds,mode:'online'};
    const firstReview={id:key+'.review1',type:'review',atMs:foundationEnds+500,knowledgeId,evidenceId:proof('review1'),sourceRef:ref+'variant-a',independent:true};
    const deep={id:key+'.deep',type:'verify',atMs:foundationEnds+1000,knowledgeId,evidenceId:proof('deep'),sourceRef:ref+'independent-deep-probe',score:100,independent:true};
    const review={id:key+'.review2',type:'review',atMs:deep.atMs+1000,knowledgeId,evidenceId:proof('review2'),sourceRef:ref+'variant-b',independent:true};
    const practice={id:key+'.practice',type:'practice',atMs:review.atMs+1000,knowledgeId,domainId,projectId:key+'.practice-project',evidenceId:proof('practice1'),sourceRef:ref+'verified-local-work',independent:true,outcome:'pass'};
    const finish={id:key+'.finish',type:'tick',atMs:Math.max(deep.atMs+GROWTH_DEMO.durationMs.upgrade,practice.atMs+GROWTH_DEMO.durationMs.practice),mode:'online'};
    return [[],[collect],[collect,first],[collect,first,firstFinish,firstReview],[collect,first,firstFinish,firstReview,deep,review,practice,finish]];
  };
  const workflow=[
    {id:'offline.collect-matrix',type:'collect',atMs:atMs+5,knowledgeId:'K-MATMUL'},
    {id:'offline.verify-matrix',type:'verify',atMs:atMs+10,knowledgeId:'K-MATMUL',evidenceId:'offline.matrix.v1',
      independent:true,score:70,sourceRef:'synthetic-a9/offline/matrix-initial'},
    {id:'offline.collect-transformer',type:'collect',atMs:atMs+100,knowledgeId:'K-TRANSFORMER'},
    {id:'offline.collect-attention',type:'collect',atMs:atMs+110,knowledgeId:'K-ATTN'},
    {id:'offline.matrix-ready',type:'tick',atMs:atMs+15010,mode:'online'},
    {id:'offline.matrix-audit',type:'selfAssess',atMs:atMs+15100,knowledgeId:'K-MATMUL',siteId:'P-ML-01|matrix',projectId:'audit-matrix',trusted:true,score:100},
    {id:'offline.attention-authorize',type:'verify',atMs:atMs+15110,knowledgeId:'K-ATTN',evidenceId:'offline.attention.v1',
      independent:true,score:70,sourceRef:'synthetic-a9/offline/attention-initial'}
  ];
  const reopen={id:'offline.reopen',type:'tick',mode:'reopen',atMs:atMs+30110};
  return {initialWallMs:atMs,phases:{ai:phases('ai','K-ATTN','D-ML'),generic:phases('generic','K-GENERIC','D-GENERIC')},
    offline:{before:workflow,reopen,pendingKnowledgeId:'K-TRANSFORMER',authorizedKnowledgeId:'K-ATTN',auditProjectId:'audit-matrix'}};
}

