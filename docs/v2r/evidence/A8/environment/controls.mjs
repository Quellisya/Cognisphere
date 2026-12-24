import {
  MAIN_PLANET_ID, DEFAULT_BIOME_ID, SPEED_OPTIONS, WEATHER_OPTIONS, PRESETS, clockToPhase,
} from './environment.mjs';

export const WEATHER_LABELS = Object.freeze({
  auto: '跟随当地天气', clear: '晴朗', cloudy: '多云', rain: '下雨', 'after-rain': '雨后',
});

const DEFAULT_NAMES = Object.freeze({
  coast: '滨海', bay: '海湾', shore: '近海', ocean: '海面', mountain: '山地',
  ridge: '高脊', alpine: '高山', inland: '内陆', valley: '谷地', meadow: '草甸', plain: '平原',
});

export function mountEnvironmentControls({
  root, env, getPlanetId = () => MAIN_PLANET_ID, getBiomeId = () => DEFAULT_BIOME_ID,
  getBiomeName = (id) => DEFAULT_NAMES[id] ?? id, biomeChoices = [], onChange = () => {},
}) {
  if (!root?.ownerDocument || !env?.frame || !env?.apply) throw new TypeError('A root element and environment controller are required.');
  const doc = root.ownerDocument;
  const wires = [];
  const element = (name, attributes = {}, text = '') => {
    const item = doc.createElement(name);
    for (const [key, value] of Object.entries(attributes)) item.setAttribute(key, value);
    if (text) item.textContent = text;
    return item;
  };
  const listen = (item, type, fn) => {
    item.addEventListener(type, fn);
    wires.push([item, type, fn]);
  };
  const option = (value, label) => element('option', { value: String(value) }, label);
  const addLabelled = (parent, label, control) => {
    const span = element('label', { for: control.id }, label);
    span.append(control);
    parent.append(span);
  };
  const id = () => getPlanetId() || MAIN_PLANET_ID;
  const actualBiome = () => getBiomeId() || DEFAULT_BIOME_ID;
  const fieldset = element('fieldset', { class: 'a8-environment-controls' });
  fieldset.append(element('legend', {}, '星球环境 · 只改变光照、时间与天气'));
  const fields = element('div', { class: 'a8-env-fields' });
  const presets = element('div', { class: 'a8-env-presets', 'aria-label': '固定时段和天气预设' });
  const actions = element('div', { class: 'a8-env-actions' });
  const status = element('output', { id: 'env-status', 'aria-live': 'off',
    'aria-label': '当前星球环境读数', class: 'a8-env-status' });
  const notice = element('p', { id: 'env-notice', role: 'status', class: 'a8-env-notice', hidden: '' });
  fieldset.append(fields, presets, actions, status, notice);

  const time = element('input', { id: 'env-time', type: 'time', step: '60' });
  const speed = element('select', { id: 'env-speed' });
  speed.append(...SPEED_OPTIONS.map((n) => option(n, n + '×')));
  const weather = element('select', { id: 'env-weather' });
  weather.append(...WEATHER_OPTIONS.map((n) => option(n, WEATHER_LABELS[n])));
  const target = biomeChoices.length ? element('select', { id: 'env-biome' }) : null;
  if (target) {
    target.append(option('', '当前飞行生态'));
    for (const choice of biomeChoices) {
      const biomeId = typeof choice === 'string' ? choice : choice.id;
      const label = typeof choice === 'string' ? getBiomeName(choice) : choice.label ?? getBiomeName(biomeId);
      target.append(option(biomeId, label));
    }
    addLabelled(fields, '天气调节范围', target);
  }
  addLabelled(fields, '时间', time);
  addLabelled(fields, '环境倍速', speed);
  addLabelled(fields, '当地天气', weather);

  const pause = element('button', { type: 'button', id: 'env-pause', 'aria-pressed': 'false' }, '暂停环境时间');
  const lock = element('button', { type: 'button', id: 'env-lock', 'aria-pressed': 'false' }, '锁定光照与天气');
  actions.append(pause, lock);
  const presetButtons = [];
  const editBiome = () => target?.value || actualBiome();
  const value = (item, desired) => {
    if (doc.activeElement !== item && item.value !== desired) item.value = desired;
  };
  const txt = (item, desired) => { if (item.textContent !== desired) item.textContent = desired; };
  const attr = (item, key, desired) => {
    const str = String(desired);
    if (item.getAttribute(key) !== str) item.setAttribute(key, str);
  };
  const data = (key, desired) => {
    const str = String(desired);
    if (fieldset.dataset[key] !== str) fieldset.dataset[key] = str;
  };

  function sync(frame = env.frame(id(), actualBiome())) {
    const editing = editBiome();
    const editFrame = editing === frame.biomeId ? frame : env.frame(frame.planetId, editing);
    value(time, frame.hhmm); value(speed, String(frame.speed)); value(weather, editFrame.weatherOverride);
    const locked = frame.locked;
    for (const item of [time, speed, weather, pause, ...presetButtons])
      if (item.disabled !== locked) item.disabled = locked;
    attr(pause, 'aria-pressed', frame.paused); attr(lock, 'aria-pressed', frame.locked);
    txt(pause, frame.paused ? '继续环境时间' : '暂停环境时间');
    txt(lock, frame.locked ? '解锁光照与天气' : '锁定光照与天气');
    txt(status, frame.planetId + ' · ' + getBiomeName(frame.biomeId) + ' · ' + frame.hhmm
      + ' · ' + (WEATHER_LABELS[frame.weather] ?? frame.weather)
      + ' · ' + (frame.locked ? '环境已锁定' : frame.paused ? '环境已暂停' : '环境 ' + frame.speed + '×'));
    data('planetId', frame.planetId); data('biomeId', frame.biomeId); data('phase', frame.phase);
    data('editBiomeId', editing); data('editWeatherOverride', editFrame.weatherOverride);
    data('time', frame.hhmm); data('weather', frame.weather); data('weatherOverride', frame.weatherOverride);
    data('locked', frame.locked); data('paused', frame.paused); data('speed', frame.speed); data('persistence', frame.persistence);
    return frame;
  }

  function apply(action) {
    const result = env.apply(id(), { biomeId: editBiome(), ...action });
    const current = sync();
    const msg = !result.ok
      ? (result.reason === 'locked' ? '请先解锁环境再调节。' : '此环境设置无法应用。')
      : !result.persisted ? '设置仅在本次浏览生效，无法保存在此浏览器。' : '';
    notice.hidden = !msg;
    txt(notice, msg);
    onChange(current, { action, result });
  }
  for (const [key, preset] of Object.entries(PRESETS)) {
    const button = element('button', { type: 'button', id: 'preset-' + key,
      'data-env-preset': key }, preset.label);
    presets.append(button); presetButtons.push(button);
    listen(button, 'click', () => apply({ type: 'preset', preset: key }));
  }
  listen(time, 'change', () => {
    const phase = clockToPhase(time.value);
    if (phase === null) sync();
    else apply({ type: 'time', phase });
  });
  listen(speed, 'change', () => apply({ type: 'speed', speed: Number(speed.value) }));
  listen(weather, 'change', () => apply({ type: 'weather', weather: weather.value }));
  listen(pause, 'click', () => apply({ type: 'pause', paused: !env.frame(id(), actualBiome()).paused }));
  listen(lock, 'click', () => apply({ type: 'lock', locked: !env.frame(id(), actualBiome()).locked }));
  if (target) listen(target, 'change', () => sync());
  root.append(fieldset);
  sync();

  return Object.freeze({
    sync, element: fieldset,
    destroy() {
      for (const [item, type, fn] of wires) item.removeEventListener(type, fn);
      fieldset.remove();
    },
  });
}
