# G2 R08 三项边界操作实机补测

**技术结果：同一冻结候选的三个补测均通过，Chrome 实际运行退出 0。仍等待独立复核和用户亲验，不等于 G2 已签，也不启动 D 阶段。**

## 固定版本与实测范围

- 本机候选 `0b4fc758c3bdcc8b3ba89aa3d690199d1a9ea6c8`，R07 原始证据的 291 项源和 112 项构建文件在运行前后逐项 SHA256 一致。只新增两个 QA 入口，无生产源码改动、无重编译。现有 R07 四段不重复运行。
- 实际 Chrome 159 / Intel UHD ANGLE D3D11，1366×768；三个独立的临时合成测试工作区场景，共 438 次可信输入/464 条 UI 事件，629 条 loopback HTTP 响应。16 次合成本机模型 HTTP 调用（J11 3、AT07 7、J02 6），0 外部请求、0 页面错误、0 付费调用。此前真实 DeepSeek 专项不重复。
- [启动前双次只读负载](supplement-r08-attempt04/thermal-preflight.json)：本地 09:06:53/09:07:26，CPU 9.1%/10.2%，NVIDIA 53℃/54℃、GPU 0%/0%。隔 33.2 秒。实际过程 76 次独立 NVIDIA 安全采样，53–56℃，未触发 78℃预停；这不代表 Intel 温度或性能评级。Chrome 与独占测试后端均已退出。

## 三项断言

| 项 | 实际结果 | 原始图证 |
|---|---|---|
| J11：A 的请求在飞期间直接开 B，再释放迟到回应 | 同时悬挂真实浏览器原生调用和独立 TCP 控制调用。经真实界面打开 B，HTTP 200，工作区 ID 和配置身份均隔离。相对首请求：B 活跃 484ms，687ms 才释放两份正常原生回包；没有点击取消。旧浏览器 fetch 因换页自然中止，持续连接的另一路由生产端返回 409。B 不能读 A 的旧范围（403）和会话（404），用 A 的过期路径返回 409。A/B 业务、会话、原文、草稿各自完整快照前后相同，未注册迟到候选、未出现后续工具调用。 | [时序/回执](supplement-r08-attempt04/j11/j11-switch-late-result.json) · [B 先打开](supplement-r08-attempt04/j11/actual-J11-B-activated-before-releasing-A.png) · [B 原草稿保留](supplement-r08-attempt04/j11/actual-J11-B-late-A-hidden-own-draft-intact.png) · [录像](supplement-r08-attempt04/videos/j11-01-actual-silent.mp4) |
| AT07：第九章首次成功后再次独立投入同一原生输入 | 真实收录“进程”原笔记，保留合成历史学习（阶段 1）、原版本，并用实际移动预览/确认接口固定地块 1300/-190。先取消独立预览且零写，再显式确认仅新增第九章并排除拓展；重新授权后发一个全新原生提案，两轮原生首请求字节 SHA 相同，提案 ID、原生 callId 和提交 changeId 都独立。再次确认只复用同一知识/笔记/地块 ID，新增 0，旧笔记、位置、历史与奖励不变；只更新候选与提交记录两张表。另测旧 requestKey 重放，不把它算成独立请求。 | [只确认新章节](supplement-r08-attempt04/at07/actual-AT07-first-confirm-only-selected-new-chapter.png) · [独立重复复用](supplement-r08-attempt04/at07/actual-AT07-independent-repeat-same-chapter-reuse.png) · [录像](supplement-r08-attempt04/videos/at07-02-actual-silent.mp4) |
| J02：先输入，再 GUI 配置、测试、超时、显式重试 | 未配置的记录会话先键入，发送禁用，原草稿落本地且零 dispatch。GUI 保存合成在线密钥不回显，未授权诊断不可点击，保留草稿；转本机模型，连接真超时 15.078 秒、明确再点成功；原生工具单独验证，只发固定协议而不传原文/草稿。回到同一会话保存首轮，下一聊天真实后端读超时 30.078 秒（HTTP 502），原历史和草稿保持、无自动重试。手点重试才成功新增唯一一轮，正式知识和原笔记不变。 | [未配置先写](supplement-r08-attempt04/j02/actual-J02-unconfigured-draft-not-sent.png) · [超时保留草稿](supplement-r08-attempt04/j02/actual-J02-chat-deadline-retains-existing-conversation-and-draft.png) · [同一会话显式重试](supplement-r08-attempt04/j02/actual-J02-user-retry-after-timeout-two-real-history-turns.png) · [录像](supplement-r08-attempt04/videos/j02-03-actual-silent.mp4) |

## 验证产物

- [运行 JSON](supplement-r08-attempt04/g2-browser-result.json) SHA256 `e77f181d3388eaa91c7e8feec065bd971c82b01b018aff3c7e865e9f460ae147`；[真实浏览器可信输入事件](supplement-r08-attempt04/trusted-browser-events.jsonl)；[脱敏网络路径](supplement-r08-attempt04/browser.log)。
- [文件清单](supplement-r08-attempt04/SHA256SUMS.txt) 35 个非清单文件、32,939,929 B，逐字节重算吻合；清单 SHA256 `8056f6e84c897d485694a660c9a41d7186e4797ee651fc191d4ea6426c5fa719`。
- [录像验证](supplement-r08-attempt04/video-encoding-verified.json)：三段原始 CDP 共 225 个实采 JPEG；每帧哈希实查。静音 MP4 合计 1,100 呈现帧、73.333 秒，15fps。计时等待期间保留原画面，仅按实际帧时间重现，无合成画面或插入截图。三段均实际解码通过。
- 保留 [尝试 1](supplement-r08-attempt01)、[尝试 2](supplement-r08-attempt02)、[尝试 3](supplement-r08-attempt03) 的失败镜头、报告和哈希：分别是 QA 落下显式 Skill 选择器、试点正当禁用的发送按钮、首次把已导航的 CDP 响应 body 当作仍可读并且误以带标点的中文整句应为一个索引 token。AT07 在尝试 2 和 3 已实际通过，但全组未通过。第 4 次只修 QA 取证；没有绕过产品防护、修改生产源码，或将失败倒填为通过。

结合既存 R07、当地 API 回归与原独立真实模型专项，此处只补齐三个具体缺口。用户亲验、最终签收和阶段状态由负责人决定。

