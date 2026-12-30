import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

import {build as viteBuild} from 'vite';
import {setTimeout as delay} from 'node:timers/promises';

const root = fileURLToPath(new URL('../', import.meta.url));
const src = path.join(root, 'src');
const dist = path.join(root, 'dist');
const modes = ['web'];
assert.equal(process.argv[2], 'web', 'This release targets Web only');
const groups = {
  core: ['countries.bin', 'countries.json', 'geography.json'],
  planet: ['world-color.jpg', 'world-surface.png'],
  alps: ['alps-height.i16', 'alps-cover.u8'],
  surface: ['lookdev.json', 'canopy-atlas.png', 'rock-grain.jpg'],
  landmark: ['colosseum.mesh', 'aiguille-station.mesh', 'aiguille-granite.mesh'],
};
const geoDir = path.join(root, 'assets/geography');
const geo = JSON.parse(await fs.readFile(path.join(geoDir, 'geography.json'), 'utf8'));
const lookDir = path.join(root, 'assets/lookdev');
const look = JSON.parse(await fs.readFile(path.join(lookDir, 'lookdev.json'), 'utf8'));
const landmarksDir = path.join(root, 'assets/landmarks');
const landmarks = JSON.parse(await fs.readFile(path.join(landmarksDir, 'landmarks.json'), 'utf8'));
const atlasDir = path.join(root, 'assets/atlas');
const atlas = JSON.parse(await fs.readFile(path.join(atlasDir, 'atlas.json'), 'utf8'));
groups.orbit = ['atlas.json', 'clouds.r8.gz', 'night.jpg', 'orbit.i16.gz'];
const manifest = {schemaVersion: 1, assetVersion: 'continuous-1', assets: {}};
const payloads = new Map();
for (const [pack, assets] of Object.entries(groups)) {
  for (const name of assets) {
    const country = name.startsWith('countries.');
    const art = name === 'lookdev.json' || Object.hasOwn(look.files, name);
    const landmark = Object.hasOwn(landmarks.files, name);

    const orbit = name === 'atlas.json' || Object.hasOwn(atlas.files, name);
    const directory = orbit
      ? atlasDir
      : country
        ? path.join(root, 'assets')
        : landmark
          ? landmarksDir
          : art
            ? lookDir
            : geoDir;
    const data = await fs.readFile(path.join(directory, name));
    const sha256 = createHash('sha256').update(data).digest('hex');
    if (!country && name !== 'atlas.json' && name !== 'geography.json' && name !== 'lookdev.json') {
      const expected = (orbit ? atlas : landmark ? landmarks : art ? look : geo).files[name];
      assert.equal(expected?.sha256, sha256, `Asset checksum failed: ${name}`);
      assert.equal(expected?.bytes, data.length, `Asset bytes failed: ${name}`);
    }
    payloads.set(name, data);
    manifest.assets[name] = {
      file: name,
      group: pack,
      bytes: data.length,
      sha256,
      quality: country ? 'development-sample' : 'verified-source-derived',
      source: country
        ? 'Natural Earth low resolution fixture; version unverified'
        : orbit
          ? 'atlas.json'
          : landmark
            ? landmarks.source
            : art
              ? 'lookdev.json'
              : 'geography.json',
    };
  }
}

for (const [file, source] of [
  ['heritage.json', 'UNESCO whc001 · CC BY-SA 4.0'],
  ['badaling.json', '© OpenStreetMap contributors · ODbL 1.0'],
  ['landmarks/parthenon.tri', 'pipeline/heritage_models.py'],
  ['landmarks/kukulkan.tri', 'pipeline/heritage_models.py'],
]) {
  const name = path.basename(file);
  const bytes = await fs.readFile(path.join(root, 'assets', file));
  payloads.set(name, bytes);
  manifest.assets[name] = {
    file: name,
    bytes: bytes.length,
    sha256: createHash('sha256').update(bytes).digest('hex'),
    source,
  };
}

