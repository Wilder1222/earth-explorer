# 地球探索｜技术架构方案

> 本文保留设计基线。现行 Web 版技术选型和目录以[项目维护索引](project.md)为准。

版本 0.1 · 2026-12-04

## 1. 架构决策
单仓库，资产工厂 / 资产契约 / 渲染引擎 / 知识与玩法 / UI / 发行适配器分离。开发阶段可使用 Node、TypeScript、Vite、React、Python、GDAL；最终用户仅需浏览器。正式引擎优先最新稳定 Three.js，安装时查询 npm 版本并锁定 lockfile，不以文档猜测版本。先验证 WebGL2 基线，再验证 WebGPURenderer + TSL；WebGPU 自动回退并不保证所有 compute/后处理可用，建立明确能力分级和 CPU 回退。P0 依赖不可获取时以原生 WebGL2 验证资源合同，不代替正式引擎。

## 2. 数据流
公开原始数据 → 下载缓存/许可清单 → 统一 EPSG:4326、经纬度、米制高程、缺失值 → 派生高程/海深/坡度/法线/植被/海岸 SDF → Cube Sphere 瓦片与模型/纹理烘焙 → 优化 → 清单和哈希 → Web/Portable 打包 → 同源验收。

数据源候选：NOAA ETOPO 2022（https://www.ncei.noaa.gov/products/etopo-global-relief-model ，CC0；全球60角秒起步，重点区域15角秒）；NASA Blue Marble（https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/）；Natural Earth（https://www.naturalearthdata.com/downloads/）；ESA WorldCover（https://esa-worldcover.org/en/data-access）；Poly Haven（https://polyhaven.com/）、ambientCG（https://ambientcg.com/）。后五项按实际文件核验许可、版本、日期与归属，未核验不发布。全球15角秒数据约37亿采样，不进入运行包。原始数据目录不提交 Git。P0 使用环境已有 Natural Earth 低精度测试数据，仅证明轮廓与交互，不包含 DEM。

## 3. 地理与渲染契约
经度[-180,180)，纬度[-90,90]；右手坐标 X=cos(lat)cos(lon), Y=sin(lat), Z=cos(lat)sin(lon)，角度转弧度。所有地表元素共享同一位置/高度函数，海平面半径 R，科学高度 m 与视觉高度分离；视觉夸张初始20–35倍并可调，低高程平滑过渡，避免海岸断层。真实高度不被艺术噪声修改。瓦片键 face/level/x/y；每块65×65样点、16位或 float 高度、共享索引、边缘相同采样、邻块差不超过一级、缝合/裙边和 geomorph；屏幕空间误差 + 滞回 LOD、视锥/地平线剔除、LRU 预算。全球 L0–L4，重点区域按数据精度增细；不盲目完整生产全球最高级。跨日期变更线、极点、海岸和共享边缘单元测试。

材质：海拔、坡度、生态遮罩混合草地/岩石/砂土/冰雪，triplanar 细节纹理、PBR normal/roughness/AO；地理色彩与实时光照分离。森林：确定性种子、生态约束、Poisson 或分层采样、LOD 树冠簇/独立树、InstancedMesh、风力；原型先针叶/阔叶/热带/草原，每类3–5变体后扩大。岩石/云/地标可用离线程序化脚本生成，Blender headless 可选，不要求商业模型生成。海洋：真实海深、Fresnel、波纹、海岸 SDF 泡沫、近景折射/焦散；远景轻量。云：分层代理/预烘焙或可选 raymarch，开关及阴影。光照：HDR 环境、柔和主光、接触阴影、AO、色彩管理、抗锯齿；后处理按能力启用。参考：https://threejs.org/manual/pages/webgpurenderer

## 4. 资产生产规范
每项资产 manifest: id, type, version, source URL, license, retrievalDate, checksum SHA-256, generator/version/seed, dependencies, bounds, LOD, bytes, qualityStatus。脚本输入哈希+配置+版本作缓存键，生成产物原子替换，失败不污染上次结果。GeoJSON/TopoJSON/二进制高程，GLB（内嵌依赖）、KTX2（经实际离线解码验收）及普通 PNG 回退。压缩网格可选 Meshopt；法线优先无明显伪影的格式，分类/高程禁止有损压缩。六个固定种子与相机的视觉场景：阿尔卑斯、亚马孙、撒哈拉、热带岛屿、格陵兰、非洲草原。每次构建比较真实截图，保留指标与人工/自动审阅记录。

## 5. 双发行
Web: Vite 标准 ESM/HTTP 静态资源，base 相对路径，支持静态托管，HTTP 缓存；不必实际部署即可构建测试。Portable: 独立 IIFE 经典脚本构建（如 esbuild bundle format=iife 或 Vite 自定义），禁止 runtime import、CDN、本地 fetch、Service Worker 依赖、绝对路径、外部 WASM 请求；资源分包为相对路径经典 JS 注册脚本，压缩后 Base64，内存 ArrayBuffer 解析，纹理使用 Blob/内嵌字节，Worker 用 Blob 且提供主线程回退。注意 Base64约33%膨胀及字符串内存，按区域分包、延迟解码、LRU释放。开发测试不得添加 --allow-file-access-from-files 或 --disable-web-security。参考：https://vite.dev/guide/build 、https://v6.vite.dev/guide/troubleshooting 。P0 使用零依赖构建脚本，后续换正式工具链但保留契约。

AssetProvider: loadBinary(id), loadJSON(id), loadTexture(id), loadModel(id), preload(ids), release(id)。统一 manifest ID，不让渲染器直接依赖路径。Web 通过 fetch 同源字节；Portable 通过注册表/经典脚本，按清单解析并校验。存档统一 schemaVersion、discoveredIds、completedChallenges、collections、settings，校验版本与字段，支持文件导入导出；localStorage/IndexedDB 为 best effort，file:// 存储不保证可移植，导出为权威便携路径。

## 6. 知识契约与交互
Country {id, names, geometryRef, centroid, sources}; Brand {id, origin, founded, founders, headquarters, status, ownershipHistory, events, modelIds, sources}; Fact {id, value, sourceUrl, eventDate, verifiedAt, confidence}; Challenge {id, kind, factIds, expectedIds, hints, explanation}; Save {schemaVersion, ...}。未知字段不填虚假数据，品牌发源地与总部、母公司区分。点选 globe ray → 经纬度 → 地理索引/球面多边形；跨日期线及争议边界明确口径；边界、地标、地貌必须共享视觉高度。

## 7. 性能与验收
1080p桌面目标60FPS，报告 GPU、浏览器、画质、帧时间p50/p95、峰值内存、首屏时间；WebGL2低档可降植被/云/AO，不减少知识。初始包预算100–300MB，模型图鉴另计，先用实测调整。Web 和 Portable 从同一清单生产、比较知识/资产哈希；Playwright Chromium 自动测试、Windows Chrome/Edge人工最终验收，断网拦截所有 HTTP(S) 请求；从真实 file URL 启动、移动目录、含中文和空格路径、存档往返、页面错误和控制台检查。截图仅为证据，不代表肉眼审阅或硬件性能。资源授权、源数据准确性、渲染能力、知识真实性分别设发布门禁。

## 8. v0.2 实施补充
基础接口、实际实现与剩余限制见 `04-foundation-contract.md`。Three.js WebGL2 接入与 WebGPU/TSL 路径分开验收，避免误以为自定义 ShaderMaterial 可直接跨后端。当前已实现同级 Cube Sphere 地形数学及 DEM 预处理、固定级别瓦片生产；尚未运行时接入真实地形。
