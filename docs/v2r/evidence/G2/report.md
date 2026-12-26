# G2 #97 多轮协作与权限验收

**G2 通过。** C1–C6 前置通过。R07 固定响应实机组合与 R08 三项边界补验均已独立复核，已授权的真实 DeepSeek 专项已完成。创造者于 2026-12-26 明确签收 G2，按依赖启动 D1。正式进度 **23/40**。[创造者签收及 #124 中期硬条件](owner.md)

## 候选、构建与授权

|记录|实测范围及原证|
|---|---|
|签收归档基线|`6623504d9f48e1eba1f0b0563dc2f538a8f1c12b`。R07 生产候选起自 `62c48eb2d2f571882f3f124a1e3131df3ee1ffad` 并包含灰候选层修复。R08 QA 基线 `0b4fc758c3bdcc8b3ba89aa3d690199d1a9ea6c8` 沿用同生产构建。独审比对 291 项源和 112 项构建文件逐项 SHA256 一致。构建 `index.html` SHA256 `05cbe943ea542bed6e40c811c0e99f8878298269dd4fff9a50ca18720b56c35a`。[R07 构建与结果](browser-run/g2-browser-result.json) · [R08 构建与结果](supplement-r08-attempt04/g2-browser-result.json)|
|可运行入口|仓库内 [隔离手验启动器](../../../../qa/g2_manual_start.cmd) 使用 `127.0.0.1:8170`，默认离线。合成工作区的范围与启动方式见 [手验入口](MANUAL-CREATOR-TEST.md)。[R07 实机脚本](../../../../qa/g2_browser.py) · [R08 实机脚本](../../../../qa/g2_supplement_browser.py)|
|R07 固定协议实机|Windows Chrome 159.0.8154.113、Intel UHD ANGLE D3D11、1366×768 与 390×844。四段均完成，进程退出 0。1676 可信 UI 事件、1928 条回环 HTTP、61 次本地合成模型调用、外部请求及页面错误各 0。保留 129 张实际截图与 8 段连续静音录屏。[实机报告及录像](browser-report.md) · [独立复核](review.md)|
|R08 同构建补验|同浏览器及 Intel UHD，1366×768。J11、AT07、J02 在 attempt04 实际通过，出口为 0，438 可信 UI 事件、629 条回环 HTTP、16 次本地合成模型调用、外部请求、页面错误及付费调用各 0。三个场景均有连续静音录屏。[补验报告及录像](supplement-r08-report.md) · [独立复核](supplement-r08-review.md)|
|固定 CPU 与真实模型|14 个固定协议脚本退出 0，真实进程故障、后端原子提交、费用和范围负控可追溯。另按已授权范围向 DeepSeek 官方 API 发出 28 次真实 `deepseek-flash` 请求，数据全为隔离合成，实际 HTTP 及 token 用量留档，保守费用估算 ¥0.148676。真实模型专项已停止。[固定 CPU](local-api-report.md) · [真实模型](real-deepseek-report.md) · [脱敏清单](real-deepseek-manifest.json)|

## 场景与反例

工单的 Q/R、联合旅程及工具合同见 [需求矩阵 #97](../../REQUIREMENTS_MATRIX.md) 和 [旅程验收](../../ACCEPTANCE.md)。下表索引实际操作、预期边界及原始记录。

|验收|实际操作与结果|
|---|---|
|J02|先输入草稿再在真实界面配置模型。未配置时保留草稿、零分派。配置后连接与聊天分别真实超时 15.078 秒和 30.078 秒，旧会话、原历史及草稿保留。显式点击重试后同会话只新增一轮，正式知识及笔记保持。[原证与录像](supplement-r08-report.md)|
|J03–04、JR97|实际普通交流、普通建星、显式建域及多轮修改第二项。普通交流零 AI 笔记写入，普通建星零新增知识或边。撤选和取消预览时零业务写，批准仅提交所选依赖闭包一次。明确发起后，AI 笔记独立进入待整理区，标记来源，确认归属沿用同一笔记 ID，掌握记录保持。[R07 课程与协作](browser-report.md)|
|J07、AT06、AT08|实际从注意力进入多层关系和原始证据，保留同名歧义及灰候选语义。选择矩阵乘法，忽略位置编码，原同源证据、笔记与地块身份保持，类比仍为候选。两条独立模型分支并发；局部超时、预算拒绝、取消和撤权均守住回执与写入边界。[R07 候选与星图](browser-report.md) · [固定 API](local-api-report.md)|
|J10、AT09、AT10|浏览器实测跨域审批、同键重放、冲突重审和暂停重启。前后事务中断、永久锁与长路径负控保持原子提交，重启恢复同任务或回执，旧许可拒绝后续写入。[R07 独审](review.md) · [Windows 专项](windows-checkpoint-report.md)|
|J11|固定 API 及 C3 原浏览器证据复核安全撤销、后加笔记和依赖关系保护。R08 在 A 保持两路请求在飞时，用实际选择器进入 B，再释放旧响应；浏览器分支随导航中止，保持联网的旧 A 请求被服务端拒绝为 409。B 拒绝旧范围及会话，两个工作区的业务、草稿和会话快照保持，候选登记及后继调用均为 0。[R07 独审](review.md) · [切换时序与回执](supplement-r08-attempt04/j11/j11-switch-late-result.json) · [实际录像](supplement-r08-attempt04/videos/j11-01-actual-silent.mp4)|
|J12、JR96|固定工作区及原始 C2 证据核对严格本地、授权来源和更换提供商重新批准。外发原文片段或记忆前须显式确认，拒绝时零模型分派。真实独立恢复副本仅恢复业务数据，应用重新配置、默认离线并要求新授权。同实例重启保留自己的状态。[R07 独审](review.md) · [固定 API](local-api-report.md)|
|J16、AT04|在获准真实模型中复测同名澄清、选择性建域、依赖歧义、合法原生后继及取消、错误类比和缺源保护。实际缺源为后端 403、零分派。原生工具回执与后继调用相符，错误类比未进入正式关系，真实模型前轮故障与拒绝单独留档。[真实模型报告](real-deepseek-report.md) · [R07 独审](review.md)|
|AT01–02、AT05、AT07|私有 Skill 版本、结构化声明及同域权限由固定 API 验证。实机自然短指令发现后须显式加载，获准前零模型调用，与明确 `@Skill` 一致受限。R08 首次确认新增第九章后用相同输入发起全新的原生提案，二次确认新增业务实体为 0，复用同知识、笔记和地块 ID，学习和奖励保持。[R07 独审](review.md) · [R08 独立增量复验](supplement-r08-review.md)|
|R31–35|实机区分已批准记忆、历史原文与待审建议，覆盖允许记录及排除会话。固定 API 与重启复验核对手动及周期分层清理、索引和原文删除、未选长期记忆及知识成果保留。仅数据恢复与切换工作区均守住原授权边界。[R07 记忆与重启证据](browser-report.md) · [固定 API](local-api-report.md)|

## 视觉、原证与后续门禁

- R07 在同候选复检按需 3D、真实轻量工作台与阅读、稳定六族类型合同、三类星系、认知核心、四层轨道和向导三态。实测灰候选层可稳定恢复同 ID。普通对话区存在特定滚动位置遮挡，R07 独审保留了观察，创造者将遮挡纳入 D1/D2 实际整改及 G3 否决条件。[R07 独审](review.md) · [#124 中期反馈](https://github.com/Quellisya/Cognisphere/issues/124#issuecomment-8081575935)
- 原始日志分别保存在 [R07](browser-run/browser.log) 与 [R08 attempt04](supplement-r08-attempt04/browser.log)，入口及校验和见 [browser.log.ref](browser.log.ref)。录像入口见 [browser-replay.mp4.ref](browser-replay.mp4.ref)，原始录屏帧和校验见 [R07](browser-run/video-encoding-verified.json) 与 [R08](supplement-r08-attempt04/video-encoding-verified.json)。原始失败、预检退出和真实模型受控拒绝按原报告及清单保留。[历史交接](HANDOFF.md) · [R07 清单](BROWSER-SHA256SUMS.txt) · [R08 清单](supplement-r08-attempt04/SHA256SUMS.txt)
- #124 的四项反馈由实际中期工单承接，持续验收 AI 遮挡、核心成长指引、V1/A3 工作台和青穹三态。D 阶段实测多类型行星、自然生态及城镇，E 阶段实测成长与资源演出。F3/G5 负责最终候选复验和放行。[签收及中期条件](owner.md) · [分阶段制作路线](../G1/visual-production-roadmap.md)
