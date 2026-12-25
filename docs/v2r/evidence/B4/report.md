# B4 #89 · 跨域正式航道、自由跃迁、学习顺序与共享原文

## 结论与实际运行

2026-12-25 最终修正候选 **run03 EXIT 0**；同候选单独的**滚动返回重复性补验 EXIT 0**。真实生产 UI、API、Chrome/WebGL、独立临时个人宇宙；非预录、非演示、非用户真实笔记。结果供独立复核，**不代签 G1**。

- 上游 B3 `4a73033544a4b1c47536d82f2907ea16f5d309d1`。正式构建严格 TS + Vite **130 模块、31 文件 / 99/99 前端测试通过**。独立 `qa/b4_navigation_api.py` 实际回环接口测试覆盖真实有向关系、三建筑共用唯一原文、既有目标、先修跳过及失效、引用预览/确认/ABA/越权、严格读不写、重启完整数据不变。
- 最终 [原始浏览器回执](browser-run/b4-result.json) 记录 124 个源输入和 27 个正式 dist 文件 SHA256，收尾逐项校验相符。index.html SHA256 `c53cafcdf709c8e8417377d14fd4e5585e86eb2c4189404120b13fe538aeb8ee`；index-DAYuanpP.js `527ff75ddc3c265bbeeb8114b90f64983f6c806642056a69d310191f70dcbd07`；FlightScene-C6bEev5H.js `ba869f1e7947f64f8fe5a5d67ac91224f819eec9226d8b683baee471fc6d0a8e`；UniverseScene-r8hzp5Xn.js `c7361ac14ef0cec2ce2d444b21f06a180d37f1010dfd2d3eb014dc42993ff56f`。重复性补验所有 27 dist 哈希与主验收一致。
- 实际 Chrome 159.0.8154.113、Intel UHD / ANGLE D3D11（非 RTX 5070 实际渲染后端）；浏览器 1366×768、航道缓冲区 1366×368、地表飞行 1366×468。RTX 温度监视主验收峰值 60°C、补验峰值 57°C。主验收记录 257 条回环响应、补验 110 条，两次均 0 外部请求尝试、0 未处理页面异常。运行后关闭 Chrome 及隔离服务器。
- 判据范围：#89 / Q10–12、Q104、Q106、Q113、R6、JR38–41、JR81、JR91、JR102、JR103、J05–06、S08。

## 实际操作与证据

