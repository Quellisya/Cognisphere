# 需求与验收矩阵

由 tickets.psv 和 issues.json 生成。变更后运行 python docs/v2r/check.py --render。每行的实测状态与证据见[进度](PROGRESS.md)。

工单|阶段|前置|操作|预期与否决条件
---|---|---|---|---
[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) 隔离复现个人宇宙首次失败|G0|无|冻结 V1，在独立端口和卷重放空白首击、个人与演示导航、聊天创建|提交首击录像、失败对照和隔离证明，触碰原卷或复用旧验收结论即失败
[A3 #115](https://github.com/Quellisya/Cognisphere/issues/115) G0.01 收集六景作品与构件参考图|G0|无|按六景搜集实景、专业作品、实时截图及门窗机械细节，索引作者、原图页、视角、观察重点和权利边界|逐景可回看原图，分别标注可借鉴和不采用之处，禁止用未获许可素材充当项目资产
[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116) G0.02 原创概念与三视图|G0|A3|从海湾、山脊到机械环确定城市轮廓，为专属与通用建筑绘制三视图、尺度和构件拆分|同一地标跨景对位，门窗拆解和材质分区可交接，原作与原创分列
[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117) G0.03 制作可复现的 Blender 样件|G0|A1 A4|在隔离环境制作球核环段和研究中心入口，保留可编辑高模、构件原点、材质与运行导出|干净环境重导，正侧面检查地标 1 米、普通建筑 3～5 米，提供源与实时对照及授权清单
[A6 #118](https://github.com/Quellisya/Cognisphere/issues/118) G0.04 同场景验证 Web 渲染方案|G0|A5|同资产、天气、机位和航线比较 Three.js、WebGPU 路径与其他 Web 引擎，覆盖断网、中文交互、雨夜密集区，锁定与自动适配对照，记录降级顺序并确认结构、地貌与近景材质保留|记录实际后端、分辨率、帧时间、加载停顿、画质差距与选型理由，未测不得报通过，保留 30 FPS 目标差距
[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119) G0.05 组装高精度地标与通用建筑库|G0|A6|从可替换构件装配中央机械环与悬浮球核、研究中心及陌生领域通用变体|可绕背和拆解，核查材质厚度、近景距离、细节切换与重复生成位置，禁用换名预制城
[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120) G0.06 打通轨道、云层与滨海山谷|G0|A7|从轨道降入同一海湾，对照山脊、岸线、云层与巨环，跨生态调节并锁定环境|晨昼昏夜雨后同机位对照，地形无明显断层，重开保留锁定，环境时钟不改学习记录
[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121) G0.07 验证动态城市与离线施工|G0|A8|模拟 AI 按关联和目标推荐建筑等级，手动改级不得提前解锁，双样板对照五阶段成长，分层交通居民与机械，离线再开比较已解锁、待建和待抽查工程|仅已解锁工程可离线完成，回归可跳过可追溯，附属建筑不加分，模拟不写正式库
[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122) G0.08 自主飞行并进入知识空间|G0|A9|从宇宙自选航向连续穿云到街区，拾取建筑、高亮光路、展开侧栏、全息探索与专注阅读，再沿原路返回|多航向实录，保持投影和镜头，飞行中不跳图，禁用预录或固定轨迹替代
[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0.09 集成六景、向导与隔离验收工具|G0|A1 A10|走通个人空图、星系、轨道、聚落、建筑与独立对话提案，调节成长、规模、视角、天气、构件和画质，现场输入未知领域|V01–V12、四尺寸截图和连续录屏，原创深空与玻璃可读，管理折叠，验证数据隔离和复用，极端场景最低目标 30 FPS
[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85) G0.10 创造者亲验三维样板世界|G0|A2|创造者亲验首击、双样板和现场随机生成，连续飞行与近景，核对十二机位、环境及五阶段成长|记录版本、六景反馈、差距和明确通过原话，缺项不放行，保留 G1 真实个人宇宙复验
[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) 创建个人宇宙并进入自定义星系|G1|G0|离线创建命名宇宙，手动建立星系与星球，对照同数据演示并重开|J05–06 共用场景和稳定身份，首屏无预建学科，点星系推进，演示不污染个人
[B2 #87](https://github.com/Quellisya/Cognisphere/issues/87) 从轨道连续穿越大气自由飞行|G1|B1|旋转绕飞、改变航向与高度，从不同方向飞抵球面目标再升空|录像可辨地形视差和高度变化，贴图缩放、固定轨迹或直跳图谱失败
[B3 #88](https://github.com/Quellisya/Cognisphere/issues/88) 在自然扩张的聚落里定位知识建筑|G1|B2|从小星球到区域、城市、建筑，手调地标后新增邻居并重启，点击建筑|原位置稳定，相关建筑与光路高亮，侧栏可读笔记，进出专注空间恢复镜头，编辑外观仅次级入口
[B4 #89](https://github.com/Quellisya/Cognisphere/issues/89) 沿光路跨域并逐层返回|G1|B3|沿有向边飞到数学，切换结构树、网络和列表并逐层返回|J05–06 焦点、缩放、投影一致，同一知识证据唯一，降级仍能访问关系
[G1 #90](https://github.com/Quellisya/Cognisphere/issues/90) 创造者亲飞并验收返回路径|G1|B4|创造者在个人宇宙自由选目的地、飞行、点建筑、跨域返回|提交实操记录与明确确认，演示录像或二维降级不能替代
[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) 从独立向导配置模型与恢复草稿|G2|G1|切换三种模式，图形配置本地或在线接口，测试失败重试后返回，断网手动记录|J02 保留会话草稿，规则不可覆盖，测试不带笔记或泄露密钥
[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) 跨页查找原文并管控外发|G2|C1|对同名概念检索来源，切换端点、拒绝授权、耗尽预算再试|J12 精确定位，跨域读与外发分别取严，严格本地原文摘要零外发
[C3 #93](https://github.com/Quellisya/Cognisphere/issues/93) 分级批准、冲突恢复与安全撤销|G2|C2|组合全局、星系、临时授权，双击提交，再并发改图、断写、事后追加笔记并撤销|J10–11 严格侧生效，任务结束授权消失，原子幂等，无静默覆盖和串写
[C4 #94](https://github.com/Quellisya/Cognisphere/issues/94) 对话共建并选择性导入星系|G2|C3|普通发送注意力机制，澄清定义、范围与路线，改第二项，取消再恢复，分别全选与部分导入|J03–04 确认前零写入，只生成所选依赖闭包且仅一次，缺依赖先提示
[C5 #95](https://github.com/Quellisya/Cognisphere/issues/95) 从碎片补齐多层与类比候选|G2|C4|从注意力机制讨论到人工智能星系，处理同名注意，选矩阵乘法、忽略位置编码并切换图层|J07 跨层而非只补父级，保留原文，候选不计分，忽略不反复提示
[C6 #96](https://github.com/Quellisya/Cognisphere/issues/96) 跨会话回忆和分层清理|G2|C2|重启询问目标与未批准建议，排除会话，分别手动勾选记忆和定期清理|原文摘要索引不可检索，手动删除勾选记忆且保留未选项，定期清理保留长期记忆并标来源已清理，重启复查，工作区隔离，知识成果不丢
[G2 #97](https://github.com/Quellisya/Cognisphere/issues/97) 独立核验多轮协作与权限|G2|C5 C6|固定响应回放并用授权真实模型复测歧义、类比、修改及取消|J02–04、07、10–12、16 有浏览器录像、错例费用与独立审查，缺任一阻塞
[D1 #98](https://github.com/Quellisya/Cognisphere/issues/98) 在地表找到刚刚对话创建的知识|G3|G2|从空白个人宇宙选择性建图，跟随镜头飞到建筑，重开后查原文和关联|提案 ID 与持久实体、可拾取建筑一一可追，未选项无正式建筑
[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) 让向导巡检整张星图并持续维护|G3|D1|万节点巡检暂停续跑，编辑一项触发即时检查和空闲增量，调预算与周期|J08–09 报总量与失败，命中 201 与 9999，增量范围可查，默认无后台付费，取消停止
[D3 #100](https://github.com/Quellisya/Cognisphere/issues/100) 审查跨域类比并撤回自动关联|G3|D2|讨论类比依据和失效边界，切换数学侧权限，拒绝、采纳、撤销再重开|未授权无正式边，两端取严，自动操作可定位撤销，拒绝项不重现
[D4 #101](https://github.com/Quellisya/Cognisphere/issues/101) 升格聚落并从原址港口往返|G3|D1|对照独立 Transformer 模块和大量碎片，预览升格、拆分、合并和 AI 重排，确认后从港口往返|多维解释，未确认不变，证据、航线、原址与手调位置保留，贡献唯一
[G3 #102](https://github.com/Quellisya/Cognisphere/issues/102) 创造者验收个人建图与主动维护|G3|D3 D4|创造者从空白对话建图、飞抵建筑、查阅巡检建议、撤销再重开|个人实操确认且 J08–12 记录齐全，三人试用移至 G5
[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) 从目标访谈排出可调整的学习航线|G4|G3|多目标摸底，日历改期，从看板、对话和航线定位建筑，模拟超预算|四端重启一致，授权内自动调整并报告，锁定项不动，冲突给选项
[E2 #104](https://github.com/Quellisya/Cognisphere/issues/104) 按学习目的推荐外部资源|G4|E1|对照期末和 TensorFlow 实践，遇缺前置时选择继续或找资源|J13 按语言费用难度筛选，注明核验时间与来源，失效链接不冒充有效，不代授整课
[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) 完成可恢复考试与诊断复评|G4|E2|配置试卷，在线、代码与 PDF 作答，中断恢复，修正错因并申诉|保留通过项和历次评分版本，诊断联动图谱与复习，重复提交不重复结算
[E4 #106](https://github.com/Quellisya/Cognisphere/issues/106) 多模态项目逐项自适应核验|G4|E2|提交文字、代码、图片、文档、仓库、试卷和链接，对照新旧学习记录追问|一成果多项独立依据，未知内容与证书不独立计分，跨域关系另验
[E5 #107](https://github.com/Quellisya/Cognisphere/issues/107) 查看单项掌握与阶段探索|G4|E3 E4|公布并验证权重规则，以固定证据复算，新增未核验知识和候选，再扩展阶段|10/100 核验仍为 90%，60/100 确认扩至 60/150 才降到 40%，空集待核验
[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) 在时间预算内抽查建设中的成果|G4|E5|首次自评、后续分域抽查、考前复习、积压恢复，推进时钟并提交合格成果|风险和实测分离，未核验不完工，等价变题和关系复习独立，抵扣一次
[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) 观察文明、认知核心与成长报告|G4|E6|批量收录、核验、建联系再逾期，查看周月年报告与事件回放|范围、发展、交通分别响应；薄雾不抹成长，DP/LDP 与当前值分列，无重复奖励
[G4 #110](https://github.com/Quellisya/Cognisphere/issues/110) 独立复算学习证据和地表变化|G4|E7|固定时间与模型复跑 J13，独立审查评分规则并对照录像和数据库|每个百分比、建设状态与贡献可复算，模拟时间不能代替真实交互
[F1 #111](https://github.com/Quellisya/Cognisphere/issues/111) 安全迁移、浏览导入与实机回退|G5|G4|隔离恢复 V1 包，重复导入、损坏包、磁盘满、Windows IDM 导出、浏览选择与模板脱敏复导|J14–15 实机哈希一致，可回退，旧库无损，无容器路径要求
[F2 #112](https://github.com/Quellisya/Cognisphere/issues/112) 大图性能、无障碍与双语回归|G5|G4|四尺寸中英文切换、键盘及降级，百千万三级测搜索、首屏、连线和重载|J06、17 逐档列设备、样本、P50/P95，分开报告可见、检索与扫描量
[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) 从开源候选包复现完整旅程|G5|F1 F2|全新 Docker、源码和启动器安装，离线、在线与本地模型回归，检查扩展边界|Apache-2.0 与原创素材授权清单齐全，同候选 J01–17 技术证据、镜像和回退清单可复现
[G5 #114](https://github.com/Quellisya/Cognisphere/issues/114) 创造者与三名独立试用者放行|G5|F3|创造者亲验，另至少三位未参与开发者各自从空白无提示完成创建、飞行、关联、学习、核验、复习|逐人首击、卡点、版本、结果和脱敏证据齐备，失败修复复测，缺人或代测禁止发布

## 原始决策

来源|执行工单与阶段|口径
---|---|---
Q1 全屏星图首页|[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0|继承
Q2 基础宇宙改为用户创建，见 Q19|[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1|Q19 用户创建
Q3 宇宙、星系、恒星系、行星、卫星、节点，可跳层|[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1、[B3 #88](https://github.com/Quellisya/Cognisphere/issues/88) G1、[D4 #101](https://github.com/Quellisya/Cognisphere/issues/101) G3|继承
Q4 2.5D 连续导航|[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122) G0、[B2 #87](https://github.com/Quellisya/Cognisphere/issues/87) G1、[G1 #90](https://github.com/Quellisya/Cognisphere/issues/90) G1|R4–6 完整 3D
Q5 位置稳定，可手调|[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119) G0、[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1、[B3 #88](https://github.com/Quellisya/Cognisphere/issues/88) G1、[D4 #101](https://github.com/Quellisya/Cognisphere/issues/101) G3|继承
Q6 掌握改变天体外观|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121) G0、[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q7 探索与真实成长驱动|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121) G0、[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q8 深空美术与中性玻璃 UI|[A3 #115](https://github.com/Quellisya/Cognisphere/issues/115) G0、[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0|继承
Q9 点击推进与滚轮缩放|[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120) G0、[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122) G0、[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1、[B2 #87](https://github.com/Quellisya/Cognisphere/issues/87) G1|继承
Q10 知识树和关系网络切换|[B4 #89](https://github.com/Quellisya/Cognisphere/issues/89) G1|继承
Q11 重要线常显，聚焦一阶|[B4 #89](https://github.com/Quellisya/Cognisphere/issues/89) G1|继承
Q12 唯一实体多处投影|[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1、[B4 #89](https://github.com/Quellisya/Cognisphere/issues/89) G1、[D1 #98](https://github.com/Quellisya/Cognisphere/issues/98) G3、[D4 #101](https://github.com/Quellisya/Cognisphere/issues/101) G3|继承
Q13 首次自然语言入口，空图见 Q19|[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1|继承
Q14 取消预设学科，用户维护星系|[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1|继承
Q15 邻近候选逐渐显现|[C5 #95](https://github.com/Quellisya/Cognisphere/issues/95) G2|继承
Q16 详情侧栏与专注空间|[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122) G0、[B3 #88](https://github.com/Quellisya/Cognisphere/issues/88) G1|继承
Q17 悬浮系统助手融入操作，叙事见 Q29|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2|继承
Q18 认知核心汇总成长|[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q19 虚空、核心、助手，可跳过引导|[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1|继承
Q20 一个主宇宙，预留多个|[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1|继承
Q21 自由定义星系|[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1、[C4 #94](https://github.com/Quellisya/Cognisphere/issues/94) G2|继承
Q22 基础外观可调，状态由证据控制|[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119) G0、[B3 #88](https://github.com/Quellisya/Cognisphere/issues/88) G1|继承
Q23 先对话再完整或选择修改导入|[C4 #94](https://github.com/Quellisya/Cognisphere/issues/94) G2、[G2 #97](https://github.com/Quellisya/Cognisphere/issues/97) G2、[D1 #98](https://github.com/Quellisya/Cognisphere/issues/98) G3、[G3 #102](https://github.com/Quellisya/Cognisphere/issues/102) G3|继承
Q24 零散输入跨层补齐并讨论联系|[C5 #95](https://github.com/Quellisya/Cognisphere/issues/95) G2、[G2 #97](https://github.com/Quellisya/Cognisphere/issues/97) G2|继承
Q25 主动创建、邻近推荐、缺口、跨域信号|[C5 #95](https://github.com/Quellisya/Cognisphere/issues/95) G2、[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) G3|继承
Q26 授权内自动维护|[C3 #93](https://github.com/Quellisya/Cognisphere/issues/93) G2、[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) G3、[G3 #102](https://github.com/Quellisya/Cognisphere/issues/102) G3|R18–23 分级授权
Q27 宇宙管理系统|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2|继承
Q28 系统级智能助手|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2|继承
Q29 无主线，演化与对话反馈|[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q30 可命名宇宙和助手|[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1|继承
Q31 真实事件编年史|[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q32 注意力机制为首个协作案例|[C4 #94](https://github.com/Quellisya/Cognisphere/issues/94) G2|继承
Q33 分级权限|[C3 #93](https://github.com/Quellisya/Cognisphere/issues/93) G2、[G2 #97](https://github.com/Quellisya/Cognisphere/issues/97) G2|继承
Q34 协作、快速记录、自动维护|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2、[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) G3|继承
Q35 定义、相关性、范围、发展、连接|[C4 #94](https://github.com/Quellisya/Cognisphere/issues/94) G2|继承
Q36 上下游多层、横向和类比补齐|[C5 #95](https://github.com/Quellisya/Cognisphere/issues/95) G2、[D3 #100](https://github.com/Quellisya/Cognisphere/issues/100) G3|继承
Q37 按意图确定归属，支持升拆合|[C5 #95](https://github.com/Quellisya/Cognisphere/issues/95) G2、[D4 #101](https://github.com/Quellisya/Cognisphere/issues/101) G3|继承
Q38 候选、收录、掌握分离|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121) G0、[C5 #95](https://github.com/Quellisya/Cognisphere/issues/95) G2、[D1 #98](https://github.com/Quellisya/Cognisphere/issues/98) G3、[E5 #107](https://github.com/Quellisya/Cognisphere/issues/107) G4|继承
Q39 按时效与风险检索|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2|继承
Q40 保留原文并建议纠错|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2|继承
Q41 记忆可查改删，可排除会话|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2、[C6 #96](https://github.com/Quellisya/Cognisphere/issues/96) G2|继承
Q42 语言操控与预览|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2、[C3 #93](https://github.com/Quellisya/Cognisphere/issues/93) G2|继承
Q43 外部学习为主|[E2 #104](https://github.com/Quellisya/Cognisphere/issues/104) G4|继承
Q44 综合检测和学习方式推荐|[E2 #104](https://github.com/Quellisya/Cognisphere/issues/104) G4、[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) G4|继承
Q45 结合个人图谱解释定义与联系|[E2 #104](https://github.com/Quellisya/Cognisphere/issues/104) G4|继承
Q46 缺前置可继续、查定义、找资源或核验|[E2 #104](https://github.com/Quellisya/Cognisphere/issues/104) G4|继承
Q47 长期目标分阶段|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4|继承
Q48 一个成果分别验证多项|[E4 #106](https://github.com/Quellisya/Cognisphere/issues/106) G4|继承
Q49 按目的组合考试与实践|[E2 #104](https://github.com/Quellisya/Cognisphere/issues/104) G4、[E4 #106](https://github.com/Quellisya/Cognisphere/issues/106) G4|继承
Q50 展示认知维度|[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) G4、[E5 #107](https://github.com/Quellisya/Cognisphere/issues/107) G4|继承
Q51 保留通过项并定位缺口|[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) G4、[E4 #106](https://github.com/Quellisya/Cognisphere/issues/106) G4|继承
Q52 可申诉与版本化复评|[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) G4|继承
Q53 结束时统一整理候选|[C5 #95](https://github.com/Quellisya/Cognisphere/issues/95) G2|继承
Q54 独立核验跨域联系及边界|[D3 #100](https://github.com/Quellisya/Cognisphere/issues/100) G3、[E4 #106](https://github.com/Quellisya/Cognisphere/issues/106) G4|继承
Q55 报告与星图联动|[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) G4|继承
Q56 目标与节点多对多|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4|继承
Q57 考试、实践、知识、能力、探索可组合|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4|继承
Q58 渐进式需求访谈|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4|继承
Q59 可选摸底，复用证据|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4|继承
Q60 航线、日历、看板同步|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4|继承
Q61 可编辑每日任务|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4|继承
Q62 落后时提供调整方案|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4|R38 范围内自动调整
Q63 按语言、费用、难度筛选外部或私人资源|[E2 #104](https://github.com/Quellisya/Cognisphere/issues/104) G4|继承
Q64 验证链接并注明时间|[E2 #104](https://github.com/Quellisya/Cognisphere/issues/104) G4|继承
Q65 资源附于节点|[E2 #104](https://github.com/Quellisya/Cognisphere/issues/104) G4|继承
Q66 范围、题型、难度、时间、分值可配|[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) G4|继承
Q67 先在线、代码和 PDF，后手写扫描|[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) G4|继承
Q68 诊断报告同步图谱和复习|[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) G4|继承
Q69 错因分类可修正|[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) G4|继承
Q70 实践按成果和追问验收|[E4 #106](https://github.com/Quellisya/Cognisphere/issues/106) G4|继承
Q71 多目标统一预算|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4|继承
Q72 风险薄雾，失败才衰退|[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|继承
Q73 星系按成员状态汇总|[E5 #107](https://github.com/Quellisya/Cognisphere/issues/107) G4、[G4 #110](https://github.com/Quellisya/Cognisphere/issues/110) G4|继承
Q74 关联单独复习|[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|继承
Q75 独立入口、天体和助手|[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|继承
Q76 对话内动态组合题型|[E4 #106](https://github.com/Quellisya/Cognisphere/issues/106) G4、[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|继承
Q77 自评受后续抽查约束|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121) G0、[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|R12 核验后结算
Q78 等价变题|[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|继承
Q79 考前模式保留长期周期|[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|继承
Q80 合格成果抵扣到期单元|[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|继承
Q81 星系抽测标注未覆盖|[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|继承
Q82 积压分批恢复|[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|继承
Q83 活跃、低频、暂停|[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|继承
Q84 仅收录、了解、短期、长期、核心|[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|继承
Q85 区分风险与实测|[E5 #107](https://github.com/Quellisya/Cognisphere/issues/107) G4、[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4、[G4 #110](https://github.com/Quellisya/Cognisphere/issues/110) G4|继承
Q86 先固定间隔，后评估自适应|[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|继承
Q87 分领域分维度信任等级|[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|继承
Q88 部分待结算，抽查后补齐|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121) G0、[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4|R12 建设中
Q89 周 DP、累计 LDP、当前状态分列|[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4、[G4 #110](https://github.com/Quellisya/Cognisphere/issues/110) G4|继承
Q90 可隐藏称号，无功能限制|[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q91 积分不可消费|[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q92 结构决定默认大小，有限调整|[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119) G0、[B3 #88](https://github.com/Quellisya/Cognisphere/issues/88) G1、[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q93 成熟特征保留|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121) G0、[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q94 主题推荐可改|[B3 #88](https://github.com/Quellisya/Cognisphere/issues/88) G1、[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q95 先星云、星团、双星、航线|[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q96 认知核心随长期和近期表现演化|[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q97 六维画像|[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q98 轻量成就，无排名|[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q99 连续活跃与周期频率，无断签惩罚|[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q100 先记录事件再做回放|[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q101 周月年报告|[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|继承
Q102 全屏悬浮布局|[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0|继承
Q103 顶部导航与底部快捷操作|[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0|继承
Q104 星图、结构、列表及 AI 查找|[B4 #89](https://github.com/Quellisya/Cognisphere/issues/89) G1、[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2|继承
Q105 地图式操作|[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120) G0、[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1|继承
Q106 按尺度渐进显示|[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[B4 #89](https://github.com/Quellisya/Cognisphere/issues/89) G1|继承
Q107 缓慢自转与视差|[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[B2 #87](https://github.com/Quellisya/Cognisphere/issues/87) G1|继承
Q108 纯净模式|[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0|继承
Q109 统一输入和手动纠正意图|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2、[C4 #94](https://github.com/Quellisya/Cognisphere/issues/94) G2|继承
Q110 几何核心与终端|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2|继承
Q111 按任务调整对话空间|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2|继承
Q112 右侧详情可展开|[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122) G0、[B3 #88](https://github.com/Quellisya/Cognisphere/issues/88) G1|继承
Q113 双侧面板，小屏标签|[B4 #89](https://github.com/Quellisya/Cognisphere/issues/89) G1|继承
Q114 计划弱化星空|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4|继承
Q115 今日工作台可设启动页|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4|继承
Q116 考试专注与恢复|[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) G4|继承
Q117 阅读和试卷局部浅色|[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) G4|继承
Q118 中英文字体回退|[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[F2 #112](https://github.com/Quellisya/Cognisphere/issues/112) G5|继承
Q119 克制玻璃材质|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0|继承
Q120 分级可跳过动效|[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[B2 #87](https://github.com/Quellisya/Cognisphere/issues/87) G1|继承
Q121 环境音默认关闭|[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0|继承
Q122 桌面优先，兼顾平板与移动基础操作|[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[F2 #112](https://github.com/Quellisya/Cognisphere/issues/112) G5|继承
Q123 本地 Web|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0、[A6 #118](https://github.com/Quellisya/Cognisphere/issues/118) G0、[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5|继承
Q124 单用户免登录|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0、[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5|继承
Q125 混合渲染|[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117) G0、[A6 #118](https://github.com/Quellisya/Cognisphere/issues/118) G0、[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120) G0、[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1、[B2 #87](https://github.com/Quellisya/Cognisphere/issues/87) G1|继承
Q126 原创纹理与程序化材质|[A3 #115](https://github.com/Quellisya/Cognisphere/issues/115) G0、[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116) G0、[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117) G0、[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0|继承
Q127 独立视觉验收|[A3 #115](https://github.com/Quellisya/Cognisphere/issues/115) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85) G0、[G1 #90](https://github.com/Quellisya/Cognisphere/issues/90) G1、[G5 #114](https://github.com/Quellisya/Cognisphere/issues/114) G5|继承
Q128 百至万节点分级测试|[A6 #118](https://github.com/Quellisya/Cognisphere/issues/118) G0、[F2 #112](https://github.com/Quellisya/Cognisphere/issues/112) G5|继承
Q129 自选模型接口|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2|继承
Q130 按任务路由|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2|继承
Q131 统一助手与专业模块|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2|继承
Q132 受控工具调用|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2|继承
Q133 可取消后台任务|[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) G3|继承
Q134 无 AI 可用|[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1|继承
Q135 存储由 Q147 更新|[F1 #111](https://github.com/Quellisya/Cognisphere/issues/111) G5|Q147
Q136 混合检索与引用定位|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2|继承
Q137 分期导入|[F1 #111](https://github.com/Quellisya/Cognisphere/issues/111) G5|继承
Q138 历史、快照与撤销|[C3 #93](https://github.com/Quellisya/Cognisphere/issues/93) G2、[F1 #111](https://github.com/Quellisya/Cognisphere/issues/111) G5|继承
Q139 分级隐私|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2、[C6 #96](https://github.com/Quellisya/Cognisphere/issues/96) G2|继承
Q140 成本预算|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2、[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) G3|继承
Q141 分阶段交付|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0、[G5 #114](https://github.com/Quellisya/Cognisphere/issues/114) G5|继承
Q142 视觉原型优先|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85) G0|继承
Q143 分职责文档|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0|继承
Q144 Apache-2.0|[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5|继承
Q145 开放原创素材并分列授权|[A3 #115](https://github.com/Quellisya/Cognisphere/issues/115) G0、[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117) G0、[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5|继承
Q146 Docker 优先，兼顾源码与启动器|[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5|继承
Q147 SQLite 与独立索引|[F1 #111](https://github.com/Quellisya/Cognisphere/issues/111) G5|继承
Q148 本地工作区|[F1 #111](https://github.com/Quellisya/Cognisphere/issues/111) G5|继承
Q149 支持完全离线|[A6 #118](https://github.com/Quellisya/Cognisphere/issues/118) G0、[F1 #111](https://github.com/Quellisya/Cognisphere/issues/111) G5、[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5|继承
Q150 在线、本地、无 AI|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2、[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5|继承
Q151 可调助手，规则不可覆盖|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2|继承
Q152 预留插件接口|[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5|继承
Q153 可分享脱敏模板|[F1 #111](https://github.com/Quellisya/Cognisphere/issues/111) G5|继承
Q154 中英双语|[F2 #112](https://github.com/Quellisya/Cognisphere/issues/112) G5|继承
Q155 开源工程与自动化|[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5、[G5 #114](https://github.com/Quellisya/Cognisphere/issues/114) G5|继承

## 批准修订

来源|执行工单与阶段|口径
---|---|---
R0 让创造者通过对话构建个人宇宙，进入星球景观探索知识。重整现有工单，让开发者和评审者能从同一段实际操作判断产品是否偏离初衷。|[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0|按修订执行
R2 对照 155 项访谈决策、后续明确修改和现有 24 张工单，区分已实现、待验证和遗漏。|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0|按修订执行
R3 保留独立向导、协作创建、个人星图探索及无提示真人评审。|[A3 #115](https://github.com/Quellisya/Cognisphere/issues/115) G0、[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1、[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2|按修订执行
R4 **V2 完整 3D 星球探索。** 在个人宇宙中点击星球后，可以自由旋转、环绕观察，连续穿过大气层，探索球面地形并看到对应知识点。只显示一个可旋转球体或直接跳转到关系图均不达标。|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116) G0、[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117) G0、[A6 #118](https://github.com/Quellisya/Cognisphere/issues/118) G0、[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120) G0、[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[B2 #87](https://github.com/Quellisya/Cognisphere/issues/87) G1、[G1 #90](https://github.com/Quellisya/Cognisphere/issues/90) G1|按修订执行
R5 **探索深度。** 用户可从轨道观察星球，自主控制飞行路线和高度，进入聚落，靠近并点击代表知识点的建筑。无需人物角色或地面步行系统。|[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120) G0、[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[B2 #87](https://github.com/Quellisya/Cognisphere/issues/87) G1、[G1 #90](https://github.com/Quellisya/Cognisphere/issues/90) G1|按修订执行
R6 **点击知识建筑。** 镜头聚焦建筑，保留地表景观，高亮相关建筑与知识光路。详情侧栏显示该知识点的定义、笔记和关联，用户可以展开关系网络或进入专注空间。退出后恢复原建筑和镜头位置。|[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117) G0、[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119) G0、[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[B3 #88](https://github.com/Quellisya/Cognisphere/issues/88) G1、[B4 #89](https://github.com/Quellisya/Cognisphere/issues/89) G1、[G1 #90](https://github.com/Quellisya/Cognisphere/issues/90) G1、[D1 #98](https://github.com/Quellisya/Cognisphere/issues/98) G3|按修订执行
R7 **动态混合型地表。** 自然地貌是星球的基础，随着知识积累，地标、建筑和文明逐步发展。收录与掌握分开记录。|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116) G0、[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120) G0、[B2 #87](https://github.com/Quellisya/Cognisphere/issues/87) G1、[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|按修订执行
R8 **文明双重驱动。** 已收录知识的规模决定文明覆盖范围，掌握程度决定发展水平，知识联系决定交通网络。批量收录不能直接提升掌握水平。|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121) G0、[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4|按修订执行
R9 **单一掌握度百分比。** 每个知识点将已核验的学习成果汇总为一个 0～100% 的掌握度，直接驱动建筑和星球变化。尚无核验证据时显示“待核验”。G4 检查批量收录不涨分、同一证据重复导入不重复计分，核验后显示的数字与地表表现一致。AI 按知识特点和学习目标动态组合对话、考试、实践、成果和复习等核验方式。系统依据明确的评分规则计算百分比，用户可查看证据及得分依据。单个知识点内各核验项目的具体权重待定。|[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) G4、[E5 #107](https://github.com/Quellisya/Cognisphere/issues/107) G4、[G4 #110](https://github.com/Quellisya/Cognisphere/issues/110) G4|按修订执行
R10 **星球与星系采用加权掌握度和独立探索度。** 掌握度按核心程度、知识重要性与学习目标加权，探索度表示已规划范围内收录的知识占比。AI 新增候选不直接降低掌握度。只对已核验知识加权平均，分母为这些知识的权重之和。并列显示已核验数、待核验数与收录总数。没有已核验知识时显示“待核验”。G4 固定权重和证据，10 项已核验知识的加权掌握度为 90%，新增 90 项未核验知识后仍为 90%，核验覆盖显示 10/100。|[E5 #107](https://github.com/Quellisya/Cognisphere/issues/107) G4、[G4 #110](https://github.com/Quellisya/Cognisphere/issues/110) G4|按修订执行
R11 **探索度按阶段规划，支持动态扩展。** 每阶段按已收录的范围内知识点数除以该阶段已确认的规划总数计算。新发现需创造者确认后才能纳入现有或新增阶段，保留已完成阶段的历史成果。G4 验收时，当前阶段已收录 60/100，新增 50 个候选后仍为 60%。将它们另立新阶段时原阶段不变；若确认全部追加到当前阶段且尚未收录，当前阶段为 60/150，即 40%。|[E5 #107](https://github.com/Quellisya/Cognisphere/issues/107) G4、[G4 #110](https://github.com/Quellisya/Cognisphere/issues/110) G4|按修订执行
R12 **掌握度与遗忘风险分离。** 时间经过只影响遗忘风险、复习提示和地表薄雾，保留历史成长成果。首次掌握必须有独立核验证据。此后的自评按领域和历史准确性动态确定可提前采纳的部分，提前采纳的部分让建筑进入“建设中”状态，正式掌握度仍显示已核验的单一百分比。抽查通过后完成建设，按实际结果更新掌握度与建筑。抽查发现偏差时修正结果和信任水平，同一成果只结算一次。优先利用日常对话、实践、考试与复习动态抽查。到期后在每日时间预算内提高核验优先级，未取得证据的建筑保持建设中，不因等待或其他知识点通过抽查而自动完工。G4 固定学习记录并将时钟推进至复习逾期，核对风险提示变化、分数和已有建筑保持不变。再提交独立作答，按公开规则核对分数、风险和地表反馈。|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121) G0、[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4、[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4、[G4 #110](https://github.com/Quellisya/Cognisphere/issues/110) G4|按修订执行
R13 **多级知识聚落。** 区域代表知识分支，城市代表知识模块，建筑代表具体知识点。按知识规模调整层级，小型星球可以跳层。|[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119) G0、[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122) G0、[B3 #88](https://github.com/Quellisya/Cognisphere/issues/88) G1、[D1 #98](https://github.com/Quellisya/Cognisphere/issues/98) G3|按修订执行
R14 **弹性层级。** 知识规模较小时可跳过不必要的层级。AI 自动识别升格与拆分机会，说明原因、涉及的知识和调整后的归属。创造者确认后才执行。例如城市可升格为行星，行星可发展为恒星系。验收时核对原有知识、关系和学习证据完整保留，未确认时布局和数据不变。 升格后原址保留为星际港口，自动建立通往新天体的航线。从港口和太空分别进入，核对笔记、关系及学习证据一致，贡献不重复计算。从港口进入后返回，应恢复原址视角。|[D4 #101](https://github.com/Quellisya/Cognisphere/issues/101) G3|按修订执行
R15 **升格判断。** 综合有效知识规模、结构复杂度、体系独立性、内部与跨域联系、学习深度和发展需求。AI 解释依据、影响范围及后续发展建议，由创造者确认后执行。验收时对照少量但已形成独立体系的 Transformer 知识与大量零散笔记，前者可建议升格，后者不能仅凭数量触发升格。|[D4 #101](https://github.com/Quellisya/Cognisphere/issues/101) G3|按修订执行
R16 **自然扩张。** 新建筑向聚落周围扩展，已有建筑的位置保持稳定。用户可手动调整，AI 可提出规划建议，大规模重排需经用户确认。验收时记录手调后的建筑位置，新增知识并重开工作区，验证原位置不变。|[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119) G0、[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121) G0、[B3 #88](https://github.com/Quellisya/Cognisphere/issues/88) G1、[D4 #101](https://github.com/Quellisya/Cognisphere/issues/101) G3|按修订执行
R18 **授权范围。** 宇宙设置全局默认权限，星系可以独立设置。未单独设置的区域继承上级权限。临时授权只对指定任务生效，任务结束后失效，不改变长期设置。|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2、[C3 #93](https://github.com/Quellisya/Cognisphere/issues/93) G2|按修订执行
R19 **默认自动执行。** 本地检索、整理标签与索引、调整格式、识别重复项、保存用户要求记录的原文。识别重复不等于合并。|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2、[C3 #93](https://github.com/Quellisya/Cognisphere/issues/93) G2、[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) G3|按修订执行
R20 **预先授权后执行。** 用户可分别授权在已有星球收录归属明确的知识点、建立高置信度联系。未获授权时只展示建议。|[C3 #93](https://github.com/Quellisya/Cognisphere/issues/93) G2、[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) G3、[D3 #100](https://github.com/Quellisya/Cognisphere/issues/100) G3|按修订执行
R21 **逐次确认。** 多层补齐先预览，新建星系先对话。大规模重排、合并、拆分、删除均需说明影响并获得确认。|[C3 #93](https://github.com/Quellisya/Cognisphere/issues/93) G2、[C4 #94](https://github.com/Quellisya/Cognisphere/issues/94) G2|按修订执行
R22 **证据与隐私。** 掌握状态和贡献由核验证据决定。向外部模型发送私人资料须另行满足隐私授权。所有自动变更可查原因、定位、撤销。|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2、[C3 #93](https://github.com/Quellisya/Cognisphere/issues/93) G2、[D3 #100](https://github.com/Quellisya/Cognisphere/issues/100) G3|按修订执行
R23 **跨星系权限。** 读取、建立关系和外发资料分别按双方更严格的权限执行。验收时让人工智能星系允许自动关联，数学星系要求确认。若双方都允许读取，巡检只能提出「注意力机制与矩阵乘法」候选，确认前两端均无正式关系。严格本地资料及摘要始终禁止外发。|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2、[C3 #93](https://github.com/Quellisya/Cognisphere/issues/93) G2、[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) G3、[D3 #100](https://github.com/Quellisya/Cognisphere/issues/100) G3|按修订执行
R25 **事件驱动。** 新增或修改知识时即时检查归属、重复和已有联系。|[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) G3|按修订执行
R26 **后台增量维护。** 空闲时只整理受影响的知识和关联。|[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) G3|按修订执行
R27 **定期巡检。** 按设置的频率检查整个宇宙的知识缺口、孤立节点及跨领域联系。用户可调整预算、频率或暂停维护。所有触发方式都遵守分级授权。|[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) G3|按修订执行
R28 **待探索星图。** AI 发现的多层缺口以半透明候选呈现，区分前置知识、上下级、横向关联与跨域类比。创造者可查看、讨论、修改、选择性收录、忽略或隐藏全部候选。未确认的候选不计入正式知识规模、掌握度或贡献。|[C5 #95](https://github.com/Quellisya/Cognisphere/issues/95) G2、[D3 #100](https://github.com/Quellisya/Cognisphere/issues/100) G3|按修订执行
R29 **选择性收录验收。** 从注意力机制出发，只收录矩阵乘法、忽略位置编码，再隐藏和恢复候选图层。确认只有矩阵乘法转为正式知识，掌握状态仍待核验。隐藏不删除建议，已忽略项在依据未变时不重复推荐。|[C5 #95](https://github.com/Quellisya/Cognisphere/issues/95) G2、[D3 #100](https://github.com/Quellisya/Cognisphere/issues/100) G3|按修订执行
R31 **结构化记忆、对话摘要与按需检索。** 分工作区保存已确认事实、目标与学习证据。摘要区分已确认决定和待审建议，需要时检索允许保留的历史原文。记忆可查看、修改、删除，用户可排除会话。检索和外发分别服从隐私权限。|[C6 #96](https://github.com/Quellisya/Cognisphere/issues/96) G2|按修订执行
R32 **原文默认永久保存在本机。** 对允许记录的会话自动生成摘要和检索索引。用户可按时间、会话或主题手动清理，也可自行设置自动清理周期。本地保存不授予外发权限。|[C6 #96](https://github.com/Quellisya/Cognisphere/issues/96) G2|按修订执行
R33 **手动分层删除。** 删除前列出相关长期记忆，让用户逐项选择是否清除。默认删除对话原文、摘要和对应索引，保留已确认的知识成果。验收时删除一段对话并勾选一条记忆，重启后检索不到已删记录，未勾选的记忆仍在，星系、知识点、关联和学习计划仍可打开。|[C6 #96](https://github.com/Quellisya/Cognisphere/issues/96) G2|按修订执行
R34 **定期自动清理。** 用户启用清理周期后，到期删除原文、对应摘要与检索索引。长期记忆独立保留，标明原始对话已清理，允许查看和删除。验收时重启后确认旧原文无法检索、记忆来源状态正确、知识成果不变。|[C6 #96](https://github.com/Quellisya/Cognisphere/issues/96) G2|按修订执行
R35 **跨会话验收示例。** 确认 Transformer 实践目标，保留一条未批准的关联建议。重启后问“上次定了什么，还有什么没做？”向导应区分目标、已有证据和候选，不得把未采纳建议说成已完成。切换工作区后不引用这段历史。|[C6 #96](https://github.com/Quellisya/Cognisphere/issues/96) G2|按修订执行
R37 **跨星系学习航线、日历、看板与 AI 对话。** 四个入口共享同一份任务数据。学习航线连接真实知识点，深入地表可查看建筑间的学习顺序，视觉上与知识关系区分。多个目标共享时间预算，AI 根据实际进度与可用时间动态调整安排。|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4、[E2 #104](https://github.com/Quellisya/Cognisphere/issues/104) G4|按修订执行
R38 **授权范围内全自动排程。** 创造者预设目标、时间预算和不可调整的约束。AI 自主调整其余任务并定期汇报变更与原因，无需逐次确认。若现有条件无法兼顾所有目标，明确列出冲突和可选方案，未经新增授权不得突破预算或更改锁定项。排程权限不扩大星图写入或资料外发权限。|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4|按修订执行
R39 **同步验收。** 在日历改期后，从看板和向导查询同一任务，再从航线定位对应知识建筑。重启后日期与任务状态一致，改期不改变知识关系或掌握度。|[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4|按修订执行
R41 **输入范围。** 支持文字、代码、图片、文档、项目仓库、试卷和外部资源链接。AI 根据知识特点、用户授权和模型能力组合核验方式，同一成果可分别为多个知识点提供证据。|[E4 #106](https://github.com/Quellisya/Cognisphere/issues/106) G4|按修订执行
R42 **证据边界。** 课程进度、证书等只能辅助判断。无法读取的内容明确标为未核验，不推断掌握。G4 用包含多个知识点的项目核对逐项依据，并检查无权限的仓库和不可读图片不会导致错误加分。|[E4 #106](https://github.com/Quellisya/Cognisphere/issues/106) G4|按修订执行
R43 **自适应核验。** AI 根据成果复杂度、已有证据、知识重要性和分领域信任度调整追问数量与实践难度。保留已通过部分，针对证据不足之处追问。首次掌握仍需独立证据。G4 用同一项目对照两份学习记录，验证已有充分证据时减少重复检测，新知识仍需核验，并能追溯各项判断依据。|[E4 #106](https://github.com/Quellisya/Cognisphere/issues/106) G4|按修订执行
R45 **由创造者亲自确认**　G0 六个关键场景的视觉设计，G1 从轨道自由飞到地表、点击建筑并返回，G3 对话创建的知识在个人星球上可见且可探索，G5 从空白宇宙完成完整学习旅程。未确认时不放行依赖该阶段的工作。|[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85) G0、[G1 #90](https://github.com/Quellisya/Cognisphere/issues/90) G1、[D1 #98](https://github.com/Quellisya/Cognisphere/issues/98) G3、[G3 #102](https://github.com/Quellisya/Cognisphere/issues/102) G3、[G5 #114](https://github.com/Quellisya/Cognisphere/issues/114) G5|按修订执行
R46 **自动验收**　G2 对话协作、修改与多层补齐，G4 学习证据驱动地表成长。通过独立代码审查、浏览器测试和录像核验，缺少证据或测试失败时不得放行。|[G2 #97](https://github.com/Quellisya/Cognisphere/issues/97) G2、[G4 #110](https://github.com/Quellisya/Cognisphere/issues/110) G4|按修订执行
R47 **各阶段交付**　提供可运行版本、截图或录像、实际验收结果及未解决问题。|[A3 #115](https://github.com/Quellisya/Cognisphere/issues/115) G0、[A6 #118](https://github.com/Quellisya/Cognisphere/issues/118) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85) G0、[G1 #90](https://github.com/Quellisya/Cognisphere/issues/90) G1、[G2 #97](https://github.com/Quellisya/Cognisphere/issues/97) G2、[G3 #102](https://github.com/Quellisya/Cognisphere/issues/102) G3、[G4 #110](https://github.com/Quellisya/Cognisphere/issues/110) G4、[F2 #112](https://github.com/Quellisya/Cognisphere/issues/112) G5、[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5、[G5 #114](https://github.com/Quellisya/Cognisphere/issues/114) G5|按修订执行
R48 **G5 发布条件。** 创造者亲验 G0、G1、G3、G5。原 #74 的三人试用从中期移至 G5，G3 经创造者确认即可继续。正式发布前至少三位未参与开发的试用者须在空白个人宇宙中无提示独立完成核心旅程。未通过则修复并复测，自动化及 Agent 不得代替真人。|[G3 #102](https://github.com/Quellisya/Cognisphere/issues/102) G3、[G5 #114](https://github.com/Quellisya/Cognisphere/issues/114) G5|按修订执行
R50 **重新构建完整工单体系。** 以原始 155 项决策和本轮明确修订形成统一规格，按可独立演示的用户行为重新拆分。保留原 #57、24 个子工单与开发分支。标明被替代的工单及新工单去向。|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0|按修订执行
R51 **选择性复用。** 现有代码逐项按新验收条件复测，记录对应提交、通过范围、差距及证据。旧测试通过不能代替新体验验收。|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0、[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117) G0、[A6 #118](https://github.com/Quellisya/Cognisphere/issues/118) G0、[F1 #111](https://github.com/Quellisya/Cognisphere/issues/111) G5|按修订执行
R52 **需求追踪。** 每张新工单关联来源决策、前置工单、目标阶段、用户操作、可观察结果与失败条件。阶段评审时反查原始决策，标出遗漏、冲突或明确修订。|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0、[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5|按修订执行
R53 文档与 Agent 约束见 R54–56。|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0|按修订执行
R54 **分层文档。** 产品愿景、总规格、视觉、交互、AI、学习、文明、技术架构各有独立文档。需求矩阵、验收标准、决策历史、进度记录和 AGENTS.md 负责追踪与交接。|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0|按修订执行
R55 **开工前。** 每位 Agent 读取产品愿景、进度和相关规格，对照工单核实来源决策、前置条件和完成标准。|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0|按修订执行
R56 **提交后。** 更新进度、可复现证据和未完成项。自动检查缺失的需求关联与证据，独立审查者对照原始决定和真实运行结果检查偏差。缺失项不得标为通过。|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0、[G2 #97](https://github.com/Quellisya/Cognisphere/issues/97) G2、[G5 #114](https://github.com/Quellisya/Cognisphere/issues/114) G5|按修订执行
R58 **L1 实现细节。** 不改变用户体验与验收条件的内部实现由开发者决定。|[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85) G0|按修订执行
R59 **L2 等效替换。** 更换技术方案须经独立审查，并用相同场景的对照证据证明体验和验收结果等效。|[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85) G0|按修订执行
R60 **L3 产品变更。** 缩减功能、改变约定交互、降低视觉或验收标准、推迟核心能力，均须先由创造者明确确认。无法达标时保留原要求，记录差距、替代方案和影响，工单保持未完成。禁止通过修改测试或以模拟结果替代规定的实测来放行。|[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85) G0、[G5 #114](https://github.com/Quellisya/Cognisphere/issues/114) G5|按修订执行

## 旧工单去向

来源|执行工单与阶段|口径
---|---|---
#58 保留历史，停止派工|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0、[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5|替代
#59 保留历史，停止派工|[A1 #83](https://github.com/Quellisya/Cognisphere/issues/83) G0|替代
#60 保留历史，停止派工|[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1、[D4 #101](https://github.com/Quellisya/Cognisphere/issues/101) G3|替代
#61 保留历史，停止派工|[F1 #111](https://github.com/Quellisya/Cognisphere/issues/111) G5|替代
#62 保留历史，停止派工|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116) G0、[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117) G0、[A6 #118](https://github.com/Quellisya/Cognisphere/issues/118) G0、[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119) G0、[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120) G0、[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1、[B2 #87](https://github.com/Quellisya/Cognisphere/issues/87) G1|替代
#63 保留历史，停止派工|[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120) G0、[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122) G0、[B1 #86](https://github.com/Quellisya/Cognisphere/issues/86) G1、[B2 #87](https://github.com/Quellisya/Cognisphere/issues/87) G1|替代
#64 保留历史，停止派工|[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117) G0、[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119) G0、[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121) G0、[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122) G0、[B2 #87](https://github.com/Quellisya/Cognisphere/issues/87) G1、[B3 #88](https://github.com/Quellisya/Cognisphere/issues/88) G1、[B4 #89](https://github.com/Quellisya/Cognisphere/issues/89) G1|替代
#65 保留历史，停止派工|[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122) G0、[B4 #89](https://github.com/Quellisya/Cognisphere/issues/89) G1、[D4 #101](https://github.com/Quellisya/Cognisphere/issues/101) G3|替代
#66 保留历史，停止派工|[A3 #115](https://github.com/Quellisya/Cognisphere/issues/115) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[B4 #89](https://github.com/Quellisya/Cognisphere/issues/89) G1|替代
#67 保留历史，停止派工|[A6 #118](https://github.com/Quellisya/Cognisphere/issues/118) G0、[F2 #112](https://github.com/Quellisya/Cognisphere/issues/112) G5|替代
#68 保留历史，停止派工|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2|替代
#69 保留历史，停止派工|[C1 #91](https://github.com/Quellisya/Cognisphere/issues/91) G2、[C4 #94](https://github.com/Quellisya/Cognisphere/issues/94) G2、[C6 #96](https://github.com/Quellisya/Cognisphere/issues/96) G2|替代
#70 保留历史，停止派工|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2、[C6 #96](https://github.com/Quellisya/Cognisphere/issues/96) G2|替代
#71 保留历史，停止派工|[C3 #93](https://github.com/Quellisya/Cognisphere/issues/93) G2|替代
#72 保留历史，停止派工|[C4 #94](https://github.com/Quellisya/Cognisphere/issues/94) G2、[G2 #97](https://github.com/Quellisya/Cognisphere/issues/97) G2、[D1 #98](https://github.com/Quellisya/Cognisphere/issues/98) G3|替代
#73 保留历史，停止派工|[C5 #95](https://github.com/Quellisya/Cognisphere/issues/95) G2、[G2 #97](https://github.com/Quellisya/Cognisphere/issues/97) G2|替代
#74 保留历史，停止派工|[G1 #90](https://github.com/Quellisya/Cognisphere/issues/90) G1、[D1 #98](https://github.com/Quellisya/Cognisphere/issues/98) G3、[G3 #102](https://github.com/Quellisya/Cognisphere/issues/102) G3、[G5 #114](https://github.com/Quellisya/Cognisphere/issues/114) G5|三人试用移至 G5
#75 保留历史，停止派工|[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) G3|替代
#76 保留历史，停止派工|[D2 #99](https://github.com/Quellisya/Cognisphere/issues/99) G3|替代
#77 保留历史，停止派工|[C5 #95](https://github.com/Quellisya/Cognisphere/issues/95) G2、[D3 #100](https://github.com/Quellisya/Cognisphere/issues/100) G3|替代
#78 保留历史，停止派工|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121) G0、[E1 #103](https://github.com/Quellisya/Cognisphere/issues/103) G4、[E2 #104](https://github.com/Quellisya/Cognisphere/issues/104) G4、[E3 #105](https://github.com/Quellisya/Cognisphere/issues/105) G4、[E4 #106](https://github.com/Quellisya/Cognisphere/issues/106) G4、[E5 #107](https://github.com/Quellisya/Cognisphere/issues/107) G4、[E6 #108](https://github.com/Quellisya/Cognisphere/issues/108) G4、[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4、[G4 #110](https://github.com/Quellisya/Cognisphere/issues/110) G4|替代
#79 保留历史，停止派工|[C2 #92](https://github.com/Quellisya/Cognisphere/issues/92) G2、[G2 #97](https://github.com/Quellisya/Cognisphere/issues/97) G2、[D3 #100](https://github.com/Quellisya/Cognisphere/issues/100) G3、[E4 #106](https://github.com/Quellisya/Cognisphere/issues/106) G4、[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5|替代
#80 保留历史，停止派工|[A3 #115](https://github.com/Quellisya/Cognisphere/issues/115) G0、[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116) G0、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84) G0、[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85) G0、[E7 #109](https://github.com/Quellisya/Cognisphere/issues/109) G4、[F2 #112](https://github.com/Quellisya/Cognisphere/issues/112) G5、[G5 #114](https://github.com/Quellisya/Cognisphere/issues/114) G5|替代
#81 保留历史，停止派工|[F1 #111](https://github.com/Quellisya/Cognisphere/issues/111) G5、[F3 #113](https://github.com/Quellisya/Cognisphere/issues/113) G5、[G5 #114](https://github.com/Quellisya/Cognisphere/issues/114) G5|替代

## G0 美术决定

来源|执行工单|证据目录
---|---|---
M1 半写实幻想科幻与多文明混合|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116)|evidence/A4
M2 精细分块建模、程序生成与实时渲染|[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117)、[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119)|evidence/A5、evidence/A7
M3 高精度外观与独立知识空间|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116)、[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119)、[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122)|evidence/A4、evidence/A7、evidence/A10
M4 领域沉浸、全息交互和专注阅读|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116)、[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122)|evidence/A4、evidence/A10
M5 创造者亲验质量，补充参考图|[A3 #115](https://github.com/Quellisya/Cognisphere/issues/115)、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84)、[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85)|evidence/A3、evidence/A2、evidence/G0
M6 先广泛收集现有作品再做原创设计|[A3 #115](https://github.com/Quellisya/Cognisphere/issues/115)、[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116)|evidence/A3、evidence/A4
M7 神圣幻想、洁净未来与写实机械|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116)、[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119)|evidence/A4、evidence/A7
M8 分级资产、模块组合与专属建筑|[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119)、[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121)|evidence/A7、evidence/A9
M9 AI 推荐与自主指定，首次核验前待建，持续复习推动扩建|[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119)、[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121)|evidence/A7、evidence/A9
M10 知识、功能附属、装饰三类建筑|[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119)、[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121)|evidence/A7、evidence/A9
M11 完整动态文明系统|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121)|evidence/A9
M12 分层模拟、离线恢复与学习驱动|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121)|evidence/A9
M13 多生态、领域地貌与动态发展|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116)、[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120)|evidence/A4、evidence/A8
M14 滨海山谷、局部浮空与中央巨构|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116)、[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120)|evidence/A4、evidence/A8
M15 机械巨环和悬浮球核，考虑通用模板|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116)、[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119)|evidence/A4、evidence/A7
M16 通用模板、领域资产和自动组合|[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119)、[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121)|evidence/A7、evidence/A9
M17 双样板及现场随机创建|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121)、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84)、[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85)|evidence/A9、evidence/A2、evidence/G0
M18 完整隔离视觉验收模式|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121)、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84)、[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85)|evidence/A9、evidence/A2、evidence/G0
M19 Blender 开源优先，必要时使用专业工具|[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117)|evidence/A5
M20 2560×1600 极致优先、多档自动适配|[A6 #118](https://github.com/Quellisya/Cognisphere/issues/118)、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84)、[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85)|evidence/A6、evidence/A2、evidence/G0
M21 游戏级普通建筑与电影级地标源模型|[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117)、[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119)|evidence/A5、evidence/A7
M22 地标 1 米，普通建筑 3～5 米|[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117)、[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119)、[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122)|evidence/A5、evidence/A7、evidence/A10
M23 洁净、轻度磨损与动态环境影响|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116)、[A5 #117](https://github.com/Quellisya/Cognisphere/issues/117)、[A7 #119](https://github.com/Quellisya/Cognisphere/issues/119)|evidence/A4、evidence/A5、evidence/A7
M24 电影级艺术光照、物理规律与动态昼夜天气|[A4 #116](https://github.com/Quellisya/Cognisphere/issues/116)、[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120)|evidence/A4、evidence/A8
M25 独立星球时间、动态天气与用户调整|[A8 #120](https://github.com/Quellisya/Cognisphere/issues/120)、[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121)|evidence/A8、evidence/A9
M26 十二机位、环境、成长、实操，创造者亲验|[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84)、[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85)|evidence/A2、evidence/G0
M27 完整可运行三维样板，正式产品复用|[A10 #122](https://github.com/Quellisya/Cognisphere/issues/122)、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84)、[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85)|evidence/A10、evidence/A2、evidence/G0
M28 Web 优先，比较 Three.js、WebGPU 与其他引擎后决定|[A6 #118](https://github.com/Quellisya/Cognisphere/issues/118)|evidence/A6
M29 保核心、降次要效果，极端场景最低目标 30 FPS|[A6 #118](https://github.com/Quellisya/Cognisphere/issues/118)、[A2 #84](https://github.com/Quellisya/Cognisphere/issues/84)、[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85)|evidence/A6、evidence/A2、evidence/G0
M30 核验解锁、动态施工、离线完成、回归展示|[A9 #121](https://github.com/Quellisya/Cognisphere/issues/121)、[G0 #85](https://github.com/Quellisya/Cognisphere/issues/85)|evidence/A9、evidence/G0
