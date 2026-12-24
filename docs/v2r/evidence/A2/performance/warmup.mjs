/**
 * A2 instrumentation for the actual app entry canvas, not a hidden rendering path.
 * Clock: performance.now() (ms relative to this document's navigation time origin).
 * requestAnimationFrame (rAF) is a scheduler/presentation opportunity, not a
 * guarantee of native scan-out. CPU submit and explicit GPU drain are named as such.
 */
function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

export function intervalSummary(stamps, start = stamps[0]) {
  if (stamps.some((v, i) => !Number.isFinite(v) || (i > 0 && v <= stamps[i - 1]))) {
    throw new Error('A2 rAF stamps must be finite and strictly increasing');
  }
  const gaps = stamps.slice(1).map((v, i) => v - stamps[i]);
  const sorted = gaps.slice().sort((a, b) => a - b);
  const p = (fraction) => sorted.length ? sorted[Math.ceil(fraction * sorted.length) - 1] : null;
  const end = stamps.at(-1);
  if (stamps.length && (!Number.isFinite(start) || start > stamps[0])) {
    throw new Error('A2 full-second window exceeds the observed beginning');
  }
  const fullSeconds = end === undefined ? 0 : Math.floor((end - start) / 1000);
  const perFullSecond = Array(fullSeconds).fill(0);
  for (const stamp of stamps) {
    const bin = Math.ceil((stamp - start) / 1000) - 1;
    if (bin >= 0 && bin < fullSeconds) perFullSecond[bin]++;
  }
  const over33_4 = gaps.filter((d) => d > 33.4).length;
  return {
    frameCount: stamps.length, intervalCount: gaps.length,
    elapsedMs: stamps.length ? end - start : 0,
    meanFps: gaps.length ? gaps.length * 1000 / (end - stamps[0]) : null,
    p50Ms: p(.50), p95Ms: p(.95), p99Ms: p(.99), maxMs: p(1),
    over33_4, fractionOver33_4: gaps.length ? over33_4 / gaps.length : null,
    fullSeconds, perFullSecond, minimumFullSecondFps: fullSeconds ? Math.min(...perFullSecond) : null
  };
}

export function createStartupTrace({
  clock = () => performance.now(),
  timeOrigin = Number.isFinite(globalThis.performance?.timeOrigin) ? performance.timeOrigin : null,
  navigationEntry = () => globalThis.performance?.getEntriesByType?.('navigation')?.[0],
  scheduleFrame = (fn) => requestAnimationFrame(fn),
  cancelFrame = (id) => cancelAnimationFrame(id)
} = {}) {
  const marks = [], transfers = [], loadingRafStamps = [];
  const active = new Map();
  let observeId = null, observing = false;
  function onLoadingFrame(stamp) {
    if (!observing) return;
    if (Number.isFinite(stamp) && (!loadingRafStamps.length || stamp > loadingRafStamps.at(-1))) {
      loadingRafStamps.push(stamp);
    }
    if (loadingRafStamps.length >= 8192) {
      stopObservingFrames();
      mark('loading-raf-observer-limit');
    } else observeId = scheduleFrame(onLoadingFrame);
  }
  function startObservingFrames() {
    if (observing || loadingRafStamps.length) return false;
    observing = true;
    mark('loading-raf-observer-start');
    observeId = scheduleFrame(onLoadingFrame);
    return true;
  }
  function stopObservingFrames() {
    if (!observing) return false;
    observing = false;
    if (observeId !== null) cancelFrame(observeId);
    observeId = null;
    mark('loading-raf-observer-end');
    return true;
  }
  function readClock() {
    const t = clock();
    if (!Number.isFinite(t) || t < 0) throw new Error('A2 requires the monotonic document clock');
    return t;
  }
  function mark(name, fields = {}) {
    const entry = { ...clone(fields), name: String(name), atMs: readClock() };
    marks.push(entry);
    return entry.atMs;
  }
  function beginTransfer(id, label, { trusted = null, kind = null, inputEventTime = null } = {}) {
    if (!id || transfers.some((record) => record.id === id)) throw new Error('A2 transfer ID must be unique');
    const receivedAtMs = readClock();
    const inputEventAtMs = Number.isFinite(inputEventTime) && inputEventTime >= 0 && inputEventTime <= receivedAtMs
      ? inputEventTime : null;
    const record = { id, label, kind, trusted: trusted === true, receivedAtMs, inputEventAtMs, rafStamps: [], submitEndTimes: [] };
    transfers.push(record);
    active.set(id, record);
    return receivedAtMs;
  }
  function transferFrame(id, rafStamp, fields = {}) {
    const record = active.get(id);
    if (!record) return false;
    if (!Number.isFinite(rafStamp) || (record.rafStamps.length && record.rafStamps.at(-1) >= rafStamp)) {
      throw new Error('A2 transfer frame must use the genuine raw rAF timestamp');
    }
    const now = readClock();
    record.rafStamps.push(rafStamp);
    record.submitEndTimes.push(now);
    if (record.rafStamps.length === 1) {
      record.firstRafAtMs = rafStamp;
      record.firstSubmitAtMs = now;
    }
    if (fields.destination === true && record.firstDestinationSubmitAtMs === undefined) {
      record.firstDestinationRafAtMs = rafStamp;
      record.firstDestinationSubmitAtMs = now;
    }
    return true;
  }
  function endTransfer(id, { status = 'completed', fields = {} } = {}) {
    const record = active.get(id);
    if (!record) return null;
    active.delete(id);
    record.completedAtMs = readClock();
    record.status = status;
    record.fields = clone(fields);
    return transferView(record);
  }
  function transferView(record) {
    const start = record.inputEventAtMs ?? record.receivedAtMs;
    const first = record.firstSubmitAtMs ?? null;
    const firstDestination = record.firstDestinationSubmitAtMs ?? null;
    return {
      ...record, status: record.status ?? 'pending',
      inputToTransferAcceptedMs: record.inputEventAtMs !== null ? record.receivedAtMs - record.inputEventAtMs : null,
      inputToFirstSubmitMs: first !== null ? first - start : null,
      inputToDestinationSubmitMs: firstDestination !== null ? firstDestination - start : null,
      inputToEndMs: record.completedAtMs !== undefined ? record.completedAtMs - start : null,
      rawRaf: intervalSummary(record.rafStamps)
    };
  }
  function snapshot() {
    const nav = navigationEntry();
    return clone({
      schema: 'cognisphere-a2-cold-v1',
      timeOrigin,
      navigation: nav ? {
        startTime: nav.startTime, type: nav.type,
        domContentLoadedEventEnd: nav.domContentLoadedEventEnd,
        responseStart: nav.responseStart, loadEventEnd: nav.loadEventEnd
      } : null,
      marks,
      loadingRaf: { stamps: loadingRafStamps, stats: intervalSummary(loadingRafStamps), observing },
      transfers: transfers.map(transferView)
    });
  }
  mark('instrumentation-entry');
  return { mark, startObservingFrames, stopObservingFrames, beginTransfer, transferFrame, endTransfer, snapshot };
}

