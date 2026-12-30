"""Georeferenced close-range data, IGN BD TOPO, Copernicus GLO-30, ESA WorldCover.
After stream.py. Dependencies in addition to pipeline: shapely, mapbox-earcut.
"""
import json, gzip, math, sys
from pathlib import Path
sys.path.insert(0,'data/.libs')
from stream import raw,out,fetch,tile
import concurrent.futures
import rasterio as rio
from rasterio.transform import from_bounds
from rasterio.warp import reproject,Resampling
from rasterio.features import rasterize
import numpy as np
import mapbox_earcut as earcut
from scipy.ndimage import gaussian_filter, distance_transform_edt
from shapely.geometry import shape,box
from shapely.affinity import affine_transform

def save(name,matrix):
    (out/name).write_bytes(gzip.compress(matrix.tobytes(),mtime=0))

def render_city():
    data=json.loads((raw/'paris-batiment.json').read_text())
    pieces=[]
    # East/up/south, decimetre precision. Local wall UVs in metres.
    for n,f in enumerate(data):
        p=f['properties']
        h=p.get('hauteur') or (p.get('nombre_d_etages') or 3)*3.2
        if h<1.5 or h>150: continue
        for polygon in shape(f['geometry']).geoms:
            poly=affine_transform(polygon,[73158,0,0,-111195,-2.2945*73158,48.8583*111195]).simplify(.48)
            if poly.area<8 or poly.distance(box(-78,-78,78,78))<1: continue
            pos=[]
            ends=[]
            for ring in [poly.exterior,*poly.interiors]:
                coords=list(ring.coords)
                for a,b in zip(coords,coords[1:]):
                    x,z=a[:2]; xx,zz=b[:2]; length=math.hypot(xx-x,zz-z)
                    pos.append([x,z])
                    c=n%9
                    v0=(x,-1,z,0,c);v1=(xx,-1,zz,length,c)
                    v2=(xx,h,zz,length,c);v3=(x,h,z,0,c)
                    pieces.extend([v0,v1,v2,v0,v2,v3])
                ends.append(len(pos))
            indices=earcut.triangulate_float64(np.array(pos),np.array(ends,dtype='uint32'))
            pieces.extend((pos[i][0],h,pos[i][1],0,-(n%8+1)) for i in indices)
    print('City triangles',len(pieces)//3)
    save('blocks.i16.gz',np.rint(np.array(pieces)*10).astype('<i2'))

def water(key,bounds,n,kind):
    tr=from_bounds(*bounds,n,n)
    g=[f['geometry'] for f in json.loads((raw/key).read_text()) if f['properties'].get('nature','') not in ('Glacier, névé','Glacier')]
    w=rasterize(g,out_shape=(n,n),transform=tr,dtype='uint8')
    return w,tr

def maps():
    w,_=water('paris-surface_hydrographique.json',(2.2695,48.84185,2.3195,48.87475),2048,'paris')
    save('seine.u8.gz',np.uint8(gaussian_filter(w.astype(float),.65)*255))
    key=raw/'arve.json'
    if not key.exists():
        url='https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=BDTOPO_V3:surface_hydrographique&OUTPUTFORMAT=application/json&COUNT=1000&SRSNAME=EPSG:4326&BBOX=6.8,45.882,6.887,45.94,EPSG:4326'
        key.write_text(json.dumps(json.loads(fetch(url))['features']))
    n=2048
    w,tr=water('arve.json',(6.8,45.882,6.86,45.924),n,'arve')
    def sample(src,method):
        result=np.zeros((n,n),'float32')
        with rio.open(raw/src) as f:
            reproject(rio.band(f,1),result,dst_transform=tr,dst_crs='EPSG:4326',resampling=method)
        return result
    topo=sample('copdem-N45_00_E006.tif',Resampling.cubic)
    cover=sample('worldcover-alps.tif',Resampling.nearest)
    forest=gaussian_filter((cover==10).astype(float),1.4)
    dist=distance_transform_edt(1-w)
    # Carve the channel in the display mesh, keep original DEM readings independent.
    h=gaussian_filter(topo,4)
    bank=gaussian_filter(topo,22)-4
    taper=np.exp(-dist/4)
    adjusted=h*(1-taper)+bank*taper
    encoded=np.rint((adjusted-700)*32).astype('uint16')
    print('Arve',w.sum(),forest[840:1200,840:1200].mean(),np.median(h[950:1080,900:1100]))
    save('arve.rgba.gz',np.uint8(np.stack([encoded//256,encoded%256,gaussian_filter(w.astype(float),.6)*255,forest*(dist>2)*255],axis=-1)))

def paris_trees():
    key=raw/'paris-trees.json'
    if not key.exists():
        from urllib.parse import urlencode
        base='https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/les-arbres/exports/json'
        key.write_bytes(fetch(base+'?'+urlencode({'select':'geo_point_2d,hauteurenm','where':"within_distance(geo_point_2d,geom'POINT(2.2945 48.8583)',1.3km)"})))
    # Publish the unmodified, separately licensed extract as a separate database.
    (out/'trees.json.gz').write_bytes(gzip.compress(key.read_bytes(),mtime=0))

def nepal():
    # A broader GLO-30 field keeps neighbouring Himalayan ridges at source
    # resolution. Gently rounded edges meet the streaming terrain outside it.
    from rasterio.merge import merge
    paths=[raw/'everest.tif',*sorted(raw.glob('Copernicus_DSM_COG_10_N2*_00_E08*_00_DEM.tif'))]
    assert len(paths)==4
    matrix,_=merge(paths,bounds=(86.605,27.748,87.245,28.228),
                   res=.0003125,resampling=Resampling.bilinear)
    h=np.rint(matrix[0]).astype('<i2')
    if not h[:,-1].any(): h[:,-1]=h[:,-2]  # GDAL merge rounds the final column
    assert h.shape==(1536,2048) and h.min()>0
    print(h.shape,h.min(),h.max(),h[765,1024])
    save('himalaya.i16.gz',h)

if __name__=='__main__':
    nepal()
    paris_trees()
    maps()
    render_city()
    jobs=[]
    for z in [15,17,18]:
        for lon,lat in [(6.8300,45.90363),(2.2945,48.8583)]:
            x=int((lon/360+.5)*2**z)
            y=int((.5-math.asinh(math.tan(math.radians(lat)))/math.tau)*2**z)
            for a in range(-2,3):
                for b in range(-2,3):
                    jobs.append((z,x+a,y+b,'i'))
    with concurrent.futures.ThreadPoolExecutor(5) as pool: list(pool.map(lambda p:tile(*p),jobs))
    (out/'tiles.json').write_text(json.dumps(sorted(p.name for p in out.glob('*') if p.suffix in ('.jpg','.png'))))
