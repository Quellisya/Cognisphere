# C3 #93 · 分级批准、冲突恢复与安全撤销 · R09 实机报告

## 本轮结论与边界

R09 使用 R09 正式冻结生产构建，通过完整实际 Windows Chrome 流程（退出码 0）。严格 TS / Vite 159 模块、43 个前端测试文件 142/142 通过，由集成代理执行；后端代理执行 C3 实际回环 API 及 C2/C1/B4/B3/B1/backup/retrieval/neighborhood/旧批准等 CPU 回归，报告通过。本报告仅确认本轮实际执行范围，不代替独立终审、G2 创造者验收、真实在线付费模型或 #124 最终美术验收。

- [实际原始回执](browser-run/c3-result.json)：SHA256 `29cb3b776154737c0a7b4ecdfa70be3b832891df42a7a05e0f12c4b0660508c4`；67 个关键事件，548 个浏览器回环 HTTP 响应，7 个受控、合成兼容供应商协议请求，0 外部请求，0 未处理页面异常。总流程最后事件 50.781s（非产品 SLA）。
- Chrome 159.0.8154.113，实际视窗 1366×768 与 390×844。GPU 信息报告 ANGLE Intel UHD Graphics D3D11；整个 C3 轻量审批、关系、原文及回退按既有检测不得加载/绘制3D。RTX 安全监测 44 样本，峰值 52°C，预检及温控正常，未触发阈值。最后 Chrome、隔离 Uvicorn、协议供应商均已结束。
- 上游 `f9a078ab5282c4a6502b76e57215f05a97cdbb6d`。本轮实际生产及 QA 源以冻结哈希识别：212 源输入及 35 个正式 JS/CSS/GLB/GLTF/HTML dist 字节均在开始/结束复核一致；另对最终原始目录 29 个文件逐项复算，0 不匹配。这里 35 项是实际脚本的运行相关 dist 清单，不冒充集成代理完整 95 项 dist 文件清单。
- 全程临时隔离个人宇宙、合成普通笔记、明确的合成附件及权限。模型协议 fixture 为真实 HTTP 回环，而非真实商用模型或学习成绩。没有访问用户个人知识库，未调用任何付费模型。实际失败逐轮保留；R01 原始目录因 executor 临时沙箱自动销毁而不可恢复，已保留实际终端回执及缺失说明，不冒充完整取证。

## 实际产品验收

