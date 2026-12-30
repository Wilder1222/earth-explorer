import assert from 'node:assert/strict';
import test from 'node:test';
import {markerLayer} from '../src/engine/map-markers.js';

test('Screen order and temporary occlusion do not reassign marker buttons', () => {
  const visible = new Set();
  const layer = markerLayer({append: (b) => visible.add(b)}, (key) => ({
    key,
    remove() { visible.delete(this); },
  }));
  const a = layer.show('a');
  const b = layer.show('b');
  layer.finish();
  assert.equal(layer.show('b'), b);
  layer.show('c');
  layer.finish();
  assert.deepEqual([...visible].map((v) => v.key), ['b', 'c']);
  assert.equal(layer.show('a'), a);
  assert.equal(layer.show('b'), b);
  layer.finish();
  assert.equal(visible.size, 2);
  assert.ok(layer.has('a') && !layer.has('c'));
  for (let i = 0; i < 120; i++) {
    layer.show('tile/' + i);
    assert.equal(layer.show('b'), b);
    layer.finish();
  }
  assert.equal(visible.size, 2);
  assert.notEqual(layer.show('a'), a);
  layer.finish();
  layer.finish();
  assert.equal(visible.size, 0);
});
