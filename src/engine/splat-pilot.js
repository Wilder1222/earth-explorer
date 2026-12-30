import {GaussianSplat} from 'three/addons/objects/GaussianSplat.js';
import {SPZLoader} from 'three/addons/loaders/SPZLoader.js';

export const sampleFile = 'aiguille-ridge.spz';
export const sampleMetadata = 'aiguille-splat.json';

export async function loadRidge(provider, positionAt) {
  const start = performance.now();
  const [meta, bytes] = await Promise.all([provider.loadJSON(sampleMetadata), provider.loadBinary(sampleFile)]);
  if (meta.schemaVersion !== 1 || meta.format !== 'SPZ v2' || meta.file !== sampleFile
    || meta.bytes !== bytes.byteLength || !Number.isInteger(meta.count) || meta.count < 1
    || meta.anchor?.length !== 2 || !meta.anchor.every(Number.isFinite)) {
    throw Error('高斯样板规格不符');
  }
  const data = await new SPZLoader().parse(bytes);
  const count = data.getAttribute('position').count;
  if (count !== meta.count) {
    data.dispose();
    throw Error('高斯数量与清单不一致');
  }
  const mesh = new GaussianSplat(data);
  mesh.name = '南针峰 · 多视角训练高斯岩壁';
  // The learned radiance already contains the capture's tone response.
  mesh.material.toneMapped = false;
  mesh.position.copy(positionAt(...meta.anchor));
  mesh.visible = false;
  return {
    mesh, count, bytes: bytes.byteLength, decodeMs: performance.now() - start,
    dispose() {
      mesh.removeFromParent();
      mesh.dispose();
      data.dispose();
    }
  };
}
