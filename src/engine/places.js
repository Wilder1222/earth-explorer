import * as T from 'three';
import {relative} from './fields.js';
import {smooth} from './stream.js';
import {randomAt} from './vegetation.js';

// Coordinates indicate the place. Clusters are a cartographic symbol, not a
// reconstruction of individual buildings or a navigable route.
export const villages = [
  {
    id: 'chamonix',
    name: '霞慕尼',
    en: 'Chamonix',
    lon: 6.8698,
    lat: 45.9237,
    kind: '法国 · 山城',
    detail: '阿尔沃河流过霞慕尼。沿谷地向南望，可以看到南针峰和勃朗峰。',
  },
  {
    id: 'houches',
    name: '莱苏什',
    en: 'Les Houches',
    lon: 6.798,
    lat: 45.8908,
    kind: '法国 · 河谷',
    detail: '这里是阿尔沃河拐弯处的山间村落，河谷从这里向西变窄。',
  },
  {
    id: 'servoz',
    name: '塞尔沃',
    en: 'Servoz',
    lon: 6.761,
    lat: 45.93,
    kind: '法国 · 山村',
    detail: '山村位于阿尔沃河谷，向西可以俯瞰帕西一带的河流与林地。',
  },
  {
    id: 'passy',
    name: '帕西湖',
    en: 'Lac de Passy',
    lon: 6.6579,
    lat: 45.9199,
    kind: '法国 · 湖泊',
    detail: '山脚下的湖泊，沿岸向东可看到阿尔沃河进入峡谷。',
  },
];
export function hamlets(scene, fields, sun) {
  const model = new T.BoxGeometry();
  const mat = new T.ShaderMaterial({
    uniforms: {sun},
    vertexShader: `
 varying vec3 albedo;varying vec3 p;
 void main(){albedo=instanceColor;p=(modelMatrix*instanceMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);}
 `,
    fragmentShader: `
 varying vec3 albedo; varying vec3 p;uniform vec3 sun;
 void main(){vec3 n=normalize(cross(dFdx(p),dFdy(p)));
 writeSurface(n,.74,0.);
    gl_FragColor=vec4((.19+.81*smoothstep(-.12,.14,sun.y))*albedo*(.61+.52*max(0.,dot(n,sun))+.12*n.y),1.);}
 `,
  });
  const blocks = new T.InstancedMesh(model, mat, 350);
  blocks.setColorAt(0, new T.Color());
  blocks.frustumCulled = false;
  blocks.layers.enable(1);
  scene.add(blocks);
  const house = new T.Object3D(),
    part = new T.Object3D();
  const red = [0.876, 0.254, 0.112],
    ivory = [1, 0.935, 0.747],
    bark = [0.352, 0.213, 0.128],
    dark = [0.17, 0.228, 0.211];
  function add(color, x, y, z, w, h, d, roll = 0) {
    part.position.set(x, y, z);
    part.scale.set(w, h, d);
    part.rotation.z = roll;
    part.updateMatrix();
    blocks.setColorAt(blocks.count, new T.Color(...color));
    blocks.setMatrixAt(blocks.count++, new T.Matrix4().multiplyMatrices(house.matrix, part.matrix));
  }
  function cottage(tone) {
    add(ivory, 0, 0.25, 0, 1, 0.97, 0.85);
    add(bark, 0, 0.68, 0, 1.1, 0.19, 0.91);
    add(bark, 0, 0.82, 0, 0.65, 0.19, 0.87);
    add(bark, 0, 0.95, 0, 0.36, 0.15, 0.86);
    for (const side of [-1, 1]) {
      add(tone, side * 0.296, 0.87, 0, 0.765, 0.092, 1.14, -side * 0.574);
      add(dark, side * 0.51, 0.41, 0.16, 0.032, 0.18, 0.17);
      add(dark, side * 0.51, 0.41, -0.16, 0.032, 0.18, 0.17);
      add(bark, 0, 0.177, side * 0.434, 0.2, 0.35, 0.036);
      add(dark, 0.31, 0.427, side * 0.434, 0.16, 0.135, 0.05);
      add(dark, -0.31, 0.427, side * 0.434, 0.16, 0.135, 0.05);
    }
    add(ivory, 0.24, 1.1, 0.22, 0.145, 0.42, 0.14);
    add(bark, 0.24, 1.315, 0.22, 0.168, 0.05, 0.162);
  }
  return (s, scale) => {
    blocks.visible =
      s.style === 'mini' && s.d < 63000 && Math.abs(s.lon - 6.82) < 0.7 && Math.abs(s.lat - 45.9) < 0.53;
    if (!blocks.visible) return;
    blocks.count = 0;
    const size = 1 - smooth(28000, 63000, s.d);
    for (const [k, site] of villages.slice(0, 3).entries()) {
      const span = (16 + smooth(600, 16100, s.d) * 373) * size;
      for (let i = 0; i < [6, 4, 3][k]; i++) {
        const dir = i * 2.43 + k;
        const lon = site.lon + Math.cos(dir) * Math.sqrt(i) * 0.0063,
          lat = site.lat + Math.sin(dir) * Math.sqrt(i) * 0.0043;
        if (i && fields.bank(lon, lat) < s.d * 0.008 + span * 0.38) continue;
        const h = fields.sample(lon, lat, true);
        relative(s, lon, lat, h * scale, house.position);
        house.scale.setScalar(span * (0.65 + 0.39 * randomAt(k + 21, i)));
        house.rotation.y = -1.4 + randomAt(k, i + 17);
        house.updateMatrix();
        cottage(i % 4 === 2 ? [0.584, 0.201, 0.133] : red);
      }
    }
    for (const [lon, lat] of [
      [6.8652, 45.8327],
      [6.8875, 45.8789],
    ]) {
      const h = fields.sample(lon, lat, true);
      relative(s, lon, lat, h * scale, house.position);
      house.rotation.y = (s.bearing * Math.PI) / 180;
      house.scale.setScalar(smooth(3000, 12500, s.d) * size * 570);
      house.updateMatrix();
      add(bark, 0, 0.45, 0, 0.056, 1.4, 0.055);
      for (let i = 0; i < 7; i++)
        add(
          [0.96, 0.209, 0.086],
          0.06 + i * 0.076,
          1 - i * 0.007,
          0.038 * Math.sin(i),
          0.088,
          0.338 - i * 0.041,
          0.043,
        );
    }
    blocks.instanceMatrix.needsUpdate = true;
    if (blocks.instanceColor) blocks.instanceColor.needsUpdate = true;
  };
}
