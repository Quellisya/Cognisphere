import { browserFrame, intervalSummary } from '../../A2/performance/warmup.mjs';

export const ROUTE_ID = 'a2-wet-night-city-flyover-v1';
export const ROUTE_DURATION_MS = 18000;

// [milliseconds, [east, altitude, south], [target east, altitude, south]].
// Local planet metres; runtime transforms both vectors using its normal planet
// coordinate frame and updates the production camera/world, not a test renderer.
export const ROUTE_WAYPOINTS = Object.freeze([
  [    0, [  19, 133, 412], [   4, 40, -40]],
  [ 3300, [  90, 142, 271], [  24, 43, -62]],
  [ 6900, [ 193, 155, 125], [  94, 56, -91]],
  [10700, [ 253, 150, -35], [ 130, 36,-125]],
  [14500, [  70, 149,-250], [  19, 53, -66]],
  [18000, [ -84, 171,-202], [ -19, 49, -11]]
].map(([t, p, q]) => Object.freeze([t, Object.freeze(p), Object.freeze(q)])));

function interpolate(a, b, c, d, u) {
  return b.map((v, i) => 0.5 * (2 * v + (-a[i] + c[i]) * u
    + (2 * a[i] - 5 * v + 4 * c[i] - d[i]) * u * u
    + (-a[i] + 3 * v - 3 * c[i] + d[i]) * u * u * u));
}

export function poseAt(timeMs) {
  if (!Number.isFinite(timeMs)) throw new TypeError('A2 route time must be finite');
  const t = Math.min(ROUTE_DURATION_MS, Math.max(0, timeMs));
  const k = ROUTE_WAYPOINTS.findIndex((w, i) => i > 0 && t <= w[0]);
  const b = ROUTE_WAYPOINTS[k - 1], c = ROUTE_WAYPOINTS[k];
  const a = ROUTE_WAYPOINTS[k - 2] ?? b, d = ROUTE_WAYPOINTS[k + 1] ?? c;
  const u = (t - b[0]) / (c[0] - b[0]);
  return {
    position: interpolate(a[1], b[1], c[1], d[1], u),
    target: interpolate(a[2], b[2], c[2], d[2], u)
  };
}

function copy(obj) {
  return JSON.parse(JSON.stringify(obj));
}

function effectivelyVisible(object) {
  if (!object) return false;
  for (let p = object; p; p = p.parent) if (p.visible === false) return false;
  return true;
}

// Change only the actual rain draw range and shadow participation of explicitly
// approved secondary meshes. No material, geometry resolution, near shadow flag,
// terrain, output size, DPR, lighting radiometry, or core visibility is changed.
export function createSecondaryQuality({ scene, rain, secondaryShadowCasters = [] } = {}) {
  const getRain = typeof rain === 'function' ? rain : () => rain ?? scene?.getObjectByName?.('A8: gravity-driven rain');
  const shadows = [...new Set(secondaryShadowCasters)].filter((mesh) => mesh?.isMesh && mesh.castShadow && mesh !== getRain());
  const getLadder = () => {
    const hasRain = typeof getRain()?.geometry?.setDrawRange === 'function';
    const highest = { key: 'highest', rainScale: 1, secondaryShadowsOff: false };
    const rainTier = { key: 'lite-rain', rainScale: .55, secondaryShadowsOff: false };
    const shadowTier = { key: 'lite-secondary-shadows', rainScale: hasRain ? .55 : 1, secondaryShadowsOff: true };
    return [highest, ...(hasRain ? [rainTier] : []), ...(shadows.length ? [shadowTier] : [])];
  };
  let level = 0;
  let previousRange = { rainSamples: null, rainSamplesFull: null, rainVisible: false, submittedRainForLevel: null };
  function read() {
    const levels = getLadder();
    const tier = levels[level] ?? levels[0];
    const rainReceiptForCurrentLevel = previousRange.submittedRainForLevel === level;
    return {
      level: Math.min(level, levels.length - 1), maxLevel: levels.length - 1, key: tier.key,
      ...previousRange, rainReceiptForCurrentLevel,
      rainScale: tier.rainScale,
      secondaryShadowsOff: shadows.filter((mesh) => mesh.castShadow === false).map((mesh) => mesh.name || mesh.uuid),
      activeEffects: [
        ...(rainReceiptForCurrentLevel && previousRange.rainVisible && previousRange.rainSamples < previousRange.rainSamplesFull ? ['rain-draw-count'] : []),
        ...(shadows.some((mesh) => mesh.castShadow === false) ? ['secondary-shadow-casters'] : [])
      ]
    };
  }
  function setLevel(value) {
    const levels = getLadder();
    if (!Number.isInteger(value) || value < 0 || value >= levels.length) {
      throw new RangeError('A2 quality level out of range: ' + value);
    }
    level = value;
    const information = levels[level];
    shadows.forEach((mesh) => { mesh.castShadow = !information.secondaryShadowsOff; });
    return read();
  }
  function withFrame(draw) {
    const mesh = getRain();
    const geometry = mesh?.geometry;
    const range = geometry?.drawRange;
    const oldCount = range?.count;
    const oldStart = range?.start;
    const visible = effectivelyVisible(mesh);
    if (!range || !visible || typeof geometry.setDrawRange !== 'function') {
      previousRange = { rainSamples: visible ? null : 0, rainSamplesFull: visible ? null : 0, rainVisible: visible, submittedRainForLevel: level };
      return draw();
    }
    const maxVertices = geometry.index?.count ?? geometry.attributes?.position?.count;
    const available = Number.isFinite(maxVertices) ? Math.max(0, maxVertices - oldStart) : oldCount;
    const full = Math.floor(Math.min(oldCount, available) / 2);
    if (!Number.isFinite(full) || full < 0) throw new Error('A2 observed invalid rain geometry count');
    const scale = (getLadder()[level] ?? getLadder()[0]).rainScale;
    const drawn = full ? Math.max(1, Math.floor(full * scale)) : 0;
    previousRange = { rainSamples: drawn, rainSamplesFull: full, rainVisible: visible, submittedRainForLevel: level };
    if (drawn === full) return draw();
    geometry.setDrawRange(oldStart, drawn * 2);
    try { return draw(); }
    finally { geometry.setDrawRange(oldStart, oldCount); }
  }
  return { read, setLevel, withFrame };
}