| 范围 | 最终真实结果 | 直接证据 |
|---|---|---|
| 真实有向关系 / 远景聚合 | 实际 UI 创建机器学习 A、数学 B、概率论 C 三星系/行星及对应正式知识地块；实际用户编辑器写原文与 A→B 依赖（edge `ca4e93d4-32f1-4134-984c-6b818404c732`）。C 与 A/B 均无正式边。宇宙总览实际绘制 A 星系→B 星系聚合；进入星系，实际逐层展开 A 行星→B 星系跨域入口，两个 native draw 回调均携带同一真实边。关闭/开启正式航道无镜头移动或新增边。 | [宇宙](browser-run/universe-actual-formal-route.png)、[星系](browser-run/galaxy-actual-formal-route.png)、[真实聚合控件](browser-run/universe-actual-formal-route-controls.png) |
| 三种独立真实视觉语义 | 实际地表建筑 raycast 选中 A，正式航道双实线/方向箭头、未建边自由目的短虚线、实际目标编号长虚线三组 native draw 同时存在；逐层开关仅改变实际 draw group，镜头与正式关系不变。 | [三类实际画布](browser-run/three-native-route-layers.png)、[实际选项](browser-run/three-independent-route-controls.png) |
| 完整正式跨域 | 沿真实 A→B 依赖，实际转移航道上白色移动标记和镜头连续推进，295 个原生采样（非 FPS 计数）、progress 0→1、地图坐标位移 11.37 单位，实际 native 正式边 draw，不混入自由/学习层。实际抵达 B 星球轨道与实际 B 地块，反向正式航道按钮不存在。 | [实际途中](actual-formal-route.png)、[真实轨迹](browser-run/formal-A-to-B-actual-route-trace.json.gz)、[真实 B 到达](browser-run/formal-A-to-B-arrived-target.png) |
| 无边自由跃迁 | 从实际 B 预览到不相连 C，原有关系不增加；完整真实短虚线航道 180 个采样、progress 0→1、地图坐标位移 16.63 单位，只有自由 native draw。到达 C 后这一次临时路径消失，实际 C 地块为目标。 | [途中](browser-run/free-B-to-C-route-in-motion.png)、[原始轨迹](browser-run/free-B-to-C-actual-route-trace.json.gz)、[到达 C](browser-run/free-B-to-C-arrived-target.png) |
| 实际学习路线 / 非连续编号 | 正式 goal 与 planner API 保存实际计划 C,A,B（1,2,3）；另一个目标保存已完成1、2被第3阶段明确跳过为先修、4已完成，当前阶段保留 **3,5,6**，第3阶段可访问。UI 顺序及 native 绘制均为原编号 3/5/6，不重编号为1/2/3。实际从 A 跳过演出前往第3阶段 C，7 个采样、progress 0→1（明确点击跳过），native 学习图形实际 ID 为 `learning:3:<C实际ID>`，非假编号，落到同一 C。退出学习聚焦恢复原相机，无布局/拓扑/证据/奖励改变。 | [真编号](browser-run/noncontiguous-original-learning-ordinals.png)、[阶段3航行](browser-run/learning-A-to-C-route-complete.png)、[轨迹](browser-run/learning-A-to-C-actual-route-trace.json.gz)、[轻量原编号](browser-run/light-sparse-original-ordinals.png) |
| 多视图及真实导航 | 在 B 从真实选择切换树、网络、列表，实际选中 ID 保留，三维 draw 暂停；回建筑眼位误差0。轻量工作台实际 SVG Node-link 有真实有向 edge ID，箭头方向源 A/目标 B；搜索“矩阵”时 B 不匹配筛选，但作为真实一阶关系上下文（虚线轮廓、data-context-only）保留在网络，不影响普通列表筛选。真正点击 SVG B 节点再返回 A，原查询、模式与身份不丢。 | [三维树](browser-run/actual-view-tree.png)、[网](browser-run/actual-view-network.png)、[表](browser-run/actual-view-list.png)、[轻量实际 SVG](actual-light-network.png) |
| 逐层返回 | C→B、B→A 以及学习C→A 显式返回真实先前 frame，三个源实际眼位误差均0，筛选地区/城市/街区、查询、方向/选择、三类 layer、计划 ID、自由目的等一致；真实可信 click 窗口 scroll 1587→1587、1266→1266、1746→1746，2px 门槛不变。最后返回最初实际行星轨道与工作台。普通阅读/航线/开关不写业务库，全 SQLite 逻辑 dump + Markdown 摘要严格不变。 | [C返回B](browser-run/free-C-back-B-restored-world.png)、[B返回A](browser-run/formal-B-back-A-restored-world.png)、[学习返回](browser-run/learning-C-back-A-restored-world.png)、[原始多世界轨迹](browser-run/actual-personal-world-navigation-trace.json.gz) |
| 三建筑共享唯一原文 | 真实地块三个不同知识 ID，主归属 A，B/C 明确引用同一 A 笔记（不复制正文，不自动建边，不重复计分）。实际三维三个建筑入口都读出原 ID `69052c79-9482-49af-bc2a-12186a5423e1`、同原文 SHA256 `8fdf3e2348569e14ce49533df1c977cb7791c29de4af452c730a2e1f82ca8801`，阅读后回同建筑镜头。改名并迁移原 Markdown 字节相同文件后，轻量三个建筑读到同一原文新版本（非复制的三记录）。 | [A读](browser-run/source-A-same-original-reader.png)、[B读](browser-run/target-B-same-original-reader.png)、[C读](browser-run/free-target-C-same-original-reader.png)、[轻量三入口](browser-run/light-entry-3-same-canonical-note.png) |
| 引用解除、授权及历史 | 对 C 的原文引用，正式预览取消时完整摘要不变，再明确确认解除，仅 `surface_knowledge_layout`、`surface_knowledge_history` 两表更新；A/B 引用、原文版本、正式边、学习状态与证据全保留。另一次显式完成合成计划任务，仅 planner 表变化，不冒充学习核验或奖励。实际草稿查阅关联再返回，未保存文字 SHA、caret1393、scroll852 严格恢复，0写；旧稳定外链改名迁移后直读原文，冷开无假返回，错 workspace 拒绝，后来单独删除**测试夹具文件**才显示失效警告、不跳任意笔记，原有知识/剩余引用识别不被偷偷删除。 | [解除预览](browser-run/detach-reference-preview-confirm.png)、[实测解绑](browser-run/after-single-reference-detach.json)、[草稿](browser-run/actual-draft-and-caret-restored.png)、[冷链](browser-run/cold-stable-link-after-rename-move.png)、[无权拒绝](browser-run/wrong-workspace-stable-link-denied.png)、[失效](browser-run/deleted-test-note-stable-link-warning.png) |
| S08、Q113 | 真实轻量默认、树网表、计划及读者均无 WebGL/WebGPU context/adapter/draw 或 3D bundle 请求；禁止 GPU 后仍能在轻量图中沿真实关系选 B 并读共享原文。显式3D失败可返回原轻量选中；390×844 小屏实际网络/读者横向溢出0。 | [无GPU关系](browser-run/no-webgl-actual-formal-relationship.png)、[无GPU返回](browser-run/no-webgl-explicit-3d-safe-fallback.png)、[真实手机尺寸](browser-run/mobile-390x844-light-network.png) |

