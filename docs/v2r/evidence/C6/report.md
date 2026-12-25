# C6 / #96 独立实机验收报告（R12 单候选全链）

**结论：PASS（C6 冻结候选独立实机技术范围）。** 这是完整 R12 单次生产候选实机通过，不依赖拼接旧版截图获得 PASS。未签署用户最终验收，不等于 D1、G2 或 #124 的最终产品验收；本审查未提交代码、未推送、未访问真实个人工作区或付费模型。

## 1. 冻结候选及环境

- 开发基线 HEAD `9cba3908e87098a820905c1732efa9fef9494750`；实际测试的是其上的冻结待提交生产树。后端 `c6_journal.py` SHA256 `05cae26622f7ed1d6595b87be58f8f8d554fe8fd2019ec5690b7853e4de86672`，`c5_analysis.py` SHA256 `7806cd183d61c2492ad06ec9cc7d122c5f81d94d3cda5b5eb31bf290bd847b3c`；入口 `index-D6zZgTBv.js` 哈希 `9c13481e2ea088d6b0c4b3407cb7d3cbcfe4cb555bf31772b57aece43d52e6ff`，CSS `index-ByYpf86G.css` 哈希 `a12303d4146e0f7fcd9389dbd3118aef6decd21ea98956469a9c769316a0018f`。完整输入（含生产源、QA 脚本和原资产）272 项、实际 dist 112 项开始和结束逐字节一致，`sameCandidateByteHashesVerified=true`。
- 最终 R12 正式集成 58 文件/181 前端测试通过（集成负责人 CPU 证据）；后端负责人的实际回环与 C1–C5 重点回归是独立补充证据，不声称本报告重跑了所有旧版本单测。
- Chrome 159.0.8154.113，真实 ANGLE Intel UHD Graphics Direct3D11，视口 1366×768 和 390×844；NVIDIA 温控另测 48 样本，53–55°C，预检 52°C / 利用率0，结束 52°C / 利用率0（非 Intel 自身温度）。启程小于70°C，达到78°C停止/82°C硬停，实际未触发。
- [R12 原始报告](browser-run/c6-result.json) SHA256 `b637563dd9c97ee3751890dd36458a9a9d2e7e3afaba3ee7d939016990a4d0aa`，exit 0、status passed、72 项实际里程碑、52.31565s，689 个浏览器实际 HTTP 响应、16 次实际回环供应商协议调用。外部请求和页面异常皆 0。54 文件（49 PNG）和[原始 SHA256 清单](browser-run/SHA256SUMS.txt)保留。
- 仅隔离新建合成工作区、回环本机模型 stub；真实协议、真实持久化、真实浏览器可信点击。合成历史核验是明示导入的测试夹具，不冒称模型现场真评分。周期自动清理使用第三个真实服务器进程，明确仅在测试进程将 journal 时钟推进2天，不伪造删除回执或修改持久化业务数据。

## 2. C6 权限、历史、草稿与记忆

| 场景 | R12 真实通过 |
|---|---|
| 用户控制记录 | 明确允许的普通会话实际原始轮次、摘要、全文搜索索引等 SQLite 逻辑层均存储并对应同一真实 ID；用户亲自保存三类长期记忆。明确排除只调用本次实际消息，不产生 turn/summary/index，也不能从排除会话创建长期记忆。 |
| 排除草稿物理不留存 | 明确选择排除后再填与 R06 相同的合成原文，等待 700ms，0 draft PUT；服务器直接旧草稿写亦拒403。真实发送成功后原文、回复、逻辑 SQL、原始文件字节、localStorage/sessionStorage、IndexedDB、CacheStorage 均无合成 marker。临时未记录会话真实供应商503后，未发输入仍在当前内存，磁盘/浏览器存储无 marker。另一允许会话的独立草稿保持。 |
| 双窗口竞争及 ABA | 第一真实浏览器页允许会话的原始草稿 v1 已存，真实回环调用在途；第二真实同工作区页明确排除→重新允许 v3，旧 PUT 在排除403、重新允许后409、旧请求发送409，实际仅1个在途旧 provider 调用。第二页实际保存的新编辑 ID、正文和另一允许会话的草稿均保持；老响应不产生历史轮次或草稿回执，不覆盖新编辑；旧 marker 物理及逻辑全无。 |
| 同实例重启 | 停止真实服务器、换端口及新浏览器 context 后，实际同 ID 选择允许会话恢复完整持久草稿；另一允许草稿仍在，R06 同原私料、新临时失败、撤权迟到共5个 marker 的逻辑/原始字节和浏览器存储全无。旧全局 `guide_state.prompt` 为空，不恢复无权限记录。 |
| 多源记录与明确拒存 | 录过后再排除的会话仍只在本地管理中保留旧历史，检索及记忆外发授权不可用；直到用户明确清理。新会话实际请求不得带先前排除/允许却未授权的其他原文、摘要、长期记忆。 |
| 本地准确回忆 | 真实UI选择具体问题/自然语言“上次定了什么学习目标，还有什么没做”均走本地 recall，无模型调用。已确认目标、待审建议、历史交流区分；未知、排除、已删除原文/记忆明确无结果，不编造。 |
| 人设无越权 | 同实例重启后真实保存名称“知穹测试向导·蓝环”和指定交流风格，权限保持。实际单记忆预览→明确拒绝0调用→重新预览确认→实际调用只含获准的一项长期记忆与指定人设；拒非法原始记忆字段、改用途、重放旧 grant。 |

