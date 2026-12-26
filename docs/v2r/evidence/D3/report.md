# D3 #100 跨域关系、原始依据与待证航路 · R02 技术报告

**状态：** 2026-12-26 总架构授权内部技术通过（26/40）；与 D4 同一 R02 候选合并 checkpoint（27/40）。**G3 创造者人工验收与 #124 最终体验仍开放。**

## 产品路径与真实边界
- 真实阅读中的普通字面提及、明确稳定原文引用、D2 候选、正式/待证关系各自分离；原文链接回同一个 note ID，不复制知识或建立关系。候选回同建议 ID/revision，只有正式审批可成为真实正式关系。读权限或归档状态变化后重新核实，旧画面不应继续泄漏端点。
- 原有 C3 审批增加明确撤回/恢复同 proofId 与同关系 ID；检查来源版本、锚点、独立原始依据、结论/条件与访问权。最后一个独立依据失效后关系原身份保留为 pending，不进入正式推理或可航行集合。同源转引不增加独立票、同源和独立冲突分别显示。撤销只反转该次变更，不影响后续无关原文。
- 轨道/地表明确分层的正式方向、待证、临时自由跃迁、学习路线与候选；待证灰虚线不得冒充正式路线。真实导航重新授权，两端缺权时不泄漏已有 id/端点；第三证据域撤权时旧提案/回执/历史不显示其原文、标题、原始锚点或独有结论条件。

## 实际验证（同一 R02）
| 证据 | 实际结果 |
|---|---|
| [原关系/恢复 API](relation-core.md) | 真实隔离 loopback，撤回、原 ID 恢复、同源/独立冲突、重启/撤销、权限/原始锚点负控；13 个受影响回归套件均通过。 |
| [独立 API attempt02](api-r02-attempt02/d3-api-result.json) + [同隔离库补证 attempt03](api-r02-attempt03-supplement/d3-api-supplement-result.json) | 15/15 原始巡检，任一端 deny 拒绝；旧预览 409、重新授权仍须新审批；原证据 3 条独立记录和 10 条转引不混计。撤完原关系 pending，恢复原 X/Y 同 proofId 后 confirmed。后置错误断言失败保留；真实新巡检 16/16，同候选经再次忽略及真重启保持新 revision ignored；删除合成原文后实际404、有效推理消失、无公式或原文泄漏。 |
| [真浏览器](browser-r02-attempt01/d3-browser-result.json) | 1366×768，真实三族星球、真实 C4/C3/D2 业务，51 个可信操作、187 次 loopback、0 外部请求/页面错误。254 真实 native route 样本，正式到达同目标地块、真实返航位置误差 0。撤最后依据后真实 pending 独立层绘制、无正式航路，显式恢复同证据同关系 ID。 |
| [回归与构建](technical/candidate-build-d34-r02.json) | 213 模块严格构建、75 测试文件 257/257、13/13 真实受影响 API。实际 index SHA256 `459293f2a816fdcb2d1a95ba1142d6323ae4740e44d19749518bd51209011ae1`，249 生产输入与123 dist文件逐一匹配。 |

原始失败全部保留：[R01 前端旧 C5 两回归失败](technical/frontend-regression-d34-r01.log)（真实权限刷新时控件容器消失；R02 保留静态控制/挂载而不保留未重新授权的数据，旧测试不改，全部通过）、[D3 热准入失败](api-r02-attempt01/d3-api-result.json)（未执行）、[D3 attempt02 失败](api-r02-attempt02/d3-api-result.json)（误预期旧 ignored 在授权范围版本变化后仍有效；原日志保持 failed，attempt03 同库纠正证据）。[QA 脚本修订与原始字节](technical/candidate-r02-qa-script-revisions.json)与原生产构建均保留；不宣称同一次执行全过。

[独立 QA 报告](R02-INDEPENDENT-REVIEW.md) · [原始 SHA256](R02-INDEPENDENT-SHA256SUMS.txt) · [真实待证截图](actual-D3-pending-not-formal.png) · [真实录像原档](browser-r02-attempt01/videos/actual-reference-and-routes-01-raw-screencast.zip)。未使用真实外部模型或个人笔记，模型/费用为0，未授权写入为0。合成数据不能作为个人掌握/奖励，未重复 D1 全生态及全部移动窗口；最终 UI 美术和真实用户体验由 G3/#124 另验。