| 规格范围 | R09 实际执行结果 | 原始证据 |
|---|---|---|
| J10/J11，JR61–64，T02/03/06/07 | 实际 UI 建立二星系、二行星、五原文与真实附件。手工起草真实已有笔记 A→B 关系，绑定实际原文 stable ID、版本、位置0及长度32字、结论/适用条件；候选前后全22表/6文件完全一致。真实用户 Enter 确认，复发同版本同幂等键返回完全相同回执，只有一条关系。只读textarea在此Chrome用ArrowRight键未移动光标；实际 DOM 原生 text range 设置后触发真实keyup/onSelect，界面报告选中长度和位置，HTTP预览原实际offset/length/版本逐项相等。确认操作键盘真实有效；不声称仅键盘选文已通过。 | [桌面候选](actual-manual-relation-preview-desktop.png)、[移动候选](actual-manual-relation-preview-mobile.png)、事件 `actual_original_text_selection` / `manual_actual_candidate_preview_without_business_write` / `actual_manual_keyboard_commit_and_idempotent_exact_replay` |
| T02/03/05/08/09，普通问答与原生调用 | 实际本机协议原生能力探针，真实父任务和授权操作。普通回复仅含工具形状 JSON，未生成候选/正式关系；明确点击生成关系提案后才进行原生工具 schema、真实回执 callId 匹配、候选、独立用户确认。手工先安全撤销，再原生确认同端点/同方向/同类型；候选不写业务数据，合法 guide_state 草稿版本0→4及4→8变化且成功清空，suggestions不变，其他表和所有原文文件完全一致。供应商数据未包含敏感测试资料原文。 | [同一实际审批](actual-native-same-central-approval.png)、原始事件 `actual_native_scope_only_guide_draft_state_may_change` / `actual_native_and_manual_same_relationship_operation` |
| S09-P 与已有笔记入口 | R06 原生向导→审批 Escape 已知错误（整个抽屉退出）经 App 实际修正后，R09 实际确认后 Escape 回同一个原提案按钮，焦点、向导和草稿精确恢复，不重新打开；后续收起正常。现代笔记编辑「预览建立联系」进入同一审批组件，保留实际起/终点ID及草稿，不走旧直写；取消返回原草稿，无DB/文件改动。正文写入命令式文本不能改向/删边，旧正式关系直写被拒。 | [笔记上下文](browser-run/actual-note-context-to-same-approval-composer.png)、事件 `actual_escape_returns_same_native_guide_and_focus`、`actual_note_context_cancel_recovers_unsaved_draft`、`J11_note_body_edit_and_legacy_remove_do_not_change_managed_edge` |
| J10；分级权限与临时授予 | 实际地理域权限界面设置一侧禁止后，旧跨域候选失效，新的两个方向按更严侧/全宇宙默认规则拒绝，旧直接关系PUT亦403；子任务独立授予和请求原生提案均被阻断，供应商请求0。真实父任务原生候选撤权、重授权、取消任务后三次旧确认均拒绝，业务库和笔记不变。 | [实际权限设置](browser-run/actual-cross-galaxy-permission-setting.png)、[撤权候选未确认](browser-run/actual-task-revocation-native-candidate-not-applied.png)、事件 `C3_global_domain_and_child_contract_checked` / `revocation_sticks_after_new_permission_same_task` |
| T06/07；选项依赖闭包、同键并发、并发改图与冲突恢复 | 实际3项候选（父、依赖行星、独立星系），直接选子拒绝；UI撤选父时自动明确撤选子，独立项仍选；实际旧版确认拒绝，v2才正式创建独立实体。两个独立 TCP 同键并发均200、完全相同回执、只增一实体；不同批次共享基线并发实际200/409，未合并/串写，真实 UI 显示冲突，用户明确重新预览 v2 后再确认独立候选。 | [批次星图](browser-run/actual-grouped-preview-before-deselect.png)、[移动仅选独立项](browser-run/actual-grouped-selection-mobile.png)、[冲突](actual-stale-concurrent-approval-visible-conflict.png) |
| 安全回退、暂停恢复、过期与中断 | 实际手工关系确认后新增独立笔记，再由历史项安全撤销，仅该边及依据回退；后写笔记 ID、原始字节 SHA 完全保留。暂停→旧确认拒绝→恢复重预览→明确取消→重试拒绝。普通同机重启：原 profileInstance、模型配置、权限策略及同一暂停提案 ID 保留，v2→v3 重新预览仍不提交。独立短TTL实测：仅在 QA 进程将同一生产TTL常量缩短3秒、自然墙钟过期、真实409和expired列表；实际UI无确认入口，只能重预览。 | [撤销](browser-run/actual-safe-undo-preview-displays-only-target-change.png)、[暂停](browser-run/actual-paused-proposal-not-formal.png)、[重启检查点](actual-paused-checkpoint-after-restart.png)、[恢复](browser-run/actual-resumed-same-checkpoint-not-submitted.png)、[过期](actual-expired-candidate-requires-repreview.png) |
| T07；中断原子性 | 另一个严格隔离、同样生产代码的回环 Uvicorn 带 QA-only SQLAlchemy after_cursor_execute 观察；同一真实SQLite事务内确已修改 sky、knowledge_links、c3_relation_evidence 并执行 c3_commits INSERT，尚未提交即故意进程退出71。观察到指定退出、完整表哈希/所有原文件/quick_check完全恢复初始。真实健康重启后关系及历史空、旧预览重放拒绝。无调试接口/生产源码修改，故障 hook 仅脚本的独立进程。 | 事件 `real_process_exit_SQLite_single_transaction_rollback_after_writing_3_tables_and_receipt`，实际可复跑代码 qa/c3_browser.py |
| JR77–78/93 根据具体条件追溯 | 实际原始 A 支持 X 与 Y，独立实验 B 仅支持 X；同文复制不独立，10个转引实际独立笔记不冒充10独立证据，不明来源待核；不匹配条件的转引拒绝。确证原始 A 撤失（同noteID但改正文）后：X同关系ID仍确认、独立支持1；Y同关系ID明确待复核、独立支持0且不出现在正式航道。学习/成长/既有数据库关系/布局未被覆盖，原引用身份保留。真实从X独立依据打开同一原始B笔记并回原审批，所有表/文件不变。审计表不另存原始片段。 | [原始/转引](browser-run/actual-independent-and-derivative-proof-review.png)、[X保留/Y待证](actual-original-A-invalid-preserve-X-and-pending-Y.png)、[移动待证](actual-pending-evidence-mobile.png)、[真实原文](actual-evidence-canonical-read-and-version.png) |
| JR96/JR101 C2 关键回归 | 真实备份恢复至不同 profileInstance 而 stable workspace ID、笔记、9条实际 C3 历史均保持；恢复副本默认跳过在线服务，审批策略回默认，无原有旧候选，旧确认拒绝、0新模型；源工作区字节/设置不变。真实公开模板预览→取消0下载→匿名替换→旧签名拒绝→确认，实际306字节浏览器JSON等于最终预览字节，不含私人附件、原文、源星系私密测试代号或凭据；无源数据修改。更广的 v2 附件元数据公开选择已在 C2，C3不扩大范围。 | [恢复副本](browser-run/actual-restored-C3-instance-offline.png)、[匿名预览](browser-run/actual-C3-public-anonymous-preview-regression.png)、[真实306B出包](browser-run/actual-C3-public-confirmed.json) |

