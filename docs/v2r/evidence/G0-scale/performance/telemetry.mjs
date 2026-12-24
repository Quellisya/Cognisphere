/** Offline, opt-in G0 scale capture. No own animation loop, I/O, storage, or GPU synchronization. */
export const SCHEMA = 'cognisphere-g0-scale-telemetry-v1';
const KINDS = new Set(['enter-galaxy','return-universe','enter-planet','return-galaxy',
  'cross-district','locate-building','open-knowledge','start-review','next-review','return-exploration','search']);
const MILESTONES = new Set(['input','dom-ready','first-submit','destination-submit','complete']);
const COUNT_KEYS = ['logicalKnowledge','recipeCount','assembledBuildings','visibleBuildings','aggregatedBuildings',
  'aggregateProxies','queuedBuilds','residentDistricts','drawCalls','triangles','textures','geometries','indexRecords'];
const SOLID_STATUSES = new Set(['unsupported','error','observed','not-attached']);
const n = x => typeof x === 'number' && Number.isFinite(x) && x >= 0;
const nn = x => n(x) && Number.isSafeInteger(x);
const label = x => typeof x === 'string' && /^[a-zA-Z0-9_.:/-]{1,64}$/.test(x) ? x : null;
const clone = x => JSON.parse(JSON.stringify(x));
const percentile = (a, p) => a.length ? a[Math.ceil(a.length * p) - 1] : null;

export function summarizeDurations(samples) {
  if (!samples.every(n)) throw new TypeError('durations must be finite nonnegative numbers');
  const a = samples.slice().sort((x,y) => x-y);
  return {count:a.length,p50Ms:percentile(a,.5),p95Ms:percentile(a,.95),p99Ms:percentile(a,.99),maxMs:percentile(a,1)};
}

/**
 * Timestamps are the raw callbacks of frames with a draw submission, not
 * physical scan-out, GPU execution duration, or delivery guarantees.
 * Complete-second counts use (start,+1s], then (+1s,+2s], etc. Empty seconds count.
 */
export function summarizeFrames(frames) {
  const stamps = frames.map(f => typeof f === 'number' ? f : f.rafMs);
  if (stamps.some((v,i) => !n(v) || i && v <= stamps[i-1])) throw new TypeError('frame timestamps must strictly increase');
  const gaps = stamps.slice(1).map((v,i) => v - stamps[i]);
  const elapsedMs = stamps.length ? stamps.at(-1) - stamps[0] : 0;
  const fullSeconds = Math.floor(elapsedMs/1000);
  if (fullSeconds > 7200) throw new RangeError('capture interval exceeds two hours');
  const perFullSecond = Array(fullSeconds).fill(0);
  for (let i=1; i<stamps.length; i++) {
    const bin = Math.ceil((stamps[i]-stamps[0])/1000)-1;
    if (bin>=0 && bin<fullSeconds) perFullSecond[bin]++;
  }
  const over16_7 = gaps.filter(v=>v>16.7).length;
  const over33_4 = gaps.filter(v=>v>33.4).length;
  const over50 = gaps.filter(v=>v>50).length;
  const work = frames.flatMap(f => f && n(f.submitStartMs) && n(f.submitEndMs) && f.submitEndMs>=f.submitStartMs
    ? [f.submitEndMs-f.submitStartMs] : []);
  const {count:intervalCount,...times} = summarizeDurations(gaps);
  return {frameCount:stamps.length,intervalCount,elapsedMs,...times,
    meanSubmittedFps:gaps.length?gaps.length*1000/elapsedMs:null,
    fullSeconds,perFullSecond,minimumFullSecondFps:fullSeconds?Math.min(...perFullSecond):null,
    over16_7,over33_4,over50,fractionOver33_4:gaps.length?over33_4/gaps.length:null,
    cpuSubmit:summarizeDurations(work)};
}

function oneInteraction(record) {
  const first = record.eventAtMs ?? record.receivedAtMs;
  const spans = record.marks;
  const from = key => Object.hasOwn(spans,key) ? spans[key]-first : null;
  return {id:record.id,kind:record.kind,status:record.status, trusted:record.trusted,
    eventToHandlerMs:record.eventAtMs===null?null:record.receivedAtMs-record.eventAtMs,
    inputToDomReadyMs:from('dom-ready'), inputToFirstSubmitMs:from('first-submit'),
    inputToDestinationSubmitMs:from('destination-submit'), inputToCompleteMs:from('complete')};
}

