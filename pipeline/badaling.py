"""Extract the mapped stepped stretch at Badaling. Source and output under ODbL 1.0."""
from pathlib import Path
import json,math,sys
source=Path(sys.argv[1])
data=json.loads(source.read_text(encoding='utf8'))['elements']
nodes={p['id']:[p['lon'],p['lat']] for p in data if p['type']=='node'}
wall={'source':'https://api.openstreetmap.org/api/0.6/map.json?bbox=116.010,40.349,116.039,40.374','credit':'© OpenStreetMap contributors','license':'https://opendatacommons.org/licenses/odbl/1-0/','paths':[],'towers':[]}
for p in data:
    t=p.get('tags',{})
    if p['type']!='way':continue
    pts=[nodes[k] for k in p['nodes']]
    if t.get('barrier')=='city_wall' and t.get('highway')=='steps' and t.get('name')=='长城':
        wall['paths'].append([p['id'],pts])
    if t.get('tower:type')=='defensive' and t.get('name','').startswith('北'):
        pts=pts[:-1]
        x,y=[sum(col)/len(col) for col in zip(*pts)]
        a,b=pts[:2]
        wall['towers'].append([p['id'],t['name'],round(x,7),round(y,7),round(math.atan2(111195*(a[1]-b[1]),84750*(b[0]-a[0])),5)])
print('mapped',len(wall['paths']),wall['towers'])
Path('assets/badaling.json').write_text(json.dumps(wall,ensure_ascii=False,separators=(',',':')),encoding='utf8')
