/** Reproducible production steps. All unregistered reconstructions stay in the private review set. */
import {spawnSync} from 'node:child_process';
import {existsSync, readFileSync, readdirSync, mkdirSync} from 'node:fs';
import {delimiter, join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
process.chdir(fileURLToPath(new URL('../', import.meta.url)));
const [mode = 'check', ...ids] = process.argv.slice(2);
const dest = 'data/raw/subject';
const blender =
  process.env.BLENDER_BIN ||
  (existsSync('D:/software/blender/blender.exe') ? 'D:/software/blender/blender.exe' : 'blender');
const python = process.env.PYTHON_BIN || 'python';
const env = {
  ...process.env,
  PYTHONUTF8: '1',
  PYTHONPATH: ['data/.libs/subject', 'data/.libs', process.env.PYTHONPATH].filter(Boolean).join(delimiter),
};
const run = (bin, ...args) => {
  const result = spawnSync(bin, args, {env, windowsHide: true, stdio: 'inherit'});
  if (result.error) throw result.error;
  if (result.status === 75) {
    console.warn('Source busy. Cached results kept. Check Retry-After before resuming.');
    process.exit(75);
  }
  if (result.status !== 0) throw Error('Failed: ' + [bin, ...args].join(' '));
};
const py = (name, selected = []) =>
  run(python, '-X', 'utf8', 'pipeline/subject/' + name + '.py', ...selected);
const scene = (name) =>
  run(
    blender,
    '--background',
    '--factory-startup',
    '--python-exit-code',
    '1',
    '-P',
    'pipeline/' + name + '.py',
  );
const verify = () => run(process.execPath, '--test', 'tests/subjects.test.mjs');
const read = (path) => JSON.parse(readFileSync(path, 'utf8'));
mkdirSync('reports/subject', {recursive: true});
if (!ids.every((s) => /^[1-9]\d*$/.test(s))) throw Error('Expected numeric property IDs');
if (mode === 'inventory') py('views', ids);
else if (mode === 'survey') py('survey');
else if (mode === 'acquire' || mode === 'reconstruct') {
  const selected = ids.length
    ? ids
    : readdirSync(join(dest, 'geotags'))
        .filter((f) => /^\d+\.json\.gz$/.test(f))
        .map((f) => f.split('.')[0]);
  if (!selected.length) throw Error('No photo inventory. Run inventory first.');
  if (mode === 'acquire') py('photos', selected);
  for (const id of selected) {
    if (!existsSync(join(dest, 'photos', id))) continue;
    py('align', [id]);
    const n = readdirSync(join(dest, 'photos', id)).filter((f) => f.endsWith('.jpg')).length;
    if (!existsSync(join(dest, 'align', id, String(n), 'fusion.json'))) py('fusion', [id]);
  }
  py('studies');
  if (Object.keys(read('reports/subject/multiview.json')).length) scene('subject/clouds');
  py('atlas');
} else if (mode === 'atlas') py('atlas');
else if (mode === 'rebuild') {
  const manifest = 'models/heritage/index.json';
  if (existsSync(manifest))
    for (const project of read(manifest)) {
      const file = join('models/heritage', project.file);
      if (
        existsSync(file) &&
        createHash('sha256').update(readFileSync(file)).digest('hex') !== project.sha256
      )
        throw Error('Local edits detected. Preserve this file before rebuilding: ' + file);
    }
  if (!ids.length) py('estimate');
  py('make', ids);
  py('bake', ids);
  verify();
  scene('atelier/library');
  scene('atelier/verify');
  py('atlas');
} else if (mode === 'check') verify();
else throw Error('Expected inventory, acquire, reconstruct, survey, rebuild, check or atlas.');
