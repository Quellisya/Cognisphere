# B3 #88 · 真实个人知识聚落、稳定地块与笔记导航验收

## 结果与边界

2026-12-25 最终生产候选 **run07 EXIT 0**。依据 #88（Q3、Q5、Q16、Q22、Q92、Q94、Q112；R6、R13、R16；JR56–59、JR102；S01–08 本工单范围），使用实际产品入口、正式数据 API 与独立临时工作区，非 A10 样板、非预录场景。该结果供独立复核；**不代签 G1**，不宣称成熟城市、真实模型核验、跨域 B4 或万级容量实测。

- B2 基线 HEAD `69539fde6c9a997afbda52ab939f55cf2c5210a4`；本轮生产源码待提交。**112 个源输入和 27 个实际 dist 文件**的 SHA256 在 [b3-result.json](browser-run/b3-result.json) 中，取证后逐文件复核一致。
- 正式构建严格 TS / Vite 124 模块；前端 **27 文件、84/84 测试通过**。B3 真 HTTP API / SQLite 隔离回归（`qa/b3_layout_api.py`）覆盖 28 地块增量、占位约束、预览授权失效/撤销、有限外观、严格读不写、重启及原维护任务恢复。
- dist HTML SHA256 `8855a99a41c0162d3f4a026b9ea8cd8feaefed141c16793e191526303eac1808`；正式 JS `index-d5WDH1Fb.js` SHA256 `3fdcc701db1e4ec6ba5336ef5579edf9d490af51d081fe02d3be94b31f381946`；Flight `V2RFlightScene-CqwKSD-f.js` SHA256 `0478d3d482268035f9e6d5141f3404db1cd4a31c22d3ededb7ae869e8e09de93`。
- 实际 Chrome 159.0.8154.113，Intel UHD / ANGLE D3D11（不是 RTX 5070 渲染结果），浏览器视口 1366×768、原生飞行缓冲区 1366×468；RTX 监视峰值 54°C。实际浏览器记录 212 条本地响应、0 次外部请求尝试、0 未处理页面异常。后端子进程审计拒绝非回环网络；测试完毕关闭浏览器及临时服务器。

## 实际业务链及验收