原图：[允许记录三层和手动记忆](browser-run/actual-C6-authorized-record-three-layers-and-explicit-memory.png)、[排除收到回复但无持久](browser-run/actual-C6-excluded-transient-conversation.png)、[不记录失败仍在内存](browser-run/actual-C6-temporary-failed-no-persistence.png)、[双窗口新草稿/迟返之前](browser-run/actual-C6-new-per-conversation-draft-before-old-provider-reply.png)、[迟返后](browser-run/actual-C6-new-draft-unchanged-after-late-provider-reply.png)、[真实重启](browser-run/actual-C6-same-instance-server-restart-guide-draft-exact.png)。

## 3. 统一任务目录、恢复、证据追溯与正式边界

- 真实 C3 既有已批准关系和永久回执，另创建未批准关系候选、C4未批准建域，预览零写；核心和向导打开同一个实际稳定任务 ID（含390界面）。各自真实暂停，旧 C3/C4 确认请求拒绝。重启后原已提交回执不可重放，原两种待审任务保持 ID 并重新预览升版，不自动批准。
- C5 真两分支并行峰值2：第一分支实际 tool+followup 得到两个稳定候选（一个绑定已有 `Transformer 实践`、一个未绑定），第二分支真实回环在途；实际暂停第二时第一安全结构保留、未批准，原生成文案不持久化，原文只保留版本/偏移/长度与身份，迟到第二无候选、无 followup。旧 scope 读原件及历史结构均拒绝，新的明确 scope 精确读受权原件字符，不附加未选笔记尾部。实际恢复预览仅含第二仍未完成分支，点击确认后两个真实回环调用，第一不重放。
- 新增历史结构真实 UI：旧 scope 核对按钮禁止；新限定另一原件的 scope 两项皆 source-unavailable 且不显示旧生成标题；新有效 scope 仅真实稳定绑定显示现存原笔记“Transformer 实践”，未绑定则明确需重新分析，0 历史授权重用、0 新模型、0 业务写。真实 [暂停安全 checkpoint](browser-run/pause-safe-checkpoint.json)、[新授权安全结构响应](browser-run/fresh-restored-safe-topology.json)。
- R08 任务目录过期真缺陷回归：实际 C5 恢复后按 Escape 回同一原 C6 任务，故意暂缓真实 GET（不伪造返回）期间旧操作全禁用；放行后 v5→v9、真实状态 pending（C5 ready 指未批准候选），不再展示可恢复旧检查点动作。原已批准状态/任务 ID 不变。
- 整体 C6 记录/清理、逐项外发、人设和任务恢复过程中的业务快照严格比较：25 个业务表（含正式关系、三笔记、真实目标、计划和历史核验）及相关原始文件/业务 API 均保持；未批准不形成正式知识、关系、成果、贡献。不是以 UI 表面没变当零写。

原图：[核心/向导同任务 390](browser-run/actual-C6-core-same-stable-task-id-mobile.png)、[历史结构无证不可用](browser-run/actual-C6-historical-structure-restricted-no-generated-title.png)、[当前明确授权的真实标题](browser-run/actual-C6-historical-structure-authorized-real-title-unbound-needs-reanalysis.png)、[恢复前后](browser-run/actual-C6-resumed-analysis-same-id-ready-branch-retained.png)、[迟延 GET 旧按钮锁定](browser-run/actual-C6-nested-return-stale-actions-locked-before-real-GET.png)、[同 ID 最新版本](browser-run/actual-C6-nested-return-same-task-current-version-and-status.png)。

