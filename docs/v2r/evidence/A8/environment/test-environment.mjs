import test from 'node:test';
import assert from 'node:assert/strict';
import {
  createEnvironment, environmentStorageKey, ENV_KEY_PREFIX, ENV_VERSION, MAIN_PLANET_ID,
  PRESETS, phaseToClock, clockToPhase,
} from './environment.mjs';

const P = MAIN_PLANET_ID, Q = 'planet-counterexample', C = 'coast', M = 'ridge', I = 'inland';
const start = 1_798_103_016_000;
const almost = (a, b, tolerance = 1e-10) => assert.ok(Math.abs(a - b) < tolerance, a + ' did not equal ' + b);

function fixture() {
  const bytes = new Map(), reads = [], writes = [];
  let wall = start;
  const storage = {
    getItem(key) { reads.push(key); return bytes.has(key) ? bytes.get(key) : null; },
    setItem(key, value) { writes.push([key, value]); bytes.set(key, value); },
  };
  const reopen = () => createEnvironment({ storage, now: () => wall });
  return { env: reopen(), storage, bytes, reads, writes, reopen,
    advance: (sec) => { wall += sec * 1000; }, rewind: (sec) => { wall -= sec * 1000; } };
}

function physics(frame) {
  const { phase, hhmm, daySec, elapsedSec, speed, effectiveRate, paused, locked, sunDirection,
    solarElevation, daylight, weather, weatherOverride, cloudCover, precipitation, wetness, haze, wind, weatherT } = frame;
  return { phase, hhmm, daySec, elapsedSec, speed, effectiveRate, paused, locked, sunDirection,
    solarElevation, daylight, weather, weatherOverride, cloudCover, precipitation, wetness, haze, wind, weatherT };
}

test('same seed and wall history repeat; planet clocks and weather state are independent', () => {
  const a = fixture(), b = fixture();
  assert.deepEqual(a.env.frame(P, C), b.env.frame(P, C));
  assert.deepEqual(a.env.frame(Q, M), b.env.frame(Q, M));
  assert.notEqual(a.env.frame(P, C).daySec, a.env.frame(Q, C).daySec);
  assert.notEqual(a.env.frame(P, C).phase, a.env.frame(Q, C).phase);
  a.env.apply(P, { type: 'time', phase: 0.35 });
  a.env.apply(P, { type: 'weather', biomeId: C, weather: 'rain' });
  a.advance(20); b.advance(20);
  assert.equal(a.env.frame(P, C).weather, 'rain');
  assert.deepEqual(a.env.frame(Q, M), b.env.frame(Q, M));
  assert.ok(a.writes.every(([key]) => key === environmentStorageKey(P)));
});

test('relative sun direction and clock are shared across ecologies, but local weather is not', () => {
  const { env } = fixture();
  env.apply(P, { type: 'weather', biomeId: C, weather: 'rain' });
  env.apply(P, { type: 'weather', biomeId: M, weather: 'clear' });
  env.apply(P, { type: 'weather', biomeId: I, weather: 'after-rain' });
  const [wet, dry, drying] = [C, M, I].map((b) => env.frame(P, b));
  for (const f of [dry, drying]) {
    assert.equal(f.phase, wet.phase); assert.equal(f.hhmm, wet.hhmm);
    assert.deepEqual(f.sunDirection, wet.sunDirection);
    assert.deepEqual(f.sunColor, wet.sunColor);
    assert.equal(f.sunIntensity, wet.sunIntensity);
  }
  assert.ok(wet.precipitation > 0 && wet.wetness > 0.8);
  assert.equal(dry.precipitation, 0); assert.ok(dry.wetness < 0.1);
  assert.equal(drying.precipitation, 0); assert.ok(drying.wetness > 0.7);
  const transition = env.frameBlend(P, C, M, 0.25);
  almost(transition.precipitation, wet.precipitation * 0.75);
  almost(transition.wetness, wet.wetness * 0.75 + dry.wetness * 0.25);
  assert.deepEqual(transition.sunDirection, wet.sunDirection);
  assert.deepEqual(transition.transition, { from: C, to: M, weight: 0.25 });
  assert.equal(env.frameBlend(P, C, M, 1).biomeId, M);
  env.apply(P, { type: 'weather', biomeId: M, weather: 'auto' });
  assert.equal(env.frame(P, M).weatherOverride, 'auto'); assert.equal(env.frame(P, C).weatherOverride, 'rain');
});

