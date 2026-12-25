# C5 / #95 独立实机互补验收报告

**结论：PASS（冻结候选的 C5 实机技术与本期可视范围，共同证据 R08 + R09）。** 不是用户验收签署，也不是 D1、G2、#124 或最终全量美术验收。未提交/推送。未经用户确认不跨入下阶段。

## 候选与证据边界

- 底层开发基线 `80c90ce82410cf589620090abffc9b8a131f11bc`；实测的是该基线上的待提交冻结生产树，不声称是旧 HEAD 的构建。本期后端 `c5_analysis.py` SHA256 `0e032eb96e7f51b0951ffe1f22e3c1fcebf2d2fbf07df7bd3e9e9ef459fa3da6`；正式入口 `assets/index-X3W9MAP8.js` SHA256 `2b5b179df91494cc4a8b2e2a25b37450c08a236c1b3e9b35adddbe2359b52f29`。完整生产源码 254 项、构建产物 106 项逐项哈希一致；两次 QA 脚本有明确的操作修正，区别于生产候选。R09 开始复核 R08 原始 SHA256SUMS、9 项真渲染里程碑、所有生产源和构建字节一致；结束再次验证全部版次输入/产物不变。正式集成 53 文件/165 前端测试通过为另一负责人的 CPU 证据，而非本报告新跑一遍的结果。
- **视觉运行 R08：** [原始报告](failed-attempts/run08/c5-result.json)，SHA256 `f2338f79aeec1abb0f9873bda7acf935b2c74b37b9ab99497f50768f24edf9fb`；64 件原始文件及 [原始清单](failed-attempts/run08/SHA256SUMS.txt) 原样保留。其程序退出 `failed` 是在已经完成 3D、实际跨域往返、矩阵与两章节审批后，QA 未先关闭 HTML “更多”下拉而导致后续“捕获想法”按键被菜单拦截，不是把未覆盖业务误称通过。失败图和日志均保留；R09 使用真实关闭菜单修正。
- **业务及历史对照运行 R09：** [原始报告](browser-run/c5-result.json)，SHA256 `93f113014bb95fa61246be36677efe72766c6ce9c3aaa731673d55681bd96c02`；[原始清单](browser-run/SHA256SUMS.txt)、39 件原始产物、108 个实测里程碑，`status=passed`，79.628s。按负责人明确授权，避免重复 R08 已过的高负载 3D；R09 单独完成全部 C5 业务、局部必要 G1 对照与 C4/C3 重点回归。因此不称 R09 重新做了 R08 的视觉采样。
- 真实桌面 Chrome 159.0.8154.113，ANGLE Intel UHD Graphics Direct3D11，1366×768 与 390×844。NVIDIA 温控监测（不是 Intel 温度）R08 62 样本峰值 53°C、R09 74 样本峰值 54°C；无真实线上 API、私有资料或外联。R08 445 个生产 HTTP 响应，13 次合成供应商调用，R09 971 个 HTTP 响应、30 次真实回环供应商调用（其中 C5 分支12次，其余为向导与 C3/C4 回归）；两次外联请求和页面异常均为零。

## 1. 原生只读分析、局部证据与协作

| 验收项 | 实际生产路径/结果 |
|---|---|
| 普通会话与工具分离 | 真向导先做普通注意力定义/上下文/进一步澄清的三轮和伪 JSON；不创建星球、知识或 C5 任务。明确选择原生分析 Skill，打开任务也未调用供应商。 |
| 精确授权 | 用户逐分支选择原始笔记、字符位置和长度；预览零业务写、零模型调用。回环供应商实际收到选中原始字符与标题、版本、位置，未发送各笔记私有尾部；指定模型的重新原生探针无资料且计入总预算。 |
| 多层候选 | 实际原生返回人工智能领域、机器学习/深度学习章节、注意力、矩阵乘法、Query-Key 运算与位置编码等层级，跨域类比单独显示且明确不是独立证据/正式依赖。隐藏/再显不动现有天体；从候选打开真实原始依据后返回同一分析台。 |
| 同源忽略 | 真实忽略位置编码，再开检查点和同源同版本重新分析仍默认不提示；切换模型需真实专用探针，2+3实际调用并分别有匹配 tool receipt。 |
| JR43 核验映射 | 唯一已有核验绑定真实 knowledge ID：`verifiedUnits=1`，`domainVerifiedUnits=0`，1项待复习、约2分钟，1条前置未见独立核验、1个活动目标、剩余40分钟、`writesPerformed=0`。真实 UI 显示本地学习建议，未将星球级目标冒充知识核验。 |
| 真实多分支并行 | 两章节实际供应商重叠峰值2；总调用4，alpha=tool+followup，beta=中性probe+实际超时tool，无超时分支后续/迟到候选，缺章可见。真实预算10,577输入字符、99输出Token（含保守估算），费用为合成本地0，不声称外部商家费率。 |
| 冲突与依赖 | 两条真实同名缓存原件歧义，依赖缓存索引和关系候选都阻断；独立虚拟内存仍可单独确认。先做用户真实 C4 审批收录虚拟内存，再绑定选定缓存原始 note ID，旧任务版本拒绝，之后才收录相关依赖知识；另一同名原件与原坐标未动。 |
| 父任务审批 | 矩阵只选择一项，真实 C4 预览无业务写，确认后复用原 note/knowledge/plot ID并增加投影，未复制原件。新候选转为正式需实际用户审批；无未经审的正式关系/奖励/学习核验变化。相同回执重复不会第二次写入。真实两子 scope 的授权、提交等尝试被拒且无额外供应商调用。 |
| 安全停止 | 新捕获但不在父授权范围的原件被拒，未外发。完整输入预算1字符在实际发送前拒；总调用上限1只实际调用一次，禁止 followup。真实进行中回环 HTTP 请求期间取消，随后到达的候选丢弃；另一次实际撤销父任务后同样不接收迟到项、拒旧审批。 |

