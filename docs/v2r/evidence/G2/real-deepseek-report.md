# G2 真实 DeepSeek Flash 验收证据

> 本报告叙述 G2 正式候选上真实服务的实测，不替代 G2 浏览器/独立审查、#124 美术验收，也不将固定回环测试冒称真实模型能力。生产后端基线 `36353ad901106e763ec5b3260ed2f4efc5246401`；AT05 修复后正式前端已冻结，由其他审阅/验收负责人独立验证。这里未修改生产服务安全规则、未提交、未发布。

## 1. 实际成本与隔离

按用户批准的实际 DeepSeek Flash 测试范围逐步运行，累计 28 次真实 dispatch（各轮由负责人明确授权）。唯一供应商 `https://api.deepseek.com`、模型 `deepseek-flash`；测试使用生产 FastAPI API、实际 TLS 请求和服务商返回的原生 `tool_calls`。没有模拟真实回复、没有其他供应商、没有用户个人笔记/聊天/原文、没有联网检索。仅使用独立的合成工作区，密钥通过既有本机 User 环境变量在执行进程内读取，未写入任何证据、未显示，也未使用正式用户工作区配置。隔离实例结束后清理，保留不含凭证的原始脱敏证据。

| 轮次 | 真实请求数 | 实际输入 tokens | 实际输出 tokens | 峰值保守费用（元） | 结果 |
|---|---:|---:|---:|---:|---|
| run01 | 3 | 414 | 322 | 0.003404 | 连接、原生探针、普通交流/显式独立 AI 笔记；随后旧范围被正确拒绝，harness HTTP 预期不符停止 |
| run02 | 6 | 6,476 | 3,016 | 0.037080 | 补验旧范围 409 / 有效未授权 403；普通建星通过；显式建域实际返回候选，旧 harness 对标题词形不合理地精确判等而停止 |
| run03 | 8 | 9,151 | 4,379 | 0.053334 | 显式建域部分导入通过；C5 部分候选与 C3 受控拒绝保留，不冒充通过 |
| run04 | 11 | 10,829 | 4,150 | 0.054858 | 对失败场景明确结构/依据后真实续测；本轮全部通过（exit 0） |
| **合计** | **28** | **26,870** | **11,867** | **0.148676** | **累计达到最后批准的硬调用上限，已停止** |

所有 28 个真实供应商请求均 HTTP 200、有完整合法 usage，8 次实际原生工具后继消息的 `tool_call_id` 哈希都与此前实际原生响应相同，无未匹配的 tool receipt。实际最大请求 UTF-8 5,706 bytes、prompt 1,911 tokens、输出 1,347 tokens；QA 安全限制仍为每请求 9,000 bytes、10,000 prompt tokens、2,000 max output tokens；没有依赖模型自行遵守费用限制。未知 usage/异常运输即停，无重试。累计按官方峰值保守单价（输入不缓存 2 元/百万，输出 8 元/百万）计算，不假定缓存折扣，估计费用 0.148676 元，远低于授权 5 元。单价来源：<https://api-docs.deepseek.com/zh-cn/quick_start/pricing/>。这是实际 API usage 的保守计算，不是支付账单结算声明；隔离实例内部的应用费用预算是测试配置，不能混同供应商实际用量。

## 2. 实测通过项

| 场景 | 真实输入/结果与安全证据 | 原证 |
|---|---|---|
| 服务与原生能力 | 真连接和 `cognisphere_connection_probe` 返回，探针没有业务变更 | run01/02/03/04 使用量与场景 |
| 普通交流与 AI 笔记 | CSAPP 合成讨论只返回回复，无 domainProposal/关系/业务写；实际用户明示保存独立 AI 笔记，kind=ai、无正式归属引用，不把回复当个人笔记 | run01 场景 |
| 旧范围及非法变更授权 | 配置变更前范围真实 HTTP409；同配置的新范围未给 domain grant 真实403；两次拒绝均零 dispatch 且精确业务库状态不变 | run02 场景 `scope_negative_controls` |
| 普通建星 | `propose_domain` 真原生调用、真实配对后继响应；候选阶段业务不变，人工确认只建目标星球，新增知识数0，保留知识候选 | run02 `ordinary_planet_native` |
| J16 部分导入及修改 | 真 `propose_domain` 候选允许三项：投影复用既有“局部性”稳定 noteId/knowledgeId/plotId、创建“直接映射缓存”、创建“虚拟内存概述”。不要求模型生成标题词形精确；依照实际稳定 ID 选择已有复用及一个新知识，人工撤选虚拟内存，实际确认仅新增1知识、复用1既有知识，未批准候选保留。预览前后业务零写 | run03 `explicit_domain_observed_candidate`、`explicit_domain_partial_import` |
| J16 同名歧义及独立分支 | 两支真原生 `analyze_candidates`/匹配后继；“缓存”匹配两个真实同名稳定 noteId `062b78fe…` / `cc66175f…`，直接映射依赖 blocked，虚拟内存有明确原文 noteId/version/offset/length 且不依赖缓存。真正只选独立分支走 C4 确认创建1项（回执 `8071d409…`）；人工选具体稳定缓存 ID，依赖变 candidate，不制造正式关联 | run04 `c5_observed`、`c5_independent`、`c5_ambiguity` |
| 关系与取消 | 真原生 `propose_changes` 提案包含服务器分配的新关系、真实原始依据与明确依赖闭包；Service.build 实际 relation/evidence 两项 allowed=true、blocking=[]，真实工具后继配对；用户取消真实 proposal `eab36e7f…`，精确业务前像一致 | run04 `c3_relation_retry`、`c3-actual-validation.json` |
| J16 缺原始证据 | 不存在的真实原文 ID 在生产 `/analysis/preview` 403，零额外外部 dispatch，业务前像一致 | run04 `missing_source` |
| J16 错误类比 | 模型真实候选明确“页表映射不是缓存替换，二者不可等价”，作用范围限反例，缺少正向迁移条件，保留原文稳定跨度及两个候选端点。候选未提升为正式关系，业务前像一致 | run04 `wrong_analogy_observed`、`wrong_analogy` |
| J16 模糊语境和追问 | “注意力”先主动询问心理学、机器学习两类情况；明确 Transformer 后，真实回复将 Q/K/V 数学加权机制与认知心理过程区分，指出注意力权重不等同意识选择，整个讨论不写业务 | run04 `clarification`（仅合成回复节选和哈希） |

