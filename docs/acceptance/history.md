# #17 知识结构历史

安装项目依赖、Playwright Python 和 Chrome，空出 8765 端口。运行 npm.cmd --prefix frontend run build，再运行 python history_e2e.py。

Chrome 实测通过。建立矩阵依赖代数，预览将代数合并至数学，确认后刷新检查依赖指向数学，原始讲义可展开。另一个标签页仍在编辑代数时提交会收到 409 和合并详情。打开变更历史，撤销后恢复三个节点、原始依赖和来源。旧页面再次撤销返回 409 和变更详情，刷新后结构保持不变。

合并保留原 Markdown 和节点 ID。SQLite 事务保存引用、别名及历史，不复制正文或来源。撤销作用于最近一次结构变更，再撤销可恢复。结构修改和已有笔记编辑使用 /api/v1/structure 返回的 revision 作为 X-Revision。
