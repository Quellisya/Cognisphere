import assert from 'node:assert/strict';
import test from 'node:test';
import { createStartupTrace, intervalSummary, warmScenes } from './warmup.mjs';
import { createRouteProbe, poseAt, ROUTE_DURATION_MS, ROUTE_WAYPOINTS,
  createSecondaryQuality, snapshotProtectedRender } from './benchmark.mjs';
import { sampleTerrain } from '../../A8/terrain/terrain.mjs';
import { planetLocal, planetPoint } from '../../A8/runtime/world.mjs';

test('raw adjacent stamps include misses, strict 33.4 threshold, empty bins and extrema', () => {
  assert.throws(() => intervalSummary([1, 2, 2]), /strictly/);
  const t = [0, 33.4, 67.5, 300, 1800, 3500];
  const m = intervalSummary(t);
  assert.equal(m.intervalCount, 5);
  assert.equal(m.maxMs, 1700);
  assert.equal(m.p95Ms, 1700);
  assert.equal(m.over33_4, 4);
  assert.deepEqual(m.perFullSecond, [3, 1, 0]);
  assert.equal(m.minimumFullSecondFps, 0);
  assert.equal(intervalSummary([]).meanFps, null);
  assert.deepEqual(intervalSummary([0, 1000, 2000]).perFullSecond, [1,1]);
});

test('cold trace retains document-relative stamps and trusted first destination', () => {
  let n = 0, nextFrame = null, seq = 0, cancelled = false;
  const trace = createStartupTrace({
    clock: () => n, timeOrigin: 1770713912000,
    navigationEntry: () => ({ startTime: 0, type: 'navigate', responseStart: 10 }),
    scheduleFrame: (fn) => { nextFrame = fn; return ++seq; },
    cancelFrame: () => { cancelled = true; }
  });
  trace.startObservingFrames();
  n = 20; nextFrame(n);
  n = 540; nextFrame(n);
  trace.mark('first-app-submit');
  n = 555; trace.mark('interactive'); trace.stopObservingFrames();
  n = 620; trace.beginTransfer('first-enter', '星系', { trusted: true, inputEventTime: 603, kind: 'enter' });
  n = 680; trace.transferFrame('first-enter', 635);
  n = 915; trace.transferFrame('first-enter', 900, { destination: true });
  n = 919; trace.endTransfer('first-enter');
  const record = trace.snapshot();
  assert.equal(record.navigation.type, 'navigate');
  assert.equal(record.marks.find(m => m.name === 'interactive').atMs, 555);
  assert.equal(record.loadingRaf.stats.maxMs, 520);
  assert.equal(record.loadingRaf.observing, false);
  assert.equal(record.transfers[0].inputToTransferAcceptedMs, 17);
  assert.equal(record.transfers[0].inputToFirstSubmitMs, 77);
  assert.equal(record.transfers[0].inputToDestinationSubmitMs, 312);
  assert.equal(record.transfers[0].rawRaf.maxMs, 265);
  assert.equal(cancelled, true);
});

test('warmup applies real mounts to compile and draw; restores after true GPU drain', async () => {
  let now = 0; const order = [], scene = { updateMatrixWorld() {} }, camera = { updateMatrixWorld() {} };
  const trace = createStartupTrace({ clock: () => now });
  const gpu = {
    renderer: { async compileAsync(s, c) { assert.equal(s, scene); assert.equal(c, camera); order.push('compile'); now += 12; } },
    draw(s, c) { assert.equal(s, scene); assert.equal(c, camera); order.push('draw'); now += 6; },
    async finish() { order.push('drain'); now += 9; }
  };
  const result = await warmScenes({
    gpu, trace, clock: () => now, nextFrame: async () => { now += 16; },
    plans: [{ id: 'mounted-galaxy', scene, camera, prepare() { order.push('mount'); return () => order.push('restore'); } }]
  });
  assert.deepEqual(order, ['mount', 'compile', 'draw', 'drain', 'restore']);
  assert.deepEqual(result.results, [
    { id: 'mounted-galaxy', compileSupported: true, compileMs: 12, drawSubmitMs: 6, gpuDrainMs: 9 }
  ]);
  assert.equal(result.elapsedMs, 75); // 3 rAF yields + explicit compile, submission, and drain
});

