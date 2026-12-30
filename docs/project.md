# 地球探索 · 0.11.1 维护索引

当前交付物为 [Web 发行包](../dist/EarthExplorer-Web-v0.11.1.zip)。本地运行目录为 `dist/web/`，二者是同一版。运行时只需支持 WebGL2 的浏览器和静态 HTTP 服务，在线地图细节需要网络。Blender 与 Python 在素材生产和测试阶段使用，网页不依赖 UE 或常驻 Python 业务服务。

## 从操作到画面

1. [页面入口](../src/index.html) 加载 [app.js](../src/app.js)。原生 JavaScript 模块和 CSS 管理搜索、地点卡、鼠标与触控。Vite 8.4.1 构建，依赖由 [锁文件](../package-lock.json) 固定。
2. [continuous.js](../src/engine/continuous.js) 用 Three.js 0.188.0 和 WebGL2 管理连续地球。[navigation.js](../src/engine/navigation.js) 计算相机运动，[fields.js](../src/engine/fields.js) 处理地形采样。缩放沿用同一场景、相机和地球网格。
3. [stream.js](../src/engine/stream.js) 和 [world-stream.js](../src/engine/world-stream.js) 按视野加载数据。Pbf 和 Mapbox Vector Tile 解码矢量瓦片，Earcut 对多边形做三角剖分。GLSL 着色器处理地貌、水体、光照和手绘质感。
4. [subjects.js](../src/engine/subjects.js) 与 [editions.js](../src/engine/editions.js) 管理遗产近景。排查缩放图标时从 [map-markers.js](../src/engine/map-markers.js) 和 [map-names.js](../src/engine/map-names.js) 入手，参照[定位复测](../reports/zoom-labels/review.md)。

## 文件归属

| 路径 | 用途与维护方式 |
| --- | --- |
| src/ | 浏览器应用和渲染源码。修改后重新构建 |
| data/ | 高程、影像、测绘输入与中间数据。保留原始数据和重建所需缓存 |
| pipeline/ | Python 地理处理与建模。catalog、atelier、subject 处理目录和主体，blender 制作浮雕场景 |
| assets/ | 处理后供网页使用的资源和来源信息。发布范围由构建脚本控制 |
| models/ | [Blender 工程与实渲](../models/README.md)。heritage 存分项工程和校验索引，relief 存区域沙盘 |
| scripts/、tests/ | 生产、构建、打包脚本和 Node、Python、Playwright 测试 |
| docs/、reports/ | 设计依据、专题研究和[当前验证记录](../reports/status.md) |
| reference/、.agents/ | 内部参考与开发工具，均不进入发行包 |
| node_modules/、dist/ | 本地依赖和可重建的交付物，避免直接修改 |

生产流程使用 NumPy、SciPy、Rasterio、Shapely 和 pyproj 处理地形与地理坐标，通过 Blender 的 Python 接口批量生成可编辑模型。部分地点使用 ONNX 估深或 PyCOLMAP 多视角配准。各地点的数据质量不同，分项文件数量不能说明重建精度。详见[主体制作说明](12-subjects.md)。

## 常用操作

在项目根目录执行 `npm ci` 安装锁定依赖，再执行 `npm run build:web` 和 `npm run preview`。访问 [本地预览](http://127.0.0.1:8810/)。Python 依赖见 [requirements-dev.txt](../requirements-dev.txt) 和 [requirements-subjects.txt](../requirements-subjects.txt)。

发布使用 `npm run release` 完成构建、测试和打包，再运行 `python -X utf8 scripts/check-web-release.py` 检查压缩包并复测。确认新版通过后再清理旧包。部署时只上传 dist/web 的内容或同版压缩包的解压内容。

[产品基线](01-product.md) · [架构基线](02-architecture.md) · [实施基线](03-implementation.md) · [连续地表](07-continuous-surface.md) · [全球数据](09-world.md)
