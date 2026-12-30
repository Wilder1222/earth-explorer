import * as THREE from 'three/webgpu';
import {rotate, uvFor} from '../core.js';
import {lonLat} from './terrain.js';
import {createWorld} from './world.js';
import {createAlps} from './alps.js';
import {readField} from './orbit.js';
import {createRegion, localWindow, terrainProfile} from './region.js';
import {alpineLandmark, globeLandmarks} from './landmarks.js';
import {palette} from './relief-material.js';
import views from './review-views.json' with {type: 'json'};

// Station export maps Blender XYZ to Three.js (-X, Z, Y).
const stationVector = ([x, y, z]) => new THREE.Vector3(-x, z, y);
const stationTarget = stationVector(views.station.targetBlenderLocal);
const ridgeLight = stationVector(views.station.keyDirectionBlender);

async function decodeTexture(provider, id, type, geographicColor) {
  const source = await provider.loadBinary(id);
  const image = await createImageBitmap(new Blob([source], {type}));
  const texture = new THREE.Texture(image);
  texture.colorSpace = geographicColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  texture.wrapS =
    id.startsWith('world') || id === 'night.jpg' ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
  texture.flipY = false;
  texture.generateMipmaps = geographicColor;
  texture.minFilter = geographicColor ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter;
  texture.needsUpdate = true;
  texture.addEventListener('dispose', () => image.close());
  return texture;
}

