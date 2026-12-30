import * as THREE from 'three/webgpu';
import {randomAt} from './vegetation.js';

function noise(x, y) {
  const i = Math.floor(x), j = Math.floor(y);
  const smooth = t => t * t * (3 - 2 * t);
  const u = smooth(x - i), v = smooth(y - j);
  const lerp = THREE.MathUtils.lerp;
  return lerp(lerp(randomAt(i, j), randomAt(i + 1, j), u),
    lerp(randomAt(i, j + 1), randomAt(i + 1, j + 1), u), v);
}

// A feathered density cross-section for the fringes of clouds and for distant valley haze.
export function mistMaterial(opacity) {
  const size = 128;
  const bytes = new Uint8Array(size * size * 4);
  for (let j = 0; j < size; j++) {
    for (let i = 0; i < size; i++) {
      const x = (i + .5) / size, y = (j + .5) / size;
      const broad = noise(x * 5.5, y * 4.5);
      const detail = noise(x * 17 + 2, y * 15) * .65 + noise(x * 47, y * 39) * .35;
      const radius = Math.hypot((x - .5) * 2.23, (y - .5) * 2.4);
      const falloff = THREE.MathUtils.smoothstep(1 - radius, .04, .6);
      const density = THREE.MathUtils.clamp(broad * .94 + detail * .63 - .37, 0, 1);
      bytes.set([236 + 17 * broad, 238 + 13 * broad, 240 + 10 * detail,
        255 * falloff * density], (i + j * size) * 4);
    }
  }
  const map = new THREE.DataTexture(bytes, size, size);
  map.magFilter = THREE.LinearFilter;
  map.minFilter = THREE.LinearMipmapLinearFilter;
  map.generateMipmaps = true;
  map.colorSpace = THREE.SRGBColorSpace;
  map.needsUpdate = true;
  return new THREE.SpriteMaterial({map, transparent: true, depthWrite: false, opacity});
}
