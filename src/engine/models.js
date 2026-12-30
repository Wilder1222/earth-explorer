import * as THREE from 'three';
import views from './review-views.json' with {type: 'json'};
export const landmarkSites = [
  {
    id: 'paris',
    view: 'world',
    lon: 2.2945,
    lat: 48.8583,
    name: '巴黎 · 埃菲尔铁塔',
    detail: '四脚向上收束，开放式铁桁架托起观景层。隔着塞纳河回望战神广场，近看钢结构的镂空细节。',
    source: '埃菲尔铁塔官方网站',
    href: 'https://www.toureiffel.paris/en/the-monument',
  },
  {
    id: 'rome',
    view: 'world',
    lon: 12.4923,
    lat: 41.8902,
    name: '罗马 · 斗兽场',
    detail: '从上方可以看到椭圆场地、阶梯看台和层叠的拱廊。转动视角可查看意大利半岛的海岸。',
    source: '罗马斗兽场考古公园',
    href: 'https://colosseo.it/en/area/the-colosseum/',
  },
  {
    id: 'mont-blanc',
    view: 'alps',
    lon: 6.8652,
    lat: 45.8327,
    name: '勃朗峰',
    detail: '沿积雪山脊向下看，可分辨冰川、裸岩与较低处的谷地林带。',
    source: '霞慕尼旅游局',
    href: 'https://en.chamonix.com/',
  },
  {
    id: 'aiguille',
    view: 'alps',
    lon: views.station.lon,
    lat: views.station.lat,
    name: '南针峰 · 缆车站',
    detail: '缆车站跨在突出的花岗岩峰顶。沿山脊望向积雪的勃朗峰。',
    source: '南针峰缆车运营方',
    href: 'https://aiguilledumidi.montblancnaturalresort.com/en',
  },
];

export function landmarkGeometry(bytes) {
  const header = new DataView(bytes);
  const vertexCount = bytes.byteLength >= 12 && header.getUint32(4, true);
  const indexCount = bytes.byteLength >= 12 && header.getUint32(8, true);
  if (
    !vertexCount ||
    vertexCount > 65535 ||
    !indexCount ||
    indexCount % 3 ||
    header.getUint32(0, true) !== 0x324d4c45 ||
    bytes.byteLength !== 12 + vertexCount * 36 + indexCount * 2
  ) {
    throw Error('地标网格规格错误');
  }
  const geometry = new THREE.BufferGeometry();
  const vertices = new THREE.InterleavedBuffer(new Float32Array(bytes, 12, vertexCount * 9), 9);
  const indices = new Uint16Array(bytes, 12 + vertexCount * 36, indexCount);
  if (indices.some((i) => i >= vertexCount) || vertices.array.some((v) => !Number.isFinite(v))) {
    throw Error('地标网格坐标错误');
  }
  for (const [attribute, offset] of [
    ['position', 0],
    ['normal', 3],
    ['color', 6],
  ]) {
    geometry.setAttribute(attribute, new THREE.InterleavedBufferAttribute(vertices, 3, offset));
  }
  geometry.setIndex(new THREE.BufferAttribute(indices, 1));
  geometry.computeBoundingSphere();
  return geometry;
}