test('no scene cut is needed for continuous sun; five comparison presets freeze and identify local conditions', () => {
  const f = fixture();
  const frames = Object.keys(PRESETS).map((preset) => {
    assert.equal(f.env.apply(P, { type: 'preset', preset, biomeId: C }).ok, true);
    const first = f.env.frame(P, C);
    f.advance(2.5);
    assert.deepEqual(f.env.frame(P, C), first);
    assert.equal(first.phase, PRESETS[preset].phase);
    assert.equal(first.paused, true);
    assert.ok(first.daylight >= 0 && first.daylight <= 1);
    almost(Math.hypot(...first.sunDirection), 1);
    return first;
  });
  assert.ok(frames[0].sunDirection[0] > 0.9);
  assert.ok(frames[1].solarElevation > 1.2 && frames[1].sunIntensity > 0.99);
  assert.ok(frames[2].sunDirection[0] < -0.9);
  assert.ok(frames[3].solarElevation < 0 && frames[3].sunIntensity === 0);
  assert.deepEqual(frames[4].sunDirection, frames[1].sunDirection);
  assert.ok(frames[4].precipitation === 0 && frames[4].wetness > frames[1].wetness);
  f.env.apply(P, { type: 'pause', paused: false });
  const prior = f.env.frame(P, C).sunDirection;
  f.advance(0.016);
  const next = f.env.frame(P, C).sunDirection;
  const delta = Math.hypot(...prior.map((v, i) => v - next[i]));
  assert.ok(delta > 0 && delta < 0.001);
});

test('per-planet settings rebase speed and time; paused wall duration does not run on reopening', () => {
  const f = fixture();
  const initial = f.env.frame(P);
  f.advance(23);
  const a = f.env.frame(P);
  almost(a.phase, initial.phase + 23 / a.daySec);
  f.env.apply(P, { type: 'speed', speed: 4 });
  almost(f.env.frame(P).phase, a.phase);
  f.advance(10);
  assert.equal(f.env.frame(P).elapsedSec, 63);
  f.env.apply(P, { type: 'pause', paused: true });
  const frozen = physics(f.env.frame(P));
  f.advance(700);
  const reopened = f.reopen();
  assert.deepEqual(physics(reopened.frame(P)), frozen);
  reopened.apply(P, { type: 'pause', paused: false });
  assert.equal(reopened.frame(P).elapsedSec, 63);
  f.advance(10);
  assert.equal(reopened.frame(P).elapsedSec, 103);
  reopened.apply(P, { type: 'time', phase: 0.98 });
  f.advance(10);
  almost(reopened.frame(P).phase, (0.98 + 40 / initial.daySec) % 1);
  assert.equal(reopened.frame(P).elapsedSec, 143);
});

test('active clock resumes after reopening and a protected epoch is stable without a write each frame', () => {
  const f = fixture();
  assert.equal(f.env.apply(P, { type: 'speed', speed: 16 }).persisted, true);
  f.advance(2);
  const before = f.env.frame(P);
  assert.equal(before.elapsedSec, 32);
  f.advance(5);
  const next = f.reopen().frame(P);
  assert.equal(next.persistence, 'loaded');
  assert.equal(next.elapsedSec, 112);
  almost(next.phase, before.phase + 80 / before.daySec);
  assert.equal(f.writes.length, 1);
  assert.equal(f.env.checkpoint(P).persisted, true);
  assert.equal(f.reopen().frame(P).elapsedSec, next.elapsedSec);
});

