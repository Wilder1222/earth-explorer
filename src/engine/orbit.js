import * as THREE from 'three/webgpu';
import {
  asin,
  atan,
  color,
  float,
  mix,
  modelViewMatrix,
  positionLocal,
  texture,
  uniform,
  vec2,
  vec3,
  vec4,
} from 'three/tsl';

export async function readField(provider, atlas, filename) {
  const packed = await provider.loadBinary(filename);
  const stream = new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'));
  const field = await new Response(stream).arrayBuffer();
  const {shape, dtype} = atlas.files[filename];
  if (field.byteLength !== shape[0] * shape[1] * (dtype === '<i2' ? 2 : 1)) throw Error('栅格尺寸不匹配');
  return dtype === '<i2' ? new Int16Array(field) : new Uint8Array(field);
}

function gridTexture(bytes, w, h, format) {
  const map = new THREE.DataTexture(bytes, w, h, format);
  map.wrapS = THREE.RepeatWrapping;
  map.magFilter = THREE.LinearFilter;
  map.minFilter = THREE.LinearMipmapLinearFilter;
  map.generateMipmaps = true;
  map.needsUpdate = true;
  return map;
}

// Pack the two terrain derivatives alongside the high and low bytes. Mip filtering
// can blur visual detail but never changes the Int16 measurements or the mesh.
function gradientMap(field, w, h) {
  const data = new Uint8ClampedArray(w * h * 4);
  for (let y = 0; y < h; y++) {
    const scale = 1 / Math.max(0.24, Math.sin((Math.PI * (y + 0.5)) / h));
    const prev = y ? w : 0,
      next = y < h - 1 ? w : 0;
    for (let x = 0, i = y * w; x < w; x++, i++) {
      const z = field[i] + 12000;
      data[i * 4] = z >> 8;
      data[i * 4 + 1] = z & 255;
      data[i * 4 + 2] =
        128 + (field[i + (x === 0 ? w - 1 : -1)] - field[i + (x === w - 1 ? 1 - w : 1)]) * 0.058 * scale;
      data[i * 4 + 3] = 128 + (field[i + next] - field[i - prev]) * 0.058;
    }
  }
  return gridTexture(new Uint8Array(data.buffer), w, h, THREE.RGBAFormat);
}

const geoUV = (n) =>
  vec2(
    atan(n.z, n.x)
      .div(2 * Math.PI)
      .add(0.5),
    asin(n.y.clamp(-1, 1)).div(-Math.PI).add(0.5),
  );
const derivative = (delta) => vec2(delta.x.sub(delta.x.round()), delta.y);
function mapped(map, uv) {
  return texture(map, uv).grad(derivative(uv.dFdx()), derivative(uv.dFdy()));
}
const toView = (n) => modelViewMatrix.mul(vec4(n, 0)).xyz.normalize();

