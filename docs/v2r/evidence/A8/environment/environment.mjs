// A8 environment workbench only. No product state or time API is imported.
export const ENV_VERSION = 1;
export const ENV_KEY_PREFIX = 'cognisphere.v2r.a8.environment.v1.';
export const MAIN_PLANET_ID = 'P-ML-01';
export const DEFAULT_BIOME_ID = 'coast';
export const SPEED_OPTIONS = Object.freeze([0.25, 1, 4, 16, 60]);
export const WEATHER_OPTIONS = Object.freeze(['auto', 'clear', 'cloudy', 'rain', 'after-rain']);
export const PRESETS = Object.freeze({
  dawn: Object.freeze({ phase: 0.267, weather: 'clear', label: '晨曦' }),
  noon: Object.freeze({ phase: 0.5, weather: 'clear', label: '正午' }),
  dusk: Object.freeze({ phase: 0.733, weather: 'clear', label: '黄昏' }),
  night: Object.freeze({ phase: 0.95, weather: 'clear', label: '夜晚' }),
  'after-rain': Object.freeze({ phase: 0.5, weather: 'after-rain', label: '雨后' }),
});

const ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/u;
const MAX_WALL_MS = 8.64e15;
const MAX_STORED_ELAPSED = 1e15;
const MAX_RECORD_LENGTH = 16_384;
const MAX_OVERRIDES = 64;
const TAU = 2 * Math.PI;
const WEATHER_TABLE = Object.freeze({
  clear: Object.freeze([0.13, 0, 0.03, 0.12]),
  cloudy: Object.freeze([0.71, 0, 0.10, 0.29]),
  rain: Object.freeze([0.93, 0.79, 0.96, 0.76]),
  'after-rain': Object.freeze([0.47, 0, 0.86, 0.32]),
});

const own = (o, k) => Object.hasOwn(o, k);
const clamp01 = (n) => Math.max(0, Math.min(1, n));
const lerp = (a, b, t) => a + (b - a) * t;
const fraction = (n) => ((n % 1) + 1) % 1;
const rawPhase = (n) => typeof n === 'number' && Number.isFinite(n) && n >= 0 && n < 1;
const validId = (id) => typeof id === 'string' && ID_PATTERN.test(id);
const record = (x) => x !== null && typeof x === 'object' && !Array.isArray(x);
const validWall = (x) => Number.isSafeInteger(x) && x >= 0 && x <= MAX_WALL_MS;
const validElapsed = (x) => typeof x === 'number' && Number.isFinite(x) && x >= 0 && x <= MAX_STORED_ELAPSED;
const smooth = (a, b, x) => { const u = clamp01((x - a) / (b - a)); return u * u * (3 - 2 * u); };

function requireId(value, label) {
  if (!validId(value)) throw new RangeError('Invalid ' + label + ' ID.');
  return value;
}

function fixedVector(...values) { return Object.freeze(values); }

// FNV-1a is just a stable procedural seed, not a security primitive.
function seed32(value) {
  let h = 2166136261;
  for (let i = 0; i < value.length; i++) h = Math.imul(h ^ value.charCodeAt(i), 16777619);
  return h >>> 0;
}

function profile(id) {
  const s = seed32(id);
  if (id === MAIN_PLANET_ID) return { seed: s, daySec: 1200, weatherSec: 240, tilt: 0.30, initialPhase: 0.5 };
  return { seed: s, daySec: 1020 + s % 601, weatherSec: 200 + (s >>> 10) % 101,
    tilt: 0.11 + ((s >>> 24) / 255) * 0.41, initialPhase: 0.33 + (s % 300) * 0.001 };
}

function climate(biomeId) {
  // Aliases are cosmetic coefficients only; the exact biome ID remains the storage boundary.
  const name = biomeId.toLowerCase();
  if (/(ridge|highland|alpine|mountain|upland|forest)/u.test(name)) return [0.32, 0.46, 0.81, 1.45];
  if (/(inland|valley|grass|plain|steppe|desert)/u.test(name)) return [0.13, 0.31, 1.18, 0.76];
  return [0.23, 0.40, 1, 1];
}

