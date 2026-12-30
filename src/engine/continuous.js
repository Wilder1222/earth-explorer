import district from './district.glsl?raw';
import {worldStream} from './world-stream.js';
import {pigment} from './paint.js';
import {cinema} from './cinema.js';
import gouache from './gouache.glsl?raw';
import * as T from 'three';
import {R, RAD, smooth, clamp, streaming, mix} from './stream.js';
import {relative, absolute, fields} from './fields.js';
import {createEditions} from './editions.js';
import {features} from './features.js';
import shared from './planet.glsl?raw';
import vertex from './planet.vert.glsl?raw';
import fragment from './planet.frag.glsl?raw';
import air from './air.glsl?raw';

export async function createRenderer(canvas, assets, redraw) {
  const renderer = new T.WebGLRenderer({
    canvas,
    antialias: false,
    alpha: true,
    powerPreference: 'high-performance',
  });
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(42, 1, 0.1, 4e7);
  const stream = streaming(await assets.loadJSON('tiles.json'), redraw);
  const data = await fields(assets, stream);
  const finish = await cinema(renderer);
  data.maps.brush = pigment();
  const uniforms = Object.fromEntries(
    Object.entries({
      ...data.maps,
      pages: stream.pages,
      lookup: stream.index,
      table: stream.table,
      basis: new T.Vector4(),
      extent: 1,
      monumentPad: new T.Vector4(),
      alignment: new T.Vector2(),
      noiseOrigin: new T.Vector2(),
      paperPhase: new T.Vector2(),
      distanceM: 1,
      theme: 0,
      exaggeration: 1,
      clockTime: 0,
      cloudPower: 1,
      sun: new T.Vector3(),
      invView: new T.Matrix4(),
      isProfile: 0,
      profile: new T.Vector4(),
    }).map(([key, value]) => [key, {value}]),
  );
  const sunCamera = new T.OrthographicCamera(-1, 1, 1, -1, 1, 9000);
  sunCamera.layers.set(1);
  const shadow = new T.WebGLRenderTarget(2048, 2048, {depthTexture: new T.DepthTexture(2048, 2048)});
  uniforms.lightVP = {value: new T.Matrix4()};
  uniforms.hasShadows = {value: 0};
  uniforms.castMap = {value: shadow.depthTexture};
  uniforms.shadowPixel = {value: 1};
  data.shading = {
    lightVP: uniforms.lightVP,
    castMap: uniforms.castMap,
    hasShadows: uniforms.hasShadows,
    shadowPixel: uniforms.shadowPixel,
    monumentPad: uniforms.monumentPad,
  };
  const world = worldStream(scene, data, uniforms.sun, redraw);
  Object.assign(uniforms, world.uniforms);
  data.biome = world.biome;
  const editions = await createEditions(scene, assets, data, uniforms.sun, redraw);
  data.edition = editions;
  Object.assign(uniforms, editions.uniforms);
  const updateFeatures = await features(scene, assets, data, uniforms.sun, redraw);
  const ground = new T.Mesh(
    new T.PlaneGeometry(2, 2, 512, 512),
    new T.ShaderMaterial({
      uniforms,
      vertexShader: shared + vertex,
      fragmentShader: shared + fragment.replace('// GOUACHE', district + '\n' + gouache),
      side: T.DoubleSide,
    }),
  );
  ground.frustumCulled = false;
  ground.renderOrder = -1;
  scene.add(ground);
  const sky = new T.Mesh(
    new T.PlaneGeometry(2, 2),
    new T.ShaderMaterial({
      uniforms,
      vertexShader:
        'varying vec2 screen;void main(){screen=position.xy;gl_Position=vec4(position.xy,1.,1.);}',
      fragmentShader: air,
      depthWrite: false,
      depthTest: true,
      transparent: true,
    }),
  );
  sky.frustumCulled = false;
  sky.renderOrder = -4;
  scene.add(sky);
  const ray = new T.Raycaster();
  let w = 0,
    h = 0,
    dpr = 0,
    s,
    scale = 1,
    targetY = 0;
  const sample = (x, y) => data.sample(x, y);
  const surface = (x, y) => {
    const ground = data.sample(x, y, true);
    return scale * (s.style === 'depth' ? ground : Math.max(0, ground));
  };
  let previousShadow;
  function render(state, now, pre) {
    s = state;
    const width = canvas.clientWidth,
      height = canvas.clientHeight,
      // Limit transient HDR buffers on high-DPI screens without changing CSS coordinates.
      pixel = Math.min(2, window.devicePixelRatio, Math.sqrt(2560*1440/Math.max(1,width*height)));
    if (w !== width || h !== height || dpr !== pixel) {
      w = width;
      h = height;
      dpr = pixel;
      renderer.setPixelRatio(pixel);
      renderer.setSize(w, h, false);
    }
    const info = stream.update(s, now, pre);
    const {d, lon, lat} = s;
    const cos = Math.cos(lat * RAD);
    const close = 1 - smooth(3.5, 6.22, Math.log10(d));
    const deep = s.style === 'depth';
    const paper = s.style === 'mini';

    uniforms.paperPhase.value.set((lon * RAD * R) % 32768, (-R * Math.asinh(Math.tan(lat * RAD))) % 32768);
    scale = s.heightScale * (1 + (s.style === 'mini' ? 17 : deep ? 10 : 0) * smooth(4.4, 6.7, Math.log10(d)));
    if (paper) scale += s.heightScale * 0.33 * smooth(2200, 16000, d) * (1 - smooth(28000, 68000, d));
    const yaw = s.bearing * RAD,
      tilt = clamp((s.tilt ?? 68) * close, 0, 86) * RAD;
    const angle = s.lightAngle * RAD;
    uniforms.sun.value.set(-Math.sin(angle), Math.cos(angle), -0.31).normalize();
    if (paper) {
      const az = yaw + 0.59;
      uniforms.sun.value.set(
        -Math.cos(az) * Math.sin(angle),
        Math.cos(angle),
        Math.sin(az) * Math.sin(angle),
      );
    }
    uniforms.distanceM.value = d;
    uniforms.alignment.value.set(Math.cos(yaw), Math.sin(yaw));
    uniforms.extent.value = Math.min(1.66 * R, Math.max(9000, Math.sqrt(2 * R * (d + 11000)) * 1.56));
    uniforms.exaggeration.value = scale;
    uniforms.theme.value = deep ? 2 : s.style === 'mini' ? 1 : 0;
    uniforms.basis.value.set(lon * RAD, lat * RAD, cos, Math.sin(lat * RAD));
    uniforms.clockTime.value = s.time;
    uniforms.cloudPower.value = s.showClouds ? 1 : 0;
    uniforms.noiseOrigin.value.set((lon * RAD * R * cos) % 15695, (-lat * RAD * R) % 15695);
    uniforms.isProfile.value = Number(s.traceRow != null);
    editions.prepare(s, now, pre, info);
    data.padAt(s, uniforms.monumentPad.value);
    targetY = surface(lon, lat) + s.lift;
    camera.fov = mix(42, 54, close);
    const footprint = Math.tan((camera.fov * RAD) / 2);
    const x = Math.sin(yaw) * Math.sin(tilt) * d,
      z = Math.cos(yaw) * Math.sin(tilt) * d;
    let eye = targetY + Math.cos(tilt) * d;
    // Test the complete line of sight, so a ridge between eye and focus also
    // raises the approach. At orbital distances the whole DEM is below it.
    if (d < 130000) {
      for (let i = 1; i <= 20; i++) {
        const f = i / 20,
          p = absolute(s, {x: x * f, y: 0, z: z * f});
        const safety = clamp(d * 0.018, 2, 65) * f;
        eye = Math.max(eye, targetY + (surface(p.lon, p.lat) - targetY + safety) / f);
      }
    }
    camera.near = Math.max(0.23, d * 0.0025);
    camera.far = Math.max(2.4 * uniforms.extent.value, d + R * 2.4);
    camera.position.set(x, eye, z);
    camera.up.set(-Math.sin(yaw) * Math.cos(tilt), Math.sin(tilt), -Math.cos(yaw) * Math.cos(tilt));
    camera.lookAt(0, targetY, 0);
    const portrait = w / h < 0.99;
    const zoom = portrait ? Math.min(1, (w / h) * 1.11) : 1;
    camera.zoom = 1 - (1 - zoom) * (1 - close);
    camera.setViewOffset(
      w,
      h,
      portrait ? 0 : -w * (0.092 - 0.052 * close),
      portrait ? h * (0.125 - 0.055 * close) : 0,
      w,
      h,
    );
    camera.updateMatrixWorld();
    uniforms.invView.value
      .copy(camera.matrixWorld)
      .setPosition(0, 0, 0)
      .multiply(camera.projectionMatrixInverse);
    const halfSpan = Math.min(Math.PI * 0.75, (d * footprint * 1.09) / R / Math.max(0.1, cos));
    const row = (0.5 - s.traceRow * 0.01) * Math.min(0.32, (d * footprint * 1.15) / R);
    uniforms.profile.value.set(halfSpan, row, (d / h) * 1.45, (s.traceX * 2 - 1) * halfSpan);
    editions.update(s, scale, info);
    Object.assign(info, world.update(s, now, pre, scale, info));
    const layer = updateFeatures(s, scale, info);
    info.fading ||= info.vectorFading;
    finish.prepare(scene, sky);
    const strength = paper ? 1 - smooth(56000, 100000, d) : 1 - smooth(2700, 6000, d);
    uniforms.hasShadows.value = strength;
    // Static convergence frames reuse the same depth map. Invalidate on
    // streamed geometry changes, view changes, light changes and fades.
    const shadowKey = [lon,lat,d,s.style,s.showVegetation,scale,targetY,yaw,tilt,s.lightAngle,
      info.revision,info.vectorRevision,info.heightRevision,info.editionIdLoaded,layer.monuments,
      layer.trees,layer.city,info.editionFade].join('/');
    const refreshShadow = strength > 0 && (info.fading || previousShadow !== shadowKey);
    previousShadow = info.fading || !strength ? null : shadowKey;
    if (refreshShadow) {
      const radius = paper ? clamp(d * 0.94, 122, 85000) : clamp(d * 1.75, 425, 2850);
      const shadowRange = Math.max(4200, radius * 1.75);
      sunCamera.far = shadowRange * 2.2;
      const light = uniforms.sun.value;
      sunCamera.left = sunCamera.bottom = -radius;
      sunCamera.right = sunCamera.top = radius;
      sunCamera.position.copy(light).multiplyScalar(shadowRange);
      sunCamera.position.y += targetY;
      sunCamera.lookAt(0, targetY, 0);
      sunCamera.updateProjectionMatrix();
      uniforms.castMap.value = null;
      uniforms.hasShadows.value = 0;
      uniforms.shadowPixel.value = (2 * radius) / 2048;
      renderer.setRenderTarget(shadow);
      renderer.render(scene, sunCamera);
      renderer.setRenderTarget(null);
      uniforms.castMap.value = shadow.depthTexture;
      uniforms.hasShadows.value = strength;
      uniforms.lightVP.value.multiplyMatrices(sunCamera.projectionMatrix, sunCamera.matrixWorldInverse);
    }
    const triangles = finish.render(scene, camera, s, uniforms.sun.value, targetY, now, info);
    info.fading ||= finish.pending;
    return {
      ...info,
      ...layer,
      eye,
      scale,
      halfSpan,
      row,
      distance: camera.position.distanceTo(new T.Vector3(0, targetY, 0)),
      tilt: Math.atan2(Math.hypot(x, z), eye - targetY) / RAD,
      triangles,
      cinema: finish.stats,
      scene: scene.id,
      camera: camera.id,
      mesh: ground.id,
    };
  }
  function project({lon, lat}) {
    const p = relative(s, lon, lat, surface(lon, lat));
    const normal = p.clone();
    normal.y += R;
    const facing = normal.normalize().dot(camera.position.clone().sub(p).normalize());
    if (facing < 0) return null;
    p.project(camera);
    if (p.z > 1 || p.z < -1) return null;
    return {x: (p.x + 1) * 0.5 * w, y: (1 - p.y) * 0.5 * h, facing};
  }
  function pick(x, y) {
    ray.setFromCamera(new T.Vector2((x / w) * 2 - 1, 1 - (y / h) * 2), camera);
    const plane = new T.Vector3();
    // March to the first crossing, then bisect in the same field as the GPU.
    function test(t) {
      ray.ray.at(t, plane);
      const p = absolute(s, plane);
      const delta = Math.hypot(plane.x, plane.y + R, plane.z) - R - surface(p.lon, p.lat);
      return {...p, delta};
    }
    let a = 0;
    const max = s.d > 1e6 ? s.d + R : s.d * 9 + 220000;
    for (let i = 0; i < 380 && a < max; i++) {
      const {delta} = test(a);
      const b = a + Math.max(s.d * 0.00035, delta * 0.34, 0.18);
      if (test(b).delta <= 0.22) {
        let top = b;
        for (let j = 0; j < 18; j++) {
          const mid = (a + top) * 0.5;
          if (test(mid).delta > 0) a = mid;
          else top = mid;
        }
        const {lon, lat} = test(a);
        return {lon, lat, meters: sample(lon, lat)};
      }
      a = b;
    }
    return null;
  }
  return {
    render,
    project,
    regionPages: world.labels,
    catalog: editions.catalog,
    references: editions.references,
    pick,
    sample,
    name: 'Three.js r' + T.REVISION + ' · WebGL 2 · 连续球面网格',
    dispose() {
      editions.dispose();
      world.dispose();
      scene.traverse((o) => {
        o.geometry?.dispose();
        o.material?.dispose();
      });
      Object.values(data.maps).forEach((t) => t.dispose());
      stream.dispose();
      finish.dispose();
      shadow.dispose();
      renderer.dispose();
    },
  };
}