| 要求 | 真实操作与结果 | 证据 |
|---|---|---|
| 个人宇宙 / S08 | 按 B1 实际 UI 新建隔离宇宙、星系、行星、可选卫星；默认知识工作台、捕获、关联、阅读无任何 Canvas、GPU context/adapter/draw 或 3D bundle 请求。故障设备亦可读真实笔记，不强制 3D。 | [默认](browser-run/02-empty-workbench.png)、[无 WebGL 原文](browser-run/no-webgl-original-note.png) |
| 真实笔记、正式知识与待建区 | 实际编辑器保存三份合成 Markdown、两份正式关联投影；普通捕获不产生地块，真实预览无写入，明确确认才生成独立知识 ID 和持久地块 ID。一个原笔记两入口不复制知识；重复收录精确 HTTP 409。第三个未核验地块保持 stage 0 / pending，实际鼠标点中 merged:box:soil / instance 0，无 buildingId。 | [待建真实拾取](browser-run/pending-no-complete-building-actual-mesh.png)、[实际初始布局](browser-run/before-flight-surface.json) |
| 区域、城市、真实球面 | 从同一用户行星 46 km 轨道，真实可信 Q 键连续下降到离地 139.60 m，1117 次实际渲染帧、81 个实际采样位姿；实际地区/城市导航随后显式定位地块（定位跳跃不是飞行路径）。未把模板城市冒充个人数据。 | [真实下降](browser-run/first-personal-landed.png)、[原始连续飞行、移动/拾取轨迹](browser-run/flight-before-restart-trace.json) |
| 真实建筑拾取 / 一跳关系 | 不是列表点击冒充命中：根据真实画面投影只生成常规鼠标输入，原生 Raycaster 命中 merged:box:darktile、instanceId 0、54.38m。真实依赖边 ID 出现在 draw 回调，1 次关系光路提交；另一建筑高亮、未关联待建不高亮。 | [实际 3D 截图](actual-building-relation.png)、[详情](browser-run/unlocked-main-actual-mesh-pick.png) |
| 专注与返回 | 侧栏显示同一笔记原文，进入专注阅读，实际 GPU draw 计数不再增长；键盘 W 不推进。退出眼位、旋转、目标、选中知识完全恢复，误差 0；真实上一位置回退误差 0。原完整数据库和 Markdown 摘要不变，0 业务写请求。 | [专注](browser-run/focused-reader-paused-draws.png)、[恢复](browser-run/returned-exact-building-focus.png) |
| 手调、城市扩张、次级外观 | 实际占用坐标预览精确 HTTP 409，原始数据不变。预览确认将地标 (-60,-64) → (1300,-190)m，扩展到 2 个地区、2 个城市，其他地块逐字段不变。次级外观青玉 → 铜金、1 → 1.2 倍；取消预览 digest 不变，再明确确认。仅 `surface_knowledge_layout` 与 `surface_knowledge_history` 改变，证据、收益、状态、位置、配方其他字段及其他地块均不变。真实网格 world scale [1,1,1] → [1.2,1.2,1.2]，实际材质 palette 变更。 | [占址拒绝](browser-run/blocked-occupied-site.png)、[手调](browser-run/after-manual-move.json)、[外观预览](browser-run/appearance-preview-confirm.png)、[确认后实际网格](browser-run/appearance-confirmed-actual-actual-mesh.png) |
| 重启、增量及稳定实体 | 新邻居按增量布置，已存在三地块持久属性不变。改名并手动迁移同一 Markdown 文件（字节哈希不变），正式工作区重启，全部 SQLite 逻辑 dump + Markdown 摘要严格不变、4 地块/2 地区/2 城市及全部天体保持。冷读稳定外链，从真实读者进入关联地块、按地区城市筛选再原生射线拾取，返回同一知识/建筑 ID，实际球面世界位置 [1304.5804816406032,36110.80396211392,-190.66945500901122]，误差 **0 m**，配方 scale 与实际铜金 palette 完全相同。 | [重启布局](browser-run/after-restart-surface.json)、[重启实际网格](browser-run/restored-after-restart-actual-mesh.png)、[重启后原始轨迹](browser-run/flight-after-restart-trace.json) |
| JR102 真导航与失效 | 编辑未保存草稿→查阅真实关联笔记→返回，原文草稿 SHA、caret 826、selectionEnd 826、scrollTop 756 严格恢复，存储无改。稳定 workspaceId/noteId 链接在迁移改名后仍可访问；外链冷开只显示真实入口，无伪造返回历史。错误工作区链接拒绝，不显示原文；删除合成测试文件后明确失效、不跳任意对象。 | [原草稿恢复](browser-run/restored-unsaved-draft.png)、[冷链原文](browser-run/stable-link-cold-read.png)、[无权限](browser-run/wrong-workspace-link-denied.png)、[删除失效](browser-run/deleted-stable-reference-warning.png) |
| 真实运行故障 | 故意阻断一次实际 surface GET；界面提示无法读取地块，仍能返回，真实画面无虚构地块、完整持久摘要不变；禁用 WebGL 时不允许虚报飞行，真实笔记可用。 | [故障](browser-run/surface-read-failure-no-fake-buildings.png)、[无 WebGL](browser-run/no-webgl-no-flight.png) |

### 核验样本与旧美术边界

实际冻结三项 task，再在隔离库的既有 verification 格式导入 **明确标注为 B3 QA 的合成历史核验记录**；不使用用户资料、不调用/冒充真实模型评分、不生成学习成果或奖励。API 根据现有独立高置信度、充分、无关键错误的历史核验判定其中两座已解锁 stage 1 施工地基及后来新增邻居；保留第三个 pending 负控。数据收录、关系、位置和外观确认均真实产品动作。实际证据原文、每条 task/verification IDs 在最终 JSON 中，不能把该夹具当用户学习。

