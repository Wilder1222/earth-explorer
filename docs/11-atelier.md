# 实景取色与遗产微缩建模 · 细节层

[实机图册与模型下载](../reports/subject/atlas.html) · [地标集合](../models/landmark-collection.blend) · [逐项 Blender 索引](../models/heritage/index.json) · [照片出处](../assets/atelier/credits.json)

## 一个编号对应什么

采用[项目的 UNESCO whc001 快照](https://data.unesco.org/explore/dataset/whc001/)，一个编号对应一个推荐落点及其周边。1,273 个落点各有本地坐标、场景文件、地形和可单独解码的细节网格。跨国或系列遗产仍以推荐位置为主，其他组成地点可以从下拉菜单访问。手绘图层上的建筑、树木、礁带和色彩有概化，适用于地理浏览。

| 已生成的内容 | 覆盖 | 如何解读 |
| --- | ---: | --- |
| 独立 Blender 工程 | 1,273 | 在 models/heritage 中按 WH_ 四位数编号保存。每项有带地理原点的本地高程曲面和细节几何 |
| 土地覆盖 | 1,264 | 有非空 WorldCover 采样。9 项缺少有效采样，保留地形和近海表现 |
| 可用实景参考 | 1,104 | 按推荐点匹配并提取颜色特征。169 项沿用分区色板 |
| 地图建筑 | 866 | 120,110 个建筑或分部。27,715 个有高度或层数，9,636 个有屋顶类型 |
| 细化的建筑分部 | 865 项共 7,108 个 | 739 项含推算开口，126 项按遗址处理压石与砌体。1466 号保留基础轮廓 |
| 地标列表 | 76 | 其中 60 处在 Blender 地标集合中单独建模，其他由既有资产及程序模型呈现 |
| 遗产推荐视角绑定的独立主体 | 26 | 与 76 处地标有交集。指主视角直接绑定的模型，不计附近或其他子地点 |

计数以源数据及编译输出为准。Web 端会遮蔽靠近独立主体的重复建筑。地图的建筑分部可能只占一幢建筑的一部分。自然、混合和文化遗产都有可能包含周边建筑。部分文化遗产周边没有足够的建筑资料。只按落点生成的山地或街区不能代表遗产主体的全部形态。

## 生产流程

1. [基础地理建模](10-editions.md)从 Overture 轮廓、高度字段、Mapzen 高程及 NOAA 海底地形建立东、北、上米制坐标，留出主要地标的空间。地图许可与署名见 [LICENSE-NOTES](../assets/LICENSE-NOTES.txt)。
2. [名录匹配](../pipeline/atelier/commons.py)用 Wikidata P757、P625、P18 寻找候选照片，按编号、距离及图片类型筛选，再查 Commons 的作者、许可和文件页面。补充候选来自英文条目首图与独立地标实体。编号相同的系列遗产可能含多处建筑，同一属性的照片未必对应镜头里的单体。原图和缩略图留在开发缓存。版权信息通过[文件页](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia)核对。
3. [图像分析](../pipeline/atelier/measure.py)过滤图标、示意图、极暗或过曝图像。对裁剪区域进行天空抑制、色类中位数统计和 Sobel 边缘自相关。只用有限的权重修改既有调色板。338 个有门窗几何的落点同时通过了重复轮廓判据，程序小幅调整窗列间距。单张图片无法确定真实开间、精确门窗数或隐蔽面的装饰。没有对全球遗产实施多视角摄影测量。需要度量级结果时，须另取有重叠视角、已授权的影像和尺度控制点，并验证对齐误差，参见 [COLMAP 多视角重建](https://colmap.github.io/tutorial)。
4. [地表分类](../pipeline/atelier/land.py)从 [ESA WorldCover 2021 v200](https://esa-worldcover.org/en/data-access) 读取 10 米分类数据的局部块，最近邻采样到 385 或 513 点宽的区域层，半宽不超过 4.8 公里。重采样的网格间距不等于原始数据分辨率。没有相应类别时不推断新的真实水体。
5. [Blender 细化](../pipeline/atelier/studio.py)依据名录简介、地区、坡向、地表类别和轮廓选择木构、砌体、拱券、窗饰等做法。按建筑外边界生成门窗、窗棂、托檐、压石。限制单个地点的面数，优先处理焦点建筑。山地与海岸增加 88,430 组树丛、岩块或水纹。树木和岩石属于美术示意。
6. [地标雕刻](../pipeline/catalog/sculpt.py)及[第二批轮廓](../pipeline/atelier/monuments.py)分别生成独立网格。莲花寺分层放样花瓣，广州塔用空间斜杆与环梁相交，太和殿的瓦垄沿重檐曲面展开。首批 52 处里 49 处有单体名称关联的实景参考，其余 3 处用所在遗产的参考配色。造型、装饰和布景均有美术简化。
7. [项目导出](../pipeline/atelier/library.py)从 Web 实际使用的两组几何流还原各地的可编辑对象。地形面使用 WorldCover 分类色，独立主体在对应地点加载。浏览器中动态生成的树木、在线路网、光照、部分旧版程序化地标不会出现在 Blender 场景中。保存前会把地点、地理原点和参考链接写入场景自定义属性。手改 .blend 尚不会自动回写网页。
8. 同一 Three.js 相机和地球网格随距离变化。地形高程与地表分类复用一个纹理采样器，局部区域和细节模型按需加载，保留最多五处缓存。卫星图和地图瓦片仍需联网。慢网络可能先显示粗略图层，极近处可能出现穿插、空缺或细节渐显。当前版本没有为名录外的所有著名地点建立独立模型。

## 复现与编辑

在项目根目录使用 Node、Python 和 Blender。Blender 脚本要求后台运行。实测版本为 Blender 5.3.0。普通网站部署只需 Web 包。以下为 PowerShell 示例。

```powershell
$env:BLENDER_BIN = 'D:/software/blender/blender.exe'
python -m pip install -r requirements-dev.txt
npm ci
npm run assets:atelier
npm run build:web
npm run preview
```

已有基础层和中间件时运行上面的命令。若从地理原始数据重建，按照 [基础层文档](10-editions.md)准备 ETOPO 并执行 npm run assets:editions，末尾会自动进入本轮流程。在线请求使用 data/raw/atelier 缓存，制作前应明确数据版本、署名和联系信息，可设置 EARTH_USER_AGENT。服务限流或网络异常时先检查缓存和下载日志。更新数据后重核覆盖数量与测试基线。

- 只看一处时，在[实机图册](../reports/subject/atlas.html#directory)中搜名称或编号，点 Blender，也可以在 models/heritage 下直接打开文件。以太和殿为例，打开 WH_0439.blend，选取独立对象并按小键盘句点居中。
- 用 npm run assets:editions -- select 439 547 生成可编辑的两地基础层与细节合并示例。npm run assets:editions -- library 会重新生成整个模型目录。批处理会覆盖生成文件，精修前请另存工作副本。
- 新增项目时先维护名录键和姿态，再录入照片关联和造型函数。近景会对前景通用楼宇做视线避让，防止挡住地标。模型周围的地形平台和楼宇高度都属于显示处理。
- 重新构建后运行 npm run release 和 python -X utf8 scripts/check-web-release.py。保持本机预览运行，再执行 tests/editions.py、tests/closeups.py、tests/heritage.py、scripts/review-subjects.py、npm run assets:subjects -- atlas、tests/subject_atlas.py。Blender 库核验入口为 pipeline/atelier/verify.py。