## 4. 分层清理、周期清理、隔离与备份

- 对话 A 实际逐项清理预览显示 raw/summary/index 各1，三项长期记忆可独立勾选；仅勾一项真实删除后，其他两项保留且显示“来源已清理”，另一对话不受影响，旧外发 grant 拒绝；SQL 逻辑和原始文件均未发现已删合成 marker。取消/未选项目不被清掉。
- 保存实际 1 日保留期且当前立即检查为 0；重启第三真实进程并仅模拟经过2日，产品配置自动清理实际全部到期对话，撤销私有历史关联的未批准原生 C4 候选（仅泛化 tombstone，不复原私有文案、不接受旧确认/恢复），13 个已清理原文、回复等 marker 的逻辑查询及原始文件扫描均无结果。3 项明确保留的长期记忆保持稳定 ID 且来源已清理。正式25业务表及3笔记/规划/核验不变。
- 业务数据备份真实浏览器导出 ZIP、6 个成员：universe、3笔记、数据库和 manifest；无原私有目录、设置/凭证、任务执行权限、草稿或测试私密 marker。真实恢复副本：workspace ID 保持、独立恢复实例 ID 新生成，正式笔记/关系/天体相同，provider 回到 skip，记忆/对话为空，无历史权限，拒旧任务/对话 ID。
- 另建真正新空工作区：不同独立路径及随机 workspace UUID，实际生产 profile 散列不同，独立 SQLite 文件；真实新库 memories/turns/conversation_drafts/conversations 均0行，原库≥3条长期记忆。两新建普通工作区可空的 `profileInstanceId` 均 null，额外恢复 UUID 只在恢复副本生成，不能把两个 null 相等误报为数据共享。真实 stale path/旧 ID 被拒，回原工作区核对草稿、记忆及所有原正式数据仍在且相同。恢复或区分工作区没有调用供应商。

原图：[逐项清理回执](browser-run/actual-C6-cleanup-actual-delete-receipt.png)、[保留长期记忆](browser-run/actual-C6-periodic-cleaned-source-memory-kept-restart.png)、[真实恢复独立副本](browser-run/actual-C6-independent-restored-copy-no-journal-or-draft.png)、[另建空工作区](browser-run/actual-C6-second-workspace-no-shared-memory-or-task.png)。

## 5. 真实三态、界面安全及基本可读性

- 默认工作台和轻量阅读没有 WebGL/3D 请求，简化图标、轻量全息 SVG 都属同一 `guide.workspace`（不冒称轻量图标加载 GLB），实体在轻量模式禁止。用户主动进入真实3D星图后才加载 A7 实体/全息原 GLB，HTTP/dist/旧资产完全字节一致：实体 210,988 bytes SHA256 `4fd15c50eb2a289fbc3b644600fe2dfe882ca66de6073c657c22043084c5d043`；全息 115,876 bytes SHA256 `26b4e291907b73519eb134f38f3b48db80a279b3cea318543379830d4624b2f6`。真实 onAfterRender、键盘 ArrowLeft 后 native PNG 像素变化（减少动态开启）、原场景 camera 位置精确不动，实际关闭返回。地表3D原模型真实几何命中同知识、专注阅读中只用户主动打开轻量向导，关闭恢复原笔记。
- R10 透明背景叠字真视觉问题已修：R12 正常蓝灰玻璃高光实际 computed opacity1、全不透明 RGB 渐变 stops、无 backdrop-filter；低透明实际 opacity1、实色 rgb(25,42,64)。看实际桌面地表阅读图，右栏不再透出“自由目的地”等后层文字，左栏真实笔记清晰、可关闭向导恢复完整阅读。普通桌面 composer 保留滚动时不透明停靠条；用户明确授权面板和390移动端转为正常文档流。
- 1366×768 和390×844实际授权两钮的完整可见矩形高44px，中心+两内边点3/3真实 hit，composer overlap=0，position=static。手机真正滚动点“拒绝外发”无模型且草稿不变；桌面重新预览才明确点击确认；移动端真实滚动并点本地回忆，末端“Skill 工作流”真实展开/关闭，都保稿/0模型，非仅检查控件存在。
- 我目视核对了本候选的地表阅读/向导、桌面与移动端授权、低透明和移动端末端控件原PNG：后层文字不再透，授权按钮无遮挡可读，旧 A7 实体/投影轮廓清晰。普通桌面停靠 composer 在滚动中会占自身区域，已为可滚内容留空间；不把这种设计夸称整个成熟产品美术已经验收。

