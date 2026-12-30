import {monuments} from './world-sites.js';
import * as T from 'three';
import {bilinear, clamp, mix, smooth, RAD, R, wrap} from './stream.js';
import {sampleRaster} from './terrain.js';
export async function unpack(b) {
  return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}
function data(bytes, w, h, format = T.RGBAFormat, repeat = false) {
  const tex = new T.DataTexture(bytes, w, h, format);
  tex.minFilter = tex.magFilter = T.LinearFilter;
  if (repeat) tex.wrapS = T.RepeatWrapping;
  tex.needsUpdate = true;
  return tex;
}
function pack(a, w, h, b, global = false) {
  const pixels = new Uint8ClampedArray(w * h * 4);
  for (let y = 0; y < h; y++) {
    const inv = 0.058 / Math.max(0.24, Math.sin(((y + 0.5) / h) * Math.PI));
    for (let x = 0, i = y * w; x < w; x++, i++) {
      const z = a[i] + (global ? 12000 : 0);
      pixels[i * 4] = z >> 8;
      pixels[i * 4 + 1] = z & 255;
      if (global) {
        pixels[i * 4 + 2] = 128 + (a[x ? i - 1 : i + w - 1] - a[x < w - 1 ? i + 1 : i - w + 1]) * inv;
        pixels[i * 4 + 3] = 128 + (a[y < h - 1 ? i + w : i] - a[y ? i - w : i]) * 0.058;
      } else if (b) {
        pixels[i * 4 + 2] = b[i] === 80 ? 255 : 0;
        pixels[i * 4 + 3] = b[i] === 10 ? 255 : 0;
      }
    }
  }
  return data(new Uint8Array(pixels.buffer), w, h, T.RGBAFormat, global);
}
async function image(assets, file) {
  const tex = new T.Texture(await createImageBitmap(new Blob([await assets.loadBinary(file)])));
  tex.wrapS = T.RepeatWrapping;
  if (file === 'rock-grain.jpg') tex.wrapT = T.RepeatWrapping;
  tex.anisotropy = 4;
  tex.needsUpdate = true;
  return tex;
}
export const valley = [6.83, 45.903, 0.06, 0.042],
  massif = [6.615, 45.9625, 1.02, 0.545],
  peak = [86.925, 27.988, 0.64, 0.48],
  city = [2.2945, 48.8583, 0.05, 0.0329],
  rome = [12.4923, 41.8902, 0.012, 0.009];
