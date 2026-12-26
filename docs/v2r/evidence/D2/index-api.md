# D2 · 真实增量目录子门（2026-12-26）

实际生产源 d2_index.py；真实隔离 Uvicorn API / SQLite 业务数据库 / 真实 Markdown，派生目录存在应用 home 的 instance-keyed SQLite，不进用户正式数据库，不依赖外部模型，不生成 AI 笔记、正式关系/学习/奖励，未做万级 UI/执行验收。

- 一个正式 knowledgeId + 主原文为 canonical，普通未归属原文另以 noteId 计，引用/投影不重计；保留已有 ID 的缺原文正式地块计 failed，非法文件匿名标识。索引只存必要标题/来源身份hash/实际版本/精确引用指针/依赖，不复制正文。被禁读与归档条目正文不读、标题/指针不回传。实际候选全局稳定ID与有界同名/源桶查询，管理关系的证据状态由现有 C3 定点 proof_state 复核，不重复全工作区上下文。
- 真实 note_versions、note_operations 完成状态、结构/地块/变更日志和 policy revisions 是生产更新的单调水位。普通原文修改只重组变化的 source item 并将真实反向引用/依赖链、直接正式关系/证据、同名桶代表加入 dirty，相关 item revision 单调前进，旧 workset ack 必须拒；局部外部文件改动通过 stat 枚举检测。每轮仅变更文件重新 parse，额外最多32个轮转 hash 审计检测外部等长时间戳重写。准确分别报告 statFiles/parsedFiles/auditedFiles，不把遍历文件元数据冒充完整语义扫描。初建/结构权限变化重新组合目录元数据，而非每个扫描项重复全库读取。
- 固定有序 manifest、indexEpoch、item revisions 由 scheduler 持久安全复用；索引事务提交前 guard-only 回调可阻断旧workspace/任务。授权检查用实际 source hash/sourceEpoch/live graph；同源复核可用单次 batch graph avoids per-item 全库 scope 读取。真正任务暂停、取消、预算和统一候选采纳生命周期另归对应owner；本证据不代签。

## 实测 4/4

1. 从真实 production API 建两个星系三个正式地块，另三笔记；移走其中一个 formal 原文到隔离 quarantine。真实目录总6 (knowledge3/note3)，现存 Markdown5；缺源明确失败；两不同星系的真实原文201明示链接9999，有真实 candidate canonical pair + exact sourceVersion/offset/length，完整业务 SQLite dump/Markdown 无写。
2. 实际产品 capture edit 9999 改变 durable token。增量仅 parse 1、changed1、metadataRebuilt=false、statFiles5/auditedFiles4，受影响恰9999→201→202→203四条真实反向依赖，未影响无关原文；旧 item revision ack 拒，新source可以实时复核。业务 dump 与编辑完成时一致。
3. 实际 library read permission revoke 生效时即使索引仍旧也 source_current 拒绝；refresh 后该条 title/refs/version 均清空；重授权后不复活原权限 token。
4. 关闭并重开专属本地SQLite连接，实际保存 revision 和目录数6。

原始 [index-api-receipt.json](index-api-receipt.json) SHA256 f26effe0a2d1b11d3e19bdddbf29816131e01898b7b6422a8f8136ee67f97543。命令 `python -B -X utf8 qa/d2_index_api.py --output <new output>`，实际使用已具 sqlalchemy/httpx 的项目环境。第一次调用缺少script repo import path，在执行真实生产 API 之前退出；补显式测试路径后4/4，未靠mock或DB注入。

边界：当前证明6条 canonical 与四条增量闭包；不是10,000实测，无本轮响应时延/SLA证明。真实万级、实际业务任务游标、三入口同建议ID、拒绝/采纳与重启仍必须从最终冻结候选实际验收。
