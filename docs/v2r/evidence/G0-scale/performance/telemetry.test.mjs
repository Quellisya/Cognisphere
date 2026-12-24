import test from 'node:test';
import assert from 'node:assert/strict';
import {attachBrowserObservers,createTelemetry,summarizeFrames,summarizeDurations} from './telemetry.mjs';
import {analyzeA2,auditA2File,auditCandidate,A2_SHA} from './audit.mjs';
import {readFileSync} from 'node:fs';

test('native submitted-frame quantiles preserve long gaps and empty complete seconds',()=>{
  const r=summarizeFrames([100,116,132,206,223,3350]);
  assert.equal(r.maxMs,3127);
  assert.equal(r.p95Ms,3127);
  assert.equal(r.p50Ms,17);
  assert.equal(r.p99Ms,3127);
  assert.equal(r.over33_4,2);
  assert.deepEqual(r.perFullSecond,[4,0,0]);
  assert.equal(r.minimumFullSecondFps,0);
  assert.equal(summarizeFrames([]).meanSubmittedFps,null);
  assert.equal(summarizeFrames([7]).maxMs,null);
  assert.throws(()=>summarizeFrames([3,3]),/strictly/);
  assert.throws(()=>summarizeDurations([-1]),/nonnegative/);
});

test('separate cold / warm window, CPU submit time, DOM ready and actual first submission',()=>{
  let t=10;
  const a=createTelemetry({now:()=>t,timeOrigin:100000});
  assert.equal(a.start({fixture:'isolated-10k',mode:'locked',nativeSize:[2560,1600]}),10);
  const w=a.beginWindow('cold-entry');
  t=11;
  const id=a.beginInteraction('enter-galaxy',{timeStamp:9,isTrusted:true,target:{textContent:'never record'}});
  t=16;a.frame({rafMs:13,submitStartMs:14,submitEndMs:16,phase:'enter'});
  assert(a.markInteraction(id,'first-submit',16));
  t=19;a.observeCounts({logicalKnowledge:10000,recipeCount:10000,assembledBuildings:20,visibleBuildings:18,aggregateProxies:12,aggregatedBuildings:9900,unapproved:'ignored'});
  t=92;a.frame({rafMs:87,submitStartMs:88,submitEndMs:92,phase:'enter'});
  assert(a.markInteraction(id,'destination-submit',92));
  assert(a.markInteraction(id,'complete'));
  assert(a.endWindow(w));
  const w2=a.beginWindow('light-reading');
  t=100;
  const read=a.beginInteraction('open-knowledge',{timeStamp:99,isTrusted:true});
  t=124;
  assert(a.markInteraction(read,'dom-ready'));
  assert(!a.markInteraction(read,'dom-ready'));
  assert(a.markInteraction(read,'complete'));
  assert(a.endWindow(w2));
  const capture=a.stop();
  const metrics=capture.summary;
  assert.equal(metrics.windows[0].frames.maxMs,74);
  assert.equal(metrics.windows[0].frames.cpuSubmit.maxMs,4);
  assert.equal(metrics.windows[1].frames.frameCount,0);
  assert.equal(metrics.interactions[0].inputToFirstSubmitMs,7);
  assert.equal(metrics.interactions[0].eventToHandlerMs,2);
  assert.equal(metrics.interactions[1].inputToDomReadyMs,25);
  assert.equal(metrics.interactions[1].inputToFirstSubmitMs,null);
  assert.equal(metrics.interactionGroups["open-knowledge"].inputToDomReadyMs.p95Ms,25);
  assert.equal(metrics.interactionGroups["open-knowledge"].inputToFirstSubmitMs.p95Ms,null);
  assert.equal(capture.counts[0].unapproved,undefined);
  assert(!JSON.stringify(capture).includes('never record'));
  assert.deepEqual(auditCandidate(capture).summary,metrics);
  capture.summary.frames.p50Ms=-99;
  assert.throws(()=>auditCandidate(capture),/reproduced/);
  assert.equal(a.snapshot().summary.frames.p50Ms,74);
});

