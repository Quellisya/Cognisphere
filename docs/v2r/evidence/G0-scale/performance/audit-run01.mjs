/** Recompute run-01 only from frozen raw receipts. Never modifies the supplied run directory. */
import {readFileSync} from 'node:fs';
import {basename,join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {isDeepStrictEqual} from 'node:util';
import {auditCandidate} from './audit.mjs';
import {summarizeFrames} from './telemetry.mjs';
const run=resolve(process.argv[2]??fileURLToPath(new URL('./run-01/',import.meta.url)));
const hashes={};
const raw=name=>{const bytes=readFileSync(join(run,name));hashes[name]=sha(bytes);return JSON.parse(bytes);};
function sha(bytes){return createHash('sha256').update(bytes).digest('hex');}
function check(ok,msg){if(!ok)throw new Error(msg);}
const close=(a,b)=>Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<.00001;
const rounded=n=>Math.round(n*100)/100;
const capture=raw('capture.json');
check(capture.ok && capture.captureComplete && capture.loopbackOnly,'incomplete real driver run');
const timing={};
const samples={};
for(const [name,t] of Object.entries(capture.timings)){
 const a=raw(t.file);samples[name]=a;
 check(a.schema==='cognisphere-g0-scale-telemetry-v1'&&isDeepStrictEqual(a.summary,t.summary),'duplicated summary mismatch '+name);
 check(a.nativeSize[0]===2560&&a.nativeSize[1]===1600&&a.backend==='webgpu','not required native browser');
 const audit=auditCandidate(a);
 check(audit.sampleIntegrityOk,'invalid sampling '+name);
 const windows=a.windows.map(w=>({phase:w.phase,startMs:w.startMs,endMs:w.endMs,intervals:[]}));
 const spikes=[];
 for(let i=1;i<a.frames.length;i++){
  const before=a.frames[i-1],after=a.frames[i],gap=after.rafMs-before.rafMs;
  if(gap>33.4)spikes.push({gapMs:rounded(gap),fromRafMs:before.rafMs,toRafMs:after.rafMs,
    previousSubmitMs:rounded(before.submitEndMs-before.submitStartMs),nextSubmitMs:rounded(after.submitEndMs-after.submitStartMs),
    afterPreviousSubmitToNextRafMs:rounded(after.rafMs-before.submitEndMs),fromPhase:before.phase,toPhase:after.phase,
    containingActions:a.interactions.filter(r=>(r.eventAtMs??r.receivedAtMs)<=before.rafMs&&r.marks.complete>=after.rafMs).map(r=>r.kind)});
 }
 timing[name]={frames:audit.summary.frames,windows:audit.summary.windows,spikes,taskObserver:a.longTaskObserver,longTasks:a.longTasks.length,
    interactions:audit.summary.interactions};
}
const cold=samples['cold-transfers'];
const trusted=cold.interactions.filter(r=>r.trusted&&r.status==='complete');
const actualTransfers=capture.candidateStartup.transfers.map((t,i)=>{
 const r=summarizeFrames(t.rafStamps), token=trusted[i];
 check(t.trusted&&t.status==='completed'&&token&&close(t.inputEventAtMs,token.eventAtMs)
   &&close(t.rawRaf.maxMs,r.maxMs)&&close(t.rawRaf.p99Ms,r.p99Ms)
   &&close(t.inputToDestinationSubmitMs,t.firstDestinationSubmitAtMs-t.inputEventAtMs),
    'cold transfer witness and raw marks do not agree');
 return {label:t.label,sourceKind:t.kind,verifiedKind:token.kind,eventAtMs:t.inputEventAtMs,
   inputToFirstSubmitMs:rounded(t.inputToFirstSubmitMs),inputToDestinationSubmitMs:rounded(t.inputToDestinationSubmitMs),
   frames:r.frameCount,maxMs:rounded(r.maxMs),p99Ms:rounded(r.p99Ms),over33_4:r.over33_4};
});
check(actualTransfers.length===3&&actualTransfers[1].verifiedKind==='return-universe',
  'initial chart, return and re-enter receipt missing');
const broad=timing['cold-transfers'].spikes;
check(broad.length===2&&broad[0].containingActions.includes('enter-galaxy')&&
  broad[1].toRafMs<actualTransfers[1].eventAtMs&&broad[1].containingActions.length===0,
  'cold timing boundary differs; re-review raw before classification');
const tiers=capture.scaleCases.map((r,i)=>{
 check(r.tier===[100,1000,10000][i]&&r.identity.knowledgeId==='G0S:k3'&&
   r.identity.buildingId==='building:G0S:k3'&&r.identity.planetId==='P-ML-01','scale identity mismatch');
 const l=r.streamCountsSceneEnabled, f=l.visibleByLOD;
 check(l.totalRecords===r.tier&&l.planetRecords===r.tier*.6&&r.frameCounterAfter>r.frameCounterBefore,'scale counter mismatch');
 const hit=r.nearTriangle.samples[0].hit;
 check(hit.trusted&&hit.id===r.identity.knowledgeId&&hit.buildingId===r.identity.buildingId&&hit.tri>=0&&hit.meters>=3&&hit.meters<=5,'near triangle receipt differs');
 return {universeRecipes:r.tier,activePlanetRecipes:l.planetRecords,
   sceneEligibleAssembled:Object.values(f).reduce((x,v)=>x+v.assembledRecipes,0),
   sceneEligibleStructures:Object.values(f).reduce((x,v)=>x+v.structures,0),
   lod:[f.near.assembledRecipes,f.mid.assembledRecipes,f.far.assembledRecipes],
   drawCalls:r.actualGpuDraw.renderCalls,triangles:r.actualGpuDraw.triangles,
   trackerGpuBytes:r.actualGpuDraw.trackerGpuBytes,meters:hit.meters,
   scheduledFrames:r.frameCounterAfter-r.frameCounterBefore,
   measured:timing["tier-"+r.tier+"-native"].frames};
});
const shots=[];
for(const [name,im] of Object.entries(capture.images)){
 const bytes=readFileSync(join(run,im.path));hashes[im.path]=sha(bytes);
 check(bytes.subarray(0,8).toString('hex')==='89504e470d0a1a0a'&&bytes.readUInt32BE(16)===2560&&bytes.readUInt32BE(20)===1600&&
    im.sha256===hashes[im.path],'native PNG hash/size mismatch '+name);
 shots.push({name,bytes:bytes.length,pixels:[2560,1600],sha256:hashes[im.path]});
}
const l=capture.learning, index=l.learningReadState.index;
check(index.records===100000&&index.mapped===10000&&index.indexOnly===90000&&index.done
   &&l.exactIndexOnlyId==='G0-IDX-000001'&&l.learningReadState.knowledgeId===l.exactIndexOnlyId,'knowledge index fixture mismatch');
check(l.reviewVisited.length===10&&new Set(l.reviewVisited).size===10&&isDeepStrictEqual(l.reviewVisited,l.queue)
  &&l.renderCounterDuringItems.length===10&&l.renderCounterDuringItems.every(([a,b])=>a===b)
  &&l.renderPausedThroughout&&l.cameraHistoryRestored&&l.reviewCompleteState.persistentWrites===0,'review queue or camera restore mismatch');
const read=samples['lightweight-learning'].interactions.find(r=>r.kind==='open-knowledge');
const first=samples['lightweight-review'].interactions.find(r=>r.kind==='start-review');
const steps=samples['lightweight-review'].interactions.filter(r=>r.kind==='next-review');
check(read.trusted&&read.status==='complete'&&first.trusted&&first.status==='complete'&&steps.length===9&&steps.every(r=>r.trusted&&r.status==='complete'),'learning trusted action trace incomplete');
const query=samples['lightweight-learning'].interactions.find(r=>r.kind==='search');
const location=samples['cross-district'].interactions.find(r=>r.kind==='locate-building');
const districts=capture.districtCases.map((r,i)=>{
 const expected=i===0?['G0S:k1003','P-ML-01']:['G0S:k7','G0S:P-CSAPP'];
 check(r.identity.knowledgeId===expected[0]&&r.identity.planetId===expected[1]&&
  r.identity.buildingId==='building:'+expected[0]&&r.to.districtId!==r.from.districtId,
  'cross location target mismatch');
 return r.identity;
});
check(capture.network.assets&&Object.keys(capture.network.assets).length>0&&
 ['external','writes','errors','failed','bad'].every(k=>capture.network[k].length===0),
 'network side effects or runtime failures were captured');
const temps=capture.hardware.map(r=>r.tempC);
check(temps[0]<70&&Math.max(...temps)<78,'temperature protocol not maintained');
console.log(JSON.stringify({
 schema:'cognisphere-g0-scale-run1-independent-recompute-v1',
 run:basename(run),sourceHashes:hashes,
 actualBackend:capture.states.boot.render.kind,actualResolution:capture.states.boot.render.actualSize,
 graphics:{adapter:capture.states.boot.render.adapter,devices:capture.devices.devices},hardware:{samples:temps.length,initial:temps[0],min:Math.min(...temps),max:Math.max(...temps)},
 cold:{interactiveMs:capture.candidateStartup.marks.find(m=>m.name==='interactive').atMs,
  actualTransfers,broadSpikes:broad,baselineComparison:'121.3ms galaxy gap was BEFORE trusted Back input; actual Back transition max18.7ms, not same window as old125ms.'},
 timing,tiers,shots,districts,
 learning:{index,aliasHostMs:l.aliasSearchMsInclusive,rawAliasStatus:query?.status,readHostMs:l.warmReadMsInclusive,
  readRawMs:read.marks['dom-ready']-read.eventAtMs,firstReviewHostMs:l.firstReviewMsInclusive,firstReviewRawMs:first.marks['dom-ready']-first.eventAtMs,
  rawNextReviewCount:steps.length,reviewVisited:l.reviewVisited,renderCounterDuringItems:l.renderCounterDuringItems,
  cameraHistoryRestored:l.cameraHistoryRestored,persistentWrites:l.reviewCompleteState.persistentWrites,
  rawCrossDistrictLocateTrust:location?.trusted},
 boundary:{uniqueLocalAssets:Object.keys(capture.network.assets).length,
  external:capture.network.external.length,writes:capture.network.writes.length,errors:capture.network.errors.length,
  noG0Acceptance:true,remaining:['cold entry66.8ms','pre-Back galaxy121.3ms','tier1000 sustained view78.7ms','no 18s programs rain-night route in run1','single representative near visual proof, not all original arts','first alias raw search incomplete and cross-district timestamp untrusted']}}
, null,2));