export function recomputeSummary(raw) {
  const windows = raw.windows.map(w => {
    const first = w.startFrameIndex, last = w.endFrameIndex ?? raw.frames.length;
    if (!nn(first) || !nn(last) || first>last || last>raw.frames.length) throw new TypeError('invalid timing window');
    return {id:w.id,phase:w.phase,firstFrameIndex:first,endFrameIndex:last,
      complete:w.endFrameIndex!==null,
      frames:summarizeFrames(raw.frames.slice(first,last)),
      intersectingLongTasks:raw.longTasks.filter(a => a.startMs+a.durationMs>w.startMs
        && a.startMs<(w.endMs??raw.stopMs??Infinity)).length};
  });
  const interactions=raw.interactions.map(oneInteraction);
  const interactionGroups=Object.create(null);
  for(const row of interactions) {
    const group=interactionGroups[row.kind]??={completedTrusted:0,untrusted:0,cancelled:0,incomplete:0,
      eventToHandlerMs:[],inputToDomReadyMs:[],inputToFirstSubmitMs:[],inputToDestinationSubmitMs:[],inputToCompleteMs:[]};
    if(!row.trusted)group.untrusted++;
    if(row.status==='cancelled')group.cancelled++;
    else if(row.status!=='complete')group.incomplete++;
    else if(row.trusted) {
      group.completedTrusted++;
      for(const metric of ['eventToHandlerMs','inputToDomReadyMs','inputToFirstSubmitMs','inputToDestinationSubmitMs','inputToCompleteMs'])
        if(n(row[metric]))group[metric].push(row[metric]);
    }
  }
  for(const group of Object.values(interactionGroups)) {
    for(const metric of ['eventToHandlerMs','inputToDomReadyMs','inputToFirstSubmitMs','inputToDestinationSubmitMs','inputToCompleteMs'])
      group[metric]=summarizeDurations(group[metric]);
  }
  return {frames:summarizeFrames(raw.frames),windows,
    longTasks:{status:raw.longTaskObserver,...summarizeDurations(raw.longTasks.map(a=>a.durationMs))},
    interactions,interactionGroups:Object.fromEntries(Object.entries(interactionGroups))};
}

/**
 * One bounded controlled sample. Call frame() after the real drawing path;
 * metadata is limited to synthetic fixture identifiers and numeric counters.
 * Capture outside all real personal stores. now() needn't be called per frame
 * if the caller already supplied profiling timestamps around submission.
 */
