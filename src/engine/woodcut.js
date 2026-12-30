import {alongWall} from './badaling.js';
import {monuments} from './world-sites.js';
import * as T from 'three';
import {R, RAD, smooth} from './stream.js';
import {relative, weight, massif, city, rome} from './fields.js';
import {randomAt as rand} from './vegetation.js';

// The little trees read as cut paper at a distance. Irregular branch fans
// alternate with dark undersides. Nothing here contributes to DEM queries.
function foliage(pine) {
  const p = [],
    c = [];
  function face(a, b, d, tone) {
    for (const v of [a, b, d]) {
      p.push(...v);
      c.push(...tone);
    }
  }
  const point = (r, h, a) => [r * Math.cos(a), h, r * Math.sin(a)];
  for (let i = 0; i < 7; i++) {
    const a = (i * Math.PI * 2) / 7,
      b = ((i + 1) * Math.PI * 2) / 7;
    const x = point(0.046, 0, a),
      y = point(0.046, 0, b),
      z = point(0.023, 0.66, b),
      w = point(0.023, 0.66, a);
    face(x, y, z, [0.68, 0.33, 0.2]);
    face(z, w, x, [0.66, 0.31, 0.18]);
  }
  if (pine) {
    for (let j = 0; j < 8; j++) {
      const h = 0.165 + j * 0.094,
        r = 0.318 * (1 - j * 0.107),
        steps = 13,
        phase = 2.35 * j;
      const ring = Array.from({length: steps}, (_, i) => {
        const a = (i * 2 * Math.PI) / steps + phase;
        const k = 0.8 + 0.26 * rand(j * 7 + 11, i);
        return [
          point(r * k, h + rand(i, j + 20) * 0.044, a),
          point(r * (k + 0.05), h - 0.043 + rand(i, j + 7) * 0.023, a + 0.19),
          point(r * 0.54, h + 0.078, a + 0.175),
        ];
      });
      for (let i = 0; i < steps; i++) {
        const [a, b, m] = ring[i],
          [d, , e] = ring[(i + 1) % steps];
        const top = [0, h + (j === 7 ? 0.226 : 0.265), 0],
          bottom = [0, h - 0.018, 0];
        const k = 0.57 + j * 0.066 + rand(i * 17, 6 + j) * 0.21;
        const tone = (t) => [k * t, k * t, k * t];
        face(a, b, m, tone(0.57));
        face(b, d, m, tone(1.34));
        face(m, d, e, tone(1.04));
        face(m, e, top, tone(1.21));
        face(bottom, b, a, tone(0.37));
        face(bottom, d, b, tone(0.43));
      }
    }
  } else {
    const source = new T.IcosahedronGeometry(1, 1).attributes.position;
    for (let i = 0; i < 8; i++) {
      let a = i * 2.4,
        r = i === 7 ? 0 : 0.199;
      const size = i === 7 ? 0.273 : 0.18 + rand(i, 121) * 0.102,
        h = i === 7 ? 0.775 : 0.49 + rand(39, i) * 0.195;
      const b = point(r, h, a);
      const vertex = (t) => {
        const q = new T.Vector3().fromBufferAttribute(source, t);
        const k = size * (0.89 + 0.23 * rand(q.x * 11 + i, q.y * 13));
        return [b[0] + q.x * k, b[1] + q.y * k * 1.12, b[2] + q.z * k];
      };
      for (let j = 0; j < source.count; j += 3) {
        const v = vertex(j),
          w = vertex(j + 1),
          z = vertex(j + 2);
        const k = 0.43 + v[1] * 0.68 + rand(j, i) * 0.13;
        face(v, w, z, [k, k, k]);
      }
    }
  }
  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.Float32BufferAttribute(p, 3));
  geo.setAttribute('color', new T.Float32BufferAttribute(c, 3));
  return geo;
}

function gouacheMaterial(sun) {
  return new T.ShaderMaterial({
    side: T.DoubleSide,
    uniforms: {sun},
    vertexShader: `
 attribute vec3 color;
 varying vec3 tint, pos;
 void main(){
   tint=color*instanceColor;
   if(color.g<color.r*.74)tint=vec3(.376,.211,.106)*(.6+.6*position.y);
   pos=(modelMatrix*instanceMatrix*vec4(position,1.)).xyz;
   gl_Position=projectionMatrix*viewMatrix*vec4(pos,1.);
 }`,
    fragmentShader: `
 varying vec3 tint, pos;
 uniform vec3 sun;
 void main(){
   vec3 normal=normalize(cross(dFdx(pos),dFdy(pos)));
   float key=max(0.,dot(normal,sun));
   float sky=.65+.24*normal.y;
   vec3 paint=tint*(sky*vec3(.86,.99,1.04)+key*vec3(.73,.64,.46));
   paint+=vec3(.075,.087,.055)*key*key;
   writeSurface(normal,.87,0.);
    gl_FragColor=vec4(paint*(.18+.82*smoothstep(-.1,.24,sun.y)),1.);
 }`,
  });
}

