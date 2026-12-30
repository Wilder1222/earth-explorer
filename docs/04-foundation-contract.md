# P0/P1 基础能力实施契约 v0.2

> 本文保留设计基线。现行 Web 版技术选型和目录以[项目维护索引](project.md)为准。


本文记录 v0.2 基线。v0.3 的当前构建命令、实际浏览器结果与数据规格见 [实施报告](../reports/status.md) 和 [README](../README.md)。

本轮保留产品、美术、双发行要求，先完成技术基础，不扩张知识功能。基线仍为 docs/01–03。

## 决策与接口
- 同一应用代码，两种 transport。manifest schemaVersion=1：资产 ID → file, pack, bytes, sha256, quality, source。离线按需加载相对路径经典 JS，内存解码；Web fetch。并发去重、失败重试、释放、长度校验；浏览器支持 SubtleCrypto 时校验 SHA-256，否则仅长度检查，构建测试始终计算 SHA-256。当前没有 LRU、GLB/KTX2 解码器或通用纹理/模型 API。
- 渲染接口 createRenderer(canvas,meta,raster) → name/draw({yaw,pitch,zoom,selected})/dispose。原生 WebGL2 仅验证原型；Three.js WebGLRenderer 球体和 ShaderMaterial 候选接入已编写，严格构建要求 npm 安装依赖，不允许正式构建静默退回原生。最新稳定版本由 npm 查询、安装并锁定；当前环境 DNS 不可用，未生成依赖锁。官方 release 检索可见 r187，但不将它冒充实际安装版本。WebGPU/TSL 后续独立材质适配及验收；官方 WebGPURenderer 不支持直接迁移 ShaderMaterial：https://threejs.org/manual/pages/webgpurenderer 。
- Cube Sphere face px,nx,py,ny,pz,nz；各面 u/v∈[-1,1]；坐标 X=cos(lat)cos(lon),Y=sin(lat),Z=cos(lat)sin(lon)。65×65 样点，逆经纬度及周期性栅格采样，统一海平面半径，独立科学高度和艺术倍率。当前已实现同级共享边、网格索引、分块生产；跨 LOD 缝合、可视瓦片调度、运行时接入及全球数据尚未完成。
- DEM 预处理接受覆盖全球的 GeoTIFF，要求明确 CRS、高程单位米（由输入源审阅确认），输出 EPSG:4326 像元中心、float32 little-endian 高程、陆海分类、近似坡度及周期经度的海岸距离场（像素单位，不是米）。拒绝 nodata、非合理高程范围及全陆全海。源文件 hash、输出 hash 写入 manifest。真实岸线还需结合矢量和冰面/湖泊数据；目前 sea-level mask 不能表示全部真实地理陆海分类。合成样本永远不可发布为科学数据。
- `pipeline/build_tiles.mjs` 将栅格采样成固定级别的六面瓦片，生成独立 float32 高度文件与 hash 清单。当前支持 L0–L3 的开发批次，未来扩展选择性多级瓦片；不把合成地形打入发行包。

## 开发命令（已实现）
`npm run build:all` 原型双包；`npm run test:unit`；`npm run test:assets`（Python NumPy/SciPy/Rasterio）；`npm run assets:fixture`；`npm run assets:tiles`；`npm run setup:three`（需网络）；`npm run build:three`（需已安装依赖）；`npm run test:browser`（需允许本地浏览器导航）。Three.js 构建验收设置 REQUIRE_THREE=1 后执行浏览器脚本，确保不混淆原型和正式引擎。

## 门禁
1. P0 关闭：正式依赖锁、两版 Three.js 构建、真实 HTTP/file:// 浏览器测试、移动路径、断网、存档往返及零异常；必须保留截图证据。当前阻断，不关闭 P0。
2. P1 关闭：真实 NOAA DEM 获取与许可/版本/hash 审核；数据控制点、海岸、极点、日期线与瓦片验证；不得用 fixture 代替。
3. P2 启动：完成 P0/P1 门禁，阿尔卑斯山视觉样板先行。
