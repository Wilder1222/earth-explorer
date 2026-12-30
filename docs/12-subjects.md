# 手绘微缩地球的主体与多视角建模

[实机图册](../reports/subject/atlas.html) · [飞行实录](../reports/subject/flight.mp4) · [三维工程](../models/heritage/) · [验证记录](../reports/subject/review.md)

## 交付范围

本批沿用[项目锁定的遗产快照](https://data.unesco.org/explore/dataset/whc001/)。遗产编号、遗产的全部组成地点、具体建筑这三个层级应当分别计数。每份工程以一个推荐点为中心。工程文件或几何数据不同，只能说明独立产出，不能据此判定每件作品都正确还原了主体。

| 手记中的来源 | 数量 | 对应的真实资料 | 仍需核对 |
|---|---:|---|---|
| 既有独立造型 | 26 | [上一版覆盖说明](11-atelier.md) | 首选视角中的代表性建筑，未覆盖全部子项 |
| 新增独立造型 | 8 | 结构特征、地图轮廓、可用高程与参考资料 | 柱式、比例、塔尖、砌块经过艺术化设计 |
| 测绘屋面 | 43 | 法国 34、荷兰 9 个地表与地面高程对应窗口 | 树冠混入、边界截断、门窗与檐下结构推绘 |
| 轮廓推绘 | 779 | 以建筑用途、面积、名称与距离选择邻近轮廓，保留平面，按可用数据恢复分段高度 | 自动选择可能落到附属或普通建筑，缺测高度和装饰为推算 |
| 地方地貌 | 393 | 高程、坡向、坡度、地表覆盖和山脊起伏 | 仅表达环境，不能充当考古遗址或建筑的复原 |
| 礁带与水纹 | 24 | 可用海床高程、水域、Natural Earth 礁线 | 表层纹理示意，未建立真实海底珊瑚模型 |

在「世界遗产」点击「新作」查看 51 个单独造型和测绘屋面。直接进入[圣米歇尔山](http://127.0.0.1:8810/?site=wh-80&near=1)、[尼姆方形神殿](http://127.0.0.1:8810/?site=wh-1569&near=1)、[大堡礁](http://127.0.0.1:8810/?site=wh-154&near=1)后可返回全景。输入名称、编号或“测绘屋面”“轮廓推绘”“AI估深”可查找不同资料类型。点「模型手记」看原始照片链接与推算提示。浏览时主相机、地球网格和坐标系不更换，某些地块有网络延迟和细节渐显。

## 资料采集与约束

1. [地理检索](https://www.mediawiki.org/wiki/API%3AGeosearch)限定在 Commons 文件命名空间，合并坐标、分辨率、作者、授权和缩略图信息。筛掉非照片文件、部分图解和无许可资料。建筑周边搜索 550 米，其他地点可达 4,500 米。坐标可能指向拍摄对象，不能直接用作相机位置。资料先存于本地。遇到 429、403、服务忙等条件停止该批，遵守服务返回的等待要求。逐图出处保存在 data/raw/subject/photos 目录，配准采用的来源还见[研究记录](../reports/subject/multiview.json)。
2. 单图分支复用之前通过名称或标识符关联的参考照片。本轮对剩余遗产中 1,078 项计算相对深度。采用 [Depth Anything V2 Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small) 的[固定版本量化 ONNX 权重](https://huggingface.co/onnx-community/depth-anything-v2-small/tree/4472b7362082ad9968fee890ca0f1e5aca36b93d/onnx)，下载时校验 SHA256。可用深度层次和横向边缘统计仅对艺术化饰边及细部节奏提供弱提示。单幅图像没有可靠尺度或背面信息。
3. 多视角分支使用 [PyCOLMAP](https://colmap.github.io/pycolmap/index.html) 在 CPU 上提取特征、穷举匹配小组相片及估计相机位姿。稳定点需要至少三个视角且重投影误差不超过 1.8 像素。组内至少 100 个稳定点、相机方向跨度超过 10°、重投影误差均方根小于 1.9 像素才进入融合。近乎重复的角度仍可能通过，尼姆的一组在人工检查后排除。
4. 用稳定点与预测逆深度拟合仿射尺度。排除斜率非正、相对中位残差大于 10.5% 的相机。投影到第二相机，检查基线及 3.6% 深度一致性，滤除远离稀疏点云的样本，再对注册视角做遮挡筛选和局部三角化。保留相对点云及细部片段，独立保存为[研究工程](../models/photogrammetry.blend)。这些片段不能被当作经纬度配准的完整建筑。推广需要经过授权的重叠照片、相机内参、可靠同名控制点以及独立检查点。现阶段没有把未校准片段并入地球。
5. 米制几何分支使用 [IGN LiDAR HD](https://geoservices.ign.fr/sites/default/files/2025-03/DC_LiDAR_HD_1-0.pdf) 与 [AHN](https://www.ahn.nl/open-data) 地表和裸地格网。按 EPSG 2154 或 28992 投影并校正网格方向，地面高程在外缘渐混入原 DEM，地表减地面得到相对高度。按地表类别与局部粗糙度抑制植被，按屋脊和边界加密，再剔除跨过大空洞的三角面。0.5 米指输入像元间距。数据按显示尺度简化，平面定位及精度不保证达到 0.5 米。共 52 项合入局部地面采样，其中 43 项提取屋面。两者不能相加。实际 WMS 或 WCS 请求在[逐项记录](../reports/subject/register.json)中。
6. [Blender 批量装配](../pipeline/atelier/library.py)把主体、周边轮廓、地表、立面及植被分别保存为可编辑网格。主体原点按东、南、上存放，Blender 转为东、北、上。WH11 字节流采用相对原点的有符号 16 位坐标，面索引为 32 位。地球端统一解码原地形、细节和主体三路数据，用同一地表高程、同一材质系统、同一光照和阴影。避免在主体上叠加原轮廓或在线街区的重复建筑。
7. 对比过 [TRELLIS.2](https://github.com/microsoft/TRELLIS.2) 等生成式几何工作流。单图生成的遮蔽面不能证明真实结构。本次以可重复计算的配准误差与实测地形为依据，保留单独的艺术化补绘层。没有调用付费重建 API。

## 复现

Web 构建只读已生成资产。模型生产依赖 [0.10 准备步骤](11-atelier.md)、Blender 5.3.0 及 Python 3.13。用独立环境安装 requirements-subjects.txt，或沿用本机已有的 data/.libs/subject 与 data/.libs。可通过 BLENDER_BIN、PYTHON_BIN 指定程序，通过 EARTH_USER_AGENT 提供符合服务要求的联系信息。各命令均从项目根目录运行。

| 命令 | 作用 |
|---|---|
| `npm run assets:subjects -- inventory 344 345` | 按编号补齐缺失的照片目录。省略编号时覆盖本批遗产 |
| `npm run assets:subjects -- acquire 344 345` | 基于已有目录下载通过筛选的候选缩略图并配准。遇限流返回 75 |
| `npm run assets:subjects -- reconstruct 344 345 80 81 601 1569` | 使用本地照片和缓存。重新生成研究工程和图册 |
| `npm run assets:subjects -- survey` | 补取法国和荷兰支持区域的测绘高程 |
| `npm run assets:subjects -- rebuild` | 计算单图特征、生成主体、打包、重建和检查 Blender 工程。附加编号时复用已有估深，重算指定几何，再刷新项目库 |
| `npm run assets:subjects -- check` | 核对覆盖关系和二进制可解码性 |
| `npm run assets:subjects -- atlas` | 更新内部图册与逐项数据表 |
| `npm run release` | 构建、测试并打包 Web 版本 |
| `python -X utf8 scripts/check-web-release.py` | 解包、逐文件比对并从解压目录执行浏览器测试 |

处理时使用固定的本地照片集。若替换同一编号下的照片，应另存该编号的 align 缓存并重建，防止相同张数沿用旧配准。已保存的 Blender 工程有人工修改时，先保留独立副本。更新生产库的脚本在遇到哈希差异时停止保护手改稿。截图与飞行录像由 tests/subjects.py 和 scripts/review-subjects.py 在本地预览服务上生成。测试计数针对本次数据快照。

## 造型参考

- 拱券、柱廊与神庙参照[加德桥](https://pontdugard.fr/en/discover/monument)、[尼姆方形神殿](https://www.maisoncarree.eu/wp-content/uploads/2012/09/Eternelle_jeunesse.pdf)、[塞哥维亚旅游局](https://www.turismodesegovia.com/es/acueducto/arquitectura-civil/obras-de-ingenieria/acueducto)及当地地形。
- 教堂与其他主体参照[科隆大教堂](https://www.koelner-dom.de/erleben/der-dom-in-zahlen)、[沙特尔大教堂](https://www.cathedrale-chartres.org/wp-content/uploads/2025/11/Fiche-KT-Francais.pdf)、[法隆寺五重塔](https://horyuji.or.jp/en/garan/gojyunoto/)、[胡马雍陵](https://whc.unesco.org/archive/advisory_body_evaluation/232.pdf)、[蒂卡尔](https://whc.unesco.org/en/list/064/)。
- 其他地标参考[伦敦眼](https://support.londoneye.com/hc/en-us/articles/213233005-What-is-the-London-Eye)、[卢浮宫](https://musee.louvre.fr/en/explore/the-palace/a-pyramid-for-a-symbol)、[泛美金字塔](https://transamericapyramid.com/transamerica-pyramid)、[纽约古根海姆博物馆](https://www.guggenheim.org/wp-content/uploads/2025/04/250417_VE_VisitorGuide_v04.pdf)、[迪拜帆船酒店](https://www.visitdubai.com/en/places-to-visit/burj-al-arab)、[卡延塔](https://www.visitdubai.com/en/places-to-visit/cayan-tower)、[上海环球金融中心](https://english.shanghai.gov.cn/en-CityTour/20231226/c3c795cf933a43b7a2538a372980d24f.html)、[印度之门](https://mumbaicity.gov.in/en/tourist-place/gateway-of-india/)。
- [地图、照片及地形许可](../assets/LICENSE-NOTES.txt)。本机研究使用的原始照片、模型权重和多视角网格没有进入发布包。