export function weight(lon, lat, rect) {
  return (
    1 - smooth(0.405, 0.495, Math.max(Math.abs(lon - rect[0]) / rect[2], Math.abs(lat - rect[1]) / rect[3]))
  );
}
export async function fields(assets, stream) {
  const get = (file) => assets.loadBinary(file);
  const [world, e, a, c, v, water, cloud, dayMap, oceans, nightMap, rock, inkBytes, riverBytes] =
    await Promise.all([
      get('orbit.i16.gz').then(unpack),
      get('himalaya.i16.gz').then(unpack),
      get('alps-height.i16'),
      get('alps-cover.u8'),
      get('arve.rgba.gz').then(unpack),
      get('seine.u8.gz').then(unpack),
      get('clouds.r8.gz').then(unpack),
      ...['world-color.jpg', 'world-surface.png', 'night.jpg', 'rock-grain.jpg'].map((f) => image(assets, f)),
      get('alpine-ink.rgb.gz').then(unpack),
      get('river-ink.u8.gz').then(unpack),
    ]);
  const glo = new Int16Array(world),
    alps = new Int16Array(a),
    everest = new Int16Array(e),
    cover = new Uint8Array(c),
    arve = new Uint8Array(v);
  const ink = new Uint8Array(inkBytes);
  const rgbaInk = new Uint8Array(3072 * 2752 * 4);
  for (let i = 0, j = 0; i < ink.length; i += 3, j += 4) {
    rgbaInk[j] = ink[i];
    rgbaInk[j + 1] = ink[i + 1];
    rgbaInk[j + 2] = ink[i + 2];
    rgbaInk[j + 3] = 255;
  }
  // The Seine mask has its own UV domain. Store it in the unused alpha of
  // the larger topographic plate so the complete program uses 16 samplers.
  const seineMask = new Uint8Array(water);
  for (let y = 0; y < 2048; y++)
    for (let x = 0; x < 2048; x++) rgbaInk[4 * (3072 * y + x) + 3] = seineMask[2048 * y + x];
  // Pack clouds and the river overview together to stay within the
  // WebGL 2 minimum of sixteen fragment texture slots.
  const sky = new Uint8Array(cloud),
    rivers = new Uint8Array(riverBytes);
  const combined = new Uint8Array(sky.length * 2);
  for (let i = 0; i < sky.length; i++) {
    combined[2 * i] = sky[i];
    combined[2 * i + 1] = rivers[i];
  }
  const maps = {
    alpineInk: data(rgbaInk, 3072, 2752),

    globalDEM: pack(glo, 4320, 2160, null, true),
    everest: pack(everest, 2048, 1536),
    alps: pack(alps, 1536, 1184, cover),
    arve: data(arve, 2048, 2048),
    clouds: data(combined, 4096, 2048, T.RGFormat, true),
    dayMap,
    nightMap,
    oceans,
    rock,
  };
  const uv = (x, y, r) => [(x - r[0]) / r[2] + 0.5, (r[1] - y) / r[3] + 0.5];
  let pad = null,
    edition;
  function padAt(s, out) {
    const p =
      s.style === 'mini' &&
      s.d < 55000 &&
      monuments
        .filter((m) => m.pad && Math.abs(m.lat - s.lat) < 0.32 && Math.abs(m.lon - s.lon) < 0.4)
        .sort(
          (a, b) =>
            Math.hypot(a.lat - s.lat, (a.lon - s.lon) * Math.cos(s.lat * RAD)) -
            Math.hypot(b.lat - s.lat, (b.lon - s.lon) * Math.cos(s.lat * RAD)),
        )[0];
    pad = null;
    out.set(0, 0, 0, 0);
    if (!p) return;
    const position = relative(s, p.lon, p.lat, 0);
    const height = Math.max(0, sample(p.lon, p.lat));
    pad = {p, height, dx: 111195 * Math.cos(p.lat * RAD)};
    out.set(position.x, position.z, p.pad, height);
  }
  function sample(lon, lat, visual = false) {
    let h = stream.height(lon, lat, sampleRaster(glo, 4320, 2160, lon, lat));
    const aw = weight(lon, lat, massif),
      bw = weight(lon, lat, peak),
      vw = weight(lon, lat, valley);
    if (visual && edition) h = edition.height(lon, lat, h);
    if (aw) h = mix(h, bilinear(alps, 1536, 1184, ...uv(lon, lat, massif)), aw);
    if (bw) h = mix(h, bilinear(everest, 2048, 1536, ...uv(lon, lat, peak)), bw);
    if (visual) {
      if (vw) {
        const [x, y] = uv(lon, lat, valley);
        h = mix(
          h,
          700 + (bilinear(arve, 2048, 2048, x, y, 0, 4) * 256 + bilinear(arve, 2048, 2048, x, y, 1, 4)) / 32,
          vw,
        );
      }
      h = mix(h, 34, weight(lon, lat, city));
      h = mix(h, 23, weight(lon, lat, rome));
      if (pad) {
        const {p, height, dx} = pad;
        const dist = Math.hypot((p.lon - lon) * dx, (p.lat - lat) * 111195);
        h = mix(height, h, smooth(p.pad, p.pad * 1.56, dist));
      }
    }
    return h;
  }
  function forest(lon, lat) {
    if (weight(lon, lat, valley) > 0.5)
      return bilinear(arve, 2048, 2048, ...uv(lon, lat, valley), 3, 4) > 155;
    if (!weight(lon, lat, massif)) {
      if (weight(lon, lat, city) || weight(lon, lat, rome) || Math.abs(lat) > 68) return false;
      return stream.green(lon, lat);
    }
    const [x, y] = uv(lon, lat, massif);
    return cover[Math.floor(x * 1536) + Math.floor(y * 1184) * 1536] === 10;
  }
  function bank(lon, lat) {
    const x = Math.floor(((lon - 6.51) / 0.56) * 3072),
      y = Math.floor(((46.08 - lat) / 0.35) * 2752);
    if (x < 0 || x >= 3072 || y < 0 || y >= 2752) return Infinity;
    const i = (y * 3072 + x) * 3;
    return Math.min((ink[i] - 128) * 3.53, (ink[i + 1] - 128) * 5.5);
  }
  return {
    sample,
    maps,
    forest,
    bank,
    padAt,
    set edition(e) {
      edition = e;
    },
    get edition() {
      return edition;
    },
  };
}
// Local EUS frame. Use double precision here, upload only small offsets to the GPU.
export function relative(s, lon, lat, h = 0, out = new T.Vector3()) {
  const p = s.lat * RAD,
    q = lat * RAD,
    l = wrap(lon - s.lon) * RAD;
  const x = Math.cos(q) * Math.sin(l),
    z = Math.sin(p) * Math.cos(q) * Math.cos(l) - Math.cos(p) * Math.sin(q);
  const y = Math.cos(p) * Math.cos(q) * Math.cos(l) + Math.sin(p) * Math.sin(q);
  return out.set(x * (R + h), y * (R + h) - R, z * (R + h));
}
export function absolute(s, pt) {
  const p = s.lat * RAD,
    x = pt.x,
    y = pt.y + R,
    z = pt.z;
  const front = y * Math.cos(p) + z * Math.sin(p);
  return {
    lon: wrap(s.lon + Math.atan2(x, front) / RAD),
    lat: Math.atan2(y * Math.sin(p) - z * Math.cos(p), Math.hypot(front, x)) / RAD,
  };
}
