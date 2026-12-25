# C6 #96 独立复核记录：PASS（C6 本期范围）

## 核验边界

C6/T10、Q41/Q139、R31–35、JR45–47 及 S09-P #124 当前分摊的向导和任务/记忆产品界面。只核受控本地真实产品、已冻结源与原始证据，不代签 G2、#124、D/E 阶段或真实付费服务。独审未启动 GPU、未改生产代码，不重复争抢独占 CPU/浏览器测试资源。

## 会话、隐私与实际草稿缺陷的修复

- 源级审查已见：C6 日志 GET 均要求有效会话 X-Session（Origin 存在则同源）、查询工作区必须为当前 active path。旧 V2 原始 memories 列表禁止；已有 C6 journal 的旧 /api/chat 禁原始忆列表；兼容星图的旧 unscoped Chat 不再挂载，入口返回同一 scoped Guide，旧 Personalization/browser 记忆不注入。冻结 V1 历史的物理浏览器键未声称被自动迁移或删除；C6 清理边界是本工作区本机 C6 存储与接入路径。
- R06 真阻断：排除会话合成 marker 已经在真实业务库 guide_state.record SQL 和 raw bytes出现，虽 journal 未记录。审查证实原共享草稿 debounce/blur 不看会话许可，CAS 冲突后回复清空未奏效。此失败不是无关测试，原失败与图像保留。
- 最终改为 `useC6Draft` 独立 allowed 会话 CAS；临时及明确排除仅内存，不会对 draft endpoint 写正文。允许会话使用 recordingVersion + expectedRevision + editId；会话上下文/代次和一次提交 edit tombstone 防止重复清空、迟写或迟回复覆盖新输入。同文的新 edit 有不同身份；切排除/再允许提升会话版本并清其原 draft，绝不把临时正文自动迁入允许会话。持久激活 fence 封死旧工作区共享 draft PUT；只在确定无 C6 历史时保留独立旧 C1 draft 的明确恢复入口。旧污染不迁移，secure_delete/VACUUM 与必要 WAL 截断清理旧块。客户端浏览器只记获准会话不透明 ID，不保存正文、回复或历史权限。
- R12实际：先选排除并输入，经过 debounce，无 draft PUT 或任何检测到的 raw/logical marker；成功模型回复仍无原文/摘要/索引/草稿；临时失败请求只保留内存。两实际 tab 在真实长调用期间 allow→exclude→allow v1→v3，旧写和旧发送拒绝，迟回复不得复活，其他获准草稿及同文新 edit 留存。五个隐私 marker 真实停止原服务器再启动后 SQL 与物理文件字节仍全空。实际检查了 localStorage、sessionStorage、IndexedDB、CacheStore 中的 marker，不把 DOM/运行内存或受控外发传输误称为存储。双tab阶段 local=1 是存储条目数，不是 marker 命中（脚本显式断言正文不存在）。
- 实际原文、摘要、search_index 三表可分别检视，未批准回复或 AI候选不是核验。允许记录并非外发授权；排除旧会话既往原文仅供用户管理删除，不纳入实际检索/授权或新长期记忆。逐项清理预览零写，实际删一条指定长期记忆与对应原文/摘要/索引、另两条仍在，另一会话不受影响。长期记忆标来源已清理；不通过人设或查询复活历史。C6 grant 精确用途、模型配置、源/目的会话 revision 与内容摘要校验，明确确认才外发，ABA 后旧 token 拒绝，迟返重验；R12真实单条记忆批准和拒绝，拒绝无模型调用，未选内容和被排除正文不随请求发送。
- R12 实际保留期规则后，以合成测试时钟推进2天并真实重启检查，13 个被清理或禁止存储 marker 的逻辑和原始文件扫描均空，保留三条长期记忆的 source-cleared 标记；来源已清理的未批准私有候选 tombstone 不可原路重放。源码有每60秒 active workspace sweep、启动检查与每次访问检查；不将测试时钟推进冒称等待了现实两天。25业务表、3笔记及已确认 Transformer 实践目标、知识/核验/关系真实回执未被清理，更改人设也不授予读取、工具、核验或学习写权限。条件不明确的回忆不猜测或编造。
- 数据-only ZIP 实际六个条目：universe.json、3原笔记、数据库、manifest；未带 C6 journal/checkpoint/persona/draft/原授权和私有 marker。原工作区同实例重启草稿/任务保留；复制恢复与另建全新工作区各自隔离，真实 workspace ID、profile key、物理 SQLite 文件不同（独立新工作区没有可选 restore UUID 也正确隔离），原实例完整、新实例无继承模型/授权，实际零 provider。此本机记忆及检查点不随 portable 数据-only 备份，不能宣称是全量私有历史备份。

## T10 统一任务、进程中断和证据

