import * as THREE from 'three/webgpu';
import {color, mix, mx_noise_float, normalLocal, normalMap, normalView, positionLocal, texture, uniform, uv, vec2, vec3} from 'three/tsl';
import {detailNormal} from './world.js';
import {makePlantMaterial, plantGeometry, randomAt} from './vegetation.js';
import {mistMaterial} from './mist.js';
import {canopyGeometry, canopyMaterial, mineralGrain, scannedStone} from './lookdev.js';
import {carvedTerrain, palette} from './relief-material.js';

const SEGMENTS_X = 560;
const SEGMENTS_Z = 430;
const WIDTH = 3.75;
const BASE_METERS = 400;
export const ALPINE_SCALE = 3;
const EARTH_RADIUS = 6371000;
const clamp = THREE.MathUtils.clamp;
const lerp = THREE.MathUtils.lerp;

function sample(field, width, height, u, v) {
  const x = clamp(u * width - .5, 0, width - 1);
  const y = clamp(v * height - .5, 0, height - 1);
  const i = Math.floor(x);
  const j = Math.floor(y);
  const a = field[j * width + i];
  const b = field[j * width + Math.min(i + 1, width - 1)];
  const c = field[Math.min(j + 1, height - 1) * width + i];
  const d = field[Math.min(j + 1, height - 1) * width + Math.min(i + 1, width - 1)];
  return lerp(lerp(a, b, x - i), lerp(c, d, x - i), y - j);
}