export const browserFrame = () => new Promise((resolve) => requestAnimationFrame(resolve));

function assertNotAborted(signal) {
  if (signal?.aborted) throw signal.reason ?? new Error('A2 warmup aborted');
}

/**
 * Each plan supplies the exact scene/camera as used by normal rendering; prepare()
 * may temporarily mount a galaxy in the real atlas scene and returns its rollback.
 * Run behind visible status, before enabling input. Distinguish compilation cost,
 * first submission, and completion; no hidden readiness shortcut.
 */
export async function warmScenes({
  gpu, plans, trace = createStartupTrace(), onProgress = () => {}, signal,
  draw = true, nextFrame = browserFrame, clock = () => performance.now()
}) {
  if (!gpu || !Array.isArray(plans) || !plans.length) throw new TypeError('A2 GPU and warmup scene plans are required');
  if (draw && (typeof gpu.draw !== 'function' || typeof gpu.finish !== 'function')) {
    throw new TypeError('A2 warmup requires actual draw and drain');
  }
  const ids = plans.map((plan) => plan.id);
  if (ids.some((id) => !id) || new Set(ids).size !== ids.length) throw new Error('A2 warmup plan IDs must be unique');
  const begunAtMs = trace.mark('warmup-start', { planned: ids });
  const results = [];
  for (let i = 0; i < plans.length; i++) {
    const plan = plans[i];
    let restore;
    const emit = (stage) => onProgress({ stage, id: plan.id, index: i, count: plans.length, complete: results.length });
    try {
      assertNotAborted(signal);
      emit('preparing');
      await nextFrame();
      assertNotAborted(signal);
      restore = await plan.prepare?.();
      assertNotAborted(signal);
      const scene = typeof plan.scene === 'function' ? plan.scene() : plan.scene;
      const camera = typeof plan.camera === 'function' ? plan.camera() : plan.camera;
      if (!scene || !camera) throw new Error('A2 warmup plan missing its actual scene/camera: ' + plan.id);
      scene.updateMatrixWorld?.(true);
      camera.updateMatrixWorld?.(true);
      const compileSupported = typeof gpu.renderer?.compileAsync === 'function';
      const result = { id: plan.id, compileSupported, compileMs: null, drawSubmitMs: null, gpuDrainMs: null };
      if (compileSupported) {
        emit('compiling');
        await nextFrame();
        assertNotAborted(signal);
        const start = clock();
        await gpu.renderer.compileAsync(scene, camera);
        result.compileMs = clock() - start;
      }
      if (draw) {
        emit('first-draw');
        await nextFrame();
        assertNotAborted(signal);
        const start = clock();
        gpu.draw(scene, camera);
        const afterSubmit = clock();
        result.drawSubmitMs = afterSubmit - start;
        await gpu.finish();
        result.gpuDrainMs = clock() - afterSubmit;
      }
      assertNotAborted(signal);
      results.push(result);
      trace.mark('warmup-stage-complete', result);
      emit('complete');
    } catch (error) {
      trace.mark('warmup-failure', { id: plan.id, detail: String(error?.message ?? error) });
      throw error;
    } finally {
      if (typeof restore === 'function') await restore();
    }
  }
  const finishedAtMs = trace.mark('warmup-complete', { initialDraws: draw, planCount: results.length });
  return { elapsedMs: finishedAtMs - begunAtMs, begunAtMs, finishedAtMs, results };
}

