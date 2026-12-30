# 地球探索 0.6 · 连续地表

## 当前交付

按本轮需求，0.6 仅生成在线 Web 发行。原有 01 至 03 的地理数据、内容与可验证交付原则继续适用。双发行和区域独立模型要求由本次用户指定的 Web 连续飞行替代。旧版压缩包保持原状。

## 方案依据

- [Geometry Clipmaps](https://hhoppe.com/proj/gpugcm/) 把采样密度集中到观察者附近。本项目借用这个思路，用随视线旋转的非均匀网格替代固定间距的嵌套环。单张 512 × 512 四边形网格覆盖整个可见半球，边界伸过地平线，避免拼接缝。
- [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) 提供 Terrarium 高程瓦片。[EOX 授权说明](https://cloudless.eox.at/pricing) 区分年度，本次使用 2016 层及其 CC BY 4.0 署名。以免密钥公开图层支持全球缩放，重点区域用 [Copernicus GLO-30](https://registry.opendata.aws/copernicus-dem/)、[IGN 开放数据](https://www.ign.fr/files/default/2020-12/cp_gratuite_donnees_2020.pdf) 加密。
- [Paris Data 树木名录](https://opendata.paris.fr/explore/assets/les-arbres/) 的 1.3 km 范围摘录独立提供。模型按树位和可用高度实例化。巴黎建筑采用 IGN BD TOPO，挤出轮廓，按已知或估算高度着色。塔身和桥梁由程序化构件构成。它们都是可交互的示意模型。
- 全球逐栋摄影测量需要另行确定数据授权和服务成本。[Google Map Tiles API 的使用政策](https://developers.google.com/maps/documentation/tile/policies) 对归属显示和缓存有明确限制。本轮没有调用该 API，也没有内嵌用户凭据。

## 运行结构

1. `navigation.js` 以米为单位插值视距。较远的目的地之间先升高，再移动经纬度，随后靠近。自动飞行、滑杆和双指操作共享相机状态。拖动可打断飞行。
2. `continuous.js` 使用 Three.js 0.188.0 WebGL 2。只有一套呈现给用户的场景、透视相机、地形网格。正交光源相机只写阴影纹理。以观察目标为坐标原点，地表通过球面指数映射投影，CPU 用双精度完成局部坐标转换。沿观察路径取 20 点做地形避障，未实现建筑物碰撞。
3. `stream.js` 限定 8 个并发请求和 214 个页面槽位。页面索引记录层号、渐变权重和邻边可用性。细瓦片约用 540 ms 混合，在缺失边缘回到低一级。近景细节依赖服务可用性。浏览器会把相机所在区域的瓦片请求发送给外部服务。
4. `planet.*.glsl` 按位置混合地形和影像。珠峰区域为 2048 × 1536，阿尔卑斯基础场为 1536 × 1184。阿尔沃河谷的 2048 × 2048 展示栅格包含河道、森林掩膜与插值地表，栅格间距不能等同原始高程精度。
5. `fields.js` 分开返回数值测读和视觉整形。剖面不会把树木、塔身、桥梁、河道雕刻或地形夸张算入高程。球体半径采用 6,371,000 米，非测绘级椭球。真实地形和多时相地表影像可能错位。

## 检查

项目根目录执行 `npm run release` 构建、测试并打包。执行 `python -X utf8 scripts/check-web-release.py` 逐文件核对 ZIP 并从解压位置重做浏览器测试。预览服务启动后可运行 `python -X utf8 scripts/review-surface.py` 录制轨道到地表的实际操作，使用系统 FFmpeg 转码。实测结果见 [验收记录](../reports/zoom-labels/review.md)。
