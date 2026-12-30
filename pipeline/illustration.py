"""Build visual cartographic distance fields. None of these alter elevation readings."""
import json,sys,gzip
from pathlib import Path
import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from scipy.ndimage import distance_transform_edt,gaussian_filter
from stream import raw, out, fetch
import shapefile
sys.path.insert(0,'data/.libs')
from shapely.geometry import shape,LineString


rect=(6.51,45.73,7.07,46.08)
W,H=3072,2752
def get_data():
    data=[]
    for offset in (0,500,1000):
        name=raw/f'arve-surfaces-{offset}.json'
        if not name.exists():
            url='https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=BDTOPO_V3:surface_hydrographique&OUTPUTFORMAT=application/json&COUNT=500&STARTINDEX='+str(offset)+'&SRSNAME=EPSG:4326&BBOX=6.51,45.73,7.07,46.08,EPSG:4326'
            d=json.loads(fetch(url))['features']
            name.write_text(json.dumps(d))
        data+=json.loads(name.read_text())
        print(len(data),flush=True)
    return {f['id']:f for f in data}.values()

def local():
    shapes=[]
    names={}
    for f in get_data():
        p=f['properties']
        if 'Glacier' in p['nature'] or 'Bassin' in p['nature']:continue
        geo=shape(f['geometry'])
        if geo.area<3e-7: continue
        name=p.get('cpx_toponyme_de_cours_d_eau') or p.get('cpx_toponyme_de_plan_d_eau') or ''
        if geo.area>1.2e-5: names[str(name),str(geo.bounds)]=p['nature']
        major='Arve' in str(name) or geo.area>1.2e-5
        shapes.append((geo.simplify(.000058),2 if major else 1))
    print('Shapes',len(shapes),str(names)[:1250],flush=True)
    # IGN's surface polygons omit narrow reaches. Follow the designated
    # centreline too, so the Arve symbol continues through the gorges.
    linefile=raw/'ink-cours_d_eau.json'
    if not linefile.exists():
        request='https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=BDTOPO_V3:cours_d_eau&OUTPUTFORMAT=application/json&COUNT=1500&SRSNAME=EPSG:4326&BBOX=6.717,45.895,6.79,45.94,EPSG:4326'
        linefile.write_text(json.dumps(json.loads(fetch(request))['features']))
    for f in json.loads(linefile.read_text()):
        if f['properties'].get('toponyme')=="l'Arve" and str(f['properties']['importance'])=='5':
            shapes.append((shape(f['geometry']),2))
    tr=from_bounds(*rect,W,H)
    water=rasterize(sorted(shapes,key=lambda a:a[1]),out_shape=(H,W),transform=tr,all_touched=True,dtype='uint8')
    def dist(a,unit):
        d=distance_transform_edt(~a)-distance_transform_edt(a)
        return np.clip(128+gaussian_filter(d,1.4)*unit,0,255).astype('u1')
    major=dist(water==2,4)
    major[water==2]=np.minimum(major[water==2],126)
    rest=dist(water>0,8)
    # Illustrated route connecting the villages, not for navigation.
    routes=[[(6.523,46.030),(6.612,45.982),(6.629,45.960),(6.640,45.941),(6.663,45.930),(6.701,45.921),(6.716,45.916),(6.73,45.92),(6.764,45.927),(6.771,45.909),(6.778,45.897),(6.801,45.891),(6.826,45.897),(6.845,45.907),(6.869,45.920),(6.882,45.928),(6.9,45.948),(6.929,45.982),(6.943,46.01),(6.948,46.067)],
       [(6.72,45.918),(6.715,45.89),(6.708,45.859),(6.687,45.837),(6.65,45.822),(6.604,45.775)],
       [(6.699,45.919),(6.667,45.894),(6.64,45.877),(6.626,45.856),(6.576,45.83)],
       [(6.63,45.957),(6.616,45.925),(6.595,45.905),(6.546,45.9)]]
    from scipy.interpolate import splprep,splev
    lines=[]
    for trail in routes:
        model,_=splprep(np.array(trail).T,s=0)
        points=np.array(splev(np.linspace(0,1,1000),model)).T
        lines.append((LineString(points),1))
    path=rasterize(lines,out_shape=(H,W),transform=tr,all_touched=True,dtype='uint8')
    trail=dist(path>0,13)
    data=np.stack([major,rest,trail],axis=2)
    (out/'alpine-ink.rgb.gz').write_bytes(gzip.compress(data.tobytes(),mtime=0))

def globe():
    src=shapefile.Reader(str(raw/'ne_10m_rivers_lake_centerlines.zip'))
    lines=[(it.shape.__geo_interface__,1) for it in src.iterShapeRecords() if float(it.record['scalerank'])<=4]
    world=rasterize(lines,out_shape=(2048,4096),transform=from_bounds(-180,-90,180,90,4096,2048),all_touched=True,dtype='uint8')
    (out/'river-ink.u8.gz').write_bytes(gzip.compress((world*255).tobytes(),mtime=0))

if __name__=='__main__':
    local()
    globe()
