# V2 重建进度

[总工单 #82](https://github.com/Quellisya/Cognisphere/issues/82) · [需求矩阵](REQUIREMENTS_MATRIX.md) · [验收](ACCEPTANCE.md)

G0 由创造者于 2026-12-24 22:44:50（UTC+8）明确批准通过，见 [签收](evidence/G0/owner.md)。S08 后续产品默认轻量知识管理、按需3D与形象化成长。A3 参考收集可与 A1 并行，A5 起须先通过 A1 和 A4。A1 跟踪 [启动检查 403](https://github.com/Quellisya/Cognisphere/issues/83#issuecomment-7948751634)。所有历史复用项等待新口径复测。下表按工单键维护，证据目录为 evidence/工单键/。状态取未开始、进行中、阻塞、失败、待复核、通过。状态变化同时记录提交、实测范围、差距、证据路径及下一步。

2026-12-26 创造者签署 G2，D1 R07、D2 R01、D3/D4 R02 内部技术通过；16:10 G3基础放行，正式进度 **28/40**。新增主助手执行与成果评估整改拆分为 #126/#128/#129/#127/#125，不计入原40主里程碑，[S10实施与验收](G3_POST_ACCEPTANCE_REWORK_20261226.md)。E1可开始；#124仍开放。原G3两轮失败、真实验收组合证据及[放行记录](evidence/G3/owner.md)完整保留。

E1 #103 已由 R01 实际 API / Chrome 及 R02 旧星期编码兼容窄修完成技术复验，正式 **29/40**；[E1 报告](evidence/E1/report.md)。S10 #126/#127/#128 已验本机原生切片，#129 外部 CLI 和 #125 完整传输仍未签。G4/#124 不变。

E2 #104 完成实际隔离API、Chrome桌面和390px验收，正式 **30/40**；[E2 报告](evidence/E2/report.md)。S10 外部 CLI／完整评分和 #124/G4 仍未签。

E3 #105 完成实际独立 API/Chrome、JR95 普通遗忘对照与真实历史纠错，正式 **31/40**；[E3 报告](evidence/E3/report.md)。外接真实账户、#125/#129/#124/G4 不签。

E4 #106 多格式来源、逐项有效核验及 JR98 等价实践实际隔离 API/Chrome通过，正式 **32/40**；[E4 报告](evidence/E4/report.md)，相关S10及G4/#124仍未签。
E5 #107 加权掌握、核验覆盖和确认阶段探索独立实际 API/Chrome通过，正式 **33/40**；[E5 报告](evidence/E5/report.md)，相关S10真实用户账户与G4/#124仍未签。

|键|状态|交付|记录|
|---|---|---|---|
|A1|通过|隔离复现个人宇宙首次失败|冻结 148df76 独立重建，首击/普通消息/个人演示差异实测；测试端口 403 修正，来源负控仍拒绝；[报告](evidence/A1/report.md) · [独立复核](evidence/A1/review.md) · [录像](evidence/A1/first-use.webm)。仅 A1 通过，不代表新版体验通过。|
|A3|通过|G0.01 收集六景作品与构件参考图|六景及 V01–V12 原作索引与三专题已独立复核，10 张 UI 原图及门窗目录三页复验；[参考](evidence/A3/references.md) · [报告](evidence/A3/report.md) · [复核](evidence/A3/review.md)。未回收的创作者附件注明代参，第三方仅链接；不代表原创概念或 G0 通过。|
|A4|通过|G0.02 原创概念与三视图|原创滨海城/地标/通用建筑三份 Blender 母件、同尺度三视与切面、同星系两期成长、九页图册；[交接](evidence/A4/README.md) · [报告](evidence/A4/report.md) · [复核](evidence/A4/review.md)。独立源/像素复核通过，仍是概念，不代表实时或 G0 通过。|
|A5|通过|G0.03 制作可复现的 Blender 样件|高模、原创 PBR、GLB 独立重导逐字节一致；RTX 与独立 Intel 实测地标 1 m 正斜、研究入口 4.28/4.60 m；1m 精修去折面并恢复实体接缝。[交接](evidence/A5/README.md) · [报告](evidence/A5/report.md) · [复核](evidence/A5/review.md)。未证明整城或 G0 画质/性能。|
|A6|通过|G0.04 同场景验证 Web 渲染方案|RTX 5070 Chrome 原生 2560×1600，12/12 有效串行实测、同素材雨夜航线，Three r187 WebGPU 优先和明确 WebGL2 兼容；Babylon 首轮着色器回退已排除。仍有47次帧间隔>33.4ms，整城/G0 未通过。[报告](evidence/A6/report.md) · [独立复核](evidence/A6/review.md) · [实机画面对照](evidence/A6/real-render-comparison.jpg)。|
|A7|通过|G0.05 组装高精度地标与通用建筑库|五段式提示词与原创可编辑源，完成地标、研究中心、通用模块、向导三态及天体/地表；4 实机回执/29原生截图、真实拆装与生成；独立复核通过。[报告](evidence/A7/report.md) · [复核](evidence/A7/review.md) · [实机装配](evidence/A7/real-assembly.webp)。不代表 G0。|
|A8|通过|G0.06 打通轨道、云层与滨海山谷|4 实机回执/21原生截图/3908姿态，轨道52km→66m同场景穿云，七生态与五景、锁定重开、学习哨兵不变，独立复核通过。仍有59街坊重复体块与云团规则感，A9/G0完善完整街区及细节。[报告](evidence/A8/report.md) · [复核](evidence/A8/review.md) · [连续实飞](evidence/A8/real-descent.webp)。|
|A9|通过|G0.07 验证动态城市与离线施工|双模板同位五期，六类新街坊与真实文明动态，离线仅授权工程完工，独立三指标、同量能量、样式/实体及纠错/演出不重奖；4硬件回执/33原图，54测试和终审通过。[报告](evidence/A9/report.md) · [复核](evidence/A9/review.md) · [实机施工](evidence/A9/real-construction.webp)。最终整城、性能和G0未验。|
|A10|通过|G0.08 自主飞行并进入知识空间|3真实硬件回执，29原图，双自由航线46km→83/84m、终点差204m，真返轨；实际拾取/全息/阅读/真实镜头还原，JR103三层灰度只读，独立终审通过。首次进星系冷卡顿1–1.25秒、场景及控件待A2完善。[报告](evidence/A10/report.md) · [复核](evidence/A10/review.md) · [东线](evidence/A10/runtime/results/east/manual-flight.webp)。不代签G0。|
|A2|通过|G0.09 集成六景、向导与隔离验收工具|统一离线三维入口；四尺寸 V01–12、67原图及连续53.648秒录像、补验三态及JR103；原生2560×1600雨夜18秒最低整秒142/133FPS，无>33.4ms，冷进/返仍74/125ms，独审通过。[入口](evidence/A2/README.md) · [报告](evidence/A2/report.md) · [复核](evidence/A2/review.md)。仅技术候选。|
|G0|通过|G0.10 创造者亲验三维样板世界|22:44 创造者明确批准当前美术与 G0 通过；[签收](evidence/G0/owner.md) · [报告](evidence/G0/report.md) · [独立复核汇总](evidence/G0/review.md) · [机位](evidence/G0/shots.md)。#123 隔离实测、S07混合建筑保留，剩余卡顿与道路/材质后续迭代；S08轻量默认、直观成长统计与阶段演出纳入 B1/G1/E7/G4。|
|B1|通过|创建个人宇宙并进入自定义星系|实际隔离个人工作区、稳定身份、手动星系/双行星/卫星与重开；S08 默认、阅读、复习零3D，显式 WebGL2 复用 A7，演示零写入；47 前端测试、真实 Chrome 与回环 API、独立复核通过。[实测](evidence/B1/report.md) · [独审](evidence/B1/review.md) · [浏览器证据](evidence/B1/browser-run/README.md)；Docker 与 B2–B4/G1 待验。|
|B2|通过|从轨道连续穿越大气自由飞行|真实个人行星两条独立手控航线，46km 连续穿越实体云到4m网格净空，异地地貌与手动升空、原镜头恢复；67 前端测试、真实 Chrome Intel WebGL2、独审通过。[实测](evidence/B2/report.md) · [独审](evidence/B2/review.md) · [航线](evidence/B2/browser-run/approach-a-continuous.webp)。B3/B4/G1 未验。|
|B3|通过|在自然扩张的聚落里定位知识建筑|真实知识ID与持久地块、独立证据解锁、实际网格拾取/关联光路/专注返回，跨区移位及外观预览确认、增量重启稳定；84前端测试、28地块API、真实 Chrome 及 S07同帧补验、独审通过。[实测](evidence/B3/report.md) · [独审](evidence/B3/review.md) · [实际混合资产](evidence/B3/actual-hybrid-s07.png)。成熟成长、B4/G1待验。|
|B4|通过|沿光路跨域并逐层返回|真实正式有向航道、无边自由跃迁、独立稀疏学习路线，星系聚合与SVG网络同选中、三建筑同原笔记、逐层真实相机/滚动复位；99前端测试、真实API、Chrome主验和同构建滚动补验、独审通过。[实测](evidence/B4/report.md) · [独审](evidence/B4/review.md) · [实际航道](evidence/B4/actual-formal-route.png)。G1须创造者亲验。|
|G1|通过|创造者亲飞并验收返回路径|2026-12-25 11:24 创造者亲验后明确批准本版本基础功能通过。界面、美术、自然城镇、宇宙背景/核心/轨道及多类型行星最终整改另列 #124，F3/G5 发布硬门禁，不能冒充最终视觉通过。[签收](evidence/G1/owner.md) · [报告](evidence/G1/report.md) · [独审](evidence/G1/review.md) · [六路及多类型最终设计](evidence/G1/final-visual-plan.md)。|
|C1|通过|从独立向导配置模型与恢复草稿|真实图形模型配置、隔离草稿/建议、私有 Skill 原生只读调用与后继回执、JR96恢复隔离/JR97独立AI笔记及同ID挂载；S09-P统一玻璃UI、真实轻量宏观星图/现有成长统计、固定3D场景侧栏。113前端测试、回环API、Chrome最终R09及独审通过。[报告](evidence/C1/report.md) · [独审](evidence/C1/review.md) · [实际工作台](evidence/C1/actual-workbench.png)。真实外部模型、C5宇宙精制资产、G2未验。|
|C2|通过|跨页查找原文并管控外发|实际共享原文、精准检索、AI/个人笔记独立、版本恢复、源权限、原生任务与预算隔离、匿名公开预览；S09-P 桌面/移动统一阅读、同名来源及可读性修复。127前端测试、回环API、Chrome R10及独审通过。[报告](evidence/C2/report.md) · [独审](evidence/C2/review.md) · [实际笔记](evidence/C2/actual-archive-selected-list.png)。公开v2仅明确选中附件匿名元数据，C4导入待做；G2真实付费模型未验。|
|C3|通过|分级批准、冲突恢复与安全撤销|统一真实手动/native提案审批、依赖差异选择、跨域严格及任务撤权、冲突重审/原子幂等/真实进程中断零半写、安全撤销及JR93独立证据与待证；S09-P 同一真实图列表、同坐标标签避让、键盘/移动端。142前端测试、回环API、Chrome R09及独审通过。[报告](evidence/C3/report.md) · [独审](evidence/C3/review.md) · [实际地图](evidence/C3/actual-grouped-coincident-labels-before-and-selected.png)。G2真实在线模型/#124未验。|
|C4|通过|对话共建并选择性导入星系|普通建星与显式建域、增量复用/歧义隔离/选择依赖、资料与历史分类、AI独立笔记同ID、C2 v2匿名元数据导入；六族持久环境配方和原创多视概念图册，A2/A10深空及A7原资产实际接入。149前端测试、真实Chrome R03、两阶段中断恢复与独审通过。[报告](evidence/C4/report.md) · [独审](evidence/C4/review.md) · [六族概念图册](evidence/C4/planet-atlas/README.md) · [实际类型](evidence/C4/actual-six-planet-family-picker-desktop.png)。D完整3D生态、C5/G2/#124未验。|
|C5|通过|从碎片补齐多层与类比候选|真实原生分支并行、候选多层/类比、稳定证据指针、同名歧义与依赖、局部超时/预算/取消撤权/真实复习目标建议，C4人工确认才收录；S09-P原创三维认知天文仪、三族星系、四层航道、实际跨域往返与远近LOD。165前端测试、R08真实视觉+R09同冻结互补业务回归、独审通过。[报告](evidence/C5/report.md) · [独审](evidence/C5/review.md) · [真实宇宙](evidence/C5/actual-C5-four-independent-orbit-overlays.png)。真实外部模型、C6/G2/D1及#124未验。|
|C6|通过|跨会话回忆和分层清理|真实跨会话、拒存、手动与周期分层清理、独立长期记忆、一次性明确外发；真实单会话草稿CAS及排除/并发ABA逻辑物理零残留；C3/C4/C5同ID任务、暂停重启且不重放、候选安全结构/新scope、源清理失效；S09-P原A7三态同身份、按需3D/统一阅读抽屉。181前端测试、真实Chrome R12及独审通过。[报告](evidence/C6/report.md) · [独审](evidence/C6/review.md) · [实际向导](evidence/C6/actual-C6-reader-requested-light-guide-same-draft.png)。G2真实授权模型及创造者验收仍未通过。|
|G2|通过|独立核验多轮协作与权限|创造者明确签收基线 `6623504d`。固定 CPU 14套、真实 DeepSeek 28次（合成数据，¥0.148676 保守估算）、R07 四段实机录屏及 R08 同候选 J11/AT07/J02 补验与独审均归档。#124 四项体验反馈为中期硬条件，D1 按依赖启动。[签收](evidence/G2/owner.md) · [报告](evidence/G2/report.md) · [R07 独审](evidence/G2/review.md) · [R08 独审](evidence/G2/supplement-r08-review.md) · [录像索引](evidence/G2/browser-replay.mp4.ref)|
|D1|通过|在地表找到刚刚对话创建的知识|#98 R07 内部技术通过：真实选择建域/待建原文、桌面与390px、三族实际地表水系与旧地块保护、真实两族公共桥；岩谷真实随机种子岸桥安全降级，原QA exit1保留。236前端测试、15套真实API、三个旧外圈位置、零业务写；其他三族完整水系与可选美术留 D2/G3/#124，不代签 G3。[报告](evidence/D1/report.md) · [独立技术复核索引](evidence/D1/review.md)|
|D2|通过|让向导巡检整张星图并持续维护|#99 R01 内部技术通过：实际万级 9999 扫描＋1 真实失败，256 同任务重启恢复、四节点增量、迟返取消、证据撤回与旧审批409；核心/向导/星图同建议、青穹三态明确加载、390px复测；0费用、无未经确认的正式业务写，244前端/14实际API回归；G3/#124不签。[报告](evidence/D2/report.md) · [独立复核](evidence/D2/review.md)|
|D3|通过|审查跨域类比并撤回自动关联|#100 R02 内部技术通过：原文/候选/正式/待证分层，双端授权、独立依据与同 proofId 撤回恢复；实际 254 正式航行样本、同 ID pending/恢复；原失败及同库补证保留；257 前端/13 实际 API 回归；G3/#124 不签。[报告](evidence/D3/report.md) · [独立复核](evidence/D3/review.md)|
|D4|通过|预览并确认知识重新归类，保留原址导航|#101 R02 内部技术通过：实际预览/取消/确认、迁移/拆合/配方及外观历史恢复，双端及历史权限，真实历史港/254 非正式跃迁样本、原相机返回误差0、未增加正式关系/奖励，原失败保留；G3/#124 不签。[报告](evidence/D4/report.md) · [独立复核](evidence/D4/review.md)|
|G3|通过|创造者验收个人建图与主动维护|2026-12-26 16:10 创造者明确要求拆出后续问题、不要继续卡在G3，基础验收放行。保留14:40否决及R01–R03真实整改、独立组合证据；新反馈未冒称已完成，S10五单分期接入E1–E7/G4/F。正式28/40；[签署记录](evidence/G3/owner.md) · [技术候选报告](evidence/G3/technical-candidate-report.md) · [S10后续任务](G3_POST_ACCEPTANCE_REWORK_20261226.md)。#124保持开放。|
|E1|通过|从目标访谈排出可调整的学习航线|#103 E1 R01 实际 API/Chrome 技术通过，R02 仅修旧星期编码兼容且实际重启/预算/休息日 409 回归。真实模拟 78/正式凭据/独立核验三指标分离，锁定、共享复习、暂停、预览/CAS、路线定位及原成果保全。S10 #126/#127/#128 原生切片实际通过；#129 CLI、#125 完整传输和 #124/G4 未签。正式 29/40；[报告](evidence/E1/report.md) · [独立复验及窄修](evidence/E1/review.md) · [R02 冻结](evidence/E1/native-partial-r02-candidate.json)|
|E2|通过|按学习目的推荐外部资源|#104 R01 真实隔离 API/Chrome 技术通过：可信来源及章节、按真实目标和知识／前置缺口本地推荐、四类筛选、私人资料与真实状态时间、8 SSRF 负例、390px 默认轻量。实际 0 外部请求/0 付费，保护证据与掌握不变；公共链接未冒充在线核验。正式30/40；[报告](evidence/E2/report.md) · [复验](evidence/E2/review.md) · [冻结](evidence/E2/r01-final-candidate.json)|
|E3|通过|完成可恢复考试与诊断复评|#105 R01 实际隔离 API/Chrome 通过：版本草稿、计时提交、PDF、复评历史、模拟/正式/独立证据分离，可信合成 CLI 与原生协议、真实诊断导航；JR95 历史误评纠正当前待补证，对照普通遗忘目标完成/贡献/核心阶段不退。原失败定位器保留、实际公网及付费0；#125/#129/#124/G4不签。正式31/40；[报告](evidence/E3/report.md) · [独立复核](evidence/E3/review.md) · [最终冻结](evidence/E3/r01-final-candidate.json)|
|E4|通过|多模态项目逐项自适应核验|#106 R01 独立实际 API/Chrome 通过：七类证据、历史/新增项目版本、个人声明/团队背景、精确原始根及撤回恢复、真实 E3 原生/可信CLI、选择性C4归属、JR98等价实践不重复计分。图片待视觉、链接/仓库仅引用且不外发，实际账户和费用0；#125/#129/#124/G4不签。正式32/40；[报告](evidence/E4/report.md) · [独立复核](evidence/E4/review.md) · [最终冻结](evidence/E4/r01-final-candidate.json)|
|E5|通过|查看单项掌握与阶段探索|#107 R01 固定候选独立真实API/Chrome通过：正式加权90（非等权92.5），实际10/100覆盖，候选新增与独立阶段保旧、显式扩充60/150=40；实际0–4获准版本与真实纠错历史分离、C4规范去重、E4有效证据撤回恢复、冷重启。临时目录异常后耐久精确恢复及复验，#124/G4/S10未签。正式33/40；[报告](evidence/E5/report.md) · [独立复核](evidence/E5/review.md) · [最终冻结](evidence/E5/r01-final-candidate.json)|
|E6|未开始|在时间预算内抽查建设中的成果|等待 E5|
|E7|未开始|观察文明、认知核心与成长报告|等待 E6|
|G4|未开始|独立复算学习证据和地表变化|等待 E7|
|F1|未开始|安全迁移、浏览导入与实机回退|等待 G4|
|F2|未开始|大图性能、无障碍与双语回归|等待 G4|
|F3|未开始|从开源候选包复现完整旅程|等待 F1 F2|
|G5|未开始|创造者与三名独立试用者放行|等待 F3|

## 复用清单

起点 dev/v2 的 d4821fd，源自独立 2ece9a0 开发线。V1 v1-snapshot-148df76 冻结。以下仅为已发现的实现或记录，均未通过新关口。逐项按矩阵中的替代工单复测，填写实际通过范围、差距和证据，未通过部分重做。

|旧单|提交与证据线索|仍需验证|
|---|---|---|
|58、59|77f94a1、37b731f，V2-ENV、V1-REPLAY|独立卷和首击重放|
|60、61|5a03bc9、203fa06，V2-60、migration_e2e.py|港口与投影共享身份、实机恢复|
|62、63、64|c3f3570、923af25、b9ad6cd，V2-62 至 64|共用场景与导航有基础，缺完整自由飞行和知识聚落证明|
|65、67|各自旧工作树未提交脚本|保留原处，跨域与规模重新测|
|66、68|8ca2cda、5767cb0，V2-66、68|六景、独立入口与跨模式草稿|
|69、70、71|4feb3d3、66861e4、8c1d8a4，V2-69 至 71|真模型、历史清理、任务授权与并发撤销|
|72|dev/v2-72 的 2482499，未合入|模拟协作须重验真实对话至地表|
|73–81|无可直接采信的新验收|逐项按矩阵执行，#74 真人要求转 G5|

待实测校准的项目包括 R9 各项权重、汇总权重映射、自评信任与地表变化阈值。未经验证不得宣称为创造者确认值。

联合访谈 JR31–103 的工单验收增量已登记于 tickets.psv；JR 独立于旧 Q 编号，见 [联合评审对照](JOINT_REVIEW_SYNC.md)。此处只更新规格和本地追踪，不改变任何状态或放行结论。

[七场景规格桌演](SCENARIO_REVIEW.md)所及十一项决定（JR93–103）已获创造者确认。此项工作只同步规格、工单验收条款及需求追踪，未进行功能实跑或真机验收。工单通过数仍为 0，G0 尚未放行，G1–G5 的前置门禁不变。

[内部工具与 Skill 的 T01–T10](TOOL_SKILL_REVIEW.md) 已获创造者逐项确认。本轮为**规格同步**：14 张已有执行/复验工单新增[操作及否决条件](tool_skill_tickets.psv)，总工单索引此变更；不新建交付依赖、不改 40 单与 44 条依赖，不更新功能通过数、任务状态或关口放行。真实模型、原子写入、重启续跑和个人宇宙仍需按 [AT01–AT10](ACCEPTANCE.md) 实测。


S09-P：创造者要求不将视觉制作拖至最终阶段。[C/D/E 分阶段视觉生产路线](evidence/G1/visual-production-roadmap.md) 已补入各实际生产工单和 G2/G3/G4 门禁；F 仅回归与修复。#124 保持开放，G1 基础功能通过不改，16/40，本段系S09-P同步时的记录；随后C1已完成。
