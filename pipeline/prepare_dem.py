"""Developer-only global DEM preprocessing. Fixture is synthetic, never scientific data."""
import argparse, hashlib, json, pathlib, tempfile, os
import numpy as np
from scipy.ndimage import distance_transform_edt

def produce(src, out, w, h, fixture=False):
    if w<4 or h<2 or w!=2*h: raise ValueError('expected 2:1 raster')
    if fixture:
        yy,xx=np.mgrid[0:h,0:w]; a=(2000*np.sin(xx/w*2*np.pi)*np.cos(yy/h*np.pi)-400).astype(np.float32)
        source_hash=None
    else:
        import rasterio
        from rasterio.warp import reproject, Resampling
        from rasterio.transform import from_bounds
        if not src: raise ValueError('provide a verified global DEM GeoTIFF')
        with rasterio.open(src) as ds:
            if not ds.crs: raise ValueError('missing CRS')
            a=np.full((h,w),np.nan,np.float32)
            reproject(rasterio.band(ds,1),a,src_transform=ds.transform,src_crs=ds.crs,src_nodata=ds.nodata,dst_transform=from_bounds(-180,-90,180,90,w,h),dst_crs='EPSG:4326',dst_nodata=np.nan,resampling=Resampling.bilinear)
        sha=hashlib.sha256()
        with open(src,'rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''):sha.update(chunk)
        source_hash=sha.hexdigest()
    if not np.isfinite(a).all(): raise ValueError('nodata remains; global coverage required')
    if a.min() < -12000 or a.max()>10000: raise ValueError('elevation outside expected range in metres')
    land=a>0
    if land.all() or not land.any(): raise ValueError('expected land and sea')
    # Periodic longitude; distance is in raster pixels, not physical metres.
    mask=np.tile(land,(1,3)); sdf=(distance_transform_edt(mask)-distance_transform_edt(~mask))[:,w:2*w]
    # Approximate geodetic slope, polar cells use centre latitude.
    lat=np.deg2rad(90-(np.arange(h)+.5)*180/h)
    dx=2*np.pi*6371000/w*np.cos(lat)[:,None];dy=np.pi*6371000/h
    gx=(np.roll(a,-1,axis=1)-np.roll(a,1,axis=1))/(2*dx); gy=np.gradient(a,dy,axis=0)
    slope=np.rad2deg(np.arctan(np.hypot(gx,gy)))
    out=pathlib.Path(out);out.mkdir(parents=True,exist_ok=True)
    arrays={'height.f32':a.astype('<f4'),'land.u8':land.astype('u1'),'coast-pixels.f32':sdf.astype('<f4'),'slope-deg.f32':slope.astype('<f4')}
    files={}
    for name,value in arrays.items():
        payload=value.tobytes(); tmp=out/(name+'.tmp');tmp.write_bytes(payload);os.replace(tmp,out/name);files[name]={'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest()}
    meta={'schemaVersion':1,'width':w,'height':h,'crs':'EPSG:4326','registration':'pixel-center','units':'m','sourceSha256':source_hash,'synthetic':fixture,'publicationAllowed':False,'min':float(a.min()),'max':float(a.max()),'files':files}
    tmp=out/'manifest.json.tmp';tmp.write_text(json.dumps(meta,indent=2));os.replace(tmp,out/'manifest.json');return meta
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input');p.add_argument('--out',required=True);p.add_argument('--width',type=int,default=512);p.add_argument('--height',type=int,default=256);p.add_argument('--fixture',action='store_true');a=p.parse_args();print(json.dumps(produce(a.input,a.out,a.width,a.height,a.fixture),indent=2))
