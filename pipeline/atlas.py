"""Geographic fields for the orbital shader and the regional relief exhibits."""
from pathlib import Path
from tempfile import TemporaryDirectory, NamedTemporaryFile
import json, subprocess, math, gzip
import numpy as np
import rasterio
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling
from fetch_sources import ROOT, RAW, sha256, check_source

CONFIG = json.loads((ROOT / 'pipeline/config/atlas.json').read_text('utf8'))
ATLAS = json.loads((ROOT / 'src/atlas.json').read_text('utf8'))


def checked(name):
    record = CONFIG[name]
    path = RAW / name
    if not path.exists():
        with NamedTemporaryFile(dir=RAW, delete=False) as temp:
            staged = Path(temp.name)
        try:
            subprocess.run(['curl', '-fsSL', '--retry', '2', '-o', str(staged),
                            record.get('mirror', record['url'])], check=True)
            if sha256(staged) != record['sha256']:
                raise ValueError(name)
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)
    if sha256(path) != record['sha256']:
        raise ValueError('Changed source: ' + name)
    return path


def regional(site, etopo, copernicus):
    local = site['id'] == 'everest'
    lon, lat = site['lon'], site['lat']
    dx = site['span']
    dy = round(dx * math.cos(math.radians(lat)) * .76, 6)
    bounds = [lon-dx/2, lat-dy/2, lon+dx/2, lat+dy/2]
    # Target sample spacing is never finer than the original source grid.
    density = 2400 if local else 60
    w, h = round(dx * density), round(dy * density)
    relief = np.full((h, w), np.nan, dtype='f4')
    for path in copernicus if local else [etopo]:
        with rasterio.open(path) as src:
            temp = np.empty_like(relief)
            reproject(rasterio.band(src, 1), temp, dst_transform=from_bounds(*bounds, w, h),
                      dst_crs='EPSG:4326', dst_nodata=np.nan, resampling=Resampling.bilinear)
            valid = np.isfinite(temp)
            relief[valid] = temp[valid]
    assert np.isfinite(relief).all() and relief.min() > -12000 and relief.max() < 8900
    if local:
        assert relief.max() > 8600
    return relief.round().astype('<i2'), dict(bounds=bounds, width=w, height=h,
        source='Copernicus DEM GLO-30' if local else 'ETOPO 2022 · 60″',
        min=int(round(relief.min())), max=int(round(relief.max())))


def main():
    dest = ROOT / 'assets/atlas'
    dest.mkdir(exist_ok=True)
    etopo = check_source('etopo-global.tif')
    paths = {name: checked(name) for name in CONFIG}
    copernicus = [p for n,p in paths.items() if 'E08' in n or n == 'everest.tif']
    record = dict(schemaVersion=1, generator='pipeline/atlas.py v1', sources=CONFIG,
                  geographySource='geography.json: etopo-global.tif', regions={}, files={})
    with TemporaryDirectory(dir=dest) as tmp:
        def pack(name, data):
            path = Path(tmp) / name
            path.write_bytes(gzip.compress(data.tobytes(), compresslevel=5, mtime=0))
            record['files'][name] = dict(sha256=sha256(path), bytes=path.stat().st_size,
                                         shape=list(data.shape), dtype=data.dtype.str)
        with rasterio.open(paths['cloud_combined_8192.tif']) as cloud:
            pack('clouds.r8.gz', cloud.read(1, out_shape=(2048,4096), resampling=Resampling.average))
        with rasterio.open(etopo) as globe:
            field = globe.read(1, out_shape=(2160,4320), resampling=Resampling.average)
            pack('orbit.i16.gz', field.round().astype('<i2'))
        for site in ATLAS:
            if site['id'] in ('alps','arve'):
                continue
            if site['id']=='everest': site={**site,'lon':86.925,'lat':27.988}
            samples, meta = regional(site, etopo, copernicus)
            record['regions'][site['id']] = meta
            pack(site['id'] + '.i16.gz', samples)
        night = 'BlackMarble_2016_01deg_gray.jpg'
        path = Path(tmp) / 'night.jpg'
        path.write_bytes(paths[night].read_bytes())
        record['files'][path.name] = dict(sha256=sha256(path), bytes=path.stat().st_size)
        for filename in record['files']:
            (Path(tmp) / filename).replace(dest / filename)
        metadata = Path(tmp) / 'atlas.json'
        metadata.write_text(json.dumps(record, indent=2) + '\n', encoding='utf8')
        metadata.replace(dest / metadata.name)
    print(json.dumps(record['regions'], indent=2))


if __name__ == '__main__':
    main()