test('warmup failure restores temporary mount and does not report readiness', async () => {
  const trace = createStartupTrace();
  let restored = false;
  await assert.rejects(warmScenes({
    trace, nextFrame: async () => 0,
    gpu: { renderer: { async compileAsync() { throw new Error('test compilation failure'); } }, draw() {}, async finish() {} },
    plans: [{ id: 'test', scene: {}, camera: {}, prepare: () => () => { restored = true; } }]
  }), /test compilation failure/);
  assert.equal(restored, true);
  assert.deepEqual(trace.snapshot().marks.map(m => m.name), ['instrumentation-entry', 'warmup-start', 'warmup-failure']);
});

test('route camera: six stable poses, smooth finite intermediates, real planet basis and terrain clearance', () => {
  const biomes = new Set(); let minClearance = Infinity;
  assert.deepEqual(poseAt(-50).position, ROUTE_WAYPOINTS[0][1]);
  assert.deepEqual(poseAt(ROUTE_DURATION_MS + 80).target, ROUTE_WAYPOINTS.at(-1)[2]);
  for (const [timeMs, position, target] of ROUTE_WAYPOINTS) assert.deepEqual(poseAt(timeMs), { position, target });
  for (let i = 0; i <= ROUTE_DURATION_MS; i += 50) {
    const { position, target } = poseAt(i);
    assert.ok([...position, ...target].every(Number.isFinite));
    assert.ok(Math.hypot(...position.map((v, idx) => v - target[idx])) > 90);
    const [x, h, z] = position, ground = sampleTerrain(x, z);
    const world = planetPoint(x, h, z);
    assert.ok(Math.hypot(...planetLocal(world).map((v, idx) => v - position[idx])) < .00000001);
    minClearance = Math.min(minClearance, h - ground.height);
    biomes.add(ground.biome);
  }
  assert.ok(minClearance > 140);
  assert.deepEqual([...biomes].sort(), ['civic-lowland', 'deep-ocean', 'salt-marsh', 'tidal-shallows']);
});

function makeRain() {
  const obj = { visible: true, geometry: { attributes: { position: { count: 600 } },
    drawRange: { start: 0, count: 600 }, setDrawRange(start, count) { this.drawRange = { start, count }; } } };
  return obj;
}

test('secondary quality changes actual rain strip submissions/shadow permission only, then restores', () => {
  const rain = makeRain();
  const secondary = { isMesh: true, castShadow: true, name: 'explicit far shadow detail' };
  const protectedNear = { isMesh: true, castShadow: true, geometry: { triangles: 139608 }, material: { map: {} } };
  const q = createSecondaryQuality({ rain, secondaryShadowCasters: [secondary] });
  assert.equal(q.read().maxLevel, 2);
  q.setLevel(1);
  const result = q.withFrame(() => rain.geometry.drawRange.count);
  assert.equal(result, 330);
  assert.equal(rain.geometry.drawRange.count, 600);
  assert.deepEqual(q.read().activeEffects, ['rain-draw-count']);
  q.setLevel(2);
  assert.equal(secondary.castShadow, false);
  assert.equal(protectedNear.castShadow, true);
  assert.equal(protectedNear.geometry.triangles, 139608);
  assert.throws(() => q.withFrame(() => { throw new Error('Draw interrupted'); }), /Draw interrupted/);
  assert.equal(rain.geometry.drawRange.count, 600);
  q.setLevel(0);
  assert.equal(q.read().rainReceiptForCurrentLevel, false);
  assert.deepEqual(q.read().activeEffects, []);
  q.withFrame(() => {});
  assert.equal(secondary.castShadow, true);
  assert.equal(q.read().rainSamples, 300);
  assert.deepEqual(q.read().activeEffects, []);
  assert.throws(() => q.setLevel(3), /out of range/);
});

function fakeRenderer({ gaps = [16], readVisibility = () => true } = {}) {
  let clock = 125, stamp = 125, next = 0, finished = 0;
  const rain = makeRain();
  const secondary = { isMesh: true, castShadow: true, name: 'far avenue light' };
  const submissions = [], calls = [];
  const quality = createSecondaryQuality({ rain, secondaryShadowCasters: [secondary] });
  const probe = createRouteProbe({
    readQuality: quality.read, applyQuality: quality.setLevel, isVisible: readVisibility,
    readFixture: () => ({ scene: 'test', logicalProbes: 10000 }),
    readBackend: () => ({ kind: 'simulated-node-only', frames: submissions.length, actualSize: [2560,1600] }),
    nextFrame: async () => { stamp += gaps[next % gaps.length]; next++; clock = stamp + 1; return stamp; },
    clock: () => clock,
    drawAt: (options) => {
      quality.withFrame(() => submissions.push({ ...options, count: rain.geometry.drawRange.count }));
      clock += 3;
    },
    readObservation: () => ({ weather: 'rain', nightFraction: 1, rainSegments: quality.read().rainSamples }),
    finish: async () => { finished++; clock += 1; },
    onState: (event) => calls.push(event.stage)
  });
  return { probe, submissions, calls, quality, get finished() { return finished; } };
}