视觉区分补充：[灰度对照](grayscale-route-comparison.png) 是三张最终真实途中/完成画面的逐像素灰度转换及拼接（**不是**生成或伪造的原生灰度画面），双实线/短虚线/长虚线加03数字具有独立形状、文字与图标语义。原始彩色三帧分别保存在主回执目录。三维航道当前为基本导航视觉，非最终电影级艺术；不把地图单位作为真实宇宙距离。

### 滚动返回重复性专项

同一最终 dist，仅真实 A/B 和一个正式有向边的小隔离工作区，执行两次实际完整跨域航道再返回。首次用真实滚轮滚到 scrollY=0，证明目的航道按钮位于屏外；可信点击实际自动滚到1373，产品应以**该真实点击**为起点，非提前采样的0。实际返回1373，眼位误差0；普通第二次可信点击起点1373，返回1373。每次返回后的额外延迟0、200、400、800、1000ms五个样本均为1373、列表 scroll=0，2px门槛未放宽。真实数据库与 Markdown 摘要不变，0写。 [补验回执](scroll-run/b4-result.json)、[真实点击事件](scroll-run/scroll-trusted-clicks.json)、[实际二次延迟返回](scroll-run/normal-repeat-delayed-stable.png)；补验脚本 `qa/b4_scroll_browser.py` SHA256 `4d572a8a7add0eb75ed9dc6d551c901d6b4abb62fb37b8b7681509b65b68998e`。

### 数据及失败保留

这里全部学习材料均为测试员合成夹具。三份正式 task 通过真实 API 冻结，复用 B3 明确标注的既有历史核验格式导入独立合成 verdict，用于实际可选中的 stage1 建设地基；不是调用模型所得分数、不是用户学习或收益。三个主知识各自的 synthetic task ID 独立；共同原文从三个建筑读取不生成新 task 或奖励。普通导航、查阅及开启学习层不产生任何正式写入。真实任务标完也仅为单条合成 planner 任务的定向状态修改，不是核验。后续完整权限策略、跨域独立实践核验/收益、成熟成长以及更大规模性能按其他工单，不能以本次代签 G1。

- [run01](failed-attempts/run01-result.json)：真实主航道、完整A→B/自由B→C、共享原文、逐层返回均通过；轻量网络在筛选A时未显示真实一跳B/真实边，实际失败。修正真实 SVG 将 B 以明确“关系上下文”虚线节点保留，同时普通筛选不变。评审另发现学习层原编号被压缩、前置跳过误禁用当前步；修正后用实际非连续3/5/6计划复测。
- [run02](failed-attempts/run02-result.json)：返回 A 的窗口 scrollY 先采样1266，实测恢复1449，差183px，严格断言失败；相机/选中/过滤器一致。**原因未证实**，不能将该次差异假定为自动滚动。新增可信实际 click capture-phase 基线，run03真实全链返回精确通过；另用上述同 dist 两次专项反复确认真实自动滚动和普通返回、延迟稳定。保留失败原回执，不改写或以旧版成功替代最后候选。

## 复现与完整清单

正式构建后 `python -B -X utf8 qa/b4_browser.py --guard-nvidia --output <新隔离目录>` 与 `python -B -X utf8 qa/b4_scroll_browser.py --guard-nvidia --output <新隔离目录>`（Playwright/Chrome）。必须串行，不与其他 GPU 作业重叠；自动使用独立临时管理卷、回环端口及真实本地 FastAPI；无任何人真实工作区读写。所有源/dist 校验、原始真实截图与轨迹/事件/网络日志见文件。

- [主验收校验清单](browser-run/SHA256SUMS.txt)，[主验收原始字节清单](browser-run/RAW-SHA256SUMS.txt)；原始超长 JSON 轨迹只做 lossless gzip，解压后与 RAW SHA 完全一致。
- [补验校验清单](scroll-run/SHA256SUMS.txt) / [原始校验](scroll-run/RAW-SHA256SUMS.txt)，与主验收 27 dist 哈希一致。
- [真实航道根图](actual-formal-route.png) 逐字节等同最终实际途中图，SHA256 `4d37f1e2c591402c5c76d0c64ab78001f166a74c399cb8d0ec4b7f5bbe1ddc1c`；[实际网络根图](actual-light-network.png) SHA256 `8788373f1dcb46f6fd59dc0c107e17938bcbfe6671d4a0a6e46bb463b49a129f`；[灰度分析图](grayscale-route-comparison.png) SHA256 `a780fdea475e05937c3cbc8da08877db328bc2958ed39e4758e69f771b1dc38e`（派生分析图，非原生替代）。
- 原始回环浏览器 [日志](browser-run/browser.log)、[API 布局及路线](browser-run/initial-actual-navigation.json) 与 [解除引用后](browser-run/after-single-reference-detach.json)、[真实补验日志](scroll-run/browser.log)。