原图：[轻量图标](browser-run/actual-C6-workbench-light-guide-icon.png)、[轻量全息390](browser-run/actual-C6-mobile-light-guide-hologram-not-3D.png)、[实体 native](browser-run/actual-C6-A7-solid-native-before.png)、[全息 native](browser-run/actual-C6-A7-hologram-native-before.png)、[实体旋转](browser-run/actual-C6-A7-solid-native-rotated.png)、[全息旋转](browser-run/actual-C6-A7-hologram-native-rotated.png)、[原地表阅读及不透底向导](browser-run/actual-C6-actual-planet-focused-reader-light-guide.png)、[桌面授权实际两控件](browser-run/actual-C6-desktop-memory-preview-buttons-clear-no-composer-overlap.png)、[390拒绝外发](browser-run/actual-C6-mobile-memory-preview-refusal-fully-reachable.png)、[低透明模式](browser-run/actual-C6-low-transparency-opaque-guide-material.png)、[390真实滚动点击](browser-run/actual-C6-mobile-scroll-real-recall-control-not-covered.png)、[末端 Skill 控件](browser-run/actual-C6-mobile-bottom-skill-real-open-control.png)。

## 6. 原始失败留档（所有保持真实退出状态，不篡改）

| 运行 | 停止原因及处理 |
|---|---|
| [R01](failed-attempts/run01/c6-result.json) | QA 解包真实 C3 confirm 函数 tuple 的错误，非生产。 |
| [R02](failed-attempts/run02/c6-result.json)、[R03](failed-attempts/run03/c6-result.json) | 业务表哈希差异；完整增量显示只有真实旧 analogies/analogy_reviews GET 延迟建表，非正式内容写。R04先真实只读 GET 并 SQL 断言两表空，不排除后续哈希。 |
| [R04](failed-attempts/run04/c6-result.json) | QA 误要求暂停后模型私有原文持久化。按冻结隐私约定改为稳定安全结构及原文指针，fresh scope 再核对，严格证明不恢复旧生成文案。 |
| [R05](failed-attempts/run05/c6-result.json) | 任务恢复已完成，QA 未处理嵌套抽屉便点 inert 工作台。保真实截图。 |
| [R06](failed-attempts/run06/c6-result.json) | **真正隐私缺陷，不通过**：显式排除原文留在旧全局 guide_state，页面草稿保存失败。停止；改每个允许会话独立 CAS，排除/临时仅内存、真实迟到版本拒绝、迁移旧污染。R07–R12重测；R12逻辑/物理和浏览器存储均零。 |
| [R07](failed-attempts/run07/c6-result.json) | 修复后的隐私、双窗口ABA通过；另一个实际 API 写推进草稿版本，UI正确显示 CAS 冲突。QA增加真实用户确认重试，不弱化同 ID 持久。 |
| [R08](failed-attempts/run08/c6-result.json) | **真正统一目录刷新缺陷**：嵌套恢复结束后旧暂停 v5 显示。停止并修复，R09证明锁，R10–R12证明实际最新 v9。同任务稳定 ID。 |
| [R09](failed-attempts/run09/c6-result.json) | UI真实三种范围结构和滞后请求锁定已过；Playwright harness 先移除路由再继续已处理请求的异常。R10改先继续真实请求。 |
| [R10](failed-attempts/run10/c6-result.json) | 全业务/视觉/周期/备份通过，最后QA将普通工作区可空恢复 UUID 误当必须不同；另经目视发现 Guide 抽屉背景透字、滚动停靠覆盖容易误读的视觉问题，R12 CSS 修复。 |
| [R11](failed-attempts/run11/c6-result.json) | 新空间 QA 工具从 qa 目录 import 后端模块失败；改按真实 manifest 计算 profile key 并验证实际独立数据库的行与物理文件。另真实移动滚动点击通过。 |
| R12 | 全部实际运行 PASS，包含前述真问题整改的同候选验证。 |

原失败目录共246文件，全部各自原始 SHA 清单已验证。最终报告不承诺所有未来平台、硬件或取证级彻底删除，也不夸大未经现场真实线上模型验证的性能；这里只限定实际隔离合成样本的原始字节、逻辑持久化和真实UI。后续用户可对实际个人使用环境做关键验收。