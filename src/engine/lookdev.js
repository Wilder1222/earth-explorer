import * as THREE from 'three/webgpu';
import {texture, vec3} from 'three/tsl';

// Side views carry the branches, the domed overhead view keeps the crown legible from the globe.
export function canopyGeometry(kind, span) {
  const row = kind === 'fir' ? 0 : 1;
  const points = [], normals = [], uvs = [], indices = [];
  const half = span / 2;
  function vertex(x, y, z, nx, ny, nz, col, u, v) {
    points.push(x, y, z);
    const length = Math.hypot(nx, ny, nz);
    normals.push(nx / length, ny / length, nz / length);
    uvs.push((col + .003 + u * .994) / 3, (row + .003 + v * .994) / 2);
  }
  for (let col = 0; col < 2; col++) {
    const dx = col === 0 ? half : 0, dz = col === 1 ? half : 0;
    const i = points.length / 3;
    vertex(-dx, .5 - half, -dz, -dx, .52, -dz, col, 0, 1);
    vertex(dx, .5 - half, dz, dx, .52, dz, col, 1, 1);
    vertex(dx, .5 + half, dz, dx, .82, dz, col, 1, 0);
    vertex(-dx, .5 + half, -dz, -dx, .82, -dz, col, 0, 0);
    indices.push(i, i + 1, i + 2, i, i + 2, i + 3);
  }
  const start = points.length / 3;
  for (let j = 0; j < 3; j++) {
    for (let i = 0; i < 3; i++) {
      const x = (i - 1) * half, z = (j - 1) * half;
      vertex(x, i === 1 && j === 1 ? .86 : .53, z, x, .86, z, 2, i / 2, j / 2);
      const n = start + j * 3 + i;
      if (i < 2 && j < 2) indices.push(n, n + 3, n + 1, n + 1, n + 3, n + 4);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(points, 3));
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices);
  return geometry;
}

export function canopyMaterial(atlas) {
  return new THREE.MeshStandardMaterial({map: atlas, alphaTest: .24, side: THREE.DoubleSide,
    roughness: .94, emissive: '#344434', emissiveIntensity: .20});
}

export function scannedStone(bytes) {
  const header = new DataView(bytes);
  const count = header.getUint32(4, true);
  if (header.getUint32(0) !== 0x45534d31 || !count || count % 3 || bytes.byteLength !== 8 + count * 32) {
    throw Error('湖岸岩石网格尺寸错误');
  }
  const buffer = new THREE.InterleavedBuffer(new Float32Array(bytes, 8), 8);
  const result = new THREE.BufferGeometry();
  result.setAttribute('position', new THREE.InterleavedBufferAttribute(buffer, 3, 0));
  result.setAttribute('normal', new THREE.InterleavedBufferAttribute(buffer, 3, 3));
  result.setAttribute('uv', new THREE.InterleavedBufferAttribute(buffer, 2, 6));
  result.computeBoundingSphere();
  return result;
}

export function mineralGrain(map, at, normal) {
  const weight = normal.abs().pow(3);
  const blend = weight.div(weight.x.add(weight.y).add(weight.z).max(.0001));
  const rgb = texture(map, at.yz).rgb.mul(blend.x)
    .add(texture(map, at.zx).rgb.mul(blend.y)).add(texture(map, at.xy).rgb.mul(blend.z));
  return rgb.dot(vec3(.2126, .7152, .0722));
}
