const paths = {
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM15.5 15.5l6 6',
  passport:
    'M6 2h12a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2ZM16 10a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM8 10h8M12 6q-3 4 0 8 3-4 0-8M9 18h6',
  full: 'M9 4H4v5m11-5h5v5M4 15v5h5m6 0h5v-5',
  left: 'M14.5 5l-7 7 7 7',
  right: 'M9.5 5l7 7-7 7',
  down: 'M5 9l7 7 7-7',
  arrow: 'M3 12h17m-7-7 7 7-7 7',
  compass: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM17 7l-3 7-7 3 3-7Z',
  profile: 'M3 3v18h19M5 16l4-7 3 3 5-7 5 10',
  plus: 'M12 4v16M4 12h16',
  minus: 'M4 12h16',
  close: 'M5 5l14 14M5 19 19 5',
  layers: 'M2 8l10-5 10 5-10 5ZM2 12l10 5 10-5M2 16l10 5 10-5',
  target:
    'M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0ZM12 2v4m0 12v4M2 12h4m12 0h4M14 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z',
  orbit: 'M19 12a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM4 12c-9 6 3 8 13 3 8-4 5-7 2-7m-2 4 1 3-2 3',
  shuffle: 'M3 5h2c5 0 7 14 12 14h4m-3-3 3 3-3 3M3 19h2q2 0 4-4m5-7q2-3 4-3h3m-3-3 3 3-3 3',
  globe: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM3 9l6 2 2 4 3 1v5M9 3q4 4 0 6l-1 2m11-5-4 3 2 4 5-1',
  mountain: 'M2 20 11 4l5 9 2-3 5 10ZM7 12l3 1 2-2 3 1',
  contour:
    'M4 18C-1 10 5 4 10 3q9-3 11 7c2 10-11 15-17 8ZM7 16c-4-4 0-9 4-10s7 3 6 7-7 6-10 3ZM10 13c-1-3 4-5 4-2s-3 4-4 2Z',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM9 9a3 3 0 1 1 5 2q-2 1-2 3m0 3h.01',
};
export function decorate() {
  for (const el of document.querySelectorAll('[data-icon]')) {
    el.setAttribute('aria-hidden', 'true');
    el.innerHTML = '<svg viewBox="0 0 24 24"><path d="' + paths[el.dataset.icon] + '"/></svg>';
  }
  const sky = document.getElementById('sky');
  new ResizeObserver(() => {
    const dpr = Math.min(2, devicePixelRatio);
    const w = (sky.width = Math.round(innerWidth * dpr)),
      h = (sky.height = Math.round(innerHeight * dpr));
    const ctx = sky.getContext('2d');
    let seed = 1159;
    const roll = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
    for (let i = 0; i < (w * h) / (735 * dpr * dpr); i++) {
      const x = roll() * w,
        y = roll() * h,
        d = roll() ** 5;
      ctx.fillStyle = 'rgba(198,219,255,' + (0.16 + d * 0.65) + ')';
      ctx.beginPath();
      ctx.arc(x, y, (0.31 + d * 0.74) * dpr, 0, Math.PI * 2);
      ctx.fill();
      if (d > 0.96) {
        const a = ctx.createRadialGradient(x, y, 0, x, y, 6 * dpr);
        a.addColorStop(0, '#92bbff59');
        a.addColorStop(1, '#4287ff00');
        ctx.fillStyle = a;
        ctx.fillRect(x - 6 * dpr, y - 6 * dpr, 12 * dpr, 12 * dpr);
      }
    }
  }).observe(sky);
}

// Natural Earth fixture order. Use the browser's localized territory names.
const codes =
  'FJ TZ EH CA US KZ UZ PG ID AR CL CD SO KE SD TD HT DO RU BS FK NO GL TF TL ZA LS MX UY BR BO PE CO PA CR NI HN SV GT BZ VE GY SR FR EC PR JM CU ZW BW NA SN ML MR BJ NE NG CM TG GH CI GN GW LR SL BF CF CG GA GQ ZM MW MZ SZ AO BI IL LB MG PS GM TN DZ JO AE QA KW IQ OM VU KH TH LA MM VN KP KR MN IN BD BT NP PK AF TJ KG TM IR SY AM SE BY UA PL AT HU MD RO LT LV EE DE BG GR TR AL HR CH LU BE NL PT ES IE NC SB NZ AU LK CN TW IT DK GB IS AZ GE PH MY BN SI FI SK CZ ER JP PY YE SA AQ -- CY MA EG LY ET DJ -- UG RW BA MK RS ME XK TT SS'.split(
    ' ',
  );
export function localize(list) {
  const names = new Intl.DisplayNames('zh-CN', {type: 'region'});
  const exceptions = {161: '塞浦路斯北部', 168: '索马里兰', 175: '科索沃地区', 141: '中国台湾'};
  for (const country of list.slice(1)) {
    country.name = exceptions[country.id] || names.of(codes[Number(country.id) - 1]);
  }
}

export function chartPlot(points, where) {
  const chart = document.getElementById('chart');
  const w = chart.clientWidth,
    h = chart.clientHeight;
  if (!w || !h || !points) return;
  const scale = Math.min(2, devicePixelRatio);
  chart.width = w * scale;
  chart.height = h * scale;
  const ctx = chart.getContext('2d');
  ctx.scale(scale, scale);
  const samples = points.map((p) => p.meters);
  const lo = Math.min(...samples),
    hi = Math.max(...samples);
  const y = (v) => h - 7 - ((v - lo) / (hi - lo || 1)) * (h - 16);
  const idx = Math.round(where * (points.length - 1)),
    point = points[idx];
  const fmt = (n) => Math.round(n).toLocaleString('zh-CN');
  const span = Math.abs(points.at(-1).lon - points[0].lon);
  const km = (6371 * Math.cos((point.lat * Math.PI) / 180) * Math.min(span, 360 - span) * Math.PI) / 180;
  document.getElementById('range').textContent =
    '沿纬线 ' + km.toFixed(1) + ' km　最低 ' + fmt(lo) + ' m　最高 ' + fmt(hi) + ' m';
  document.getElementById('trace-value').textContent =
    fmt(point.meters) +
    ' m　' +
    Math.abs(point.lat).toFixed(2) +
    '°' +
    (point.lat < 0 ? 'S' : 'N') +
    ' ' +
    Math.abs(point.lon).toFixed(2) +
    '°' +
    (point.lon < 0 ? 'W' : 'E');
  ctx.beginPath();
  for (let i = 0; i < samples.length; i++) ctx.lineTo((i * w) / (samples.length - 1), y(samples[i]));
  ctx.strokeStyle = '#efce94';
  ctx.lineWidth = 1.4;
  ctx.stroke();
  ctx.lineTo(w, h);
  ctx.lineTo(0, h);
  const fill = ctx.createLinearGradient(0, 0, 0, h);
  fill.addColorStop(0, '#ebc89075');
  fill.addColorStop(1, '#ebc89005');
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.fillStyle = '#fff2cc';
  ctx.fillRect(w * where, 0, 1, h);
  ctx.beginPath();
  ctx.arc(w * where, y(point.meters), 3.3, 0, Math.PI * 2);
  ctx.fill();
}