export const QUALITY_POLICY = Object.freeze({
  minimumDwellMs: 1000, maxWindowFrames: 32, minimumWindowFrames: 8,
  triggerP95MsAbove: 36, triggerOver33_4Fraction: .25
});

function qualityTrigger(window) {
  if (window.length < QUALITY_POLICY.minimumWindowFrames) return null;
  const sorted = window.slice().sort((a, b) => a - b);
  const p95 = sorted[Math.ceil(.95 * sorted.length) - 1];
  const slow = sorted.filter((v) => v > 33.4).length / sorted.length;
  return p95 > QUALITY_POLICY.triggerP95MsAbove && slow >= QUALITY_POLICY.triggerOver33_4Fraction
    ? { sampleCount: window.length, p95Ms: p95, fractionOver33_4: slow } : null;
}

/**
 * Actual rAF probe. Caller pauses the ordinary loop and any extra scene/control
 * animation, fixes weather/day/asset/load at the requested fixture, and makes
 * drawAt() perform normal update+display-canvas submission synchronously.
 * There are no screenshot/capture calls, simulated timer stamps, interval
 * clamps, throttling, storage, or GPU drains inside the timed part.
 */
export function createRouteProbe({
  drawAt, readQuality, applyQuality, readBackend, readFixture, readObservation, route,
  finish = async () => {}, onState = () => {},
  nextFrame = browserFrame, clock = () => performance.now(),
  isVisible = () => !globalThis.document?.hidden
}) {
  const methods = [drawAt, readQuality, applyQuality, readBackend, readFixture,route?.poseAt];
  if (methods.some((fn) => typeof fn !== 'function')) throw new TypeError('A2 route requires draw, hardware, quality and stable fixture callbacks');
  let active = false, abortReason = null;
  function assertActive() {
    if (abortReason) throw new Error(abortReason);
    if (!isVisible()) throw new Error('A2 route page is not in the foreground');
  }
  function stage(name, fields = {}) {
    onState({ stage: name, atMs: clock(), ...fields });
  }
  function draw(params) {
    const returnValue = drawAt(params);
    if (returnValue && typeof returnValue.then === 'function') throw new TypeError('A2 drawAt must submit synchronously on the timed rAF');
  }
  async function run(mode) {
    if (mode !== 'locked' && mode !== 'adaptive') throw new RangeError('A2 route mode must be locked or adaptive');
    if (active) throw new Error('A2 route already active');
    if (!isVisible()) throw new Error('A2 route cannot start in a hidden document');
    active = true;
    abortReason = null;
    let previousQuality;
    const frames = [], qualityTransitions = [], observations = [];
    let fixture, fixtureAfter, backend, backendAfter, warm, gpuDrainMs, qualityAtStart, qualityAtEnd, error = null;
    let startStamp = null, previousStamp = null, lastChange = 0, level = 0, observationAt = 0;
    const window = [];
    try {
      previousQuality = readQuality().level;
      applyQuality(0);
      stage('warm-draw', { mode });
      const warmStart = clock();
      const warmStamp = await nextFrame();
      assertActive();
      draw({ pose: route.poseAt(0), timeSec: 0, dtSec: 0, level, warmup: true, rafStamp: warmStamp });
      const warmSubmitted = clock();
      await finish();
      const warmEnd = clock();
      assertActive();
      warm = { totalMs: warmEnd - warmStart, submitCompletedAtMs: warmSubmitted, drainMs: warmEnd - warmSubmitted };
      backend = copy(readBackend());
      fixture = copy(readFixture());
      qualityAtStart = copy(readQuality());
      stage('timing', { mode, route: route.id });
      do {
        const stamp = await nextFrame();
        assertActive();
        if (!Number.isFinite(stamp) || (previousStamp !== null && stamp <= previousStamp)) {
          throw new Error('A2 route did not get strictly increasing native timestamps');
        }
        if (startStamp === null) startStamp = stamp;
        const gap = previousStamp === null ? 0 : stamp - previousStamp;
        const elapsed = stamp - startStamp;
        const timeMs = Math.min(elapsed, route.durationMs);
        previousStamp = stamp;
        if (gap) {
          window.push(gap);
          if (window.length > QUALITY_POLICY.maxWindowFrames) window.shift();
        }
        let transition;
        if (mode === 'adaptive' && level < qualityAtStart.maxLevel && elapsed - lastChange >= QUALITY_POLICY.minimumDwellMs) {
          const trigger = qualityTrigger(window);
          if (trigger) {
            const before = copy(readQuality());
            if (level < before.maxLevel) {
              const from = level;
              level++;
              applyQuality(level);
              transition = { from, to: level, atRafMs: stamp, elapsedMs: elapsed, frameIndex: frames.length, trigger, before };
              window.length = 0;
              lastChange = elapsed;
            }
          }
        }
        const drawStart = clock();
        draw({ pose: route.poseAt(timeMs), timeSec: timeMs / 1000, dtSec: gap / 1000, level, warmup: false, rafStamp: stamp });
        const drawEnd = clock();
        frames.push({ rafMs: stamp, elapsedMs: elapsed, poseTimeMs: timeMs, drawStartMs: drawStart, drawEndMs: drawEnd, level });
        if (typeof readObservation === 'function' && timeMs >= observationAt) {
          observations.push({ frameIndex: frames.length - 1, atRafMs: stamp, poseTimeMs: timeMs, data: copy(readObservation()) });
          observationAt = Math.floor(timeMs / 1000) * 1000 + 1000;
        }
        if (transition) {
          transition.after = copy(readQuality());
          qualityTransitions.push(transition);
        }
        if (frames.length > 8192) throw new Error('A2 route sampler exceeded limit');
      } while (previousStamp - startStamp < route.durationMs);
      const drainStart = clock();
      await finish();
      gpuDrainMs = clock() - drainStart;
      assertActive();
      qualityAtEnd = copy(readQuality());
      backendAfter = copy(readBackend());
      fixtureAfter = copy(readFixture());
    } catch (failure) {
      error = String(failure?.message ?? failure);
    } finally {
      try { if (previousQuality !== undefined) applyQuality(previousQuality); }
      catch (failure) { error ??= 'A2 quality restore failed: ' + String(failure?.message ?? failure); }
      active = false;
    }
    const stamps = frames.map((frame) => frame.rafMs);
    const stats = intervalSummary(stamps);
    const result = {
      schema: 'cognisphere-g0-scale-route-v1', mode, route: { id: route.id, durationMs: route.durationMs, waypoints: route.waypoints },
      error, backend, backendAfter, fixture, fixtureAfter, warm, gpuDrainMs, qualityAtStart, qualityAtEnd,
      qualityPolicy: QUALITY_POLICY, qualityTransitions, observations, frames, stats
    };
    stage(error ? 'aborted' : 'complete', { mode, error, stats, qualityTransitions });
    return result;
  }
  return { get active() { return active; }, run, abort(reason = 'A2 route cancelled') { if (active) abortReason = String(reason); } };
}