function baseClimateAt(profileData, biomeId, elapsed) {
  const [rainChance, cloudsChance, stretch, windScale] = climate(biomeId);
  const base = seed32(profileData.seed + '/' + biomeId.toLowerCase());
  const period = profileData.weatherSec * stretch;
  const t = elapsed / period + (base % 257) / 257;
  const index = Math.floor(t), portion = t - index;
  const draw = (i) => seed32(base + ':' + i) / 4294967296;
  const kind = (i) => draw(i) < rainChance ? 'rain' : draw(i) < rainChance + cloudsChance ? 'cloudy' : 'clear';
  const current = kind(index), previous = kind(index - 1);
  const target = WEATHER_TABLE[current], last = WEATHER_TABLE[previous];
  const transition = smooth(0, 0.18, portion);
  const drying = previous === 'rain' && current !== 'rain' && portion < 0.58;
  const dryingWeight = smooth(0, 0.58, portion);
  const angle = ((base >>> 16) / 65536) * TAU + Math.sin(elapsed / 110 + (base % 31)) * 0.24;
  const force = windScale * (2.8 + Math.sin(elapsed / 66 + (base % 13)) * 0.9);
  const wind = fixedVector(Math.cos(angle) * force, Math.sin(angle) * force);
  const values = [
    lerp(last[0], target[0], transition),
    current === 'rain' ? lerp(last[1], target[1], transition) : 0,
    drying ? lerp(last[2], target[2], dryingWeight) : lerp(last[2], target[2], transition),
    lerp(last[3], target[3], transition),
  ];
  return { weather: drying ? 'after-rain' : current, values, wind };
}

export function environmentStorageKey(planetId) {
  return ENV_KEY_PREFIX + requireId(planetId, 'planet');
}

function fresh(id, p, wallMs) {
  return {
    version: ENV_VERSION,
    planetId: id,
    anchorMs: wallMs,
    phase: p.initialPhase,
    elapsedSec: 0,
    speed: 1,
    paused: false,
    locked: false,
    overrides: Object.create(null),
  };
}

function decode(raw, id) {
  if (typeof raw !== 'string' || !raw.length || raw.length > MAX_RECORD_LENGTH) return null;
  let item;
  try { item = JSON.parse(raw); } catch (_) { return null; }
  if (!record(item) || item.version !== ENV_VERSION || item.planetId !== id
    || !validWall(item.anchorMs) || !rawPhase(item.phase) || !validElapsed(item.elapsedSec)
    || !SPEED_OPTIONS.includes(item.speed) || typeof item.paused !== 'boolean'
    || typeof item.locked !== 'boolean' || !record(item.overrides)) return null;
  // Only deserialize declared environment fields. Never hydrate a product record.
  const pairs = Object.entries(item.overrides);
  if (pairs.length > MAX_OVERRIDES || pairs.some(([key, value]) =>
    !validId(key) || !WEATHER_OPTIONS.includes(value) || value === 'auto')) return null;
  const freshItem = fresh(id, { initialPhase: item.phase }, item.anchorMs);
  freshItem.elapsedSec = item.elapsedSec;
  freshItem.speed = item.speed;
  freshItem.paused = item.paused;
  freshItem.locked = item.locked;
  for (const [key, value] of pairs) freshItem.overrides[key] = value;
  return freshItem;
}

function browserStorage() {
  try { return globalThis.localStorage || null; } catch (_) { return null; }
}

function timeAt(state, p, now) {
  const effectiveRate = state.paused || state.locked ? 0 : state.speed;
  const activeDelta = Math.min(MAX_STORED_ELAPSED - state.elapsedSec,
    Math.max(0, (now - state.anchorMs) / 1000) * effectiveRate);
  // Avoid perturbing a locked phase by even one floating-point ulp.
  const phase = activeDelta === 0 ? state.phase : (state.phase + (activeDelta % p.daySec) / p.daySec) % 1;
  return { phase, elapsedSec: state.elapsedSec + activeDelta, effectiveRate };
}