export function createOrbit({field, w, h, clouds, night, albedo, surface, regionIds, selection}) {
  const gradients = gradientMap(field, w, h);
  const density = gridTexture(clouds, 4096, 2048, THREE.RedFormat);
  const direction = positionLocal.normalize();
  const n = toView(direction);
  const sun = uniform(new THREE.Vector3());
  const clock = uniform(0),
    cloudStrength = uniform(1),
    bathy = uniform(0);
  const uv = geoUV(direction);
  const cloudUV = uv.add(vec2(clock.mul(-0.00016), 0));
  const depth = mapped(gradients, uv);
  const height = depth.r.mul(65280).add(depth.g.mul(255)).sub(12000);
  const cosine = n.dot(sun);
  const daytime = cosine.smoothstep(-0.105, 0.21);
  const limb = n.z.saturate().oneMinus();
  const water = mapped(surface, uv).r.smoothstep(0.24, 0.73);
  const terrain = mapped(albedo, uv).rgb;
  const east = vec3(direction.z.negate(), 0, direction.x).normalize();
  const north = east.cross(direction);
  const relief = east.mul(depth.b.sub(128 / 255)).add(north.mul(depth.a.sub(128 / 255)));
  const exposed = water.oneMinus().max(bathy);
  const normal = toView(direction.add(relief.mul(exposed.mul(3.9))));
  const localLight = normal.dot(sun).add(0.17).max(0.035);
  const light = mix(localLight.mul(1.09).add(0.16).mul(daytime), localLight.mul(0.68).add(0.43), bathy);
  const shallow = height.smoothstep(-310, -10);
  const shelf = mix(color('#134375'), color('#147188'), shallow);
  const ocean = mix(color('#061c43'), shelf, height.smoothstep(-5500, -60));
  const half = sun.add(vec3(0, 0, 1)).normalize();
  const spec = n.dot(half).saturate();
  const glint = spec.pow(36).mul(0.13).add(spec.pow(220).mul(0.38)).mul(water).mul(daytime);
  const ice = height.add(direction.y.abs().mul(1400)).smoothstep(5640, 7210);
  const ground = mix(terrain.mul(vec3(1.03, 1.1, 1.04)), color('#eff6ff'), ice.mul(0.88));
  const landSea = mix(ground, ocean, water);
  const deeps = mix(color('#081637'), color('#1b75a2'), height.smoothstep(-8400, -1200));
  const blue = mix(deeps, color('#70d8cc'), height.smoothstep(-1350, -10));
  const plains = mix(color('#448769'), color('#e9c989'), height.smoothstep(0, 1800));
  const peaks = mix(plains, color('#a8654b'), height.smoothstep(1600, 3800));
  const tint = mix(blue, mix(peaks, color('#f6f4ed'), height.smoothstep(3500, 6200)), height.smoothstep(-8, 5));
  const pigment = mix(landSea, tint, bathy);
  const nightFill = vec3(0.003, 0.008, 0.019).mul(daytime.oneMinus());
  const earth = pigment
    .mul(light.add(0.012))
    .add(vec3(0.002, 0.006, 0.018).mul(daytime))
    .add(nightFill);
  const shadow = mapped(density, cloudUV.add(vec2(-0.0012, -0.0016))).r.smoothstep(0.31, 0.92);
  const illuminated = earth
    .add(vec3(0.88, 0.94, 1).mul(glint).mul(bathy.oneMinus()))
    .mul(shadow.mul(cloudStrength).mul(0.32).oneMinus());
  const lamp = mapped(night, uv).r;
  const cities = lamp.smoothstep(0.026, 0.86).pow(1.24).mul(cosine.smoothstep(-0.25, 0.015).oneMinus());
  const dusk = vec3(1, 0.5, 0.17).mul(cities.mul(2.7)).mul(bathy.oneMinus());
  const glow = cosine.smoothstep(-0.32, 0.38).mul(0.9).add(0.085);
  const air = mix(vec3(0.034, 0.163, 0.5), vec3(0.27, 0.61, 1.15), limb.pow(7));
  const haze = air.mul(limb.pow(2.7).add(0.024)).mul(glow);
  const selected = texture(regionIds, uv).r.mul(255).round().equal(selection).and(selection.greaterThan(0));
  const material = new THREE.MeshBasicNodeMaterial({toneMapped: false});
  material.colorNode = illuminated
    .add(dusk)
    .add(haze)
    .add(selected.select(vec3(0.055, 0.128, 0.094), vec3(0)));

  // Separate cloud shell: its parallax, projected shade and drift use one clock.
  const cloudMat = new THREE.MeshBasicNodeMaterial({transparent: true, depthWrite: false, toneMapped: false});
  const cloud = mapped(density, cloudUV).r;
  const lighting = cosine.smoothstep(-0.2, 0.56);
  const cloudLight = lighting.mul(0.76).add(0.027).add(cloud.mul(0.23).mul(daytime));
  cloudMat.colorNode = vec3(0.93, 0.968, 1).mul(cloudLight).add(haze.mul(0.32));
  cloudMat.opacityNode = cloud.smoothstep(0.22, 0.97).mul(0.78).mul(daytime.mul(0.84).add(0.16));
  const shell = new THREE.Mesh(new THREE.SphereGeometry(1.009, 256, 128), cloudMat);
  shell.renderOrder = 2;
  // An analytical optical-depth falloff, evaluated only on the far side. The
  // terrain's depth buffer masks the disk even when the camera zooms in.
  const airMat = new THREE.MeshBasicNodeMaterial({
    side: THREE.BackSide,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    toneMapped: false,
  });
  const radial = n.xy.length().mul(1.14);
  const distance = radial.sub(1).max(0);
  const lightRim = n.xy.dot(sun.xy).add(sun.z.mul(0.18)).smoothstep(-0.6, 0.96);
  airMat.colorNode = mix(vec3(0.025, 0.2, 0.83), vec3(0.43, 0.86, 1.5), distance.mul(-110).exp());
  airMat.opacityNode = distance
    .mul(-46)
    .exp()
    .mul(0.46)
    .add(distance.mul(-220).exp().mul(0.8))
    .mul(lightRim.mul(0.93).add(0.065))
    .mul(radial.smoothstep(1.1, 1.14).oneMinus());
  const airMesh = new THREE.Mesh(new THREE.SphereGeometry(1.14, 256, 128), airMat);
  const group = new THREE.Group();
  group.add(shell, airMesh);
  return {
    material,
    group,
    update({style, lightAngle, showClouds, weatherTime}) {
      const angle = ((style === 'depth' ? 42 : lightAngle) * Math.PI) / 180;
      sun.value.set(-Math.sin(angle), 0.31, Math.cos(angle)).normalize();
      clock.value = weatherTime;
      group.visible = style !== 'mini';
      bathy.value = style === 'depth' ? 1 : 0;
      shell.visible = showClouds && style === 'orbit';
      cloudStrength.value = Number(shell.visible);
    },
    dispose() {
      for (const m of [material, airMat, cloudMat, shell.geometry, airMesh.geometry, gradients, density, night])
        m.dispose();
    },
  };
}