- 核心、向导和统一任务页显示同一真实 proposal/task 稳定 ID；实际正式回执由真实 SQL commit 得到，历史与待审/暂停/取消/失败分开，不把候选当通过。UI真实字段展示 Skill/版本、模型、服务、子任务步骤、预算/费用、实际调用及安全失败原因；历史没记录的成本标未知，不编造计数。保护权限和工作区配置。
- 真实 C3 已批准 A 所得 commit 仍在、另一 pending B 未写；C4 实际未确认候选、C5 真实分支同时暂停。旧 C3批准失败，重启同实例不重放，C3/C4原ID重新校验出新预览但未批准。实际 C5 peakConcurrent=2，第一分支 tool/followup已返回两个稳定候选、第二分支实际迟返被拒；checkpoint保留完成 branch1/剩余 branch2。真正关闭原服务、重启后新范围才准重新定位证据：旧scope拒绝；当前明确scope精确 note/version/offset/length；只保存稳定拓扑/绑定/依赖/状态/来源指针，不复活模型生成标题、原因和原文。已绑定候选使用真实笔记标题，未绑定仍 requires-reanalysis，均保持须重新审批；原笔记编辑使旧结构来源失效。独立读取 fresh-restored-safe-topology.json 得两候选实际同ID，分别 current-source 与 requires-reanalysis。实际显式新scope只执行 branch2 两次原生调用，不重放已完成branch1；整个任务业务指纹未变。
- 实际 nested return 同一 task v5→v9，故意延迟真实 GET，新状态加载前陈旧动作禁用，返回后显示当前版本/待确认，原任务、原草稿路线不丢。相关 C3–C5 受控回归和后端核心测试为上游实际执行的证据，独审不虚称重复运行。

## 实际界面与三态

- 原 A7 实体/全息 GLB 实际请求分别 210,988 /115,876 bytes，独立与原文件 SHA256 `4fd15c50eb2a289fbc3b644600fe2dfe882ca66de6073c657c22043084c5d043`、`26b4e291907b73519eb134f38f3b48db80a279b3cea318543379830d4624b2f6` 完全吻合。不是静态替代；实际旋转输入变更 native 像素，原视角保持；机械暖眼、翼形实体与蓝色投影共享 guide.workspace，同名人格且草稿不丢。默认工作台/阅读/390图标或全息 SVG 轻量，不开 GPU；只在显式进入3D场景后载入原GLB。真实地表建筑射线点选并从阅读进入同向导，返回稳定 note，阅读记录与知识状态不改。未启用语音及麦克风。
- R10 视觉问题：桌面抽屉背后文字透出，普通 sticky composer遮部分授权按钮、移动遮会话控件。R12 窄修后实际1366桌与390移动授权图，准确记忆内容和确认/拒绝两个按钮完整可见，均44px高，中心及左右实测 hit=true，composerOverlap=0、授权态 static，普通/低透设置面板及 composer使用实色渐变/实色 opacity1，实际拒绝无调用且草稿保留。真实移动滚动到底后 recall/Skill 控件可操作；桌面 reader 左原文标题/来源/内容、右侧独立草稿对比清晰，原背面表单透字消失。R12核心任务390、分层清理390及全息/图标外形文字可读。普通非授权悬浮输入仍可 sticky，特定星图滚动位置可暂时覆盖外观/导航按钮一小段（截图可见），真实滚动/切换/关闭均可操作；不将之夸称为任意滚动位置零覆盖，也不是最终全产品视觉签收。
 
## 证据完整性与历史失败

- 当前冻结 R12：source 272项、dist 112项，逐文件独立复算全匹配；原始文件 SHA256SUMS 53项全匹配（含清单自身 54 文件）。原始结果 `b637563dd9c97ee3751890dd36458a9a9d2e7e3afaba3ee7d939016990a4d0aa`，status passed，72事件，16实际受控协议回环调用，无外联尝试/页面错误；真实本地服务而非真实外部收费模型。
- 历史失败完整保留：run01 未批准候选 fixture TypeError；run02/03 recall断言；run04旧C3暂停确认断言；run05恢复范围步骤超时；run06排除草稿真实持久化阻断；run07未提交私有候选与后端清理断言；run08恢复超时；run09恢复流程 Error；run10 data-only备份后独立workspace身份断言（空restore UUID语义）；run11备份验证脚本 ModuleNotFoundError。只有最终R12全程通过。不因早先失败已修而篡改原状态。

## 最终决定

报告与总清单均已独立核对：`QA-SHA256SUMS.txt` 301项、105,460,700 bytes逐文件复算，零不符，SHA256 `356e277191d4415e27b12695128d7b778caa7acb21e9c7a360b154e7227666d4`；`report.md` SHA256 `d8ed299b39a5a97b494b47ac2d843c4495592d5ef91dbf2a22cff50abf750b86`。R12 同候选开始/结束哈希验证一致，真实 Chrome 159、1366×768/390×844，689 HTTP、16 受控协议调用、0外联/页面错误，52.31565s。181前端测试和后端C6核心13/C5等基线是执行代理实际 CPU/回环记录，独审未再抢资源。根据真实产品验收、本期已知隐私阻断消除、原三态及控制修复，独立确认 C6 本期通过；普通聊天sticky限制如实保留。未签 G2/#124、完整最终产品、真实外部收费模型；未提交或推送。

