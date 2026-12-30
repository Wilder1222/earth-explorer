import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {gunzipSync} from 'node:zlib';
import {readSubject} from '../src/engine/subjects.js';
import {heritageIndex} from '../src/engine/heritage.js';
const json = (path) => JSON.parse(readFileSync('assets/' + path + '.json', 'utf8'));
const {rows, palette} = json('subjects/index');
const pigments = palette.map((hex) => [...Buffer.from(hex, 'hex')]);
const data = json('heritage');
const sites = new Map(heritageIndex(data.rows).map((p) => [p.uid, p]));
const records = new Map(json('editions/index').records.map((r) => [r.id, r]));
test('Property IDs partition into existing monument models and 1247 site-local studies', () => {
  const existing = [...sites.values()].filter((p) => p.model).map((p) => p.uid);
  assert.equal(existing.length, 26);
  assert.equal(rows.length, 1247);
  assert.equal(new Set([...rows.map((r) => r.id), ...existing]).size, 1273);
  const hashes = new Set();
  const counts = {};
  for (const s of rows) {
    assert.ok(sites.has(s.id));
    const rec = records.get(s.id);
    const file = readFileSync('assets/subjects/' + s.id + '.gz');
    assert.equal(file.length, s.bytes);
    assert.equal(createHash('sha256').update(file).digest('hex'), s.sha256);
    const source = gunzipSync(file);
    hashes.add(createHash('sha256').update(source).digest('hex'));
    const raw = source.buffer.slice(source.byteOffset, source.byteOffset + source.byteLength);
    const part = readSubject(raw, {...rec, subject: s}, pigments);
    assert.ok(s.focus.every(Number.isFinite));
    assert.ok(Math.hypot(part.x, part.z) < rec.half * 0.94, s.id + ' outside its local area');
    assert.ok(s.skip.every((i) => i >= 0 && i < rec.rocks + rec.structures));
    assert.equal(!!part.grid, !!s.survey);
    const len = part.nf * 3;
    const block = {
      coords: new Float32Array(len * 3),
      rgb: new Uint8Array(len * 3),
      group: new Uint16Array(len),
      kind: new Uint8Array(len),
    };
    part.append(block, 42, 0);
    assert.ok(block.group.every((v) => v === 42) && block.coords.every(Number.isFinite));
    if (s.type === 'outline') assert.ok(s.replaceBase === s.primary && s.primary < rec.structures);
    if (s.type === 'scan') assert.ok(s.survey && s.samples > 0 && s.survey.pitch === 0.5);
    counts[s.type] = (counts[s.type] || 0) + 1;
  }
  assert.equal(hashes.size, 1247);
  assert.deepEqual(counts, {outline: 779, terrain: 393, coast: 24, carved: 8, scan: 43});
});
test('Corrupt or truncated subject packets are refused', () => {
  const s = rows[0],
    r = {...records.get(s.id), subject: s};
  assert.throws(() => readSubject(new ArrayBuffer(16), r, pigments), /Invalid subject/);
});
