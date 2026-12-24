// #121 A9 isolated civilization economy. Never import production storage or time.
export const ECONOMY_SCHEMA = 'cognisphere.a9.economy.fixture.v1';
const DAY_MS = 86_400_000, WEEK_MS = DAY_MS * 7, TICKS = 1000;
const MAX_AT_MS = Date.UTC(9999, 11, 31, 23, 59, 59, 999);
const MAX_DP = 500, MAX_COMMANDS = 3000, MAX_SERIALIZED = 8_000_000;
const INTERNAL = new WeakMap();

function frozen(value) {
  if (value && typeof value === 'object' && !Object.isFrozen(value)) {
    for (const member of Object.values(value)) frozen(member);
    Object.freeze(value);
  }
  return value;
}
export const ECONOMY_FIXTURE_RULES = frozen({
  simulationOnly: true,
  stageLdp: [0, 12, 50, 180, 2000],
  energyPerSecondByStage: [1, 2, 4, 8, 12],
  immediateResourcePerDp: 2, energyPerDp: 12, resourcePerEnergy: 3,
  detailCap: 1000,
  week: 'Monday 00:00 UTC',
  correctionEnergyPolicy: 'retain-issued-fixture-only-JR65-unresolved',
});
const RULES = ECONOMY_FIXTURE_RULES;
export const ECONOMY_CATALOG = frozen({
  'style.aurora': { sku:'style.aurora', kind:'style', name:'极光面板样式', cost: 8 },
  'style.tide': { sku:'style.tide', kind:'style', name:'潮汐光纹样式', cost: 12 },
  'entity.obelisk': { sku:'entity.obelisk', kind:'entity', name:'推演纪念碑', cost: 10 },
  'entity.lantern': { sku:'entity.lantern', kind:'entity', name:'潮纹灯塔', cost: 6 },
});
export class EconomyError extends Error {
  constructor(code, message) { super(message); this.name = 'EconomyError'; this.code = code; }
}
function fail(code, message) { throw new EconomyError(code, message); }
function record(value, name) {
  if (!value || typeof value !== 'object' || Array.isArray(value) ||
      ![Object.prototype,null].includes(Object.getPrototypeOf(value))) fail('INVALID', 'Invalid ' + name);
  return value;
}
function only(value, allowed, name) {
  record(value, name);
  for (const key of Object.keys(value)) if (!allowed.includes(key)) fail('INVALID', 'Unexpected ' + name + '.' + key);
}
function integer(value, name, min, max) {
  if (!Number.isSafeInteger(value) || value < min || value > max) fail('INVALID', 'Invalid ' + name);
  return value;
}
function id(value, name) {
  if (typeof value !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9./:_@|+\-]{0,239}$/.test(value) ||
      ['__proto__','constructor','prototype'].includes(value)) fail('INVALID', 'Invalid ' + name);
  return value;
}
function text(value, name, max = 512) {
  if (typeof value !== 'string' || !value.trim() || value.length > max ||
      /[\x00-\x1f\x7f]/.test(value)) fail('INVALID', 'Invalid ' + name);
  return value.trim();
}
function epoch(value) { return integer(value, 'atMs', 0, MAX_AT_MS); }
function qty(value) { return integer(value, 'quantity', 1, 64); }
function credits(ticks) { return ticks / TICKS; }
function isoDay(t) { return new Date(t).toISOString().slice(0, 10); }
export function economyWeekKey(atMs) {
  const day = Math.floor(epoch(atMs) / DAY_MS);
  return isoDay((day - ((day + 3) % 7)) * DAY_MS);
}
function weekBoundary(key) {
  if (typeof key !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(key)) fail('INVALID', 'Invalid weekKey');
  const t = Date.parse(key + 'T00:00:00Z');
  if (!Number.isSafeInteger(t) || t < -3 * DAY_MS || isoDay(t) !== key || new Date(t).getUTCDay() !== 1) fail('INVALID', 'weekKey must be an ISO Monday');
  return t + WEEK_MS;
}
function sku(key, kind) {
  id(key,'sku');
  if (!Object.hasOwn(ECONOMY_CATALOG,key) || ECONOMY_CATALOG[key].kind !== kind) fail('INVALID_SKU', 'Not a purchasable ' + kind);
  return key;
}
function location(value) {
  if (value === null) return null;
  only(value, ['galaxyId','targetId'], 'location');
  return {galaxyId:id(value.galaxyId,'galaxyId'),targetId:id(value.targetId,'targetId')};
}
function locKey(value) { return JSON.stringify([value.galaxyId,value.targetId]); }
function command(raw) {
  record(raw, 'command');
  const type = id(raw.type,'type'), base = ['id','type','atMs','expectedRevision'];
  if (typeof raw.id !== 'string' || raw.id.length > 200) fail('INVALID','Invalid command id length');
  const result = {id:id(raw.id,'command id'),type,atMs:epoch(raw.atMs),
    expectedRevision:integer(raw.expectedRevision,'expectedRevision',0,MAX_COMMANDS)};
  switch (type) {
    case 'advance': only(raw,base,'command'); break;
    case 'award': {
      only(raw,[...base,'receiptId','galaxyId','dp','dimension','qualified','evidenceId','knowledgeId','sourceRef'],'command');
      if (raw.qualified !== true) fail('UNQUALIFIED','Only a confirmed, eligible simulated learning receipt can issue rewards');
      Object.assign(result,{receiptId:id(raw.receiptId,'receiptId'),galaxyId:id(raw.galaxyId,'galaxyId'),
        dp:integer(raw.dp,'dp',1,MAX_DP),dimension:id(raw.dimension,'dimension'),qualified:true,
        evidenceId:id(raw.evidenceId ?? raw.receiptId,'evidenceId'),
        knowledgeId:raw.knowledgeId==null?null:id(raw.knowledgeId,'knowledgeId'),
        sourceRef:text(raw.sourceRef ?? raw.receiptId,'sourceRef')});
      break;
    }
    case 'settle-week':
      only(raw,[...base,'weekKey'],'command'); weekBoundary(raw.weekKey); result.weekKey=raw.weekKey; break;
    case 'correct':
      only(raw,[...base,'receiptId','verifiedCorrectionId','independent','newDp','reason','sourceRef'],'command');
      if (raw.independent !== true) fail('UNCONFIRMED','Correction needs an independently verified basis');
      Object.assign(result,{receiptId:id(raw.receiptId,'receiptId'),
        verifiedCorrectionId:id(raw.verifiedCorrectionId,'verifiedCorrectionId'), independent:true,
        newDp:integer(raw.newDp,'newDp',0,MAX_DP),reason:text(raw.reason,'reason'),
        sourceRef:text(raw.sourceRef ?? raw.verifiedCorrectionId,'sourceRef')}); break;
    case 'buy-style':
      only(raw,[...base,'sku','galaxyId'],'command');
      Object.assign(result,{sku:sku(raw.sku,'style'),galaxyId:id(raw.galaxyId,'galaxyId')}); break;
    case 'apply-style':
      only(raw,[...base,'sku','galaxyId','targetId'],'command');
      Object.assign(result,{sku:sku(raw.sku,'style'),galaxyId:id(raw.galaxyId,'galaxyId'),targetId:id(raw.targetId,'targetId')}); break;
    case 'buy-entity':
      only(raw,[...base,'sku','galaxyId','quantity'],'command');
      Object.assign(result,{sku:sku(raw.sku,'entity'),galaxyId:id(raw.galaxyId,'galaxyId'),quantity:qty(raw.quantity)}); break;
    case 'move-entity':
      only(raw,[...base,'entityId','location'],'command');
      Object.assign(result,{entityId:id(raw.entityId,'entityId'),location:location(raw.location)}); break;
    default: fail('INVALID_ACTION','Not an economy action: ' + type);
  }
  return frozen(result);
}
function requestKey({expectedRevision: _ignore, ...rest}) { return JSON.stringify(rest); }
function awardKey(v) { return JSON.stringify([v.receiptId,v.galaxyId,v.dp,v.dimension,v.evidenceId,v.knowledgeId,v.sourceRef]); }
function correctionKey(v) { return JSON.stringify([v.receiptId,v.verifiedCorrectionId,v.newDp,v.reason,v.sourceRef]); }
function level(ldp) { return RULES.stageLdp.reduce((stage, min, i) => ldp >= min ? i : stage, 0); }
function newModel(origin) {
  return {
    atMs: origin.atMs, ldp: origin.initialLdp, stage:level(origin.initialLdp), historicalStage:level(origin.initialLdp),
    details:new Map(),historicalDetails:new Map(),
    entries:[], byId:new Map(), byReceipt:new Map(), byEvidence:new Map(), byCorrection:new Map(),
    weeks:new Map(), energyLots:[], energy:0, balance:0, totals:{instant:0,converted:0,spent:0,energyGranted:0,energyConverted:0},
    contributions:new Map(), styles:new Set(), applications:new Map(), entities:new Map()
  };
}
function pack(origin, log, model) {
  const state = Object.freeze({schema: ECONOMY_SCHEMA, revision:log.length,atMs:model.atMs});
  INTERNAL.set(state,{origin,log,model});
  return state;
}
function unpack(state) {
  const internal = INTERNAL.get(state);
  if (!internal) fail('INVALID_STATE','Use a created/restored isolated economy snapshot');
  return internal;
}
export function createEconomyState(atMs, options={}) {
  only(options,['initialLdp'],'fixture options');
  const origin = frozen({atMs:epoch(atMs),initialLdp:integer(options.initialLdp ?? 0,'initialLdp',0,10_000_000)});
  return pack(origin,[],newModel(origin));
}
function entry(m, type, fields={}) {
  m.entries.push({id:'ledger.'+(m.entries.length+1),type,atMs:m.atMs,...fields});
}
function lineage(m,galaxyId) {
  if (!m.contributions.has(galaxyId)) m.contributions.set(galaxyId,{
    galaxyId,receiptIds:[],effectiveDp:0,settledDp:0,energyGranted:0,instant:0,converted:0,spent:0
  });
  return m.contributions.get(galaxyId);
}
function updateCore(m, origin) {
  let ldp=origin.initialLdp;
  const details=new Map();
  for (const galaxy of m.contributions.values()) galaxy.settledDp=0;
  for (const week of m.weeks.values()) {
    if (!week.versions.length) continue;
    for (const rid of week.receiptIds) {
      const item=m.byReceipt.get(rid);
      ldp+=item.effectiveDp;
      lineage(m,item.galaxyId).settledDp+=item.effectiveDp;
      details.set(item.dimension,Math.min(RULES.detailCap,(details.get(item.dimension)??0)+item.effectiveDp));
    }
  }
  m.details=details; m.ldp=ldp; m.stage=level(ldp);
  m.historicalStage=Math.max(m.historicalStage,m.stage);
  for (const [key,value] of details) m.historicalDetails.set(key,Math.max(value,m.historicalDetails.get(key)??0));
}
function convertTo(m, to) {
  const fromAt=m.atMs;
  if (to===fromAt) return;
  const rate=RULES.energyPerSecondByStage[m.stage], elapsed=to-fromAt;
  const used=elapsed>=Math.ceil(m.energy/rate)?m.energy:elapsed*rate;
  if (used) {
    let balance=used;
    const sources=[];
    for (let i=0; i<m.energyLots.length && balance>0;) {
      const lot=m.energyLots[i], take=Math.min(lot.ticks,balance);
      lot.ticks-=take; balance-=take;
      lineage(m,lot.galaxyId).converted+=take*RULES.resourcePerEnergy;
      sources.push({receiptId:lot.receiptId,galaxyId:lot.galaxyId,energy:credits(take),resource:credits(take*RULES.resourcePerEnergy)});
      if (!lot.ticks) m.energyLots.splice(i,1); else i++;
    }
    if (balance) fail('INVARIANT','Energy provenance disagrees with balance');
    const resource=used*RULES.resourcePerEnergy;
    m.energy-=used; m.totals.energyConverted+=used; m.balance+=resource; m.totals.converted+=resource;
    const activityEndsAtMs=fromAt+Math.ceil(used/rate);
    m.atMs=activityEndsAtMs;
    entry(m,'conversion',{fromAtMs:fromAt,throughAtMs:to,activityEndsAtMs,stage:m.stage,ratePerSecond:rate,energy:credits(used),resource:credits(resource),sources});
  }
  m.atMs=to;
}
function weekSnapshot(m,w,revisionProof=null) {
  const receiptIds=[...w.receiptIds];
  return {weekKey:w.weekKey,version:w.versions.length+1,closedAtMs:w.closingAt,recordedAtMs:m.atMs,
    dp:receiptIds.reduce((total,rid)=>total+m.byReceipt.get(rid).effectiveDp,0),receiptIds,revisionProof};
}
function advance(m,atMs,origin) {
  if (atMs<m.atMs) fail('CLOCK_ROLLBACK','Wall clock moved backwards; ledger was not modified');
  const due=[...m.weeks.values()].filter(w=>!w.versions.length && w.closingAt<=atMs).sort((a,b)=>a.closingAt-b.closingAt);
  for (const w of due) {
    convertTo(m,Math.max(m.atMs,w.closingAt)); // settle exactly at the logical UTC Monday boundary
    const previousStage=m.stage, snapshot=weekSnapshot(m,w);
    w.versions.push(snapshot); updateCore(m,origin);
    entry(m,'week-settled',{...snapshot,previousStage,stage:m.stage}); // no resources issued here
  }
  convertTo(m,atMs);
}
function canNoop(m,c) {
  const key=requestKey(c);
  if (m.byId.has(c.id)) {
    if (m.byId.get(c.id)!==key) fail('ID_CONFLICT','Command ID was already used with different content');
    return true;
  }
  if (c.type==='award') {
    const original=m.byReceipt.get(c.receiptId);
    if (original) {
      if (original.awardKey!==awardKey(c)) fail('RECEIPT_CONFLICT','Reuse of receipt with different content');
      return true;
    }
    if (m.byEvidence.has(c.evidenceId)) fail('EVIDENCE_ALREADY_ISSUED','One canonical evidence ID cannot issue a second reward');
  }
  if (c.type==='correct' && m.byCorrection.has(c.verifiedCorrectionId)) {
    if(m.byCorrection.get(c.verifiedCorrectionId)!==correctionKey(c)) fail('ID_CONFLICT','One correction evidence has different claims');
    return true;
  }
  return false;
}
function debit(m,c,amount) {
  if (m.balance<amount) fail('INSUFFICIENT_RESOURCES','Unified civilization wallet has insufficient funds');
  m.balance-=amount; m.totals.spent+=amount; lineage(m,c.galaxyId).spent+=amount;
}
function apply(m,c,origin) {
  switch(c.type){
    case 'advance': return;
    case 'award': {
      const weekKey=economyWeekKey(c.atMs), instant=c.dp*RULES.immediateResourcePerDp*TICKS, energy=c.dp*RULES.energyPerDp*TICKS;
      if (!m.weeks.has(weekKey)) m.weeks.set(weekKey,{weekKey,closingAt:weekBoundary(weekKey),receiptIds:[],versions:[]});
      const item={receiptId:c.receiptId,galaxyId:c.galaxyId,initialDp:c.dp,effectiveDp:c.dp,
        dimension:c.dimension,evidenceId:c.evidenceId,knowledgeId:c.knowledgeId,sourceRef:c.sourceRef,weekKey,awardKey:awardKey(c)};
      m.weeks.get(weekKey).receiptIds.push(c.receiptId); m.byReceipt.set(c.receiptId,item); m.byEvidence.set(c.evidenceId,c.receiptId);
      const galaxy=lineage(m,c.galaxyId);
      galaxy.receiptIds.push(c.receiptId); galaxy.effectiveDp+=c.dp; galaxy.instant+=instant; galaxy.energyGranted+=energy;
      m.balance+=instant; m.totals.instant+=instant; m.energy+=energy; m.totals.energyGranted+=energy;
      m.energyLots.push({receiptId:c.receiptId,galaxyId:c.galaxyId,ticks:energy});
      entry(m,'award',{commandId:c.id,receiptId:c.receiptId,evidenceId:c.evidenceId,knowledgeId:c.knowledgeId,sourceRef:c.sourceRef,galaxyId:c.galaxyId,
        dimension:c.dimension,dp:c.dp,weekKey,instantResource:credits(instant),energy:credits(energy)}); return;
    }
    case 'settle-week': {
      if (weekBoundary(c.weekKey)>m.atMs) fail('WEEK_OPEN','This week is still an estimate');
      const w=m.weeks.get(c.weekKey);
      if (!w?.versions.length) fail('EMPTY_WEEK','There is no verified contribution to settle for this week');
      return; // advance() already produced the single canonical snapshot
    }
    case 'correct': {
      const item=m.byReceipt.get(c.receiptId);
      if(!item) fail('NO_RECEIPT','Correction is not linked to an original award');
      if(c.verifiedCorrectionId===item.evidenceId) fail('UNCONFIRMED','Correction evidence must differ from the original evidence');
      const oldDp=item.effectiveDp, previousStage=m.stage;
      item.effectiveDp=c.newDp;
      lineage(m,item.galaxyId).effectiveDp+=c.newDp-oldDp;
      m.byCorrection.set(c.verifiedCorrectionId,correctionKey(c));
      const w=m.weeks.get(item.weekKey);
      if(w.versions.length){
        w.versions.push(weekSnapshot(m,w,c.verifiedCorrectionId)); updateCore(m,origin);
      }
      entry(m,'verified-correction',{commandId:c.id,receiptId:c.receiptId,evidenceId:item.evidenceId,knowledgeId:item.knowledgeId,
        verifiedCorrectionId:c.verifiedCorrectionId,sourceRef:c.sourceRef,reason:c.reason,oldDp,newDp:c.newDp,
        previousStage,stage:m.stage,historicalStage:m.historicalStage,weekKey:item.weekKey,settlementVersion:w.versions.length,
        energyPolicy:RULES.correctionEnergyPolicy,resourceClawback:0,duplicateGrant:0}); return;
    }
    case 'buy-style': {
      const amount=ECONOMY_CATALOG[c.sku].cost*TICKS;
      debit(m,c,amount); m.styles.add(c.sku);
      entry(m,'style-acquired',{commandId:c.id,sku:c.sku,galaxyId:c.galaxyId,cost:credits(amount)}); return;
    }
    case 'apply-style': {
      if(!m.styles.has(c.sku)) fail('NOT_OWNED','Unlock this style once before applying it');
      const placement={sku:c.sku,galaxyId:c.galaxyId,targetId:c.targetId};
      m.applications.set(locKey(placement),placement);
      entry(m,'style-applied',{commandId:c.id,...placement,cost:0}); return;
    }
    case 'buy-entity': {
      const amount=ECONOMY_CATALOG[c.sku].cost*c.quantity*TICKS, entityIds=[];
      debit(m,c,amount);
      for(let i=1;i<=c.quantity;i++){
        const entityId='instance:'+c.id+':'+i;
        entityIds.push(entityId); m.entities.set(entityId,{entityId,sku:c.sku,location:null});
      }
      entry(m,'entities-acquired',{commandId:c.id,sku:c.sku,galaxyId:c.galaxyId,quantity:c.quantity,entityIds,cost:credits(amount)}); return;
    }
    case 'move-entity': {
      const item=m.entities.get(c.entityId);
      if(!item) fail('NOT_OWNED','This physical decoration is not in inventory');
      if(c.location && [...m.entities.values()].some(other=>other.entityId!==c.entityId && other.location && locKey(other.location)===locKey(c.location))) {
        fail('LOCATION_OCCUPIED','An instance already occupies the requested fixture slot');
      }
      const from=item.location; item.location=c.location;
      entry(m,'entity-moved',{commandId:c.id,entityId:c.entityId,sku:item.sku,from,to:item.location,cost:0}); return;
    }
  }
}
function checkConservation(m) {
  if(m.balance!==m.totals.instant+m.totals.converted-m.totals.spent ||
    m.balance<0 || m.energy!==m.totals.energyGranted-m.totals.energyConverted || m.energy<0 ||
    m.totals.converted!==m.totals.energyConverted*RULES.resourcePerEnergy ||
    m.energyLots.reduce((n,v)=>n+v.ticks,0)!==m.energy) fail('INVARIANT','Energy or resource conservation failed');
}
export function reduceEconomy(state, raw) {
  const {model,origin,log}=unpack(state), c=command(raw);
  if(canNoop(model,c)) return state;
  if(c.expectedRevision!==state.revision) fail('STALE_REVISION','Reload authoritative snapshot before retrying');
  if(c.atMs<state.atMs) fail('CLOCK_ROLLBACK','Wall clock moved backwards; ledger was not modified');
  if(c.type==='advance' && c.atMs===state.atMs) return state;
  if(c.type==='buy-style' && model.styles.has(c.sku)) return state;
  if(c.type==='apply-style' && model.applications.get(locKey(c))?.sku===c.sku) return state;
  if(c.type==='move-entity' && model.entities.has(c.entityId) &&
      JSON.stringify(model.entities.get(c.entityId).location)===JSON.stringify(c.location)) return state;
  if(c.type==='settle-week' && model.weeks.get(c.weekKey)?.versions.length) return state;
  if(log.length>=MAX_COMMANDS) fail('FIXTURE_LIMIT','Isolated fixture count exceeded');
  const next=structuredClone(model);
  advance(next,c.atMs,origin);
  apply(next,c,origin);
  checkConservation(next);
  next.byId.set(c.id,requestKey(c));
  return pack(origin,[...log,c],next);
}