S07：既有 A7 公共设施 GLB 和 G0 版本化配方仍用原资产，正式打包文件逐字节核验。最终 run07 中 A7 原资产本地 GET 200，G0 生成网格实际 draw；这轮采样没有捕捉到 A7 native draw。**为此追加最终候选原样补验 hybrid-run EXIT 0**：另一真实隔离宇宙的近极点轨道，以用户可信 ArrowDown 调至 -88°、Q 连续下降，离地 243.087 m；worldGenerationId `sphere-a8-v2r:c929aad2-d37b-4868-94d5-943f83a6c9c0` 的实际 frame 954 中同一 renderer 同一帧 draw A7 tidal-walk-far-public、G0-art-revision-1-2 与 A8 地形/大气，163 个 landscape draw、两实际地块。实际[同帧画布](actual-hybrid-s07.png)肉眼可辨原公共设施与程序化两地块；完整[真实轨迹](hybrid-run/hybrid-native-trace.json)、[回执](hybrid-run/b3-result.json)及[校验和](hybrid-run/SHA256SUMS.txt)可复核，中间无位置注入、0 写入、全库摘要不变、71 条本地响应、0 外联、0 页面错误、RTX 温度峰值51°C，并且该补验 27 个 dist SHA 与 run07 完全一致。较早 **失败 run04** 的 [真实混合场景](failed-attempts/run04-actual-hybrid.png) 有实际 A7 与 G0 同帧 draw 回执，但不将它冒充最终一次的通过证据。产品保持原样板和精制资产；小星球仅阶段1施工地基、稀疏街区及通用三色/0.8–1.2倍比例调整，不声称成熟城市艺术或完整成长。S08 轻量任务优先；无全容量性能、外观自由建模保证。

## 失败保留和整改

- [run01](failed-attempts/run01-result.json)：测试路径 resolve 与 Windows 实际活动路径字符串不同，真实 API 拒绝 409。QA 改用真实会话精确 path，同时验证文件实际路径仍在隔离卷。
- [run02](failed-attempts/run02-result.json) / [run03](failed-attempts/run03-result.json)：真实捕获、草稿回退、三地块确认已验证，导入历史 task 的 QA HTTP 缺少 Origin 被真正权限层拒绝 422；增加实际同源 Origin，拒绝测试精确要求领域 409。
- [run04](failed-attempts/run04-result.json)：真实 GPU、关系、专注、手调通过，重复选择已选地块的 QA selector 同时匹配按钮与详情，改为 button 定位。
- [run05](failed-attempts/run05-result.json) / [run06](failed-attempts/run06-result.json)：新增邻居、文件改名迁移、同布局重启后全库 digest 失败。run06 [真实 SQL 差异](failed-attempts/run06-restart-exact-sql-diff.txt) 唯独产生空 maintenance 表；合同真实 HTTP 独立复现。修复启动钩子：无表/任务时不创建，保留已有本地未完成任务恢复和在线待处理暂停。没有提前人工初始化 maintenance、没有删表过滤或放宽摘要。最终 run07 全部严格通过。
- 按独立评审补齐次级外观的真实可见/持久在线程，最后重新构建与完整重跑。旧轮未替代最终验收。

## 复现、证据索引

使用正式构建后 `python -B -X utf8 qa/b3_browser.py --guard-nvidia --output <新隔离证据目录>`（Playwright + Chrome；勿与其他 GPU 验收并行）。脚本真实创建临时管理卷、生成全部合成夹具、运行实际 loopback FastAPI，最后清理进程和临时数据。没有接触真实个人工作区。

- [最终实际浏览器回执](browser-run/b3-result.json)、[全部回环请求](browser-run/browser.log)、[最终文件 SHA256SUMS](browser-run/SHA256SUMS.txt)
- [真实 3D 主图](actual-building-relation.png) 为最终原生画布截图逐字节副本，SHA256 `6023081fe17eeb6aa57ac8403a31deb614fd04f48ea01d9570e0c1fce32122aa`
- [初始地块](browser-run/before-flight-surface.json)、[手动位置](browser-run/after-manual-move.json)、[有限外观](browser-run/after-appearance-confirm.json)、[重启前](browser-run/pre-restart-surface.json)／[重启后](browser-run/after-restart-surface.json)
- S07 补验脚本 `qa/b3_hybrid_browser.py` 与 [同帧原生截图](actual-hybrid-s07.png)，实际截图 SHA256 `b9877b9321a67cdb46bb9010d38e5066a4a5d4a08d3491b648ee2c5d4adb2568`，原轨迹 SHA256 `9bb0f20d6d50b7be0ac90c935f7324224039ce7eeb41a8434b70d65c2d8aa116`。
- 三份轨迹与所有原始 PNG 均保存原始字节；失败回执保存原始已脱敏文件。最终 source/dist SHA 已逐条与候选复核。以上不含个人路径、会话 token 或实际个人数据。

