import * as T from 'three';

export const R = 6371000,
  RAD = Math.PI / 180;
export const clamp = (n, a = 0, b = 1) => Math.max(a, Math.min(b, n));
export const mix = (a, b, t) => a + (b - a) * t;
export const smooth = (a, b, n) => {
  const f = clamp((n - a) / (b - a));
  return f * f * (3 - 2 * f);
};
export const wrap = (d) => ((((d + 180) % 360) + 360) % 360) - 180;
export const merc = (lon, lat) => [
  lon / 360 + 0.5,
  0.5 - Math.asinh(Math.tan(clamp(lat, -85.05, 85.05) * RAD)) / (2 * Math.PI),
];
export const levels = [6, 9, 11, 6, 9, 11, 13, 15, 17, 18, 13];
const side = 256,
  size = side * side * 4,
  slots = 214;
export function bilinear(a, w, h, u, v, chan = 0, stride = 1) {
  const x = clamp(u * w - 0.5, 0, w - 1.00001),
    y = clamp(v * h - 0.5, 0, h - 1.00001);
  const i = ((y | 0) * w + (x | 0)) * stride + chan,
    j = i + w * stride;
  return mix(mix(a[i], a[i + stride], x % 1), mix(a[j], a[j + stride], x % 1), y % 1);
}
export const filename = (l, z, x, y) => l + '-' + z + '-' + x + '-' + y + (l === 'h' ? '.png' : '.jpg');
function url(l, z, x, y) {
  if (l === 'h')
    return 'https://elevation-tiles-prod.s3.amazonaws.com/terrarium/' + [z, x, y].join('/') + '.png';
  if (l === 's')
    return 'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/' + [z, y, x].join('/') + '.jpg';
  return (
    'https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX=' +
    z +
    '&TILEROW=' +
    y +
    '&TILECOL=' +
    x +
    '&FORMAT=image/jpeg'
  );
}
// A bounded array shared by the vertex DEM sampler and the fragment albedo sampler.
// Indirection is camera-relative. Eviction never overwrites a page in the current footprint.
export function streaming(seeds, redraw) {
  const pixels = new Uint8Array(size * slots);
  const pages = new T.DataArrayTexture(pixels, side, side, slots);
  pages.minFilter = pages.magFilter = T.LinearFilter;
  pages.needsUpdate = true;
  const entries = new Uint8Array(5 * 5 * levels.length * 4);
  const index = new T.DataTexture(entries, 5, 5 * levels.length);
  index.needsUpdate = true;
  const table = levels.map(() => new T.Vector4());
  const cache = new Map(),
    active = new Map(),
    failure = new Map();
  let retryTimer = 0,
    heightRevision = 0;
  const attempts = new Map();
  const retry = () => {
    retryTimer = 0;
    if (!dead) redraw();
  };
  const ctx = new OffscreenCanvas(side, side).getContext('2d', {willReadFrequently: true});
  const known = new Set(seeds);
  let queue = [],
    required = new Set(),
    dead = false,
    revision = 0,
    live = 0;
  async function get({id, l, z, x, y, local}) {
    const controller = new AbortController();
    active.set(id, controller);
    const timer = setTimeout(() => controller.abort('timeout'), 11000);
    try {
      const r = await fetch(local ? './assets/stream/' + id : url(l, z, x, y), {
        signal: controller.signal,
        referrerPolicy: 'no-referrer',
      });
      if (!r.ok) throw Error('tile ' + r.status);
      const bmp = await createImageBitmap(await r.blob(), {colorSpaceConversion: 'none'});
      if (bmp.width !== 256 || bmp.height !== 256) {
        bmp.close();
        throw Error('tile size');
      }
      ctx.drawImage(bmp, 0, 0);
      bmp.close();
      const a = ctx.getImageData(0, 0, 256, 256).data;
      if (l === 'i' && a[0] + a[1] + a[2] < 6 && a.every((v, i) => i % 4 === 3 || v < 4))
        throw Error('no imagery');
      let slot = cache.size;
      if (slot === slots) {
        const old = [...cache.entries()].find(([key]) => !required.has(key));
        if (!old) return;
        slot = old[1].slot;
        cache.delete(old[0]);
      }
      pixels.set(a, slot * size);
      pages.addLayerUpdate(slot);
      pages.needsUpdate = true;
      cache.set(id, {slot, ts: performance.now()});
      attempts.delete(id);
      if (l === 'h') heightRevision++;
      if (!local) live++;
      revision++;
    } catch {
      if (!dead && required.has(id) && controller.signal.reason !== 'moved') {
        const count = attempts.get(id) || 0;
        attempts.set(id, count + 1);
        failure.set(id, performance.now() + Math.min(60000, 2600 * 2 ** Math.min(5, count)));
      }
    } finally {
      clearTimeout(timer);
      active.delete(id);
      if (!dead) {
        pump();
        redraw();
      }
    }
  }
  function pump() {
    while (queue.length && active.size < 8) {
      const item = queue.shift();
      if (!cache.has(item.id) && !active.has(item.id) && !failure.has(item.id)) get(item);
    }
  }
  function tick(s, now, prefetch) {
    const origin = merc(s.lon, s.lat);
    const todo = [],
      lookups = [];
    entries.fill(0);
    required = new Set();
    let fading = false,
      detail = 0,
      dem = 0;
    function plan(lon, lat, d, visible) {
      if (Math.abs(lat) > 85.05) return;
      const [u, v] = visible ? origin : merc(lon, lat);
      const france =
        (Math.abs(lon - 2.2945) < 0.43 && Math.abs(lat - 48.8583) < 0.32) ||
        (lon > 6.106 && lon < 6.925 && lat > 45.78 && lat < 46.17);
      for (let k = 0; k < levels.length; k++) {
        const z = levels[k],
          l = k < 3 || k === 10 ? 'h' : k < 7 ? 's' : 'i',
          n = 2 ** z;
        const a = u * n,
          b = v * n,
          m = (2 * Math.PI * R * Math.cos(lat * RAD)) / n;
        const weight = 1 - smooth(1.35, 4.6, d / m);
        if (visible) table[k].set(a % 1, b % 1, n, weight);
        if (!weight || (l === 'i' && !france)) continue;
        if (
          k === 10 &&
          ((Math.abs(lon - 2.2945) < 0.016 && Math.abs(lat - 48.8583) < 0.011) ||
            (Math.abs(lon - 6.615) < 0.4 && Math.abs(lat - 45.9625) < 0.21) ||
            (Math.abs(lon - 86.925) < 0.22 && Math.abs(lat - 27.988) < 0.17))
        )
          continue;
        const radius = Math.min(k === 9 ? 1.94 : 1.68, 0.78 + (1.35 * d) / m);
        for (let x = Math.floor(a - radius + 0.5); x < Math.ceil(a + radius - 0.5); x++)
          for (
            let y = Math.max(0, Math.floor(b - radius + 0.5));
            y < Math.min(n, Math.ceil(b + radius - 0.5));
            y++
          ) {
            const tx = (x + n) % n,
              id = filename(l, z, tx, y),
              local = known.has(id);
            const dist = Math.hypot(x + 0.5 - a, y + 0.5 - b);
            if (!visible && dist > (local ? 1.37 : 0.72)) continue;
            required.add(id);
            if (failure.get(id) < now) failure.delete(id);
            const entry = cache.get(id);
            if (entry && visible) {
              const f = smooth(0, 540, now - entry.ts);
              if (f < 1) fading = true;
              const i = ((5 * k + y - Math.floor(b) + 2) * 5 + x - Math.floor(a) + 2) * 4;
              entries[i] = entry.slot + 1;
              entries[i + 1] = Math.round(f * 255);
              lookups.push(i);
              if (Math.floor(a) === x && Math.floor(b) === y) {
                if (l === 'h') dem = z;
                else detail = z;
              }
            } else if (!entry && !active.has(id) && !failure.has(id)) {
              todo.push({
                id,
                l,
                z,
                x: tx,
                y,
                local,
                score:
                  (local ? 0 : 20) +
                  dist * 3 +
                  (visible ? 0 : 2) +
                  (k < 3 ? 0 : 0.4) +
                  Math.abs(Math.log(m / d)) * 0.42,
              });
            }
          }
      }
    }
    for (const t of table) t.w = 0;
    plan(s.lon, s.lat, s.d, true);
    if (prefetch) plan(prefetch.lon, prefetch.lat, prefetch.d, false);
    // Blend outer boundaries with the coarser level even if one neighbour failed.
    for (const i of lookups) {
      const col = (i / 4) % 5,
        row = Math.floor(i / 20) % 5;
      let mask = 0;
      for (const [off, bit, ok] of [
        [-4, 1, col > 0],
        [4, 2, col < 4],
        [-20, 4, row > 0],
        [20, 8, row < 4],
      ])
        if (!ok || entries[i + off + 1] < 200) mask |= bit;
      entries[i + 2] = mask;
    }
    index.needsUpdate = true;
    for (const [id, c] of active) if (!required.has(id)) c.abort('moved');
    let wake = Infinity,
      failed = 0;
    for (const [id, until] of failure) {
      if (!required.has(id)) {
        failure.delete(id);
        attempts.delete(id);
      } else {
        failed++;
        wake = Math.min(wake, until);
      }
    }
    clearTimeout(retryTimer);
    if (failed) retryTimer = setTimeout(retry, Math.max(50, wake - now + 50));
    queue = todo.sort((a, b) => a.score - b.score);
    pump();
    return {detail, dem, live, revision, heightRevision, fading, failed, pending: queue.length + active.size};
  }
  function height(lon, lat, h) {
    const [u, v] = merc(lon, lat);
    for (const k of [0, 1, 2, 10]) {
      const z = levels[k],
        t = table[k];
      if (!t.w) continue;
      const dx = (wrap(lon - originLon) * t.z) / 360,
        dy = (v - originY) * t.z;
      const i = (Math.floor(dx + t.x) + 2 + 5 * (Math.floor(dy + t.y) + 2 + k * 5)) * 4;
      if (Math.abs(dx) > 1.7 || Math.abs(dy) > 1.7 || !entries[i]) continue;
      const a = pixels.subarray((entries[i] - 1) * size, entries[i] * size);
      const x = (u * t.z) % 1,
        y = (v * t.z) % 1,
        mask = entries[i + 2];
      const edge = Math.min(mask & 1 ? x : 1, mask & 2 ? 1 - x : 1, mask & 4 ? y : 1, mask & 8 ? 1 - y : 1);
      const q =
        bilinear(a, 256, 256, x, y, 0, 4) * 256 +
        bilinear(a, 256, 256, x, y, 1, 4) +
        bilinear(a, 256, 256, x, y, 2, 4) / 256 -
        32768;
      if (h > -200 || q !== 0)
        h = mix(
          h,
          q,
          ((t.w * entries[i + 1]) / 255) *
            smooth(0, 0.22, edge) *
            (1 - smooth(0.8, 1.65, Math.max(Math.abs(dx), Math.abs(dy)))),
        );
    }
    return h;
  }
  // Only infer vegetation from a local Sentinel pixel when it is dark
  // green. Open water, snow, clouds and bare earth are excluded.
  function green(lon, lat) {
    const [u, v] = merc(lon, lat);
    for (const z of [13, 11, 9]) {
      const n = 2 ** z,
        x = u * n,
        y = v * n;
      const item = cache.get(filename('s', z, Math.floor(x), Math.floor(y)));
      if (!item) continue;
      const i = item.slot * size + 4 * (Math.floor((x % 1) * 256) + 256 * Math.floor((y % 1) * 256));
      const r = pixels[i],
        g = pixels[i + 1],
        b = pixels[i + 2];
      return g > 38 && g < 109 && g > r * 1.19 && g > b * 1.11 && r > 12;
    }
    return false;
  }
  let originLon, originY;
  return {
    pages,
    index,
    table,
    height,
    green,
    update(s, now, pre) {
      originLon = s.lon;
      originY = merc(s.lon, s.lat)[1];
      return tick(s, now, pre);
    },
    dispose() {
      dead = true;
      clearTimeout(retryTimer);
      for (const c of active.values()) c.abort();
      pages.dispose();
      index.dispose();
    },
  };
}
