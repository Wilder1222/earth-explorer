# 地球探索三维场景

## 遗产微缩模型 0.11.1

从[实机图册](../reports/subject/atlas.html#directory)按名称查找，或直接在 heritage 目录打开 WH_ 加四位编号的 .blend。各地使用独立米制原点，在场景自定义属性中记录经纬度和照片文件页。可在大纲视图选择地形、建筑与细节层。进入材质色显示可以查看分区色板。

[地标集合](landmark-collection.blend) 有 60 个分开命名的造型。[区域选例](heritage-studio.blend) 供对照检查。Web 的在线街区、动态树木与光照不随 Blender 工程分发。生成流程会改写同名产物，建议将人工精修另存。详见[来源与制作方法](../docs/12-subjects.md)。


[五组未标定的多视角研究网格](photogrammetry.blend)仅供内部审阅。

## 微缩浮雕

| 可编辑场景 | 主镜头 | 细节镜头 |
| --- | --- | --- |
| [欧洲](relief/europe-atlas.blend) | [欧洲与地中海](relief/europe-atlas.png) | [意大利半岛与斗兽场](relief/europe-atlas-detail.png) |
| [勃朗峰](relief/mont-blanc-atlas.blend) | [冰川、山脊与林带](relief/mont-blanc-atlas.png) | [南针峰站房与吊厢](relief/mont-blanc-atlas-detail.png) |

欧洲模型把原始 ETOPO 60 角秒数据中的欧洲窗口投到扁球形沙盘上，放大欧洲在球面上的占比。顶点保留经纬度和原始海拔。海岸、海深颜色和山脊取自高程场，河湖来自 Natural Earth，陆地颜色混合了 NASA Blue Marble。巴黎和罗马的两座建筑分别由桁架和分层拱廊构成。两处地标的尺寸及其周边地坪经过艺术化调整。

勃朗峰场景使用 Copernicus GLO-30 高程与 ESA WorldCover 覆被数据。冰海冰川的冰裂、表碛、针叶林、南针峰站房及缆车均可在 Blender 中编辑。缆线和站房为示意造型。第 1 到 112 帧可预览吊厢运动。云海由有起伏的云顶网格和参与光照的体积材质共同构成。两份模型均内嵌岩石贴图、署名文本和两个相机，按 F12 可渲染默认主镜头。

模型使用 Blender 5.3 的 Cycles 渲染。项目根目录下可用以下命令重新生成模型与两组 PNG。准备阶段读取项目原始地理数据和岩石素材缓存，首次缺少的 Natural Earth 河湖数据会下载并核对 SHA-256。

```text
python pipeline/blender/prepare_atlas.py
blender -b --factory-startup --python-exit-code 1 --python pipeline/blender/build.py -- europe --output-dir models/relief
blender -b --factory-startup --python-exit-code 1 --python pipeline/blender/build.py -- mont-blanc --output-dir models/relief
blender -b --factory-startup models/relief/europe-atlas.blend --python-exit-code 1 --python pipeline/blender/validate.py -- europe
blender -b --factory-startup models/relief/mont-blanc-atlas.blend --python-exit-code 1 --python pipeline/blender/validate.py -- mont-blanc
```

| 场景 | 镜头与视觉目标 | 几何和地理来源 |
| --- | --- | --- |
| 微缩地球 | 三分之四侧视，非洲与地中海居右，蓝色环流位于大西洋，暖侧光带出岸壁起伏 | NOAA ETOPO 2022 高程与 NASA Blue Marble。球体可旋转检查，岸壁、环流和云的形态进行艺术处理 |
| 阿尔卑斯沙盘 | 从西南方向看向雪脊，远处冰雪、林带和近处透明水湾连续可读 | Copernicus GLO-30 地形和 ESA WorldCover 分类。勃朗峰周边地貌为模型骨架，湖湾与溪流采用独立示意布局 |

制作优先核对轮廓与构图，然后添加岩层、林冠、水体剖面和光照。两份场景的地形网格各控制在约 25 万面内，植物共享原型网格。最终 Blender 文件内嵌所需贴图。数据真实高度与模型的纵向比例分别保存。

## 文件

| 场景 | 可编辑模型 | Cycles 实渲 |
| --- | --- | --- |
| 微缩地球 | [miniature-earth.blend](miniature-earth.blend) | [主视角](miniature-earth.png) · [细节](miniature-earth-detail.png) |
| 阿尔卑斯沙盘 | [alps-diorama.blend](alps-diorama.blend) | [主视角](alps-diorama.png) · [细节](alps-diorama-detail.png) |

两份文件均在 Blender 5.3.0 独立进程中重新打开并核对。地球包含完整球形地理网格、独立海洋壳、洋流材质、植被和云团。阿尔卑斯包含独立冰川、河道、湖水实体、湖底石块与小木屋。材质节点、相机和灯光在场景内可编辑。

地球的 `elevation_meters` 与阿尔卑斯的 `source_elevation_m` 顶点属性记录高程源采样值。洋流、阿尔卑斯水系和纵向起伏属于沙盘构图。许可与署名写入两份模型的 `DATA_AND_ATTRIBUTION` 文本块，内容来自 [项目数据署名](../assets/LICENSE-NOTES.txt)。

## 重建与复验

下面的参数在 Blender 5.3.0 上验证。从项目根目录运行。将 `earth` 换成 `alps` 可生成另一份模型。

```text
blender -b --factory-startup --python-exit-code 1 --python pipeline/blender/build.py -- earth
blender -b --factory-startup models/miniature-earth.blend --python-exit-code 1 --python pipeline/blender/validate.py -- earth
```

模型为独立美术母版。源文件与渲染存放在项目的模型目录，Web 使用轻量级运行时资产。

