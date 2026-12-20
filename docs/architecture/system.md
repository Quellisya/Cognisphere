# 本地系统与数据契约

浏览器 → 本机 FastAPI → 领域规则 → SQLite 与文件工作区。React、TypeScript、Vite 构建界面，Zustand 保存交互状态，TanStack Query 管理服务数据。宏观 Three.js + React Three Fiber，微观 React Flow。后端 Pydantic 校验，SQLAlchemy 事务，Alembic 迁移。单体服务与持久化任务表配合单个 Worker。停机期间任务留队，恢复后按周期补算。

单用户无账号，默认仅回环访问，容器发布端口也限宿主机回环。校验 Host 与来源，写操作要求本机会话令牌。不得将无登录服务直接暴露给局域网。客户端不持有供应商密钥。

## 权威数据与恢复

以下为实施设计，与[核心字段和接口](contracts.md)配套。一个工作区一个主宇宙。稳定 ID 跨文件、投影与历史保持不变。

| 位置 | 权威内容与规则 |
|---|---|
| universe.json | 工作区标识、格式版本和路径清单 |
| knowledge/ | Markdown 正文，头部绑定节点 ID。移动文件不改变身份。外部修改与编辑基线冲突时展示差异 |
| database/cognisphere.db | 结构、别名、位置、证据、计划、复习周期、结算版本及操作日志。正文缓存按摘要失效 |
| attachments/、assets/ | 原始附件及原创资产。按摘要核对，路径限制在工作区内 |
| indexes/ | 本地向量索引，可由正文和授权资料重建。损坏时降级关键词检索 |
| backups/ | 清单、数据库一致性快照、正文和附件。排除密钥、缓存和备份自身 |

文件写入先暂存并记录操作 ID、旧摘要和新摘要。数据库登记待完成变更后替换文件，成功才标完成。重启检查摘要，匹配旧值则续写，匹配新值则确认，其他情况交给用户处理。备份等待在途写入完成。恢复先校验版本、摘要和引用，在临时工作区验证后切换，失败保留原库。结构撤销追加逆向事件，历史证据、结算通过独立纠错流程处理。

## 扩展实体草案

| 实体 | 关键字段与约束 |
|---|---|
| Projection | id、node_id、parent_id、position、seed、revision。禁止归属环，语义关系可成环 |
| Goal / PlanItem | 类型集合、目标成果、期限、优先级、预算、状态。目标与任务、任务与节点均多对多 |
| Resource | 来源、章节、语言、费用、checked_at、授权范围。与节点多对多 |
| Paper / Attempt | 范围、题目版本、评分标准、限时、started_at、草稿版本、提交状态。交卷后锁定 |
| AuditSample | 领域、维度、原自评、抽查证据、周期、规则版本，同一证据只统计一次 |
| ChangeSet / Job | base_version、选择项、来源、授权、状态、幂等键、取消标识、费用。保留变更前后引用 |

## 扩展 API 草案

沿用基线相对路径。写入带 request_id，重试返回原操作结果。版本过期返回 409 和当前版本，越权 403，输入错误 422，异步接受 202 与 job_id。错误含 code、message、可重试标志。

| 请求 | 输入 → 输出 |
|---|---|
| GET /search | q、领域、状态、时间 → 分组命中、证据片段与定位 ID |
| POST /goals | 目标类型、时间预算、范围 → 目标与分阶段草案 |
| POST /plans/{id}/apply | base_version、所选任务 → 新版本、共用任务、时间冲突 |
| POST /papers | 范围、题型分值、时长、资料 ID → 生成任务。作答端不返回答案 |
| PUT /attempts/{id}/draft | revision、答案、标记 → 保存版本、剩余时间 |
| POST /attempts/{id}/submit | revision → 锁定答卷、逐项核验任务 |
| POST /reviews/{id}/self-report | cycle_id、自评 → 信任档位、待抽查状态 |
| GET /jobs/{id}、POST /jobs/{id}/cancel | 任务标识 → 进度、费用、当前状态 |
| POST /changes/{id}/undo | base_version → 逆向变更或冲突预览 |

示例：对版本 7 的星图选择候选 A、B，提交补丁时若已升到版本 8，则返回 409，不写入 A 或 B。刷新差异并重新确认后，选中项整体提交，返回新版本、节点 ID 和可撤销变更 ID。