function lighting(p, phase) {
  // +X east, +Y up at bay, +Z south. This is the world vector toward the sun.
  const a = (phase - 0.25) * TAU;
  const y = Math.sin(a) * Math.cos(p.tilt);
  const yDay = smooth(-0.115, 0.22, y), blueDay = smooth(0.015, 0.41, y);
  return {
    sunDirection: fixedVector(Math.cos(a), y, Math.sin(a) * Math.sin(p.tilt)),
    solarElevation: Math.asin(y),
    daylight: yDay,
    sunIntensity: smooth(0, 0.20, y),
    // Normalized sRGB triplet, independent of biome. Weather attenuates locally.
    sunColor: fixedVector(1, lerp(0.53, 0.96, blueDay), lerp(0.28, 0.88, blueDay)),
  };
}

export function phaseToClock(phase) {
  if (!rawPhase(phase)) throw new RangeError('Time-of-day phase must be in [0,1).');
  const minute = Math.min(1439, Math.floor(phase * 1440 + 1e-10));
  return String(Math.floor(minute / 60)).padStart(2, '0') + ':' + String(minute % 60).padStart(2, '0');
}

export function clockToPhase(hhmm) {
  if (typeof hhmm !== 'string' || !/^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/u.test(hhmm)) return null;
  return (Number(hhmm.slice(0, 2)) * 60 + Number(hhmm.slice(3, 5))) / 1440;
}

function frameData(entry, biomeId, tick, light) {
  const { state, p, persistence } = entry;
  const auto = baseClimateAt(p, biomeId, tick.elapsedSec);
  const weatherOverride = state.overrides[biomeId] ?? 'auto';
  const weather = weatherOverride === 'auto' ? auto.weather : weatherOverride;
  const w = weatherOverride === 'auto' ? auto.values : WEATHER_TABLE[weather];
  return Object.freeze({
    version: ENV_VERSION, planetId: state.planetId, biomeId, phase: tick.phase,
    hhmm: phaseToClock(tick.phase), daySec: p.daySec, elapsedSec: tick.elapsedSec,
    speed: state.speed, effectiveRate: tick.effectiveRate, paused: state.paused, locked: state.locked,
    ...light, weather, weatherOverride, cloudCover: w[0], precipitation: w[1],
    wetness: w[2], haze: w[3], wind: auto.wind, weatherT: tick.elapsedSec, persistence,
  });
}