export function cutaway(top, cliff, xSegments = SEGMENTS_X, zSegments = SEGMENTS_Z) {
  const row = xSegments + 1;
  const corners = [
    Array.from({length: row}, (_, i) => i),
    Array.from({length: zSegments + 1}, (_, i) => (i + 1) * row - 1),
    Array.from({length: row}, (_, i) => zSegments * row + xSegments - i),
    Array.from({length: zSegments + 1}, (_, i) => (zSegments - i) * row)
  ];
  const vertical = [-.059, -.129, -.201, -.248];
  const insets = [1.001, .993, .981, .953];
  const positions = [];
  for (const edge of corners) {
    for (let i = 1; i < edge.length; i++) {
      const a = edge[i - 1];
      const b = edge[i];
      let left = [top.getX(a), top.getY(a), top.getZ(a)];
      let right = [top.getX(b), top.getY(b), top.getZ(b)];
      vertical.forEach((depth, layer) => {
        const rough = layer < 2 ? .015 : 0;
        const da = depth + (randomAt(a * .014, layer) - .5) * rough;
        const db = depth + (randomAt(b * .014, layer) - .5) * rough;
        const nextA = [top.getX(a) * insets[layer], da, top.getZ(a) * insets[layer]];
        const nextB = [top.getX(b) * insets[layer], db, top.getZ(b) * insets[layer]];
        positions.push(...left, ...right, ...nextB, ...left, ...nextB, ...nextA);
        left = nextA;
        right = nextB;
      });
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.computeVertexNormals();
  const material = new THREE.MeshStandardNodeMaterial({side: THREE.DoubleSide, roughness: .94});
  const coarse = mx_noise_float(positionLocal.mul(vec3(16, 38, 17)));
  const fine = mx_noise_float(positionLocal.mul(vec3(135, 210, 133)));
  const breaks = mx_noise_float(positionLocal.mul(vec3(19, 124, 18)));
  const seam = positionLocal.y.mul(176).add(coarse.mul(3.9)).sin().mul(.5).add(.5);
  const sediment = mix(color(palette.soilShade), color(palette.soilEdge), seam.mul(.31).add(coarse.mul(.46))
    .add(breaks.mul(.20)).add(.21).saturate());
  const base = positionLocal.y.smoothstep(-.253, -.146);
  const grain = mineralGrain(cliff, positionLocal.mul(3.2), normalLocal);
  material.colorNode = mix(color(palette.soilShade), sediment.mul(fine.mul(.1).add(.79).add(grain.mul(.72))), base);
  material.normalNode = detailNormal(coarse.mul(.025).add(grain.mul(.18)).add(fine.mul(.016)).mul(base));
  const mesh = new THREE.Mesh(geometry, material);
  mesh.receiveShadow = true;
  return mesh;
}

export function createAlps({field, visual, info, lakeTexture, reliefTexture, colorTexture, cover,
  atlas, spans, cliff, stoneMeshes, stoneTexture}) {
  const group = new THREE.Group();
  const [west, south, east, north] = info.bounds;
  const latitude = (north + south) / 2 * Math.PI / 180;
  const horizontal = EARTH_RADIUS * Math.cos(latitude) * Math.PI / 180 * (east - west);
  const vertical = EARTH_RADIUS * Math.PI / 180 * (north - south);
  const depth = WIDTH * vertical / horizontal;
  const getHeight = (data, u, v) => sample(data, info.width, info.height, u, v);
  const yScale = WIDTH * ALPINE_SCALE / horizontal;
  const toHeight = (u, v) => (getHeight(visual, u, v) - BASE_METERS) * yScale;
  function classification(u, v) {
    const x = clamp(Math.floor(u * info.width), 0, info.width - 1);
    const y = clamp(Math.floor(v * info.height), 0, info.height - 1);
    return cover[y * info.width + x];
  }
  function slope(u, v) {
    const du = 2 / info.width;
    const dv = 2 / info.height;
    const dx = (getHeight(visual, u + du, v) - getHeight(visual, u - du, v)) / (2 * du * horizontal);
    const dz = (getHeight(visual, u, v + dv) - getHeight(visual, u, v - dv)) / (2 * dv * vertical);
    return Math.hypot(dx, dz);
  }

  const geometry = new THREE.PlaneGeometry(WIDTH, depth, SEGMENTS_X, SEGMENTS_Z);
  geometry.rotateX(-Math.PI / 2);
  const top = geometry.attributes.position;
  const coordinates = geometry.attributes.uv;
  for (let i = 0; i < top.count; i++) {
    const u = coordinates.getX(i);
    const v = 1 - coordinates.getY(i);
    coordinates.setY(i, v);
    top.setY(i, toHeight(u, v));
  }
  geometry.computeVertexNormals();
  geometry.computeBoundingSphere();
  const material = new THREE.MeshStandardNodeMaterial();
  // Use the same georeferenced classification as the planted trees to tint the surface below them.
  const plantCover = Uint8Array.from(cover, kind => {
    if (kind === 10) return 255;
    if (kind === 20 || kind === 30 || kind === 100) return 170;
    return 0;
  });
  const plantMap = new THREE.DataTexture(plantCover, info.width, info.height, THREE.RedFormat);
  plantMap.minFilter = plantMap.magFilter = THREE.LinearFilter;
  plantMap.needsUpdate = true;
  const lake = texture(lakeTexture, uv()).r;
  const lakes = lake.smoothstep(.24, .74);
  const grain = mx_noise_float(positionLocal.mul(vec3(271, 481, 253)));
  const seconds = uniform(0);
  const waves = mx_noise_float(positionLocal.mul(vec3(151, 55, 360)).add(vec3(seconds.mul(.42), 0, seconds.mul(.71))));
  const pigment = texture(colorTexture, uv()).rgb;
  const snow = pigment.b.smoothstep(.30,.63);
  const green = texture(plantMap, uv()).r.mul(snow.oneMinus());
  const bare = normalLocal.y.abs().oneMinus().smoothstep(.12,.67)
    .mul(snow.oneMinus()).mul(green.mul(.88).oneMinus());
  const landLook = carvedTerrain({point: positionLocal.mul(11), normal: normalLocal, pigment, rock: bare, green, cliff});
  // Sample a ring around each water pixel for a continuous bank transition.
  const shore = (x,y) => texture(lakeTexture,uv().add(vec2(x/info.width,y/info.height))).r;
  const bank = d => shore(d,0).add(shore(-d,0)).add(shore(0,d)).add(shore(0,-d)).mul(.25);
  const shallows = bank(4).mul(.53).add(bank(15).mul(.47)).oneMinus().mul(2.45).saturate();
  const sea = mix(pigment, mix(color('#13455b'), color('#63cbb7'), shallows), .72)
    .mul(waves.mul(.11).add(1)).add(shallows.pow(3).mul(waves.smoothstep(.13,.55)).mul(.13));
  material.colorNode = mix(landLook.color, sea, lakes);
  material.roughnessNode = mix(grain.mul(.072).add(.86), waves.mul(.088).add(.28), lakes);
  const surveyed = normalMap(texture(reliefTexture, uv()), vec2(.62, .62));
  const sculpted = surveyed.add(detailNormal(landLook.detail).sub(normalView)).normalize();
  material.normalNode = mix(sculpted, detailNormal(waves.mul(.040)), lakes).normalize();
  const land = new THREE.Mesh(geometry, material);
  land.castShadow = land.receiveShadow = true;
  group.add(land, cutaway(top,cliff));

  // Use the exact surface triangle for the root pivot, including on steep slopes.
  function root(u, v) {
    const x = u * SEGMENTS_X;
    const z = v * SEGMENTS_Z;
    const i = Math.floor(x);
    const j = Math.floor(z);
    const fx = x - i;
    const fz = z - j;
    const row = SEGMENTS_X + 1;
    const a = top.getY(j * row + i);
    const b = top.getY(j * row + i + 1);
    const c = top.getY((j + 1) * row + i);
    const d = top.getY((j + 1) * row + i + 1);
    if (fx + fz <= 1) return a + (b - a) * fx + (c - a) * fz;
    return d + (b - d) * (1 - fz) + (c - d) * (1 - fx);
  }
  const forest = new THREE.Group();
  const trees = Array.from({length: 3}, () => []);
  const boulders = [];
  for (let z = 1; z < 141; z++) {
    for (let x = 1; x < 184; x++) {
      const u = (x + randomAt(x, z) - .5) / 184;
      const v = (z + randomAt(z, x + 4) - .5) / 141;
      const kind = classification(u, v);
      const seed = randomAt(x + 2, z);
      const grade = slope(u, v);
      const shore = kind !== 80 && seed > .60 && (classification(u+.004,v) === 80
        || classification(u-.004,v) === 80 || classification(u,v+.005) === 80 || classification(u,v-.005) === 80);
      if (shore || (kind === 60 && grade > .25 && grade < .78 && seed > .965)) {
        boulders.push({u, v, shore, seed: randomAt(z + 42, x)});
      }
      if (kind !== 10 || grade > .94 || seed > .82) continue;
      const altitude = getHeight(visual, u, v);
      const species = altitude > 1400 ? (seed < .26 ? 1 : 0) : (seed < .3 ? 0 : 2);
      trees[species].push({u, v, seed: randomAt(z, x - 227)});
    }
  }
  const transform = new THREE.Object3D();
  const treeMaterial = makePlantMaterial();
  const photo = canopyMaterial(atlas);
  trees.forEach((sites, index) => {
    const species = ['conifer', 'larch', 'broadleaf'][index];
    const kind = index === 0 ? 'fir' : 'broadleaf';
    const variants = {solid: [], distant: []};
    for (const site of sites) {
      const useShape = index === 1 || (site.u > .59 && site.v > .51) || site.seed < .22;
      variants[useShape ? 'solid' : 'distant'].push(site);
    }
    for (const [tier, positions] of Object.entries(variants)) {
      if (!positions.length) continue;
      const solid = tier === 'solid';
      const geometry = solid ? plantGeometry(species,index+5,-1) : canopyGeometry(kind,spans[kind]);
      const batch = new THREE.InstancedMesh(geometry, solid ? treeMaterial : photo, positions.length);
      batch.castShadow = batch.receiveShadow = true;
      const tint = new THREE.Color();
      positions.forEach(({u, v, seed}, i) => {
        const height = .009 + seed ** 1.4 * .022;
        transform.position.set((u - .5) * WIDTH, root(u, v) - .0018, (v - .5) * depth);
        transform.rotation.set(.055 - seed * .11, seed * Math.PI * 2, 0);
        const spread = species === 'broadleaf' ? .81 : (solid ? 1.07 : 1.12);
        transform.scale.set(height * spread, height, height * spread);
        transform.updateMatrix();
        batch.setMatrixAt(i, transform.matrix);
        batch.setColorAt(i, tint.setScalar(.82 + seed * .35));
      });
      forest.add(batch);
    }
  });
  group.add(forest);

  const haze = mistMaterial(.24);
  const mist = new THREE.Group();
  for (const [lon,lat,span] of [[6.82,45.91,.36],[6.865,45.94,.27],[6.13,45.84,.38]]) {
    const u = (lon - west) / (east - west), v = (north - lat) / (north - south);
    const bank = new THREE.Sprite(haze);
    bank.position.set((u-.5)*WIDTH,root(u,v)+.052,(v-.5)*depth);
    bank.scale.set(span,.052,1);
    bank.userData.center = bank.position.x;
    mist.add(bank);
  }
  group.add(mist);

  const stoneMaterial = new THREE.MeshStandardMaterial({map: stoneTexture, roughness: .87});
  stoneMeshes.forEach((bytes, variant) => {
    const sites = boulders.filter((_,i) => i % stoneMeshes.length === variant);
    const rocks = new THREE.InstancedMesh(scannedStone(bytes),stoneMaterial,sites.length);
    rocks.castShadow = rocks.receiveShadow = true;
    sites.forEach(({u,v,seed,shore},i) => {
      const size = (.006 + seed ** 2 * .014) * (shore ? .72 : 1);
      transform.position.set((u-.5)*WIDTH,root(u,v)-size*.17,(v-.5)*depth);
      transform.rotation.set(seed*.22,seed*9,(seed-.5)*.32);
      transform.scale.set(size*1.19,size*.86,size);
      transform.updateMatrix();
      rocks.setMatrixAt(i,transform.matrix);
    });
    group.add(rocks);
  });

  const shadowMaterial = new THREE.MeshBasicNodeMaterial({transparent: true, depthWrite: false});
  shadowMaterial.colorNode = color('#3f3c34');
  shadowMaterial.opacityNode = positionLocal.xy.div(vec2(2.95, 2.15))
    .length().smoothstep(.27, .99).oneMinus().mul(.31);
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(6.1, 4.8), shadowMaterial);
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.set(.15, -.263, .16);
  group.add(shadow);

  return {
    group, land, forest, trees: trees.reduce((total, group) => total + group.length, 0), rocks: boulders.length,
    weather(elapsed, visible) {
      seconds.value = elapsed;
      mist.visible = visible;
      mist.children.forEach((bank,i) => {
        bank.position.x = bank.userData.center + Math.sin(elapsed*.34+i*1.8)*.043;
      });
      return visible ? mist.children.length : 0;
    },
    positionAt(lon, lat) {
      const u = (lon - west) / (east - west);
      const v = (north - lat) / (north - south);
      return new THREE.Vector3((u - .5) * WIDTH, toHeight(u, v), (v - .5) * depth);
    },
    inspect(point) {
      const u = clamp(point.x / WIDTH + .5, 0, 1);
      const v = clamp(point.z / depth + .5, 0, 1);
      return {lon: west + u * (east - west), lat: north - v * (north - south), meters: getHeight(field, u, v)};
    },
    dispose() {
      haze.map.dispose();
      const materials = new Set();
      group.traverse(node => {
        if (!node.isSprite) node.geometry?.dispose();
        if (node.material) materials.add(node.material);
      });
      for (const item of materials) item.dispose();
      for (const map of [lakeTexture, reliefTexture, colorTexture, stoneTexture, plantMap]) map.dispose();
    }
  };
}
