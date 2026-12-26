# R07 · 既有河廊地块保护与未来写入（真实 API 子门）

**状态：真实隔离 API 已通过；地形绘制、真实水路绕护、UI 与高负载仍须独立验收。** 不签 D1/G3/#124。零个人数据、零付费调用；未创建学习/贡献/奖励。

## 共享契约和最小变动

- `hydrology_atlas.json` 原样保存 R06 三族 node/basin 水位及宽度，TS/Python 共一源。后端保护新增河廊（含可绕行范围）：原通道半宽/盆地外包圆 + seed 双向12m最大偏移 + 24m地块半对角 + 240m保护余度；首城整个footprint必须在原固定矩形内才豁免。保守过拒是安全设计，不代表所有原A8海岸或其余三族都已经得到总地形选址判据。
- 新普通place及 C4 批次通过同一 `surface_layout.plan_place` 按原排序跳过禁区，显式 move preview+confirm 均拒绝河廊，D1已确权共享迁移撞地或河廊时才选新位置；签名迁移预览必须显示实际新旧坐标。既有旧地块无迁移/重写/改配方。
- 明确进入真实飞行时调用只读 `POST /api/v2/surface/hydrology-protection`（POST为现有浏览器 Origin/X-Session 认证；不执行任何写入）。仅当前active_workspace且真实未归档指定planet，向前端发送 workspace/planet/revision 及匿名冲突footprint x/z。当前布局及旧 `surface_knowledge_history` before/after union去重，不发 note/plot ID/正文或其他行星历史；未涉及原文读取。新合法地块或旧河域地块移走，不会使保护集突然改变。此 SQL 历史读取仅在明确 typed flight，不加入默认工作台或全宇宙导航每次读；未来规模性能留独立实测。
- 未指定环境配方的旧行星、未实装河廊的后三族，保持原行为/空保护。非本轮解决任意天然海岸全域选址、任意给定万级密集冲突仍保证水路绕行。地形必须用真实 footprint 保原权威ID、坐标、原文、历史；无法安全绕护应阻断景观，不能静默无保护展示。

## 实际验收（不是模拟接口）

先从 R05 已冻结 Git 2c8ccff25eade8549523591a7dfaea1c11b18724 提取其实际 Python API 源码，启动真实 Uvicorn（仅复制 landing index 供旧入口检查，无旧UI声明）。使用真实 C4 确认与 move preview/confirm 生成合成旧库。温带滨海 (415,-280)、岩谷 (445,-260)、湿地 (430,-130)、旧无recipe (415,-280) 均是 R05 当时允许的真实坐标，未直接写数据库。保存原记录/稳定IDs/原文/recipe，供浏览器独立验收。当前 API 用另行复制的合成工作区测试，原旧fixture保持。

| 实测 | 结果 |
|---|---|
| 三族历史保护读取 | 各一匿名footprint，原始plot及note payload逐字段完全保留；完整 SQLite logical dump 与 Markdown 原样。旧无recipe空保护。 |
| 范围负控 | 错误 token 403，未知planet404，切换workspace后旧path409；已归档planet409。未泄露别处坐标。 |
| 新移动负控 | 每族在旧footprint以外的新河廊 `(x+65,z)` 的 move-preview 和 move确认均409；全部不写。 |
| 正式新建 | 普通真实 capture/place 确认选(-60,-64)，旧河廊 revision不变。C4代码沿同plan_place入口，未把普通地方与真实共享迁移当新的AI自动生成。 |
| 历史持续性 | 岩谷旧地块主动移至合法(-60,-64)，历史保护点 (445,-260)保留，重启后保护revision一致，原文/ID和完整重启前数据不变。 |
| 共享迁移 | 在另一原旧库副本中归档旧滨海，永久删除须真实共享目标；旧(415,-280)在岩谷河廊，预览实际(-60,-64)，未明确确认422且零写；真正确认同一plot/note/knowledge ID、stage/status/原文。目标原旧水文保护集未增加无关旧来源。 |

原始 [r07-hydrology-domain-api-receipt.json](r07-hydrology-domain-api-receipt.json)，SHA-256 27f6007c7271f960c4937737bd52ae39cf3acf37904922979f2671aaf566171a。重现: `python -B -X utf8 qa/d1_hydrology_api.py --fixture-dir <新隔离目录> --output <新回执文件>`。使用项目已装依赖的Python环境。实际仓库没有直接改旧用户工作区或执行付费模型请求。

## 留给 R07 实机（不能只看API）

在旧fixture三族显示真实当前地块（包括原24m footprint和附近岸域），不能因为保护坐标读成功就称为不落水；相机/raypick、正式源链接、旧原文及全部 ID、重启后的自然地貌相同需实际测试。真实渠道应仍连续、河源至出口方向正确、保护区不得导致人工贴蓝线、漂浮建筑或假河水；如确实因密集旧位置无法安全生成，明确阻断，此次中期不冒称万级任意水域无冲突。真实工作台默认不读水文。后端已验证，前端须同候选验证后再签。