test('bad capture records invalidity, interruption, bounds rather than silently omitting failures',()=>{
  let t=2;
  const a=createTelemetry({now:()=>t,maxFrames:2,maxInteractions:2});
  a.start();
  a.beginWindow('pending');
  const unknown=a.beginInteraction('private-note','arbitrary');
  assert.equal(unknown,null);
  const id=a.beginInteraction('search',{timeStamp:900,isTrusted:false});
  assert.equal(a.markInteraction(id,'dom-ready',1),false);
  const c=a.beginInteraction('start-review');
  assert(a.cancelInteraction(c));
  assert(a.frame({rafMs:3}));
  assert(!a.frame({rafMs:3}));
  assert(!a.frame({rafMs:4,submitStartMs:9,submitEndMs:7}));
  assert(a.frame({rafMs:5}));
  assert(!a.frame({rafMs:6}));
  assert(!a.observeCounts({recipeCount:-1}));
  t=10;a.setVisibility(true);t=30;
  const s=a.stop();
  assert.equal(s.sampleIntegrityOk,false);
  assert.equal(s.summary.windows[0].complete,false);
  assert.equal(s.summary.interactions[0].trusted,false);
  assert.equal(s.summary.interactions[0].status,'incomplete');
  assert.equal(s.summary.interactions[0].eventToHandlerMs,null);
  assert.equal(s.summary.interactions[1].status,'cancelled');
  for(const reason of ['unknown-interaction-kind','invalid-raf-stamp','invalid-submit-span','frame-limit','hidden-document','unclosed-window','invalid-counter'])
    assert(s.invalidReasons.some(x=>x.reason===reason));
  assert.equal(a.beginInteraction('search'),null);
  assert(!a.frame({rafMs:99}));
});

test('foreground/browser observer captures and disconnects, unsupported never masquerades as present',()=>{
  let t=22, obs;
  class Available {
    static supportedEntryTypes=['longtask'];
    constructor(fn){this.fn=fn;obs=this;}
    observe(init){assert.deepEqual(init,{type:'longtask',buffered:false});}
    disconnect(){this.closed=true;}
    takeRecords(){return [{entryType:'longtask',startTime:98,duration:60}];}
  }
  const doc={hidden:false,addEventListener(_type,fn){this.fn=fn;},
    removeEventListener(_type,fn){assert.equal(this.fn,fn);delete this.fn;}};
  const a=createTelemetry({now:()=>t});
  a.start();
  attachBrowserObservers(a,{document:doc,Observer:Available});
  const w=a.beginWindow('settle');
  t=85;
  obs.fn({getEntries:()=>[{entryType:'longtask',startTime:30,duration:52},
    {entryType:'ignored',startTime:31,duration:62}]});
  t=161;a.endWindow(w);t=165;
  const s=a.stop();
  assert.equal(s.longTaskObserver,'observed');assert.equal(s.summary.longTasks.count,2);
  assert.equal(s.summary.windows[0].intersectingLongTasks,2);
  assert(obs.closed);assert(!doc.fn);
  assert.equal(s.visibility.length,1);

  const b=createTelemetry({now:()=>t});b.start();
  attachBrowserObservers(b,{document:doc,Observer:null});
  assert.equal(b.stop().summary.longTasks.status,'unsupported');
});

test('frozen A2 actual evidence recomputes 74 / 125 and checks Back correlation',()=>{
  const r=auditA2File();
  assert.equal(r.sourceSha256,A2_SHA);
  assert.deepEqual(r.nativeSize,[2560,1600]);
  assert.equal(r.isCurrentCandidate,false);
  assert.equal(r.transfers[0].maxMs,74);
  assert.equal(r.transfers[0].spikes[0].frameIndex,2);
  assert.equal(r.transfers[1].maxMs,125);
  assert.equal(r.transfers[1].spikes[0].frameIndex,1);
  assert.equal(r.transfers[1].sourceKind,'enter');
  assert.equal(r.transfers[1].effectiveKind,'return');
  const a=JSON.parse(readFileSync(new URL('../../A2/runtime/results/performance/capture.json',import.meta.url)));
  a.events=a.events.filter(e=>e.type!=='restore');
  assert.throws(()=>analyzeA2(a),/label alone/);
});

