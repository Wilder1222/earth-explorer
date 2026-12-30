"""Generate the internal review catalogue. Encoded data only, never embed reference images."""

from views import *

out = Path("reports/subject")
out.mkdir(exist_ok=True, parents=True)
meta = {p["id"]: p for p in load("assets/subjects/index.json")["rows"]}
art = load("assets/atelier/index.json")
paint = {s["id"]: s["paint"] for s in art["rows"]}
multi = load(out / "multiview.json") if (out / "multiview.json").exists() else {}
projects = {r["id"]: r for r in load("models/heritage/index.json")}
rows = []
for r in load("assets/heritage.json")["rows"]:
    uid, title, en, cat, year, states = r[:6]
    part = meta.get(uid, {})
    ref = art["references"].get(paint[uid], {})
    scan = part.get("survey", {})
    study = multi.get(str(uid), {})
    rows.append(
        dict(
            id=uid,
            title=title,
            en=en,
            countries=" · ".join(states),
            year=year,
            cat=cat,
            method=part.get("type", "monument"),
            project=projects[uid]["file"],
            photo=ref.get("url", ""),
            depth=bool(part.get("depth")),
            ground=scan.get("ground", ""),
            top=scan.get("surface", ""),
            tracks=study.get("count", 0),
            faces=part.get("faces", 0),
            mapped=part.get("mappedName", ""),
            model=part.get("footprint", ""),
        )
    )
assert len(rows) == 1273
save(out / "register.json", rows)
tiles = [
    (80, "圣米歇尔山", "测绘 · 修道院与海湾"),
    (1569, "尼姆方形神殿", "造型 · 柱廊与山墙"),
    (344, "加德桥", "造型 · 三层连拱"),
    (81, "沙特尔大教堂", "造型 · 双塔与花窗"),
    (154, "大堡礁", "地貌 · 礁线与浪花"),
    (547, "黄山", "地貌 · 峰林与山谷"),
    (660, "法隆寺", "造型 · 木塔与层檐"),
    (64, "蒂卡尔", "造型 · 神庙与阶梯"),
    (601, "兰斯大教堂", "测绘 · 钟楼与屋脊"),
    (292, "科隆大教堂", "造型 · 双塔与飞扶壁"),
    (232, "胡马雍陵", "造型 · 红砂岩与穹顶"),
    (311, "塞哥维亚", "造型 · 双层输水道"),
]
icons = load("src/engine/pieces.json")[-8:]
tiles.extend([(r[1], r[2], "地标 · " + r[4]) for r in icons])
cards = []
for uid, name, title in tiles:
    slug = ("wh-" + str(uid) + "&amp;near=1") if isinstance(uid, int) else uid
    image = ("near-" if isinstance(uid, int) else "wide-") + str(uid) + ".jpg"
    if not (out / image).exists():
        continue
    cards.append(
        f'<article><a href="{image}"><img alt="{name}" src="{image}" loading="lazy"></a><div><b>{name}</b><a href="http://127.0.0.1:8810/?site={slug}" target="_blank">飞往 ↗</a></div><small>{title}</small></article>'
    )
