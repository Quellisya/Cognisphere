# D2 #99 认知巡检、候选关系及证据维护 — R01 技术报告

**候选：** D1 已通过提交 `2582c5592f285bbfe8a7400d2aa9f8eb5441947e` 上的 D2 R01。冻结生产输入 242 项、实际服务 dist 118 项，实际 index SHA256 `e3ac71627f5f495cd55caa496e358cf2fd56a0e3f224a80c6d6d80af551be2a4`。基线[冻结清单](technical/candidate-build-r01.json) SHA256 `768725e58d76f1452eedda7e791d1c0bd521ded0ccb49c10605c690003307e2a`。三次 QA 夹具/选择器修正均未改生产输入或 dist；最终独立清单另行记录。

**状态：** R01 实际业务和 UI 已验，独立技术安全复核无核心阻断，2026-12-26 负责人正式批准 D2 内部技术通过（25/40）。未签 G3 或 #124，未代替创造者最终手验。

## 实际产品能力

- 本地按需巡检：真实版本化目录，不遍历仿造节点；固定有序 workset 内容摘要、游标、互斥扫描/失败/跳过计数、真实预算暂停、同 ID 重启恢复、取消/迟返 generation fence、实际 workspace activation A→B→A 拒绝旧写。普通状态读取不启动任务；用户显式开启自动规则时才按真实本地变更或时钟触发，默认模型调用、在线调用、费用均为 0。
- 增量：原文实际版本与直接/反向依赖闭包、实际权限水位、历史失败源可在新修订恢复；无需把每次编辑变成全图重新生成。建议与正式知识、奖励、关系边分离；来源变化/授权撤回使旧建议过期，不能用旧 C3 审批绕过。
- 证据：以实际 noteId/version/offset/length 追溯，具体结论、条件、独立来源、转引、撤回分别判断；只有用户明确选择原始片段和结论，才使用既有 C3 预览及正式确认。可暂缓、忽略、恢复、返回同建议和正式历史。
- 界面：工作台认知核心、向导、三维星图候选层、统一任务面板复用同建议 ID；候选星图不赋予正式航行能力。青穹默认轻量二维，显式全息/实体才请求对应模型，失败退回二维。原 A7 资源、知识空间布局不变。新三态源为 [editable Blender 与原始导出](guide/README.md)，生产 public 与 dist 三件均逐字节相同。

## 独立实测

|范围|实际结果与证据|
|---|---|
|万级本地巡检|实际 10,000 个独立 canonical ID，9,999 扫描、1 个真实缺失原始文件失败，0 跳过/0 未访问；256/10,000 预算暂停，实际服务重启后同 ID/游标/固定摘要，已访问 256 行逐项不改。任务创建至完成约 62.9 秒（包括暂停/重启过程）。[原始回执](api-r01-attempt03/d2-api-result.json)|
|跨域远距、编辑/撤回|真实 201→9999 原文引用产生候选，不生成正式边；忽略同 ID，改末端原文后恰好四个真实受影响 ID（9999、201、202、203）；实际取消在 96/10,000 后停止，9,904 未访，不接受迟返；巡检前后正式表及原文无附加写入，模型/在线/费全部 0。[增量与取消原回执](api-r01-attempt03/d2-api-result.json)|
|证据可撤回|同正式 relation ID 从 confirmed 转 pending，独立数 3→1，10 条 A 转引不复活已撤回证据；具体条件 X 与 Y 分开。旧建议过期并隐藏不可用原始范围，原 C3 旧审批 409；真实新增待复核建议、无额外正式关系/奖励写入。[原始证据回执](provenance-r01-attempt02/d2-provenance-result.json)|
|跨入口与3D|attempt01、attempt02 各自通过核心→向导→星图同一建议 ID/版本、返回相机误差 0、同一 guide.workspace 实体/全息真实显示；0 页面错误/外部请求。原失败仍保留（其后控制列说明）。[attempt01](browser-r01-attempt01/d2-browser-result.json) · [attempt02](browser-r01-attempt02/d2-browser-result.json)|
|建议与小屏|同冻结生产 attempt03 复测核心/向导同建议，snooze/restore 仍同 ID、修订3且零正式写，390px 零溢出，152 loopback 响应、17/19 trusted/all UI 事件、0 外部和页面错误。[补充原始回执](browser-r01-attempt03/d2-browser-result.json)|
|独立小规模/安全|[索引权限/增量](index-api-receipt.json)、[固定队列/迟返/真实自动规则](queue-preflight.md)；原 workset 预算和幂等，实际 A→B→A，自动规则跨服务重启真实编辑约15秒触发。|
|生产回归|[严格构建](technical/build-r01.log) 208 modules exit0；[全前端](technical/frontend-regression-r01.log) 72 files / 244 tests PASS；[14项实际HTTP回归](technical/backend-regression-r01/result.json) 全 exit0；仅本地合成协议，无外部费用或个人学习。|

![实际核心建议](actual-D2-core-suggestion.png)

![实际3D全息向导](actual-D2-explicit-guide-hologram.png)

## 原失败及复检边界（不删、不改原结果）

- API attempt01 夹具模块搜索路径失败，未开始产品扫描；attempt02 实际 10,000 workset 与跨域候选已通过，但首次 session GET 建立空 calendar 表，使严格快照失败。attempt03 对照生产 `GET /api/session`（不传 zone，D2 调用之前）：只建立同名空表，无行/原文/其他差异；`weekly.settle` 已有实现对照。重新从真实初始化后的基线逐表核验，实际完整通过。并非放宽 D2 正式数据不能写入的条件。
- 证据 attempt01 夹具用错具体结论/条件文本定位，原始失败保留；attempt02 以原始真实条件、证据范围重新跑通。
- Browser attempt01 后续操作未完成，attempt02 首次历史类比 GET 建立空 analogies/analogy_reviews 表，严格快照失败；此前两次真实星图同 ID/相机/三态已验证。attempt03 先独立证明既有 `GET /api/v1/analogies` 只建立两张空表（无业务行），保留原正式业务约束完成同冻结生产剩余小屏和建议状态。不同运行的合成建议 UUID 不相同，未混称相同；同一次实际运行内各入口 ID 相同。

## 范围及后续

D2 是巡检/来源/候选维护的内部技术门禁，不是无限规模或外部模型认证。此次万级为真实本地合成样例，未验证十万规模完整巡检；本地扫描仅基于原文明确引用、已确认关系及实际证据，不把词面推断视为知识正确性或模型语义认证。实时 3D 为可选加分，D1 三类水系完成边界、其余星球生态、长期帧时、云层/美术及最终 #124/G3 均保留；不要为了额外美术延误 D3/D4 核心。审阅见[独立复核索引](review.md)，G3 仍待后续正式用户验收。