const streamDir = path.join(root, 'assets/stream');
const previewFiles = [
  'tiles.json',
  'alpine-ink.rgb.gz',
  'river-ink.u8.gz',
  'blocks.i16.gz',
  'trees.json.gz',
  'arve.rgba.gz',
  'seine.u8.gz',
  'himalaya.i16.gz',
  ...JSON.parse(await fs.readFile(path.join(streamDir, 'tiles.json'), 'utf8')),
];
for (const name of previewFiles) {
  assert.equal(path.basename(name), name);
  const data = await fs.readFile(path.join(streamDir, name));
  manifest.assets[name] = {
    file: 'stream/' + name,
    bytes: data.length,
    sha256: createHash('sha256').update(data).digest('hex'),
    source: 'LICENSE-NOTES.txt',
  };
}
const studioDir = path.join(root, 'assets/atelier');
const studio = JSON.parse(await fs.readFile(path.join(studioDir, 'index.json'), 'utf8'));
const studioFiles = ['index.json', 'credits.json', ...studio.rows.map((s) => s.id + '.gz')];
for (const name of studioFiles) {
  assert.equal(path.basename(name), name);
  const bytes = await fs.readFile(path.join(studioDir, name));
  const file = 'atelier/' + name,
    sha256 = createHash('sha256').update(bytes).digest('hex');
  manifest.assets[file] = {file, bytes: bytes.length, sha256, source: 'LICENSE-NOTES.txt'};
}
for (const row of studio.rows) assert.equal(row.sha256, manifest.assets['atelier/' + row.id + '.gz'].sha256);
const editionDir = path.join(root, 'assets/editions');
const subjectDir = path.join(root, 'assets/subjects');
const studies = JSON.parse(await fs.readFile(path.join(subjectDir, 'index.json'), 'utf8'));
const subjectFiles = ['index.json', ...studies.rows.map((s) => s.id + '.gz')];
for (const name of subjectFiles) {
  assert.equal(path.basename(name), name);
  const bytes = await fs.readFile(path.join(subjectDir, name));
  const file = 'subjects/' + name,
    sha256 = createHash('sha256').update(bytes).digest('hex');
  manifest.assets[file] = {file, bytes: bytes.length, sha256, source: 'LICENSE-NOTES.txt'};
}
for (const row of studies.rows)
  assert.equal(row.sha256, manifest.assets['subjects/' + row.id + '.gz'].sha256);
const catalog = JSON.parse(await fs.readFile(path.join(editionDir, 'index.json'), 'utf8'));
const sculptures = JSON.parse(await fs.readFile(path.join(editionDir, 'sculptures.json'), 'utf8'));
const editionFiles = [
  'index.json',
  'sculptures.json',
  'relief.json',
  'buildings.json.gz',
  ...catalog.records.map((o) => o.id + '.gz'),
  ...Object.keys(sculptures).map((id) => id + '.tri.gz'),
];
for (const name of editionFiles) {
  assert.equal(path.basename(name), name);
  const bytes = await fs.readFile(path.join(editionDir, name));
  const file = 'editions/' + name,
    sha256 = createHash('sha256').update(bytes).digest('hex');
  manifest.assets[file] = {file, bytes: bytes.length, sha256, source: 'LICENSE-NOTES.txt'};
}
for (const o of catalog.records) assert.equal(manifest.assets['editions/' + o.id + '.gz'].sha256, o.sha256);
const manifestTag = '<script src="./assets/manifest.js"></script>';
await fs.mkdir(dist, {recursive: true});
const staged = [];

async function removeBuildDir(target) {
  const resolved = path.resolve(target);
  assert.equal(path.dirname(resolved), dist, 'Build directory escaped dist');
  await fs.rm(resolved, {recursive: true, force: true, maxRetries: 4, retryDelay: 100});
}

async function moveBuildDir(from, to) {
  for (const folder of [from, to]) {
    assert.equal(path.dirname(path.resolve(folder)), dist, 'Build move escaped dist');
  }
  for (let attempt = 0; ; attempt++) {
    try {
      await fs.rename(from, to);
      return;
    } catch (error) {
      // On Windows a freshly closed bundle can still be held briefly by a filesystem scanner.
      if (attempt >= 12 || !['EPERM', 'EBUSY', 'EACCES'].includes(error.code)) throw error;
      await delay(Math.min(1100, 200 * (attempt + 1)));
    }
  }
}

