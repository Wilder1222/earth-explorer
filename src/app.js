import {heritageUI} from './engine/heritage.js';
import {mapNames} from './engine/map-names.js';
import {placePin} from './engine/map-markers.js';
import {showcases} from './engine/world-sites.js';
import {parseCoordinate, siteAt, placeFromFeature} from './engine/geography.js';
import {villages} from './engine/places.js';
import {makeAssetProvider} from './assets.js';
import {discoveryAnchors, validateSave} from './core.js';
import {createRenderer} from './engine/continuous.js';
import {landmarkSites} from './engine/models.js';
import {decorate, localize, chartPlot} from './interface.js';
import {home, cover, pose, path, alpineTour, separation} from './engine/navigation.js';
import {R, wrap, smooth, mix} from './engine/stream.js';
import sites from './atlas.json' with {type: 'json'};

const $ = (id) => document.getElementById(id);
const all = (q) => document.querySelectorAll(q);
const SAVE_KEY = 'earth-explorer-p0';
const clamp = (n, a, b) => Math.max(a, Math.min(b, n));
const meters = new Intl.NumberFormat('zh-CN', {maximumFractionDigits: 0});
const reduced = matchMedia('(prefers-reduced-motion:reduce)');
const two = (n) => String(n).padStart(2, '0');
const RAD = Math.PI / 180;

const source =
  '全球基底为 NOAA ETOPO 2022、NASA 地表、云层与夜光。视野内逐级加载 Mapzen 高程和 EOX 卫星影像。珠峰与阿尔卑斯使用 Copernicus DEM，法国重点区使用 IGN 航拍和地理要素。网络缓慢时保留已载入的较粗数据。';
