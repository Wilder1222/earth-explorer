"""Small route seed cache. Re-run only to regenerate preview data."""
import math, time, json, requests, threading, concurrent.futures, gzip, io
from PIL import Image
from pathlib import Path
from datetime import date
out=Path('assets/stream')
out.mkdir(exist_ok=True)
raw=Path('data/raw')
local=threading.local()

def fetch(url):
    if not hasattr(local,'session'): local.session=requests.Session()
    for step in range(4):
        try:
            r=local.session.get(url,timeout=30)
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if step==3: raise
            time.sleep(2+step)

def tile(z,x,y,layer):
    code=f'{layer}-{z}-{x}-{y}'
    name=out/(code+('.png' if layer=='h' else '.jpg'))
    if name.exists(): return
    if layer=='i': url=f'https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=image/jpeg'
    elif layer=='s': url=f'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg'
    else: url=f'https://elevation-tiles-prod.s3.amazonaws.com/terrarium/{z}/{x}/{y}.png'
    try:
        data=fetch(url)
        img=Image.open(io.BytesIO(data))
        assert img.size==(256,256)
        img.verify()
        name.write_bytes(data)
        time.sleep(.24)
    except Exception as e: print(code,str(e)[:105],flush=True)

def city():
    for kind in ('batiment','surface_hydrographique'):
        key=raw/f'paris-{kind}.json'
        if not key.exists():
            features=[]
            for i in range(0,20000,1000):
                url=f'https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=BDTOPO_V3:{kind}&OUTPUTFORMAT=application/json&COUNT=1000&STARTINDEX={i}&SRSNAME=EPSG:4326&BBOX=2.278,48.848,2.311,48.869,EPSG:4326'
                page=json.loads(fetch(url))
                features+=page['features']
                if len(page['features'])<1000: break
            key.write_text(json.dumps(features))
        features=json.loads(key.read_text())
        print(kind,len(features),flush=True)

if __name__=='__main__':
    jobs=set()
    for lo,la,high in [(86.925,27.988,13),(6.8652,45.8327,13),(6.8875,45.8789,17),(6.8508,45.9118,17),(2.2945,48.8583,17),(12.4923,41.8902,13),(-60.13,-3.04,13)]:
        for z in (6,9,11,13,15,17):
            if z>high: continue
            u=(lo/360+.5)*2**z
            v=(.5-math.asinh(math.tan(math.radians(la)))/math.tau)*2**z
            r=1.84 if z>=15 else (1.5 if z>=11 else 1.21)
            for x in range(math.floor(u-r+.5),math.ceil(u+r-.5)):
                for y in range(math.floor(v-r+.5),math.ceil(v+r-.5)):
                    jobs.add((z,x,y,'i' if z>=15 else 's'))
                    if z<=11 and (z<=9 or high==13 or lo==2.2945): jobs.add((z,x,y,'h'))
    print(len(jobs),'tiles',flush=True)
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        task=pool.submit(city)
        for i,_ in enumerate(pool.map(lambda p: tile(*p),sorted(jobs))):
            if i%40==0: print(i,flush=True)
        task.result()
    (out/'tiles.json').write_text(json.dumps(sorted(p.name for p in out.glob('*') if p.suffix in ('.jpg','.png'))))
