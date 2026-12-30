import * as THREE from 'three/webgpu';
import {
  asin,
  atan,
  color,
  faceDirection,
  mix,
  mx_noise_float,
  normalView,
  positionLocal,
  positionView,
  texture,
  uniform,
  vec2,
  vec3,
} from 'three/tsl';
import {balancedTiles, createTile, lonLat, sampleRaster, stitchIndices, tileKey, tilePoint} from './terrain.js';
import {createGlobeScenery} from './globe-scenery.js';
import {carvedTerrain, palette} from './relief-material.js';
import {createOrbit} from './orbit.js';

const GRID = 49;
const MAX_LEVEL = 4;
const CACHE_LIMIT = 160;

export const MINIATURE_SCALE = 44;
const displayRadius = (meters, scale) => 1 + (Math.max(0, meters) * scale) / 6371000;

// Compute the normal offset from material detail without modifying the DEM.
export function detailNormal(height) {
  const dx = positionView.dFdx().normalize();
  const dy = positionView.dFdy().normalize();
  const r1 = dy.cross(normalView);
  const r2 = normalView.cross(dx);
  const determinant = dx.dot(r1).mul(faceDirection);
  const gradient = r1.mul(height.dFdx()).add(r2.mul(height.dFdy())).mul(determinant.sign());
  return normalView.mul(determinant.abs()).sub(gradient).normalize();
}

function terrainNormals(positions, geometry, elevationAt, exaggeration) {
  const normals = geometry.attributes.normal.array;
  const point = new THREE.Vector3();
  const tangent = new THREE.Vector3();
  const bitangent = new THREE.Vector3();
  const sample = new THREE.Vector3();
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();
  const d = new THREE.Vector3();
  const step = Math.PI / 1080;

  function surface(target, delta, sign) {
    sample
      .copy(point)
      .addScaledVector(delta, sign * step)
      .normalize();
    const lon = (Math.atan2(sample.z, sample.x) * 180) / Math.PI;
    const lat = (Math.asin(THREE.MathUtils.clamp(sample.y, -1, 1)) * 180) / Math.PI;
    const meters = Math.max(0, elevationAt(lon, lat));
    return target.copy(sample).multiplyScalar(displayRadius(meters, exaggeration));
  }
  for (let i = 0; i < positions.length; i += 3) {
    point.fromArray(positions, i).normalize();
    tangent.set(-point.z, 0, point.x);
    if (tangent.lengthSq() < 1e-12) tangent.set(0, 0, 1);
    tangent.normalize();
    bitangent.crossVectors(point, tangent);
    surface(a, tangent, 1).sub(surface(b, tangent, -1));
    surface(c, bitangent, 1).sub(surface(d, bitangent, -1));
    a.cross(c).normalize().toArray(normals, i);
  }
}