const names = ['Eiffel Tower', 'Colosseum', 'Mont Blanc', 'Aiguille du Midi'];
landmarkSites.forEach((s, i) => {
  s.en = names[i];
  s.kind = '地标';
  s.key = names[i];
});
const routes = [
  cover,
  ...sites.slice(0, 2),
  landmarkSites[0],
  ...sites.slice(2),
  ...landmarkSites.slice(1),
  ...villages,
  ...showcases,
];
decorate();
async function start() {
  $('source-description').textContent = source;
  $('mode').textContent = 'Web · 连续缩放';
  const assets = makeAssetProvider({manifest: globalThis.PlanetManifest, mode: 'web'});
  const [countries, bytes, geography, heritageData] = await Promise.all([
    assets.loadJSON('countries.json'),
    assets.loadBinary('countries.bin'),
    assets.loadJSON('geography.json'),
    assets.loadJSON('heritage.json'),
  ]);
  const raster = new Uint8Array(bytes);
  if (raster.length !== countries.width * countries.height || geography.schemaVersion !== 1)
    throw Error('地理资源规格不一致');
  localize(countries.countries);
  const canvas = $('globe');

  let frame = 0,
    timer = 0,
    lastTime = 0,
    toast = 0,
    zoomTarget = null,
    flight = null,
    hit = null,
    site = cover,
    index = 0,
    info = null,
    goal = pose(cover).d;
  const pointers = new Map();
  const state = {
    ...pose(cover),
    style: 'mini',
    heightScale: 1,
    lightAngle: 46,
    showClouds: true,
    showVegetation: true,
    showLabels: true,
    weatherMotion: !reduced.matches,
    auto: false,
    time: 0,
    traceRow: null,
    traceX: 0.5,
  };
  const cameraView = new URLSearchParams(location.search).get('view')?.split(',').map(Number);
  if (cameraView?.length === 5 && cameraView.every(Number.isFinite)) {
    const [lon, lat, d, bearing, tilt] = cameraView;
    Object.assign(state, {
      lon: wrap(lon),
      lat: clamp(lat, -85, 85),
      d: clamp(d, 38, 31500000),
      bearing: wrap(bearing),
      tilt: clamp(tilt, 0, 86),
    });
    goal = state.d;
  }
  const renderer = await createRenderer(canvas, assets, requestFrame);
  $('backend').textContent = renderer.name;
  const anchors = discoveryAnchors(raster, countries.width, countries.height);
  const regions = countries.countries.slice(1).filter((country) => anchors.has(+country.id));
  let save = {schemaVersion: 1, discoveredIds: []};
  try {
    const saved = localStorage.getItem(SAVE_KEY);
    if (saved) save = validateSave(JSON.parse(saved));
  } catch {
    /* File storage may be disabled. */
  }

  const pins = sites.map((s) => {
    const pin = document.createElement('button');
    pin.className = 'pin';
    pin.setAttribute('aria-label', '定位' + s.name);
    const label = document.createElement('span');
    label.textContent = s.name;
    pin.append(label);
    pin.onclick = () => visit(s);
    $('pins').append(pin);
    return pin;
  });

  function notify(message, stay = false) {
    clearTimeout(toast);
    $('status').textContent = message;
    $('status').hidden = false;
    if (!stay) toast = setTimeout(() => ($('status').hidden = true), 2300);
  }
  function persist() {
    const found = regions.filter((c) => save.discoveredIds.includes(c.id));
    $('count').textContent = found.length;
    $('stats').textContent =
      '已发现 ' + found.length + ' / ' + regions.length + ' 个地区。点击地球陆地或搜索地区，记录你的足迹。';
    $('visited').replaceChildren(
      ...found.map((c) => row(c.name, c.iso === '-99' ? '' : c.iso, () => countryTrip(c))),
    );
    try {
      localStorage.setItem(SAVE_KEY, JSON.stringify(save));
    } catch {
      /* Import and export stay available. */
    }
  }
  const slips = [...villages, landmarkSites[2], landmarkSites[3], sites[1]].map((p, i) => {
    const label = document.createElement('button');
    label.className = 'slip';
    label.textContent = i === 6 ? '阿尔沃河' : i === 5 ? '南针峰' : i === 4 ? '勃朗峰' : p.name;
    label.title = p.en;
    label.dataset.place = p.id;
    label.style.setProperty('--turn', [-3, 3, -4, 1, -6, 3, -5][i] + 'deg');
    label.onclick = () => visit(p);
    $('cartography').append(label);
    return {p, label};
  });
  const heritage = heritageUI(heritageData, renderer, visit, requestFrame, state, [
    landmarkSites[0],
    landmarkSites[1],
    landmarkSites[3],
  ]);
  const requested = new URLSearchParams(location.search).get('site');
  const match = requested && [...heritage.list, ...routes].find((p) => p.id === requested);
  if (match && !cameraView) {
    site = match.edition && new URLSearchParams(location.search).get('near')==='1' ? heritage.closeView(match) : match;
    index = Math.max(0, routes.indexOf(site));
    Object.assign(state, pose(site));
    goal = state.d;
  }
  // A view URL supplies just a camera. Resolve the card from that location.
  const nearbyModel = () =>
    showcases.find((p) => p.carved && separation(p, state) < Math.max(18, p.radius * 0.92));
  const byId = new Map(heritage.list.map((p) => [p.uid, p]));
  if (cameraView?.length === 5 && cameraView.every(Number.isFinite)) {
    site = nearbyModel() || {
      ...siteAt(state.lon, state.lat, '当前位置', '自由探索', Math.min(2600, state.d)),
      free: true,
    };
    index = Math.max(0, routes.indexOf(site));
  }
  const placeLabels = mapNames(renderer, $('cartography'), visit, heritage.list);
  let nearestName;
  function positionSlips() {
    const show = state.showLabels && state.style === 'mini' && state.d > 310 && state.d < 190000;
    $('cartography').hidden = !show;
    nearestName = null;
    if (!show) return;
    const alpine = state.d < 53000 && Math.abs(state.lat - 45.9) < 0.16 && Math.abs(state.lon - 6.8) < 0.26;
    const boxes = [];
    const card = $('story').getBoundingClientRect();
    for (const {p, label} of slips) {
      label.hidden = true;
      if (!alpine || state.d < 1200) continue;
      const q = renderer.project(p, state);
      if (!q || q.facing < 0.12) continue;
      const {x, y} = q;
      if (
        x < 52 ||
        y < (innerWidth < 882 ? 143 : 117) ||
        x > innerWidth - 86 ||
        y > innerHeight - 85 ||
        (x < card.right + 55 && y > card.top - 20 && y < card.bottom + 50) ||
        boxes.some((b) => Math.abs(b.x - x) < 117 && Math.abs(b.y - y) < 65)
      )
        continue;
      boxes.push(q);
      label.hidden = false;
      label.style.transform =
        'translate(' + x.toFixed(1) + 'px,' + y.toFixed(1) + 'px) translate(-50%,-120%) rotate(var(--turn))';
    }
    nearestName = placeLabels(state, site, alpine, card, boxes);
  }
  function positionPins() {
    positionSlips();

    const sample = hit && !hit.landmark && state.traceRow == null ? renderer.project(hit, state) : null;
    $('sample-marker').hidden = !sample;
    if (sample) $('sample-marker').style.transform = 'translate(' + sample.x + 'px,' + sample.y + 'px)';
    const visible = state.showLabels && state.d > 190000;
    $('pins').hidden = !visible;
    if (!visible) return;
    const boxes = [];
    for (const i of sites
      .map((_, i) => i)
      .sort((a, b) => Number(sites[b] === site) - Number(sites[a] === site))) {
      const pin = pins[i],
        point = renderer.project(sites[i], state);
      const active = sites[i] === site && !hit;
      if (
        !point ||
        point.facing < 0.28 ||
        point.x < 30 ||
        point.y < 105 ||
        point.x > innerWidth - 32 ||
        point.y > innerHeight - 98 ||
        (innerWidth > 880 && point.x < innerWidth * 0.32) ||
        (innerHeight > innerWidth && point.y > innerHeight * 0.64) ||
        boxes.some((b) => Math.abs(b.x - point.x) < 135 && Math.abs(b.y - point.y) < 42)
      ) {
        pin.hidden = true;
        continue;
      }
      boxes.push(point);
      pin.hidden = false;
      pin.classList.toggle('current', active);
      placePin(pin, point);
    }
    heritage.drawPins(site, boxes);
  }
  function requestFrame() {
    clearTimeout(timer);
    if (!frame) frame = requestAnimationFrame(draw);
  }
  function draw(now) {
    frame = 0;
    const dt = clamp(now - (lastTime || now - 16), 1, 96);
    lastTime = now;
    if (state.weatherMotion) state.time += dt * 0.001;
    if (flight) {
      flight.elapsed += dt;
      const f = flight.elapsed / flight.duration;
      Object.assign(state, flight.at(f));
      goal = state.d;
      if (flight.tour && f >= flight.over && site !== sites[1]) {
        site = sites[1];
        index = Math.max(0, routes.indexOf(site));
        story();
      }
      if (f >= 1) {
        flight = null;
        showTour(false);
      }
    } else {
      const before = state.d;
      state.d *= Math.exp(
        clamp(Math.log(goal / state.d) * (1 - Math.exp(-dt / 105)), -dt * 0.006, dt * 0.006),
      );
      if (Math.abs(state.d / goal - 1) < 0.0005) state.d = goal;
      if (zoomTarget && before > state.d) {
        const pull = 1 - state.d / before;
        state.lon = wrap(state.lon + wrap(zoomTarget.lon - state.lon) * pull);
        state.lat = clamp(mix(state.lat, zoomTarget.lat, pull), -89.95, 89.95);
        state.lift *= 1 - pull;
      }
      if (state.d === goal) zoomTarget = null;
      if (state.auto) {
        if (state.d > 200000) state.lon = wrap(state.lon + dt * 0.003);
        else state.bearing = wrap(state.bearing + dt * 0.009);
      }
    }
    state.editionId = site.uid || site.uidKey || 0;
    info = renderer.render(state, now, flight?.end);
    const near = state.d < 2500000;
    $('enter').hidden = near && !hit && state.d < pose(site).d * 3.7;
    if (near !== document.body.classList.contains('near')) {
      document.body.classList.toggle('near', near);
      story();
    }
    positionPins();
    // Change the information card only. Free navigation never triggers a flight.
    if (!hit && !flight && !state.auto && !pointers.size && state.d < 185000) {
      const moved = separation(site, state) > Math.max(220, state.d * 0.84);
      const autoName = site.free && nearestName && site.name !== nearestName.name;
      if (moved || site.free) {
        const record = byId.get(info.editionIdLoaded);
        const detected =
          (state.d < 6500 && nearbyModel()) ||
          (record &&
            separation(record, state) < Math.min(record.edition.half * 0.5, Math.max(168, state.d * 0.44)) &&
            record);
        if (detected && detected.id !== site.id) {
          site = detected;
          index = Math.max(0, routes.indexOf(site));
          story();
        } else if (!detected && (moved || autoName) && state.d === goal) {
          const name = nearestName?.name || '当前位置';
          site = {...siteAt(state.lon, state.lat, name, '自由探索', Math.min(2600, state.d)), free: true};
          index = 0;
          story();
        }
      }
    }
    $('distance').textContent =
      '视距  ' +
      (info.distance >= 1000
        ? (info.distance / 1000).toLocaleString('zh-CN', {
            maximumFractionDigits: info.distance > 100000 ? 0 : 1,
          }) + ' km'
        : meters.format(info.distance) + ' m');
    $('scene-detail').textContent =
      (info.detail ? '影像 Z' + info.detail : 'NASA 全球影像') +
      ' · ' +
      (info.dem ? '高程 Z' + info.dem : '全球高程') +
      ' · 显示起伏 ' +
      info.scale.toFixed(1) +
      '×' +
      (info.vectorZ ? ' · 地图 Z' + info.vectorZ : '') +
      (info.buildings ? ' · 建筑分部 ' + meters.format(info.buildings) : '') +
      (info.vectorFailed ? ' · 部分地图暂缺' : '') +
      (info.pending || info.vectorPending ? ' · 数据加载中' : '') +
      (info.failed ? ' · 部分瓦片暂缺，保留基础层' : '');
    if (info.editionIdLoaded && !info.editionError) {
      const r = renderer.catalog.get(info.editionIdLoaded);
      $('scene-detail').textContent +=
        ' · 遗产浮雕 ' +
        r.n +
        ' × ' +
        r.n +
        ' · 建筑分部 ' +
        r.structures +
        '（高度或层数有记录 ' +
        r.elevated +
        '，屋顶形状有记录 ' +
        r.roofs +
        '） · 示意山岩 ' +
        r.rocks +
        ' · 立面细化 ' +
        r.studio.facades +
        ' · 地貌细节 ' +
        r.studio.forms +
        (r.photo ? ' · 实景取色' : '');
    } else if (info.editionError) $('scene-detail').textContent += ' · 遗产模型加载失败';
    $('pitch').value = state.tilt;
    $('dolly').value = (1000 * Math.log(31500000 / goal)) / Math.log(31500000 / 38);
    if (hit) $('altitude').textContent = meters.format(renderer.sample(hit.lon, hit.lat)) + ' m';
    if (state.traceRow != null) {
      const lat = clamp(state.lat + info.row / RAD, -89.99, 89.99);
      chartPlot(
        Array.from({length: 257}, (_, i) => {
          const lon = wrap(state.lon + (info.halfSpan / RAD) * (i / 128 - 1));
          return {lon, lat, meters: renderer.sample(lon, lat)};
        }),
        state.traceX,
      );
    }
    window.__earthP0 = {ready: true, ...state, ...info, site: site.id, flying: !!flight};
    if (flight || goal !== state.d || state.auto || info.fading) requestFrame();
    else if (state.weatherMotion && !document.hidden) timer = setTimeout(requestFrame, 50);
  }
  function showTour(active) {
    $('voyage').setAttribute('aria-pressed', String(active));
    $('voyage').querySelector('span').textContent = active ? '停止漫游' : '漫游山谷';
  }
  $('voyage').onclick = () => {
    if (flight?.tour) {
      stop();
      requestFrame();
      return;
    }
    stop();
    closePanels();
    trace(false);
    site = cover;
    index = 0;
    dismiss();
    flight = alpineTour(state, sites[1]);
    flight.elapsed = 0;
    showTour(true);
    requestFrame();
  };
  function stop() {
    if (flight?.tour) showTour(false);
    flight = null;
    zoomTarget = null;
    goal = state.d;
    state.auto = false;
    $('auto').setAttribute('aria-pressed', 'false');
  }
  function fly(end) {
    stop();
    flight = path(state, end);
    flight.elapsed = 0;
    if (reduced.matches) flight.duration = 450;
    requestFrame();
  }
  function trace(on) {
    state.traceRow = on ? +$('row').value : null;
    $('trace').setAttribute('aria-pressed', String(on));
    $('profile').hidden = !on;
    document.body.classList.toggle('tracing', on);
    requestFrame();
  }
  function setMode(style) {
    if (flight?.tour) stop();
    state.style = style;
    document.body.dataset.art = style;
    if (style === 'mini') $('actions').prepend($('view-world'));
    else $('story').prepend($('view-world'));
    for (const b of all('[data-style]')) b.setAttribute('aria-pressed', String(b.dataset.style === style));
    $('legend').hidden = style !== 'depth';
    requestFrame();
  }
  function story() {
    const near = state.d < 2500000;
    $('view-world').hidden = !near;
    $('total').textContent = two(routes.length);
    $('current').textContent = two(index + 1);
    $('progress').style.width = ((index + 1) * 100) / routes.length + '%';
    heritage.current(hit ? null : site);
    $('story').classList.toggle('is-heritage', !!site.uid && !hit);
    $('place').textContent = hit ? hit.country?.name || '地表测读' : site.name;
    $('latin').textContent = hit ? 'Surface sample' : site.en;
    $('section-label').textContent = hit ? '测读位置' : near && site.id !== 'cover' ? site.kind : '全球图鉴';
    $('place').classList.toggle('long-name', $('place').textContent.length > 7);
    $('catalog').title = '打开全球图鉴';
    $('detail').textContent = hit ? '高程取自当前位置的可用栅格，缩放后可读取更细数据。' : site.detail;
    $('readout').hidden = $('dismiss').hidden = !hit;
    $('landmark-source').hidden = !!hit || !site.href;
    if (site.href) {
      $('landmark-source').textContent = site.source + ' ↗';
      $('landmark-source').href = site.href;
    }
    if (hit) {
      $('latitude').textContent = Math.abs(hit.lat).toFixed(5) + '°' + (hit.lat < 0 ? 'S' : 'N');
      $('longitude').textContent = Math.abs(hit.lon).toFixed(5) + '°' + (hit.lon < 0 ? 'W' : 'E');
    }
    $('pager').hidden = !!hit;
    $('enter').hidden = near && !hit && state.d < pose(site).d * 3.7;
    $('trace').hidden = !near;
    $('local-sites').replaceChildren(
      ...(hit
        ? []
        : [
            ['珠峰', sites[0]],
            ['森林河谷', sites[1]],
            ['巴黎铁塔', landmarkSites[0]],
            ['南针峰', landmarkSites[3]],
          ]
            .filter(([, p]) => p !== site)
            .map(([label, p]) => row(label, '', () => visit(p), p.id))),
    );
    requestFrame();
  }
  function choose(p) {
    if (!p) return;
    const x = clamp(Math.floor(((p.lon + 180) / 360) * countries.width), 0, countries.width - 1);
    const y = clamp(Math.floor(((90 - p.lat) / 180) * countries.height), 0, countries.height - 1);
    p.country ??= countries.countries[raster[y * countries.width + x]];
    if (!+p.country?.id) p.country = null;
    if (p.country && !save.discoveredIds.includes(p.country.id)) {
      save.discoveredIds.push(p.country.id);
      persist();
    }
    hit = p;
    story();
  }
  function visit(point) {
    closePanels();
    trace(false);
    hit = null;
    site = point;
    index = Math.max(0, routes.indexOf(site));
    if (site.id === 'mariana') setMode('depth');
    else if (state.style === 'depth' || point.uid || point.radius != null) setMode('mini');
    story();
    fly(pose(site));
  }
  function dismiss() {
    hit = null;
    story();
  }
  function leave() {
    closePanels();
    trace(false);
    dismiss();
    fly({...home, lon: state.lon, lat: state.lat});
  }
  function reset() {
    site = cover;
    index = 0;
    trace(false);
    dismiss();
    closePanels();
    fly(pose(cover));
  }
  function zoomBy(f, anchor) {
    const old = flight ? state.d : goal;
    stop();
    goal = clamp(old / f, 38, 31500000);
    if (anchor && f > 1 && (!state.lift || state.d > 2500)) {
      const point = renderer.pick(anchor.x, anchor.y);
      if (point && separation(point, state) < state.d * 1.55) zoomTarget = point;
    }
    requestFrame();
  }
  function turn(dx, dy, rotate) {
    if (rotate) {
      state.bearing = wrap(state.bearing - dx * 0.27);
      state.tilt = clamp(state.tilt + dy * 0.24, 0, 86);
    } else {
      const k = (state.d / innerHeight / R / RAD) * (1.03 - 0.23 * smooth(90000, 5000000, state.d));
      const b = state.bearing * RAD;
      dy /= Math.max(0.45, Math.cos((info?.tilt || 0) * RAD));
      state.lon = wrap(
        state.lon - ((dx * Math.cos(b) + dy * Math.sin(b)) * k) / Math.max(0.06, Math.cos(state.lat * RAD)),
      );
      state.lat = clamp(state.lat + (-dx * Math.sin(b) + dy * Math.cos(b)) * k, -89.95, 89.95);
      state.lift *= Math.exp(-Math.hypot(dx, dy) * 0.004);
    }
    requestFrame();
  }
  function countryTrip(country) {
    const {i, inset} = anchors.get(+country.id);
    const lon = (((i % countries.width) + 0.5) / countries.width - 0.5) * 360,
      lat = (0.5 - (Math.floor(i / countries.width) + 0.5) / countries.height) * 180;
    closePanels();
    trace(false);
    choose({lon, lat, country});
    fly({...home, lon, lat, d: inset > 1 ? 4000000 : 950000});
  }
  function motion(value) {
    state.weatherMotion = value;
    $('weather-motion').checked = value;
    requestFrame();
  }
  function syncPreference() {
    stop();
    motion(!reduced.matches);
  }
  function auto(value) {
    state.auto = value;
    $('auto').setAttribute('aria-pressed', String(value));
    requestFrame();
  }
  function focusLandmark(s) {
    visit(s);
  }
  function row(name, caption, action, id) {
    const button = document.createElement('button');
    const small = document.createElement('small');
    small.textContent = caption;
    button.append(name, small);
    if (id) button.dataset.site = id;
    button.onclick = action;
    return button;
  }
  let searchController;
  function closePanels() {
    searchController?.abort();
    $('drawer').hidden = $('results').hidden = true;
    requestFrame();
    $('search').setAttribute('aria-expanded', 'false');
    $('search').value = '';
    $('search').blur();
    for (const b of all('[data-panel]')) b.setAttribute('aria-expanded', 'false');
  }
  for (const b of all('[data-panel]')) {
    const id = b.dataset.panel;
    b.setAttribute('aria-controls', id);
    b.onclick = () => {
      const opened = !$(id).hidden && !$('drawer').hidden;
      closePanels();
      if (opened) return;
      for (const s of all('#drawer section')) s.hidden = s.id !== id;
      $('drawer').hidden = false;
      $('drawer').scrollTop = 0;
      b.setAttribute('aria-expanded', 'true');
    };
  }
  $('close-panel').onclick = closePanels;
  document.addEventListener('pointerdown', (event) => {
    if (!event.target.closest('#drawer,#search-box,[data-panel]')) closePanels();
  });
  $('destinations').replaceChildren(
    ...[cover, ...showcases, ...sites, ...villages].map((s) => {
      const entry = row(s.name, s.kind, () => visit(s));
      entry.dataset.destination = s.id;
      return entry;
    }),
  );
  $('landmark-guide').replaceChildren(
    ...landmarkSites.map((s) => row(s.name, '↗', () => focusLandmark(s), s.id)),
  );
  const entries = [
    ...[cover, ...showcases, ...sites, ...villages].map((s) => [
      s.name,
      s.kind,
      s.en + ' ' + (s.key || ''),
      () => visit(s),
    ]),
    ...landmarkSites.map((s) => [s.name, '地标', s.id + ' ' + s.en, () => focusLandmark(s)]),
    ...regions.map((c) => [c.name, '地区', c.sourceName + ' ' + c.iso, () => countryTrip(c)]),
    ...heritage.list.map((p) => [
      p.name,
      p.kind + ' · ' + p.region.split('、')[0],
      p.key + ' ' + p.region + ' ' + p.uid + ' ' + p.en,
      () => visit(p),
    ]),
  ];
  const search = $('search');
  let active = 0;
  const library = new Map();
  async function searchWorld(q) {
    const box = $('results');
    const tell = (text) => {
      const msg = document.createElement('p');
      msg.textContent = text;
      box.replaceChildren(msg);
    };
    const controller = new AbortController();
    searchController?.abort();
    searchController = controller;
    tell('正在查找全球地名…');
    try {
      if (!library.has(q)) {
        const url = 'https://photon.komoot.io/api/?limit=8&q=' + encodeURIComponent(q);
        const r = await fetch(url, {
          referrerPolicy: 'no-referrer',
          signal: AbortSignal.any([controller.signal, AbortSignal.timeout(9500)]),
        });
        if (!r.ok) throw Error('Service unavailable');
        const places = (await r.json()).features.map(placeFromFeature).filter(Boolean);
        if (controller.signal.aborted) return;
        library.set(q, places);
      }
      const places = library.get(q);
      if (!places.length) {
        tell('没有匹配地点。试试城市名或输入纬度, 经度。');
        return;
      }
      box.replaceChildren(...places.map((p) => row(p.name, p.kind, () => visit(p))));
      active = 0;
      box.firstChild.classList.add('active');
      box.scrollTop = 0;
    } catch {
      if (!controller.signal.aborted) tell('地名服务暂时不可用。可用纬度, 经度直接定位。');
    }
  }
  function results() {
    searchController?.abort();
    const query = search.value.trim().toLowerCase();
    const box = $('results');
    const matches = entries
      .filter(([name, kind, key]) => (name + ' ' + kind + ' ' + key).toLowerCase().includes(query))
      .sort((a, b) => Number(b[0] === query) - Number(a[0] === query))
      .slice(0, 22);
    const coords = parseCoordinate(query);
    if (coords)
      matches.unshift(['飞往坐标', query, '', () => visit(siteAt(coords.lon, coords.lat, '坐标定位'))]);
    else if (query)
      matches.push([
        '在全球查找「' + search.value.trim().slice(0, 30) + '」',
        'Photon ↗',
        '',
        () => searchWorld(query),
      ]);
    box.scrollTop = 0;
    box.replaceChildren(...matches.map(([name, kind, , action]) => row(name, kind, action)));

    if (!query) {
      const help = document.createElement('p');
      help.textContent = '输入地名，或输入纬度, 经度。例如 30.25, 120.15';
      box.prepend(help);
    }
    active = 0;
    box.querySelector('button')?.classList.add('active');
    box.hidden = false;
    $('drawer').hidden = true;
    search.setAttribute('aria-expanded', 'true');
  }
  search.oninput = search.onfocus = results;
  search.onkeydown = (event) => {
    const buttons = all('#results button');
    if (!buttons.length || event.isComposing) return;
    if (event.key === 'Enter') {
      event.preventDefault();
      buttons[active].click();
    }
    if (['ArrowDown', 'ArrowUp'].includes(event.key)) {
      event.preventDefault();
      buttons[active].classList.remove('active');
      active = (active + (event.key === 'ArrowUp' ? -1 : 1) + buttons.length) % buttons.length;
      buttons[active].classList.add('active');
      buttons[active].scrollIntoView({block: 'nearest'});
    }
  };
  document.addEventListener('keydown', (event) => {
    if (event.key === '/' && !event.target.matches('input,select')) {
      event.preventDefault();
      search.focus();
    }
    if (event.key !== 'Escape') return;
    if (flight?.tour) {
      stop();
      requestFrame();
      return;
    }
    if (!$('drawer').hidden || !$('results').hidden) closePanels();
    else if (state.traceRow != null) trace(false);
    else if (hit) dismiss();
    else if (state.d < 2500000) leave();
    else reset();
  });

  $('home').onclick = () => {
    reset();
    setMode('mini');
    light(46);
  };
  $('view-world').onclick = leave;
  $('enter').onclick = () => {
    if (!hit) visit(site);
    else {
      closePanels();
      fly({...pose(hit), d: Math.min(3800, Math.max(70, state.d * 0.21))});
    }
  };
  $('next').onclick = () => (site.uid ? heritage.step(site, 1) : visit(routes[(index + 1) % routes.length]));
  $('prev').onclick = () =>
    site.uid ? heritage.step(site, -1) : visit(routes[(index + routes.length - 1) % routes.length]);
  $('dismiss').onclick = dismiss;
  $('reset').onclick = reset;
  $('auto').onclick = () => {
    const was = state.auto;
    stop();
    auto(!was);
  };
  $('zoom-in').onclick = () => zoomBy(1.42);
  $('zoom-out').onclick = () => zoomBy(1 / 1.42);
  $('random').onclick = () => {
    const unseen = regions.filter((c) => !save.discoveredIds.includes(c.id));
    const pool = unseen.length ? unseen : regions;
    countryTrip(pool[Math.floor(Math.random() * pool.length)]);
  };
  $('full').onclick = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await document.documentElement.requestFullscreen();
    } catch {
      notify('此浏览器未提供全屏权限');
    }
  };
  document.onfullscreenchange = () => {
    $('full').title = document.fullscreenElement ? '退出全屏' : '全屏';
    $('full').setAttribute('aria-label', $('full').title);
  };
  for (const b of all('[data-style]')) b.onclick = () => setMode(b.dataset.style);
  function light(deg) {
    $('angle').textContent = deg + '°';
    $('sun').value = deg;
    state.lightAngle = deg;
    requestFrame();
  }
  for (const b of all('[data-angle]')) b.onclick = () => light(+b.dataset.angle);
  $('sun').oninput = (e) => light(+e.target.value);

  $('dolly').oninput = (e) => {
    stop();
    goal = 31500000 * Math.pow(38 / 31500000, +e.target.value / 1000);
    requestFrame();
  };
  $('height-scale').replaceChildren(...[1, 1.5, 2, 3].map((n) => new Option(n + '×', n)));
  $('height-scale').onchange = (e) => {
    state.heightScale = +e.target.value;
    requestFrame();
  };
  $('pitch').oninput = (e) => {
    stop();
    state.tilt = +e.target.value;
    requestFrame();
  };
  $('weather-motion').onchange = (e) => motion(e.target.checked);
  for (const [id, key] of [
    ['cloud-layer', 'showClouds'],
    ['forest-layer', 'showVegetation'],
    ['labels', 'showLabels'],
  ]) {
    $(id).onchange = (e) => {
      state[key] = e.target.checked;
      requestFrame();
    };
  }
  reduced.addEventListener('change', syncPreference);
  document.addEventListener('visibilitychange', () => {
    lastTime = 0;
    clearTimeout(timer);
    if (!document.hidden) requestFrame();
  });

  document.addEventListener('keydown', (e) => {
    if (e.target.matches('input,select') || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key.toLowerCase() === 'h') {
      document.body.classList.toggle('clean');
      requestFrame();
    }
    if (e.key === 'Escape') {
      document.body.classList.remove('clean');
      requestFrame();
    }
  });
  canvas.oncontextmenu = (e) => e.preventDefault();
  canvas.ondblclick = (e) => {
    const p = renderer.pick(e.clientX, e.clientY);
    if (!p) return;
    dismiss();
    fly({...pose(p), d: clamp(state.d * 0.145, 45, 1200000), bearing: state.bearing, tilt: state.tilt});
  };
  $('trace').onclick = () => trace(state.traceRow == null);
  $('end-trace').onclick = () => trace(false);
  $('row').oninput = () => trace(true);
  $('chart').onpointermove = $('chart').onpointerdown = (e) => {
    state.traceX = clamp(e.offsetX / $('chart').clientWidth, 0, 1);
    requestFrame();
  };
  $('chart').onkeydown = (e) => {
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
      e.preventDefault();
      state.traceX = clamp(state.traceX + (e.key === 'ArrowRight' ? 0.01 : -0.01), 0, 1);
      requestFrame();
    }
  };

  function pinch() {
    const [a, b] = pointers.values();
    return Math.max(5, Math.hypot(a.x - b.x, a.y - b.y));
  }
  canvas.onpointerdown = (e) => {
    if (![0, 2].includes(e.button) || pointers.size >= 2) return;
    stop();
    canvas.focus({preventScroll: true});
    canvas.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, {
      x: e.clientX,
      y: e.clientY,
      orbit: e.button === 2 || e.shiftKey,
      travel: 0,
      t: e.timeStamp,
      vx: 0,
      vy: 0,
    });
    if (pointers.size === 2) for (const p of pointers.values()) p.travel = 10;
  };
  canvas.onpointermove = (e) => {
    const p = pointers.get(e.pointerId);
    if (!p) return;
    const previous = pointers.size === 2 ? pinch() : 0;
    const dx = e.clientX - p.x,
      dy = e.clientY - p.y,
      dt = Math.max(8, e.timeStamp - p.t);
    p.x = e.clientX;
    p.y = e.clientY;
    p.t = e.timeStamp;
    p.travel += Math.hypot(dx, dy);
    if (previous) {
      const [first, second] = pointers.values();
      zoomBy(pinch() / previous, {x: (first.x + second.x) / 2, y: (first.y + second.y) / 2});
      return;
    }
    if (p.travel >= 5) {
      turn(dx, dy, p.orbit);
      p.vx = dx / dt;
      p.vy = dy / dt;
      requestFrame();
    }
  };

  canvas.onpointerup = (e) => {
    const p = pointers.get(e.pointerId);
    pointers.delete(e.pointerId);
    if (!p || pointers.size || p.orbit) return;
    if (p.travel < 5) choose(renderer.pick(e.clientX, e.clientY));
  };
  canvas.onlostpointercapture = canvas.onpointercancel = (e) => pointers.delete(e.pointerId);
  function wheelZoom(e) {
    e.preventDefault();
    zoomBy(Math.exp(-e.deltaY * ([1, 16, 96][e.deltaMode] ?? 1) * 0.00245), {x: e.clientX, y: e.clientY});
  }
  for (const layer of [canvas, $('pins'), $('cartography')])
    layer.addEventListener('wheel', wheelZoom, {passive: false});
  canvas.onkeydown = (e) => {
    const actions = {
      ArrowLeft: () => turn(-45, 0),
      ArrowRight: () => turn(45, 0),
      ArrowUp: () => turn(0, -38),
      ArrowDown: () => turn(0, 38),
      '+': () => zoomBy(1.35),
      '=': () => zoomBy(1.35),
      '-': () => zoomBy(1 / 1.35),
      Home: reset,
    };
    if (!Object.hasOwn(actions, e.key)) return;
    e.preventDefault();
    stop();
    actions[e.key]();
    requestFrame();
  };
  document.body.dataset.view = 'world';
  setMode('mini');
  light(46);
  motion(!reduced.matches);
  closePanels();
  $('status').hidden = true;
  $('export').onclick = () => {
    const link = document.createElement('a');
    const url = URL.createObjectURL(new Blob([JSON.stringify(save, null, 2)], {type: 'application/json'}));
    link.href = url;
    link.download = 'earth-explorer-save.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  $('import').onchange = async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    try {
      save = validateSave(JSON.parse(await file.text()));
      persist();
      notify('存档已导入');
    } catch {
      notify('存档无效');
    }
    event.target.value = '';
  };

  const observer = new ResizeObserver(() => {
    requestFrame();
  });
  observer.observe(canvas);
  window.addEventListener('pagehide', (event) => {
    if (event.persisted) return;
    observer.disconnect();
    clearTimeout(timer);
    cancelAnimationFrame(frame);
    renderer.dispose();
    assets.clear();
  });
  story();
  persist();
  cancelAnimationFrame(frame);
  draw(performance.now());
  $('status').textContent = '地形就绪';
  $('explorer').classList.add('booted');
  $('explorer').removeAttribute('inert');
}

function showFailure(error) {
  $('status').hidden = false;
  $('status').textContent = '渲染失败，' + error.message;
  $('detail').textContent = error.message;
  window.__earthP0 = {ready: false, error: error.message};
  console.error(error);
}

start().catch(showFailure);
