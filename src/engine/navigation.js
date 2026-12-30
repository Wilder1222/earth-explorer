import {R, RAD, mix, clamp, smooth, wrap} from './stream.js';

export const home = {lon: 86.92521, lat: 27.98883, d: 15900000, bearing: 0, tilt: 68, lift: 0};
export const cover = {
  id: 'cover',
  name: '勃朗峰山谷',
  en: 'Mont Blanc · Haute-Savoie',
  kind: '法国 · 阿尔卑斯',
  lon: 6.812,
  lat: 45.886,
  key: '立体地图 手绘 山谷 阿尔沃河 阿尔卑斯',
  detail: '沿阿尔沃河向上游，经过林地与村落，近看勃朗峰的冰雪山脊。',
};
export const destinations = {
  cover: [16900, -96, 55, 0],
  chamonix: [2900, -42, 46, 0],
  houches: [2450, -112, 42, 0],
  servoz: [3300, -57, 42, 0],
  passy: [3250, -32, 44, 0],
  everest: [4250, 18, 80, 0],
  arve: [293, -46, 58, 0],
  alps: [7300, 153, 74, 0],
  paris: [620, -25, 73, 138],
  rome: [386, 26, 64, 19],
  aiguille: [445, -39, 69, 47],
  'mont-blanc': [4650, 127, 72, 0],
  amazon: [12700, 39, 58, 0],
  hawaii: [106000, -28, 66, 0],
  mariana: [249000, 25, 44, 0],
  andes: [27700, 19, 68, 0],
  sahara: [97000, 0, 51, 0],
  rift: [123000, 0, 55, 0],
  iceland: [175000, 0, 60, 0],
  greenland: [256000, 0, 41, 0],
};
export function pose(point) {
  const [d, bearing, tilt, lift] = point.pose || destinations[point.id] || [4500, 0, 64, 0];
  return {lon: point.lon, lat: point.lat, d, bearing, tilt, lift};
}
export function separation(a, b) {
  const x = Math.sin(((a.lat - b.lat) * RAD) / 2),
    y = Math.sin(((a.lon - b.lon) * RAD) / 2);
  return 2 * R * Math.asin(Math.sqrt(clamp(x * x + y * y * Math.cos(a.lat * RAD) * Math.cos(b.lat * RAD))));
}
// Move laterally while high enough to see both endpoints. Deceleration at
// both ends is logarithmic in metres, including all interrupted flights.
export function path(from, to) {
  const a = {...from},
    b = {...to},
    span = separation(a, b);
  const peak = Math.max(a.d, b.d, Math.min(17500000, span * 1.1));
  const up = Math.log(peak / a.d),
    down = Math.log(peak / b.d);
  const pan = clamp((2.5 * span) / peak, 0.05, 3);
  const len = up + down + pan;
  const duration = clamp(850 + len * 465, 900, 8800);
  return {
    duration,
    end: b,
    at(t) {
      if (t >= 1) return b;
      const x = (t - (Math.sin(2 * Math.PI * t) * 0.68) / (Math.PI * 2)) * len;
      const f = smooth(Math.max(0, up - 1.3), Math.min(len, up + pan + 1.3), x);
      const y = Math.max(0, up - x, x - up - pan);
      const d = peak * Math.exp(-y);
      const turn = smooth(0, 1, t);
      return {
        d,
        lon: wrap(a.lon + wrap(b.lon - a.lon) * f),
        lat: mix(a.lat, b.lat, f),
        bearing: a.bearing + wrap(b.bearing - a.bearing) * turn,
        tilt: mix(a.tilt, b.tilt, turn),
        lift: mix(a.lift, b.lift, turn),
      };
    },
  };
}
// One continuous flight. Slow down at the full globe and at the overview so
// the river and the surrounding ridges remain legible during the descent.
export function alpineTour(from, river) {
  const orbit = {...home, lon: cover.lon, lat: cover.lat};
  const valley = pose(cover);
  const end = pose(river);
  const rise = path(from, orbit);
  const descent = path(orbit, valley);
  const landing = path(valley, end);
  const above = rise.duration * 1.18;
  const over = above + 6620;
  const duration = over + 5320;
  // Ease just the ends. The logarithmic path already smooths the middle.
  const ease = (t) => {
    const z = clamp(t, 0, 1);
    const x = Math.min(z, 1 - z),
      w = 0.12;
    const k = (x < w ? (0.5 * x * x) / w : x - 0.5 * w) / (1 - w);
    return z < 0.5 ? k : 1 - k;
  };
  return {
    duration,
    end,
    tour: true,
    over: over / duration,
    at(t) {
      const ms = t * duration;
      if (ms < above) return rise.at(ease(ms / above));
      if (ms < over) return descent.at(ease((ms - above - 560) / (over - above - 560)));
      if (t >= 1) return end;
      return landing.at(ease((ms - over - 380) / (duration - over - 380)));
    },
  };
}
