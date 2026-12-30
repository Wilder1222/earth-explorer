import {heritageIndex} from '../../src/engine/heritage.js';
import source from '../../assets/heritage.json' with {type: 'json'};
import {mkdirSync, existsSync, readFileSync, writeFileSync, unlinkSync} from 'node:fs';
mkdirSync('data/raw/batch', {recursive: true});
const list = heritageIndex(source.rows).map(({uid, name, en, lon, lat, cat, pose}) => ({
  uid,
  name,
  en,
  lon,
  lat,
  cat,
  d: pose[0],
  iso: source.rows.find((r) => r[0] === uid)[5][0],
}));
for (const s of list) {
  const dir = 'data/raw/batch/',
    file = dir + 'ready/' + s.uid + '.json';
  if (existsSync(file)) {
    const {lon, lat} = JSON.parse(readFileSync(file, 'utf8'));
    if (lon !== s.lon || lat !== s.lat)
      for (const name of [
        'ready/' + s.uid + '.height',
        'footprints/' + s.uid + '.json',
        'ready/' + s.uid + '.json',
      ])
        if (existsSync(dir + name)) unlinkSync(dir + name);
  }
}
writeFileSync('data/raw/batch/sites.json', JSON.stringify(list));
