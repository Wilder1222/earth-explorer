import * as T from 'three';

// Visual reconstruction in metres. Four tapered trusses leave the space under
// the first platform open. All elements use a single instanced draw per pass.
export function ironwork() {
  const pieces = [];
  const add = (x, y, z, w, h, d, tint, rot = new T.Quaternion()) => {
    const mat = new T.Matrix4().compose(new T.Vector3(x, y, z), rot, new T.Vector3(w, h, d));
    pieces.push([mat, new T.Color(tint)]);
  };
  const oxide = 0x674a3a,
    steel = 0x906b51,
    gold = 0xb38a62,
    plaque = 0x332d2a;
  const v = (x, y, z) => new T.Vector3(x, y, z);
  function beam(a, b, width, c = steel) {
    const delta = b.clone().sub(a),
      mid = a.clone().lerp(b, 0.5);
    const rot = new T.Quaternion().setFromUnitVectors(v(0, 1, 0), delta.clone().normalize());
    add(mid.x, mid.y, mid.z, width, delta.length() + 0.25 * width, width, c, rot);
  }
  const levels = [
    [0, 52, 10],
    [22, 44, 8.2],
    [40, 37, 7.3],
    [57, 32.5, 6.3],
    [86, 24, 5.5],
    [116, 17, 4.85],
    [140, 13, 3.8],
    [169, 9.5, 3.35],
    [202, 7, 2.65],
    [240, 5.1, 2.12],
    [276, 4.0, 1.65],
  ];
  for (const sx of [-1, 1])
    for (const sz of [-1, 1]) {
      add(sx * 52, 1.65, sz * 52, 24, 5, 24, 0xbaa692);
      const point = ([y, r, w], x, z) => v(sx * r + x * w, y, sz * r + z * w);
      const corners = [
        [1, 1],
        [1, -1],
        [-1, -1],
        [-1, 1],
      ];
      for (let j = 0; j < levels.length - 1; j++) {
        const lower = levels[j],
          upper = levels[j + 1],
          gauge = 0.21 + lower[2] * 0.165;
        for (let i = 0; i < 4; i++) {
          const a = corners[i],
            b = corners[(i + 1) % 4];
          const lo = point(lower, ...a),
            hi = point(upper, ...a),
            lo2 = point(lower, ...b),
            hi2 = point(upper, ...b);
          beam(lo, hi, gauge, oxide);
          const count = j < 5 ? 4 : 6;
          for (let k = 0; k < count; k++) {
            const at = (u, t) => lo.clone().lerp(hi, t).lerp(lo2.clone().lerp(hi2, t), u);
            const h = k / count,
              next = (k + 1) / count;
            beam(at(0, h), at(1, h), gauge * 0.62, steel);
            beam(at(0, h), at(1, next), gauge * 0.45, steel);
            beam(at(1, h), at(0, next), gauge * 0.45, steel);
          }
        }
      }
    }
  for (let i = 0; i < 4; i++) {
    const face = (x, y, z) => [v(x, y, z), v(-z, y, x), v(-x, y, -z), v(z, y, -x)][i];
    const arch = (t) =>
      face(98 * (t - 0.5), 14 + 36 * Math.pow(Math.sin(Math.PI * t), 0.65), 49 - 10 * Math.sin(Math.PI * t));
    for (let k = 0; k < 36; k++) {
      const a = arch(k / 36),
        b = arch((k + 1) / 36);
      beam(a, b, 1.8, oxide);
      const c = face((k / 36 - 0.5) * 83, 54, 40);
      beam(a, c, 0.58, steel);
      beam(b, c, 0.43, steel);
    }
    for (let j = 3; j < levels.length - 1; j++) {
      const [low, r, w] = levels[j],
        [high, s, g] = levels[j + 1];
      const a = r - w,
        b = s - g;
      const segments = j < 5 ? 2 : 3;
      for (let l = 0; l < segments; l++) {
        const p = (dir, t) =>
          face(dir * T.MathUtils.lerp(a, b, t), T.MathUtils.lerp(low, high, t), T.MathUtils.lerp(r, s, t));
        const u = l / segments,
          t = (l + 1) / segments;
        beam(p(-1, u), p(1, u), 0.78, oxide);
        beam(p(-1, u), p(1, t), 0.74, steel);
        beam(p(1, u), p(-1, t), 0.74, steel);
      }
    }
  }
  for (const [y, size] of [
    [57, 83],
    [116, 46],
    [276, 18],
  ]) {
    add(0, y - 2.8, 0, size, 2.6, size, oxide);
    add(0, y - 0.92, 0, size + 0.85, 1.2, size + 0.85, gold);
    add(0, y + 0.35, 0, size - 1.5, 1.1, size - 1.5, plaque);
    add(0, y + 1.05, 0, size, 0.48, size, gold);
    add(0, y + 1.87, 0, size - 7, 1.8, size - 7, steel);
    for (let i = 0; i < 4; i++)
      for (let k = 0; k < size; k += 2.25) {
        const x = i % 2 ? ((i - 2) * size) / 2 : k - size / 2,
          z = i % 2 ? k - size / 2 : ((i - 1) * size) / 2;
        add(x, y - 0.2, z, 0.27, 3.75, 0.27, gold);
      }
  }
  add(0, 284, 0, 10, 12, 10, oxide);
  for (let j = 0; j < 5; j++) {
    const w = [6.7, 4.3, 2.2, 1.45, 0.78][j];
    add(0, 291 + j * 8, 0, w, 8.2, w, j === 4 ? 0xbfc5cd : steel);
    add(0, 294 + j * 8, 0, w * 1.25, 0.86, w * 1.25, plaque);
  }
  const mesh = new T.InstancedMesh(
    new T.BoxGeometry(),
    new T.MeshStandardMaterial({metalness: 0.33, roughness: 0.52}),
    pieces.length,
  );
  pieces.forEach(([m, c], i) => {
    mesh.setMatrixAt(i, m);
    mesh.setColorAt(i, c);
  });
  return mesh;
}
