import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {uvFor, rotate, pick, validateSave} from '../src/core.js';
import crypto from 'node:crypto';
test('coordinate cardinal and pole', () => {
  assert.deepEqual(uvFor(1, 0, 0), [0.5, 0.5]);
  assert.equal(uvFor(0, 1, 0)[1], 0);
  assert.ok(Math.abs(rotate(0, 0, 1, Math.PI / 2, 0)[0] - 1) < 1e-8);
});
test('pick outside and center', () => {
  const m = {width: 2, height: 2, countries: [{id: '0'}, {id: '1'}]};
  assert.equal(pick(2, 0, 1, 0, 0, new Uint8Array([1, 1, 1, 1]), m), null);
  assert.equal(pick(0, 0, 1, 0, 0, new Uint8Array([1, 1, 1, 1]), m).id, '1');
});
test('save validation and dedup', () => {
  assert.deepEqual(validateSave({schemaVersion: 1, discoveredIds: ['1', '1']}), {
    schemaVersion: 1,
    discoveredIds: ['1'],
  });
  assert.throws(() => validateSave({schemaVersion: 2, discoveredIds: []}));
});
test('all Web assets match the manifest and no reference art is bundled', () => {
  const {assets} = JSON.parse(fs.readFileSync('dist/web/assets/manifest.json'));
  assert.ok(Object.keys(assets).length > 400);
  for (const [id, item] of Object.entries(assets)) {
    assert.doesNotMatch(item.file, /reference|review|\.pack\.js/);
    const bytes = fs.readFileSync('dist/web/assets/' + item.file);
    assert.equal(bytes.length, item.bytes, id);
    assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'), item.sha256, id);
  }
});
