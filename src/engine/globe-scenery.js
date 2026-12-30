import * as THREE from 'three/webgpu';
import {normalView, positionLocal, mx_noise_float} from 'three/tsl';
import {randomAt, plantGeometry, makePlantMaterial} from './vegetation.js';
import {mistMaterial} from './mist.js';

const RADIANS = Math.PI / 180;
const UP = new THREE.Vector3(0, 1, 0);

function direction(lon, lat) {
  const phi = lat * RADIANS;
  const theta = lon * RADIANS;
  return new THREE.Vector3(Math.cos(phi) * Math.cos(theta), Math.sin(phi),
    Math.cos(phi) * Math.sin(theta));
}

function plantClusters(data, elevationAt, displayRadius) {
  const group = new THREE.Group();
  const material = makePlantMaterial();
  const sets = Array.from({length: 6}, () => []);
  for (let i = 0; i < data.length; i += 5) {
    const [lon, lat, size, kind, seed] = data.subarray(i, i + 5);
    sets[kind * 3 + Math.min(2, Math.floor(seed * 3))].push({lon, lat, size, seed});
  }
  const transform = new THREE.Object3D();
  sets.forEach((locations, i) => {
    const geometry = plantGeometry(i < 3 ? 'canopy' : 'conifer', i % 3, -1);
    const instances = new THREE.InstancedMesh(geometry, material, locations.length);
    instances.castShadow = instances.receiveShadow = true;
    instances.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    instances.userData.locations = locations.map(site => ({
      ...site, normal: direction(site.lon, site.lat), meters: elevationAt(site.lon, site.lat)
    }));
    group.add(instances);
  });
  function place(heightScale) {
    const coloration = new THREE.Color();
    for (const batch of group.children) {
      batch.userData.locations.forEach((site, index) => {
        const {normal, meters, size, seed} = site;
        transform.position.copy(normal).multiplyScalar(displayRadius(meters, heightScale) - size * .12);
        transform.quaternion.setFromUnitVectors(UP, normal);
        transform.rotateY(seed * Math.PI * 2);
        const isBoreal = Math.abs(site.lat) > 42;
        transform.scale.set(size * (isBoreal ? 1.21 : 1.08), size * (isBoreal ? .93 : 1.20), size);
        transform.updateMatrix();
        batch.setMatrixAt(index, transform.matrix);
        coloration.setScalar(.83 + seed * .30);
        batch.setColorAt(index, coloration);
      });
      batch.instanceMatrix.needsUpdate = true;
      batch.computeBoundingSphere();
    }
  }
  return {group, place, count: data.length / 5};
}

function cumulusGeometry(buffer) {
  if (buffer.byteLength < 8) throw Error('云团模型缺少文件头');
  const [count, triangles] = new Uint32Array(buffer, 0, 2);
  if (!count || !triangles || buffer.byteLength !== 8 + count * 16 + triangles * 12) {
    throw Error('云团模型数据尺寸不一致');
  }
  const packed = new Float32Array(buffer, 8, count * 4);
  const points = new Float32Array(count * 3);
  const colors = new Float32Array(count * 3);
  for (let index = 0; index < count; index++) {
    const offset = index * 4;
    points.set(packed.subarray(offset, offset + 3), index * 3);
    const shade = packed[offset + 3];
    colors.set([shade, shade * .95, shade * .89], index * 3);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(points, 3));
  geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  geometry.setIndex(new THREE.BufferAttribute(new Uint32Array(buffer, 8 + count * 16), 1));
  geometry.computeVertexNormals();
  return geometry;
}

// Static weather placement for the miniature. Geographic surface data is
// sampled independently of the cloud models.
const CLOUDS = [
  [-56, 33, .101], [-37, 8, .093], [-22, -27, .12], [-14, 54, .061],
  [17, 12, .066], [2, -5, .080], [40, -38, .093], [57, 37, .104],
  [96, -12, .125], [126, 20, .1], [149, 50, .11], [164, -27, .12],
  [-173, 13, .13], [-144, -33, .10], [-116, 32, .11], [-83, -41, .104]
];

function cloudField(buffers, elevationAt, displayRadius) {
  const material = new THREE.MeshStandardNodeMaterial({
    vertexColors: true, roughness: 1, emissive: '#a6adb3', emissiveIntensity: .16,
    transparent: true, depthWrite: false
  });
  const fluff = mx_noise_float(positionLocal.mul(19));
  material.opacityNode = normalView.z.abs().add(fluff.mul(.31)).smoothstep(.09,.81).mul(.78);
  const clouds = new THREE.Group();
  const feather = mistMaterial(.80);
  const edges = CLOUDS.map(() => {
    const edge = new THREE.Sprite(feather);
    clouds.add(edge);
    return edge;
  });
  const batches = buffers.map((buffer, variant) => {
    const sites = CLOUDS.map(([lon, lat, size], i) => ({lon, lat, size, edge: edges[i]}))
      .filter((_, i) => i % buffers.length === variant);
    const formation = new THREE.InstancedMesh(cumulusGeometry(buffer), material, sites.length);
    formation.castShadow = formation.receiveShadow = true;
    clouds.add(formation);
    return {formation, sites, variant};
  });
  const transform = new THREE.Object3D();
  function place(heightScale) {
    for (const {formation, sites, variant} of batches) {
      sites.forEach(({lon, lat, size, edge}, index) => {
        const normal = direction(lon, lat);
        const seed = index + variant * 61;
        const relief = displayRadius(elevationAt(lon, lat), heightScale);
        transform.position.copy(normal).multiplyScalar(relief + .020);
        transform.quaternion.setFromUnitVectors(UP, normal);
        transform.rotateY(.15 + randomAt(seed, 4) * Math.PI);
        transform.scale.set(size*.83, size * (.50 + randomAt(seed, 17) * .38),
          size * (.65 + randomAt(seed, 29) * .36));
        transform.updateMatrix();
        formation.setMatrixAt(index, transform.matrix);
        edge.position.copy(transform.position).addScaledVector(normal, size * .28);
        edge.scale.set(size * 2.4, size * 1.4, 1);
      });
      formation.instanceMatrix.needsUpdate = true;
      formation.computeBoundingSphere();
    }
  }
  return {clouds, place, feather};
}

export function createGlobeScenery({trees, cloudMesh, elevationAt, displayRadius}) {
  const forest = plantClusters(trees, elevationAt, displayRadius);
  const cover = cloudField(cloudMesh, elevationAt, displayRadius);
  const group = new THREE.Group();
  group.add(forest.group, cover.clouds);
  return {
    group, trees: forest.count, clouds: CLOUDS.length,
    place(scale) {
      forest.place(scale);
      cover.place(scale);
    },
    update(showClouds, showVegetation, seconds) {
      cover.clouds.visible = showClouds;
      cover.clouds.rotation.y = .028 * Math.sin(seconds * .26);
      cover.clouds.rotation.z = .009 * Math.sin(seconds * .37);
      forest.group.visible = showVegetation;
    },
    dispose() {
      cover.feather.map.dispose();
      const materials = new Set();
      group.traverse(item => {
        if (!item.isSprite) item.geometry?.dispose();
        if (item.material) materials.add(item.material);
      });
      for (const item of materials) item.dispose();
    }
  };
}
