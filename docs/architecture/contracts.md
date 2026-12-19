# 核心实体与接口基线

沿用 v1.1 编号。存储与扩展接口见[系统设计](system.md)。

### 8.2 核心实体及关键字段

| 表 | 关键字段/约束 |
|---|---|
| users/workspaces | id, owner_id, timezone, settings |
| knowledge_nodes | workspace_id, id, canonical_name, aliases, type, scope, provenance, status, version |
| knowledge_modules/module_memberships | module_id, node_id, scope；成员唯一 |
| knowledge_edges | source_id, target_id, relation_type, explanation, verification_status；规范边唯一 |
| knowledge_sources | source_ref, excerpt, locator, entity_ref |
| cognitive_states | user_id, subject_kind/id, dimension, level, discovery_status, memory_status, last_evidence_id |
| learning_logs | id, user_id, text, optional_artifacts, created_at |
| cognitive_tasks/task_requirements | task_id, log_id, scope, difficulty, rubric_version, required subject/dimension, weight, status |
| verification_sessions/questions | session_id, frozen_rubric, prompt, hint_level, submitted_answer, state |
| assessment_runs/cognitive_evidence | model_id, rubric_version, answer_ref, subject_id/kind, dimension, score, confidence, hint, created_at |
| review_units/review_records | subject_refs, prompt, required_dimensions, stage, due_at, cycle_id, outcome, evidence_ref |
| graph_patches | base_version, operation_json, status, idempotency_key |
| reward_events | user_id, category, subject_id, evidence_id, unique_key, base_units, factors, raw_units, week_window, formula_version, correction_ref |
| weekly_settlements | user_id, window_start/end, timezone, revision, component_raw, components_precise, dp, formula_version, event_refs |
| ai_jobs | request_id, type, status, token_usage, input_ref, result_ref, error |

所有实体按工作区/所有者隔离，类型引用必须有效。事务同时提交状态、证据与对应奖励事件；唯一约束保障重放幂等。奖励服务不得直接修改累计数而无流水。

### 8.3 最小 API 规格

统一 /api/v1；写请求使用 Idempotency-Key，修改任意有版本资源携带 expected_version。结构化错误含 code、message、request_id；异步返回 job_id，可轮询和取消。

| Method | Path | 作用 |
|---|---|---|
| POST | /capture | 捕获输入、消歧、创建草稿 |
| GET | /graph | mode=atlas/concept, center_id, radius, filters, limit |
| GET | /nodes/{id} | 来源、邻域、认知状态 |
| POST | /graph/expand | node_id, direction, budget, base_version |
| POST | /graph/patches/{id}/apply | 确认选中候选并事务提交 |
| POST | /logs | 创建学习日志 |
| POST | /logs/{id}/analyze | 提取候选认知任务 |
| POST | /tasks/{id}/confirm | 冻结范围、难度与核验标准 |
| POST | /tasks/{id}/verify | 创建核验会话 |
| POST | /verification/{id}/answers | 保存提交并发起评估 |
| GET | /verification/{id}/result | 提交后返回逐项审核 |
| POST | /assessments/{id}/corrections | 创建纠错或复评 |
| GET | /reviews/today | 按预算返回到期任务 |
| POST | /reviews/{id}/submit | cycle_id、答案、提示级别；更新复习 |
| GET | /rewards/events | 事件明细和过滤 |
| GET | /settlements | 历史周快照 |
| GET | /settlements/current | 当前周预估 |
| GET | /settlements/{id}/export | format=json/csv/md |
| GET | /backup/export | 完整版本化 JSON |
| POST | /backup/import | 预览、确认、恢复 |
| GET/POST | /jobs/{id}, /jobs/{id}/cancel | 异步进度和取消 |

最终 OpenAPI 在 M0 中冻结，补充编辑、删除、账号/设置与鉴权端点。

### 8.4 AI 职责与安全

AI：概念消歧、候选图谱、任务需求、题目与参考标准、开放答案评价、复习单元建议、基于真实统计的文字总结。

规则引擎：schema 验证、权限、去重、分数、点亮条件、阶段与时间、奖励事件、结算和数值导出。模型不得直接发奖或写库。

每次模型调用只传必要邻域和相关证据，限定请求预算、token、超时和重试次数；结构化输出不合规时保留草稿并可重试。用户材料和 AI 输出都视作不可信数据，不允许其中嵌入的指令执行工具、读取秘密或修改数据库。API key 仅保存在后端；向模型发送资料前明确告知数据边界，不自动上传整个个人记录；支持数据导出、删除及用户取消 AI 操作。模型不可用时仍可浏览、手工记录、导出，AI 核验保持待处理而不伪造通过。
