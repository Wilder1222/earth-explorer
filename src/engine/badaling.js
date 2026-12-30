import * as T from 'three';
import {relative} from './fields.js';
import {smooth} from './stream.js';
import wall from '../../assets/badaling.json' with {type: 'json'};

const anchor = {lon: 116.015, lat: 40.359};
const east = 111195 * Math.cos((anchor.lat * Math.PI) / 180);
export function alongWall(lon, lat, margin) {
  if (Math.abs(lon - anchor.lon) > 0.018 || Math.abs(lat - anchor.lat) > 0.014) return false;
  for (const [, path] of wall.paths) {
    for (let i = 1; i < path.length; i++) {
      const a = path[i - 1],
        b = path[i],
        y = (lat - a[1]) * 111195,
        dy = (b[1] - a[1]) * 111195;
      if (Math.abs(y) > Math.abs(dy) + margin) continue;
      const x = (lon - a[0]) * east,
        dx = (b[0] - a[0]) * east;
      const f = Math.max(0, Math.min(1, (x * dx + y * dy) / (dx * dx + dy * dy || 1)));
      if ((x - dx * f) ** 2 + (y - dy * f) ** 2 < margin * margin) return true;
    }
  }
  return false;
}
// Resample the surveyed line on the same DEM as the continuous terrain.
// The per-instance shear keeps walls vertical on sloping mountain paths.
export function badaling(scene, fields, sun) {
  let mesh,
    stamp = '',
    sections = [];
  const tint = [0x988b77, 0xd2c09b, 0x7d705c, 0xc5b598, 0xebdfbc, 0x433c33].map((x) =>
    new T.Color(x).convertLinearToSRGB(),
  );
  const matrix = new T.Matrix4();
  function build() {
    for (const [, path] of wall.paths) {
      const chain = [];
      for (let i = 1; i < path.length; i++) {
        const [x, y] = path[i - 1],
          [u, v] = path[i];
        const n = Math.ceil(Math.hypot((x - u) * east, (y - v) * 111195) / 3.44);
        for (let j = 0; j < n; j++) chain.push([x + ((u - x) * j) / n, y + ((v - y) * j) / n]);
      }
      chain.push(path.at(-1));
      sections.push(chain);
    }
    const count = sections.reduce((s, a) => s + a.length * 6, 0) + wall.towers.length * 50;
    const mat = new T.ShaderMaterial({
      uniforms: {sun},
      vertexShader: `
      varying vec3 col,P;
      void main(){
        col=instanceColor;
        P=(modelMatrix*instanceMatrix*vec4(position,1.)).xyz;
        gl_Position=projectionMatrix*viewMatrix*vec4(P,1.);
      }`,
      fragmentShader: `
      uniform vec3 sun;varying vec3 col,P;
      void main(){
        vec3 n=normalize(cross(dFdx(P),dFdy(P)));
        float light=max(0.,dot(sun,n));
        float masonry=1.-.09*(1.-smoothstep(.0,.084,fract(P.y*2.)))*(1.-smoothstep(.08,.38,fwidth(P.y)));
        writeSurface(n,.8,0.);
    gl_FragColor=vec4(col*(vec3(.54,.61,.68)+light*vec3(.61,.52,.4)+n.y*.095)*masonry*mix(.31,1.,smoothstep(-.12,.22,sun.y)),1.);
      }`,
    });
    mesh = new T.InstancedMesh(new T.BoxGeometry(), mat, count);
    mesh.layers.enable(1);
    mesh.frustumCulled = false;
    scene.add(mesh);
  }
  function refresh(scale, size) {
    let k = 0;
    const point = ([lon, lat]) => relative(anchor, lon, lat, fields.sample(lon, lat, true) * scale);
    function place(p, c, s, slope = 0) {
      return (x, y, z, w, h, d, ink) => {
        matrix.set(
          c * w,
          0,
          -s * d,
          p.x + c * x - s * z,
          slope * w,
          h,
          0,
          p.y + y + slope * x,
          s * w,
          0,
          c * d,
          p.z + s * x + c * z,
          0,
          0,
          0,
          1,
        );
        mesh.setMatrixAt(k, matrix);
        mesh.setColorAt(k++, tint[ink]);
      };
    }
    for (const chain of sections) {
      let a = point(chain[0]);
      for (let i = 1; i < chain.length; i++) {
        const b = point(chain[i]);
        const dx = b.x - a.x,
          dz = b.z - a.z,
          l = Math.hypot(dx, dz);
        if (l < 0.03) continue;
        const box = place(a, dx / l, dz / l, (b.y - a.y) / l);
        const h = 7.8 * size;
        box(l * 0.5, (h - 7) / 2, 0, l + 0.75 * size, h + 7, 6.8 * size, 0);
        box(l * 0.5, h, 0, l + 0.36 * size, 0.44 * size, 6.93 * size, 1);
        for (const u of [-1, 1]) {
          box(l * 0.5, h + 0.65 * size, u * 3.03 * size, l + 0.36 * size, 1.18 * size, 0.89 * size, 2);
          box(l * 0.5, h + 1.65 * size, u * 3.03 * size, l * 0.62, 0.96 * size, 0.95 * size, 3);
        }
        a = b;
      }
    }
    for (const [, , lon, lat, angle] of wall.towers) {
      const p = point([lon, lat]);
      const box = place(p, Math.cos(angle), Math.sin(angle));
      box(0, 3 * size - 2, 0, 14.2 * size, 12 * size + 4, 14.2 * size, 2);
      box(0, 8.8 * size, 0, 14.9 * size, 1 * size, 14.9 * size, 4);
      box(0, 12.5 * size, 0, 12.5 * size, 7.4 * size, 12.5 * size, 0);
      box(0, 16.3 * size, 0, 13.6 * size, 0.88 * size, 13.6 * size, 4);
      for (let j = 0; j < 4; j++) {
        const a = angle + (j * Math.PI) / 2;
        const side = place(p, Math.cos(a), Math.sin(a));
        side(0, 17.1 * size, 6.21 * size, 13.25 * size, 1.24 * size, 0.82 * size, 2);
        for (let w = -2; w <= 2; w++)
          side(w * 2.85 * size, 18.17 * size, 6.21 * size, 1.71 * size, 1.1 * size, 0.94 * size, 3);
        for (const w of [-1, 0, 1])
          side(w * 3.75 * size, 12.76 * size, 6.28 * size, 1.72 * size, 3.36 * size, 0.14 * size, 5);
      }
    }
    mesh.count = k;
    mesh.instanceMatrix.needsUpdate = true;
    mesh.instanceColor.needsUpdate = true;
  }
  return (s, scale, info) => {
    if (mesh) mesh.visible = false;
    if (
      s.style !== 'mini' ||
      s.d > 24800 ||
      Math.abs(s.lat - anchor.lat) > 0.26 ||
      Math.abs(s.lon - anchor.lon) > 0.33
    )
      return 0;
    if (!mesh) build();
    relative(s, anchor.lon, anchor.lat, 0, mesh.position);
    const fade =
      (1 - smooth(12500, 24800, s.d)) *
      (1 - smooth(11800, 24500, Math.hypot(mesh.position.x, mesh.position.z)));
    if (fade < 0.02) return 0;
    mesh.visible = true;
    const size = (1 + 0.97 * smooth(360, 1850, s.d)) * fade;
    const key = [info.heightRevision, scale.toFixed(4), size.toFixed(3)].join('/');
    if (key !== stamp || info.fading) {
      refresh(scale, size);
      stamp = info.fading ? '' : key;
    }
    return 1;
  };
}
