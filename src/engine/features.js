import {badaling} from './badaling.js';
import {symbols} from './monuments.js';
import {hamlets} from './places.js';
import {makeForest} from './woodcut.js';
import {ironwork} from './ironwork.js';
import * as T from 'three';
import {landmarkGeometry, landmarkSites} from './models.js';
import {randomAt} from './vegetation.js';
import {relative, unpack, weight, massif} from './fields.js';
import {R, RAD, smooth} from './stream.js';

// IGN BD TOPO footprints and heights. Wall bays and roof colour are illustrative.
function blocks(bytes, sun) {
  const values = new Int16Array(bytes),
    geom = new T.BufferGeometry();
  const p = new Float32Array((values.length / 5) * 3),
    meta = new Float32Array((values.length / 5) * 2);
  for (let i = 0, j = 0, k = 0; i < values.length; i += 5) {
    for (let t = 0; t < 3; t++) p[j++] = values[i + t] * 0.1;
    meta[k++] = values[i + 3] * 0.1;
    meta[k++] = values[i + 4] * 0.1;
  }
  geom.setAttribute('position', new T.BufferAttribute(p, 3));
  geom.setAttribute('uv', new T.BufferAttribute(meta, 2));
  return new T.Mesh(
    geom,
    new T.ShaderMaterial({
      side: T.DoubleSide,
      uniforms: {sun, fade: {value: 1}},
      vertexShader: `varying vec3 v; varying vec2 info;uniform float fade;
 void main(){v=position;info=uv;v.y*=fade*(1.-smoothstep(740.,1160.,length(v.xz)));gl_Position=projectionMatrix*modelViewMatrix*vec4(v,1.);}`,
      fragmentShader: `varying vec3 v;varying vec2 info;uniform vec3 sun;
 void main(){
 vec3 normal=normalize(cross(dFdx(v),dFdy(v)));
 vec3 col=mix(vec3(.695,.636,.54),vec3(.94,.91,.837),info.y*.11);
 vec2 panes=abs(fract(vec2(info.x/2.9,v.y/3.3))-.5);
 float glass=(1.-smoothstep(.165,.235,panes.x))*(1.-smoothstep(.21,.3,panes.y));
 col=mix(col,vec3(.133,.213,.292),glass*.8*(1.-smoothstep(1.,4.,fwidth(v.y))));
 if(info.y<0.)col=mix(vec3(.27,.33,.398),vec3(.646,.59,.56),-info.y*.12);
 col*=.68+.085*min(4.,max(0.,v.y/3.));
 col*=vec3(.56,.65,.8)+vec3(.58,.47,.34)*max(0.,dot(sun,normal));
 col=mix(col,vec3(.73,.79,.85),smoothstep(370.,2350.,length(v.xz))*.59);
 writeSurface(normal,mix(.74,.22,glass*(1.-smoothstep(1.,4.,fwidth(v.y)))),0.);
    gl_FragColor=vec4(col*(.14+.86*smoothstep(-.1,.18,sun.y)),1.);
 }`,
    }),
  );
}
export async function features(scene, assets, fields, sun, redraw) {
  const files = [null, 'colosseum', 'aiguille-granite', 'aiguille-station'];
  const [data, city, list] = await Promise.all([
    Promise.all(files.map((f) => f && assets.loadBinary(f + '.mesh'))),
    assets.loadBinary('blocks.i16.gz').then(unpack),
    assets.loadBinary('trees.json.gz').then(unpack),
  ]);
  const meshes = data.map((b, i) => {
    const mesh =
      i === 0
        ? ironwork()
        : new T.Mesh(
            landmarkGeometry(b),
            new T.MeshStandardMaterial({vertexColors: true, side: T.DoubleSide, roughness: 0.72}),
          );
    mesh.scale.setScalar([1, 174, 280, 280][i]);
    scene.add(mesh);
    mesh.rotation.y = [-0.65, -0.28, 0, 0][i];
    return mesh;
  });
  const paris = blocks(city, sun);
  scene.add(paris);
  const light = new T.DirectionalLight(0xffebca, 2.5),
    sky = new T.HemisphereLight(0xcde5ff, 0xc3a279, 1.75);
  scene.add(light, sky);
  const woods = new T.Group();
  scene.add(woods);
  const atlas = new T.Texture(
    await createImageBitmap(new Blob([await assets.loadBinary('canopy-atlas.png')])),
  );
  atlas.colorSpace = T.SRGBColorSpace;
  atlas.needsUpdate = true;
  function canopy(broad) {
    const geo = new T.BufferGeometry(),
      pos = [],
      tex = [],
      colors = [];
    const tint = broad ? [1.52, 1.21, 0.95] : [1.04, 1.42, 1.53];
    for (let plane = 0; plane < 4; plane++) {
      const a = (plane * Math.PI) / 3,
        top = plane === 3;
      for (const [u, v] of [
        [0, 0],
        [0, 1],
        [1, 1],
        [0, 0],
        [1, 1],
        [1, 0],
      ]) {
        if (top) pos.push((u - 0.5) * 1.12, 0.58, (v - 0.5) * 1.12);
        else pos.push((u - 0.5) * 1.12 * Math.sin(a), v * 1.12 - 0.055, (u - 0.5) * 1.12 * Math.cos(a));
        tex.push(((top ? 2 : plane % 2) + 0.004 + 0.992 * u) / 3, ((broad ? 1 : 0) + 0.995 - v * 0.99) / 2);
        const f = top ? 1 : 0.46 + v * 0.9;
        colors.push(...tint.map((c) => c * f));
      }
    }
    geo.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
    geo.setAttribute('uv', new T.Float32BufferAttribute(tex, 2));
    geo.setAttribute('color', new T.Float32BufferAttribute(colors, 3));
    return geo;
  }
  const trees = [false, true, false].map((broad, i) => {
    const tree = new T.InstancedMesh(
      canopy(broad),
      new T.MeshBasicMaterial({
        vertexColors: true,
        map: atlas,
        alphaTest: 0.32,
        side: T.DoubleSide,
        alphaToCoverage: true,
      }),
      4600,
    );
    tree.frustumCulled = false;
    tree.count = 0;
    woods.add(tree);
    return tree;
  });
  const park = JSON.parse(new TextDecoder().decode(list));
  const parkTrees = new T.InstancedMesh(canopy(true), trees[1].material.clone(), park.length);
  const trunk = new T.Object3D();
  for (const [i, tree] of park.entries()) {
    const {lon, lat} = tree.geo_point_2d;
    const size = Math.min(27, Math.max(3, tree.hauteurenm || 9));
    relative(landmarkSites[0], lon, lat, 0, trunk.position);
    trunk.scale.set(size * 0.91, size, size * 0.91);
    trunk.rotation.y = randomAt(i, 13) * 6.28;
    trunk.updateMatrix();
    const shade = 1.05 + randomAt(8, i) * 1.15;
    parkTrees.setColorAt(i, new T.Color(shade * 1.21, shade, shade * 0.87));
    parkTrees.setMatrixAt(i, trunk.matrix);
  }
  parkTrees.frustumCulled = false;
  const bridge = new T.Group();
  const bridgePart = (w, h, l, x, y, z, col) => {
    const part = new T.Mesh(new T.BoxGeometry(w, h, l), new T.MeshStandardMaterial({color: col}));
    part.position.set(x, y, z);
    part.layers.enable(1);
    bridge.add(part);
  };
  bridgePart(177, 4, 34, 0, 5, 0, 0xbeafa0);
  bridgePart(176, 0.5, 24, 0, 7.1, 0, 0x878385);
  for (const dir of [-1, 1]) {
    bridgePart(177, 1.3, 1, 0, 7.7, dir * 16.2, 0xe5d4ba);
    const ramp = new T.Mesh(new T.BoxGeometry(45, 3, 34), new T.MeshStandardMaterial({color: 0xb4aa99}));
    ramp.position.set(dir * 110, 2.5, 0);
    ramp.rotation.z = -dir * 0.157;
    ramp.layers.enable(1);
    bridge.add(ramp);
  }
  for (let i = -2; i <= 2; i++) {
    for (let j = -5; j <= 5; j++) {
      const y = 0.5 + Math.pow(Math.abs(j) * 0.2, 2) * 2.9;
      bridgePart(3.25, y, 34.1, i * 35 + j * 3.16, 3 - y * 0.5, 0, 0xcebfae);
    }
    bridgePart(4, 6, 35, i * 35 + 17.5, 1, 0, 0xbbae9a);
  }
  bridge.rotation.y = -0.72;
  scene.add(parkTrees, bridge);
  let stamp = '',
    lastForestRevision = -1;
  const temp = new T.Object3D();
  function forest(s, scale, revision, alpine) {
    const spacing = 7.75,
      unit = R * RAD,
      longitude = unit * Math.cos((alpine ? 46 : Math.round(s.lat)) * RAD);
    const cellX = Math.floor((s.lon * longitude) / spacing),
      cellY = Math.floor((s.lat * unit) / spacing);
    const key = [cellX, cellY, scale.toFixed(2), alpine ? 0 : revision].join('/');
    if (stamp !== key) {
      woods.userData = {lon: (cellX * spacing) / longitude, lat: (cellY * spacing) / unit};
      stamp = key;
      for (const t of trees) t.count = 0;
      for (let x = -62; x <= 62; x++)
        for (let y = -62; y <= 62; y++) {
          const dist = Math.hypot(x, y);
          if (dist > 62) continue;
          const i = cellX + x,
            j = cellY + y,
            r = randomAt(i, j);
          const lon = ((i + randomAt(i + 44, j)) * spacing) / longitude,
            lat = ((j + randomAt(i, j + 33)) * spacing) / unit;
          if (!fields.forest(lon, lat)) continue;
          const ground = fields.sample(lon, lat, true);
          const type = !alpine && Math.abs(lat) < 32 ? 1 : r < 0.4 ? 0 : r < 0.6 ? 1 : 2,
            t = trees[type];
          if (ground > (alpine ? 2250 : 3350) || ground < 1 || t.count >= 4600) continue;
          relative(woods.userData, lon, lat, ground * scale - 1.7, temp.position);
          const height = (12 + randomAt(j, i) * 13) * (1 - smooth(43, 62, dist));
          temp.scale.set(height * 1.17, height, height * 1.17);
          temp.rotation.y = r * 21;
          temp.updateMatrix();
          const shade = 0.88 + randomAt(j + 3, i + 9) * 1.5;
          t.setColorAt(t.count, new T.Color(shade, shade, shade));
          t.setMatrixAt(t.count++, temp.matrix);
        }
      for (const t of trees) {
        t.instanceMatrix.needsUpdate = true;
        if (t.instanceColor) t.instanceColor.needsUpdate = true;
      }
    }
    relative(s, woods.userData.lon, woods.userData.lat, 0, woods.position);
    const fade = 1 - smooth(1750, 3650, s.d);
    for (const t of trees) {
      t.material.color.setScalar(0.1 + 0.9 * smooth(-0.12, 0.24, sun.value.y));
      t.material.alphaTest = 0.32 + 0.67 * (1 - fade);
    }
  }
  const wall = badaling(scene, fields, sun);
  const landmarks = await symbols(scene, fields, sun, assets, redraw);
  const towns = hamlets(scene, fields, sun);
  const miniature = makeForest(scene, fields, sun);
  function update(s, scale, info) {
    const daylight = 0.1 + 0.9 * smooth(-0.13, 0.22, sun.value.y);
    light.position.copy(sun.value);
    sky.intensity = 1.62 * daylight;
    light.intensity = 2.6 * daylight;
    for (const [i, m] of meshes.entries()) {
      const site = landmarkSites[i < 2 ? i : 3];
      const base = fields.sample(site.lon, site.lat, true) * scale + (i > 1 ? 12 : 0);
      relative(s, site.lon, site.lat, base, m.position);
      // A threshold on camera range alone submits the station to the
      // shadow pass even while approaching a different valley. Keep the
      // detailed summit within its own footprint and ease it into the DEM.
      if (i > 1) {
        const focus = Math.hypot(m.position.x, m.position.z);
        const lod = s.style === 'mini' ? (1 - smooth(2700, 5100, s.d)) * (1 - smooth(2650, 4450, focus)) : 1;
        m.scale.setScalar(280 * lod);
        m.visible = lod > 0.001 && focus < 72000 && s.d < 100000;
      } else {
        m.visible = m.position.length() < 72000 && s.d < 100000;
      }
    }
    paris.position.copy(meshes[0].position);
    paris.visible = meshes[0].visible && s.d < 12500 && Math.hypot(paris.position.x, paris.position.z) < 4000;
    paris.material.uniforms.fade.value =
      (1 - smooth(3700, 12500, s.d)) *
      (1 - smooth(1100, 3800, Math.hypot(paris.position.x, paris.position.z)));
    parkTrees.position.copy(paris.position);
    parkTrees.visible = paris.visible && s.showVegetation && s.d < 8200;
    parkTrees.material.alphaTest = 0.34 + 0.66 * smooth(2400, 8200, s.d);
    parkTrees.material.color.setScalar(daylight);
    bridge.visible = paris.visible;
    bridge.position.copy(paris.position).add(new T.Vector3(-187, 0, -171));
    const alpine = weight(s.lon, s.lat, massif) > 0.95;
    woods.visible = s.style !== 'mini' && s.showVegetation && s.d < 3650 && (alpine || info.detail === 13);
    if (!info.fading) lastForestRevision = info.revision;
    if (woods.visible) forest(s, scale, lastForestRevision, alpine);
    towns(s, scale);
    const count = miniature(s, scale, info);
    return {
      trees:
        count +
        (woods.visible ? trees.reduce((n, t) => n + t.count, 0) : 0) +
        (parkTrees.visible ? park.length : 0),
      city: paris.visible,
      monuments: landmarks(s, scale) + wall(s, scale, info),
    };
  }
  for (const mesh of [...meshes, paris, ...trees, parkTrees]) mesh.layers.enable(1);
  return update;
}