export function createEnvironment({ storage = browserStorage(), now = () => Date.now() } = {}) {
  const planets = new Map();
  let latestNow = 0;
  function wall() {
    const n = now();
    if (validWall(n)) latestNow = Math.max(n, latestNow);
    return latestNow;
  }
  function get(id, clock) {
    requireId(id, 'planet');
    if (planets.has(id)) return planets.get(id);
    const p = profile(id);
    let state = null, persistence = storage ? 'missing' : 'unavailable';
    if (storage) {
      try {
        const raw = storage.getItem(environmentStorageKey(id));
        if (raw != null) {
          state = decode(raw, id);
          persistence = state ? 'loaded' : 'invalid';
        }
      } catch (_) { persistence = 'unavailable'; }
    }
    const entry = { state: state ?? fresh(id, p, clock), p, persistence };
    planets.set(id, entry);
    return entry;
  }
  function save(entry) {
    if (!storage) { entry.persistence = 'unavailable'; return false; }
    try {
      storage.setItem(environmentStorageKey(entry.state.planetId), JSON.stringify(entry.state));
      entry.persistence = 'saved';
      return true;
    } catch (_) {
      entry.persistence = 'unavailable';
      return false;
    }
  }
  function rebase(entry, clock) {
    const tick = timeAt(entry.state, entry.p, clock);
    return {
      ...entry.state,
      phase: tick.phase,
      elapsedSec: tick.elapsedSec,
      // On a wall rollback, keep the durable anchor rather than count the same time twice.
      anchorMs: Math.max(entry.state.anchorMs, clock),
      overrides: Object.assign(Object.create(null), entry.state.overrides),
    };
  }
  function from(entry, biomeId, clock) {
    const tick = timeAt(entry.state, entry.p, clock);
    return frameData(entry, biomeId, tick, lighting(entry.p, tick.phase));
  }
  function frame(id, biomeId = DEFAULT_BIOME_ID) {
    requireId(biomeId, 'biome');
    const clock = wall(), entry = get(id, clock);
    return from(entry, biomeId, clock);
  }
  function frameBlend(id, fromId, toId, weight) {
    requireId(fromId, 'biome'); requireId(toId, 'biome');
    if (typeof weight !== 'number' || !Number.isFinite(weight)) throw new RangeError('Invalid blend weight.');
    const clock = wall(), entry = get(id, clock);
    const tick = timeAt(entry.state, entry.p, clock), light = lighting(entry.p, tick.phase);
    const t = clamp01(weight), a = frameData(entry, fromId, tick, light), b = frameData(entry, toId, tick, light);
    if (t === 0 || fromId === toId) return a;
    if (t === 1) return b;
    return Object.freeze({
      ...(t < 0.5 ? a : b),
      cloudCover: lerp(a.cloudCover, b.cloudCover, t),
      precipitation: lerp(a.precipitation, b.precipitation, t),
      wetness: lerp(a.wetness, b.wetness, t),
      haze: lerp(a.haze, b.haze, t),
      wind: fixedVector(lerp(a.wind[0], b.wind[0], t), lerp(a.wind[1], b.wind[1], t)),
      transition: Object.freeze({ from: fromId, to: toId, weight: t }),
    });
  }
  function apply(id, action) {
    const clock = wall(), entry = get(id, clock), original = entry.state;
    const biomeId = validId(action?.biomeId) ? action.biomeId : DEFAULT_BIOME_ID;
    const reply = (ok, reason, persisted = false) => Object.freeze({
      ok, reason, persisted, frame: from(entry, biomeId, clock),
    });
    if (!record(action) || (own(action, 'biomeId') && !validId(action.biomeId))) return reply(false, 'invalid-command');
    if (original.locked && action.type !== 'lock') return reply(false, 'locked');
    const next = rebase(entry, clock);
    let nextWeather;
    switch (action.type) {
      case 'preset': {
        if (typeof action.preset !== 'string' || !own(PRESETS, action.preset)) return reply(false, 'invalid-command');
        const preset = PRESETS[action.preset];
        next.phase = preset.phase;
        next.paused = true;
        nextWeather = preset.weather;
        break;
      }
      case 'weather':
        if (!WEATHER_OPTIONS.includes(action.weather)) return reply(false, 'invalid-command');
        nextWeather = action.weather;
        break;
      case 'time':
        if (!rawPhase(action.phase)) return reply(false, 'invalid-command');
        next.phase = action.phase;
        break;
      case 'speed':
        if (!SPEED_OPTIONS.includes(action.speed)) return reply(false, 'invalid-command');
        next.speed = action.speed;
        break;
      case 'pause':
        if (typeof action.paused !== 'boolean') return reply(false, 'invalid-command');
        next.paused = action.paused;
        break;
      case 'lock':
        if (typeof action.locked !== 'boolean') return reply(false, 'invalid-command');
        next.locked = action.locked;
        break;
      default: return reply(false, 'invalid-command');
    }
    if (nextWeather === 'auto') delete next.overrides[biomeId];
    else if (nextWeather) {
      if (!own(next.overrides, biomeId) && Object.keys(next.overrides).length >= MAX_OVERRIDES)
        return reply(false, 'override-limit');
      next.overrides[biomeId] = nextWeather;
    }
    entry.state = next;
    return reply(true, 'applied', save(entry));
  }
  function checkpoint(id, biomeId = DEFAULT_BIOME_ID) {
    requireId(biomeId, 'biome');
    const clock = wall(), entry = get(id, clock);
    entry.state = rebase(entry, clock);
    const persisted = save(entry);
    return Object.freeze({ persisted, frame: from(entry, biomeId, clock) });
  }
  function reload(id, biomeId = DEFAULT_BIOME_ID) {
    requireId(id, 'planet'); requireId(biomeId, 'biome');
    planets.delete(id);
    return frame(id, biomeId);
  }
  return Object.freeze({ frame, frameBlend, apply, checkpoint, reload });
}
