# D2 / #99 R01 独立技术复核（非本人实现模块）

复核范围：队列、索引、建议生命周期/C3授权、浏览器用户入口及既有回归。作者自评的 d2_scanner.py、test_d2_scanner.py 不计为我的独立源码签收；这里只核对其他 QA 的真实证据。未执行新的全库、CPU重任务、浏览器、GPU或模型请求，未改生产代码。

## 冻结与证据对应

- 基线 D1 checkpoint 2582c5592f285bbfe8a7400d2aa9f8eb5441947e。独立重算 technical/candidate-build-r01.json 的非本人生产输入240份（3,116,634B）、实际dist 118份（7,624,220B），全部SHA256一致。三套最终实际证据 api-r01-attempt03、provenance-r01-attempt02、browser-r01-attempt03 的242份生产输入字典与118份dist字典均逐项等于同一冻结清单。不是只比报告中的文字结论。
- 最初QA script哈希中的三处变化是保留的失败后测试/初始化补证；各最终运行自身使用的维护API脚本、来源fixture、浏览器脚本与当前各自对应清单相符，最终browser清单13份D2 QA脚本与当前一致。旧未通过尝试没有被重新标为成功。
- 既有真实后端14条回归均exit=0（含C3、D1水文及 D2 suggestions API）；frontend真实独立构建日志、72 files / 244 tests passed。此为已有实际日志，不是我重新运行的结果。

## J08 / J09、JR93–94 / 97 证据

- API原始 workset：10,000唯一canonical IDs；同jobId中途暂停时256项已提交，冷重启后接续，共9,999 scanned、1 failed、0 skipped、0 pending，10000/10000对账；实际完整job从创建到完成约62.9秒（含暂停重启）。对外统计明确区分失败与未访问。另有独立96项后cancel，9904项未访问；不是假定取消成功。
- 201→9999有真实跨域稳定笔记引用，源修改后仅4个实际受影响项进入增量队列；数据库原文编辑差异仅明确用户请求产生的 note_operations/note_versions，巡检本身来源文件及正式业务数据不变。API-02 calendar 空表初始化失败保留，API-03 先通过真实GET /api/session初始化（无zone，无用户数据行、不产生事实学习），单独记录差异而非吞掉。
- 来源证据用真实 C3 关系 ID。A原始依据失效、10个衍生引用不能复活原证据；B只在实际支持条件X有效，Y待证、原关系pending。旧建议过期且清空原文元信息，旧C3审批409拒绝。最终来源QA的使用账本模型/在线/费用均0。完整来源表及原始版本指针由独立 provenance receipt验证。
- 可见交互：browser-attempt02 已在同一真实候选ID及revision下实际验证核心/向导/星图；星图返回相机误差0，青穹同一身份，实体/全息实际按需3D。该attempt末尾因原analogy两张空表首次初始化基线失败（保留）；attempt03单独补证先通过真实功能初始化无数据表，并实际复查核心/向导同ID、暂缓/恢复同ID且零正式写、390宽无横向溢出；152个loopback响应、未出现外发请求/页面错误。因独立隔离fixture，attempt03 ID不同于02；不可声称三入口都在03重新点击。合并的是同冻结版本下的互补真实证据。
- JR94 D1真实归档/迁移/删除及水文坐标回归未退化；JR97默认巡检不生成AI笔记、不写Markdown、不自动建立正式关系、学习/奖励。所有QA使用合成隔离工作区，非用户学习。

## 纠错项复核（只读源码及相应实际回执）

1. 已修具体关系证据版本缺口：Store._relation_stamp绑定同真实relationId、端点/类型、proofRevision；source revision/权限/源epoch再次验证。后端d2_suggestions_api日志明确“proof-only change expires old evidence-review even with identical source versions”。旧建议不会利用新C3预览绕过变更。
2. 已修业务提交后本地状态回执失败：C3真实提交回执先持久；approval_context只在正式已提交时可恢复本地SQLite ack异常，Store.refresh按真实instance/proposal查c3_commits并同步reviewed/changeId。对应API日志实测中断本地ack后同正式回执复原且幂等，无双写。普通C3回归仍通过。
3. 已统一调度tick锁归属：canonical_locks→self.lock→local，和worker提交锁顺序一致。C3建议确认 canonical→local写屏障→正式数据库事务；无证据声称对所有外部I/O故障穷尽验证。
4. 保守边界仍在：live_scope_revision包含全局结构/membership/chronicle单调epoch，发生与建议无关的结构性变更时，可能保守地使其他有效建议失效。当前普通原文单项编辑实测只重扫4项，不等于验证任意全域权限或结构调整均最小失效。建议后续按局部作用域单调epochs优化，不降低撤权/ABA安全；不将其伪称已完成。

## 结论

D2/#99 本轮核心技术门可独立 PASS，限上面明确的非本人模块、同一冻结版本和真实隔离证据；修复三项已验证，当前未发现必须阻止本次核心门的新增安全问题。并未签最终#124全艺术体验/真人创造者验收，不证明十万全索引、所有网络模型、全系统最终发布或超大异常密集场景。既有失败尝试仍保留。用户验收与后续D3等规格仍独立。
