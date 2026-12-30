"""Build the separate CC BY-SA 4.0 world heritage index from UNESCO whc001."""
from pathlib import Path
import json, re, subprocess, tempfile, sys, html
from collections import Counter
root=Path(__file__).resolve().parents[1]
base='https://data.unesco.org/api/explore/v2.1/catalog/datasets/whc001/exports/json?select='
fields='id_no,name_zh,name_en,category,date_inscribed,iso_codes,states_names,area_hectares'
alias=dict(line.split(' ',1) for line in Path(__file__).with_name('heritage-zh.txt').read_text(encoding='utf-8-sig').splitlines())
# Two serial properties currently have no coordinates in whc001. Representative
# sites only. See docs/09-world.md for the references and limitations.
representative={'1567':['Tyne Cot Cemetery',2.999167,50.887222],'868':['Basilique Saint-Sernin de Toulouse',1.44205,43.60844]}
def tidy(value):
    return ' '.join(html.unescape(re.sub('<[^>]*>','',value or '')).split())
def extract(folder):
    def read(file,columns):
        p=folder/file
        if not p.exists():
            subprocess.run(['curl','-fsSL','--retry','2','--max-time','90',base+columns,'-o',str(p)],check=True)
        return json.loads(p.read_text(encoding='utf8'))
    rows=read('whc.json',fields)
    parts={p['id_no']:json.loads(p['components_list']) for p in read('components.json','id_no,components_list')}
    assert len(rows)==len(parts)==len(set(p['id_no'] for p in rows))
    data=[]
    for p in sorted(rows,key=lambda p:int(p['id_no'])):
        i=p['id_no']
        en=tidy(p['name_en'])
        zh=tidy(p['name_zh']) or alias[i]
        cells=[]
        for c in sorted(parts[i],key=lambda c:c.get('ref') or ''):
            x,y=c['longitude'],c['latitude']
            assert abs(x)<=180 and abs(y)<=90 and (x or y)
            label=tidy(c.get('name')) or c.get('ref') or en
            cells.append([label if len(parts[i])>1 else '',round(x,6),round(y,6)])
        fallback=not cells
        if fallback: cells=[representative[i]]
        assert en and zh
        data.append([int(i),zh,en,p['category'][0],int(p['date_inscribed']),p['iso_codes'] or [],round(p['area_hectares'] or 0),cells,int(fallback)])
    info={'publisher':'UNESCO','dataset':'World Heritage List · whc001','source':'https://data.unesco.org/explore/dataset/whc001/','license':'https://creativecommons.org/licenses/by-sa/4.0/','changes':'Field selection, rounded coordinates, short Chinese labels, two representative points. See LICENSE-NOTES.txt.','rows':data}
    target=root/'assets/heritage.json'
    target.write_text(json.dumps(info,separators=(',',':'),ensure_ascii=False),encoding='utf8')
    print(len(data),Counter(p[3] for p in data),'locations',sum(len(p[7]) for p in data),'bytes',target.stat().st_size)
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        extract(Path(sys.argv[1]) if len(sys.argv)>1 else Path(tmp))
