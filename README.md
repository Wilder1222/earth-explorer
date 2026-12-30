# 地球探索 0.11.1 · 手绘地球

地球探索是一个中文交互式三维地球。当前只发布 Web 版。把解压目录部署在 HTTP 静态站点，或在项目根目录执行 `npm ci`、`npm run build:web`、`npm run preview`，打开 http://127.0.0.1:8810/ 。需要支持 WebGL 2 的现代浏览器。

## 技术框架与项目入口

前端使用原生 JavaScript ES Modules、HTML 和 CSS，Vite 8.4.1 负责构建。Three.js 0.188.0 通过 WebGL2 绘制地球，GLSL 着色器负责地貌、森林、水纹、光照和微缩笔触。浏览器按需读取静态资源和在线地图瓦片，部署只需 HTTP 静态托管。Python 和 Blender 在制作阶段运行。

| 路径 | 维护内容 |
|---|---|
| `src/index.html`、`src/app.js`、`src/interface.js` | 页面、搜索、相机操作与交互状态 |
| `src/engine/continuous.js`、`navigation.js`、`fields.js` | 单一地球场景、飞行路径、地形采样与拾取 |
| `src/engine/stream.js`、`world-stream.js`、`vector-decode.js` | 高程与影像流送、地图矢量解码。使用 Pbf、Mapbox Vector Tile 和 Earcut |
| `src/engine/editions.js`、`subjects.js`、`heritage.js`、`map-markers.js` | 遗产几何、近景、地点卡和标记投影 |
| `assets/`、`data/` | 已处理发布资产和署名、原始数据与制作缓存。构建只复制清单中的文件 |
| `pipeline/`、`models/` | Python 地理处理、ONNX 估深、PyCOLMAP 配准、Blender 自动建模与可编辑工程 |
| `scripts/`、`tests/` | 构建、打包、模型生产、Node 测试、Python 测试和 Playwright 浏览器验证 |
| `docs/`、`reports/`、`reference/` | 设计基线与技术说明、当前实测记录、仅供内部使用的视觉参考 |
| `dist/web/`、`dist/EarthExplorer-Web-v0.11.1.zip` | 同一版的静态站点和发布压缩包 |

[项目维护索引](docs/project.md) · [当前验收](reports/status.md) · [缩放定位复测](reports/zoom-labels/review.md)。这些开发资料保存在源码目录。

## 探索世界

点「全球图鉴」可飞往国王湖、阿勒河湾、漓江、上海、悉尼等地点。想自己选位置，可以在地球上连续缩放，或在搜索框输入十进制坐标，如 `52.3728, 4.8936`（纬度在前，经度在后，西经和南纬用负数）。鼠标滚轮以指针所在位置为缩放目标。

