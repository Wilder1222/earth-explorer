"""Lay out the untouched rendered frames and verify station registration in pixel space."""
import json
from math import dist
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parents[1] / 'reports/aiguille-review'
BG, INK = '#f3f0e9', '#293934'


def label(board, xy, text, size, bold=False):
    font=ImageFont.truetype('msyhbd.ttc' if bold else 'msyh.ttc',size)
    ImageDraw.Draw(board).text(xy,text,font=font,fill=INK,anchor='lm')


def paste(board,path,xy,size=None):
    with Image.open(path) as im:
        assert im.size == (1280,720), path
        board.paste(im.convert('RGB').resize(size,Image.Resampling.LANCZOS) if size else im.convert('RGB'),xy)


def main():
    errors={}
    for version in ['before','after']:
        row=BASE/version
        a=json.loads((row/'station.json').read_text())
        b=json.loads((row/'blender.json').read_text())
        errors[version]={k: round(dist(p,b[k]),4) for k,p in a.items()}
    peak=max(v for values in errors.values() for v in values.values())
    assert peak < 2, errors
    (BASE/'registration.json').write_text(json.dumps(errors,indent=2))
    sheet=Image.new('RGB',(2632,1596),BG)
    for i,(version,name) in enumerate([('before','精修前'),('after','精修后')]):
        x=24+i*1304
        label(sheet,(x,41),name+'　/　浏览器实时',32,True)
        paste(sheet,BASE/version/'station.png',(x,72))
        label(sheet,(x,834),name+'　/　Blender Cycles',32,True)
        paste(sheet,BASE/version/'blender.png',(x,861))
    sheet.save(BASE/'station-comparison.png')
    views=Image.new('RGB',(1976,438),BG)
    for i,(stem,title) in enumerate([('globe','全球地球'),('massif','勃朗峰与霞慕尼山谷'),('station','南针峰缆车站')]):
        x=14+i*654
        label(views,(x,37),title,26,True)
        paste(views,BASE/'after'/(stem+'.png'),(x,64),(640,360))
    views.save(BASE/'three-views.jpg',quality=94)
    print('Maximum registration difference',peak,'px')


if __name__=='__main__':
    main()
