# #129 · E1 独立接口契约 v2

主 Agent 在可信服务端持有 Runner、会话与领域服务。无需公开新路由。禁止直接反序列化客户端参数创建授权、传入程序路径或运行器。GitHub 原生 blocked_by 为空，正文依赖 #126、#128 均未关闭。本分支仅供独审集成。

- #126 通过 Session(template, launches, tools, expires, concurrency, authorize) 封装用户明确授权。authorize(task) 每次复核工作区、实例、范围、模型、Skill、敏感材料和请求内容，变更即拒绝。预算单位为 CLI 启动与 MCP 调用，不推断供应商请求数。有限费用或 token 硬上限无法保证时拒绝。
- #128 注入 DomainTools(context, domains, maps)。context(task) 在现有锁内校验活动实例和权限，提供 (root, db)。仅允许已授权摘要进入本地 MCP。正式变更由 UI 展示本地完整回执、选项与冲突，明确批准后主服务重新校验授权、版本与幂等键，沿用 C4 confirm 和现有撤销。没有外部 commit 工具。
- AgentRunner 的 start/inspect/events/pause/resume/cancel 均由可信宿主按会话持有。外部 CLI 仅接触随机端口的单任务 MCP。主程序须提供隔离执行环境，探测与执行均默认关闭。#125/#127 正式评分与复习保留原入口。

## 集成与故障边界

1. 仅可信本机设置选择已验证来源的官方原生可执行文件绝对路径。禁止接受网页/模型传入路径。只接受 codex 或 claude（Windows 为 .exe），不执行 cmd、shell、npm 或第三方包装器。文件名校验不能证明发布者身份。capabilities 仅查询版本、帮助、认证状态和 Codex 功能表，结果只含诊断与版本。probe_passed 不保证账户有剩余额度、特定模型能使用工具或实际网络可用。
2. 用户选定账户、模型、允许的输入和作用域。TaskEnvelope.model_json_schema() 为 v2 合同。instance 用 C3 identity，grantId / grantRevision 绑定 #126 授权，parentScopeId / parentScopeRevision 分别绑定实际根 scope 和 C3 changeRevision。子 scope 只读，完整归属星系列表必须是获准范围的子集。每次外发的 intent 由宿主按 requestId 核准，默认不转发标题。会话 authorize 必须可重复调用、线程安全、快速返回布尔值，校验有效期、活动配置、任务、工作区和输入，不得把模型输入当授权。只给当前任务所需 tools。Session.revoke() 立即阻断后续请求，运行中每 50 毫秒复核。已发送的请求仍可能计费。
3. 构造 CodexCliRunner 或 ClaudeCodeCliRunner，传入 executable、session、DomainTools 实例和 PinnedProcess(executable, sha256, profile, WindowsAppContainer(sid))。使用 Windows SECURITY_CAPABILITIES 创建独立容器子进程。要求服务端与子进程的 AppContainer SID 不同，挂起时核对子进程真实令牌，失败即终止。宿主负责预置受限容器、独立已登录配置目录、受保护的官方二进制及可信摘要、文件 ACL 和网络白名单。需要宿主保证 CLI 无权访问服务端目录。启动前锁定并校验 PE，挂起进程加入 Job 后再恢复。停止或退出时终止进程树。未部署容器、摘要不符或 POSIX 生产执行均拒绝。程序不复制登录凭据，不继承用户 HOME、API key 或 PATH。
4. start(task) 返回 taskId。events(taskId, cursor) 从上次游标之后读，inspect 返回最近事件、剩余额度和本机详情。仅向授权的本机用户展示详情，严禁回灌 CLI。pause/cancel 终止进程树，待终态再操作。resume(taskId, cursor) 消耗一次新启动额度，从相同意图重新请求，保留过去回执，不恢复旧 CLI 上下文。进程重启丢弃会话和内存候选，先通过 history 查询原始回执，未决操作需核对，不能自动重新执行。外部不能自批写入。撤权或取消后宿主必须关闭批准入口，未批准草案按 C4 生命周期处理。
5. 对已有内置向导保持兼容，由主 Agent 提供原生 Runner 接线和用户主动回退选择。未改 server、Guide、App、数据库或共享进度。显式授权必须包含 allowUnknownBilling=true，否则拒绝。当前适配仅支持 CLI 启动数、工具次数、并发及期限硬限制。用量来自终态 usage 或 total_cost_usd，缺项未知，不保证订阅抵扣。对硬费用和 token 上限返回 unsupported_hard_limit。

