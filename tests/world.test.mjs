import assert from 'node:assert/strict';
import test from 'node:test';
import {extruder} from '../src/engine/vector-decode.js';
import {pageFrame, geoAt, parseCoordinate, placeFromFeature, idOf} from '../src/engine/geography.js';
import {merc} from '../src/engine/stream.js';
import {pose} from '../src/engine/navigation.js';
import {monuments, modelArea, showcases} from '../src/engine/world-sites.js';

test('World pages across the date line and both hemispheres agree with the DEM grid', () => {
  for (const [lon, lat] of [
    [-73, 41],
    [-179.999, 0],
    [179.999, 21],
    [137, -38],
    [16, 84.98],
  ]) {
    const [u, v] = merc(lon, lat);
    const [a, b] = geoAt(u, v);
    assert.ok(Math.abs(lon - a) + Math.abs(lat - b) < 1e-9);
  }
  assert.equal(idOf(14, -1, 766), '14/16383/766');
  assert.equal(idOf(14, 16384, 100), '14/0/100');
});
test('Coordinates are latitude first, search results are GeoJSON longitude first', () => {
  assert.deepEqual(parseCoordinate(' -33.85， 151.21 '), {lat: -33.85, lon: 151.21});
  for (const bad of ['120.1,40', '0,181', 'a12,4', '1,2,3']) assert.equal(parseCoordinate(bad), null);
  const p = placeFromFeature({
    properties: {name: 'Sydney', type: 'house'},
    geometry: {type: 'Point', coordinates: [151.21, -33.85]},
  });
  assert.equal(p.lon, 151.21);
  assert.equal(pose(p).d, 800);
});
test('The building pass preserves roof holes, bases and the hide_3d flag', () => {
  const t = pageFrame(14, 4824, 6157);
  const ring = ([x1, y1, x2, y2]) =>
    [
      [x1, y1],
      [x1, y2],
      [x2, y2],
      [x2, y1],
      [x1, y1],
    ].map(([x, y]) => ({x, y}));
  const rings = [ring([10, 10, 90, 90]), ring([40, 40, 60, 60]).reverse()];
  const b = extruder(t);
  b.polygon(rings, 100, {hide_3d: true, render_height: 123}, 10);
  b.polygon(rings, 100, {render_height: 24, render_min_height: 7}, 42);
  const {v, ix, bases} = b.finish();
  assert.equal(bases.length, 3);
  let area = 0;
  for (let i = 0; i < ix.length; i += 3) {
    const [a, b, c] = [ix[i] * 6, ix[i + 1] * 6, ix[i + 2] * 6];
    assert.ok(a < v.length && b < v.length && c < v.length);
    assert.ok(v[a + 1] >= 7 && v[a + 1] <= 24);
    if (v[a + 5] > 1.5)
      area += Math.abs((v[a] - v[c]) * (v[b + 2] - v[c + 2]) - (v[a + 2] - v[c + 2]) * (v[b] - v[c])) / 2;
  }
  assert.ok(Math.abs(area / t.side ** 2 - 0.6) < 1e-6);
});
test('Detailed symbols do not also extrude generic duplicate footprints', () => {
  for (const s of monuments) if (s.radius) assert.ok(modelArea(s.lon, s.lat));
  assert.equal(new Set(showcases.map((s) => s.id)).size, showcases.length);
  assert.ok(modelArea(-73.98566, 40.74844)); // Empire State Building
  assert.ok(!modelArea(-73.981, 40.7471));
});
import {readFileSync} from 'node:fs';
import {heritageIndex, partView} from '../src/engine/heritage.js';
import {unpackStone} from '../src/engine/monuments.js';
test('UNESCO whc001 snapshot has one visitable route per property and per supplied component', () => {
  const raw = JSON.parse(readFileSync('assets/heritage.json', 'utf8'));
  const list = heritageIndex(raw.rows);
  assert.equal(list.length, 1273);
  assert.equal(new Set(list.map((p) => p.uid)).size, 1273);
  assert.deepEqual(
    ['N', 'C', 'M'].map((k) => list.filter((p) => p.cat === k).length),
    [240, 991, 42],
  );
  assert.deepEqual(
    list
      .filter((p) => p.rep)
      .map((p) => p.uid)
      .sort((a, b) => a - b),
    [868, 1567],
  );
  assert.equal(
    list.reduce((sum, p) => sum + p.parts.length, 0),
    6399,
  );
  for (const p of list) {
    assert.ok(p.name && p.en && p.region && p.parts.length);
    assert.ok(p.href.endsWith('/' + p.uid + '/'));
    for (let i = -1; i < p.parts.length; i++) {
      const q = pose(partView(p, i));
      assert.ok(Math.abs(q.lat) <= 90 && Math.abs(q.lon) <= 180 && q.d > 0 && q.tilt >= 0 && q.tilt < 90);
    }
  }
  const wall = list.find((p) => p.uid === 438);
  assert.equal(partView(wall, 1).lon, 119.792562);
  assert.equal(list.find((p) => p.uid === 483).model.id, 'kukulkan');
});
test('Blender symbols unpack at metre scale and use the intended site anchors', () => {
  for (const p of monuments.filter((p) => p.mesh)) {
    const b = readFileSync('assets/landmarks/' + p.id + '.tri');
    const g = unpackStone(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
    g.computeBoundingBox();
    assert.ok(g.attributes.position.count > 30000);
    assert.equal(g.attributes.position.count, g.attributes.color.count);
    assert.ok(g.boundingBox.min.y <= 0 && g.boundingBox.max.y >= 15 && g.boundingBox.max.y <= 31);
    assert.ok(g.boundingBox.max.x < p.pad);
    g.dispose();
  }
});
