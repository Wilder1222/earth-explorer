import * as THREE from 'three';

export function randomAt(x, y) {
  const value = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
  return value - Math.floor(value);
}

const presets = {
  conifer: ['#294134', '#44614a', '#748553', '#685241'],
  larch: ['#465139', '#6c7b46', '#a0a157', '#78624a'],
  broadleaf: ['#3f5032', '#63774a', '#a5a15f', '#6c5e49'],
  canopy: ['#3e5137', '#627a47', '#9eab66', '#6c6047']
};

// Foliage lobes follow branch tiers. Their pivots stay at the root when
// placed on valley slopes or oriented along the surface of the globe.
export function plantGeometry(species, variant = 0, detail = 0) {
  const [shade, middle, light, bark] = presets[species].map(value => new THREE.Color(value));
  const points = [];
  const normals = [];
  const colors = [];
  const low = new THREE.IcosahedronGeometry(1, 0);
  const round = new THREE.IcosahedronGeometry(1, detail > 0 ? 1 : 0);
  const stem = new THREE.CylinderGeometry(.017, .044, .74, 5, 1, false).toNonIndexed();
  const tint = new THREE.Color();
  const point = new THREE.Vector3();
  const normal = new THREE.Vector3();

  function append(source, x, y, z, sx, sy, sz, angle, seed, wood = false) {
    const positions = source.attributes.position;
    const sourceNormals = source.attributes.normal;
    const sin = Math.sin(angle);
    const cos = Math.cos(angle);
    for (let i = 0; i < positions.count; i++) {
      point.fromBufferAttribute(positions, i);
      normal.fromBufferAttribute(sourceNormals, i);
      const jitter = wood ? 1 : .91 + randomAt(point.x * 43 + seed, point.z * 17 + point.y * 59) * .21;
      const a = point.x * sx * jitter;
      const b = point.z * sz * jitter;
      points.push(x + a * cos - b * sin, y + point.y * sy * jitter, z + a * sin + b * cos);
      const nx = normal.x / sx;
      const nz = normal.z / sz;
      normal.set(nx * cos - nz * sin, normal.y / sy, nx * sin + nz * cos).normalize();
      normals.push(normal.x, normal.y, normal.z);
      if (wood) tint.copy(bark);
      else {
        tint.copy(shade).lerp(middle, Math.max(.25, point.y * .42 + .55));
        tint.lerp(light, Math.max(0, point.y) * (.21 + randomAt(seed, variant + 2) * .46));
        tint.multiplyScalar(.9 + randomAt(seed + point.y, point.z * 36) * .16);
      }
      colors.push(tint.r, tint.g, tint.b);
    }
  }

  // Each spruce tier is an irregular spray of drooping branches with a lit
  // upper shoulder and a dark underskirt. Wide lower sprays narrow toward the tip.
  function appendWhorl(height, radius, rise, tier, sides) {
    const phase = tier*1.57 + variant*.71;
    const ring = Array.from({length:sides}, (_,i) => {
      const angle = i*2*Math.PI/sides + phase;
      const spread = radius*(.76 + randomAt(i+variant*3, tier+27)*.38 + (i%2)*.11);
      return [Math.cos(angle), Math.sin(angle), spread, (randomAt(i, tier+variant*2)-.5)*.058];
    });
    for (let i=0; i<ring.length; i++) {
      const j = (i+1)%ring.length;
      const tip = (r,f,lift) => [r[0]*r[2]*f, height+r[3]+lift, r[1]*r[2]*f];
      const vertices = [tip(ring[i],1,0), tip(ring[j],1,0), tip(ring[i],.50,rise*.68),
        tip(ring[j],.50,rise*.68), [.012, height+rise,.006], [0,height+.014,0]];
      for (const [indices, upward] of [[[0,2,3],.68],[[0,3,1],.68],[[2,4,3],.93],[[0,1,5],-.60]]) {
        for (const k of indices) {
          const v = vertices[k];
          points.push(...v);
          normal.set(v[0]/radius, upward, v[2]/radius).normalize();
          normals.push(normal.x,normal.y,normal.z);
          tint.copy(shade).lerp(middle, upward > 0 ? .62 : .17)
            .lerp(light, upward > 0 ? .12 + .24*randomAt(i+variant,tier+7) : 0);
          colors.push(tint.r,tint.g,tint.b);
        }
      }
    }
  }

  if (species !== 'canopy') append(stem, 0, .34, 0, 1, 1, 1, 0, variant, true);
  if (species === 'conifer' || species === 'larch') {
    const width = species === 'conifer' ? .98 : 1.14;
    const tiers = detail < 0 ? 4 : 6;
    for (let tier = 0; tier < tiers; tier++) {
      const progress = tier / (tiers - 1);
      const height = .20 + progress * .76;
      const radius = width * (.32 - progress*.255);
      const rise = detail < 0 ? (tier===tiers-1 ? .118 : .297) : .21-progress*.106;
      appendWhorl(height,radius,rise,tier,detail < 0 ? 7 : 11);
    }
  } else {
    const cluster = species === 'canopy';
    const count = cluster ? 9 : 7;
    for (let i = 0; i < count; i++) {
      const angle = i * 2.39996 + variant;
      const size = .16 + randomAt(i, variant) * .2;
      const radius = Math.sqrt(i / count) * (cluster ? .63 : .25);
      const height = cluster ? .19 + .39 * (1 - i / count) : .58 + .25 * (1 - i / count);
      const surface = cluster && i > 2 ? low : round;
      append(surface, Math.cos(angle) * radius, height, Math.sin(angle) * radius, size,
        size * (cluster ? .82 : .95), size * .91, angle, i + variant * 13);
    }
  }
  low.dispose();
  round.dispose();
  stem.dispose();
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(points, 3));
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  return geometry;
}

export function makePlantMaterial() {
  return new THREE.MeshStandardMaterial({
    vertexColors: true, roughness: .92, emissive: '#364335', emissiveIntensity: .08
  });
}