test('nominal locked route neither adapts nor drains inside timing', async () => {
  const { probe, submissions, calls, quality } = fakeRenderer();
  const result = await probe.run('locked');
  assert.equal(result.error, null);
  assert.equal(result.stats.minimumFullSecondFps, 62);
  assert.equal(result.stats.maxMs, 16);
  assert.equal(result.stats.over33_4, 0);
  assert.equal(submissions[0].warmup, true);
  assert.ok(submissions.every(s => s.level === 0 && s.count === 600));
  assert.deepEqual(calls, ['warm-draw', 'timing', 'complete']);
  assert.equal(result.qualityTransitions.length, 0);
  assert.equal(result.observations.length, 19);
  assert.equal(result.observations.at(-1).data.rainSegments, 300);
  assert.equal(result.frames.at(-1).poseTimeMs, ROUTE_DURATION_MS);
  assert.equal(quality.read().level, 0);
});

test('actual sustained trace causes real adaptive changes; extraordinarily long raw gap is still counted', async () => {
  const rig = fakeRenderer({ gaps: [16, 57, 82, 16, 75, 1600, 78, 43, 50, 90, 60, 75] });
  const result = await rig.probe.run('adaptive');
  assert.equal(result.error, null);
  assert.equal(result.stats.maxMs, 1600);
  assert.ok(result.stats.perFullSecond.includes(0));
  assert.ok(result.stats.over33_4 >= 20);
  assert.deepEqual(result.qualityTransitions.map(x => [x.from, x.to]), [[0,1],[1,2]]);
  assert.ok(result.qualityTransitions[0].after.activeEffects.includes('rain-draw-count'));
  assert.deepEqual(result.qualityAtEnd.secondaryShadowsOff, ['far avenue light']);
  assert.equal(rig.quality.read().level, 0);
  assert.equal(rig.finished, 2);
  assert.equal(result.frames.length, rig.submissions.length - 1);
});

test('fast adaptive route truthfully records no downgrade; hidden fault is not a completion', async () => {
  const fast = fakeRenderer();
  const noDrop = await fast.probe.run('adaptive');
  assert.equal(noDrop.qualityTransitions.length, 0);
  assert.equal(noDrop.qualityAtEnd.level, 0);
  let foregroundChecks = 0;
  const hidden = fakeRenderer({ readVisibility: () => ++foregroundChecks < 6 });
  hidden.quality.setLevel(2);
  const aborted = await hidden.probe.run('locked');
  assert.match(aborted.error, /foreground/);
  assert.equal(hidden.quality.read().level, 2);
  assert.ok(aborted.frames.length < 10);
  assert.equal(hidden.calls.at(-1), 'aborted');
});


test('visual protection receipts detect in-session changes, not camera visibility alone', () => {
  const object = {
    isMesh: true, name: 'measured-near-geometry', uuid: 'live-mesh', castShadow: true, receiveShadow: true,
    geometry: { uuid: 'mesh-geometry', index: { count: 418824 }, attributes: { position: { count: 70000, itemSize: 3 } } },
    material: { uuid: 'near-material', isMeshStandardMaterial: true, type: 'MeshStandardMaterial', map: { uuid: 'near-pbr-map' } },
    visible: true
  };
  const root = { traverse(fn) { fn(object); } };
  const renderer = { getPixelRatio: () => 1, shadowMap: { enabled: true, type: 7 } };
  const take = () => snapshotProtectedRender({ roots: { near: root }, renderer });
  const first = take();
  assert.equal(first.groups.near.indices, 418824);
  assert.equal(first.groups.near.meshTextureBindings, 1);
  assert.equal(first.renderer.pixelRatio, 1);
  object.visible = false;
  assert.deepEqual(take(), first);
  object.geometry.index.count -= 6;
  assert.notEqual(take().groups.near.fingerprint, first.groups.near.fingerprint);
  object.geometry.index.count += 6;
  object.material.map = { uuid: 'not-the-intended-map' };
  assert.notEqual(take().groups.near.fingerprint, first.groups.near.fingerprint);
  object.material.map = { uuid: 'near-pbr-map' };
  object.castShadow = false;
  assert.notEqual(take().groups.near.fingerprint, first.groups.near.fingerprint);
});

