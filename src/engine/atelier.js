// The photograph never enters a shader. Use a limited wash over the material
// selected by the map, with saturation and brightness clamped for legibility.
import {mix, clamp} from './stream.js';
export function tintPaint(rgb, sample, amount = 0.32) {
  if (!sample) return rgb;
  const luminance = (a) => a[0] * 0.28 + a[1] * 0.59 + a[2] * 0.13;
  const source = luminance(sample),
    target = luminance(rgb);
  const diffuse = clamp(source + 25, target * 0.74, Math.min(244, target * 1.16));
  return rgb.map((v, i) => Math.round(clamp(mix(v, diffuse + (sample[i] - source) * 1.19, amount), 0, 255)));
}

export function plateTexture(grid, n, reef, land) {
  const side = land ? (n - 1) * 4 + 1 : n;
  const pixels = new Uint8Array(side * side * 4);
  // Bilinear upsampling exactly preserves the old DEM sample locations.
  for (let y = 0, i = 0; y < side; y++) {
    const fy = land ? y * 0.25 : y,
      dy = fy % 1,
      lo = (fy | 0) * n,
      hi = Math.min(n * n - n, lo + n);
    for (let x = 0; x < side; x++, i++) {
      const fx = land ? x * 0.25 : x,
        dx = fx % 1,
        a = fx | 0,
        b = Math.min(n - 1, a + 1);
      const v =
        Math.round(mix(mix(grid[lo + a], grid[lo + b], dx), mix(grid[hi + a], grid[hi + b], dx), dy)) + 32768;
      pixels[i * 4] = v >> 8;
      pixels[i * 4 + 1] = v & 255;
      if (reef)
        pixels[i * 4 + 2] = Math.round(
          mix(mix(reef[lo + a], reef[lo + b], dx), mix(reef[hi + a], reef[hi + b], dx), dy),
        );
      pixels[i * 4 + 3] = land?.[i] || 0;
    }
  }
  return {pixels, side};
}

export function studioMesh(raw, r, palette) {
  const view = new DataView(raw),
    u = (o) => view.getUint32(o, true);
  const n = u(4),
    ng = u(8),
    nv = u(12),
    nf = u(16),
    nfine = u(20);
  const origin = 24 + n * n,
    v = origin + 16 * ng,
    t = v + 6 * nv,
    c = t + nf * 12;
  if (
    view.getUint32(0) !== 0x53543130 ||
    r.studio.cells !== n ||
    n !== 4 * r.n - 3 ||
    nf !== r.studio.faces ||
    nfine !== r.studio.facetris ||
    c + nf !== view.byteLength
  )
    throw Error('Invalid atelier ' + r.id);
  const cover = new Uint8Array(raw, 24, n * n);
  const owner = new Uint16Array(nv),
    dressed = new Set(),
    groups = [];
  for (let j = 0; j < ng; j++) {
    const o = origin + 16 * j;
    const x = view.getFloat32(o, true),
      z = view.getFloat32(o + 4, true),
      start = u(o + 8),
      parent = u(o + 12);
    if (!Number.isFinite(x + z) || start >= nv || (parent !== 65535 && parent >= r.structures))
      throw Error('Bad detail pivot');
    if (parent !== 65535) dressed.add(parent);
    groups.push({x, z, start, parent});
    owner.fill(j, start, j + 1 < ng ? u(o + 24) : nv);
  }
  const colors = palette.map((a, i) =>
    tintPaint(
      a,
      i < 3 ? r.photo?.wall : i >= 16 && i < 26 ? r.photo?.leaf : i >= 26 && i < 33 ? r.photo?.stone : null,
      0.23,
    ),
  );
  function append(arrays, group0, baseFaces, coarseFaces) {
    const {coords, rgb, kind, group} = arrays;
    for (let j = 0; j < 3 * nf; j++) {
      const index = u(t + j * 4),
        code = view.getUint8(c + Math.floor(j / 3));
      const k = owner[index],
        g = groups[k];
      if (!g || code >= colors.length) throw Error('Invalid detail index ' + r.id);
      const fine = j < 3 * nfine;
      const i = fine ? (baseFaces + nf - nfine) * 3 + j : coarseFaces * 3 + j - 3 * nfine;
      const off = v + index * 6;
      coords[3 * i] = g.x + view.getInt16(off, true) / 32;
      coords[3 * i + 1] = view.getInt16(off + 2, true) / 32;
      coords[3 * i + 2] = g.z + view.getInt16(off + 4, true) / 32;
      group[i] = group0 + k;
      kind[i] = fine ? 3 : 4;
      rgb.set(colors[code], 3 * i);
    }
  }
  return {cover, groups, dressed, append, nf, coarse: nf - nfine};
}
