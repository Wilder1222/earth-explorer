import * as THREE from 'three/webgpu';
import {
  attribute,
  color,
  mix,
  mx_noise_float,
  normalLocal,
  positionLocal,
  positionView,
  texture,
  vec3,
} from 'three/tsl';
import {cutaway} from './alps.js';
import {detailNormal} from './world.js';
import {mineralGrain} from './lookdev.js';

const WIDTH = 3.75;
const RAD = Math.PI / 180;
const wrap = (lon) => ((lon + 540) % 360) - 180;
const clamp = THREE.MathUtils.clamp;
const smooth = THREE.MathUtils.smoothstep;

export function localWindow({lon, lat}, elevationAt) {
  // Keep the window on the globe at a pole and wrap longitude at the date line.
  const center = clamp(lat, -85, 85);
  const dx = Math.min(120, 14 / Math.cos(center * RAD));
  const width = Math.floor(dx * 12),
    height = 120;
  const field = new Int16Array(width * height);
  const bounds = [lon - dx / 2, center - 5, lon + dx / 2, center + 5];
  let min = Infinity,
    max = -Infinity;
  for (let y = 0; y < height; y++)
    for (let x = 0; x < width; x++) {
      const z = Math.round(
        elevationAt(wrap(bounds[0] + (dx * (x + 0.5)) / width), bounds[3] - (10 * (y + 0.5)) / height),
      );
      field[y * width + x] = z;
      min = Math.min(z, min);
      max = Math.max(z, max);
    }
  return {field, info: {width, height, bounds, min, max, source: 'ETOPO 2022 · 5′'}};
}

export function fieldSampler(field, {width, height}) {
  return (u, v) => {
    const x = clamp(u * width - 0.5, 0, width - 1),
      y = clamp(v * height - 0.5, 0, height - 1);
    const i = Math.min(width - 2, Math.floor(x)),
      j = Math.min(height - 2, Math.floor(y));
    const a = j * width + i,
      b = a + width;
    return THREE.MathUtils.lerp(
      THREE.MathUtils.lerp(field[a], field[a + 1], x - i),
      THREE.MathUtils.lerp(field[b], field[b + 1], x - i),
      y - j,
    );
  };
}

