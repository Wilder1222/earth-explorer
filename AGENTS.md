# Earth Explorer 开发约束
- 以 docs/01-product.md、02-architecture.md、03-implementation.md 为共同基线。
- 同源双发行，禁止维护两套业务逻辑；Portable 必须 file:// 断网运行，无服务器/安装/禁用安全策略。
- 正式引擎使用经核验并锁定的现代 Three.js，WebGL2 基线；P0 原生 WebGL2 是验证原型，不是正式引擎。
- 地理真实、视觉夸张分离。未核验汽车史实不发布；记录来源及许可。
- 参考图仅供内部视觉审阅，不进入公共发行包。
- 每阶段先构建两版、运行测试、记录证据和阻断；不要把规划当作完成。
