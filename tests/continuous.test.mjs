import assert from 'node:assert/strict';
import test from 'node:test';
import {home, cover, pose, path, separation, alpineTour} from '../src/engine/navigation.js';
import {absolute, relative, weight, city, valley} from '../src/engine/fields.js';
import {bilinear, merc, wrap} from '../src/engine/stream.js';
import {ironwork} from '../src/engine/ironwork.js';
import sites from '../src/atlas.json' with {type: 'json'};

test('same local frame recovers sub-metre targets and crosses the antimeridian', () => {
  for (const [lon, lat] of [
    [86, 28],
    [179.999, 81],
    [-179.999, -68],
    [6.83, 45.90363],
  ]) {
    const s = {lon, lat};
    for (const d of [0.0000003, 0.25, 0.009]) {
      const p = {lon: wrap(lon + d), lat: lat + d};
      const q = absolute(s, relative(s, p.lon, p.lat, 3100));
      assert.ok(separation(p, q) < 0.00001);
    }
  }
});
test('flight remains continuous and reaches a geographic target', () => {
  let a = home;
  for (const b of [
    ...sites.slice(0, 3).map(pose),
    {...pose(sites[0]), lon: 179.998},
    {...pose(sites[0]), lon: -179.998},
    home,
  ]) {
    const p = path(a, b);
    let prev = a;
    for (let i = 0; i <= 720; i++) {
      const step = p.at(i / 720);
      assert.ok(Math.abs(Math.log(step.d / prev.d)) < 0.08);
      assert.ok(separation(step, prev) / step.d < 0.12);
      prev = step;
    }
    assert.deepEqual(p.at(1), b);
    a = b;
  }
});
test('Mercator and local filters hold map edges and pixel centers', () => {
  assert.deepEqual(merc(0, 0), [0.5, 0.5]);
  assert.ok(merc(-180, 88)[1] >= 0);
  assert.equal(weight(2.2945, 48.8583, city), 1);
  assert.equal(weight(6.83, 45.90363, valley), 1);
  assert.equal(bilinear([1, 3, 4, 6], 2, 2, 0.5, 0.5), 3.5);
});
test('tower lattice has open space and anchored deck heights', () => {
  const mesh = ironwork();
  mesh.computeBoundingBox();
  assert.ok(mesh.count > 3000);
  assert.ok(mesh.boundingBox.max.y > 325 && mesh.boundingBox.max.y < 335);
  assert.ok(mesh.boundingBox.min.y < 0);
  mesh.material.dispose();
  mesh.geometry.dispose();
});
test('alpine tour spans space to river on a continuous path', () => {
  const start = pose(cover),
    river = sites.find((s) => s.id === 'arve'),
    tour = alpineTour(start, river);
  let prev = start,
    far = 0;
  for (let i = 0; i <= 1800; i++) {
    const step = tour.at(i / 1800);
    assert.ok(Math.abs(Math.log(step.d / prev.d)) < 0.06);
    assert.ok(separation(step, prev) / step.d < 0.06);
    far = Math.max(far, step.d);
    prev = step;
  }
  assert.equal(far, home.d);
  assert.deepEqual(prev, pose(river));
});
