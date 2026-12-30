# 世界遗产微缩模型 · 基础层

## 覆盖与精度

使用 [UNESCO 世界遗产名录 whc001](https://data.unesco.org/explore/dataset/whc001/) 的项目快照，按遗产编号生成一个主视角模型。每处模型包含在 Blender 中验证、可单独导出编辑的当地高程网格。客户端将网格写入同一张地球曲面，并在曲面上布置建筑和岩体。

| 区域数据 | 项数 | 近看内容 |
|---|---:|---|
| 有建筑轮廓 | 866 | 120,110 个建筑或建筑分部，部分地点也含岩体 |
| 无建筑、有坡面岩体 | 237 | 基于坡向和坡度的岩体示意 |
| 仅地形网格 | 170 | 本地高程浮雕，另可叠加全球地图、植被和海域着色 |
| 合计 | 1,273 | 每项一个推荐落点 |

地标入口共 76 处，主体覆盖见[建模说明](12-subjects.md)。有 6,399 个名录坐标或代表点可定位，其他组成地点使用全球地图与地形。自然保护区的单个展示窗口无法代表整个保护区。没有权威的全球“知名地标”全集，本版不声称全量复原。

地图中 27,715 个建筑分部有高度或层数，9,636 个有屋面类型记录。层数乘层高属于估计。局部结构存在相交、分部缺失、地形贴合不严等问题。轮廓简化、挑檐、色彩、窗格、岩体和植树均带有美术处理。重点地标保留辨识度高的外部结构，未制作内部空间或测绘级雕像。高程读数不回读美术地形。

## 数据与美术

1. 用 [Overture Buildings](https://docs.overturemaps.org/guides/buildings/) 的 2026-12-16.0 建筑 [PMTiles](https://docs.overturemaps.org/examples/overture-tiles/) 做构建期取样。范围请求按目的地去重和缓存，文化遗产中心约 252 米、其他中心约 136 米，按密度收窄。按建筑标识合并跨瓦片多边形，优先保留分部和庭院。PMTiles 经过制图抽稀，可能遗漏建筑或属性。公开示例瓦片服务不作为运行时的建筑数据接口，也不从 OpenFreeMap 公共服务批量下载数据。
2. 用 [Mapzen Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) 的 Terrarium 高程重采样 97² 或 129² 个点。输入为 Z13 或 Z12。遇到完全平坦的水域，使用 [NOAA ETOPO 2022](https://www.ncei.noaa.gov/products/etopo-global-relief-model) 扩展到中心两侧各 24.5 公里。0.25 米是存储步长，不代表精度。溪流、林地和道路仍随既有地图流加载，覆盖深度取决于上游。
3. [Natural Earth Reefs](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-reefs/) 的概化线在 4 处局部范围内相交。计算到线的距离并加水彩色带，近景优先选可见礁带。宽度、浪花和斑驳色块为示意，未复原珊瑚生物群落。252 处自然或混合遗产用地形梯度或礁线选取近看位置。
4. 采用 Blender 5.3.0 后台模式与 [Mesh API](https://docs.blender.org/api/current/bpy.types.Mesh.html)，直接生成几何与面材质，校验网格后再压缩。保留公制坐标。基础层中的 27 处地标有独立的几何规则，例如太和殿台阶和起翘檐口、姬路城石垣与破风、婆罗浮屠方台和 72 座小塔、比萨斜塔环廊、上海中心扭转幕墙。点位基于名录和建筑图形校正。建筑形式参考 [故宫博物院](https://www.dpm.org.cn/explore/building/236465.html)、[比萨主教座堂建筑群](https://www.opapisa.it/)、[美国国家公园管理局](https://www.nps.gov/stli/learn/statue-of-liberty-facts.htm)、[巨石阵管理方](https://www.english-heritage.org.uk/visit/places/stonehenge/)及各条目对应的 [世界遗产中心](https://whc.unesco.org/en/list/) 说明。参考图不进入发布包。

建筑提取库单独放在 [buildings.json.gz](../assets/editions/buildings.json.gz)，按 [Overture 归属说明](https://docs.overturemaps.org/attribution/#buildings) 标注 ODbL 和各来源。文件首层有字段说明，tiles 中每项为编号、中心经纬度、建筑集合，每栋包含元数据与以中心为原点的东南向米制轮廓。名录另按 CC BY-SA 4.0 署名。详见 [许可](../assets/LICENSE-NOTES.txt)。

## 为什么选 Blender 和 Three.js

Blender 做批量制模、局部造型、网格检查与可编辑资产。浏览端沿用锁定的 Three.js 0.188.0 和 WebGL 2。这样可以复用已有双精度局部坐标、地球投影、地图和相机飞行逻辑。没有部署 UE 客户端或额外视频流服务。

- 1,273 份压缩区域模型总计 61,990,471 字节，最大 174,718 字节。每份以 EE09 开头，依次存储高程、组中心、相对顶点、三角形和调色板索引。主体和檐口分序。另存地标三角面及独立名录、建筑来源数据。建筑来源压缩包不会随首屏加载。
- 由经纬度和视距选择展示片区。目的地预取，最多 3 个并发和 5 个区域模型缓存。模型贴入地球前在边缘柔化并与上一级高度场混合。单独的近景建筑沿局部高程布置，普通街区同步降低同一片区的重复楼体。当前仅有一个活动片区，密集区域的相邻片区按距离和已选地点选择。
- 阴影取自同一光源深度图。手绘材质按坡度、海拔、岩石和湿地覆盖着色，窗格与印刷纹理随远近过滤。场景和相机不切换。新瓦片到达、片区更替、视距跨过细节阈值时仍可能看见局部变化。
- 普通地名和坐标定位仍靠全球在线地图。网络离线或限流时基础地球与已发布模型可加载，细节可能不足。发行面向联网 Web。

## 可复现构建

在仓库根目录使用 Node、Python 3.13 和 Blender。用 npm ci 和 python -m pip install -r requirements-dev.txt 准备依赖。没有本地 ETOPO 输入时先按项目原流程运行 npm run assets:fetch。下面为 PowerShell 示例。

```powershell
$env:BLENDER_BIN = 'D:/software/blender/blender.exe'
npm run assets:editions
npm run build:web
npm run preview
```

完整命令依次执行 targets、collect、decode、prepare、attribution、bake、sculpt、relief 和编解码测试。原始瓦片及中间文件缓存在 data/raw/batch。变更坐标会清理对应旧中间件。变更上游版本或制图参数时应使用新的缓存目录并更新统计基线。只更新造型可用 npm run assets:editions -- sculpt。只导出已有编号的可编辑区域可用 npm run assets:editions -- select 439 547。选取模式仅写 models/edition-selection.blend，保留发布数据。

模型编辑入口为 [独立造型](../models/landmark-collection.blend)、[区域示例](../models/edition-examples.blend)、[参数表](../src/engine/pieces.json)、[批量建模](../pipeline/catalog/bake.py) 和 [地标建模](../pipeline/catalog/sculpt.py)。Blender 文件用于艺术审阅和后续编辑，Web 数据目前从参数脚本重建。手动改动 blend 文件不会自动导回运行时。