// Runtime integration: pass only effects from an accepted isolated growth transition, in receipt order.
export function applyGrowthEconomyEffects(start,effects) {
  if(!Array.isArray(effects)) fail('INVALID','Growth effects must be an array');
  let state=start;
  for(const effect of effects){
    record(effect,'growth effect');
    if(!['contribution','contribution-correction'].includes(effect.type)) continue;
    if(effect.simulation!==true || !effect.receiptId || effect.receiptId!==effect.contributionId)
      fail('UNQUALIFIED','Expected a canonical isolated growth receipt');
    const base={atMs:effect.atMs,expectedRevision:state.revision,receiptId:effect.receiptId};
    if(effect.type==='contribution'){
      state=reduceEconomy(state,{...base,id:'accept:'+effect.receiptId,type:'award',qualified:true,
        galaxyId:effect.galaxyId,dp:effect.dp,dimension:effect.dimension,evidenceId:effect.evidenceId,knowledgeId:effect.knowledgeId,sourceRef:effect.sourceRef});
    }else{
      state=reduceEconomy(state,{...base,id:'correct:'+effect.verifiedCorrectionId,type:'correct',
        verifiedCorrectionId:effect.verifiedCorrectionId,newDp:effect.newDp,independent:effect.independent,
        reason:effect.reason??effect.sourceRef,sourceRef:effect.sourceRef});
    }
  }
  return state;
}
function viewOf(m,origin,rewound) {
  const weekKey=economyWeekKey(m.atMs), week=m.weeks.get(weekKey), settledWeeks=[...m.weeks.values()].filter(w=>w.versions.length);
  const settlements=settledWeeks.map(w=>structuredClone(w.versions));
  return frozen({
    atMs:m.atMs,clockRollback:rewound,simulationOnly:true,weekKey,
    stage:m.stage,historicalStage:m.historicalStage,needsRecovery:m.stage<m.historicalStage,
    ratePerSecond:RULES.energyPerSecondByStage[m.stage],
    ldp:m.ldp,initialFixtureLdp:origin.initialLdp,
    weekEstimatedDp:week?week.receiptIds.reduce((d,r)=>d+m.byReceipt.get(r).effectiveDp,0):0,
    weekSettledDp:week?.versions.at(-1)?.dp??0,lastSettledWeek:settledWeeks.length?structuredClone(settledWeeks.at(-1).versions.at(-1)):null,
    settlements, balance:credits(m.balance),storedEnergy:credits(m.energy),
    totals:{instantResources:credits(m.totals.instant),convertedResources:credits(m.totals.converted),spentResources:credits(m.totals.spent),
      grantedEnergy:credits(m.totals.energyGranted),convertedEnergy:credits(m.totals.energyConverted)},
    core:{maxStage:RULES.stageLdp.length-1,detailCap:RULES.detailCap,details:Object.fromEntries(m.details),
      historicalDetails:Object.fromEntries(m.historicalDetails),historicalAppearances:Array.from({length:m.historicalStage+1},(_,i)=>i)},
    contributions:[...m.contributions.values()].map(x=>({galaxyId:x.galaxyId,receiptIds:[...x.receiptIds],effectiveDp:x.effectiveDp,
      settledDp:x.settledDp,grantedEnergy:credits(x.energyGranted),instantResources:credits(x.instant),convertedResources:credits(x.converted),spentResources:credits(x.spent)})),
    decorations:{ownedStyles:[...m.styles],applications:structuredClone([...m.applications.values()]),entities:structuredClone([...m.entities.values()])},
    entries:structuredClone(m.entries),
  });
}
export function projectEconomy(state, atMs=state?.atMs) {
  const {model,origin}=unpack(state); const time=epoch(atMs);
  if(time<=state.atMs) return viewOf(model,origin,time<state.atMs);
  const projected=structuredClone(model);
  advance(projected,time,origin); checkConservation(projected);
  return viewOf(projected,origin,false);
}
// FNV-1a over JS code units catches accidental snapshot corruption, not malicious tampering or permission changes.
function integrity(textValue) {
  let hash=0x811c9dc5;
  for(let i=0;i<textValue.length;i++) hash=Math.imul(hash^textValue.charCodeAt(i),0x01000193)>>>0;
  return hash.toString(16).padStart(8,'0');
}
export function serializeEconomy(state) {
  const {origin,log}=unpack(state);
  const body={schema:ECONOMY_SCHEMA,origin,log};
  return JSON.stringify({...body,checksum:integrity(JSON.stringify(body))});
}
export function restoreEconomy(serialized) {
  if(typeof serialized!=='string' || serialized.length>MAX_SERIALIZED) fail('CORRUPT','Invalid serialized fixture');
  try{
    const data=JSON.parse(serialized);
    only(data,['schema','origin','log','checksum'],'snapshot');
    const {schema,origin,log,checksum}=data;
    if(schema!==ECONOMY_SCHEMA || !Array.isArray(log) || log.length>MAX_COMMANDS ||
      checksum!==integrity(JSON.stringify({schema,origin,log}))) fail('CORRUPT','Snapshot format or checksum differs');
    only(origin,['atMs','initialLdp'],'origin');
    let state=createEconomyState(origin.atMs,{initialLdp:origin.initialLdp});
    for(const raw of log){
      const next=reduceEconomy(state,raw);
      if(next.revision!==state.revision+1) fail('CORRUPT','Snapshot contains a duplicate or illegal no-op');
      state=next;
    }
    if(serializeEconomy(state)!==JSON.stringify(data)) fail('CORRUPT','Snapshot must match canonical ledger form');
    return state;
  }catch(error){
    if(error instanceof EconomyError && error.code==='CORRUPT') throw error;
    fail('CORRUPT','Unable to restore valid isolated economy: '+String(error.message).slice(0,160));
  }
}