export async function createRenderer(canvas, provider, countries, raster, geography) {
  const forceWebGL = new URLSearchParams(location.search).get('renderer') === 'webgl';
  const measureCamera = new URLSearchParams(location.search).has('measureCamera');
  const renderer = new THREE.WebGPURenderer({canvas, alpha: true, antialias: true, forceWebGL});
  renderer.setPixelRatio(Math.min(globalThis.devicePixelRatio || 1, 1.75));
  try {
    await renderer.init();
  } catch (error) {
    renderer.dispose();
    throw error;
  }
  renderer.setClearColor(0x000000, 0);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.14;
  renderer.shadowMap.enabled = true;
  const backend = renderer.backend.isWebGPUBackend ? 'WebGPU' : 'WebGL2';

  const scene = new THREE.Scene();
  const overviewCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.05, 24);
  const ridgeCamera = new THREE.PerspectiveCamera(views.station.verticalFovDeg, 1, 0.006, 24);
  overviewCamera.coordinateSystem = ridgeCamera.coordinateSystem = renderer.coordinateSystem;
  let camera = overviewCamera;
  const ambient = new THREE.HemisphereLight(palette.skyFill, palette.bounce, 1.05);
  const sun = new THREE.DirectionalLight(palette.keyLight, 3.4);
  const fill = new THREE.DirectionalLight(palette.skyFill, 0.61);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.normalBias = 0.007;
  sun.shadow.bias = -0.0002;
  sun.shadow.intensity = 0.73;
  sun.shadow.autoUpdate = false;
  Object.assign(sun.shadow.camera, {left: -2.75, right: 2.75, top: 2.75, bottom: -2.75, near: 0.5, far: 16});
  sun.shadow.camera.updateProjectionMatrix();
  scene.add(ambient, sun, fill);

  const catalog = await provider.loadJSON('atlas.json');
  const [height, albedo, surface, trees, cloudMesh, atlas, cliff, look, tower, arena, clouds, night] =
    await Promise.all([
      readField(provider, catalog, 'orbit.i16.gz'),
      decodeTexture(provider, 'world-color.jpg', 'image/jpeg', true),
      decodeTexture(provider, 'world-surface.png', 'image/png', false),
      provider.loadBinary('world-forest.f32'),
      Promise.all([0, 1, 2].map((variant) => provider.loadBinary(`cumulus-${variant}.mesh`))),
      decodeTexture(provider, 'canopy-atlas.png', 'image/png', true),
      decodeTexture(provider, 'rock-grain.jpg', 'image/jpeg', true),
      provider.loadJSON('lookdev.json'),
      provider.loadBinary('eiffel-tower.mesh'),
      provider.loadBinary('colosseum.mesh'),
      readField(provider, catalog, 'clouds.r8.gz'),
      decodeTexture(provider, 'night.jpg', 'image/jpeg', false),
    ]);
  for (const name of ['orbit.i16.gz', 'clouds.r8.gz', 'night.jpg']) provider.release(name);
  cliff.wrapS = cliff.wrapT = THREE.RepeatWrapping;
  if (height.byteLength !== 4320 * 2160 * 2 || trees.byteLength !== geography.world.forestClusters * 20) {
    throw Error('全球高程尺寸错误');
  }
  const world = createWorld({
    height,
    info: {width: 4320, height: 2160},
    albedo,
    surface,
    raster,
    countries,
    clouds,
    night,
    trees: new Float32Array(trees),
    cloudMesh,
    cliff,
  });
  scene.add(world.group);
  const landmarks = globeLandmarks(tower, arena, world.elevationAt);
  world.group.add(landmarks.group);
  let landmarkHeightScale = 44;
  let alps;
  let region, profile, readings;
  let lift;
  let alpsLoad;
  let ridge, ridgeLoad, ridgeResources;
  let width = 0;
  let heightPixels = 0;
  let view = 'world';
  let vegetationWasVisible;
  let lastWorldShadow;
  const ray = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  const focus = new THREE.Vector3();
  function orient(target, x, y, z, yaw, pitch) {
    const [a, b, c] = rotate(x, y, z, yaw, pitch);
    target.set(a, b, -c);
  }

  function loadAlps() {
    alpsLoad ??= Promise.all([
      provider.loadBinary('alps-height.i16'),
      provider.loadBinary('alps-cover.u8'),
      decodeTexture(provider, 'alps-lakes.png', 'image/png', false),
      decodeTexture(provider, 'alps-normal.png', 'image/png', false),
      decodeTexture(provider, 'alps-color.jpg', 'image/jpeg', true),
      Promise.all([0, 1, 2].map((i) => provider.loadBinary(`shore-stone-${i}.mesh`))),
      decodeTexture(provider, 'shore-stone.jpg', 'image/jpeg', true),
      provider.loadBinary('aiguille-station.mesh'),
      provider.loadBinary('aiguille-gondola.mesh'),
      provider.loadBinary('aiguille-granite.mesh'),
    ])
      .then(
        ([
          buffer,
          cover,
          lakeTexture,
          reliefTexture,
          colorTexture,
          stoneMeshes,
          stoneTexture,
          station,
          gondola,
          granite,
        ]) => {
          const {width, height} = geography.alps;
          const pixels = width * height;
          const maps = [lakeTexture, reliefTexture, colorTexture];
          if (
            buffer.byteLength !== pixels * 4 ||
            cover.byteLength !== pixels ||
            maps.some(({image}) => image.width !== width || image.height !== height)
          ) {
            for (const map of maps) map.dispose();
            throw Error('阿尔卑斯样板资源尺寸错误');
          }
          const decoded = new Int16Array(buffer);
          const sample = createAlps({
            field: decoded.subarray(0, pixels),
            visual: decoded.subarray(pixels),
            info: geography.alps,
            lakeTexture,
            reliefTexture,
            colorTexture,
            cover: new Uint8Array(cover),
            atlas,
            spans: look.canopySpans,
            cliff,
            stoneMeshes,
            stoneTexture,
          });
          try {
            lift = alpineLandmark(station, gondola, granite, sample.positionAt, cliff);
          } catch (error) {
            sample.dispose();
            throw error;
          }
          alps = sample;
          alps.group.add(lift.group);
          scene.add(alps.group);
          return alps;
        },
      )
      .catch((error) => {
        alpsLoad = undefined;
        throw error;
      });
    return alpsLoad;
  }

  async function loadRegion(site) {
    let info = catalog.regions[site.id],
      field;
    if (info) {
      const name = site.id + '.i16.gz';
      field = await readField(provider, catalog, name);
    } else if (site.id === 'custom') {
      ({info, field} = localWindow(site, world.elevationAt));
    } else throw Error('没有找到区域高程');
    const model = createRegion({site, field, info, albedo, cliff});
    region?.dispose();
    region = model;
    scene.add(region.group);
    return {scale: region.scale, ...info};
  }

  function loadSplatPilot() {
    if (ridgeLoad) return ridgeLoad;
    const load = import('./splat-pilot.js')
      .then(async (module) => {
        if (ridgeLoad !== load) return null;
        ridgeResources = [module.sampleFile, module.sampleMetadata];
        const patch = await module.loadRidge(provider, alps.positionAt);
        if (ridgeLoad !== load) {
          patch.dispose();
          return null;
        }
        ridge = patch;
        alps.group.add(ridge.mesh);
        return ridge;
      })
      .catch((error) => {
        if (ridgeLoad === load) releaseSplatPilot();
        throw error;
      });
    ridgeLoad = load;
    return load;
  }

  function releaseSplatPilot() {
    ridgeLoad = undefined;
    ridge?.dispose();
    ridge = undefined;
    ridgeResources?.forEach((id) => provider.release(id));
    ridgeResources = undefined;
  }

  function draw(state) {
    const {
      yaw,
      pitch,
      zoom,
      worldSite,
      heightScale,
      sampleView,
      sampleYaw,
      samplePitch,
      sampleZoom,
      montBlancView,
      alpineSite,
      splatPilot,
      showClouds,
      showVegetation,
      weatherTime,
    } = state;
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    if (!w || !h) return null;
    if (w !== width || h !== heightPixels) {
      renderer.setSize(w, h, false);
      width = w;
      heightPixels = h;
    }

    const previousView = view;
    view = sampleView ? (state.regionId === 'alps' ? 'alps' : 'region') : 'world';
    if (view !== previousView) {
      profile?.dispose();
      profile = view === 'world' ? null : terrainProfile(view === 'alps' ? alps : region);
    }
    readings = profile?.update(state.traceRow, state.traceX);
    // The splat footprint projection assumes a perspective camera.
    // Use the same lens in both comparison modes.
    camera = view === 'alps' && alpineSite?.id === 'aiguille' ? ridgeCamera : overviewCamera;
    world.group.visible = view === 'world';
    if (alps) alps.group.visible = view === 'alps';
    if (region) region.group.visible = view === 'region';
    if (ridge) ridge.mesh.visible = view === 'alps' && alpineSite?.id === 'aiguille' && splatPilot;
    let stats;
    if (view === 'world') {
      focus.set(0, 0, 0);
      orient(camera.position, 0, 0, 4, yaw, pitch);
      orient(camera.up, 0, 1, 0, yaw, pitch);
      if (worldSite) {
        const {lon, lat} = worldSite;
        const origin = THREE.MathUtils.degToRad(90 - lon),
          tilt = THREE.MathUtils.degToRad(-lat);
        orient(focus, 0, 0, 1, origin, tilt);
        camera.up.copy(focus);
        orient(
          camera.position,
          4 * Math.sin(yaw) * Math.cos(pitch),
          -4 * Math.cos(yaw) * Math.cos(pitch),
          4 * Math.sin(pitch),
          origin,
          tilt,
        );
        focus.multiplyScalar(worldSite.id === 'paris' ? 1.054 : 1.017);
        camera.position.add(focus);
        orient(sun.position, -4, -3, 4.7, origin, tilt);
        orient(fill.position, 3.3, 2, 2.5, origin, tilt);
      } else {
        orient(sun.position, -4.1, 4.4, 3.5, yaw, pitch);
        orient(fill.position, 3.4, 1.2, 2.3, yaw, pitch);
      }
    } else {
      if (view === 'region') {
        const ratio = state.displayScale / region.scale;
        if (region.group.scale.y !== ratio) sun.shadow.needsUpdate = true;
        region.group.scale.y = ratio;
        focus.set(0, region.centerY * ratio, 0);
      } else if (montBlancView) {
        // Aim at the upper Chamonix valley so the summit, glacier and lower forest share the frame.
        if (alpineSite) focus.copy(alps.positionAt(alpineSite.lon, alpineSite.lat));
        else {
          focus.copy(alps.positionAt(views.massif.lon, views.massif.lat));
          focus.y = views.massif.targetY;
        }
      } else focus.set(0, 0.055, 0);
      let distance = 6;
      if (camera === ridgeCamera) {
        focus.copy(stationTarget).multiplyScalar(lift.station.scale.x).add(lift.station.position);
        distance =
          (views.station.distanceInModelUnits * lift.station.scale.x * views.station.zoom) / sampleZoom;
      }
      camera.position
        .set(
          Math.sin(sampleYaw) * Math.cos(samplePitch),
          Math.sin(samplePitch),
          Math.cos(sampleYaw) * Math.cos(samplePitch),
        )
        .multiplyScalar(distance);
      camera.position.add(focus);
      camera.up.set(0, 1, 0);
      sun.position.copy(ridgeLight);
      fill.position.set(3.1, 2.6, 3.4);
      if (view === 'region') {
        sun.position.set(-6.5, 4.1, -1.4);
        fill.position.set(3.4, 1.2, -2.8);
      }
    }
    camera.lookAt(focus);
    const phone = h > w && w <= 880;
    const radius = phone ? Math.min(0.428 * w, 0.305 * h) : Math.min(0.386 * h, 0.31 * w);
    const exhibit = phone ? w * 0.191 : Math.min(h * 0.221, w * 0.13);
    const pixels = measureCamera
      ? Math.min(w, h) *
        (view === 'world' ? views.globe.radiusFraction * zoom : views.massif.radiusFraction * sampleZoom)
      : view === 'world'
        ? radius * zoom
        : exhibit * sampleZoom * (state.traceRow != null && !phone ? 0.89 : 1);
    ambient.intensity = view === 'region' ? 0.87 : 1.05;
    sun.intensity = view === 'region' ? 3.72 : 3.4;
    if (camera === ridgeCamera) {
      camera.aspect = w / h;
      camera.fov = THREE.MathUtils.radToDeg(
        2 *
          Math.atan(
            Math.tan(THREE.MathUtils.degToRad(views.station.verticalFovDeg / 2)) / Math.min(1, camera.aspect),
          ),
      );
    } else {
      const shiftX = !phone && !measureCamera ? Math.min(w * (view === 'world' ? 0.09 : 0.104), 200) : 0;
      const shiftY = !measureCamera ? (phone ? -h * 0.095 : state.traceRow != null ? -h * 0.067 : 0) : 0;
      camera.left = (-w / 2 - shiftX) / pixels;
      camera.right = (w / 2 - shiftX) / pixels;
      camera.top = (h / 2 + shiftY) / pixels;
      camera.bottom = (-h / 2 + shiftY) / pixels;
    }
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    sun.castShadow = view !== 'world' || state.style === 'mini';
    if (view === 'world') {
      sun.shadow.intensity = 0.54;
      const shadowPose = [
        worldSite ? 0 : yaw,
        worldSite ? 0 : pitch,
        worldSite,
        heightScale,
        showClouds,
        showVegetation,
        state.style,
      ];
      if (
        previousView !== view ||
        !lastWorldShadow ||
        shadowPose.some((v, i) => v !== lastWorldShadow.pose[i]) ||
        (showClouds && Math.abs(weatherTime - lastWorldShadow.time) >= 0.35)
      ) {
        sun.shadow.needsUpdate = true;
        lastWorldShadow = {pose: shadowPose, time: weatherTime};
      }
      landmarks.group.visible = state.style === 'mini';
      stats = world.draw(camera, pixels, state);
      if (landmarkHeightScale !== heightScale) {
        landmarks.place(heightScale);
        landmarkHeightScale = heightScale;
      }
      landmarks.focus(worldSite);
      stats.landmarkMeshes = landmarks.meshes.length;
    } else if (view === 'region') {
      sun.shadow.intensity = 0.68;
      if (previousView !== view) sun.shadow.needsUpdate = true;
      stats = {triangles: region.surface.geometry.index.count / 3, regionalScale: state.displayScale};
    } else {
      sun.shadow.intensity = 0.74;
      if (previousView !== view || vegetationWasVisible !== showVegetation) sun.shadow.needsUpdate = true;
      alps.forest.visible = showVegetation;
      stats = {trees: alps.trees, rocks: alps.rocks, mistBanks: alps.weather(weatherTime, showClouds)};
      stats.landmarkMeshes = lift.meshes.length;
      stats.cabinY = lift.animate(weatherTime);
    }
    stats.splatCount = ridge?.mesh.visible ? ridge.count : 0;
    stats.splatBytes = ridge?.bytes ?? 0;
    vegetationWasVisible = showVegetation;
    renderer.render(scene, camera);
    if (measureCamera && camera === ridgeCamera) {
      const mesh = lift.station;
      const points = mesh.geometry.attributes.position;
      stats.stationPixels = {};
      for (const [name, location] of Object.entries(views.station.landmarkVerticesBlender)) {
        const target = stationVector(location);
        let index = 0,
          best = Infinity;
        const vertex = new THREE.Vector3();
        for (let i = 0; i < points.count; i++) {
          const d = vertex.fromBufferAttribute(points, i).distanceToSquared(target);
          if (d < best) {
            best = d;
            index = i;
          }
        }
        mesh.localToWorld(vertex.fromBufferAttribute(points, index)).project(camera);
        stats.stationPixels[name] = [((vertex.x + 1) * w) / 2, ((1 - vertex.y) * h) / 2];
      }
    }
    return {
      ...stats,
      view,
      drawCalls: renderer.info.render.drawCalls,
      glError: backend === 'WebGL2' ? renderer.backend.gl.getError() : 0,
    };
  }

  function pick(x, y) {
    const bounds = canvas.getBoundingClientRect();
    pointer.set((2 * (x - bounds.left)) / bounds.width - 1, 1 - (2 * (y - bounds.top)) / bounds.height);
    ray.setFromCamera(pointer, camera);
    if (view === 'region') {
      const hit = ray.intersectObject(region.surface)[0];
      return hit ? region.inspect(hit.point) : null;
    }
    if (view === 'alps') {
      const hit = ray.intersectObjects([alps.land, lift.granite], false)[0];
      const marker = ray.intersectObjects(lift.meshes)[0];
      if (marker && (!hit || marker.distance < hit.distance))
        return siteReadout(marker.object.userData.landmark);
      return hit ? alps.inspect(hit.point) : null;
    }
    const hit = ray.intersectObjects(world.terrain.children)[0];
    const marker = landmarks.group.visible && ray.intersectObjects(landmarks.meshes)[0];
    if (marker && (!hit || marker.distance < hit.distance)) return siteReadout(marker.object.userData.landmark);
    if (!hit) return null;
    const normal = world.group.worldToLocal(hit.point.clone()).normalize();
    const [u, v] = uvFor(normal.x, normal.y, normal.z);
    const i = Math.min(countries.width - 1, Math.floor(u * countries.width));
    const j = Math.min(countries.height - 1, Math.floor(v * countries.height));
    const [lon, lat] = lonLat(normal.toArray());
    return {
      country: countries.countries[raster[j * countries.width + i]],
      lon,
      lat,
      meters: world.elevationAt(lon, lat),
    };
  }

  function siteReadout(landmark) {
    const {lon, lat, view} = landmark;
    const meters =
      view === 'alps' ? alps.inspect(alps.positionAt(lon, lat)).meters : world.elevationAt(lon, lat);
    return {lon, lat, meters, landmark};
  }

  function project({lon, lat}, state) {
    if (view !== 'world') {
      if (camera === ridgeCamera) return null;
      const ground = view === 'alps' ? alps : region;
      const p = ground.group.localToWorld(ground.positionAt(lon, lat)).project(camera);
      return {x: ((p.x + 1) * width) / 2, y: ((1 - p.y) * heightPixels) / 2};
    }
    const u = (lon * Math.PI) / 180,
      v = (lat * Math.PI) / 180;
    const point = new THREE.Vector3(Math.cos(u) * Math.cos(v), Math.sin(v), -Math.sin(u) * Math.cos(v));
    const facing = point.dot(camera.getWorldDirection(new THREE.Vector3()).negate());
    if (facing < 0.13) return null;
    const z = world.elevationAt(lon, lat);
    point
      .multiplyScalar(1 + ((state.style === 'depth' ? z : Math.max(0, z)) * state.heightScale) / 6371000)
      .project(camera);
    return {x: ((point.x + 1) * width) / 2, y: ((1 - point.y) * heightPixels) / 2, facing};
  }

  return {
    name: `Three.js r${THREE.REVISION} / ${backend} · TSL`,
    backend,
    draw,
    pick,
    project,
    loadAlps,
    loadRegion,
    profile: () => readings,
    loadSplatPilot,
    releaseSplatPilot,
    siteReadout,
    elevationAt: world.elevationAt,
    dispose() {
      releaseSplatPilot();
      profile?.dispose();
      region?.dispose();
      alps?.dispose();
      world.dispose();
      landmarks.group.traverse((obj) => {
        obj.geometry?.dispose();
        obj.material?.dispose();
      });
      atlas.dispose();
      cliff.dispose();
      renderer.dispose();
    },
  };
}
