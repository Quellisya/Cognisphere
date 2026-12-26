# S10 CLI 外接任务：R01 实际技术集成验收

**结论：技术集成候选通过；不关闭 #129/#125/#126/#128/#124，不改变原 40 个里程碑 30/40。真实外部 CLI 用户账户尚未验收。**

- E2 基线 cb836f3eae2ab4e8928df5013eeed2b939d6a039；外接 host aa2ec372cf8201cbce359748f34f6713c0967e10、单输入窗 UI ae5de5851a9bea1ede9e162573fe4f9cbf6950c1、Windows 回执并发修复仅 4cb285041e6e11f7956821c8ee9da664cf02cf2d 中两文件；Python 3.10 锁定二进制的流式 SHA256 兼容修正。
- 固定独立候选 manifest: f2ef118a9b92e472caa47716acf2864c058d487685e1e49247965932b56b42b6。独立复核 309 生产输入、135 dist 资源字节一致，原 GLB 保持；41/41 host、19/19 UI、严格 TSC、Vite 均通过。E3 尚在并行开发，未进入本候选。
- 实际 HTTP 通过：默认无 trusted providers，不假装可调用；只在隔离合成 fixture 注入可信子进程，用真实 MCP、原生 S10 transport 独立 grant、同一持久 G3 图、C4 原有审批；无需内置 API key。真实受限 Codex/Claude fixture 均有结构化任务回执；真实人工选点预览、撤权、过期拒绝、原有证据/掌握/奖励保持。外接真实用户账户/API 费用为零。
- 独立 Chrome 桌面 1366 与窄屏 390 的默认不可用状态与内置回退通过；后续可信合成场景真实单输入提交、实际状态回执、同一图 v1→v2、选点预览/启用审批候选后撤销、TTL 过期被拒，0 外部请求/0 页面错误。浏览器第一次错误是定位器期望折叠面板内目标可见，保留原失败 JSON/录像；聚焦重跑 PASS，没有生产源码改动。
- 当前产品实际发现仅能报告 Codex metadata unavailable / Claude wrapper unsupported；安装或签名发现不等于可执行，既没有已证实宿主隔离/网络 ACL，也没有调用用户外部 CLI 私人账户。默认保持不可用，内置 AI 可继续。后续需在用户确认下由可信部署配置固定官方可执行文件摘要、隔离 Windows AppContainer 与专用账号配置、允许的网络/MCP范围和模型名单；然后用限定任务真实探测，不复制已有私密 profile，不伪造费用/使用量，不允许 MCP 直接确认写入。详见 docs/v2r/S10_CLI_AGENT.md。
- 实际结果：r01-independent-api-rerun2/cli-independent-api-result.json、r01-independent-browser/cli-independent-browser-result.json、r01-independent-browser-focused/cli-independent-browser-result.json；保留初次失败与全部合成录像、热记录、源文件 SHA。后续 #125 E3/E4/G4 独立评估不在此签收。
