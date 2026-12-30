/** Rebuild the full heritage set from sources. A normal web build only copies the processed data. */
import {spawnSync} from 'node:child_process';
import {existsSync, readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
const root = fileURLToPath(new URL('../', import.meta.url));
process.chdir(root);
const blender = process.env.BLENDER_BIN || 'blender';
const python = process.env.PYTHON_BIN || 'python';
const run = (exe, ...args) => {
  const result = spawnSync(exe, args, {cwd: root, stdio: 'inherit', windowsHide: true});
  if (result.error) throw result.error;
  if (result.status !== 0) throw Error([exe, ...args].join(' ') + ' failed');
};
const py = (name) => run(python, '-X', 'utf8', 'pipeline/catalog/' + name + '.py');
const scene = (name, extra = []) =>
  run(
    blender,
    '--background',
    '--factory-startup',
    '--python-exit-code',
    '1',
    '-P',
    'pipeline/catalog/' + name + '.py',
    ...extra,
  );
const atelier = () => {
  for (const step of [
    'sources',
    'commons',
    'additional',
    'subjects',
    'alternates',
    'measure',
    'land',
    'registry',
  ])
    run(
      python,
      '-X',
      'utf8',
      'pipeline/atelier/' + step + '.py',
      ...(step === 'subjects' ? ['--images'] : []),
    );
  scene('sculpt');
  scene('../atelier/studio');
  run(process.execPath, 'scripts/build-subjects.mjs', 'rebuild');
  run(process.execPath, '--test', 'tests/editions.test.mjs');
};
const args = process.argv.slice(2);
if (args[0] === 'atelier') atelier();
else if (args[0] === 'library') scene('../atelier/library');
else if (args[0] === 'sculpt') scene('sculpt');
else if (args[0] === 'select') {
  const ids = new Set(
    JSON.parse(readFileSync('assets/editions/index.json')).records.map((o) => String(o.id)),
  );
  if (
    args.length < 2 ||
    !args.slice(1).every((id) => ids.has(id) && existsSync('data/raw/batch/ready/' + id + '.json'))
  )
    throw Error('Supply valid, already prepared UNESCO ids.');
  scene('bake', ['--', ...args.slice(1)]);
  scene('../atelier/studio', ['--', ...args.slice(1)]);
} else {
  if (args.length) throw Error('Use no arguments, atelier, library, sculpt, or select ID ...');
  if (!existsSync('data/raw/etopo-global.tif'))
    throw Error('Missing ETOPO 2022 source. See docs/10-editions.md.');
  run(blender, '--version');
  run(process.execPath, 'pipeline/catalog/targets.mjs');
  py('collect');
  const failures = JSON.parse(readFileSync('data/raw/batch/failures.json'));
  if (failures.length) throw Error('Incomplete tile set, retry the cached build. Missing ' + failures.length);
  run(process.execPath, 'pipeline/catalog/decode.mjs');
  py('prepare');
  py('attribution');
  scene('bake');
  py('relief');
  atelier();
}
