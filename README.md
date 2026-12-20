# Cognisphere
知穹 AI 驱动的个人知识探索与认知成长系统

[产品设计规格 v2.0](docs/product/v2.0.md) · [领域术语](GLOSSARY.md) · [开发路线](docs/development/roadmap.md) · [验收计划](docs/acceptance/plan.md)

### #20 个人知识检索
在 frontend 运行 npm run build 后回到项目根目录运行 python search_e2e.py。Chrome 实测通过（验证副本使用 8820 端口）。勾选自然语言检索后，“类似自然选择的算法”可定位遗传算法与讲义出处，并展示一跳关联笔记。重复命中只显示一次，损坏概念索引后仍能搜索“交叉”。语义覆盖限于本地概念词组与连续文本匹配。

### 独立考试回归
在 frontend 执行 npm ci 和 npm run build，回到仓库根目录执行 python exam_e2e.py（Playwright 与 Chrome，端口 8937）。已通过模拟组卷、标记和答案跨服务重启恢复、剩余时间递减、双窗口重复交卷仅一份记录、白底打印与 PDF 生成检查。通过“配置试卷”继续考试或查看答卷。公式使用 KaTeX（MIT，随前端本地加载）。
