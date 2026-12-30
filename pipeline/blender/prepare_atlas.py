"""Cache a full-resolution European ETOPO window for the regional relief globe."""
from pathlib import Path
from contextlib import ExitStack
from hashlib import sha256
from urllib.request import urlopen

import numpy as np
import rasterio
from rasterio.merge import merge
from rasterio.transform import array_bounds
from PIL import Image, ImageDraw
import shapefile


def waters(raw,bounds,shape):
    checks={"ne_10m_rivers_lake_centerlines":"ded71b01870855ccfe19b51f2ec14c9bb48fae23c0e9f3c11974d426433b5c38",
            "ne_10m_lakes":"0803a06f9c3cb4671d89b68c48b142aad9366ba40f665245e12a913fbc61722a"}
    w,s,e,n=bounds; h,width=shape
    mask=Image.new('L',(width,h),0)
    draw=ImageDraw.Draw(mask)
    for name,digest in checks.items():
        path=raw/(name+'.zip')
        if not path.exists():
            with urlopen('https://naturalearth.s3.amazonaws.com/10m_physical/'+path.name,timeout=45) as response:
                contents=response.read()
            if sha256(contents).hexdigest()!=digest:
                raise ValueError('Unexpected Natural Earth archive: '+path.name)
            path.write_bytes(contents)
        if sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError('Natural Earth source hash mismatch: '+path.name)
        with shapefile.Reader(str(path),encoding='utf-8') as shapes:
            for item in shapes.iterShapeRecords(bbox=bounds):
                rank=item.record['scalerank']
                if rank>6:
                    continue
                geo=item.shape
                stops=list(geo.parts)+[len(geo.points)]
                for a,b in zip(stops,stops[1:]):
                    points=[((lon-w)/(e-w)*width,(n-lat)/(n-s)*h) for lon,lat in geo.points[a:b]]
                    if len(points)<2: continue
                    if name.endswith('lakes'):
                        draw.polygon(points,fill=255)
                    else:
                        draw.line(points,fill=197,width=max(3,10-rank))
    return np.asarray(mask)
from rasterio.windows import from_bounds


def main():
    root = Path(__file__).resolve().parents[2]
    output = root / "data/raw/atlas-europe.npz"
    with rasterio.open(root / "data/raw/etopo-global.tif") as grid:
        window = from_bounds(-36, 20, 63, 81, grid.transform).round_offsets().round_lengths()
        heights = grid.read(1, window=window)
        bounds = grid.window_bounds(window)
    with Image.open(root/"data/raw/blue-marble.jpg") as img:
        cover=np.asarray(img.convert('RGB').resize((2700,1350),Image.Resampling.LANCZOS))
    np.savez_compressed(output,elevation=heights.astype("<i2"),bounds=bounds,
                        water=waters(root/"data/raw",bounds,heights.shape),satellite=cover)
    print(output, heights.shape)
    with ExitStack() as opened:
        tiles=[opened.enter_context(rasterio.open(p)) for p in sorted((root/"data/raw").glob("copdem-*.tif"))]
        dem,affine=merge(tiles,bounds=(6.58,45.68,7.24,46.08),res=(1/3600,1/3600))
    path=root/"data/raw/atlas-massif.npz"
    np.savez_compressed(path,elevation=dem[0].round().astype("<i2"),bounds=array_bounds(*dem.shape[1:],affine))
    print(path,dem.shape)


if __name__ == "__main__":
    main()
