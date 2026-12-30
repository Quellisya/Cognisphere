# 知穹 · Cognisphere

**让学习成果在属于你的宇宙中生长。**

知穹是一个面向个人学习成果核验与认知成长的开源应用。它不是课程平台：从探索未知知识、构建个人星图，到独立核验与复习，再到直观的文明成长，帮助你看清自己真正掌握了什么。

**最新正式版本：V2.0.0** · Windows x64 · Apache-2.0

[⬇ 下载 Windows 完整安装包](https://github.com/Quellisya/Cognisphere/releases/download/v2.0.0/Cognisphere-v2.0.0-Windows-x64.zip) · [发行说明](https://github.com/Quellisya/Cognisphere/releases/tag/v2.0.0) · [V2.0 源码](https://github.com/Quellisya/Cognisphere/tree/release/v2.0.0) · [SHA-256 校验](https://github.com/Quellisya/Cognisphere/releases/download/v2.0.0/SHA256SUMS.txt)

## 知穹能做什么？

| 功能 | 体验 |
| --- | --- |
| 探索未知知识 | 用自然语言让 AI 拓展一个领域，生成候选知识网络。 |
| 建立个人星图 | 挑选候选知识并确认，将它们纳入自己的宇宙。候选不等于掌握。 |
| 学习成果核验 | 通过独立作答、考试和实践记录检验自己的理解。 |
| 学习路线与复习 | 按目标规划路线，从知识地块直接核验，追踪当日到期复习。 |
| 可视化成长 | 认知核心、星系、行星和建筑映射真实成果，欣赏建设与升级演出。 |

### V2.0 新体验

- 原创二维宇宙设计：精密天文仪、不同形态的星系、自然质感的行星和层次丰富的深空。
- AI 助手按自然语言生成候选图、建星和规划路线，不用为普通操作反复填写授权表。
- 学习路线以核验记录为核心；未经核验的知识不会被当成已掌握。
- 默认轻量二维界面，可按需进入三维视图。

## 快速开始（Windows）

1. 安装 **Python 3.13 x64**（包含 venv、pip，并添加到 PATH）。
2. 下载上方完整安装包，解压至新的可写本地目录。
3. 双击 `START.cmd`，首次会自动安装包内依赖并启动服务。
4. 在浏览器打开 [http://127.0.0.1:8765/](http://127.0.0.1:8765/)。
5. 配置自己的兼容 AI 服务并启用，尝试对向导说：“帮我拓展机器学习的候选知识网络。”
6. 退出时双击 `STOP.cmd`。

已有知识库请先独立备份，不要用新包覆盖旧安装。Windows 包附带前端资源与锁定 Python 依赖，不附带 Python 解释器、AI 模型或 API 密钥；在线 AI 按服务商规则计费。

## 开发与许可

- 正式发布源码与构建指南：[release/v2.0.0](https://github.com/Quellisya/Cognisphere/tree/release/v2.0.0)
- [V2.0 完整源码 ZIP](https://github.com/Quellisya/Cognisphere/releases/download/v2.0.0/Cognisphere-v2.0.0-source.zip)
- [开源许可证](https://github.com/Quellisya/Cognisphere/blob/v2.0.0/LICENSE) · [第三方许可及原创美术声明](https://github.com/Quellisya/Cognisphere/blob/v2.0.0/release/NOTICE.md)

应用代码及获授权的项目原创美术采用 Apache-2.0 许可证。第三方组件保留原许可证。V2.0 正式发行支持 Windows 本地浏览器使用；其他系统安装包、Docker 镜像和第三方 CLI 实际账户兼容性并非本次发布承诺。

欢迎在 [Issues](https://github.com/Quellisya/Cognisphere/issues) 提交问题与建议。

<details>
<summary>早期设计文档与开发记录（历史版本）</summary>

[产品设计规格 v2.0](docs/product/v2.0.md) · [领域术语](GLOSSARY.md) · [开发路线](docs/development/roadmap.md) · [验收计划](docs/acceptance/plan.md)

### #20 个人知识检索
在 frontend 运行 npm run build 后回到项目根目录运行 python search_e2e.py。Chrome 实测通过（验证副本使用 8820 端口）。勾选自然语言检索后，“类似自然选择的算法”可定位遗传算法与讲义出处，并展示一跳关联笔记。重复命中只显示一次，损坏概念索引后仍能搜索“交叉”。语义覆盖限于本地概念词组与连续文本匹配。

### 独立考试回归
在 frontend 执行 npm ci 和 npm run build，回到仓库根目录执行 python exam_e2e.py（Playwright 与 Chrome，端口 8937）。已通过模拟组卷、标记和答案跨服务重启恢复、剩余时间递减、双窗口重复交卷仅一份记录、白底打印与 PDF 生成检查。通过“配置试卷”继续考试或查看答卷。公式使用 KaTeX（MIT，随前端本地加载）。
### #39 核验申诉与复评

在 frontend 运行 `npm run build`，回到仓库根目录运行 `python verify_e2e.py`（Chrome，端口 8839）。浏览器使用本地模拟模型，让回忆项原判 2 分，展开独立回答填写异议与补证，连续复评两次并刷新。实测通过，原判和两次 4 分复评可对比，理解仍点亮，认知核心仅有一条掌握贡献 2.00。既有贡献记录保留，复评沿用原作答方式。

### 备考与实践抵扣（#44）

在 frontend 运行 npm run build，回到仓库根目录运行 python credit_e2e.py（需本机 Chrome 与 Playwright）。测试使用临时工作区和本地模拟模型，端口 8944。已验证两页重复交卷后，15 项到期中 8 项独立满分匹配，另有一道重复题和一道提前练习，剩余 7 项到期、9 项未来复习。随后独立通过同一范围、维度和标准的实践，再抵扣 1 项。

模拟卷按出题时模型标注的标准匹配。缺少标注或未获满分的答题不抵扣。提前加练保留原定日期，抵扣后沿用常规间隔。

</details>
