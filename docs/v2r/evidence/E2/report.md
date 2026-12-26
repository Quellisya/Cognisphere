# E2 技术验收报告（R01，#104）

结论：E2 通过，原 40 个里程碑正式 **30/40**。未签 G4、#124 或 #125–#129 完整 S10。该关口是学习成果评估辅助，不是课程内容平台。

- 可信外部资源元数据与当前真实知识点、目标、独立核验缺口和已确认前置关系做本地匹配。依据 [目录来源与章节](RESOURCE-CATALOG-EVIDENCE.md)，覆盖考试/CSAPP 与 TensorFlow 实践；未匹配明确空态，不伪造链接或学习完成。
- 实际隔离产品 HTTP [API 复验](r01-independent-api-rerun2/e2-independent-api-result.json)：真实 E1 目标、C3 依赖和核验；13 项筛选、资源与私人链接归属/版本/反馈、保护数据不变、重启状态一致。正式证据、掌握状态、分数、奖励不因查阅、收藏或链接检查而改变。
- 检查状态来自本机自有 HTTP 合成 peer 的 200/404/403/410 响应，分别记录真实状态与时刻，不进行公开网络可用性的虚假宣称。生产 checker [8 个 SSRF 负例](r01-independent-api-rerun2/checker-production-ssrf.json)在本地拒绝，包含回环、metadata、私网、IPv6 映射、鉴权 URL/私人 query 和 .local。
- 实际 Chrome [最终浏览器回执](r01-independent-browser-rerun/e2-independent-browser-result.json)：桌面 1366 与手机 390；同一真实成果评估内按需折叠资源、四类筛选、无 WebGL draw、无横向溢出、84 loopback responses、0 external attempts 与 0 page errors；原始截图与录像保留。
- R01 真正冻结 289 production / 135 runtime / 18 QA；strict tsc、7 受影响前端文件 24/24、Vite 通过，领域 10/10、目录匹配 10/10、独立 UI 6/6。最终仅 QA harness 两文件改动（真实目标类型/schema 更正及重复图形初始化修正），不改生产源/runtime；原始两轮 API 与第一轮浏览器失败保存，不冒签早期失败。初始冻结 [manifest](r01-candidate.json)，最终 [manifest](r01-final-candidate.json) SHA256 `f0ef5224e45fea650170cd458445917e290b45dea1b946d302677564cf28ad89`，原候选 ZIP 443/443 校验，最终 index `51faf0c640c76f1d513cd7f90366359277723e53a1f3b7ab8ccc389522c8bf62`。
- 没有读取用户真实资料、CLI 账户、付费模型或启动 8190；公共外部链接实际可用性仍由使用者主动检查。