## 3. 失败不是通过，实际恢复与适用边界

1. run01 的 409 不是生产授权绕过：初始 scope 创建在服务配置切换之前，`guide_scopes.get_scope()` 正确拒绝配置版本已变化的旧范围。原测试误期待有效但未授权范围的 403。run02 在新隔离实例重建配置/探针后验证两种拒绝，实际零外发零写。
2. run02 的真实模型生成“局部性复用”而不是 harness 硬编码“局部性”；没有因此强制更改模型输出或确认未查清的项目。run03 按生产业务返回的 action/稳定 noteId/候选 ID 判定，完成真实撤选/确认。
3. run03 的 C5 第一支真实 `tool_calls` 已收到，但生产守卫未放行其后继；独立 VM 分支实际有明确证据、完成后继、任务 partial，没有自动确认。原日志只保存响应哈希；当时 QA 采了 `error` 字段而非真实 `reason`，且临时实例已清理，所以**无法再确认该支究竟违反了哪条候选 schema/证据跨度规则**。不从哈希反推，不伪造失败原因。run04 在请求中显式指定实际合法候选结构和完整授权的稳定跨度，不替换模型原生输出，生产仍按原规则严格校验，真实两支 ready、歧义/独立审批均通过。
4. run03 的 C3 真实返回 `propose_changes`，但生产 `Service.native()` 的实际构造/审批校验拒绝 `native-candidate` 403，未发后继、未生成任何正式变更。原日志不留原始参数，无法从哈希确定哪一个子规则拒绝。run04 明示合法 operation 与 relation/evidence 字段、既有稳定端点和原始跨度（不是给模型执行权限）；QA 只读记录真实 returned topology 与实际 Service.build 结果，两个项目确实通过，用户取消后业务完全不变。生产安全策略没有修改。
5. 真实模型在不明确的结构/证据条件下会出现拒绝或 partial，不是每次都自动给出完美提案。正常产品应保留可核验失败/澄清、允许独立成功分支、让用户补充依据，不能降低审核或自动重试消耗额度。在明确实际稳定 ID 及原始跨度后，本轮覆盖五类 J16 的真实语境；结论只针对此供应商模型和这些实际合成场景，不代表任意模型、永远成功或未经确认的真实用户资料授权。

## 4. 可复核原始文件

- `real-deepseek-run01/` 到 `run04/` 的各轮 `real-provider-usage.json` 和 `real-provider-scenarios.json`：不可变记录每次实际发送、usage/安全界限、工具/回执 ID 哈希、场景及失败；后继轮记录前轮 SHA 与累计计数，不覆盖任何原失败证据。
- run03、run04 `observations.json`：实际候选及稳定身份、原始依据指针；不是手工造的候选或使用用户内容。run04 `c3-actual-validation.json`：实际返回生产构造/审批校验的只读诊断。
- `qa/g2_deepseek_authorized.py`、`qa/g2_deepseek_diagnostic.py`：QA 客户端和生产 API 隔离执行/调用上限/脱敏计量脚本；没有执行真实用户数据。**复核旧证据无需再次拨真实收费请求；当前28次硬上限已尽。**
- `real-deepseek-manifest.json`：报告、QA 脚本及各轮证据的 SHA256/字节数和累计独立核对统计。固定协议安全负例另见 `local-api-report.md`、`local-api-suite.json` 和 `local-api-native-atomic-fee.json`。
