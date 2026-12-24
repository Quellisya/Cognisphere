import assert from 'node:assert/strict';
import {runEconomyFixture} from './fixture.mjs';
const x=runEconomyFixture();
assert.ok(x.conversion.sameInput&&x.conversion.sameOutput&&x.noSettlementReplay&&x.correctionReplayNoChange);
assert.deepEqual([x.earned.balance,x.earned.storedEnergy,x.earned.weekEstimatedDp,x.earned.ldp],[24,144,12,0]);
assert.deepEqual([x.style.firstBalance,x.style.reusedBalance,x.style.applications.length],[16,16,2]);
assert.deepEqual([x.firstReopen.stage,x.corrected.stage,x.corrected.historicalStage,x.recovered.stage],[1,0,1,1]);
assert.equal(x.corrected.balance,x.firstReopen.balance);
const summary=v=>({
  atMs:v.atMs,balance:v.balance,storedEnergy:v.storedEnergy,weeklyEstimate:v.weekEstimatedDp,
  lastWeeklySettlement:v.lastSettledWeek,ldp:v.ldp,
  stage:v.stage,historicalStage:v.historicalStage,needsRecovery:v.needsRecovery,ratePerSecond:v.ratePerSecond,
});
const output={scope:'isolated simulated evidence only',time:new Date(x.conversion.atMs).toISOString(),
  conversion:x.conversion,earned:summary(x.earned),style:x.style,entity:x.entity,
  firstReopen:summary(x.firstReopen),correction:summary(x.corrected),laterRate:summary(x.afterWait),
  recovery:summary(x.recovered),sameReopenDidNotReissue:x.noSettlementReplay,
  sameCorrectionDidNotReissue:x.correctionReplayNoChange,
  receipts:x.firstReopen.entries.filter(e=>['award','conversion','week-settled'].includes(e.type)),};
console.log(JSON.stringify(output,null,2));
