"""Generate a low-resolution country ID raster; no elevation or art assets."""
import sys,json
from pathlib import Path
import geopandas as gpd
from PIL import Image,ImageDraw
from shapely.geometry import Polygon, MultiPolygon
p=Path(sys.argv[1]); root=Path(__file__).resolve().parents[1]; w,h=1024,512
rows=gpd.read_file(p).to_crs('EPSG:4326'); img=Image.new('L',(w,h)); d=ImageDraw.Draw(img); countries=[{'id':'ocean','name':'海洋'}]
zh={'China':'中国','Germany':'德国','Japan':'日本','United States of America':'美国','Italy':'意大利','United Kingdom':'英国','France':'法国','South Korea':'韩国','Russia':'俄罗斯','India':'印度','Australia':'澳大利亚','Brazil':'巴西','Canada':'加拿大','Sweden':'瑞典','Spain':'西班牙','Malaysia':'马来西亚','Czechia':'捷克','Antarctica':'南极洲'}
def coords(r): return [((x+180)/360*(w-1),(90-y)/180*(h-1)) for x,y,*_ in r.coords]
for i,row in enumerate(rows.itertuples(),1):
    countries.append({'id':str(i),'name':zh.get(row.name,row.name),'sourceName':row.name,'iso':row.iso_a3})
    for poly in ([row.geometry] if isinstance(row.geometry,Polygon) else row.geometry.geoms):
        d.polygon(coords(poly.exterior),fill=i)
        for r in poly.interiors: d.polygon(coords(r),fill=0)
(root/'assets/countries.bin').write_bytes(img.tobytes()); (root/'assets/countries.json').write_text(json.dumps({'width':w,'height':h,'countries':countries,'source':'Natural Earth low resolution, local pyogrio fixture; approximate boundaries; version not established'},ensure_ascii=False),encoding='utf-8')