输入地名后，先匹配内置地点和地区。选择「在全球查找」才会将关键词提交给 [Photon](https://github.com/komoot/photon)，再从结果中选择目的地。也可以直接点当地的纸质地名牌。第三方服务可能响应缓慢或临时限流，坐标定位始终在本地解析。

## 世界遗产与地标

点「世界遗产 → 新作」可直接浏览 8 项新增主体和 43 项测绘屋面。点右上角「世界遗产」按自然、文化、混合分类浏览。可以按中英文名、国家或编号查找，按当前视野中心的距离排序。「专属地标」单列有独立模型的 76 处地点（包括未列入遗产名录的地点）。在卡片下拉菜单中可以在推荐视角与原始名录坐标之间切换，也可逐处访问长城、明清故宫等系列遗产。八达岭沿开放地图中的七段石阶路径生成城墙，建有九座北段敌楼，其他长城段仅呈现地图与地形。全局搜索也收录了世界遗产。拉远后点地球上的地名直接飞近。

- [UNESCO World Heritage List · whc001](https://data.unesco.org/explore/dataset/whc001/) 本次快照共有 1,273 项，含 240 项自然、991 项文化、42 项混合遗产。6,397 个组成地点来自数据集，另两项以图卢兹圣塞尔南大教堂和泰恩科特公墓为代表点。部分中文名为检索用简译。坐标和推荐视角用于浏览，不代表遗产边界或所有子地点。
- 依照 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 提供单独的 [名录数据](assets/heritage.json)。本项目对原数据筛选字段、整理名称、舍入坐标并添加代表点。项目与 UNESCO 没有隶属或背书关系。
- 可先体验「大峡谷国家公园」「黄山」「奇琴伊察古城」「雅典卫城」和「长城」。专属造型为简化示意。其他条目按当地高程、地图和影像生成环境，缺少建筑数据时无法看清建筑，水下遗产不含潜水场景。

## Blender 批量微缩模型

[图册与 1,273 份可编辑工程](reports/subject/atlas.html) · [连续飞行实录](reports/subject/flight.mp4) · [制作与数据来源](docs/12-subjects.md) · [核验记录](reports/subject/review.md)

- 每项遗产都有基于所在地地形的区域模型。866 处含地图建筑，865 处对部分立面做了几何细化。原有 26 项和新增 8 项为单独造型。其余包含 43 项测绘屋面、779 项邻近建筑轮廓推绘与 417 项地貌或水纹。个别建筑可能选中附属建筑，尚未逐项核验。系列遗产其他组成地点沿用全球地形与地图。
- 点击地点卡上的「模型手记」，可看参考照片来源、色样和推算说明。1,104 项关联实景参考。原始照片留在开发缓存。点「近看地标」「近看建筑」或「近看地貌」进入细部，点「返回全景」回到原视角。
- [太和殿](http://127.0.0.1:8810/?site=palace)、[莲花寺](http://127.0.0.1:8810/?site=lotus)、[塞哥维亚](http://127.0.0.1:8810/?site=wh-311)、[黄山](http://127.0.0.1:8810/?site=wh-547)、[大堡礁](http://127.0.0.1:8810/?site=wh-154)可通过预览服务直接访问。
- [60 个地标的 Blender 工程](models/landmark-collection.blend) · [每项遗产单独保存](models/heritage/) · [区域细节示例](models/heritage-studio.blend)。Blender 仅用于制模，生产 Web 版和访问网站不需要安装 Blender。
- [多视角研究工程](models/photogrammetry.blend)包括五处相对尺度网格，按实验资料单独保留。

## 在一个地球上飞行

- 默认从勃朗峰山谷打开。点「漫游山谷」，从山谷升到太空，再连续下降至阿尔沃河岸。再次点击、拖动或滚轮都能中途接管。点左上角地球标志可回到初始构图。
- 点击山谷中的纸质地名牌可前往对应位置。「图层与光照」中的地貌标注开关可隐藏地名。

- 滚轮、右侧滑杆或双指连续改变视距。左拖平移，右拖或按住 Shift 拖动改变航向与俯仰。手机可在图层面板调整俯仰角。
- 点击“飞向太空”后可点“飞向地表”靠近当前目的地。点“森林河谷”“巴黎铁塔”“南针峰”可飞往其它位置。飞行中拖动或滚动即可接管。
- 单击地面读取坐标和栅格高程，双击向该点飞近。剖面沿当前纬线采样。滑动剖面下方的横条改变采样纬度。
- / 搜索，H 隐藏或恢复控件，保留手绘地名与署名，Home 复位，Esc 依次退出面板、测读与近景。探索护照保存在当前站点的浏览器存储内。
- “卫星地球”默认为一倍起伏。“手绘地球”和“高程海深”在远景放大地形，靠近后逐步回到选定比例。海深模式可查看海底。

## 范围与来源

全程使用 Three.js 0.188.0、同一场景、同一观察相机和一张连续球面地形网格。局部使用相机附近的米制坐标，按视距和视野逐步混合高程、影像和三维物体。

- 全球基底使用 NOAA ETOPO 及 NASA 合成图。在线高程来自 [Mapzen Terrain Tiles](https://registry.opendata.aws/terrain-tiles/)，影像来自 [EOX Sentinel-2 cloudless 2016](https://s2maps.eu/)。高纬约 85° 以外回到全球基底。联网浏览将向瓦片服务方发送所需瓦片坐标。
- 喜马拉雅和阿尔卑斯重点区域使用 [Copernicus DEM](https://registry.opendata.aws/copernicus-dem/)。法国重点区域叠加 [IGN](https://cartes.gouv.fr/) 航拍、河道与建筑轮廓。巴黎市政树木数据来自 [Paris Data](https://opendata.paris.fr/explore/assets/les-arbres/)，随包提供单独的 ODbL 摘录。
- 手绘地图以高程、坡度、卫星色彩及河流数据着色。使用地理坐标固定笔触、按视距加宽水道。林地和房屋以微缩模型表现，山道、屋顶和旗帜均为示意符号，不能用于导航。阿尔卑斯使用 ESA WorldCover 标定林地。其他地区综合地图地类、卫星色彩与地形分布树木，单棵植物的位置、种类和尺寸属于示意。树冠、立面、铁塔、桥梁、斗兽场、缆车站与河道整形为可视化模型。云、夜光和光照均为合成效果。近景与科学读数分开处理。
- 手绘模式按需请求 [OpenFreeMap](https://openfreemap.org/) 矢量瓦片，使用 © [OpenMapTiles](https://openmaptiles.org/docs/schema/) 和 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) 的水域、道路、土地利用、建筑和地名数据。建筑按轮廓和分部高度生成，缺少高度时使用估值。东方明珠、祈年殿、黄鹤楼、泰姬陵、悉尼歌剧院、哈利法塔、吉萨金字塔群、伊丽莎白塔、加拿大国家电视塔及东京塔使用独立设计的简化造型。
- 真实地理覆盖与精度因地而异。38 米指相机标称视距，不能代表影像精度。没有全球逐栋实景或街景。外部服务不可用时，保留基础层和已提供的路线数据。边界、小岛及测读仅供演示。
- 完整署名与条款见 [数据许可](assets/LICENSE-NOTES.txt)。构建不包含内部视觉参考图。

## 验证与维护

在项目源码目录使用 Python 3.13 安装 `requirements-dev.txt` 并安装 Playwright Chromium。先运行 `npm run build:web`，再运行 `npm run test:all`。执行 `npm run release` 会构建、验证并打包 Web 版。制作路线缓存需要准备原始地形数据，并按顺序运行 `pipeline/stream.py`、`pipeline/surface.py` 和 `pipeline/illustration.py`。日常构建直接使用项目内的处理结果。启动预览后执行 `python -X utf8 tests/world.py` 可进行联网抽测，包含地名查询、坐标、标注、缩放、城市和森林。执行 `python -X utf8 tests/heritage.py` 抽测遗产筛选、地图标记、系列遗产和专属模型。执行 `python -X utf8 scripts/check-web-release.py` 可重新解压并验证发行包。
