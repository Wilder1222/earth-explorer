# 地球探索 3D Gaussian Splatting 技术调研

2026-12-09 · 按可部署的在线 Web 方案评估。当前成果为来源核对、项目源码检查和独立浏览器小样。

后续实施采用 Brush 在本机训练 Blender 多视角样板。项目接入见[南针峰高斯样板实现](../src/engine/splat-pilot.js)。

## 技术选择

保留 Three.js 的全球 DEM 地球、地标网格和地理拾取。在选定的景点近景中，用高斯泼溅补充静态岩壁、细碎地表和植被的外观。云、水和缆车继续由场景实时绘制。全球浏览要求连续旋转、数值准确的高度和统一地表查询，局部场景才需要高密度的视觉细节。

3DGS 用带中心、方向、尺度、透明度和颜色的三维高斯表示场景，按相机视角投影、排序并合成。标准重建优化的是观测到的外观。训练光照通常被烘入结果，视角相关颜色可以再现部分反射变化，可重新打光的材质、可靠的表面距离和碰撞需要额外数据。单张概念图还缺少背面和遮挡区的观测。项目的地形和坐标应继续以 DEM 和测量数据为准。[原始论文](https://repo-sam.inria.fr/fungraph/3d-gaussian-splatting/) · [Apple SHARP](https://github.com/apple-aiml-research/ml-sharp)

## 生成路线

| 输入 | 产物与操作 | 项目用途 |
| --- | --- | --- |
| 现有 Blender 母版 | 多机位渲染 RGB、模板遮罩，直接导出相机内外参，可从网格生成初始点云。Nerfstudio Splatfacto / gsplat 优化后导出高斯 PLY，再压缩为 SPZ。 | 首选。以南针峰站区邻近的岩壁和坡地为样板，可控制现有艺术风格、坐标和相机覆盖。 |
| 实拍照片或视频 | 多方向重叠拍摄，COLMAP 求位姿与稀疏点，再做 3DGS 优化。加入测量控制点或已知尺度，将模型对齐到地理坐标。 | 未来补入真实景点。背面覆盖、采集授权、漂浮噪点、树叶摆动和水面是主要生产变量。 |
| 单张概念图 | SHARP 推理得到靠近原机位的三维高斯，可用小幅视差评估构图。 | 内部风格预演。正式地理场景使用有可核验几何或多视角覆盖的数据。 |

训练用相机建议从三个高度采样约 80–120 个视角，另留一组未参加训练的镜头。裁出一个可清晰定界的静态子场景，遮罩天空、水面、动态云和吊厢。保留 Blender 的资产局部坐标、相机位姿、裁切范围和输出转换矩阵。可用 Nerfstudio 数据解析器的初始 PLY 路径，导出时核对自动归一化、训练坐标、Three.js 轴向以及科学高度和视觉夸张之间的换算。当前这台机器识别到 Intel Arc，优先将 CUDA 训练放到可用的 NVIDIA GPU 作业上。gsplat 许可为 Apache-2.0。选用原论文训练实现时，要遵循其研究和评估用途许可。[Nerfstudio 数据约定](https://docs.nerf.studio/quickstart/data_conventions.html) · [初始点云读取源码](https://github.com/nerfstudio-project/nerfstudio/blob/main/nerfstudio/data/dataparsers/nerfstudio_dataparser.py) · [Splatfacto](https://docs.nerf.studio/nerfology/methods/splat.html) · [gsplat](https://github.com/nerfstudio-project/gsplat) · [Inria 许可](https://github.com/graphdeco-inria/gaussian-splatting/blob/main/LICENSE.md)

## 浏览器路线

| 方案 | 接入条件 | 使用时机 |
| --- | --- | --- |
| Three.js r187 的 `GaussianSplat` 与 `SPZLoader` | 沿用项目的 `WebGPURenderer`，支持 WebGPU 和该渲染器的 `forceWebGL` 路径。局部资产由项目清单延迟加载。分区、LOD、缓存和跨对象混合需要实测或额外实现。 | 单景点首选，依赖和重构量小。[Three.js 文档](https://threejs.org/docs/pages/GaussianSplat.html) · [SPZLoader](https://threejs.org/docs/pages/SPZLoader.html) |
| Spark 2.4.0 与 RAD | 预构建细节树，浏览器按页获取 RAD 内容，支持单文件 HTTP Range 或 RAD/RADC 分块。Spark 的官方接入示例使用 `WebGLRenderer`，与项目当前渲染器接口不同。 | 单景点达到收益、大区域超出整包预算时评估。先在独立景点视图比较加载、帧时间和透明层排序。[Spark LOD 文档](https://sparkjs.dev/docs/lod-getting-started/) · [Spark 渲染器文档](https://sparkjs.dev/docs/spark-renderer/) |
| PlayCanvas SuperSplat 与 Streamed SOG | 独立查看器路线。预处理输出空间分块及多档细节，可嵌入体验页面。 | 适合快速验片和对照，不需要迁移项目主引擎。[Streamed SOG](https://developer.playcanvas.com/user-manual/gaussian-splatting/building/lod-streaming/) · [嵌入查看器](https://developer.playcanvas.com/user-manual/supersplat/developers/embedding/) |
| Radix | 与当前 `WebGPURenderer` 同类的 TSL 方案，可跨多个 splat 对象排序。本次 npm 查询版本为 0.0.1，WebGL2 排序走 Worker。 | 需要同场景多对象统一排序时跟踪评估。[Radix 文档](https://sparkjs.dev/radix/docs/ref/overview.html) |

源资产存档使用高斯 PLY，交换和首个景点交付使用 SPZ。正式产物锁定 SPZ 版本、坐标约定和读取器版本。SPZ v4 可存地理参考扩展，但项目 r187 的 `SPZLoader` 源码会跳过供应商扩展。因此将原点、轴向、尺度和偏移写入独立景点清单，项目代码显式读取。小样验证的文件为 SPZ v2。是否选用 v4 需用真实样本另验解码和体积。[Niantic SPZ 规范](https://github.com/nianticlabs/spz) · [Three.js r187 解码源码](https://github.com/mrdoob/three.js/blob/r187/examples/jsm/loaders/SPZLoader.js)

## 线上部署结构

```text
Blender / 实拍 → GPU 训练和清理 → 高斯 PLY 归档 → SPZ 或多级分块
                                                ↓
                                   HTTPS 对象存储 / CDN
                                                ↓
        Three.js 全球地形 → 景点相机范围内按需加载并渲染局部高斯
                ↓
         DEM / 地标代理继续提供坐标、高程、拾取
```

首版用静态站点、公开只读资源和带内容版本的 URL 即可。用户打开地球时只取原有全球资源，进入景点后才请求对应 SPZ。景点清单保留坐标锚点、局部到场景的变换、包围范围、格式版本、体积、哈希、来源与许可。岩壁的高斯表现和用于拾取的代理需分开，测试与地标、雾、玻璃的遮挡。开始使用流式 RAD 时，单文件部署须验 HTTP 206、`Content-Range`、CORS 和缓存。也可分发独立 RADC 块。若后续支持用户上传和生成，再为训练、转换及发布任务设作业队列。

## 已验证与首轮验收

在本机 Intel Arc、Edge 158.0.4370.61、项目锁定 Three.js r187 上，用临时 HTTP 小样加载一个含 4 个合成高斯的 SPZ v2。正交相机两个视角均通过，WebGPU 和强制 WebGL2 均有可见高斯像素。前景不透明蓝色网格遮挡检查通过，WebGL2 返回 0 GL 错误。该小样用于确认解码、绘制与基础合成，尚无景点级样本的包大小或帧率实测。

下一步用同一相机路径对照纯网格、混合 3DGS、Blender 参考渲染。检查留出视角中的岩壁细节、边缘漂浮、视角切换闪烁以及缆车被山脊遮挡的正确性。记录首个画面和景点细节就绪时间、下载量、1080p 帧时间 P50/P95、内存与反复进出景点后的释放情况。建议把首轮工程预算设为单景点压缩资源不超过 15 MB，稳定 30 FPS 对应 33.3 ms 帧时间预算，WebGPU 向项目的 60 FPS 目标推进。以上为验收目标。项目的科学坐标查询应在两种视觉表现中返回一致结果。
