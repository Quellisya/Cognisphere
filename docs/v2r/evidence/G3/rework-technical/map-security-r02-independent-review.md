# G3 R02 独立全局拓展图实际 API 安全复验（非用户签收）

**结果：通过，16/16 新独立负控，原 Codex map API 及 C3/C4/C5 相关实际回归均通过。** 主候选 final R02 `frontend/dist/index.html` SHA256 `2b7a91ff469a890b6942ca9964d24de1d31a14e28c18102c4eab4fdbc1b61f72`；技术清单 `candidate-r02.json` SHA256 `8a35604ca7322cda791cdfd4369dc1476122b381216e94decad6a6793971e565`，测试前后均相同。本独立脚本额外逐项核对14个直接生产/运行时依赖的摘要，起讫完全一致。CPU窗口独占，首两次预检6.2%/4.9%，GPU52°C/0%；未打开浏览器或GPU，不使用真实用户数据、真实密钥或付费模型。

## 独立真实入口覆盖

1. PASS — actual six-kind graph, two-call fee preflight, native+follow-up, no business writes.
2. PASS — non-focused old node metadata overwrite denied.
3. PASS — new or changed edge to unselected old endpoint denied.
4. PASS — duplicate normalized node denied.
5. PASS — same symmetric edge duplicate with contradictory content denied.
6. PASS — unchanged old echo no version change; identical symmetric edge deduplicated.
7. PASS — supported→unsupported old preview rejected before provider call.
8. PASS — native loss while actual first call in flight: no follow-up, late result invalidated.
9. PASS — user cancelled actual in-flight task, late result not merged and no second call.
10. PASS — actual permission withdrawal blocks old/fresh denied graph and late second call; restored scope reads saved version.
11. PASS — removed actual galaxy invalidates old map scope and preview, zero model calls.
12. PASS — deterministic formal/primary note ID previous and after-preview real independent tasks prevent pending-only import.
13. PASS — actual C4/D4 historic stable plot whose synthetic Markdown was temporarily absent cannot be recreated.
14. PASS — active target lifecycle + selective real C4 pending import + same-key idempotence; no knowledge grade/relationship writes.
15. PASS — online dummy no-consent map preview refused without provider traffic.
16. PASS — real service restart retained verified graph and personal receipt, old merge task rejected without calls.

实际测试通过原生产 localhost HTTP 服务、新合成个人工作区和真实 native tool-call 协议完成。新安全脚本共22次合成本地协议（5 probe、10 expand、7 follow），另外4次合成真实核验协议（两个ask/answer）。已知合成单次计费3分仅模拟预算；两次需6分，只有3分拒绝且不外发。真实外部付费调用0。恶意模型输出不建立正式个人知识、关系、成绩或奖励；测试中故意真实核验未建稳定ID仅为合成负控，map导入被拒且历史证据不改；C4真实选中候选只产生一个stage0待建地块，未选不写，回执重复无副作用。旧源丢失通过可逆移动隔离合成Markdown模拟，测试后恢复该原文。真实C4/D4历史及实际数据库/原文快照保留，无直接制造DB数据。

## 相关既有回归（全串行）

- 原 Codex `qa/g3_map_api.py`：PASS，实际图扩展、暂停恢复、重启、短TTL、CAS和C4原审批等。
- `qa/c3_approval_api.py`：7/7。
- `qa/c4_domain_api.py`：5/5。
- `qa/c5_core_api.py`：8/8。

原始新测试首轮8.422秒，无失败；相关回归皆首轮通过。原始合成数据/本机日志保留在 receipt 的 retainedSyntheticRoot，仅本机测试目录。所有实际CPU/API窗口已释放；最终浏览器验收由独立QA执行。8190独立候选未启动，8180未改/未停，旧链接不作R02验收。此报告不签G3、不声称真人/真实外部模型效果、最终3D美术或后续E阶段完成。

## 原始证据 SHA256

- `map-security-r02-run01.json` — `f4df8d61e23b52723f650d8d64e0c763b94c84a43d824dd4a210860338c613de`
- `map-r02-regression-c3_approval_api.log` — `9b58779d2a8c08a2bad17df609afe213a983c07558449e4229f1f4623d2d862b`
- `map-r02-regression-c4_domain_api.log` — `ffa1246f31adab6c965217883d9a8f9ff186f68584cdb1f6b4b9d23c01a6d78b`
- `map-r02-regression-c5_core_api.log` — `467aff67644b974c3f7ffa0016f4be423fd84f0f2aeecfbdfcd93ee05271c458`
- `map-r02-regression-g3_map_api.log` — `1367adbec0c827d052d100bcdb8469b0769edb64fa11c6ff76a2bb0ca91d6d87`
