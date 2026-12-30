// Decode only the geometry within a small EUS working radius. Full PMTiles data stays in the build cache.
import {VectorTile, classifyRings} from '@mapbox/vector-tile';
import {PbfReader} from 'pbf';
import {existsSync, readFileSync, writeFileSync, mkdirSync} from 'node:fs';
const root = 'data/raw/batch/';
mkdirSync(root + 'footprints', {recursive: true});
const sites = JSON.parse(readFileSync(root + 'sites.json', 'utf8'));
const keys = [
  'id',
  'height',
  'min_height',
  'min_floor',
  'num_floors',
  'roof_shape',
  'roof_height',
  'roof_material',
  'roof_color',
  'facade_material',
  'facade_color',
  'class',
  'subtype',
  '@name',
  '@geometry_source',
  'building_id',
];
let total = 0,
  skips = 0;
for (const site of sites) {
  const {uid, lat, lon, cat} = site;
  const target = root + 'footprints/' + uid + '.json';
  if (existsSync(target)) continue;
  const side = (40030173.6 * Math.cos((lat * Math.PI) / 180)) / 16384;
  const a = ((lon + 180) / 360) * 16384,
    b = (0.5 - Math.asinh(Math.tan((lat * Math.PI) / 180)) / (2 * Math.PI)) * 16384;
  const r = cat === 'C' ? 310 : 150;
  const collection = [];
  let missing = false;
  for (let x = Math.floor(a - r / side); x <= Math.floor(a + r / side); x++)
    for (let y = Math.floor(b - r / side); y <= Math.floor(b + r / side); y++) {
      const f = root + 'map/14-' + x + '-' + y;
      if (!existsSync(f)) {
        missing = true;
        continue;
      }
      const bytes = readFileSync(f);
      if (!bytes.length) continue;
      const t = new VectorTile(new PbfReader(bytes));
      for (const layer of Object.values(t.layers)) {
        for (let i = 0; i < layer.length; i++) {
          const feature = layer.feature(i),
            p = feature.properties;
          if (feature.type !== 3 || p.is_underground || p.class === 'roof') continue;
          const box = feature.bbox();
          const X = (u) => (x + u / feature.extent - a) * side,
            Y = (v) => (y + v / feature.extent - b) * side;
          if (X(box[0]) > r || X(box[2]) < -r || Y(box[1]) > r || Y(box[3]) < -r) continue;
          const attrs = Object.fromEntries(keys.filter((k) => k in p).map((k) => [k, p[k]]));
          for (const polygon of classifyRings(feature.loadGeometry())) {
            const coords = polygon.map((ring) =>
              ring.map((pt) => [+X(pt.x).toFixed(2), +Y(pt.y).toFixed(2)]),
            );
            collection.push([attrs, coords]);
          }
        }
      }
    }
  if (missing) {
    skips++;
    continue;
  }
  writeFileSync(target, JSON.stringify(collection));
  total += collection.length;
  if (uid % 100 === 0) console.log(uid, total);
}
console.log({total, skips});
