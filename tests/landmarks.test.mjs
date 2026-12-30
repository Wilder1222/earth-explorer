import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import test from 'node:test';
import {discoveryAnchors} from '../src/core.js';
import {landmarkGeometry} from '../src/engine/landmarks.js';

test('landmark exports decode with matching index counts and vertex colors', async () => {
  const base = new URL('../assets/landmarks/', import.meta.url);
  const manifest = JSON.parse(await readFile(new URL('landmarks.json', base), 'utf8'));
  for (const [name, expected] of Object.entries(manifest.files)) {
    const bytes = await readFile(new URL(name, base));
    const geometry = landmarkGeometry(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length));
    assert.equal(geometry.index.count / 3, expected.triangles, name);
    assert.equal(geometry.attributes.color.count, geometry.attributes.position.count, name);
    assert.ok(geometry.boundingSphere.radius > 0, name);
    geometry.dispose();
  }
  assert.throws(() => landmarkGeometry(new ArrayBuffer(4)), /地标网格规格错误/);
});

test('random discovery favors interior cells and keeps single-cell regions', () => {
  const raster = Uint8Array.from([
    0, 0, 0, 0, 0,
    0, 1, 1, 1, 0,
    0, 1, 1, 1, 2,
    0, 1, 1, 1, 0,
    0, 0, 0, 0, 0
  ]);
  const sites = discoveryAnchors(raster, 5, 5);
  assert.deepEqual(sites.get(1), {i: 12, inset: 2});
  assert.deepEqual(sites.get(2), {i: 14, inset: 1});
  assert.ok(!sites.has(0));
});
