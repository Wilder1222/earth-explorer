import {miniatureShadow} from './miniature-shadow.js';
import * as T from 'three';
import {monuments, pyramids} from './world-sites.js';
import {smooth} from './stream.js';
import {unpack, relative} from './fields.js';

// Small sculpted map symbols. Dimensions and colours are artistic approximations.
// Assemble each model into a single buffer when it enters the view.
const brick = 0xbd442c,
  ivory = 0xfff7dc,
  bronze = 0x82533b,
  metal = 0xbfc8be,
  glass = 0x466577,
  gold = 0xe2ac52;
function sculpture(id, size) {
  const pos = [],
    colors = [];
  const Y = new T.Vector3(0, 1, 0);
  const point = (r, y, a) => [r * Math.cos(a), y, r * Math.sin(a)];
  const values = new Map();
  function triangle(a, b, c, col) {
    if (!values.has(col)) values.set(col, new T.Color(col).convertLinearToSRGB().toArray());
    const rgb = values.get(col);
    pos.push(...a, ...b, ...c);
    colors.push(...rgb, ...rgb, ...rgb);
  }
  function add(g, color, x, y, z, rotation = [0, 0, 0]) {
    if (g.index) g = g.toNonIndexed();
    if (rotation.isQuaternion) g.applyQuaternion(rotation);
    else g.rotateX(rotation[0]).rotateY(rotation[1]).rotateZ(rotation[2]);
    g.translate(x, y, z);
    const a = g.attributes.position.array;
    for (let i = 0; i < a.length; i += 9)
      triangle(a.subarray(i, i + 3), a.subarray(i + 3, i + 6), a.subarray(i + 6, i + 9), color);
    g.dispose();
  }
  function box(x, y, z, w, h, d, color, angle = 0) {
    add(new T.BoxGeometry(w, h, d), color, x, y, z, [0, angle, 0]);
  }
  function shaft(y0, y1, r, t, color, x = 0, z = 0, k = 20) {
    add(new T.CylinderGeometry(t, r, y1 - y0, k), color, x, (y0 + y1) / 2, z);
  }
  function orb(x, y, z, r, color) {
    add(new T.SphereGeometry(r, 24, 14), color, x, y, z);
  }
  function pole(a, b, r, color, k = 7) {
    const d = new T.Vector3(...b).sub(new T.Vector3(...a));
    add(
      new T.CylinderGeometry(r, r, d.length(), k),
      color,
      (a[0] + b[0]) / 2,
      (a[1] + b[1]) / 2,
      (a[2] + b[2]) / 2,
      new T.Quaternion().setFromUnitVectors(Y, d.normalize()),
    );
  }
  if (id === 'pearl') {
    shaft(-12, 12, 45, 39, ivory);
    shaft(10, 14, 42, 42, brick);
    for (let i = 0; i < 3; i++) {
      const a = (i * Math.PI * 2) / 3;
      pole(point(53, 0, a), [0, 118, 0], 5, ivory, 12);
      pole(point(10, 0, a), point(10, 297, a), 4.8, metal, 12);
    }
    for (const [y, r] of [
      [85, 25],
      [263, 22.5],
      [350, 8.5],
    ]) {
      orb(0, y, 0, r, 0xc94860);
      shaft(y - r * 0.23, y + r * 0.23, r * 1.028, r * 1.028, glass);
      for (const side of [-1, 1])
        shaft(y + side * r * 0.23 - 0.8, y + side * r * 0.23 + 0.8, r * 1.046, r * 1.046, ivory);
      for (let j = 0; j < 24; j++)
        pole(
          point(r * 1.035, y - r * 0.22, (j * Math.PI) / 12),
          point(r * 1.035, y + r * 0.22, (j * Math.PI) / 12),
          0.29,
          ivory,
        );
    }
    for (let y = 125; y <= 230; y += 25) {
      shaft(y - 1, y + 1, 15, 15, ivory);
      orb(0, y, 0, 10, 0x923041);
    }
    shaft(271, 351, 9, 4, ivory);
    for (let i = 0; i < 10; i++)
      shaft(350 + i * 11.8, 361.8 + i * 11.8, 4 - i * 0.36, 3.64 - i * 0.36, i % 2 ? brick : ivory);
  }
  if (id === 'toronto') {
    shaft(-18, 350, 27, 8, 0xd4cabc, 0, 0, 9);
    for (let i = 0; i < 3; i++) {
      const a = (i * Math.PI * 2) / 3;
      pole(point(15, -4, a), point(7, 333, a), 3.8, ivory);
      pole(point(18, -4, a), point(9, 333, a), 1.8, glass);
    }
    shaft(322, 345, 12, 27, metal);
    shaft(345, 358, 27, 30, glass);
    for (let i = 0; i < 4; i++) shaft(345 + i * 4, 346 + i * 4, 28 + i, 28 + i, ivory);
    shaft(359, 369, 29, 14, ivory);
    shaft(369, 445, 10, 6, metal);
    shaft(442, 450, 9, 10, glass);
    shaft(450, 453, 11, 5, ivory);
    for (let i = 0; i < 10; i++)
      shaft(453 + i * 10, 463 + i * 10, 4 - i * 0.34, 3.66 - i * 0.34, i % 2 ? brick : ivory);
  }
  if (id === 'dubai') {
    const blue = 0x8fb4bc;
    for (let wing = 0; wing < 3; wing++) {
      const angle = (wing * 2 * Math.PI) / 3 + 0.18;
      for (let i = 0; i < 7; i++) {
        const r = 59 - 8.35 * i,
          h = 94 + 83 * i + wing * 27;
        const [x, , z] = point(r, 0, angle);
        const width = 14 - i * 0.86;
        shaft(-15, h, width, width, blue, x, z, 16);
        shaft(h - 1.8, h + 0.45, width + 1, width + 1, ivory, x, z);
        for (let j = 4; j < h - 2; j += 10) shaft(j, j + 0.85, width + 0.46, width + 0.46, metal, x, z, 16);
        for (let j = -3; j <= 3; j++) {
          const [u, , v] = point(width, 0, angle + j * 0.45);
          pole([x + u, 0, z + v], [x + u, h, z + v], 0.62, ivory);
        }
      }
    }
    shaft(-5, 690, 17, 8, glass);
    for (let i = 0; i < 7; i++)
      shaft(635 + i * 18, 653 + i * 18, 9.4 - i * 1.12, 9.4 - i * 1.12, i % 2 ? ivory : metal);
    shaft(755, 828, 2, 0.56, ivory);
  }
  if (id === 'giza') {
    const {w, h} = size;
    const a = Math.PI * 0.25;
    function corner(i, t) {
      return point(w * 0.707107 * (1 - t), h * t, a + (i * Math.PI) / 2);
    }
    for (let i = 0; i < 4; i++) {
      const layers = 52;
      for (let j = -5; j < layers; j++) {
        const p = j / layers,
          q = (j + 1) / layers;
        const tone = w === 215 && q > 0.81 ? ivory : [0xe7b873, 0xd5a060, 0xdeac6c, 0xe4b479][(j + 9) % 4];
        triangle(corner(i, p), corner(i + 1, p), corner(i, q), tone);
        triangle(corner(i, q), corner(i + 1, p), corner(i + 1, q), tone);
      }
    }
  }
  if (id === 'tokyo') {
    const rad = (y) => 9 + 60 * Math.pow(1 - Math.min(y / 249, 1), 3.75);
    const red = 0xd64a21;
    for (let j = 0; j < 18; j++) {
      const base = j * 13.8,
        top = base + 13.8,
        r = rad(base),
        t = rad(top);
      const color = j < 6 || Math.floor(j / 2) % 2 === 0 ? red : ivory;
      for (let i = 0; i < 4; i++) {
        const a = (i * Math.PI) / 2 + 0.5,
          b = a + Math.PI / 2;
        const p = point(r, base, a),
          q = point(t, top, a),
          u = point(t, top, b),
          v = point(r, base, b);
        pole(p, q, j < 7 ? 1.8 : 1.1, color);
        pole(p, v, 0.67, color);
        pole(p, u, 0.7, color);
        pole(q, v, 0.7, color);
      }
    }
    box(0, 5, 0, 63, 16, 58, ivory);
    for (const [y, w] of [
      [145, 43],
      [248, 19],
    ]) {
      shaft(y - 6, y + 6, w * 0.6, w * 0.6, glass, 0, 0, 8);
      for (const side of [-6, 0, 6])
        shaft(y + side - 1.1, y + side + 1.1, w * 0.66, w * 0.66, ivory, 0, 0, 8);
    }
    for (let i = 0; i < 8; i++)
      shaft(253 + i * 10, 263 + i * 10, 4 - 0.388 * i, 3.612 - 0.388 * i, i % 2 ? ivory : red);
  }
  if (id === 'bigben') {
    const ash = 0xc89858;
    box(0, 31, 0, 11.9, 76, 11.9, ash);
    for (const side of [-1, 1])
      for (let i = -5; i <= 5; i++) {
        const c = i % 2 ? 0xe9cd87 : bronze;
        box(i, 31, 6.02 * side, 0.48, 50, 0.4, c);
        box(6.02 * side, 31, i, 0.4, 50, 0.48, c);
      }
    for (let i = 0; i < 4; i++) {
      const a = (i * Math.PI) / 2;
      const dial = (x, y, d) => [d * Math.sin(a) + x * Math.cos(a), y, d * Math.cos(a) - x * Math.sin(a)];
      pole(dial(0, 61.5, 6), dial(0, 61.5, 6.3), 4.32, gold, 32);
      pole(dial(0, 61.5, 6.31), dial(0, 61.5, 6.45), 3.76, ivory, 32);
      for (let k = 0; k < 12; k++) {
        const p = (k * Math.PI) / 6;
        pole(
          dial(3.05 * Math.cos(p), 61.5 + 3.05 * Math.sin(p), 6.48),
          dial(3.65 * Math.cos(p), 61.5 + 3.65 * Math.sin(p), 6.48),
          0.14,
          bronze,
        );
      }
      for (const [x, y] of [
        [-1.68, 63.1],
        [2.7, 63],
      ])
        pole(dial(0, 61.5, 6.55), dial(x, y, 6.55), 0.19, 0x242829);
      pole(dial(5.7, 67, 5.7), dial(5.7, 76, 5.7), 0.54, gold);
    }
    for (const y of [55, 56.5, 67, 69]) box(0, y, 0, 13.6, 0.82, 13.6, 0xeec577);
    const spire = (y, h, r, t) =>
      add(new T.CylinderGeometry(t, r, h, 4), 0x33514e, 0, y + h * 0.5, 0, [0, Math.PI * 0.25, 0]);
    spire(69, 9, 9, 4.2);
    box(0, 80, 0, 6.4, 5, 6.4, bronze);
    spire(82, 12, 5.1, 0.37);
    shaft(94, 97, 0.47, 0.05, gold);
  }
  if (id === 'heaven') {
    const blue = 0x22548b;
    for (let j = 0; j < 3; j++) {
      const radius = 35 - 5.5 * j,
        y = j * 2;
      shaft(y || -7, y + 2, radius, radius, ivory, 0, 0, 72);
      for (let i = 0; i < 80; i++) {
        if (i % 10 === 0) continue;
        const a = (i * Math.PI) / 40;
        pole(point(radius - 0.5, y + 2, a), point(radius - 0.5, y + 3.15, a), 0.14, ivory);
        if (i % 10 !== 9)
          pole(
            point(radius - 0.5, y + 2.85, a),
            point(radius - 0.5, y + 2.85, a + Math.PI / 40),
            0.13,
            ivory,
          );
      }
    }
    for (let i = 0; i < 8; i++) {
      const a = (i * Math.PI) / 4;
      for (let j = 0; j < 24; j++) {
        const p = point(37 - j * 0.62, 0.29 * j, a);
        box(...p, 0.9, 0.4, 4.2, ivory, -a);
      }
    }
    for (let i = 0; i < 3; i++) {
      const r = 16 - i * 2.6,
        base = [6, 17.6, 24.3][i],
        eave = [14, 21, 27.5][i];
      shaft(base, eave, r - 3, r - 3, brick, 0, 0, 36);
      for (let j = 0; j < 36; j++) {
        const a = (j * Math.PI) / 18;
        pole(point(r - 2.6, base, a), point(r - 2.6, eave, a), 0.32, 0xac3019);
      }
      shaft(eave - 1.4, eave, r - 1, r, 0x276365, 0, 0, 48);
      shaft(eave - 0.3, eave + 0.23, r + 0.5, r + 0.5, gold, 0, 0, 48);
      for (let j = 0; j < 10; j++) {
        const profile = (t) => [
          r + 0.5 - (i === 2 ? r : 5) * t,
          eave + 0.22 + (i === 2 ? 10.4 : 4.2) * (0.41 * t + 0.59 * t * t),
        ];
        const [a, b] = profile(j / 10),
          [c, d] = profile((j + 1) / 10);
        shaft(b, d, a, c, blue, 0, 0, 56);
        for (let k = 0; k < 24; k++)
          pole(point(a, b, (k * Math.PI) / 12), point(c, d, (k * Math.PI) / 12), 0.105, 0x5285a7);
      }
    }
    orb(0, 39, 0, 1.2, gold);
    shaft(39, 41, 0.5, 0.055, gold);
  }
  if (id === 'crane') {
    box(0, 0.2, 0, 33, 4, 33, ivory);
    for (let i = 0; i < 5; i++) {
      const r = 11.9 - i * 1.49,
        y = 2 + i * 8.25;
      box(0, y + 3.3, 0, 1.65 * r, 7, 1.65 * r, 0x97371c);
      box(0, y, 0, 2 * r + 1, 0.68, 2 * r + 1, 0xe4ba88);
      for (let side = 0; side < 4; side++) {
        const a = (side * Math.PI) / 2;
        const pt = (u, h, v) => [u * Math.cos(a) - v * Math.sin(a), h, u * Math.sin(a) + v * Math.cos(a)];
        for (let j = -4; j <= 4; j++) {
          const x = j * r * 0.234;
          pole(pt(x, y, r * 0.92), pt(x, y + 5.3, r * 0.92), 0.21, brick);
          pole(pt(x, y, r), pt(x, y + 1.5, r), 0.115, bronze);
          if (j < 4) box(...pt(x + r * 0.117, y + 2.93, r * 0.832), r * 0.148, 3.15, 0.1, glass, -a);
        }
        for (const dy of [1, 1.45, 4.68]) pole(pt(-r, y + dy, r), pt(r, y + dy, r), 0.099, gold);
        const roof = (t, u) => {
          const w = (r + 2.74) * (1 - t) + (i === 4 ? 0.2 : r - 2.63) * t;
          return pt(
            u * w,
            y + 5.12 + Math.pow(Math.abs(u), 4) * 1.58 * (1 - t) + t * t * (i === 4 ? 8.05 : 3.1),
            w,
          );
        };
        for (let k = 0; k < 7; k++)
          for (let j = -9; j < 9; j++) {
            const p = k / 7,
              q = (k + 1) / 7,
              u = j / 9,
              v = (j + 1) / 9;
            const c = j % 2 ? 0xecaa32 : 0xd58521;
            triangle(roof(p, u), roof(q, u), roof(p, v), c);
            triangle(roof(p, v), roof(q, u), roof(q, v), c);
            if (k === 0) pole(roof(0, u), roof(0, v), 0.19, bronze);
            if (j === -9) pole(roof(p, u), roof(q, u), 0.19, 0xffd46a);
          }
      }
    }
    shaft(48, 52, 0.54, 0.08, gold);
    orb(0, 50, 0, 0.66, gold);
  }
  if (id === 'taj') {
    const marble = 0xfff9e8,
      shadow = 0x735e56;
    box(0, -0.4, 0, 97, 14, 97, 0xc7afa1);
    box(0, 6.7, 0, 98, 0.74, 98, marble);
    box(0, 1, 0, 99, 1, 99, 0xdfc7ad);
    const dome = (x, y, z, r) => {
      const profile = [
        [0, 0.81],
        [0.18, 0.98],
        [0.4, 1.04],
        [0.7, 0.98],
        [1, 0.83],
        [1.32, 0.46],
        [1.55, 0.03],
      ];
      for (let i = 0; i < profile.length - 1; i++) {
        const [a, b] = profile[i],
          [c, d] = profile[i + 1];
        shaft(y + a * r, y + c * r, b * r, d * r, marble, x, z, 36);
      }
      shaft(y + 1.5 * r, y + 2 * r, r * 0.05, 0.056, gold, x, z);
    };
    shaft(7, 29, 24.1, 24.1, marble, 0, 0, 8);
    shaft(28, 39, 10.4, 10.4, marble, 0, 0, 36);
    dome(0, 38, 0, 13.9);
    for (let i = 0; i < 4; i++) {
      const a = i * Math.PI * 0.5;
      const p = (x, y, z) => [x * Math.cos(a) - z * Math.sin(a), y, x * Math.sin(a) + z * Math.cos(a)];
      box(...p(0, 21, 23), 16, 28, 7, marble, -a);
      const arch = (x, y, w, h, z) => {
        box(...p(x, y + h * 0.37, z), w, h * 0.75, 0.21, shadow, -a);
        for (let k = 0; k < 7; k++)
          box(
            ...p(x, y + h * (0.75 + 0.037 * k), z),
            w * Math.sqrt(1 - (k / 7) ** 2),
            h * 0.042,
            0.22,
            shadow,
            -a,
          );
      };
      arch(0, 7.3, 11.7, 23.4, 26.55);
      for (const dx of [-6.8, 6.8]) box(...p(dx, 21, 26.64), 0.45, 26, 0.28, 0xc2ac96, -a);
      box(...p(0, 34.3, 26.64), 14, 0.35, 0.28, 0xc2ac96, -a);
      for (const side of [-1, 1]) {
        box(...p(side * 15, 18, 20), 14, 22, 6, marble, -a);
        for (const y of [8, 18]) for (const x of [11.4, 17.8]) arch(side * x, y, 4.6, 8.1, 23.05);
        const [x, , z] = p(side * 8, 0, 26);
        shaft(7, 37, 0.5, 0.46, marble, x, z);
        orb(x, 37, z, 0.42, gold);
      }
      const [x, , z] = p(43, 0, 43);
      shaft(7, 43, 2.86, 1.82, marble, x, z);
      for (const yy of [18, 31, 42]) shaft(yy, yy + 0.66, 3.06, 3.1, ivory, x, z);
      dome(x, 43, z, 2.46);
      const [u, , v] = p(13, 0, 13);
      shaft(27, 34, 4.1, 4.1, ivory, u, v);
      dome(u, 34, v, 4.51);
    }
  }
  if (id === 'sydney') {
    box(0, 1, 0, 89, 12, 149, 0xa57b59);
    box(0, 7, 0, 92, 3, 152, 0xe0c091);
    box(0, 8.5, 0, 93, 1, 152, 0xf1d5a6);
    for (const side of [-1, 1]) {
      box(side * 44.7, 3, 0, 1, 4, 135, 0x6b5545);
      for (let j = -66; j < 67; j += 5) box(side * 45, 3, j, 1.5, 5, 1.6, 0xe6c698);
      box(0, 3, side * 74.6, 80, 4, 1, 0x684f3c);
    }
    for (let i = 0; i < 12; i++) box(0, i * 0.78, 91 - i * 1.13, 80, 1, 2, 0xe6d4af);
    function sail(x, z, w, d, h, flip) {
      // Ribbed, curved shell tapering into a common springing point.
      function pt(u, t) {
        const wave = Math.pow(Math.max(0, Math.cos(u * Math.PI * 0.5)), 0.72);
        return [
          x + u * w * Math.sqrt(t),
          8.85 + h * wave * Math.sin(t * 1.28) + 2 * t,
          z + flip * (d * t * (0.69 + 0.31 * wave)),
        ];
      }
      for (let i = -14; i < 14; i++) {
        const a = i / 14,
          b = (i + 1) / 14;
        for (let j = 0; j < 10; j++) {
          const p = j / 10,
            q = (j + 1) / 10;
          const tone = i % 3 === 0 ? 0xeae8d5 : 0xfffce3;
          triangle(pt(a, p), pt(a, q), pt(b, q), tone);
          triangle(pt(a, p), pt(b, q), pt(b, p), tone);
        }
        const origin = [x, 9, z + flip * d * 0.72];
        triangle(origin, pt(a, 1), pt(b, 1), 0x345461);
        if (i % 2 === 0) pole(origin, pt(a, 1), 0.29, metal);
        pole(pt(a, 1), pt(b, 1), 0.86, ivory);
      }
    }
    for (const [x, z, w, d, h] of [
      [-20, 0, 24, 48, 53],
      [21, 14, 21, 43, 44],
    ]) {
      sail(x, z, w, d, h, -1);
      sail(x, z - 68, w, d * 0.82, h * 0.76, 1);
      sail(x, z + 32, w * 0.93, d * 0.78, h * 0.72, -1);
      sail(x, z + 53, w * 0.7, d * 0.53, h * 0.51, -1);
      sail(x, z + 34, w * 0.8, d * 0.68, h * 0.49, 1);
    }
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  g.setAttribute('color', new T.Float32BufferAttribute(colors, 3));
  return g;
}
// Local east/up/south coordinates in 2 mm increments, followed by an sRGB face colour.
export function unpackStone(bytes, units = 500) {
  if (!bytes.byteLength || bytes.byteLength % 21) throw Error('Invalid monument data');
  const view = new DataView(bytes);
  const pos = new Float32Array((bytes.byteLength / 21) * 9),
    rgb = new Float32Array(pos.length);
  for (let i = 0, j = 0; i < bytes.byteLength; i += 21)
    for (let n = 0; n < 9; n++, j++) {
      pos[j] = view.getInt16(i + n * 2, true) / units;
      rgb[j] = view.getUint8(i + 18 + (n % 3)) / 255;
    }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.BufferAttribute(pos, 3));
  g.setAttribute('color', new T.BufferAttribute(rgb, 3));
  return g;
}
export async function symbols(scene, fields, sun, assets, redraw) {
  const carved = new Map(
    await Promise.all(
      monuments.filter((p) => p.mesh).map(async (p) => [p.id, await assets.loadBinary(p.id + '.tri')]),
    ),
  );
  const material = new T.ShaderMaterial({
    side: T.DoubleSide,
    uniforms: {sun, ...fields.shading},
    vertexShader: `attribute vec3 color;varying vec3 tint,pt;
 void main(){tint=color;pt=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*viewMatrix*vec4(pt,1.);}`,
    fragmentShader:
      miniatureShadow +
      `varying vec3 tint,pt;uniform vec3 sun;
 void main(){
 vec3 n=normalize(cross(dFdx(pt),dFdy(pt)));
 float key=max(0.,dot(n,sun));
 vec3 c=tint*(vec3(.578,.63,.694)+key*vec3(.53,.446,.33)+.074*n.y);

 float wash=sin(pt.y*.66+sin((pt.x+pt.z)*.51))*.018+sin(pt.x*2.+pt.z*.6+pt.y)*.009;
 c=(c+wash)*washShadow(pt,n,sun);
 writeSurface(n,.58,0.);
    gl_FragColor=vec4(c*mix(.38,1.,smoothstep(-.13,.22,sun.y)),1.);
 }`,
  });
  const items = monuments.flatMap((p) =>
    p.id === 'giza'
      ? pyramids.map(([lon, lat, w, h]) => ({...p, lon, lat, w, h}))
      : [{...p, meshSource: p.mesh, mesh: null}],
  );
  return (s, scale) => {
    let count = 0;
    for (const p of items) {
      if (p.mesh) p.mesh.visible = false;
      if (
        s.style !== 'mini' ||
        s.d > 47000 ||
        Math.abs(s.lat - p.lat) > 0.65 ||
        Math.abs(s.lon - p.lon) > 0.95
      )
        continue;
      const dist = Math.hypot((p.lon - s.lon) * Math.cos((s.lat * Math.PI) / 180), s.lat - p.lat) * 111195;
      const f = (1 - smooth(23000, 47000, s.d)) * (1 - smooth(23000, 42000, dist));
      if (f <= 0) continue;
      if (p.carved && !p.mesh && !p.geometry) {
        if (!p.loading) {
          const key = 'editions/' + p.id + '.tri.gz';
          p.loading = assets
            .loadBinary(key)
            .then(unpack)
            .then((bytes) => {
              p.geometry = unpackStone(bytes, 32);
              assets.release(key);
              redraw();
            })
            .catch((e) => {
              console.warn(p.id, e);
              setTimeout(() => {
                p.loading = null;
                redraw();
              }, 15000);
            });
        }
        continue;
      }
      if (!p.mesh) {
        p.mesh = new T.Mesh(
          p.meshSource ? unpackStone(carved.get(p.id)) : p.geometry || sculpture(p.id, p),
          material,
        );
        p.mesh.layers.enable(1);
        scene.add(p.mesh);
        p.mesh.rotation.y =
          ([
            'liberty',
            'moai',
            'corcovado',
            'treasury',
            'gate',
            'arc',
            'petronas',
            'marina',
            'indiagate',
            'azadi',
            'dome',
            'arcus',
            'hoc',
            'pantheon',
            'boc',
          ].includes(p.id)
            ? ((p.pose[1] - 14) * Math.PI) / 180
            : 0) ||
          p.rotation ||
          (p.id === 'sydney' ? -0.17 : 0);
      }
      p.mesh.visible = true;
      count++;
      const base = Math.max(0, fields.sample(p.lon, p.lat, true));
      relative(s, p.lon, p.lat, scale * base, p.mesh.position);
      p.mesh.scale.setScalar(f);
    }
    return count;
  };
}
