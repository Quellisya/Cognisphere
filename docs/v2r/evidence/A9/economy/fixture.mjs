import {
  applyGrowthEconomyEffects, createEconomyState, economyWeekKey,
  projectEconomy, reduceEconomy, restoreEconomy, serializeEconomy,
} from './economy.mjs';

export const FIXTURE_TIME_MS = Date.UTC(2026, 11, 21, 0, 0, 0);
const DAY = 86400000;

export function fixtureReceipt(id, atMs, {galaxyId='sim.math',dp=4,dimension='understanding'}={}) {
  return {type:'contribution',contributionId:'growth-award:'+id,receiptId:'growth-award:'+id,
    evidenceId:id,knowledgeId:'sample-matrix',sourceRef:'A9 fixture / '+id,galaxyId,dp,dimension,atMs,simulation:true};
}
const dispatch = (state,id,type,atMs,extra={}) => reduceEconomy(state,{id,type,atMs,expectedRevision:state.revision,...extra});

// Same receipt/energy; only the clearly labeled fixture baseline LDP differs.
export function compareConversion({atMs=FIXTURE_TIME_MS}={}) {
  const receipt=fixtureReceipt('identical-linked-evidence',atMs);
  const paths=[
    {id:'slow',name:'低阶段（模拟）',initialLdp:0},
    {id:'fast',name:'高阶段（模拟）',initialLdp:50},
  ];
  const rows=paths.map(p=>{
    const earned=applyGrowthEconomyEffects(createEconomyState(atMs,{initialLdp:p.initialLdp}),[receipt]);
    const initial=projectEconomy(earned);
    const early=projectEconomy(earned,atMs+6000);
    const drained=dispatch(earned,'drain','advance',atMs+120000);
    const final=projectEconomy(drained);
    const end=final.entries.filter(x=>x.type==='conversion').at(-1).activityEndsAtMs;
    return Object.freeze({id:p.id,name:p.name,initialLdp:p.initialLdp,stage:initial.stage,rate:initial.ratePerSecond,
      inputEnergy:initial.storedEnergy,instantResources:initial.balance,earlyAtMs:6000,earlyEnergy:early.storedEnergy,
      earlyBalance:early.balance,elapsedMs:end-atMs,outputResources:final.totals.convertedResources,
      finalBalance:final.balance,finalEnergy:final.storedEnergy,receiptId:receipt.receiptId});
  });
  return Object.freeze({atMs,receiptId:receipt.receiptId,sameInput:rows[0].inputEnergy===rows[1].inputEnergy,
    sameOutput:rows[0].outputResources===rows[1].outputResources,rows:Object.freeze(rows)});
}
export const economyFixture = compareConversion();

export function runEconomyFixture({atMs=FIXTURE_TIME_MS}={}) {
  const weekEnd=Date.parse(economyWeekKey(atMs)+'T00:00:00Z')+7*DAY;
  const earnedAt=weekEnd-4000;
  let state=createEconomyState(earnedAt);
  // Three synthetic authoritatively accepted four-point learning contributions in different dimensions.
  const receipts=['fixture-math-a','fixture-math-b','fixture-math-c'].map((r,i)=>fixtureReceipt(r,earnedAt,{dimension:['understanding','practice','review'][i]}));
  state=applyGrowthEconomyEffects(state,receipts);
  const earned=projectEconomy(state);
  state=dispatch(state,'order-style','buy-style',earnedAt,{sku:'style.aurora',galaxyId:'sim.ai'});
  const styleFirst=projectEconomy(state);
  state=dispatch(state,'order-style-again','buy-style',earnedAt,{sku:'style.aurora',galaxyId:'sim.math'});
  state=dispatch(state,'style-ai','apply-style',earnedAt,{sku:'style.aurora',galaxyId:'sim.ai',targetId:'planet-ai'});
  state=dispatch(state,'style-math','apply-style',earnedAt,{sku:'style.aurora',galaxyId:'sim.math',targetId:'planet-math'});
  const styleReused=projectEconomy(state);
  state=dispatch(state,'order-entity','buy-entity',earnedAt,{sku:'entity.obelisk',quantity:1,galaxyId:'sim.ai'});
  const entityId=projectEconomy(state).decorations.entities[0].entityId;
  state=dispatch(state,'place-entity','move-entity',earnedAt,{entityId,location:{galaxyId:'sim.ai',targetId:'court.ai'}});
  state=dispatch(state,'move-entity','move-entity',earnedAt,{entityId,location:{galaxyId:'sim.math',targetId:'court.math'}});
  const moved=projectEconomy(state);
  const restored=restoreEconomy(serializeEconomy(state));
  state=dispatch(restored,'offline-reopen','advance',weekEnd+2000);
  const firstReopen=projectEconomy(state);
  const before=serializeEconomy(state);
  // The presentation does not invoke a mutator. Identical re-entry time is explicitly idempotent too.
  state=dispatch(state,'same-reopen','advance',weekEnd+2000);
  const noSettlementReplay=before===serializeEconomy(state);
  const correction={type:'contribution-correction',receiptId:receipts[0].receiptId,contributionId:receipts[0].contributionId,
    verifiedCorrectionId:'verified-review-math-a',newDp:0,independent:true,sourceRef:'A9 fixture / independent recheck',
    atMs:weekEnd+2000,simulation:true};
  state=applyGrowthEconomyEffects(state,[correction]);
  const corrected=projectEconomy(state);
  const beforeCorrectionRetry=serializeEconomy(state);
  state=applyGrowthEconomyEffects(state,[correction,receipts[0]]);
  const correctionReplayNoChange=serializeEconomy(state)===beforeCorrectionRetry;
  const afterWait=projectEconomy(state,weekEnd+4000);
  state=applyGrowthEconomyEffects(state,[fixtureReceipt('fixture-recovery-new',weekEnd+4000)]);
  state=dispatch(state,'next-week','advance',weekEnd+7*DAY);
  const recovered=projectEconomy(state);
  return {
    conversion:compareConversion({atMs}), earned,
    style:{firstBalance:styleFirst.balance,reusedBalance:styleReused.balance,applications:styleReused.decorations.applications},
    entity:{id:entityId,balance:moved.balance,placements:moved.decorations.entities},
    firstReopen,noSettlementReplay,
    corrected,correctionReplayNoChange,afterWait,recovered,
  };
}
