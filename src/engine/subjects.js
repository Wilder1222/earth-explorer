// Ground samples and local geometry must be loaded atomically so that a roof
// cannot precede its ground. All positions are east, south, up in metres.
export function readSubject(raw, record, palette) {
  const view = new DataView(raw);
  const meta = record.subject;
  const nv = view.getUint32(4, true),
    nf = view.getUint32(8, true),
    n = view.getUint32(12, true);
  const start = 16 + 2 * n,
    faces = start + nv * 6,
    codes = faces + nf * 12;
  if (
    view.getUint32(0) !== 0x57483131 ||
    nf !== meta.faces ||
    !nv ||
    !nf ||
    codes + 2 * nf !== raw.byteLength ||
    (n !== 0 && n !== record.n ** 2) ||
    !(meta.precision > 0) ||
    !meta.origin.every(Number.isFinite)
  )
    throw Error('Invalid subject ' + record.id);
  const grid = n ? new Int16Array(raw, 16, n) : null;
  const xyz = new Int16Array(raw, start, nv * 3),
    colors = new Uint8Array(raw, codes);
  const [x, z] = meta.origin;
  function append({coords, rgb, group, kind}, g, base) {
    for (let j = 0; j < nf; j++) {
      const code = colors[j],
        type = colors[nf + j];
      if (!palette[code] || type < 6 || type > 8) throw Error('Invalid subject pigment');
      for (let k = 0; k < 3; k++) {
        const v = view.getUint32(faces + 12 * j + 4 * k, true);
        if (v >= nv) throw Error('Invalid subject vertex');
        const i = (base + j) * 3 + k;
        group[i] = g;
        kind[i] = type;
        coords[3 * i] = x + xyz[3 * v] / meta.precision;
        coords[3 * i + 1] = xyz[3 * v + 2] / meta.precision;
        coords[3 * i + 2] = z + xyz[3 * v + 1] / meta.precision;
        rgb.set(palette[code], 3 * i);
      }
    }
  }
  return {x, z, grid, nf, append};
}