最相关原始图： [授权预览](browser-run/actual-attention-multilevel-authorized-fragments-budget-preview.png)、[原始依据](browser-run/actual-C5-candidate-original-canonical-evidence.png)、[跨域类比](browser-run/actual-multilevel-plans-and-cross-domain-analogy.png)、[并行/缺章/歧义](browser-run/actual-C5-parallel-timeout-missing-chapter-and-cache-ambiguity.png)、[独立项审批](browser-run/actual-independent-virtual-memory-C4-approval-preview.png)、[实际撤权](browser-run/actual-C5-inflight-parent-revoked.png)、[390候选](browser-run/actual-C5-analysis-mobile-candidates.png)。

## 2. 3D 真实美术、航道、读写边界

- 默认工作台无WebGL/Canvas，用户显式进入后才加载3D；关闭后原生Draw不再增长。真实空宇宙没有虚构实体也有可旋看的认知核心，真实 A10 三层星空/弥散星河与 A2 远尘全部出现 `onAfterRender`，原始源哈希在报告。仪器式核心与星系采用真实 Three.js 几何/粒子非 CSS 或平面占位；同真实稳定位置，三族旋涡、椭球、空心环可辨，近/远实际LOD回执均验证。见 [整体](failed-attempts/run08/actual-C5-universe-three-distinct-galaxy-forms-far.png)、[确证远LOD](failed-attempts/run08/actual-C5-universe-confirmed-far-LOD.png)、[近景](failed-attempts/run08/actual-C5-universe-near-wheel.png)；空场初始文件名含far但 R07 的自动构图实际初始 LOD 是 near，远LOD以真实 `data-c5-art-drawn` 验证，不用文件名冒充实际状态。
- 四层通过真实 UI 分别显示/隐藏，全部 native draw、实际世界坐标、相机不因路线开关而变化，候选行只读无航行控件。正式金双实线加方向符号、自由跃迁短虚线、学习长虚线与编号、灰色空心点及端点符号，四种在实际同画面可辨：[全部](failed-attempts/run08/actual-C5-four-independent-orbit-overlays.png)，[正式](failed-attempts/run08/actual-C5-native-only-relations.png)、[跃迁](failed-attempts/run08/actual-C5-native-only-jump.png)、[学习](failed-attempts/run08/actual-C5-native-only-learning.png)、[灰候选](failed-attempts/run08/actual-C5-native-only-candidates.png)，[由原PNG派生灰度](failed-attempts/run08/derived-actual-C5-four-orbit-overlays-native-grayscale.png)（不是另一次实机截图）。
- 同真实宇宙原坐标和实际视图，采用冻结源全局 XY 曲线等价计算、双轨/光带厚度：正式路径与 1.62 外接球的物理保守净距 +0.136；保守球投影可能重叠约3.44像素，但仪器为开放结构，原始同机位 970×613 PNG 明确阈值像素复算，亮环与金轨最近 5.0px，不声称较弱bloom绝无交叠。R07 的近端余量和 XZ 投影算法变更不改变此固定全局 XY 输入的路径；[派生计算及阈值](failed-attempts/run08/derived-core-clearance-audit.json)、[派生文件哈希](failed-attempts/run08/DERIVED-SHA256SUMS.txt)。
- 真实 A7 `management-star.glb` SHA `7deb424c5664a6aeb0e885c075c890ba8e9a3ab03ffbc1c2982bd6ee943fef41`、`ml-planet.glb` SHA `1a4498db77a2ae7d95f516ad95f565ed12181d0eb5bfb9061e05a5d25012f701` 经生产HTTP读取、dist、旧源三方字节一致且真实draw；局部实际轨道和刻度也绘制。局部临时路线仅在本地真实目标存在时显示，不能为了凑四层制造假目标。CSAPP正式/学习与数学候选、390端局部实际截屏中路线清晰避开恒星，原始 [CSAPP正式](failed-attempts/run08/actual-C5-scope-CSAPP-native-formal-only.png)、[学习](failed-attempts/run08/actual-C5-scope-CSAPP-native-learning-only.png)、[390合并](failed-attempts/run08/actual-C5-scope-CSAPP-mobile-native-both.png)、[数学灰候选](failed-attempts/run08/actual-C5-scope-math-native-candidate-only.png)、[390数学合并](failed-attempts/run08/actual-C5-scope-math-mobile-native-all-available.png)。
- 真实进入注意力地面待建地块，实际mesh命中、灰色候选 native draw/开关、候选条目无航行按钮，原正式、原地块/路线、业务哈希未变。见 [地面候选原图](failed-attempts/run08/actual-C5-ground-grey-readonly-candidate.png)。
- R06真正故障由真实目标全球投影1.088单位距父星系进入了扩大的1.118障碍圈，故不存在合法曲线。R08同真实固定 planet UUID、业务x/y、源(-6.5310835282,4.6578446982,1.4883225232)→目的(5.4883698339,-7.3090329715,-2.3338832836)，真实可信点击正式航道，283项真实native采样(0→1)，中途真正 `c5-transit-beacon`、认知核心、三星系与两原A7地球模型实际draw。抵达真实目标待建地块、逆向正式关系按钮不存在，历史返回相机误差0.0，原地块、筛选、学习路线、跃迁目标、滚动距离都准确，零业务写。[中途](failed-attempts/run08/C5-cross-domain-route-in-motion.png)、[路径实际轨迹](failed-attempts/run08/C5-cross-domain-actual-route-trace.json)、[美术native轨迹](failed-attempts/run08/actual-C5-transfer-native-art-trace.json)、[精确回返](failed-attempts/run08/C5-transfer-return-restored-world.png)。实际中途构图偏远，航行器虽确实渲染但屏幕占比较小；不能称这一版已经达到最终电影级飞行美术。
- G1真实旧 B4 原始图 [旧1072×369](../B4/browser-run/universe-actual-formal-route.png)，当前真实重建旧实体ID/位置，生产操作重建同一方向的正式关系，FOV46、完全相同1072×369视口，经真实滚轮与右键平移匹配旧 `[0,0,30]` 相机，位置/目标实际误差0.004143单位。原始 [C5 同机位](browser-run/actual-C5-G1-same-camera-counterpart.png) 明显由亮色多边形占位变为本期真实几何、星河、标签、双轨方向。G0不同坐标定义不能冒充同机位。

