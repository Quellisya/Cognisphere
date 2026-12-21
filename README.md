# Cognisphere
知穹 AI 驱动的个人知识探索与认知成长系统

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

[本地启动、离线部署及素材声明 / Local installation and notices](docs/development/local-release.md)

## 创建与打开工作区

在 Docker 版中，选择“创建工作区”，填写主宇宙名称即可。工作区保存在挂载到 /data 的持久卷中。“打开工作区”列出卷中的工作区。要从电脑导入，请展开“备份与迁移”，选择完整的 ZIP 备份并恢复到新工作区。容器无法直接访问未挂载的 Windows 目录。

直接运行 Windows 本机版时，用“浏览文件夹”选择可写的空目录。重新打开时，在“打开工作区”中选择原目录下的 universe.json。请保留其同级的数据库和附件文件夹。

在线模型配置见[首次对话](docs/acceptance/ai.md)。