test('lock protects current weather, wind and exact phase across offline reload; unlock resumes without catch-up', () => {
  const f = fixture();
  f.env.apply(P, { type: 'speed', speed: 4 });
  f.advance(37.25);
  f.env.apply(P, { type: 'weather', biomeId: C, weather: 'after-rain' });
  f.env.apply(P, { type: 'weather', biomeId: M, weather: 'rain' });
  const n = f.writes.length;
  const locked = f.env.apply(P, { type: 'lock', locked: true });
  assert.ok(locked.ok && locked.persisted && locked.frame.locked && locked.frame.effectiveRate === 0);
  const mountain = physics(f.env.frame(P, M));
  for (const action of [{ type: 'preset', preset: 'night' }, { type: 'weather', weather: 'clear' },
    { type: 'speed', speed: 60 }, { type: 'pause', paused: false }, { type: 'time', phase: 0.8 }]) {
    assert.equal(f.env.apply(P, action).reason, 'locked');
  }
  assert.equal(f.writes.length, n + 1);
  f.advance(86_400 * 21);
  const cold = f.reopen();
  assert.deepEqual(physics(cold.frame(P, C)), physics(locked.frame));
  assert.deepEqual(physics(cold.frame(P, M)), mountain);
  const unlocked = cold.apply(P, { type: 'lock', locked: false });
  assert.equal(unlocked.frame.speed, 4); assert.equal(unlocked.frame.paused, false);
  assert.equal(unlocked.frame.elapsedSec, locked.frame.elapsedSec); assert.equal(unlocked.frame.phase, locked.frame.phase);
  f.advance(10);
  assert.equal(cold.frame(P).elapsedSec, locked.frame.elapsedSec + 40);
  cold.apply(P, { type: 'preset', preset: 'dawn' });
  cold.apply(P, { type: 'lock', locked: true });
  f.advance(9);
  const unlockPaused = f.reopen().apply(P, { type: 'lock', locked: false });
  assert.equal(unlockPaused.frame.paused, true);
  assert.equal(unlockPaused.frame.effectiveRate, 0);
});

test('procedural climate changes deterministically over long time; a dry interval after rain can be wet without rain', () => {
  const f = fixture(), g = fixture(), days = new Set(); let dryingSamples = 0;
  for (let i = 0; i < 180; i++) {
    f.advance(43); g.advance(43);
    for (const b of [C, M, I]) {
      const a = f.env.frame(P, b);
      assert.deepEqual(a, g.env.frame(P, b));
      assert.deepEqual(a.sunDirection, f.env.frame(P, C).sunDirection);
      assert.ok(a.cloudCover >= 0 && a.cloudCover <= 1 && a.wetness >= 0 && a.wetness <= 1);
      if (a.weather === 'after-rain') { assert.equal(a.precipitation, 0); dryingSamples++; }
      days.add(a.weather);
    }
  }
  assert.deepEqual([...days].sort(), ['after-rain', 'clear', 'cloudy', 'rain']);
  assert.ok(dryingSamples > 8);
  assert.equal(f.writes.length, 0);
});

test('missing/corrupt/wrong-version/wrong-planet storage is safe, user commands only rewrite their own simulation record', () => {
  const f = fixture(), key = environmentStorageKey(P);
  assert.equal(f.env.frame(P).persistence, 'missing');
  f.env.checkpoint(P);
  const baseline = JSON.parse(f.bytes.get(key));
  const malformed = ['{not json', '[]', 'null', ' '.repeat(16385),
    JSON.stringify({ ...baseline, version: 999 }), JSON.stringify({ ...baseline, planetId: Q }),
    JSON.stringify({ ...baseline, locked: 'true' }), JSON.stringify({ ...baseline, phase: 1 }),
    JSON.stringify({ ...baseline, anchorMs: -1 }), JSON.stringify({ ...baseline, speed: 100 }),
    JSON.stringify({ ...baseline, overrides: { coast: 'weather-that-does-not-exist' } }),
    JSON.stringify({ ...baseline, overrides: JSON.parse('{"__proto__":"rain"}') }),
  ];
  for (const raw of malformed) {
    f.bytes.set(key, raw);
    const cold = f.reopen();
    const read = cold.frame(P);
    assert.equal(read.persistence, 'invalid');
    assert.equal(read.locked, false);
    assert.equal(f.bytes.get(key), raw); // pure read; no migration or data overwrite
    assert.ok(cold.apply(P, { type: 'lock', locked: true }).persisted);
    assert.equal(f.reopen().frame(P).locked, true);
  }
  f.bytes.set(key, JSON.stringify({ ...baseline, lessonHistory: ['DO NOT HYDRATE'] }));
  const cold = f.reopen(); assert.equal(cold.frame(P).lessonHistory, undefined);
  cold.checkpoint(P); assert.equal(JSON.parse(f.bytes.get(key)).lessonHistory, undefined);
  assert.throws(() => environmentStorageKey('../another-key'), /Invalid planet ID/u);
});

