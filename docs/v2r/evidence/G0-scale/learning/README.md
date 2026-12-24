# G0 S-E · 轻量学习与十万知识索引

独立实现 S04/S06 的隔离验证切片。三维探索保留为外壳；知识标题/别名/ID、星球/主题/街区筛选、阅读、今日复习均使用同一稳定知识 ID，并且不等渲染器启动。题卡上的“参考内容”是合成演示，并不核验掌握、不写个人库，也不触发建设或奖励。

## 接入

- `learning.mjs`：`mountLearning({host,records,tasks,at,getContent,getActivePlanet,onOpen,onClose,onLocate,onInteraction})`。应用通过 `open('search'|'today'|'index')` 打开入口；`openKnowledge(id,event?)` 可将同一个 ID 从 3D 建筑直达阅读；`close({reason})`、`ready`、`describe()`、`setTasks(tasks)`、`setActivePlanet(id)`、`addRecords(iterable)`、`destroy()` 可选。初始及追加索引都分段；同一 ID 的重复行不会覆盖已索引的数据（重建权威快照时重新挂载）。
- `learning.css` 需作为本地样式表加入；所有选择器限于对话框。保留 Esc、本机焦点、键盘进入与触控小窗浏览。记录名称和内容仅按文本渲染，不插入未知 HTML。
- `fixture.mjs`：`createLearningFixture({mappedRecords:registry.list(),count:100000})` 产生可迭代记录及合法隔离复习队列，另有 `at` / `getContent`。使用 S-B 真实注册表（不是伪造地块），索引记录明确标注合成；额外 90,000 条索引样本无建筑入口。读写/证据权限由提供数据的业务服务执行；本模块无持久写入 API、无网络调用、无 3D 构件或评分逻辑。
- `onOpen()` 返回外壳真实来处快照，`onClose(snapshot,{reason})` 由外壳还原；`reason==='locate'` 时先关闭，再把该知识的稳定 ID/真实地块交给 `onLocate(record)`。只在可定位时出现定位按钮；定位失败则回到原学习入口。模块不会虚构导航历史。
- `onInteraction(kind,phase,event,{id,elapsedMs?,knowledgeId?,...})` 用于回执：`search / read / review-first / review-step`，开始与 DOM 提交或取消相配。若外壳、安全脚本或测试用 API 以编程方式触发，Event 为空；真实交互可读取 `isTrusted`。提交耗时不冒充实际绘制/可见耗时。

## 证据与复验

- [CPU 数据与负控回执](cpu-evidence.json)：Node v26.4.0，十万条真实不同的隔离索引 ID；10,000 条解析到 S-B 原地块、建筑 ID，90,000 条仅索引。CPU 原始构建 **362.541 ms**；42 次查询 p50/p95/峰值 **8.748 / 23.071 / 24.857 ms**。别名 NFKC、无结果、分页、跨星球同名主题/街区交集、未授权/候选和今日队列去重均通过；无持久写入。
- [CPU-only 浏览器验证](browser-evidence.json) 与[窄屏预览](mobile-preview.png)：真实 Chromium 159.0.8154.113，通过严格 CSP 的可信点击及输入完成十项连续复习。首次打开对话框时仅建好 **16,800** 条；前一次原界面按钮在 **12,600** 条时已响应。100,000 条从导航到 ready **1,031.04 ms**，挂载到 ready **744.9 ms**；73 个构建分片合计约 **279.0 ms CPU**，最长 **7.1 ms**。全页有一次 **160 ms** 长任务，和独立的 10k 隔离夹具初始化 **158.3 ms** 相吻合；不能把整个冷启动说成无卡顿。热别名输入至可见结果 **75.17 ms**、点击至可见摘要 **27.26 ms**、点开始今日到可见首个复习题面 **30.38 ms**。此为测试控制器实际可见路径，不是模块的 DOM 提交回执。无 WebGL/WebGPU context、应用存储写调用、外部请求与页面错误；390×844 无横向溢出。此浏览器文件来自交集计数和内部首题回执修正之前，对应后两项已补 CPU 回归/语法验证，最终集成还需复测。
- [本地测试入口](test-browser.html) 只用于证据；使用局部坐标和历史的测试替身查验宿主回调，不冒充真实 A2 镜头、3D 建筑生成、硬件帧率、正式复习结果或 G0 通过。

从仓库根目录运行（需要本机 Chromium 与 Python Playwright）：

```powershell
node docs/v2r/evidence/G0-scale/learning/test-cpu.mjs
python -B docs/v2r/evidence/G0-scale/learning/test-browser.py
```

真实镜头保持、进出三维、十万索引与万级程序化建筑并发时的帧时间，须由 G0 集成候选在真实浏览器核对。