### 可读性与性能边界

R09 在真实桌面 1366×768 与移动 390×844 分别使用手工预览、原生候选、权限冲突、撤销与证据审阅。当前轻量工作台没有加载/绘制三维资源；移动审批文档/主体宽均390px，内部滚动/显示宽均369px，未出现横向溢出。桌面和移动视图包括文字、图例、候选/正式状态并可独立阅读。

**R08 实际共点视觉缺陷在 R09 同一真案例修复：** 父星系与独立星系的实际数据共用 (36,44)，子行星 (20,44)；真实 SVG 原锚映射分别保持 (173.72,103.12)、(173.72,103.12)、(109.4,103.12)，不是为了分开标签而移动实体。三个独立引线标签的真实 hitbox 在桌面变更前/后、移动变更后三组均无重叠；按实际区分后的布局逐个点击三标签、以实际 SVG Enter 选择父节点、在390px用明确全名的共点按钮点击及 Enter，均同步选中对应差异。实际缩放、平移后 view 为 `1.25,22,0`，切换前/后未改变视角，随后还原；新增业务表或原文件变化0。移动图中文字较小，提供同点全名的可点击清单用于补足可读性，并不是虚称坐标位置的变化。见[桌面前态与选中](actual-grouped-coincident-labels-before-and-selected.png)、[桌面后态](actual-grouped-coincident-labels-after.png)、[移动真实共点全名和选中](actual-grouped-coincident-labels-mobile.png)，及原始事件 `actual_coincident_map_preserves_world_points_and_separates_clickable_names` / `actual_map_view_does_not_move_world_or_change_plan`。前态均不存在、后态均存在的实际属性也已逐项核对。

现在 R09 技术与实际产品交互验证通过。仍需独立终审；它不代替 G2 产品验收、#124 最终美术或真实在线模型验证。

## 历次失败记录（不抹除）

- [R01](failed-attempts/run01/observed-terminal-failure.md)：真正原文值匹配，脚本 repeated locator.press 未正确取选区。误用 executor 单调用自动清除临时目录，原始PNG/JSON缺失，实际终端失败保留。
- [R02](failed-attempts/run02/c3-result.json)：选区状态检查的 output locator 同时命中真实状态提示和选区输出，严格选择器失败；完整原始。
- [R03](failed-attempts/run03/c3-result.json)、[R04](failed-attempts/run04/c3-result.json)：真实手工审批及相同幂等回执通过；脚本关闭审批后未正确收起「更多」菜单，覆盖捕获按钮。R05按真实菜单 summary 关闭后通过；没有 force click。
- [R05](failed-attempts/run05/c3-result.json)：真实手工逆向撤销保留独立原文；脚本将 guide_state 合法草稿持久化误判为业务写入。R06 起核查真实草稿状态、版本/清空及建议一致；只容许确定的 guide_state 表，其他全量表/文件不变，未排除任何业务表。
- [R06](failed-attempts/run06/c3-result.json)：真实独立候选审核、同手工关系、确认通过；实际 Escape 从向导审批返回工作台而不是原向导，真实产品 bug。集成代理修订 App 键盘监听状态后正式全量重构建，R08 按相同实机步骤验证回原向导和原焦点。
- [R07](failed-attempts/run07/c3-result.json)：Esc 修复后和跨域授权全通过；异步受控checkbox脚本 .uncheck 要求点击后立即变更，未等待服务器；R08用真实click+等待真实HTTP响应再严格核对父和子均撤选，正式提交只创建独立项。
- [R08 原始实机回执](browser-run-R08/c3-result.json) 与 [R08 原始报告](R08-provisional-report.md) 均原样保留：真实候选业务链退出0，但同坐标标签重叠影响可选性，独立视觉不通过；R09正式构建重做完整脚本并增加上述真实碰撞/点选/键盘/视角/不写断言后才通过。