test('storage failures retain safe memory behavior; reads and writes never inspect learning or construction state', () => {
  const f = fixture();
  const learningKey = 'cognisphere-real-study-database';
  const learning = Object.freeze({
    dueAt: 1_800_000_000_000, mastery: 0.67, earned: 42, evidence: 'accepted', construction: 'review-pending',
  });
  const original = JSON.stringify(learning);
  f.bytes.set(learningKey, original);
  f.env.apply(P, { type: 'speed', speed: 60 });
  f.env.apply(Q, { type: 'weather', weather: 'rain' });
  f.env.apply(P, { type: 'lock', locked: true });
  f.advance(900_000);
  f.reopen().frame(P);
  f.reopen().frame(Q);
  assert.equal(f.bytes.get(learningKey), original);
  assert.ok(f.writes.every(([key]) => key.startsWith(ENV_KEY_PREFIX)));
  assert.ok(f.reads.every((key) => key.startsWith(ENV_KEY_PREFIX)));
  assert.equal(f.env.apply(P, { type: 'verify-learner', mastery: 100 }).ok, false);

  const inaccessible = createEnvironment({
    storage: {
      getItem() { throw new Error('Storage denied'); },
      setItem() { throw new Error('Quota denied'); },
    },
    now: () => start,
  });
  const memory = inaccessible.apply(P, { type: 'lock', locked: true });
  assert.ok(memory.ok && memory.frame.locked);
  assert.equal(memory.persisted, false);
  assert.equal(memory.frame.persistence, 'unavailable');
  assert.equal(createEnvironment({ storage: null, now: () => start }).frame(P).locked, false);
});

test('rollback does not rewind in-session environmental time or cause duplicate offline advancement', () => {
  const f = fixture();
  f.env.checkpoint(P);
  f.advance(30);
  const current = f.env.frame(P); assert.equal(current.elapsedSec, 30);
  f.env.checkpoint(P);
  f.rewind(60);
  assert.equal(f.env.frame(P).elapsedSec, 30);
  const cold = f.reopen();
  assert.equal(cold.frame(P).elapsedSec, 30);
  cold.apply(P, { type: 'speed', speed: 4 }); // anchor remains original saved time
  f.advance(60);
  assert.equal(cold.frame(P).elapsedSec, 30);
  f.advance(1);
  assert.equal(cold.frame(P).elapsedSec, 34);
});

test('strict action types, phase formatting, sky outputs and storage record version', () => {
  const f = fixture();
  const initial = f.env.frame(P);
  for (const action of [null, {}, [], { type: 'time', phase: 1 }, { type: 'weather', weather: null },
    { type: 'weather', biomeId: '../study', weather: 'rain' }, { type: 'speed', speed: Infinity },
    { type: 'preset', preset: '__proto__' }, { type: 'lock', locked: 'true' }, { type: 'pause', paused: 1 },
    { type: 'learn', value: 700 }]) {
    assert.equal(f.env.apply(P, action).ok, false);
  }
  assert.deepEqual(f.env.frame(P), initial); assert.equal(f.writes.length, 0);
  for (let m = 0; m < 1440; m++) {
    const hhmm = phaseToClock(m / 1440);
    almost(clockToPhase(hhmm), m / 1440);
  }
  for (const invalid of ['24:00', '01:60', '3:15', 700, '', null]) assert.equal(clockToPhase(invalid), null);
  f.env.checkpoint(P);
  assert.equal(JSON.parse(f.bytes.get(environmentStorageKey(P))).version, ENV_VERSION);
  assert.throws(() => f.env.frame(P, 'a|b'), /Invalid biome ID/u);
  assert.ok(Object.isFrozen(initial) && Object.isFrozen(initial.sunDirection) && Object.isFrozen(initial.wind));
});