export function createWorld({
  height,
  info,
  albedo,
  surface,
  raster,
  countries,
  trees,
  cloudMesh,
  cliff,
  clouds,
  night,
}) {
  const group = new THREE.Group();
  // The source grid's positive longitude points toward +Z. Reflect the scene
  // so east appears to the right with geographic north upright.
  group.scale.z = -1;
  const elevationAt = (lon, lat) => sampleRaster(height, info.width, info.height, lon, lat);
  const scenery = createGlobeScenery({trees, cloudMesh, elevationAt, displayRadius});
  const terrain = new THREE.Group();
  group.add(terrain, scenery.group);
  const regionIds = new THREE.DataTexture(raster, countries.width, countries.height, THREE.RedFormat);
  regionIds.wrapS = THREE.RepeatWrapping;
  regionIds.needsUpdate = true;
  const selection = uniform(-1);
  const orbit = createOrbit({
    field: height,
    w: info.width,
    h: info.height,
    clouds,
    night,
    albedo,
    surface,
    regionIds,
    selection,
  });
  group.add(orbit.group);
  const direction = positionLocal.normalize();
  const uv = vec2(
    atan(direction.z, direction.x)
      .div(2 * Math.PI)
      .add(0.5),
    asin(direction.y.clamp(-1, 1)).div(-Math.PI).add(0.5),
  );
  // Longitude UVs wrap at the date line. Keep the mip filter's derivatives
  // continuous so that one wrapped pixel does not select a coarse world mip.
  const wrapDerivative = (delta) => vec2(delta.x.sub(delta.x.round()), delta.y);
  const landColor = texture(albedo, uv).grad(wrapDerivative(uv.dFdx()), wrapDerivative(uv.dFdy()));
  const channels = texture(surface, uv);
  const waterFactor = channels.r.smoothstep(0.23, 0.76);
  const seconds = uniform(0);
  const waterPoint = direction.mul(vec3(170, 250, 196));
  const wave = mx_noise_float(waterPoint.add(vec3(seconds.mul(0.35), 0, seconds.mul(-0.18))));
  const smallWave = mx_noise_float(waterPoint.mul(2.83).add(vec3(0, seconds.mul(0.21), 0)));
  const shelf = channels.g.smoothstep(0.015, 0.26).oneMinus();
  const foamMask = channels.g.smoothstep(0.018, 0.1).oneMinus();
  const foam = foamMask.mul(wave.add(smallWave.mul(0.36)).smoothstep(0.27, 0.68)).mul(0.46);
  const marine = mix(color(palette.deepWater), color(palette.shallowWater), shelf);
  const sea = mix(landColor.rgb, marine, 0.54).mul(wave.mul(0.059).add(0.99));
  const rock = channels.b.smoothstep(0.032, 0.2).mul(landColor.g.smoothstep(0.54, 0.87).oneMinus());
  const green = landColor.g
    .sub(landColor.r)
    .smoothstep(-0.035, 0.025)
    .mul(landColor.g.smoothstep(0.42, 0.76).oneMinus());
  const land = carvedTerrain({
    point: direction.mul(18),
    normal: direction,
    pigment: landColor.rgb,
    rock,
    green,
    cliff,
  });
  const surf = mix(sea, color(palette.foam), foam);
  const region = texture(regionIds, uv).r.mul(255).round();
  const highlighted = region.equal(selection).and(selection.greaterThan(0)).select(0.29, 0);
  const material = new THREE.MeshStandardNodeMaterial();
  material.colorNode = mix(mix(land.color, surf, waterFactor), color('#dcb177'), highlighted);
  material.roughnessNode = mix(0.88, wave.mul(0.082).add(0.32), waterFactor);
  material.normalNode = detailNormal(mix(land.detail, wave.mul(0.024).add(smallWave.mul(0.011)), waterFactor));
  const active = new Set();
  const cache = new Map();
  const uniformLevels = new Map();
  let previousSplits = new Set();
  const lastView = new THREE.Matrix4(),
    lastProjection = new THREE.Matrix4();
  let lastPixels, surfaceStats;
  let exaggeration = MINIATURE_SCALE;
  let style = 'mini';
  scenery.place(exaggeration);

  function geometryFor(tile, mask) {
    const heights = new Float32Array(GRID * GRID);
    for (let j = 0; j < GRID; j++) {
      for (let i = 0; i < GRID; i++) {
        const [lon, lat] = lonLat(tilePoint(tile, i / (GRID - 1), j / (GRID - 1)));
        const sample = elevationAt(lon, lat);
        heights[j * GRID + i] = style === 'depth' ? sample : Math.max(0, sample);
      }
    }
    const {positions, indices} = createTile({...tile, size: GRID, heights, exaggeration});
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    if (style === 'mini') {
      geometry.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(positions.length), 3));
      terrainNormals(positions, geometry, elevationAt, exaggeration);
    }
    geometry.setIndex(new THREE.BufferAttribute(stitchIndices(indices, GRID, mask), 1));
    geometry.computeBoundingSphere();
    return geometry;
  }

  function clear() {
    terrain.clear();
    for (const mesh of cache.values()) mesh.geometry.dispose();
    cache.clear();
    active.clear();
    previousSplits.clear();
    surfaceStats = null;
  }

  function draw(camera, pixelsPerRadius, state) {
    const {selected, heightScale, showClouds, showVegetation, weatherTime: elapsed} = state;
    const miniature = state.style === 'mini';
    selection.value = selected;
    seconds.value = elapsed;
    scenery.group.visible = miniature;
    if (miniature) scenery.update(showClouds, showVegetation, elapsed);
    orbit.update(state);
    if (heightScale !== exaggeration || state.style !== style) {
      exaggeration = heightScale;
      style = state.style;
      clear();
      if (miniature) scenery.place(exaggeration);
    }
    const layers = {
      forestClusters: miniature && showVegetation ? scenery.trees : 0,
      cloudGroups: showClouds ? (miniature ? scenery.clouds : Number(style === 'orbit')) : 0,
    };
    if (
      surfaceStats &&
      lastPixels === pixelsPerRadius &&
      lastView.equals(camera.matrixWorld) &&
      lastProjection.equals(camera.projectionMatrix)
    )
      return {...surfaceStats, ...layers};
    lastView.copy(camera.matrixWorld);
    lastProjection.copy(camera.projectionMatrix);
    lastPixels = pixelsPerRadius;
    const viewer = camera.position.clone().normalize();
    const frustum = new THREE.Frustum().setFromProjectionMatrix(
      new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse),
      camera.coordinateSystem,
    );
    function inView(tile) {
      const center = new THREE.Vector3(...tilePoint(tile, 0.5, 0.5));
      center.z *= -1;
      // Each face is a normalized square. This conservative bound covers its radial relief.
      const bound = Math.SQRT2 / 2 ** tile.level + 0.084;
      return center.dot(viewer) >= -bound && frustum.intersectsSphere(new THREE.Sphere(center, bound));
    }
    // At globe distances every face fits the cache (6, 24 or 96 tiles).
    // Reuse uniform topology across orientations and cull at draw time. At
    // closer distances subdivide only visible tiles and stitch the seams.
    const size = (pixelsPerRadius * 2) / (GRID - 1);
    let level = 0;
    while (level < MAX_LEVEL && size / 2 ** level > (level < (surfaceStats?.maxLevel ?? 0) ? 6.6 : 8.5))
      level++;
    const uniformGrid = level <= 2;
    if (uniformGrid && !uniformLevels.has(level)) {
      uniformLevels.set(
        level,
        balancedTiles((tile) => tile.level < level, level),
      );
    }
    const chosen = uniformGrid
      ? uniformLevels.get(level)
      : balancedTiles((tile) => {
          const span = (pixelsPerRadius * 2) / (2 ** tile.level * (GRID - 1));
          const threshold = previousSplits.has(tileKey(tile)) ? 6.6 : 8.5;
          return span > threshold && inView(tile);
        }, MAX_LEVEL);
    previousSplits = chosen.split;
    const next = new Set();
    let triangles = 0;
    let maxLevel = 0;
    for (const tile of chosen.leaves) {
      if (!inView(tile)) continue;
      const mask = uniformGrid
        ? 0
        : chosen
            .neighbors(tile)
            .reduce((bits, neighbor, edge) => bits | (neighbor.level < tile.level ? 1 << edge : 0), 0);
      const key = `${tileKey(tile)}/${mask}`;
      let mesh = cache.get(key);
      if (!mesh) {
        mesh = new THREE.Mesh(geometryFor(tile, mask), miniature ? material : orbit.material);
        mesh.receiveShadow = miniature;
      } else cache.delete(key);
      cache.set(key, mesh);
      if (!active.has(mesh)) terrain.add(mesh);
      next.add(mesh);
      maxLevel = Math.max(maxLevel, tile.level);
      triangles += mesh.geometry.index.count / 3;
    }
    for (const mesh of active) if (!next.has(mesh)) terrain.remove(mesh);
    active.clear();
    for (const mesh of next) active.add(mesh);
    for (const [key, mesh] of cache) {
      if (cache.size <= CACHE_LIMIT) break;
      if (next.has(mesh)) continue;
      mesh.geometry.dispose();
      cache.delete(key);
    }
    surfaceStats = {visibleTiles: next.size, triangles, maxLevel, cachedTiles: cache.size};
    return {...surfaceStats, ...layers};
  }

  return {
    group,
    terrain,
    draw,
    elevationAt,
    dispose() {
      clear();
      scenery.dispose();
      orbit.dispose();
      material.dispose();
      regionIds.dispose();
      albedo.dispose();
      surface.dispose();
    },
  };
}
