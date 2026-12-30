# 交互地球的渲染选型与实测边界

调研时间为 2026 年 12 月 29 日。本次同时考虑可辨识的山脊、真实的位置和高程、轨道视角的光感、局部材质，以及在用户电脑上双击离线启动。以下是资料对比与工程判断。性能数据只来自本机运行的交付包，未将不同厂商的宣传画面当作同机测试。

## 选型结论

| 追求的效果 | 合适的方案 | 对这次交付的意义 |
| --- | --- | --- |
| 连续飞越大范围城市实景 | [Google Photorealistic 3D Tiles](https://developers.google.com/maps/documentation/tile/3d-tiles) 配合 CesiumJS 或 [NASA-AMMOS 3DTilesRendererJS](https://github.com/NASA-AMMOS/3DTilesRendererJS) | 实景网格携带高分辨率纹理，视角决定请求哪些瓦片。[使用政策](https://developers.google.com/maps/documentation/tile/policies)限制未授权缓存与离线使用。未下载、内嵌这些瓦片，也没有给用户增加密钥或计费服务。 |
| 全球高分辨率、多源地理浏览 | [Cesium Terrain](https://cesium.com/learn/cesiumjs-learn/cesiumjs-terrain/) 与 [3D Tiles](https://cesium.com/learn/3d-tiling/) | 适合大范围按视距加载。[2026 年 12 月发行说明](https://cesium.com/blog/2026/12/04/cesium-releases-in-december-2026/)列出 3D Tiles 2.0 的试用范围。自有数据可以切片或自托管。既定双发行场景下，选择按需解压精选地貌，地区切片无需本地服务。 |
| 原生桌面高端地景和大气 | UE 的 [Nanite Landscape](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-nanite-with-landscapes-in-unreal-engine) 与 [Sky Atmosphere](https://dev.epicgames.com/documentation/en-us/unreal-engine/sky-atmosphere-component-in-unreal-engine) | 适合复杂近地几何、虚拟阴影和行星尺度空气透视。可作为原生应用的画面标杆，不能直接作为本项目的离线 HTML 引擎。 |
| 多视角采集的细小结构 | [分层 3D 高斯研究](https://arxiv.org/abs/2406.12080) 与 [Cesium 2026 分层高斯实践](https://cesium.com/blog/2026/04/27/3d-gaussian-splats-lod/) | 重建依赖多视角覆盖。南针峰保留可开关的合成训练实验，地形测读仍走独立高程场。全球没有这样的多视角素材，未把高斯层外推到世界各地。 |
| 自定义实时地球与实体地形剖面 | [Three.js WebGPURenderer 与 WebGL2](https://threejs.org/manual/pages/webgpurenderer)，TSL 着色，分层 DEM | 采用。能从一个资产清单和一种材质逻辑交付两版，海底和陆地都能点选，图表与几何可以直接共享高程。npm 查询稳定版为 0.188.0，已安装、精确锁定并验证 lockfile 完整性标记。 |
| 云海和地平线光晕 | [Takram 地理渲染](https://github.com/takram-design-engineering/three-geospatial) 与[体积云渲染路径](https://github.com/takram-design-engineering/three-geospatial/blob/main/packages/clouds/README.md) | 高阶方案包含预计算散射、光线步进和时域处理。这里采用独立云壳、同源偏移云影、视角相关的光学厚度衰减和空气透视近似。没有接入 Takram，没有宣称模拟多次散射或完整体积云。 |

## 已落地的画质与空间精度

1. 轨道模式把昼夜、海面反光、云影、夜光、光晕分开计算。光源相对视角调节，云层沿经度漂移。静态影像来自不同时间，不能用于判断天气、太阳位置或当前人口分布。[NASA 蓝色弹珠地表](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-map/) · [云图](https://science.nasa.gov/earth/earth-observatory/the-blue-marble-true-color-global-imagery-at-1km-resolution/) · [夜光](https://science.nasa.gov/earth/earth-observatory/earth-at-night/maps/) · [媒体使用指南](https://www.nasa.gov/nasa-brand-center/images-and-media/)
2. 地形使用 [NOAA ETOPO 2022 冰面版](https://www.ncei.noaa.gov/products/etopo-global-relief-model)。全球采样从 2160 × 1080 升到 4320 × 2160。格网间距从 10′ 缩到 5′，采样量变为四倍。球面采用六面四叉树，有屏幕尺寸阈值、滞回、邻级约束及边缘缝合。几何密度低于原始测读网格。高程海深模式保留负海拔几何，采用独立分层设色和较亮的补光。
3. 珠峰区域来自 [Copernicus GLO-30](https://registry.opendata.aws/copernicus-dem/) 四幅 DSM，以双线性重采样至 768 × 515。阿尔卑斯有独立的原始与水面调整字段。其余八个样区读取 ETOPO 60″ 源。任意点可临时生成 5′ 来源的局部模型，按中心纬度近似平面距离，跨日期线环绕，极区有投影畸变。现场读数表示采样值，不能替代标石测量或航海水深。
4. 雪岩分界使用高程、坡度和多尺度凸凹估计，颜色与地质侧壁仅供视觉识别。剖面线随网格横行移动，曲线独立采样，指示点随光标同步。地标微缩尺度、植被高度和比例增强与米制读数分开。
5. 采用本地 GZip 和按需区域包。来源和哈希见 [atlas.json](../assets/atlas/atlas.json) 与 [geography.json](../assets/geography/geography.json)。原始 NASA 云图的旧站点握手失败后，通过镜像取得该文件，原站、镜像和校验值都已记入数据清单。发布包不含内部参考图。

## 适用范围

当前适用于桌面互动地球与地表展示，地球到区域使用相机靠近后切换独立模型。若目标转为从轨道连续飞到街道并查看实景建筑，需要新增有授权的高分辨率区域网格或在线数据服务。全球街景、逐栋建筑、实时气象和用于测绘的判界均不在此版交付范围内。

[实机验收记录](../reports/zoom-labels/review.md)
