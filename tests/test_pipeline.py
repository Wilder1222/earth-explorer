import sys,tempfile,unittest,json,hashlib
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pipeline'))
from prepare_dem import produce
from build_release_assets import sample_global
class PipelineTest(unittest.TestCase):
 def test_fixture(self):
  with tempfile.TemporaryDirectory() as tmp:
   a=Path(tmp)/'a';b=Path(tmp)/'b';m=produce(None,a,64,32,True);n=produce(None,b,64,32,True)
   self.assertEqual(m,n);self.assertTrue(m['synthetic']);self.assertFalse(m['publicationAllowed'])
   for f,v in m['files'].items():self.assertEqual(hashlib.sha256((a/f).read_bytes()).hexdigest(),v['sha256'])
   h=np.fromfile(a/'height.f32',dtype='<f4');land=np.fromfile(a/'land.u8',dtype='u1');sdf=np.fromfile(a/'coast-pixels.f32',dtype='<f4');self.assertTrue(np.array_equal(land,h>0));self.assertTrue(np.array_equal(land,sdf>0))
 def test_reproject_real_input_path(self):
  # A generated GeoTIFF exercises the real file ingestion path; values are still synthetic.
  import rasterio
  from rasterio.transform import from_bounds
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'input.tif';a=np.tile(np.linspace(-1000,1000,64,dtype=np.float32),(32,1))
   with rasterio.open(p,'w',driver='GTiff',width=64,height=32,count=1,dtype='float32',crs='EPSG:4326',transform=from_bounds(-180,-90,180,90,64,32)) as ds:ds.write(a,1)
   m=produce(p,Path(tmp)/'out',64,32);self.assertIsNotNone(m['sourceSha256']);self.assertFalse(m['publicationAllowed']);self.assertTrue(np.allclose(np.fromfile(Path(tmp)/'out/height.f32',dtype='<f4').reshape(32,64),a))

 def test_released_global_controls_and_seams(self):
  assets = Path(__file__).resolve().parents[1] / 'assets/geography'
  geo = json.loads((assets / 'geography.json').read_text(encoding='utf-8'))
  world = geo['world']
  a = np.fromfile(assets / 'world-height.i16', dtype='<i2').reshape(world['height'], world['width'])
  for place, expected in world['controls'].items():
   with self.subTest(place=place):
    self.assertLessEqual(abs(sample_global(a, expected['lon'], expected['lat']) - expected['meters']), 1)
  for latitude in (-89.999, -40, 0, 25, 70, 89.999):
   self.assertEqual(sample_global(a, -180, latitude), sample_global(a, 180, latitude))
  self.assertTrue(np.isfinite([sample_global(a, 0, -90), sample_global(a, 0, 90)]).all())
  self.assertLess(sample_global(a, -29, 0), -1000)
  self.assertGreater(sample_global(a, 87, 29), 3000)

 def test_alps_preserves_source_values_beneath_visual_lake_surface(self):
  from PIL import Image
  assets = Path(__file__).resolve().parents[1] / 'assets/geography'
  geo = json.loads((assets / 'geography.json').read_text(encoding='utf-8'))['alps']
  raw, visual = np.fromfile(assets / 'alps-height.i16', dtype='<i2').reshape(2, geo['height'], geo['width'])
  with Image.open(assets / 'alps-lakes.png') as image:
   lakes = np.asarray(image) > 0
  self.assertEqual(np.count_nonzero(lakes), geo['lakePixels'])
  np.testing.assert_array_equal(raw[~lakes], visual[~lakes])
  self.assertNotEqual(np.count_nonzero(raw[lakes] != visual[lakes]), 0)
  self.assertGreater(raw.max(), 4300)
  cover = np.fromfile(assets / 'alps-cover.u8', dtype='u1').reshape(raw.shape)
  self.assertEqual(np.count_nonzero(cover == 10), geo['forestPixels'])
  self.assertTrue(np.all(cover[lakes] == 80))

 def test_scattered_forest_and_cloud_models(self):
  assets = Path(__file__).resolve().parents[1] / 'assets/geography'
  world = json.loads((assets / 'geography.json').read_text(encoding='utf-8'))['world']
  elevation = np.fromfile(assets / 'world-height.i16', dtype='<i2').reshape(world['height'], world['width'])
  trees = np.fromfile(assets / 'world-forest.f32', dtype='<f4').reshape(-1, 5)
  self.assertEqual(len(trees), world['forestClusters'])
  self.assertTrue(all(sample_global(elevation, lon, lat) > 0 for lon, lat, *_ in trees))
  for index, model in enumerate(world['cumulus']):
   path = assets / f'cumulus-{index}.mesh'
   points, faces = np.fromfile(path, dtype='<u4', count=2)
   self.assertEqual((points, faces), (model['vertices'], model['triangles']))
   self.assertEqual(path.stat().st_size, 8 + int(points) * 16 + int(faces) * 12)
   indices = np.fromfile(path, dtype='<u4', offset=8 + int(points) * 16)
   self.assertLess(indices.max(), points)

if __name__=='__main__':unittest.main()