## C4 接入顺序

主 Agent 构造共享 DomainTools 实例后，在初始化时显式安装一次 `domains.c5_guard = tools.guard_with(domains.c5_guard)`，把非 CLI 提案原样交回现有 C5 检查。CLI 调用仅在内存暂存 C4 原生预览。receipts 含 proposal 的任务成功后，可信宿主以 `runner.activate(taskId, proposalId, version)` 核对本次有效回执并登记 C4。未登记的预览不能确认。登记不等于确认。图选择、提案内容、范围、授权失效后均拒绝旧确认。用户调整选择应重新生成预览。宿主持有同一实例直到审批结束，重启不恢复旧权利。

## 能力与重启边界

- installed 表示选定路径有文件，version 来自经过隔离校验的版本命令，login 来自独立状态命令。isolation 表示实际令牌、二进制及受控启动检查通过。streamFlags / mcpFlags 只表示 CLI 声明了参数。仅当前适配器在对应版本、模型完成真实 MCP 回执及终态后记录 mcp_observed，其他情况 stream / mcp 为未知。quota 和 subscriptionUsage 保持未知。
- 宿主传入可选 CandidateGraphs 实现接通持久地图。load 按绑定和图 ID 查询，publish 在既有授权锁下比较版本再保存候选。未接入时仅暂存内存候选。C4/C5 仍是审批和正式数据来源。审批同时复核任务、请求、实例、授权版本、父范围、图版本、选点摘要、目标与草案内容。
- 本机服务状态目录 cli-receipts-v1 仅存不可变的请求占位、工具摘要、真实 ID、用量和提交引用。禁止将该目录暴露给 CLI。工具标识由实例、任务、请求、工具与规范化入参决定，不以 JSON-RPC id 代替。续跑命中同一次提案时重新校验后重放，重复读取重新核对当前可见内容。未完成占位在 history 中标记 unresolved。暂停时仍在执行的工具会阻止续跑并报告 pending_tool。有效迟返只暂存，需续跑重新校验，取消或超时的迟返不能进入审批。重启后拒绝重复 taskId 或 requestId，不重新计费，不从历史回执恢复审批权限。
- 宿主收到 C4 原生确认结果后调用 `runner.record_commit(taskId, result)`，写入前核对 C4 已提交状态。已有回执按提案和版本去重。若在 C4 成功与回调之间崩溃，宿主可在重建 Runner 后凭匹配的授权绑定和 C4 原幂等回执调用 record_commit 补录，禁止由 CLI 重新确认。history 只允许匹配原授权绑定的本机受信入口读取。新授权跨进程查历史须由宿主在原服务核验，不能伪造旧 scope。

## 工具与验收

MCP 通过每次执行独立的 127.0.0.1 端口和一次性任务 bearer 凭证访问。仅 POST /mcp，拒绝浏览器 Origin，使用 JSON 响应。线上的工具名把点替换成下划线。tools/list 输出 cli_domain.SCHEMAS 与 cli_mcp.OUTPUTS。禁止把服务端日志、原始请求、命令行、环境或原始流保存进回执。

| goal | 必须实际成功的工具 | 结果 |
| --- | --- | --- |
| query | knowledge.query | 分页可分享知识 ID 和版本 |
| expand | knowledge.query → knowledge.expand | knowledge_map.extend 六类候选图、来源、不确定性、版本与焦点。仅当前任务内存缓存 |
| draft | universe.list → universe.draft.create | C4 native 草案、依赖、未收录关系与冲突 |
| preview | proposal.preview | 同任务预览或选择候选进入 C4，主机也可用原 task 和当前授权调用 |
| evidence | learning.evidence.verify | G3 指定地块的真实核验任务和差额，只读 |

