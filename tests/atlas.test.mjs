import test from 'node:test';
import assert from 'node:assert/strict';
import {gunzipSync} from 'node:zlib';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {fieldSampler, localWindow} from '../src/engine/region.js';
import {localize} from '../src/interface.js';
import catalog from '../assets/atlas/atlas.json' with {type: 'json'};
import sites from '../src/atlas.json' with {type: 'json'};
import countries from '../assets/countries.json' with {type: 'json'};

test('all orbital artifacts and regional data match signed-off sizes and hashes', () => {
  for (const [name, item] of Object.entries(catalog.files)) {
    const bytes = readFileSync('assets/atlas/' + name);
    assert.equal(createHash('sha256').update(bytes).digest('hex'), item.sha256);
    assert.equal(bytes.length, item.bytes);
    if (name.endsWith('.gz')) {
      const unpacked = gunzipSync(bytes);
      assert.equal(unpacked.length, item.shape[0] * item.shape[1] * (item.dtype === '<i2' ? 2 : 1));
    }
  }
});

test('regional readings stay inside their actual source elevations', () => {
  assert.equal(sites.length, 11);
  for (const {id, lon, lat} of sites) {
    if (id === 'alps' || id === 'arve') continue;
    const info = catalog.regions[id];
    const [w, s, e, n] = info.bounds;
    assert.ok(lon > w && lon < e && lat > s && lat < n);
    const raw = gunzipSync(readFileSync('assets/atlas/' + id + '.i16.gz'));
    const field = new Int16Array(raw.buffer, raw.byteOffset, raw.length / 2);
    const at = fieldSampler(field, info);
    assert.equal(at(0, 0), field[0]);
    assert.equal(at(1, 1), field.at(-1));
    const z = at((lon - w) / (e - w), (n - lat) / (n - s));
    assert.ok(z >= info.min && z <= info.max);
    if (id === 'everest') assert.ok(z > 8400 && z < 8900);
    if (id === 'mariana') assert.ok(z < -8500);
  }
});

test('custom windows wrap longitudes and bound latitude, including poles', () => {
  for (const [lon, lat] of [
    [179.9, 0],
    [-179.9, 70],
    [0, -90],
    [0, 90],
  ]) {
    const {info, field} = localWindow({lon, lat}, (x, y) => {
      if (x < -180 || x >= 180 || y < -90 || y > 90) throw Error('out of range');
      return y * 100;
    });
    assert.ok(info.bounds[1] <= lat && lat <= info.bounds[3]);
    assert.equal(field.length, info.width * info.height);
    assert.ok(field[0] > field.at(-1));
  }
});

test('country names remain searchable by local name and source name', () => {
  localize(countries.countries);
  for (const [key, value] of Object.entries({
    China: '中国',
    Canada: '加拿大',
    Japan: '日本',
    France: '法国',
    India: '印度',
    Iceland: '冰岛',
    Brazil: '巴西',
  })) {
    assert.equal(countries.countries.find((c) => c.sourceName === key).name, value);
  }
});