## 3. 性能与资源

R08固定1366×768、实际 canvas 972×615、DPR1，热身800ms，持续4秒真实右键平移、相机实际移动。采样中关闭DOM mutation追踪，仅在 requestAnimationFrame 内读取实际draw计数，未以空闲浏览器rAF冒充真实渲染。原始 [空宇宙](failed-attempts/run08/empty-core-fair-raf-raw.json) / [三星系四层](failed-attempts/run08/three-galaxy-four-layer-fair-raf-raw.json)。

| 场景 | 有实际Draw的 rAF帧数 | p50 | p95 | max | >33.4ms |
|---|---:|---:|---:|---:|---:|
| 空核心 | 257 | 18.1ms | 18.3ms | 18.8ms | 0 |
| 三星系四层 | 256 | 18.1ms | 18.3ms | 18.6ms | 0 |

这不是所有硬件/所有场景的 SLA。R07 同冻结前一轮三星系249真实帧，p95 18.3ms，但2帧>33.4ms、max90.8ms，原始保留不能被 R08 的0长帧掩盖。离散滚轮/屏幕截图期间的 Mutation 采样人为不连续，原始同样保留（R08 p95 138.4/209.8ms），不替代连续公平实际Draw指标。当前只验证3D小量真实星系与本期功能，不作最终万建筑/十万索引全量3D、全星球环境与最终 UI 美术承诺。

## 4. 关键回归

R09 真正重跑 C4 普通建星仅一星球、显式建域依赖闭包、既有局部性复用、新知识、关系撤选、第二项编辑/暂停/恢复/取消、回执幂等及旧知识核验保留；C3真实手工与原生向导同审批、原始片段及权限、跨域严格拒旧、真实子任务不可 grant、安全逆操作不动后来笔记、按依赖闭包只确认独立项、旧版本拒、暂停/取消不能重放、同点标签实际桌面/移动/鼠标/键盘可选；真实墙钟短TTL测试过期拒，独立真实进程在 native SQL 实际写多表和receipt后退出，生产重启原始DB及文件不出现部分提交，旧提交重放拒。C3/C4各跑隔离全合成新工作区，未借旧报告代替本次回归。没有在本报告中复述未重跑的完整历史 C1–C4 全部功能。

## 5. 故障保留与边界

- R01/R05 实际滚轮未达到真实 LOD 阈值；R02 scope异步加载时 QA 复点；R03 根要求暂停后端修复；R04 有真实视觉缺陷及候选刷新按钮判据过宽，原图保留；R06 真实跨域路线几何 bug；R07 更多 summary 选择器错误；R08 已过完整视觉后遗漏关闭菜单。原始失败/暂停件分别留在 `failed-attempts/`，没有改写以伪造成功。R09 完成互补验收；生产字节相同经独立验证。
- 美术与交互本期已实证改善，但真实大规模性能、丰富自然环境/城镇、完整多族星球地表和最终视觉验收仍属于后续阶段。旧A7当前海岸模型是既有真实资产；其他族当前设计/后续D1不能声称已有完整可探索地表。需负责人/用户在相应里程碑签署。
