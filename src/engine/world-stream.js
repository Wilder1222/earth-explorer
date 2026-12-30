import * as T from 'three';
import {merc, smooth} from './stream.js';
import {pageSize, zooms, pageFrame, wrapTile, idOf, circumference} from './geography.js';
import {neighbourhood} from './streets.js';

const slots = 42,
  stride = pageSize * pageSize * 4;
export function worldStream(scene, fields, sun, redraw) {
  const bytes = new Uint8Array(stride * slots);
  const texture = new T.DataArrayTexture(bytes, pageSize, pageSize, slots);
  texture.minFilter = texture.magFilter = T.LinearFilter;
  texture.needsUpdate = true;
  const frames = zooms.map(() => new T.Vector4());
  const atlas = Array.from({length: 36}, () => new T.Vector3());
  const worker = new Worker(new URL('./atlas-worker.js', import.meta.url), {type: 'module'});
  const cache = new Map(),
    running = new Map(),
    errors = new Map();
  let wake = 0;
  const attempts = new Map();
  let need = new Set(),
    queue = [],
    activePages = [],
    revision = 0,
    total = 0,
    dead = false,
    endpoint = '',
    retry = 0,
    loading = false,
    serial = 0;
  const stop = new AbortController();
  async function locate() {
    if (dead || loading || performance.now() < retry) return;
    loading = true;
    try {
      const response = await fetch('https://tiles.openfreemap.org/planet', {
        signal: AbortSignal.any([stop.signal, AbortSignal.timeout(9500)]),
      });
      const meta = await response.json();
      const url = meta.tiles?.find(
        (t) => t.startsWith('https://tiles.openfreemap.org/') && t.includes('{z}/{x}/{y}'),
      );
      if (!url || meta.maxzoom < 14) throw Error('Unsupported tile source');
      endpoint = url;
      retry = 0;
    } catch {
      retry = performance.now() + 7600;
    } finally {
      loading = false;
      if (!dead) {
        pump();
        redraw();
      }
    }
  }
  function finish(id, error) {
    const item = running.get(id);
    if (!item) return;
    running.delete(id);
    if (error && !item.controller.signal.aborted) {
      const count = attempts.get(id) || 0;
      attempts.set(id, count + 1);
      errors.set(id, performance.now() + Math.min(60000, 2400 * 2 ** Math.min(5, count)));
    } else attempts.delete(id);
    if (!dead) {
      pump();
      redraw();
    }
  }
  worker.onmessage = ({data: r}) => {
    const job = running.get(r.id);
    if (!job || dead) return;
    if (r.error || !need.has(r.id)) {
      finish(r.id, r.error);
      return;
    }
    let slot = cache.size;
    // An upper bound on retained *inactive* urban buffers. Evict a stale
    // heavy page first in dense metropolitan areas.
    const stale = [...cache.values()].filter((t) => !need.has(t.id));
    const cost = stale.reduce((sum, t) => sum + t.cost, 0);
    if (cost > 38e6 && cache.size < slots) {
      const old = stale.filter((t) => t.model).sort((a, b) => a.used - b.used)[0];
      if (old) {
        old.model.dispose();
        cache.delete(old.id);
        slot = old.slot;
      }
    }
    if (cache.size >= slots) {
      const old = [...cache.values()].filter((t) => !need.has(t.id)).sort((a, b) => a.used - b.used)[0];
      if (!old) {
        finish(r.id);
        return;
      }
      old.model?.dispose();
      cache.delete(old.id);
      slot = old.slot;
    }
    bytes.set(r.pixels, slot * stride);
    texture.addLayerUpdate(slot);
    texture.needsUpdate = true;
    const model = r.ix.length ? neighbourhood(scene, fields, sun, r, job.frame) : null;
    cache.set(r.id, {
      id: r.id,
      slot,
      frame: job.frame,
      model,
      used: serial,
      labels: r.labels,
      cost: r.v.byteLength + r.ix.byteLength,
      roads: r.roadsCount,
      ts: performance.now(),
    });
    revision++;
    total++;
    finish(r.id);
  };
  worker.onerror = () => {
    for (const id of [...running.keys()]) finish(id, true);
  };
  async function get(job) {
    const {id, frame} = job;
    const controller = new AbortController();
    running.set(id, {...job, controller});
    try {
      const url = endpoint.replace('{z}', frame.z).replace('{x}', frame.x).replace('{y}', frame.y);
      const response = await fetch(url, {
        signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
      });
      if (!response.ok) {
        if (response.status === 404) {
          endpoint = '';
          retry = performance.now() + 5000;
        }
        throw Error('Map tile unavailable');
      }
      const raw = await response.arrayBuffer();
      if (dead || !need.has(id) || raw.byteLength > 18000000) {
        finish(id);
        return;
      }
      worker.postMessage({id, bytes: raw, frame}, [raw]);
    } catch {
      finish(id, true);
    }
  }
  function pump() {
    if (dead || !endpoint) return;
    while (queue.length && running.size < 5) {
      const t = queue.shift();
      if (need.has(t.id) && !running.has(t.id) && !cache.has(t.id) && !errors.has(t.id)) get(t);
    }
  }
  function update(s, now, pre, scale, info) {
    const [u, v] = merc(s.lon, s.lat);
    serial++;
    need = new Set();
    queue = [];
    let fading = false,
      buildings = 0,
      roads = 0,
      vectorZ = 0;
    activePages = [];
    const mini = s.style === 'mini' && Math.abs(s.lat) < 85;
    for (const [key, time] of errors) if (time < now) errors.delete(key);
    for (const entry of atlas) entry.set(0, 0, 0);
    for (let k = 0; k < zooms.length; k++) {
      const z = zooms[k],
        n = 2 ** z,
        a = u * n,
        b = v * n,
        tx = Math.floor(a),
        ty = Math.floor(b);
      const side = (circumference * Math.cos((s.lat * Math.PI) / 180)) / n;
      const weight = mini
        ? (1 - smooth(1.28, z === 14 ? 4.9 : 3.95, s.d / side)) * (1 - smooth(360000, 920000, s.d))
        : 0;
      frames[k].set(a - tx, b - ty, n, weight);
      if (!weight) continue;
      const radius = Math.min(1.5, Math.max(0.71, (s.d / side) * (z === 14 ? 2.48 : 1.21) + 0.62));
      for (let j = -1; j <= 1; j++)
        for (let i = -1; i <= 1; i++) {
          const x = wrapTile(tx + i, n),
            y = ty + j;
          if (y < 0 || y >= n) continue;
          const dx = i + 0.5 - a + tx,
            dy = j + 0.5 - b + ty;
          const dist = Math.hypot(dx, dy);
          const id = idOf(z, x, y),
            t = cache.get(id);
          if (!t && Math.max(Math.abs(dx), Math.abs(dy)) > radius) continue;
          need.add(id);
          if (!t) {
            if (!running.has(id) && !errors.has(id))
              queue.push({
                id,
                frame: pageFrame(z, x, y),
                score: dist * 3 + (i || j ? 1 : 0) + (3 - k) * 0.52,
              });
            continue;
          }
          t.used = serial;
          const f = smooth(0, 660, now - t.ts);
          if (f < 1) fading = true;
          if (!i && !j) vectorZ = z;
          const idx = k * 9 + (j + 1) * 3 + i + 1;
          atlas[idx].set(t.slot + 1, f, 0);
          activePages.push(t);
          roads += t.roads;
          if (t.model)
            buildings += t.model.update(s, scale, f * weight, info.heightRevision + (info.fading ? 0.5 : 0));
        }
    }
    // Blend into coarser vector data on incomplete tile boundaries.
    for (let i = 0; i < 36; i++) {
      if (!atlas[i].x) continue;
      let mask = 0;
      for (const [d, bit, outside] of [
        [-1, 1, i % 3 === 0],
        [1, 2, i % 3 === 2],
        [-3, 4, i % 9 < 3],
        [3, 8, i % 9 > 5],
      ]) {
        if (outside || atlas[i + d].y < 0.97) mask |= bit;
      }
      atlas[i].z = mask;
    }
    for (const t of cache.values()) if (t.used !== serial) t.model?.hide();
    if (pre && s.style === 'mini' && Math.abs(pre.lat) < 85 && pre.d < 120000) {
      const [x, y] = merc(pre.lon, pre.lat);
      for (const z of zooms.slice(1)) {
        const n = 2 ** z;
        if (pre.d > (3.8 * circumference * Math.cos((pre.lat * Math.PI) / 180)) / n) continue;
        const i = wrapTile(Math.floor(x * n), n),
          j = Math.floor(y * n);
        const id = idOf(z, i, j);
        need.add(id);
        if (!cache.has(id) && !running.has(id) && !errors.has(id))
          queue.push({id, frame: pageFrame(z, i, j), score: 0.6});
      }
    }
    queue.sort((a, b) => a.score - b.score);
    for (const [id, t] of running) if (!need.has(id)) t.controller.abort();
    let retryAt = retry || Infinity;
    for (const [id, until] of errors) {
      if (!need.has(id)) {
        errors.delete(id);
        attempts.delete(id);
      } else retryAt = Math.min(retryAt, until);
    }
    clearTimeout(wake);
    if (retryAt < Infinity && need.size) wake = setTimeout(redraw, Math.max(80, retryAt - now + 60));
    if (!endpoint && queue.length) locate();
    pump();
    return {
      buildings,
      roads,
      vectorZ,
      vectorLoaded: total,
      vectorVisible: activePages.length,
      vectorPending: retry ? 0 : queue.length + running.size,
      vectorFailed: retry ? 1 : [...errors.keys()].filter((k) => need.has(k)).length,
      vectorFading: fading,
      vectorRevision: revision,
    };
  }
  // Query the exact same pigment raster for canopy and roof exclusions.
  function biome(lon, lat) {
    const [u, v] = merc(lon, lat);
    for (let i = zooms.length - 1; i >= 1; i--) {
      const z = zooms[i],
        n = 2 ** z,
        x = u * n,
        y = v * n,
        tx = Math.floor(x),
        ty = Math.floor(y);
      const t = cache.get(idOf(z, tx, ty));
      if (t?.used !== serial) continue;
      const k =
        t.slot * stride + 4 * (Math.floor((x - tx) * pageSize) + pageSize * Math.floor((y - ty) * pageSize));
      if (bytes[k] > 73 || bytes[k + 3] > 32) return -1;
      if (bytes[k + 1] > 182) return 2;
      if (bytes[k + 1] > 99) return 1;
      if (bytes[k + 2] > 25) return -1;
      return 0;
    }
    return 0;
  }
  return {
    update,
    biome,
    labels: () => activePages,
    uniforms: {districts: {value: texture}, districtFrames: {value: frames}, districtPages: {value: atlas}},
    dispose() {
      dead = true;
      clearTimeout(wake);
      stop.abort();
      worker.terminate();
      for (const t of running.values()) t.controller.abort();
      for (const t of cache.values()) t.model?.dispose();
      texture.dispose();
    },
  };
}
