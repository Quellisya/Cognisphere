# C3 #93 · 独立验收复核（R09）

**结论：通过 C3 本工单的功能及本轮视觉独立复核。** 仅对应 R09 冻结候选，不代签 G2、#124 或产品最终发布，不评价真实用户数据、真实外部模型和最终三维美术。

## 证据完整性

独立复核 `browser-run/c3-result.json`：SHA-256 `29cb3b776154737c0a7b4ecdfa70be3b832891df42a7a05e0f12c4b0660508c4`。逐字节重算冻结源输入 212/212、实际 `frontend/dist` 35/35、原始归档 manifest 29/29，均匹配；原始 R09 临时目录与归档回执相同。实际 Windows Chrome 159.0.8154.113，1366×768 和 390×844，隔离合成工作区及生产构建实际 HTTP，原始事件 67 条，548 个回环响应，7 次受控回环模型协议请求，外部请求与页面错误均为 0。此次不运行额外 GPU 工作；日志记录 GPU 温度峰值 52℃，不将其解释为完整 3D 性能认证。142 个前端测试及 API/旧入口回归为执行代理交付，本独审以源码、实际浏览器回执与原始文件核验为核心，不在资源串行期重复运行全量测试。

## 逐项核验

| 要求 | 独立复核依据 |
|---|---|
| J10–11：分级权限、任务授权、同一审批 | `c3_changes.py` 真实 policy/default/域权限收紧，`native_gate` 检查父任务、Skill 版本/能力及活动许可，原始根证据的第三域也实际校验；旧 `/api/v1/links` 的非投影直写封闭，合并与旧撤销不得绕过正式关系。手动/原生/Notes/关系图路由进入同一服务与提案 ID；模型第一阶段原生调用和后续回执匹配，工具回执为 preview-only，未携带原始正文。R09 证实普通文本文字不是工具、子任务不能取得父授权、授权撤销/任务结束后旧候选不能确认；模型回复并不等同用户确认。 |
| JR61–64 / T02/03/06–10：分项预览、原子、并发、撤销、恢复 | `C3ApprovalFlow`/`C3ChangesMap` 由真实服务器提案版本与选项驱动，旧版本、依赖遗漏、时间到期拒绝；同一视角和分项联动。源码 `BEGIN IMMEDIATE`、专用锁、SQLite 单事务及幂等唯一约束、变更回执；两 TCP 确认同键同回执，独立提案争用产生冲突并重新预览；实际进程退出 71 的故障注入发生在星图/关系/证据及回执表写入后，重启无残留或原文改写。安全撤销仅逆本次 delta，并检测后续结构/笔记依赖；实际后续个人笔记保留，暂停检查点经同机重启需重新预览。 |
| JR77–78 / JR93：原始依据与结论边界 | 实际原始笔记稳定 ID、sourceVersion/sourceOffset/length 定位，版本不一致不拿当前全文假扮原始；只有允许且真实有效的依据参与确认。同源精确复述、已知相同来源、声明转引、来源待核均不得无条件增加独立支持，第三域根权限不能绕。R09 `JR93_actual_ten_derivatives...` 记录十条转引、精确重复不独立、未核来源不支持；撤回后同源 ID 保留，X 独立支持 1 保持 confirmed、Y 独立支持 0 保留原关系 ID 为 pending 且从正式学习导航排除；历史/学习/几何保持。未知来源及任意非精确语义改写不能宣称自动识别真实独立性。 |
| JR96 / JR101：恢复/公开包 | 实际复制恢复保持 workspace ID、历史及九条记录，但 profile instance 区分、旧授权/提案不能在副本使用、默认离线并重配审批与服务；同机原配置、暂停恢复保持。实际公开预览与最终下载的匿名对象一致、取消无文件、原数据零变化；隐藏配置/凭据/原始正文/原始附件未随公共包导出。保留产品尚无独立标签存储的明示限制，不伪称已有标签功能。 |

## 实际图像视觉与 R08 阻断修正

R08 全功能链曾退出 0，但桌面 before 图的两个名字相互覆盖，父/独立星系共享坐标而不能可靠辨认各自对象，本人拒签视觉。R09 未挪动天体锚点：父及独立对象均为 `(173.72,103.12)`，子对象 `(109.4,103.12)`，前后/390 移动端坐标完全相同。`placeCaptions` 仅排布稳定的标签框与引线，碰撞/空间不足时补充独立列表，不伪造天体坐标或关系。独立用原始 `actual_coincident_map_preserves_world_points_and_separates_clickable_names` 的三组实测矩形，两两计算交集，before、after、mobile 均为 0；实测视角 `1.25,22,0` 切换前后恒定，同时真实鼠标三对象、Enter 原对象与移动端密集列表独立定位均通过。目视 `actual-grouped-coincident-labels-before-and-selected.png`、`actual-grouped-coincident-labels-after.png`、`actual-grouped-coincident-labels-mobile.png`，三个名字清楚分开，金色框表示当前定位，共点项的引线和全名列表真实可读。移动 SVG 本身小字号受宽度限制，但有足尺寸、明确的共点列表，不需精确点击重叠圆点。原始画面中的未选项没有被误画成正式对象。

另实际目视 `actual-manual-relation-preview-{desktop,mobile}.png`、`actual-pending-evidence-mobile.png`、`actual-evidence-canonical-read-and-version.png`、`actual-stale-concurrent-approval-visible-conflict.png`、`actual-safe-undo-preview-displays-only-target-change.png`、`actual-paused-checkpoint-after-restart.png`、`actual-C3-public-anonymous-preview-regression.png`、`actual-restored-C3-instance-offline.png`：暗色面板/玻璃视觉体系和对比度一致，分组前后文本、候选和正式语义、原始来源高亮、失效警示、冲突恢复与数据导出限制均明确。审批设置默认收起、三个入口分区而非按钮墙；390 浏览器原始宽度 390、审批内部 369，无横向滚动溢出，长内容正常纵向阅读。工作台保持轻量星图，成长指标/复习入口并行且 3D 是主动进入项。此局部视觉通过不等于最终星球、天然环境、城镇、多类型美术、全局玻璃层级验收。

## 失败的诚实记录

R01 选区驱动断言失败（临时目录已自动清理，只保存实际终端回执）；R02 locator 严格匹配多个 `output`；R03/R04 捕获想法被粘滞顶栏命中干扰；R05 普通 `guide_state` 草稿保存被过宽零写断言计入业务变更，后续仍检查真实业务表/文件零写；R06 Escape 确有界面退回错误，R09 已验证回到同一向导、原按钮焦点、输入草稿及 proposalId；R07 受控复选框异步状态等待问题。R08 功能全链通过但独立视觉拒签，不追认其最终通过，原始文件独立保留在 `browser-run-R08/`。本次只对 R09 最新候选给出通过结论。

**复核范围：C3 #93。** 本人仅独立复核并签署本记录，不自动推进下一个验收阶段。
