# 手绘地球 · 全球地物与遗产

Web v0.8.0 · 2026-12-29

## 从轨道到街区

沿用 Three.js 0.188.0 与 WebGL2。视距、俯仰和航向共同驱动一台观察相机。地表始终用同一张球面网格，顶点位移和视点附近的米制坐标共同处理大尺度精度。跨洲航线先升高再移动经纬度，接近后预取目的地瓦片。滚轮以指针下的地表为目标。新数据逐层显现，网络延迟仍会造成先出现粗层、再出现地物的现象。影像和三维地图来自同一地理坐标系下的不同分辨率数据，不保证每条岸线或每座房屋严格重合。

1. [OpenFreeMap](https://openfreemap.org/) 的 [TileJSON](https://tiles.openfreemap.org/planet) 给出当前瓦片版本。仅采用该源返回的 HTTPS 瓦片地址。地图按视距请求 Z7、10、12、14，五个同时请求，最多保留 42 个矢量页，过期请求中止，可重试。同一处先后到达的地图、DEM 与影像独立混合。
2. [OpenMapTiles 图层规范](https://openmaptiles.org/docs/schema/) 标明水系、交通、土地覆盖、地名和建筑物的字段含义。[建筑渲染高度](https://openmaptiles.org/docs/schema/#building) 可以根据层数估计。没有渲染高度的建筑在本应用中按 6.5 米兜底。允许使用部件底高和中庭，忽略标记为隐藏的重复轮廓。屋脊、窗格、立面颜色和部分尺寸为艺术处理。遮挡专属造型的普通楼体按中心位置剔除。
3. Worker 解码 PBF，生成分层纹理与建筑索引缓冲。地表按层级混合水域、林地、裸岩、冰雪、城镇和道路。地形笔触锚定经纬度，科罗拉多大峡谷以高程分色模拟岩层，不作为岩石分类数据。树群的位置、颜色和种类依据地类、影像、纬度和高程示意。DEM 与影像沿用[连续地表](07-continuous-surface.md)的数据源和许可。
4. 通过 [Photon](https://github.com/komoot/photon) 实现主动提交的全球地名查询。输入过程中仅查本地，坐标在客户端解析。视野瓦片地址会透露大致地理位置。公共服务没有项目专属的可用性保证，线上大规模部署前应评估自托管服务。
5. 用户需要 Web 端连续缩放，当前保留现有浏览器渲染器，并将 Blender 资产按米制局部坐标接入同一场景。未引入 UE 运行时或像素流服务器。

## 名录与定位

[UNESCO DataHub · whc001](https://data.unesco.org/explore/dataset/whc001/) 依据 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 许可处理。执行 `python -X utf8 pipeline/heritage.py` 生成 [heritage.json](../assets/heritage.json)。输入为名称、类别、面积、列入年、国家代码和 components_list。没有使用图片、徽标或简介。转换补充中文检索短名、清理格式和舍入坐标。与[世界遗产名录](https://whc.unesco.org/en/list/)对照，此次数据含 991 项文化、240 项自然、42 项混合。随数据更新需要同步核对分类和测试。

- 1,271 个条目含坐标，共 6,397 条组成地点记录。默认用首个组成地点或推荐视角。系列遗产可在下拉菜单选择分散地点，保留英文名。部分精选地点的推荐视角对准山峰、峡谷或地标，可切换回名录坐标。
- 缺坐标的 868 号按[圣塞尔南大教堂](https://whc.unesco.org/document/154482)选图卢兹的代表点，1567 号按[泰恩科特公墓](https://whc.unesco.org/document/198547)选代表点，只能代表系列中的一个位置。这两项标注为代表点。名录坐标不等同于边界。
- 图鉴中 16 个专属地标为独立导览入口，部分与遗产重叠。其余遗产靠地表、地物与地图标注呈现。地图只显示有限数量的标牌，输入名称或名录编号可定位全部条目。按距离排序使用相机地表目标点与默认落点的球面距离，不需要用户设备定位。

## 专属模型

- [Blender 源文件](../assets/landmarks/heritage.blend)和[建模脚本](../pipeline/heritage_models.py)以米为单位，两座建筑分别设有局部原点。Blender 5.3 后台运行 `blender --background --factory-startup --python-exit-code 1 -P pipeline/heritage_models.py` 保留分组、构件及可编辑倒角。导出 .tri 文件每个面 21 字节，九个有符号小端整数以 2 毫米为单位，后三字节为 sRGB。浏览器接收局部东、上、南方向的坐标。源文件留在项目，发布包仅含轻量网格。
- [墨西哥国家人类学与历史研究所](https://www.inah.gob.mx/foto-del-dia/el-castillo-de-chichen-itza-arquitectura-astronomia-y-tiempo)与[奇琴伊察](https://whc.unesco.org/en/list/483/)提供大致尺寸、楼梯与建筑关系。[希腊卫城修复机构](https://www.ysma.gr/en/monuments/parthenon/)提供帕特农神庙柱列关系。残损位置、饰面、石块与细部均为微缩表达。
- [八达岭 OSM 区域](https://www.openstreetmap.org/#map=16/40.359/116.015)取名为长城、barrier=city_wall、highway=steps 的 7 段和 9 个北段防御塔楼轮廓。地图数据 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)。[独立摘录](../assets/badaling.json)按 ODbL 1.0 提供，含查询地址和原要素编号。[处理脚本](../pipeline/badaling.py)解析路径、计算敌楼位置与方向。应用沿路径对地形重新采样，把墙体与垛口贴合坡面。只展示所选段落，垛口尺寸和敌楼造型经过夸张。
- 程序造型按轮廓特征制作，供核对的地点资料包括[天坛](https://gygl.beijing.gov.cn/whgy/whgy_wsgc/201912/t20191206_885633.html)、[黄鹤楼](https://japanese.wuhan.gov.cn/wh_rywz06_2021/wh_rywz061_2021/202112/t20211201_1863940.shtml)、[泰姬陵](https://tajmahal.gov.in/the-taj-interiors.aspx)、[悉尼歌剧院](https://www.sydneyoperahouse.com/our-story)、[威斯敏斯特钟楼](https://www.parliament.uk/bigben/)、[加拿大国家电视塔](https://www.cntower.ca/)、[东京塔](https://www.tokyotower.co.jp/)、[哈利法塔](https://www.burjkhalifa.ae/)、[东方明珠](https://en.wikipedia.org/wiki/Oriental_Pearl_Tower)、[吉萨金字塔群](https://whc.unesco.org/en/list/86/)。未引入第三方建筑模型。技术资料、地理数据与第三方库署名分别见 [LICENSE-NOTES](../assets/LICENSE-NOTES.txt)、发行包内的 THREE-LICENSE.txt 和 VECTOR-LICENSES.txt。

## 精度边界

高纬度约 85° 以外回退到基础地球。地形分辨率、林地、河道和逐栋覆盖随地区与源数据而变，部分区域没有可用建筑轮廓或只有粗略高程。水下岩礁、洞穴内部、室内、历史复原和未测绘构件不在此次重建范围。38 米视距是相机参数。示意外观与测读分开，不可作为测绘或导航依据。
