# 0.11.1 Web 验收

- 构建与验证通过 38 项 Node 测试、5 项 Python 测试，以及桌面、手机竖屏与横屏的浏览器检查。见[运行记录](zoom-labels/current.log)和[缩放标记复测](zoom-labels/review.md)。
- [发行包校验](zoom-labels/package/verification.json)记录 SHA-256 和 4,357 个文件。已检查 ZIP 完整性、解压内容与构建目录的一致性，并从解压目录运行浏览器测试。
- [遗产图册](subject/atlas.html)已检查检索、筛选、下载路径以及黄山、伦敦眼链接。太和殿手动缩放[采样记录](subject/zoom.json)共 272 帧，场景、网格与相机标识始终一致。
- [模型索引](../models/heritage/index.json)内 1,273 个文件逐项通过 SHA-256 校验。此检查只验证文件完整性。各模型的数据来源和还原程度见[主体说明](../docs/12-subjects.md)。
- [清理明细](zoom-labels/cleanup.csv)记录送往回收站的旧路径、文件数和字节数。部分旧模型路径已由新版母版接替。保留验收所需的对照数据。

[返回项目维护索引](../docs/project.md)