export function createRegion({site, info, field, cliff, albedo}) {
  const group = new THREE.Group();
  const [west, south, east, north] = info.bounds;
  const horizontal = 6371000 * RAD * Math.cos(((south + north) * RAD) / 2) * (east - west);
  const depth = (WIDTH * (north - south) * RAD * 6371000) / horizontal;
  const sample = fieldSampler(field, info);
  const scale = site.scale || clamp(Math.round((0.165 * horizontal) / (info.max - info.min || 1)), 2, 110);
  const unit = (WIDTH / horizontal) * scale;
  const cols = Math.min(info.width - 1, 620),
    rows = Math.min(info.height - 1, 440);
  const geometry = new THREE.PlaneGeometry(WIDTH, depth, cols, rows);
  geometry.rotateX(-Math.PI / 2);
  const top = geometry.attributes.position;
  const colors = new Float32Array(top.count * 3);
  const ocean = new Float32Array(top.count);
  const vegetation = new Float32Array(top.count);
  const geoUV = new Float32Array(top.count * 2);
  const c = new THREE.Color();
  const ink = Object.fromEntries(
    Object.entries({
      abyss: '#081f40',
      trench: '#11406a',
      blue: '#187491',
      shoal: '#63cabe',
      meadow: '#7c924d',
      valley: '#4c683f',
      sand: '#d6ad6d',
      dune: '#f1cd8b',
      amber: '#a66a43',
      slate: '#57586a',
      rock: '#958370',
      ice: '#e5f3fd',
      shadow: '#9fb9cc',
      forest: '#214937',
      ridge: '#85986b',
    }).map(([k, v]) => [k, new THREE.Color(v)]),
  );
  for (let j = 0; j <= rows; j++)
    for (let i = 0; i <= cols; i++) {
      const k = j * (cols + 1) + i,
        u = i / cols,
        v = j / rows;
      const z = sample(u, v),
        lat = north - v * (north - south);
      const relief = (z - info.min) / (info.max - info.min || 1);
      top.setY(k, (z - info.min) * unit);
      geoUV[k * 2] = (west + u * (east - west) + 180) / 360;
      geoUV[k * 2 + 1] = (90 - lat) / 180;
      const du = 1 / cols,
        dv = 1 / rows;
      const slope =
        (Math.hypot(sample(u + du, v) - sample(u - du, v), sample(u, v + dv) - sample(u, v - dv)) *
          unit *
          cols) /
        (2 * WIDTH);
      const curvature = (distance) =>
        ((z -
          (sample(u + distance * du, v) +
            sample(u - distance * du, v) +
            sample(u, v + distance * dv) +
            sample(u, v - distance * dv)) *
            0.25) *
          unit *
          cols) /
        (distance * WIDTH);
      const ridge = curvature(2) * 0.46 + curvature(8) * 0.68 + curvature(23) * 0.46;
      if (z < 0) {
        c.copy(ink.abyss)
          .lerp(ink.trench, smooth(z, -9500, -5400))
          .lerp(ink.blue, smooth(z, -5200, -650))
          .lerp(ink.shoal, smooth(z, -1300, 0));
        ocean[k] = 1;
      } else if (site.id === 'sahara') {
        c.copy(ink.dune)
          .lerp(ink.sand, 0.39 + relief * 0.42)
          .lerp(ink.amber, smooth(z, 500, 1500))
          .lerp(ink.slate, smooth(z, 1500, 3300) * 0.84);
      } else if (site.id === 'everest') {
        const line = 5030 + Math.min(slope, 3) * 1100 + ridge * 370;
        const snow = smooth(z, line - 190, line + 280) * (1 - smooth(slope, 0.94, 2.2));
        c.copy(ink.rock)
          .lerp(ink.slate, smooth(z, 4370, 6100))
          .lerp(ink.shadow, snow)
          .lerp(ink.ice, snow * snow);
      } else {
        c.copy(ink.forest).lerp(ink.ridge, smooth(relief, 0.08, 0.75));
        if (site.id === 'rift') c.copy(ink.sand).lerp(ink.valley, smooth(z, 600, 2400));
        if (site.id === 'andes') c.copy(ink.sand).lerp(ink.amber, smooth(z, 0, 3000));
        c.lerp(ink.rock, smooth(slope, 0.3, 1.6) * 0.86);
        const line = site.id === 'greenland' ? 520 : site.id === 'iceland' ? 920 : 5200 - Math.abs(lat) * 24;
        c.lerp(ink.ice, smooth(z, line - 330, line + 420));
        vegetation[k] = site.id === 'custom' ? 0.62 : site.id === 'amazon' ? 0.42 : 0.16;
      }
      c.multiplyScalar(clamp(0.96 + ridge * 0.54, 0.48, 1.24)).toArray(colors, k * 3);
    }
  geometry.computeVertexNormals();
  geometry.setAttribute('pigment', new THREE.BufferAttribute(colors, 3));
  geometry.setAttribute('ocean', new THREE.BufferAttribute(ocean, 1));
  geometry.setAttribute('geo', new THREE.BufferAttribute(geoUV, 2));
  geometry.setAttribute('photo', new THREE.BufferAttribute(vegetation, 1));
  const mat = new THREE.MeshStandardNodeMaterial({roughness: 0.89});
  const grain = mineralGrain(cliff, positionLocal.mul(3.6), normalLocal);
  const chips = mx_noise_float(positionLocal.mul(vec3(77, 133, 82)));
  const pigment = mix(
    attribute('pigment', 'vec3'),
    texture(albedo, attribute('geo', 'vec2')).rgb,
    attribute('photo', 'float'),
  );
  const land = pigment.mul(chips.mul(0.104).add(grain.mul(0.56)).add(0.85));
  const air = positionView.z.negate().smoothstep(5, 8.15).mul(0.19);
  mat.colorNode = mix(land, color('#a6c4d7'), air);
  mat.normalNode = detailNormal(
    grain.mul(0.105).add(chips.mul(0.028)).mul(attribute('ocean', 'float').mul(0.7).oneMinus()),
  );
  const surface = new THREE.Mesh(geometry, mat);
  surface.castShadow = surface.receiveShadow = true;
  const side = cutaway(top, cliff, cols, rows);
  group.add(surface, side);
  const y = (info.max - info.min) * unit;
  return {
    group,
    surface,
    info,
    scale,
    site,
    centerY: y * 0.4,
    positionAt(lon, lat) {
      const u = ((lon - west + 360) % 360) / (east - west),
        v = (north - lat) / (north - south);
      return new THREE.Vector3((u - 0.5) * WIDTH, (sample(u, v) - info.min) * unit, (v - 0.5) * depth);
    },
    inspect(point) {
      const u = clamp(0.5 + point.x / WIDTH, 0, 1),
        v = clamp(0.5 + point.z / depth, 0, 1);
      return {lon: wrap(west + u * (east - west)), lat: north - v * (north - south), meters: sample(u, v)};
    },
    dispose() {
      group.removeFromParent();
      for (const obj of [surface, side]) {
        obj.geometry.dispose();
        obj.material.dispose();
      }
    },
  };
}

// Each trace follows an actual row of mesh vertices. The plot samples the
// independent scientific field, even where the artist flattened a lake.
export function terrainProfile(model) {
  const surface = model.land || model.surface;
  const top = surface.geometry.attributes.position;
  const {widthSegments: cols, heightSegments: rows} = surface.geometry.parameters;
  const linePositions = new THREE.BufferAttribute(new Float32Array((cols + 1) * 3), 3);
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', linePositions);
  const tint = new THREE.LineBasicMaterial({
    color: '#ff9b34',
    depthTest: false,
    transparent: true,
    toneMapped: false,
  });
  const trace = new THREE.Line(geometry, tint);
  trace.frustumCulled = false;
  trace.renderOrder = 6;
  const dot = new THREE.Mesh(
    new THREE.SphereGeometry(0.027, 16, 12),
    new THREE.MeshBasicMaterial({
      color: '#fff6c1',
      transparent: true,
      depthTest: false,
      toneMapped: false,
    }),
  );
  dot.renderOrder = 7;
  model.group.add(trace, dot);
  const point = new THREE.Vector3();
  let row, values;
  return {
    update(percent, position) {
      trace.visible = dot.visible = percent != null;
      if (!trace.visible) return null;
      const next = Math.round((percent * rows) / 100);
      if (row !== next) {
        row = next;
        values = [];
        for (let i = 0; i <= cols; i++) {
          point.fromBufferAttribute(top, row * (cols + 1) + i);
          values.push(model.inspect(point));
          linePositions.setXYZ(i, point.x, point.y + 0.004, point.z);
        }
        linePositions.needsUpdate = true;
      }
      dot.position.fromBufferAttribute(linePositions, Math.round(position * cols));
      return values;
    },
    dispose() {
      trace.removeFromParent();
      dot.removeFromParent();
      geometry.dispose();
      tint.dispose();
      dot.geometry.dispose();
      dot.material.dispose();
    },
  };
}