/**
 * Stable inventory of the given protected scene roots, sampled outside timing.
 * Object IDs are included to detect swaps within the same native session, so
 * do not compare their digest across independent page profiles. Camera-driven
 * visibility and material animation values are intentionally not included.
 */
export function snapshotProtectedRender({ roots, renderer } = {}) {
  if (!roots || !renderer) throw new TypeError('A2 protected inventory needs live render objects');
  const geometrySignature = (geometry) => geometry ? {
    id: geometry.uuid ?? geometry.id, index: geometry.index?.count ?? 0,
    attributes: Object.fromEntries(Object.keys(geometry.attributes ?? {}).sort().map((key) => {
      const attribute = geometry.attributes[key];
      return [key, [attribute.count, attribute.itemSize, attribute.normalized]];
    }))
  } : null;
  const textureProperties = ['map','normalMap','aoMap','metalnessMap','roughnessMap','emissiveMap','envMap',
    'alphaMap','bumpMap','clearcoatMap','clearcoatNormalMap','transmissionMap'];
  function materialSignature(material) {
    return material ? {
      id: material.uuid ?? material.id, type: material.type,
      pbr: !!(material.isMeshStandardMaterial || material.isMeshPhysicalMaterial),
      textureBindings: textureProperties.filter((key) => !!material[key]).map((key) => [key, material[key].uuid ?? material[key].id])
    } : null;
  }
  function inventoryFingerprint(rows) {
    // Non-cryptographic local consistency fingerprint, not an asset authenticity proof.
    let value = 0x811c9dc5;
    for (const char of JSON.stringify(rows)) {
      value ^= char.codePointAt(0);
      value = Math.imul(value, 0x01000193) >>> 0;
    }
    return value.toString(16).padStart(8, '0');
  }
  const groups = {};
  for (const key of Object.keys(roots).sort()) {
    const root = roots[key], rows = [];
    if (typeof root?.traverse !== 'function') throw new TypeError('A2 protected root not in actual scene: ' + key);
    root.traverse((object) => {
      if (!object.isMesh) return;
      const materials = (Array.isArray(object.material) ? object.material : [object.material]).map(materialSignature);
      rows.push({ name: object.name, id: object.uuid ?? object.id,
        castShadow: object.castShadow === true, receiveShadow: object.receiveShadow === true,
        geometry: geometrySignature(object.geometry), materials, instances: object.isInstancedMesh ? object.count : null
      });
    });
    rows.sort((a, b) => String(a.id).localeCompare(String(b.id), 'en'));
    groups[key] = {
      meshes: rows.length, pbrMeshes: rows.filter((row) => row.materials.some((material) => material?.pbr)).length,
      meshTextureBindings: rows.reduce((count, row) => count + row.materials.reduce((n, m) => n + (m?.textureBindings.length ?? 0), 0), 0),
      vertices: rows.reduce((count, row) => count + (row.geometry?.attributes.position?.[0] ?? 0), 0),
      indices: rows.reduce((count, row) => count + (row.geometry?.index ?? 0), 0),
      castsShadow: rows.filter((row) => row.castShadow).length,
      fingerprint: inventoryFingerprint(rows)
    };
  }
  return {
    renderer: { pixelRatio: renderer.getPixelRatio?.() ?? null,
      shadowMapEnabled: renderer.shadowMap?.enabled === true, shadowType: renderer.shadowMap?.type ?? null },
    groups
  };
}


export function makeScaleRoute(record,sample){
 const {x,z}=record.plot,duration=18000,routeId='g0-scale-dense-rain-night-v1';
 const point=(ms)=>{
  const t=Math.min(duration,Math.max(0,ms))/duration,a=.20+Math.PI*2*t;
  // Full elliptic sweep around the selected, genuinely generated district.
  const px=x+105*Math.cos(a),pz=z+83*Math.sin(a),
   y=sample(px,pz).height+43+5*Math.sin(2*a);
  return {position:[px,y,pz],target:[x+18*Math.sin(a),sample(x,z).height+4,z+14*Math.cos(a)]};
 };
 const times=[0,3000,6000,9000,12000,15000,duration];
 return {id:routeId,durationMs:duration,waypoints:times.map(ms=>[ms,point(ms).position,point(ms).target]),poseAt:point};
}