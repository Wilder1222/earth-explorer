import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';
import {createHash} from 'node:crypto';
import {Scene, Vector3} from 'three';
import {heritageIndex} from '../src/engine/heritage.js';
import {readEdition, createEditions} from '../src/engine/editions.js';
import {sculptures} from '../src/engine/world-sites.js';
import {studioMesh} from '../src/engine/atelier.js';
import {unpackStone} from '../src/engine/monuments.js';

const folder = 'assets/editions/';
const json = (f) => JSON.parse(readFileSync(folder + f + '.json', 'utf8'));
const {records, colors} = json('index');
const palette = colors.map((hex) => [...Buffer.from(hex, 'hex')]);
const bytes = (b) => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength);
const load = (id) => readFileSync(folder + id + '.gz');
const data = JSON.parse(readFileSync('assets/heritage.json', 'utf8'));
const heritage = heritageIndex(data.rows);

test('All 1,273 properties load unique Blender payloads at the recommended coordinates', () => {
  const index = new Map(heritage.map((p) => [p.uid, p]));
  assert.equal(index.size, 1273);
  assert.equal(new Set(records.map((p) => p.sha256)).size, 1273);
  const {
    rows,
    references,
    palette: studioPaint,
  } = JSON.parse(readFileSync('assets/atelier/index.json', 'utf8'));
  const {sources} = JSON.parse(readFileSync('assets/atelier/credits.json', 'utf8'));
  const detail = new Map(rows.map((q) => [q.id, q]));
  assert.equal(detail.size, 1273);
  assert.equal(new Set(rows.map((q) => q.sha256)).size, 1273);
  const materials = studioPaint.map((hex) => [...Buffer.from(hex, 'hex')]);
  for (const [id, photo] of Object.entries(references)) {
    assert.equal(sources[id].url, photo.url);
    assert.ok(photo.url.startsWith('https://commons.wikimedia.org/wiki/File:'));
    assert.ok(photo.license && (!photo.license.startsWith('CC BY') || photo.author));
  }
  const totals = {triangles: 0, structures: 0, rocks: 0, elevated: 0, roofs: 0};
  for (const r of records) {
    const p = index.get(r.id);
    assert.ok(p);
    assert.deepEqual([p.lon, p.lat], [r.x, r.y]);
    index.delete(r.id);
    const payload = load(r.id);
    assert.equal(payload.byteLength, r.bytes);
    assert.equal(createHash('sha256').update(payload).digest('hex'), r.sha256);
    const studio = detail.get(r.id);
    const raw = readFileSync('assets/atelier/' + r.id + '.gz');
    assert.equal(createHash('sha256').update(raw).digest('hex'), studio.sha256);
    const item = {...r, studio, photo: references[studio.paint]};
    if (studio.paint) assert.ok(item.photo);
    const art = studioMesh(bytes(gunzipSync(raw)), item, materials);
    assert.ok(art.nf > 0 && art.nf >= studio.facetris);
    assert.equal(art.dressed.size, studio.facades);
    assert.equal(art.cover.length, studio.cells ** 2);
    const page = readEdition(bytes(gunzipSync(payload)), item, palette, art);
    assert.ok(page.group.every((p) => p < page.groups.length));
    assert.equal(page.coarse, r.coarse + studio.faces - studio.facetris);
    assert.equal(page.grid.length, r.n * r.n);
    assert.ok(Math.max(...page.grid) > Math.min(...page.grid));
    assert.ok(page.geo.attributes.position.array.every(Number.isFinite));
    assert.equal(page.groups.length, r.structures + r.rocks + art.groups.length);
    assert.equal(page.geo.attributes.position.count, (r.triangles + art.nf) * 3);
    assert.ok(r.coarse <= r.triangles && r.elevated <= r.structures && r.roofs <= r.structures);
    assert.ok(page.groups.every((g) => Number.isFinite(g.lon) && Number.isFinite(g.lat)));
    for (const k of Object.keys(totals)) totals[k] += r[k];
    page.geo.dispose();
    page.texture.dispose();
  }
  assert.equal(index.size, 0);
  assert.deepEqual(totals, {
    triangles: 7341437,
    structures: 120110,
    rocks: 59758,
    elevated: 27715,
    roofs: 9636,
  });
});

test('The 60 independent silhouettes resolve their identifiers, dimensions and heritage associations', () => {
  const manifest = json('sculptures');
  assert.equal(sculptures.length, 60);
  const unique = new Set();
  for (const p of sculptures) {
    const r = manifest[p.id];
    assert.equal(r.uid, p.uidKey);
    if (p.uidKey) assert.equal(heritage.find((v) => v.uid === p.uidKey).model.id, p.id);
    const src = load(p.id + '.tri');
    assert.equal(src.length, r.bytes);
    unique.add(createHash('sha256').update(src).digest('hex'));
    const geom = unpackStone(bytes(gunzipSync(src)), 32);
    geom.computeBoundingBox();
    assert.equal(geom.attributes.position.count, r.triangles * 3);
    assert.ok(Math.abs(geom.boundingBox.max.y - r.height) < 0.032, p.id);
    assert.ok(geom.boundingBox.min.y <= 0, p.id);
    geom.dispose();
  }
  assert.equal(unique.size, 60);
});

test('Free navigation reuses the current scene, bounds its cache and releases geometry on exit', async () => {
  const scene = new Scene(),
    src = {
      loadJSON: (key) => JSON.parse(readFileSync('assets/' + key, 'utf8')),
      loadBinary: (key) => bytes(readFileSync('assets/' + key)),
      release() {},
    };
  let resolve;
  const fields = {sample: () => 100};
  const editions = await createEditions(scene, src, fields, {value: new Vector3()}, () => resolve?.());
  let t = 0;
  for (const uid of [439, 547, 75, 233, 404, 395, 1625, 668]) {
    const r = editions.catalog.get(uid),
      s = {lon: r.x, lat: r.y, style: 'mini', d: 234};
    const frame = () => {
      const info = {revision: 0, heightRevision: 0};
      editions.prepare(s, (t += 100), null, info);
      editions.update(s, 1, info);
      return info;
    };
    await new Promise((ok) => {
      resolve = ok;
      frame();
    });
    let info;
    for (let i = 0; i < 16; i++) info = frame();
    assert.equal(info.editionIdLoaded, uid);
    assert.equal(info.editionFade, 1);
    assert.ok(info.editionCache <= 5);
    assert.ok(scene.children.filter((m) => m.visible).length <= 1);
    assert.equal(editions.height(s.lon + 3, s.lat, -999), -999);
    const pixels = editions.uniforms.editionDem.value.image.data;
    const side = editions.uniforms.editionDem.value.image.width;
    const j = (side * side - 1) * 2;
    const center = (pixels[j] * 256 + pixels[j + 1] - 32768) / 4;
    assert.ok(Math.abs(editions.height(s.lon, s.lat, 0) - center) < 0.01);
  }
  editions.dispose();
  assert.equal(scene.children.length, 0);
});
