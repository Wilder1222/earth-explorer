"""Reviewed subject list for the second sculptural set."""

from pathlib import Path
import json

text = """empire|帝国大厦|美国 · 纽约|946|32|210|51|曼哈顿中城的阶梯形体逐级收分，外墙的竖向石带一直延伸到尖塔。
willis|威利斯大厦|美国 · 芝加哥|1100|-32|223|61|九根方筒在不同高度收束，深色外墙上方伸出两根高天线。
marina|滨海湾金沙|新加坡|885|-23|118|213|三组高层相向弯曲，空中花园从一端向外悬挑。
boc|中银大厦|中国 · 香港|819|36|157|57|交叉斜撑沿三角形玻璃幕墙攀升，在不同高度切出斜面。
lotus|莲花寺|印度 · 新德里|158|-20|17|51|三层白色花瓣向上拢合，外圈九组入口向广场展开。
indiagate|印度门|印度 · 新德里|106|27|18|43|石砌纪念拱跨过中轴线，门墩与顶部挑檐层层叠起。
basil|圣瓦西里大教堂|俄罗斯 · 莫斯科|223|26|27|52|中央尖顶周围分布着彩色洋葱顶，拱廊下方是红砖基座。
dome|美国国会大厦|美国 · 华盛顿|422|18|31|118|中央穹顶由圆鼓和列柱托起，两翼沿着广场展开。
kinkaku|金阁寺|日本 · 京都|96|-21|9|20|金箔楼层伸向池面，深色挑檐向上弯起，顶端立有金色凤饰。
gherkin|伦敦小黄瓜大楼|英国 · 伦敦|359|26|84|47|玻璃外壳中段鼓出，深浅交替的菱形网格螺旋上升。
flatiron|熨斗大厦|美国 · 纽约|162|21|40|55|三角平面顺着街口收尖，成排凸窗和挑檐沿两侧延展。
skyau|悉尼塔|澳大利亚 · 悉尼|652|11|125|34|纤细塔身由斜拉索支撑，金色观景舱位于城市天际线上方。
europe|原子球塔|比利时 · 布鲁塞尔|245|-16|51|69|九个金属球由中空管道相连，构成立方晶胞的轮廓。
arcus|圣路易斯大拱门|美国 · 圣路易斯|465|17|88|109|不锈钢三角截面的拱带在河岸上方弯成高耸的曲线。
calgary|卡尔加里塔|加拿大 · 卡尔加里|432|-25|83|25|灰色混凝土塔身上方是红白相间的环形观景台。
hoc|胡志明陵|越南 · 河内|125|-26|10|49|台阶上竖立着方形石柱，顶部横梁围合出庄重的纪念空间。
pagoda|仰光大金塔|缅甸 · 仰光|262|-30|38|54|须弥台上升起钟形金塔，外围小塔与顶端层层宝伞相呼应。
osaka|大阪城天守阁|日本 · 大阪|180|-28|28|34|石垣、白墙、青绿色瓦顶和金饰层层叠起。
cn2|广州塔|中国 · 广州|1110|33|272|65|交错的钢管在中部收腰，观景层上方伸出细长天线。
barcelona|格洛里耶斯塔|西班牙 · 巴塞罗那|340|-22|65|33|圆弧塔冠覆盖椭圆形塔身，彩色表皮随高度渐变。
brazil|巴西利亚大教堂|巴西 · 巴西利亚|184|13|15|46|十六片弯曲的白色肋骨围绕蓝色玻璃向天空打开。
azadi|阿扎迪塔|伊朗 · 德黑兰|135|29|21|60|四座宽大的弧形支脚在尖拱上方会合，青蓝色饰带衬托浅色石面。
pantheon|罗马万神殿|意大利 · 罗马|156|-13|18|56|门廊列柱通向圆形主厅，半球穹顶中央留出圆形天窗。
castle2|松本城|日本 · 长野|132|34|17|28|黑色木板与白色灰泥形成对照，多重屋檐围绕主天守展开。
rock|圆顶清真寺|耶路撒冷|157|-23|15|34|贴有蓝色花纹的八角墙体围住圆鼓，金色穹顶高出回廊。"""
p = Path("src/engine/pieces.json")
catalog = json.loads(p.read_text(encoding="utf-8-sig"))
sources = json.loads(Path("data/raw/atelier/subjects.json").read_text(encoding="utf8"))
added = []
for line in text.splitlines():
    key, name, region, d, angle, up, r, description = line.split("|")
    o = sources[key]
    lon, lat = o["lon"], o["lat"]
    if key == "marina":
        lon, lat = 103.86064, 1.28335
    added.append(
        [
            0,
            key,
            name,
            o["label"],
            region,
            lon,
            lat,
            int(d),
            int(angle),
            68 if int(d) > 180 else 62,
            int(up),
            int(r),
            o["label"] + " " + region,
            description,
        ]
    )
ids = {r[1] for r in added}
p.write_text(
    "[\n"
    + ",\n".join(
        json.dumps(a, ensure_ascii=False, separators=(",", ":")) for a in catalog if a[1] not in ids
    )
    + ",\n"
    + ",\n".join(json.dumps(a, ensure_ascii=False, separators=(",", ":")) for a in added)
    + "\n]\n",
    encoding="utf8",
)
