import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {canopyGeometry, scannedStone} from '../src/engine/lookdev.js';

const base = new URL('../assets/lookdev/',import.meta.url);
const meta = JSON.parse(await readFile(new URL('lookdev.json',base),'utf8'));

test('the two tree captures sample the correct row of the three-view atlas', () => {
  for (const [kind,span] of Object.entries(meta.canopySpans)) {
    const geometry = canopyGeometry(kind,span);
    const uv = geometry.getAttribute('uv');
    const low = kind === 'fir' ? 0 : .5;
    for (let i=0; i<uv.count; i++) {
      assert.ok(uv.getY(i)>low && uv.getY(i)<low+.5);
      assert.ok(uv.getX(i)>0 && uv.getX(i)<1);
    }
    assert.equal(geometry.index.count,36);
    geometry.dispose();
  }
});

test('verified rock exports retain UVs, normals and multiple scanned silhouettes', async () => {
  const sizes = new Set();
  for (const [name,entry] of Object.entries(meta.files)) {
    const file = await readFile(new URL(name,base));
    assert.equal(file.byteLength,entry.bytes);
    assert.equal(createHash('sha256').update(file).digest('hex'),entry.sha256);
    if (!name.endsWith('.mesh')) continue;
    const bytes = file.buffer.slice(file.byteOffset,file.byteOffset+file.byteLength);
    const geometry = scannedStone(bytes);
    const position = geometry.getAttribute('position');
    const normal = geometry.getAttribute('normal');
    const uv = geometry.getAttribute('uv');
    sizes.add(position.count);
    assert.ok(position.count>1000 && geometry.boundingSphere.radius<2);
    for (let i=0; i<position.count; i++) {
      assert.ok(Math.abs(Math.hypot(normal.getX(i),normal.getY(i),normal.getZ(i))-1)<.01);
      assert.ok(Number.isFinite(uv.getX(i)+uv.getY(i)));
    }
    assert.throws(() => scannedStone(bytes.slice(0,-4)));
    geometry.dispose();
  }
  assert.equal(sizes.size,3);
});