const evergreen = [
  [0.062, 0.294, 0.243],
  [0.076, 0.358, 0.266],
  [0.071, 0.333, 0.281],
  [0.174, 0.437, 0.318],
  [0.043, 0.233, 0.208],
];
const tropical = [
  [0.135, 0.355, 0.21],
  [0.149, 0.456, 0.276],
  [0.293, 0.488, 0.194],
  [0.27, 0.521, 0.25],
  [0.332, 0.593, 0.19],
  [0.078, 0.342, 0.203],
];
const broadleaf = [
  [0.57, 0.505, 0.126],
  [0.633, 0.558, 0.151],
  [0.354, 0.465, 0.174],
  [0.3, 0.471, 0.258],
  [0.166, 0.375, 0.27],
  [0.214, 0.422, 0.315],
  [0.66, 0.342, 0.128],
  [0.264, 0.41, 0.263],
  [0.175, 0.396, 0.255],
];
export function makeForest(scene, fields, sun) {
  const models = [foliage(true), foliage(false)];
  const cells = [];
  for (let x = -50; x <= 50; x++)
    for (let y = -50; y <= 50; y++) if (x * x + y * y < 2500) cells.push([x, y]);
  cells.sort(([x, y], [u, v]) => x * x + y * y - u * u - v * v);
  const stage = new T.Group();
  scene.add(stage);
  const temp = new T.Object3D(),
    mat = gouacheMaterial(sun);
  // Keep overlapping geographic bands, without scaling one forest with the camera.
  const bands = [12, 54, 225, 900, 3600, 14400].map((step) => {
    const group = new T.Group();
    stage.add(group);
    const trees = models.map((geo, i) => {
      const t = new T.InstancedMesh(geo, mat, i ? 1100 : 2350);
      t.setColorAt(0, new T.Color());
      t.count = 0;
      t.layers.enable(1);
      t.frustumCulled = false;
      group.add(t);
      return t;
    });
    return {step, group, trees, points: [], key: ''};
  });
  function spread(b, s, revision) {
    const {step, points, group} = b;
    const exclusions = monuments.filter(
      (p) => Math.abs(p.lat - s.lat) < 0.6 && Math.abs(p.lon - s.lon) < 0.8 && p.radius,
    );
    const ref = weight(s.lon, s.lat, massif) > 0.1 ? 46 : Math.round(s.lat);
    const dx = R * RAD * Math.cos(ref * RAD),
      dy = R * RAD;
    const sx = Math.floor((s.lon * dx) / (step * 5)) * 5,
      sy = Math.floor((s.lat * dy) / (step * 5)) * 5;
    const key = [sx, sy, ref, revision].join('/');
    if (key === b.key) return;
    b.key = key;
    points.length = 0;
    b.stamp = '';
    group.userData = {lon: (sx * step) / dx, lat: (sy * step) / dy};
    // Work outward. When a dense stand fills a batch, the central
    // foreground is always represented before peripheral trees.
    for (const [a, q] of cells) {
      const i = sx + a,
        j = sy + q;
      const density = rand(i + 11, j + 81);
      if (density < 0.31) continue;
      const x = i + rand(i + 44, j),
        y = j + rand(i, j + 33);
      const longitude = (x * step) / dx,
        latitude = (y * step) / dy;
      if (Math.abs(latitude) > 75 || weight(longitude, latitude, city) || weight(longitude, latitude, rome))
        continue;
      const alpine = weight(longitude, latitude, massif) > 0.5;
      const coverType = fields.edition?.habitat(longitude, latitude) || 0;
      if (coverType === 80 || coverType === 70 || coverType === 60 || coverType === 40 || coverType === 50)
        continue;
      const zone = alpine ? 0 : fields.biome(longitude, latitude);
      if (zone < 0) continue;
      const cover =
        coverType === 10 ||
        coverType === 95 ||
        zone === 2 ||
        (zone === 1 ? density > 0.57 : fields.forest(longitude, latitude));
      if (!cover && (!alpine || density < 0.94)) continue;
      const cluster = 1 + Math.floor((step > 300 ? 16 : 10) * Math.pow(rand(j, 519 + i), 2.25));
      for (let n = 0; n < cluster; n++) {
        const angle = n * 2.4 + rand(j, i) * 6,
          r = n === 0 ? 0 : (step > 300 ? 0.29 : 0.34) * Math.sqrt(n);
        const lon = ((x + r * Math.sin(angle)) * step) / dx,
          lat = ((y + r * Math.cos(angle)) * step) / dy;
        if (fields.edition?.blocked(lon, lat)) continue;
        const pixel = fields.edition?.habitat(lon, lat);
        if (pixel === 80 || pixel === 70 || pixel === 60 || pixel === 50 || pixel === 40) continue;
        if (!alpine && n > 0) {
          const kind = fields.biome(lon, lat);
          if (
            kind < 0 ||
            (kind === 0 && pixel !== 10 && pixel !== 95 && !fields.forest(lon, lat)) ||
            (kind === 1 && n > 2)
          )
            continue;
        }
        if (
          alongWall(lon, lat, 10 + step * 0.45) ||
          exclusions.some((p) => Math.hypot((lon - p.lon) * dx, (lat - p.lat) * dy) < p.radius + step * 0.28)
        )
          continue;
        if (fields.bank(lon, lat) < Math.min(355, 0.37 * step) + 9) continue;
        const h = fields.sample(lon, lat, true);
        if (h < (zone > 0 ? 0 : 4) || h > (alpine ? 2170 : 3400)) continue;
        const seed = rand(i + n * 11, j);
        const leaf =
          Math.abs(lat) < 28 ||
          rand(i, j + n * 19 + 1) <
            (alpine
              ? h > 1630
                ? 0.058
                : 0.18
              : h > 970 || Math.abs(lat) > 55
                ? 0.11
                : zone === 1
                  ? 0.91
                  : 0.5)
            ? 1
            : 0;
        const palette = leaf ? (Math.abs(lat) < 28 ? tropical : broadleaf) : evergreen;
        const tint = new T.Color(...palette[Math.floor(rand(i + 19 * n + 3, j + 35) * palette.length)]);
        points.push({lon, lat, h, leaf, seed, tint, angle: rand(i * n, j + n) * 6});
      }
    }
  }
  function plant(b, s, scale, fade) {
    const {step, points, trees, group} = b;
    relative(s, group.userData.lon, group.userData.lat, 0, group.position);
    const stamp = [
      scale.toFixed(3),
      fade.toFixed(3),
      s.d.toFixed(1),
      s.lon.toFixed(5),
      s.lat.toFixed(5),
    ].join('/');
    if (b.stamp === stamp) return;
    b.stamp = stamp;
    for (const t of trees) t.count = 0;
    const cos = Math.cos(s.lat * RAD);
    for (const p of points) {
      const t = trees[p.leaf];
      const dist = (Math.hypot((p.lon - s.lon) * cos, p.lat - s.lat) * R * RAD) / s.d;
      if (dist > 1.2 || t.count >= t.instanceMatrix.count) continue;
      const size = step * (0.35 + 0.78 * p.seed) * (1 - smooth(0.87, 1.21, dist)) * fade;
      relative(group.userData, p.lon, p.lat, p.h * scale - size * 0.085, temp.position);
      temp.scale.set(size, size, size);
      temp.rotation.y = p.angle;
      temp.updateMatrix();
      t.setColorAt(t.count, p.tint);
      t.setMatrixAt(t.count++, temp.matrix);
    }
    for (const t of trees) {
      t.instanceMatrix.needsUpdate = true;
      if (t.instanceColor) t.instanceColor.needsUpdate = true;
    }
  }
  return function update(s, scale, info) {
    stage.visible = s.style === 'mini' && s.showVegetation && s.d < 620000;
    if (!stage.visible) return 0;
    let count = 0;
    for (const b of bands) {
      const size = s.d / b.step;
      const fade = (b.step === 12 ? 1 : smooth(6.5, 19, size)) * (1 - smooth(31, 65, size));
      b.group.visible = fade > 0.022;
      if (!b.group.visible) continue;
      spread(b, s, weight(s.lon, s.lat, massif) > 0.96 ? 0 : info.revision + info.vectorRevision * 1000000);
      plant(b, s, scale, fade);
      for (const t of b.trees) count += t.count;
    }
    return count;
  };
}
