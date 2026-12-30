# 挪威纸地图浮雕场景 · 技术调研

2026-12-09 · 依据用户提供的纸地图微缩图，面向 Blender 母版和地球探索在线 Web。

2026-12-10 更新 · 本文记录早期挪威纸图概念。整个项目的美术设计以[微缩浮雕模型规范](../docs/05-relief-model-style.md)为准，提取山体、岩层、植被和地标的造型原则，用于立体地球与区域场景。

## 图像拆解

参考图的实体感来自纸、山体和桌面的接触关系。薄纸保留印刷网格和大字号衬线地名，青蓝水系把平面地图和凸起的地形连在一起。山体上有暖光下的苔草、冷灰岩壁和分层的针叶树。暖侧光沿地形拉出长阴影，红屋与瀑布提供大小参照。首张主图应优先还原这些可检查的特征。

建议把 **挪威全国总览** 和 **哈当厄尔区域近景** 做成可切换的两个比例。全国层表现西海岸的峡湾、海岛、斯堪的纳维亚山脉和邻国淡色印刷线。近景首选 **Eidfjord—Måbødalen—Vøringsfossen**。官方景观路线描述了从高原经峡谷到峡湾尽头的村庄，适合用一条画面动线贯穿瀑布、岩壁、林带和水面。坐标以正式地理数据为准，旅游页的景点定位用于初定位。全国层保留瀑布地标，完整水流效果在近景展开。参考图中的木板教堂可以指导建筑风格，具体历史地标依实际位置另建。 [挪威国家景观路线](https://www.nasjonaleturistveger.no/en/routes/hardangervidda/) · [Vøringsfossen 官方景点页](https://www.nasjonaleturistveger.no/en/routes/hardangervidda/voringsfossen/)

## 从参考图到可编辑场景

| 目标 | 推荐实现 |
| --- | --- |
| **真山体和峡湾** | 用 Kartverket DTM 10 构国家和区域骨架，近景核对覆盖后裁用 DTM 1。配合 N50 海岸、河湖、地名和道路矢量。将坐标统一到区域米制投影，记录高程基准和来源。用同一几何边界裁切地形和纸上印刷图形。保留真实高度字段，显示层独立加纵向夸张和岩壁微位移。 [Kartverket 地形数据](https://www.kartverket.no/api-og-data/terrengdata) · [DTM1 GeoTIFF Atom 服务](https://data.norge.no/nb/data-services/df1adc4b-7575-351a-b9d4-4891decc8b16/dtm1-atom-feed-tjeneste) · [N50 数据与许可](https://kartkatalog.geonorge.no/metadata/uuid/ea192681-d039-42ec-b1bc-f3ce04c189ac) |
| **纸张、桌面与印刷** | 给纸做薄实体、边缘轻微翘曲、粗糙度和细纤维法线。按地理矢量在纸平面排版海陆、河湖和地名。低对比浅色墨线让位给浮雕，海水以低饱和蓝绿连接纸上水域与峡谷水面。用实际几何与光照形成山体压在纸上的阴影。 |
| **岩层、苔草与林带** | 地理起伏决定轮廓，坡度、海拔和覆盖掩码决定裸岩、雪和低地植被。叠加少量条带式岩层位移和高频法线。针叶林用 Poisson Disk 分布和多个实例原型，苔草用近景少量几何块配粗糙度与法线。批量生成其他国家时可以评估 Houdini HeightField Erode 的坡面侵蚀和流向遮罩，控制在视觉详细层。 [Blender 分布节点](https://docs.blender.org/manual/en/5.3/modeling/geometry_nodes/point/distribute_points_on_faces.html) · [SideFX HeightField Erode](https://www.sidefx.com/docs/houdini/nodes/sop/heightfield_erode.html) |
| **瀑布和落水雾** | 根据地形和水系放置水流中心线，分别制作上游、落瀑、落水区和下游。Web 上以贴崖曲线网格和沿切线滚动的双层水纹实现连续水带，落点加泡沫、飞沫与透明雾，水面反光用材质控制。英雄镜头可在 Blender 做局部液体缓存，再离线渲染或烘焙短循环序列。 [Blender 液体网格](https://docs.blender.org/manual/en/5.3/physics/fluid/type/domain/liquid/mesh.html) |
| **摄影用光** | 第一张用约 40°–50° 的斜俯视，暖色区域主光从侧后掠过山脊，弱冷色补光保留岩壁走势，阴影落到纸上。构图用对角线连接高原、瀑布和峡湾，轻景深把注意力留在岩壁与红屋。Blender Cycles 出视觉母版，EEVEE 做快速看样，Web 使用可兼容的材质和经比对的灯光。 |

Kartverket 的 DTM1 Atom 服务和 N50 元数据列出 CC BY 4.0。高程应核对实际现行分发项，保留具体瓦片、下载日期、许可证和高程基准。旧版同名条目存在不同许可和 NN54 高程基准，也有公开的 DTM 10 全国格网，生产时按具体条目核对。Copernicus GLO-30 可用于粗层或缺口，其产品文档定义为 DSM，补入时单独记录来源与高程基准。 [Kartverket 旧数据目录例](https://kartkatalog.geonorge.no/no/metadata/fd851873-f363-46f9-9fc6-bb1b403575df) · [Copernicus DEM](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)

用官方路线给出的坐标实际调用 Kartverket 高程 API。Vøringsfossen 的采样点返回 608.65 m，Eidfjord 的采样点返回 24.23 m，两个响应均注明 `datakilde: dtm1`。这确认了两个控制点的 DTM1 覆盖，整块区域的覆盖范围和瀑布上下端仍需检查原始瓦片。 [瀑布控制点响应](https://ws.geonorge.no/hoydedata/v1/punkt?koordsys=4326&nord=60.42669&ost=7.251631) · [Eidfjord 控制点响应](https://ws.geonorge.no/hoydedata/v1/punkt?koordsys=4326&nord=60.455155&ost=7.092544)

## 现行技术选择

- **Blender 5.3 + Geometry Nodes + Cycles 为主。** Blender 官网列出 5.3 于 2026-11-10 发布，项目本机已安装 5.3.0。5.3 增加 EEVEE Material Lighting Nodes，可快速调岩壁和植被的受光风格。Web 端迁移时以 PBR 纹理与 Three.js TSL 重建效果，复杂 Blender 材质可烘焙。 [Blender 5.3 发行页](https://www.blender.org/releases/5-3/) · [EEVEE 5.3 文档](https://developer.blender.org/docs/release_notes/5.3/eevee/)
- **Three.js r187 负责交互。** 用地形网格、地标实例、动态瀑布和独立的 DEM 查询。景点切换时按需加载分区 GLB，使用 `EXT_meshopt_compression`、KTX2 和实例化降低传输、纹理解码及绘制开销。用当前 `WebGPURenderer` 的 WebGPU 与 WebGL2 两条路径验收，纸张接触阴影可烘焙，其他动态遮挡由运行时生成。首版服务只需静态站点与对象存储。 [Three.js WebGPURenderer](https://threejs.org/manual/pages/webgpurenderer) · [GLTFLoader](https://threejs.org/docs/pages/GLTFLoader.html) · [InstancedMesh](https://threejs.org/docs/pages/InstancedMesh.html)
- **3DGS 保留给有明确视觉增益的静态近景。** Blender 5.3 支持原生导入 PLY/SPZ、用 Geometry Nodes 操作高斯点云并在 EEVEE、Cycles 中渲染。官方注明这一版支持导入，导出仍需外部工具。项目已经用真实训练的南针峰 PLY 复验原生导入。传统 3DGS 可保留扫描岩面和苔藓的外观，建筑硬轮廓、地图文字、瀑布动效和地形测读继续采用可单独控制的资产。样板对照中高斯的复现稳定，但近看有软化，纸地图场景的视觉提升优先来自地形造型、光照和材质。 [Blender 5.3 高斯文档](https://developer.blender.org/docs/release_notes/5.3/rendering/#3d-gaussian-splats) · [南针峰高斯样板实现](../src/engine/splat-pilot.js)
- **生成式 3D 用于道具草模。** TRELLIS.2 能从参考图生成带 PBR 材质的资产，可测试独立小木屋和装饰道具。地形用有地理坐标的矢量和高程，真实建筑用可核验的多视角素材或手工建模。 [Microsoft TRELLIS.2](https://github.com/microsoft/TRELLIS.2)

## 样板验收

1. **先定地貌和构图。** 抽取 Eidfjord 与瀑布一带的 DTM、海岸和水系。出纸面三分之四视角、俯视与峡谷反打三张实渲。三张图上的峡湾、瀑布及岩面投影应连贯。
2. **再定材质和动态。** 同机位对比纸张反光、阴影长度、近景苔草与瀑布落点。围绕沙盘转一圈检查印刷层、模型边缘和瀑布厚度，优先控制漂浮、穿插和半透明排序。
3. **最后迁移 Web。** 相机、地标坐标与地理查询共用同一配置。统计首屏体积、细节就绪时间、视口尺寸、旋转时 rAF P50/P95 和多次进出后的内存。建议首轮沿用 1080p 视口下 P95 帧间隔 ≤33.3 ms 的样板门槛，并记录相机轨迹和硬件。挪威版画质、体积与帧率需用实际场景测定。