加固前的本机非计费探测发现 Codex 0.180.0-alpha.5.1 已登录，帮助列出所需结构化流和 MCP 配置。Claude 仅发现第三方 cmd 包装器，官方程序版本、登录和能力未知。加固后未配置可信 AppContainer，未做账号 live smoke。协议夹具通过真实子进程、HTTP MCP 和隔离的产品工作区执行，模型决策与 CLI 输出由夹具提供。CNN 生成完整预览，单独用 C4 确认和重放，CSAPP 生成候选图并仅选一个节点预览。不能据此放行 G4。E3/E4 真评分、主线 UI、跨平台隔离与发行仍待复验。

参考 [Codex 非交互执行](https://developers.openai.com/codex/noninteractive/)、[Codex MCP](https://developers.openai.com/codex/mcp/)、[Claude Code CLI](https://code.claude.com/docs/en/cli-reference)、[Claude MCP](https://code.claude.com/docs/en/mcp)、[MCP 传输](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports)。

## 独立进度与复现记录

基线 871ad34，dot/s10-cli-agent。E1 专项交主 Agent 独审，#126/#128 正文依赖仍开放，不更新共享里程碑或关闭工单。#129 仅为部分交付。

- 通过 Python 3.14 隔离环境安装 requirements.txt 与 httpx 后运行 `python -W ignore -m unittest discover`，39 项通过，含本专项 31 项。另运行 compileall 与 git diff --check。测试不提供生产授权。
- Codex 协议夹具实际发起 knowledge.query 和 knowledge.expand，返回 CSAPP、缓存、包含边和版本 1。用户勾选时，若原任务获准 proposal.preview，宿主调用 `runner.preview_selection(taskId, graphId, version, selected, planetId)`，只消耗一次工具预算，返回一个已选节点的 C4 预览。Claude 夹具通过 universe.list 和 universe.draft.create 产出 CNN 方案。正式确认和重复请求在另一隔离用例中走 C4，新增 2 个 pending 地块，候选关系未正式化。
- 负控包含无登录、未知能力、缺参数、越界工作区、伪造回执、非法 shell、非法写入、超额、超时、非零退出、撤销、迟返、并发及旧图拒绝。独审后已把所有 CLI 探测移入隔离接口，并将登记延后至成功回执核验。Windows Job 实测终止运行中和主进程已退出的孙进程，另测二进制变化、Job 分配失败、同参重放、暂停恢复、跨范围共享引用、重启读取和重复确认。未实测生产容器部署、现场账号调用或跨平台兼容。
- 当前稀疏检出排除 docs/v2r/evidence，直接执行 `python docs/v2r/check.py` 报 A1 missing evidence。在本工作树内临时副本中补入 Git 原始证据文件和被引用的媒体，未修改检查器，复核得到 40 tickets、44 edges、28 passed。


## Takeover checkpoint: shared map publication

The CLI tool `knowledge.expand` stages a candidate under the current task lineage only. It does not write to the durable map itself. `Runner.publish_graph(taskId, graphId, version)` is a trusted host/UI action after the task completes, under live grant and parent-scope checks. It adopts the candidate into the existing `knowledge_map.Service.file(root)` using the same stable map identity (workspace instance, authorized galaxy IDs, normalized goal), current graph-version CAS, the existing graph schema and C3/C5 locks. Repeating the same adoption is idempotent. Competing stale adoption fails rather than replacing other changes. A subsequent CLI task can expand the persisted graph without retaining the earlier process, while a completed/cancelled or revoked task can no longer publish. Publication is distinct from selecting candidates for C4 confirmation and grants no mastery, score, formal relationship or reward.

The host must call `Runner.publish_graph` only in response to an authorized adoption action and never expose it in MCP. `DomainTools` requires the existing live workspace context and shared domain/map services; there is no independent CLI map store. CLI candidates are staged in memory until adoption; after restart, a fresh authorized task reads the shared published graph. Historical receipt references are not restored authority. Pending C4 previews and unpublished candidates are intentionally not reconstructed as confirmable actions from old receipts.

Windows receipt operations use bounded existing local-state retries for temporary share/access violations while preserving exclusive immutable publication. The pinned process layer still needs a separately provisioned dedicated, tested Windows AppContainer, isolated authentication profile, explicit filesystem and network policy, and verified real protocol smoke before exposing real CLI execution. No external subscription, account credentials, or paid model calls were used for this takeover. Offline subprocess protocol fixtures are not real Codex/Claude capability proof.

## Windows installation setup and deployment boundary

Trusted local discovery (`cli_host.Service.discover(path,refresh=False)`) reads system-registered OpenAI Store/MSIX package identity and Authenticode signature; Claude native executable is considered only with a valid Anthropic signature. PATH `.cmd` wrappers are not executed or trusted. `select_installation(path,provider,installation_id)` rechecks metadata and records an explicit workspace-scoped selection in memory. Selection alone does not authorize execution or login. A provider still needs a developer/operator-provisioned dedicated Windows AppContainer SID, separate user-authorized CLI authentication profile, pinned executable SHA256, verified private-file access boundary, loopback MCP/approved upstream network policy and a live user-authorized protocol smoke. Provisioning system permissions or signing in must be explicit; no user home/account profile copying. The host provider dictionary is set by trusted application deployment code, not HTTP. Until the secure runner is available, UI should display detected/unconfigured versus missing/unsupported-wrapper, and use the existing native Guide as fallback. A separately installed official Claude Code executable can be discovered after the user installs it; the existing ClawGod wrapper is untouched and is not treated as Claude Code.

On the development laptop the registered OpenAI.Codex Store package version 26.1218.6710.0 had a valid OpenAI OpCo LLC binary signature. Direct `codex.exe --version`, `exec --help`, `features list`, `mcp add --help` were run with a blank temporary environment and returned successfully; observed CLI version 0.180.0-alpha.5.1 and advertised restrictions/MCP flags. This is metadata and local help evidence only, not authentication, isolation proof or a real MCP call. No external model calls or credential reads. The PATH Claude command forwarded through a third-party wrapper, so it was not run.

S10 host reserves one explicit external task call against both existing task-grant and parent-scope call/input accounting. The output allowance is only conservative local reservation, not an externally enforceable token limit. A finite currency ceiling is rejected; external usage requires distinct explicit unknown-billing consent and an allowPaid task grant. The task grant revision advanced by reservation is bound for the whole run.

### Operator setup checklist (the program never performs login or changes OS permissions)

1. Select a discovered, verified native executable in the local UI. Codex Store package detection is supported; a PATH shell shim is not a trusted executable. Install official Claude Code via the vendor's supported installation method if its native executable is absent; this product does not modify or reuse ClawGod. Confirm the installed native binary's signature and version.
2. Provision a dedicated per-product CLI profile directory, not the existing user home or `~/.codex`/`~/.claude`. A trusted operator configures its ACL and dedicated Windows AppContainer SID with only necessary executable/profile/temp permissions. The profile's credential store is user-owned. For Codex, use the official interactive sign-in in that separate environment with `CODEX_HOME` pointing at the dedicated directory. For Claude Code, use its official sign-in in the separate environment with `CLAUDE_CONFIG_DIR` set to the dedicated profile. The user completes sign-in themselves; never copy existing tokens or pass API key material to Cognisphere. Do not run login from the application's background runner.
3. Configure the trusted native provider with that pinned executable's digest, dedicated profile, AppContainer and a chosen explicit model allowlist. Restrict networking to the task-local authenticated HTTP MCP endpoint and the necessary official upstream service. Validate the effective file access/loopback/network controls and process-tree termination in a disposable test before exposing CLI execution. Do not enable if containment cannot be demonstrated. A registered AppContainer SID by itself does not prove those policies.
4. The Codex command uses `exec --json --ephemeral --ignore-user-config --ignore-rules --sandbox read-only --skip-git-repo-check --no-subagents --web-search disabled --model …`, with `mcp_servers.sky.url` and `mcp_servers.sky.bearer_token_env_var`, disables shell/unified-exec/hooks/plugins/multi-agent/incremental-exec features, and receives user intent only over stdin. The current local version advertises these supported flags. Read-only is preferred rather than workspace-write: knowledge writes go through scoped MCP proposals and human C4 confirmation, not direct CLI filesystem writes. CLI argument controls supplement host isolation; they do not prove isolation by themselves.
5. Claude Code uses `-p --verbose --output-format stream-json`, `--no-session-persistence --tools "" --disable-slash-commands --setting-sources "" --permission-mode dontAsk --strict-mcp-config --mcp-config … --allowedTools mcp__sky__…`, with bearer substitution from the per-task environment. These flags must be probed against the installed official native version; they are not verified on the current machine. No arbitrary shell tools or inherited project configuration.
6. Perform a user-authorized, bounded real model tool-call smoke only after setup. Static help/version checks cannot establish actual MCP negotiation, authentication or effective sandboxing. The UI must distinguish `detected-unconfigured` / `isolation_required`, `probe_passed` (configured native CLI advertises support; can start authorized smoke), and `mcp_observed` (actual successful required tool receipt). Actual usage may be unknown; the user explicitly agrees to external subscription/fee conditions before a task. If verification or setup is unavailable, use the built-in agent instead.

The development test peer exercised actual subprocess HTTP MCP, real domain previews and the same S10 grant/map/C4 services without invoking paid models. It is not an external CLI account-capability certificate.

### Existing AI expansion graph discovery

Host expansion tasks now expose and require the read-only MCP tool `knowledge.graph.list` before `knowledge.expand`. It reads the real shared map, enforces the exact current root galaxy scope and live sharing policy, and provides stable graph ID/version and paged node IDs suitable as focus values. Goal/title metadata is omitted unless the task explicitly permits sharing titles; source, provenance text, evidence, reasoning and full private records never leave this tool. Out-of-scope and missing graph IDs share the same generic denial. The read does not publish, create plots, update rewards, or make formal relationships. The second-task offline MCP regression reads the first task's published graph, incrementally expands from its returned version/focus, and verifies stable IDs, preserved prior nodes and new shared version.

### CLI-only authorization without the built-in model

The trusted host exposes `authorize(Authorize)` separately from the native S10 grant creation route. It requires a configured/pinned provider reporting probe readiness, allowlisted model, explicit unknown external billing consent and permission to generate a domain preview (not to approve/commit). The request chooses one goal, explicit galaxy IDs, optionally selected existing note IDs (none by default), local reservation limits and expiry. A fresh transport-specific root scope and one-launch grant are issued atomically; no built-in API model or key is required. The returned scope/grant can be queried/revoked via the original S10 grant routes; the scope can be cancelled via the original Guide scope route. The provider/profile/policy/activation, model and goal are checked during execution and approval. Scope transport and grant transport must agree; native routes default strictly to native transport. Native grants, native material handoff/admission, and native child scopes cannot consume CLI-only scope/authorization. The same existing read-only shared-map display and explicit C4 human confirmation remain available. Selecting a detected but not securely provisioned installation cannot issue this grant. Output allowance is a local reservation only; external usage cannot be hard-capped and finite fee ceilings are not accepted.

The offline regression runs with the Guide profile in skip mode and no API key, drives the actual scoped CLI subprocess/MCP and existing shared G3 map through two independent tasks, tests native/cross-provider/model/goal confusion, parent cancellation, expired grant, profile replacement and revocation, and confirms exactly one selected knowledge plot manually as pending. Existing native task grant creation remains separate and functional.