html = """<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>地球探索 · 微缩地理图录</title>
<style>
*{box-sizing:border-box}body{background:#f7f3e6;color:#233e33;margin:0;font:15px/1.7 system-ui,"Microsoft Yahei",sans-serif}
header{background:linear-gradient(90deg,#0a322aed,#0d36299c 50%,#0d362926),url(near-547.jpg) center 49%/160% auto;color:#fff7df;padding:66px max(5vw,22px);min-height:332px}
header p{max-width:630px}h1,h2,b{font-family:Georgia,'SimSun',serif}h1{font-size:clamp(30px,4.2vw,62px);letter-spacing:.06em;margin:0}h2{font-size:28px;margin:0 0 8px}
a{color:#1d644a;text-underline-offset:4px}header a{color:#fff7df;margin-right:20px;display:inline-block}main{max-width:1580px;margin:auto;padding:36px max(4vw,18px)}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,294px),1fr));gap:22px 16px;margin:20px 0 56px}
article img{width:100%;border-radius:6px;box-shadow:0 3px 9px #46291922;display:block;margin-bottom:8px;aspect-ratio:1.6}article b{font-size:18px}article div{display:flex;justify-content:space-between}
small{color:#795b36}input,select{font:inherit;padding:10px;border:1px solid #a9b5a5;border-radius:5px;background:#fffcf4;color:inherit;max-width:100%}
#toolbar{position:sticky;top:0;display:flex;gap:9px;align-items:center;flex-wrap:wrap;background:#f7f3e6;padding:9px 0}input{flex:1;min-width:180px}
#scroll{overflow:auto}table{width:100%;border-collapse:collapse;min-width:880px;font-size:14px}th{background:#204c3a;color:white}td,th{text-align:left;border-bottom:1px solid #d7d7bf;padding:12px}
td small{display:block;max-width:390px}td:nth-child(2){width:39%}td a{margin-right:10px;white-space:nowrap}tr:hover{background:#fffaf3}
@media(max-width:555px){header{background-size:cover;background-position:center}}
</style>
<header>EARTH EXPLORER　/　VOL. 11<h1>微缩地理图录</h1>
<p>从雪峰、礁湖到石砌拱廊。点击画面查看实机截图，或在运行中的本机预览里飞往对应地点。</p>
<a href="flight.mp4">观看连续飞行</a><a href="#directory">查看 1,273 项名录</a><a href="../../models/photogrammetry.blend">多视角研究稿</a><a href="../../models/landmark-collection.blend">地标集合</a></header>
<main><h2>山川与建筑</h2>下方是 12 处遗产和 8 个新增地标的实机选景。<section>__GALLERY__</section>
<h2 id="directory">世界遗产模型索引</h2>
<p>本轮处理 1,247 项，原有独立造型 26 项。轮廓推绘可能选到相邻建筑，地貌和礁带仅表达所在地环境。测绘屋面包括植被误差，立面装饰为示意。相对点云仅供核对，未按米制配准。</p>
<div id="toolbar"><input type="search" placeholder="按名称、编号、国家代码搜索" id="q" aria-label="检索"><select id="filter" aria-label="造型来源"><option value="">全部来源</option><option value="carved">新增造型</option><option value="scan">测绘屋面</option><option value="outline">轮廓推绘</option><option value="terrain">地方地貌</option><option value="coast">礁带与水纹</option><option value="monument">原有造型</option><option value="depth">本轮单图估深</option><option value="tracks">多视角研究</option><option value="ground">测绘地面</option><option value="missing">缺少参考照片</option></select><strong id="total"></strong></div>
<div id="scroll"><table><thead><tr><th>编号</th><th>名称与位置</th><th>造型依据</th><th>参考与测量</th><th>查看</th></tr></thead><tbody></tbody></table></div>
<p><a href="multiview.json">多视角原图署名与统计</a>　<a href="../../assets/atelier/credits.json">实景取色来源</a>　<a href="register.json">下载数据索引</a></p></main>
<script>
const data=__DATA__,body=document.querySelector('tbody'),q=document.getElementById('q'),filter=document.getElementById('filter');
const names={carved:'新增造型',scan:'测绘屋面',terrain:'地方地貌',coast:'礁带与水纹',outline:'轮廓推绘',monument:'原有造型'};
function render(){
 let count=0;body.replaceChildren();const value=q.value.trim().toLowerCase(),mode=filter.value;
 for(const a of data){
  if(mode && mode!==a.method && !(mode==='missing'?!a.photo:a[mode]))continue;
  if(value&&![a.title,a.en,a.id,a.countries,a.mapped].some(s=>String(s).toLowerCase().includes(value)))continue;
  count++;const row=body.insertRow();
  function cell(s){const td=row.insertCell();td.textContent=s;return td}
  function extra(td,text){const note=document.createElement('small');note.textContent=text;td.append(note)}
  function link(td,txt,url){if(!url)return;const x=document.createElement('a');x.textContent=txt;x.href=url;x.target='_blank';x.rel='noopener';td.append(x);return x}
  cell(a.id);const place=cell(a.title);extra(place,a.en+' · '+a.countries);
  const method=cell(names[a.method]);if(a.mapped)extra(method,a.mapped);if(a.faces)extra(method,a.faces.toLocaleString()+' 三角面');
  const refs=cell('');link(refs,a.depth?'照片 · 估深':'照片',a.photo);link(refs,'地面',a.ground);link(refs,'地表',a.top);
  if(a.tracks)extra(refs,a.tracks.toLocaleString()+' 个融合点');if(!refs.textContent)refs.textContent='—';
  const visit=cell('');link(visit,'近看','http://127.0.0.1:8810/?site=wh-'+a.id+'&near=1');link(visit,'Blender','../../models/heritage/'+a.project).download=a.project;
 }
 document.getElementById('total').textContent=count.toLocaleString('en-US')+' 项'
}
q.oninput=filter.onchange=render;render();
</script></html>"""
(out / "atlas.html").write_text(
    html.replace("__GALLERY__", "".join(cards)).replace(
        "__DATA__", json.dumps(rows, ensure_ascii=False).replace("<", r"\u003c")
    ),
    encoding="utf8",
)