export function createTelemetry({
  now = () => performance.now(),
  timeOrigin = globalThis.performance?.timeOrigin ?? null,
  maxFrames = 20000,maxInteractions = 2048,maxAux = 4096
}={}) {
  if (![maxFrames,maxInteractions,maxAux].every(x => nn(x) && x>0) || maxFrames>200000 || maxAux>20000 || maxInteractions>20000)
    throw new RangeError('invalid bounded capture limits');
  let raw=null, sequence=0, activeWindow=null, pending = new Map(), invalid = new Map();
  let stoppedObservation=null;
  const active = () => !!raw && raw.stopMs===null;
  function flag(code) {
    if (raw) invalid.set(code,(invalid.get(code)??0)+1);
    return false;
  }
  function clock() {
    const t=now();
    if(!n(t)) throw new Error('capture expects the nonnegative document clock');
    return t;
  }
  function append(rows,row,max,code) {
    if(rows.length>=max) return flag(code);
    rows.push(row);
    return true;
  }
  function start(meta={}) {
    if(active()) throw new Error('capture already active');
    raw={schema:SCHEMA,timeOriginMs:n(timeOrigin)?timeOrigin:null,startMs:clock(),stopMs:null,
      fixture:label(meta.fixture), mode:label(meta.mode),backend:label(meta.backend),quality:label(meta.quality),
      nativeSize:Array.isArray(meta.nativeSize)&&meta.nativeSize.length===2&&meta.nativeSize.every(v=>nn(v)&&v>0)?[...meta.nativeSize]:null,
      frames:[],windows:[],interactions:[],longTasks:[],counts:[],checkpoints:[],visibility:[],
      longTaskObserver:'not-attached'};
    sequence=0;activeWindow=null;pending=new Map();invalid=new Map();
    return raw.startMs;
  }
  function frame({rafMs,submitStartMs=null,submitEndMs=null,phase=null}={}) {
    if(!active()) return false;
    const last=raw.frames.at(-1);
    if(!n(rafMs) || last && rafMs<=last.rafMs || rafMs-raw.startMs>7200000)
      return flag('invalid-raf-stamp');
    if((submitStartMs!==null || submitEndMs!==null) && (!n(submitStartMs)||!n(submitEndMs)||submitEndMs<submitStartMs))
      return flag('invalid-submit-span');
    return append(raw.frames,{rafMs,submitStartMs,submitEndMs,phase:label(phase)},maxFrames,'frame-limit');
  }
  function beginWindow(phase) {
    if(!active()) return null;
    if(activeWindow || !label(phase)) return flag('invalid-window') || null;
    const entry={id:++sequence,phase,startMs:clock(),endMs:null,startFrameIndex:raw.frames.length,endFrameIndex:null};
    if(!append(raw.windows,entry,maxAux,'window-limit')) return null;
    activeWindow=entry;
    return entry.id;
  }
  function endWindow(id) {
    if(!active()||!activeWindow||activeWindow.id!==id) return false;
    activeWindow.endMs=clock();activeWindow.endFrameIndex=raw.frames.length;activeWindow=null;
    return true;
  }
  function beginInteraction(kind,event=null) {
    if(!active())return null;
    if(!KINDS.has(kind)) return flag('unknown-interaction-kind') || null;
    const receivedAtMs=clock();
    const eventAtMs=n(event?.timeStamp)&&event.timeStamp<=receivedAtMs?event.timeStamp:null;
    const trusted=event?.isTrusted===true;
    const record={id:++sequence,kind,receivedAtMs,eventAtMs,trusted,status:'pending',marks:{}};
    if(!append(raw.interactions,record,maxInteractions,'interaction-limit')) return null;
    pending.set(record.id,record);
    return record.id;
  }
  function markInteraction(id,key,atMs) {
    if(!active())return false;
    const record=pending.get(id);
    if(!record || !MILESTONES.has(key) || Object.hasOwn(record.marks,key)) return false;
    const t=atMs===undefined?clock():atMs;
    const prev=Object.values(record.marks).at(-1)??record.receivedAtMs;
    if(!n(t)||t<prev) return flag('invalid-interaction-time');
    record.marks[key]=t;
    if(key==='complete'){record.status='complete';pending.delete(id);}
    return true;
  }
  function cancelInteraction(id) {
    const record=pending.get(id);
    if(!active()||!record)return false;
    record.status='cancelled';pending.delete(id);return true;
  }
  function observeCounts(values={},phase=null) {
    if(!active())return false;
    const data={atMs:clock(),phase:label(phase)};
    for(const key of COUNT_KEYS){
      if(values[key]===undefined || values[key]===null) continue;
      if(!nn(values[key]))return flag('invalid-counter');
      data[key]=values[key];
    }
    if(Object.keys(data).length===2)return false;
    return append(raw.counts,data,maxAux,'count-limit');
  }
  function checkpoint(name,{durationMs=null}={}) {
    if(!active() || !label(name))return false;
    if(durationMs!==null&&!n(durationMs))return flag('invalid-checkpoint-duration');
    return append(raw.checkpoints,{name,atMs:clock(),durationMs},maxAux,'checkpoint-limit');
  }
  function setLongTaskObserver(status) {
    if(active()&&SOLID_STATUSES.has(status)) raw.longTaskObserver=status;
  }
  function observeLongTask({startTime,duration}={}) {
    if(!active() || !n(startTime) || !n(duration) || startTime+duration<=raw.startMs)return false;
    return append(raw.longTasks,{startMs:startTime,durationMs:duration},maxAux,'long-task-limit');
  }
  function setVisibility(hidden) {
    if(!active())return false;
    if(hidden)flag('hidden-document');
    return append(raw.visibility,{atMs:clock(),hidden:hidden===true},maxAux,'visibility-limit');
  }
  function snapshot() {
    if(!raw)return null;
    const result=clone({...raw,invalidReasons:[...invalid].map(([reason,count])=>({reason,count})),
      sampleIntegrityOk:invalid.size===0});
    result.summary=recomputeSummary(result);
    return result;
  }
  function stop() {
    if(active()){
      if(stoppedObservation)stoppedObservation();
      if(activeWindow)flag('unclosed-window');
      raw.stopMs=clock();
      for(const record of pending.values())record.status='incomplete';
      pending.clear();
    }
    return snapshot();
  }
  const onStop = fn => {stoppedObservation=fn;};
  return {start,frame,beginWindow,endWindow,beginInteraction,markInteraction,cancelInteraction,
    observeCounts,checkpoint,setLongTaskObserver,observeLongTask,setVisibility,snapshot,stop,onStop};
}

/** Attach after start(); remove on stop. A missing browser API is not zero long tasks. */
export function attachBrowserObservers(capture,{
  document=globalThis.document, Observer=globalThis.PerformanceObserver
}={}) {
  let observer=null, detached=false;
  const input = () => capture.setVisibility(document.hidden===true);
  if(document){input();document.addEventListener('visibilitychange',input);}
  const deliver = entries => {for(const entry of entries) if(entry.entryType==='longtask')capture.observeLongTask(entry);};
  if(!Observer || !Observer.supportedEntryTypes?.includes('longtask')){
    capture.setLongTaskObserver('unsupported');
  }else{
    try{
      observer=new Observer(list=>deliver(list.getEntries()));
      observer.observe({type:'longtask',buffered:false});
      capture.setLongTaskObserver('observed');
    }catch(_error){observer=null;capture.setLongTaskObserver('error');}
  }
  const detach=()=>{
    if(detached)return;
    detached=true;
    try{if(observer)deliver(observer.takeRecords());}
    catch(_error){capture.setLongTaskObserver('error');}
    finally{observer?.disconnect();document?.removeEventListener('visibilitychange',input);}
  };
  capture.onStop(detach);
  return detach;
}

