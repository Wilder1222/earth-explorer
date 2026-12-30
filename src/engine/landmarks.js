import * as THREE from 'three/webgpu';
import {landmarkSites,landmarkGeometry} from './models.js';
export {landmarkSites,landmarkGeometry};
import {attribute, normalLocal, positionLocal} from 'three/tsl';
import {mineralGrain} from './lookdev.js';
import {detailNormal} from './world.js';

function solid(bytes, scale, site) {
  const material = new THREE.MeshStandardMaterial({
    vertexColors: true,
    roughness: 0.75,
    side: THREE.DoubleSide,
  });
  const obj = new THREE.Mesh(landmarkGeometry(bytes), material);
  obj.scale.setScalar(scale);
  obj.userData.landmark = site;
  return obj;
}

export function globeLandmarks(tower, arena, elevationAt) {
  const group = new THREE.Group();
  const sites = landmarkSites.filter((site) => site.view === 'world');
  const meshes = [solid(tower, 0.039, sites[0]), solid(arena, 0.014, sites[1])];
  const normals = sites.map(({lon, lat}) => {
    const l = THREE.MathUtils.degToRad(lon);
    const p = THREE.MathUtils.degToRad(lat);
    return new THREE.Vector3(Math.cos(p) * Math.cos(l), Math.sin(p), Math.cos(p) * Math.sin(l));
  });
  group.add(...meshes);
  // A small stepped exhibit plinth separates the enlarged model from the DEM.
  // It has no influence on the ground intersection or the sampled elevation.
  const plinth = new THREE.Group();
  for (const [r1, r2, h, y, tint] of [
    [1, 1.065, 0.013, -0.0078, 0x554538],
    [1.02, 1.02, 0.00065, -0.0016, 0xd0a673],
    [0.984, 1, 0.0014, -0.0007, 0x988571],
  ]) {
    const step = new THREE.Mesh(
      new THREE.CylinderGeometry(r1, r2, h, 96),
      new THREE.MeshStandardMaterial({color: tint, roughness: 0.8}),
    );
    step.position.y = y;
    step.receiveShadow = true;
    plinth.add(step);
  }
  group.add(plinth);
  plinth.visible = false;
  meshes.forEach((mesh, i) => mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), normals[i]));
  function place(heightScale) {
    meshes.forEach((mesh, i) => {
      const {lon, lat} = sites[i];
      // The scaled footprint spans multiple DEM cells. Keep the miniature above
      // the surrounding relief while retaining the exact geographic anchor.
      const elevations = [
        [0, 0],
        [-0.27, 0],
        [0.27, 0],
        [0, -0.22],
        [0, 0.22],
      ].map(([dx, dy]) => elevationAt(lon + dx, lat + dy));
      const relief = (Math.max(0, ...elevations) * heightScale) / 6371000;
      mesh.userData.radius = 1 + relief + 0.00035;
      // Sample the enlarged footprint as well, or an adjacent peak may poke
      // through the arena floor even though the anchor itself is near sea level.
      let highest = 0;
      for (let x = -30; x <= 30; x++)
        for (let y = -30; y <= 30; y++) {
          if (x * x + y * y > 900) continue;
          const delta = 1 / 12;
          highest = Math.max(
            highest,
            elevationAt(lon + (x * delta) / Math.cos((lat * Math.PI) / 180), lat + y * delta),
          );
        }
      mesh.userData.plinthRadius = 1 + Math.max(0.005, (highest * heightScale) / 6371000 + 0.00055);
      mesh.position.copy(normals[i]).multiplyScalar(mesh.userData.radius);
    });
  }
  place(44);
  // Enlarge only the inspected exhibit. Keep the base and geographic anchor fixed.
  function focus(site) {
    plinth.visible = !!site;
    meshes.forEach((mesh, i) => {
      const active = site === sites[i];
      mesh.scale.setScalar(i === 0 ? (active ? 0.094 : 0.039) : active ? 0.062 : 0.014);
      mesh.castShadow = mesh.receiveShadow = active;
      mesh.position.copy(normals[i]).multiplyScalar(active ? mesh.userData.plinthRadius : mesh.userData.radius);
      if (active) {
        plinth.quaternion.copy(mesh.quaternion);
        plinth.position.copy(mesh.position);
        plinth.scale.set(i === 0 ? 0.042 : 0.037, 1, i === 0 ? 0.042 : 0.03);
      }
    });
  }
  return {group, meshes, place, focus};
}

export function alpineLandmark(stationBytes, gondolaBytes, graniteBytes, positionAt, cliff) {
  const site = landmarkSites.find(({id}) => id === 'aiguille');
  const group = new THREE.Group();
  const scale = 0.155;
  const station = solid(stationBytes, scale, site);
  station.position.copy(positionAt(site.lon, site.lat));
  station.position.y -= 0.013;
  station.castShadow = station.receiveShadow = true;
  const rockMaterial = new THREE.MeshStandardNodeMaterial({roughness: 0.89});
  const grain = mineralGrain(cliff, positionLocal.mul(1.12), normalLocal);
  rockMaterial.colorNode = attribute('color', 'vec3').mul(grain.mul(1.9).add(0.57));
  rockMaterial.normalNode = detailNormal(grain.mul(0.72));
  const granite = new THREE.Mesh(landmarkGeometry(graniteBytes), rockMaterial);
  granite.position.copy(station.position);
  granite.scale.copy(station.scale);
  granite.castShadow = granite.receiveShadow = true;
  const cabin = solid(gondolaBytes, scale, site);
  cabin.receiveShadow = true;
  const upper = station.position.clone().add(new THREE.Vector3(0.229, 0.15, -0.106).multiplyScalar(scale));
  const lower = positionAt(6.8835, 45.9008).add(new THREE.Vector3(0, 0.028, 0));
  const curve = new THREE.QuadraticBezierCurve3(
    upper,
    upper
      .clone()
      .lerp(lower, 0.5)
      .add(new THREE.Vector3(0, -0.015, 0)),
    lower,
  );
  const steel = new THREE.MeshStandardMaterial({color: '#535f65', roughness: 0.68});
  for (const side of [-0.012 * scale, 0.012 * scale]) {
    const line = new THREE.Mesh(new THREE.TubeGeometry(curve, 32, 0.0019 * scale, 6, false), steel);
    line.position.x = side;
    group.add(line);
  }
  const terminal = new THREE.Group();
  terminal.position.copy(lower).add(new THREE.Vector3(0, -0.028, 0));
  for (const [size, y, finish] of [
    [[0.028, 0.015, 0.021], -0.004, '#736454'],
    [[0.026, 0.018, 0.019], 0.009, '#bcab8b'],
    [[0.028, 0.006, 0.021], 0.02, '#455057'],
    [[0.02, 0.006, 0.0196], 0.012, '#617b80'],
  ]) {
    const piece = new THREE.Mesh(
      new THREE.BoxGeometry(...size),
      new THREE.MeshStandardMaterial({color: finish, roughness: 0.83}),
    );
    piece.position.y = y;
    piece.castShadow = piece.receiveShadow = true;
    terminal.add(piece);
  }
  group.add(station, cabin, terminal, granite);
  function animate(elapsed) {
    curve.getPoint(0.31 + 0.26 * (1 - Math.cos(elapsed * 0.83)), cabin.position);
    return cabin.position.y;
  }
  animate(0);
  return {group, station, granite, meshes: [station, cabin], animate};
}
