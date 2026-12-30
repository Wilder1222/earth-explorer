import * as T from 'three';

// One seamless tile of layered brush marks. Red holds broad washes, green
// dry-brush strokes and blue the occasional glint. Anchored to geography.
export function pigment() {
  let seed = 6813;
  const rand = () => ((seed = (Math.imul(1664525, seed) + 1013904223) | 0) >>> 0) / 4294967296;
  const N = 512,
    bytes = new Uint8Array(N * N * 4);
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = N;
  const ctx = canvas.getContext('2d', {willReadFrequently: true});
  for (let layer = 0; layer < 3; layer++) {
    ctx.fillStyle = layer === 2 ? 'black' : '#818181';
    ctx.fillRect(0, 0, N, N);
    const count = [590, 3100, 91][layer];
    for (let i = 0; i < count; i++) {
      const x = rand() * N,
        y = rand() * N,
        angle = (rand() - 0.5) * [2.2, 0.72, 0.26][layer] + [0.25, -0.53, 0][layer];
      const a = (0.2 + 0.8 * rand()) * [80, 39, 23][layer],
        b = a * (0.3 + rand()) * [0.48, 0.123, 0.153][layer];
      const v = (layer === 2 ? 175 + rand() * 80 : rand() * 255) | 0;
      ctx.fillStyle = 'rgba(' + [v, v, v, layer === 2 ? 0.94 : 0.18 + 0.43 * rand()].join(',') + ')';
      const corners = [
        [-1, 0],
        [-0.76, -0.81],
        [-0.14, -0.85],
        [0.81, -0.95],
        [0.72, -0.38],
        [1, -0.12],
        [0.77, 0.35],
        [0.91, 0.64],
        [0.12, 0.52],
        [-0.35, 1],
        [-0.9, 0.4],
      ];
      const pts = corners.map(([u, w]) => [(u + rand() * 0.13) * a, (w + rand() * 0.28) * b]);
      for (const dx of [0, x < N / 2 ? N : -N])
        for (const dy of [0, y < N / 2 ? N : -N]) {
          if (
            (dx && Math.abs(x + dx - N * 0.5) > N * 0.5 + a * 1.7) ||
            (dy && Math.abs(y + dy - N * 0.5) > N * 0.5 + a * 1.7)
          )
            continue;
          ctx.save();
          ctx.translate(x + dx, y + dy);
          ctx.rotate(angle);
          ctx.beginPath();
          for (const [u, w] of pts) ctx.lineTo(u, w);
          ctx.fill();
          ctx.restore();
        }
    }
    const pixels = ctx.getImageData(0, 0, N, N).data;
    for (let i = 0; i < N * N; i++) {
      bytes[4 * i + layer] = pixels[i * 4];
      bytes[i * 4 + 3] = rand() * 255;
    }
  }
  const tex = new T.DataTexture(bytes, N, N);
  tex.wrapS = tex.wrapT = T.RepeatWrapping;
  tex.minFilter = T.LinearMipmapLinearFilter;
  tex.magFilter = T.LinearFilter;
  tex.generateMipmaps = true;
  tex.needsUpdate = true;
  return tex;
}

