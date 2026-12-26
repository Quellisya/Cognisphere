# R02 全前端第一次回归定位（未抹除真实失败）

原运行 `frontend-regression-r02-attempt01.log`：80文件、278测试，76文件/271测试通过、4文件/7测试失败。

- V2RApp 3项：G3 首页列表移入知识库，实际入口改为宏观图真实同名星系带「· 星系」无障碍标签；比较预览返回原管理后需显式返回工作台。保留原 3D lazy / 相同scope / 真实请求错误保留草稿 / demo不污染全部断言。
- G3ScopedReview 2项：新测试误写旧不存在的「确认复习结果」，实际按钮为「确认复习评分」。改为真实按钮，仍检查当前工作区两次读取/显式提交及在线模式禁用、不发请求。
- StableNoteNavigation 1项：浮窗警示使用授权的 POST read-only suggestions/query 被旧全POST判定误算为写；mock精确校验path/status/kind，仅允许此只读路径，原无写稳定链接/原文/返回断言均保留。
- V2RGuideIntegration 1项：统一建议确认提示文案调整到向导工具/设置；改为新真实文本，仍复核同实际/guide/suggestions POST及原无自动收费/笔记/授权断言。
- StableNoteNavigation 另观察到阅读器与历史组件同一React sibling key警告，独立修复为两种组件类型前缀+同稳定note ID；不改变笔记身份、权限、数据或操作。

后续有针对性补回归与同最终构建独立 API/浏览器证据，不以修改历史失败记录冒充第一次通过。
