import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {isDeepStrictEqual} from 'node:util';
import {SCHEMA,recomputeSummary,summarizeFrames} from './telemetry.mjs';

export const A2_SHA='dea296817ed8e28b8b367ad8a089463a5190c7cba226bf5fa20012eef8cd7149';
const a2Default=new URL('../../A2/runtime/results/performance/capture.json',import.meta.url);
const finite=Number.isFinite;
const close=(a,b)=>finite(a)&&finite(b)&&Math.abs(a-b)<1e-5;
function check(condition,message){if(!condition)throw new Error(message);}

export function analyzeA2(raw) {
  check(raw?.captureComplete===true&&raw.ok===true&&Array.isArray(raw.cold?.transfers),
    'expected the complete A2 pressure/cold capture');
  const timeOrigin=raw.cold.timeOrigin;
  const moduleStart=raw.cold.marks.find(m=>m.name==='module-entry')?.atMs;
  check(finite(timeOrigin)&&finite(moduleStart)&&Array.isArray(raw.events),'A2 missing document event alignment');
  const picked=[];

  for(const t of raw.cold.transfers){
    check(t.status==='completed'&&t.trusted===true&&t.rafStamps?.length>1&&t.rafStamps.length===t.submitEndTimes?.length
      &&finite(t.inputEventAtMs) && finite(t.receivedAtMs)&&finite(t.completedAtMs)
      &&t.submitEndTimes.every((end,i)=>finite(end)&&end>=t.rafStamps[i]),'incomplete untrusted or misaligned A2 transfer');
    const r=summarizeFrames(t.rafStamps);
    check(close(t.rawRaf.maxMs,r.maxMs)&&close(t.rawRaf.p99Ms,r.p99Ms)
      &&t.rawRaf.over33_4===r.over33_4&&close(t.inputToFirstSubmitMs,t.submitEndTimes[0]-t.inputEventAtMs)
      &&close(t.firstDestinationSubmitAtMs,t.submitEndTimes.at(-1))
      &&close(t.firstDestinationRafAtMs,t.rafStamps.at(-1))
      &&close(t.inputToDestinationSubmitMs,t.firstDestinationSubmitAtMs-t.inputEventAtMs),'A2 mismatched derived metrics');
    let effectiveKind=t.kind,kindBasis='captured';
    if(t.kind==='enter'&&t.label==='galaxy-to-recorded-chart'){
      const starts=raw.events.filter(e=>e.type==='transition-start'&&e.id===t.id&&e.label===t.label
        &&finite(e.ms)&&Math.abs(moduleStart+e.ms-t.receivedAtMs)<=5);
      const restores=raw.events.filter(e=>e.type==='restore'&&e.layer==='universe'&&e.entityId===null&&e.projection==='map'
        &&finite(e.ms)&&moduleStart+e.ms>=t.receivedAtMs&&moduleStart+e.ms<=t.completedAtMs);
      check(starts.length===1&&restores.length===1&&picked.at(-1)?.label==='chart-to-3d-galaxy'
        &&t.fields?.display==='universe'&&t.fields.layer==='universe','A2 return label alone is not sufficient evidence');
      effectiveKind='return';kindBasis='exclusive-matching-transition-and-actual-universe-restore-and-destination';
    }
    const spikes=[];
    for(let i=1;i<t.rafStamps.length;i++){
      const before=t.rafStamps[i-1],after=t.rafStamps[i];
      if(after-before>33.4)spikes.push({frameIndex:i,fromRafMs:before,toRafMs:after,gapMs:after-before,
        sinceInputMs:after-t.inputEventAtMs,isDestination:after===t.firstDestinationRafAtMs,
        previousRafToSubmitEndMs:t.submitEndTimes[i-1]-before,rafToSubmitEndMs:t.submitEndTimes[i]-after});
    }
    picked.push({id:t.id,label:t.label,sourceKind:t.kind,effectiveKind,kindBasis, trusted:true,
      inputToFirstSubmitMs:t.inputToFirstSubmitMs,inputToDestinationSubmitMs:t.inputToDestinationSubmitMs,
      frameCount:r.frameCount,p99Ms:r.p99Ms,maxMs:r.maxMs,over33_4:r.over33_4,spikes});
  }
  check(picked[0]?.label==='chart-to-3d-galaxy'&&picked[1]?.effectiveKind==='return'&&close(picked[0]?.maxMs,74)
    &&close(picked[1]?.maxMs,125),'unexpected A2 baseline spike identity');
  return {schema:'cognisphere-g0-scale-historical-a2-audit-v1',isCurrentCandidate:false,
    timeOriginMs:timeOrigin,nativeSize:raw.locked?.backend?.actualSize??null,backend:raw.locked?.backend?.kind??null,
    browser:raw.chrome,hardware:raw.hardware?.[0]?.adapter??null,
    interactiveMs:raw.cold.marks.find(m=>m.name==='interactive')?.atMs??null,
    transfers:picked,interpretation:'raw intervals between submitted frames, not CPU long tasks, GPU duration or scan-out; no claim about creator-reported stutter'};
}

export function auditA2File(file=a2Default) {
  const bytes=readFileSync(file);
  const sha256=createHash('sha256').update(bytes).digest('hex');
  check(sha256===A2_SHA,'original A2 source hash does not match; do not use as the frozen baseline');
  return {...analyzeA2(JSON.parse(bytes)),sourceSha256:sha256};
}

export function auditCandidate(raw) {
  check(raw?.schema===SCHEMA&&finite(raw.stopMs)&&raw.stopMs>=raw.startMs,'candidate capture must be stopped');
  const computed=recomputeSummary(raw);
  check(isDeepStrictEqual(computed,raw.summary),'candidate summary cannot be reproduced from raw records');
  return {schema:'cognisphere-g0-scale-candidate-audit-v1',verifiedDerivedNumbers:true,
    sampleIntegrityOk:raw.sampleIntegrityOk===true,invalidReasons:raw.invalidReasons,
    summary:computed,counts:raw.counts,
    note:'Independent arithmetic only. Does not authenticate capture method, gate passage, physical scan-out, hardware use or user acceptance.'};
}

if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
  const [mode='a2',file]=process.argv.slice(2);
  try{
    if(mode==='a2')process.stdout.write(JSON.stringify(auditA2File(file),null,2)+'\n');
    else if(mode==='candidate'&&file){
      const audited=auditCandidate(JSON.parse(readFileSync(file,'utf8')));
      process.stdout.write(JSON.stringify(audited,null,2)+'\n');
      if(!audited.sampleIntegrityOk)process.exitCode=2;
    }
    else throw new Error('usage: node audit.mjs a2 [historic.json] | candidate <telemetry.json>');
  }catch(e){console.error(e.message);process.exitCode=1;}
}

