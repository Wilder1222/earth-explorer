import {PbfReader} from 'pbf';
import {VectorTile, classifyRings} from '@mapbox/vector-tile';
import earcut from 'earcut';
import {geoAt, pageSize} from './geography.js';
import {modelArea} from './world-sites.js';

// Local buffers only. The worker never publishes raw features or source tags.
export function extruder(frame) {
  const {n, x, y, side} = frame;
  const vertices = [],
    indices = [],
    centers = [];
  function polygon(rings, extent, properties, seed) {
    if (properties.hide_3d || !rings.length || vertices.length > 3800000) return;
    const flat = [],
      holes = [];
    let minU = 1e5,
      maxU = -1e5,
      minV = 1e5,
      maxV = -1e5;
    for (const ring of rings) {
      if (ring.length < 4) continue;
      if (flat.length) holes.push(flat.length / 2);
      for (let i = 0; i < ring.length - 1; i++) {
        const u = ring[i].x / extent,
          v = ring[i].y / extent;
        minU = Math.min(u, minU);
        minV = Math.min(v, minV);
        maxU = Math.max(u, maxU);
        maxV = Math.max(v, maxV);
        flat.push((u - 0.5) * side, (v - 0.5) * side);
      }
    }
    if (flat.length < 6 || minU >= 1 || minV >= 1 || maxU <= 0 || maxV <= 0) return;
    const cx = (minU + maxU) * 0.5,
      cy = (minV + maxV) * 0.5;
    const [lon, lat] = geoAt((x + cx) / n, (y + cy) / n);
    if (modelArea(lon, lat)) return;
    const top = Math.min(1050, Number(properties.render_height) || 6.5);
    const bottom = Math.max(0, Number(properties.render_min_height) || 0);
    if (top <= bottom || top < 1.2) return;
    const start = vertices.length / 6;
    centers.push(lon, lat, start);
    const color = Math.abs(Math.sin(((seed % 31991) + cx * 9.87 + cy * 16.3) * 0.48871) * 2141.53) % 1;
    const floor = bottom > 0 ? bottom : -Math.min(28, 5 + side * (maxU - minU) * 0.16);
    const count = flat.length / 2;
    // Share wall vertices within each ring. The roof uses its own normal and tint.
    let head = 0;
    for (const end of [...holes, count]) {
      let run = 0;
      for (let j = head; j <= end; j++) {
        const i = j === end ? head : j;
        const a = flat[2 * i],
          b = flat[2 * i + 1],
          k = vertices.length / 6;
        if (j > head) {
          run += Math.hypot(a - flat[2 * j - 2], b - flat[2 * j - 1]);
          indices.push(k - 2, k - 1, k, k, k - 1, k + 1);
        }
        vertices.push(a, floor, b, run, top, color, a, top, b, run, top, color);
      }
      head = end;
    }
    const k = vertices.length / 6;
    for (let i = 0; i < count; i++) vertices.push(flat[2 * i], top, flat[2 * i + 1], 0, top, 2 + color);
    const span = Math.min(maxU - minU, maxV - minV) * side;
    if (count === 4 && top < 20 && !bottom && span < 38 && span > 4) {
      // A short roof ridge follows the longest footprint edge.
      const a =
        Math.hypot(flat[0] - flat[2], flat[1] - flat[3]) > Math.hypot(flat[2] - flat[4], flat[3] - flat[5])
          ? 0
          : 1;
      const p = [0, 1, 2, 3].map((i) => k + ((i + a) % 4));
      const h = Math.min(4, span * 0.22);
      for (const f of [0.18, 0.82]) {
        const axis = (j) =>
          (flat[(a * 2 + j) % 8] + flat[((a + 3) * 2 + j) % 8]) * (1 - f) * 0.5 +
          (flat[((a + 1) * 2 + j) % 8] + flat[((a + 2) * 2 + j) % 8]) * f * 0.5;
        vertices.push(axis(0), top + h, axis(1), 0, top, 2 + color);
      }
      indices.push(
        p[0],
        p[1],
        k + 4,
        k + 4,
        p[1],
        k + 5,
        p[1],
        p[2],
        k + 5,
        p[2],
        p[3],
        k + 5,
        k + 5,
        p[3],
        k + 4,
        p[3],
        p[0],
        k + 4,
      );
    } else {
      for (const i of earcut(flat, holes, 2)) indices.push(k + i);
    }
  }
  return {
    polygon,
    finish() {
      return {v: new Float32Array(vertices), ix: new Uint32Array(indices), bases: new Float32Array(centers)};
    },
  };
}
const important = new Set([
  'castle',
  'attraction',
  'monument',
  'viewpoint',
  'museum',
  'stadium',
  'place_of_worship',
  'town_hall',
  'university',
  'ruins',
  'palace',
  'tower',
  'archaeological_site',
  'memorial',
  'cathedral',
]);
const roads = {
  motorway: 5,
  trunk: 4,
  primary: 3,
  secondary: 2.5,
  tertiary: 2,
  minor: 1.3,
  service: 0.75,
  path: 0.52,
  track: 0.6,
  bridge: 2,
  pier: 2,
  rail: 1.1,
};
const use = new Set([
  'residential',
  'commercial',
  'industrial',
  'retail',
  'school',
  'college',
  'university',
  'hospital',
  'railway',
  'stadium',
  'airport',
  'aerodrome',
]);
export function decode(data, frame) {
  const layers = data.byteLength ? new VectorTile(new PbfReader(data)).layers : {};
  const {z, x, y, n} = frame,
    size = pageSize,
    canvas = new OffscreenCanvas(size, size);
  const ctx = canvas.getContext('2d', {willReadFrequently: true}),
    labels = [],
    build = extruder(frame);
  ctx.fillStyle = '#000';
  ctx.fillRect(0, 0, size, size);
  ctx.lineJoin = ctx.lineCap = 'round';
  const visit = (key, callback) => {
    const layer = layers[key];
    if (!layer) return;
    for (let i = 0; i < layer.length; i++) {
      const f = layer.feature(i);
      callback(f, f.properties, layer.extent);
    }
  };
  const path = (f, e) => {
    const p = new Path2D(),
      scale = size / e;
    for (const ring of f.loadGeometry()) {
      for (let i = 0; i < ring.length; i++) {
        const v = ring[i];
        if (!i) p.moveTo(v.x * scale, v.y * scale);
        else p.lineTo(v.x * scale, v.y * scale);
      }
      if (f.type === 3) p.closePath();
    }
    return p;
  };
  const fill = (f, e, color) => {
    ctx.fillStyle = color;
    ctx.fill(path(f, e), 'evenodd');
  };
  const line = (p, w, c) => {
    ctx.strokeStyle = c;
    ctx.lineWidth = w;
    ctx.stroke(p);
  };
  // Red encodes water, green encodes vegetation. Blue holds land-use bins.
  visit('landuse', (f, p, e) => {
    if (use.has(p.class)) fill(f, e, '#000032');
    if (['cemetery', 'park', 'garden', 'pitch', 'recreation_ground'].includes(p.class)) fill(f, e, '#007c00');
  });
  visit('landcover', (f, p, e) => {
    const color = {
      wood: '#00ff00',
      grass: p.subclass === 'park' ? '#008000' : '#003900',
      farmland: '#000066',
      sand: '#000099',
      rock: '#0000cc',
      ice: '#0000ff',
      wetland: '#009000',
    }[p.class];
    if (color) fill(f, e, color);
  });
  visit('water', (f, p, e) => {
    if (p.class === 'swimming_pool' && z < 14) return;
    const q = path(f, e);
    line(q, 2.4, '#730000');
    ctx.fillStyle = '#f90000';
    ctx.fill(q, 'evenodd');
  });
  visit('waterway', (f, p, e) => {
    if (p.brunnel === 'tunnel' || (p.intermittent === 1 && z < 14)) return;
    const w = p.class === 'river' ? (z === 14 ? 3.3 : 2.3) : p.class === 'canal' ? 1.6 : 0.85;
    const q = path(f, e);
    line(q, w, '#fa0000');
  });
  const pixels = ctx.getImageData(0, 0, size, size).data;
  ctx.fillStyle = '#000';
  ctx.fillRect(0, 0, size, size);
  let roadsCount = 0;
  visit('transportation', (f, p, e) => {
    const w = roads[p.class];
    if (!w || p.brunnel === 'tunnel' || (z < 12 && w < 2.3) || (z === 12 && w < 1)) return;
    const q = path(f, e),
      width = w * (z === 14 ? 1 : z === 12 ? 0.68 : 0.49);
    if (p.brunnel === 'bridge') line(q, width + 1, '#484848');
    if (f.type === 3) {
      ctx.fillStyle = '#e5e5e5';
      ctx.fill(q, 'evenodd');
    } else line(q, width, p.class === 'rail' ? '#797979' : '#fefefe');
    roadsCount++;
  });
  if (z === 14)
    visit('building', (f, p, e) => {
      if (f.type !== 3) return;
      const rings = f.loadGeometry();
      for (const poly of classifyRings(rings))
        build.polygon(poly, e, p, f.id ?? rings[0][0].x * 33 + rings[0][0].y);
      // Burn the plan into the road mask to keep trees away from the roofs.
      fill(f, e, '#373737');
    });
  const alpha = ctx.getImageData(0, 0, size, size).data;
  for (let i = 0; i < pixels.length; i += 4) pixels[i + 3] = alpha[i];
  for (const key of ['mountain_peak', 'place', 'water_name', 'poi']) {
    visit(key, (f, p, e) => {
      if (f.type !== 1 || !p.name) return;
      if (key === 'poi' && ((!important.has(p.class) && !important.has(p.subclass)) || p.rank > 12)) return;
      if (key === 'mountain_peak' && p.class !== 'peak') return;
      if (key === 'place' && ['country', 'continent', 'state'].includes(p.class)) return;
      const pos = f.loadGeometry()[0][0];
      if (pos.x < 0 || pos.y < 0 || pos.x >= e || pos.y >= e) return;
      const [lon, lat] = geoAt((x + pos.x / e) / n, (y + pos.y / e) / n);
      const name = String(p['name:zh-Hans'] || p['name:zh'] || p.name).slice(0, 72);
      if (!name) return;
      const priority =
        key === 'place'
          ? p.class === 'city'
            ? 1
            : p.class === 'town'
              ? 2
              : 6
          : key === 'mountain_peak'
            ? 3
            : key === 'poi'
              ? 5
              : 4;
      labels.push({name, lon, lat, priority, key, rank: p.rank || 1, featureId: f.id});
    });
  }
  labels.sort((a, b) => a.priority - b.priority || a.rank - b.rank);
  return {pixels: new Uint8Array(pixels.buffer), labels: labels.slice(0, 160), roadsCount, ...build.finish()};
}