try {
  for (const mode of modes) {
    const temp = await fs.mkdtemp(path.join(dist, '.build-'));
    staged.push({temp, mode});
    await viteBuild({
      root: src,
      configFile: false,
      base: './',
      publicDir: false,
      envDir: false,
      build: {outDir: temp, emptyOutDir: false, target: 'es2022'},
    });
    const htmlPath = path.join(temp, 'index.html');
    const html = await fs.readFile(htmlPath, 'utf8');
    assert(html.includes('<!--ASSET-MANIFEST-->'));
    await fs.writeFile(htmlPath, html.replace('<!--ASSET-MANIFEST-->', manifestTag));
    const assetsDir = path.join(temp, 'assets');
    await fs.mkdir(assetsDir, {recursive: true});
    await fs.mkdir(path.join(assetsDir, 'atelier'));
    for (const name of studioFiles)
      await fs.copyFile(path.join(studioDir, name), path.join(assetsDir, 'atelier', name));
    await fs.mkdir(path.join(assetsDir, 'editions'));
    await fs.mkdir(path.join(assetsDir, 'subjects'));
    for (const name of subjectFiles)
      await fs.copyFile(path.join(subjectDir, name), path.join(assetsDir, 'subjects', name));
    for (const name of editionFiles)
      await fs.copyFile(path.join(editionDir, name), path.join(assetsDir, 'editions', name));
    await fs.mkdir(path.join(assetsDir, 'stream'));
    for (const name of previewFiles)
      await fs.copyFile(path.join(streamDir, name), path.join(assetsDir, 'stream', name));
    for (const [name, data] of payloads) await fs.writeFile(path.join(assetsDir, name), data);
    await fs.writeFile(path.join(assetsDir, 'manifest.json'), JSON.stringify(manifest, null, 2));
    await fs.writeFile(
      path.join(assetsDir, 'manifest.js'),
      'globalThis.PlanetManifest=' + JSON.stringify(manifest) + ';',
    );
    await fs.copyFile(path.join(root, 'assets/LICENSE-NOTES.txt'), path.join(assetsDir, 'LICENSE-NOTES.txt'));
    await fs.copyFile(
      path.join(root, 'node_modules/three/LICENSE'),
      path.join(assetsDir, 'THREE-LICENSE.txt'),
    );
    const dependencies = [
      '@mapbox/vector-tile',
      '@mapbox/point-geometry',
      'earcut',
      'pbf',
      'protocol-buffers-schema',
    ];
    const notices = await Promise.all(
      dependencies.map(async (name) => {
        const dir = path.join(root, 'node_modules', name);
        const {version} = JSON.parse(await fs.readFile(path.join(dir, 'package.json'), 'utf8'));
        const license = name === '@mapbox/vector-tile' ? 'LICENSE.txt' : 'LICENSE';
        return name + ' ' + version + '\n' + (await fs.readFile(path.join(dir, license), 'utf8'));
      }),
    );
    await fs.writeFile(path.join(assetsDir, 'VECTOR-LICENSES.txt'), notices.join('\n\n'));
    await fs.copyFile(path.join(root, 'README.md'), path.join(temp, 'README.md'));
  }
  for (const {temp, mode} of staged) {
    const output = path.join(dist, mode);
    const backup = path.join(dist, path.basename(temp) + '-old');
    let saved = false;
    try {
      await moveBuildDir(output, backup);
      saved = true;
    } catch (error) {
      if (error.code !== 'ENOENT') throw error;
    }
    try {
      await moveBuildDir(temp, output);
    } catch (error) {
      if (saved) await moveBuildDir(backup, output);
      throw error;
    }
    if (saved) await removeBuildDir(backup);
    console.log(`Built ${mode}: ${output}`);
  }
} finally {
  for (const {temp} of staged) await removeBuildDir(temp);
}
