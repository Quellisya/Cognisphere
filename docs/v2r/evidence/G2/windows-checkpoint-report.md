# G2 R02 Windows 检查点修复与真实负控

## 原始阻断及可确认根因

G2 R02 真实浏览器在跨域正式批次确认、依赖撤选后，点击「暂停此提案」收到 HTTP409 `local-state`「无法保存变更检查点或权限」；原 R02 保留且不签过。原浏览器临时目录在测试退出后清理，旧错误被统一捕获，没有保存实际 WinError，故不能直接声明其唯一系统 errno。

独立实际 Windows CPU HTTP 复现使用同名默认 sandbox 临时目录、相同 `02-cross-domain/settings/approval-checkpoints` 布局、真实两个已确认批次，再次不施加任何人工故障执行首个暂停，实际得到完全相同的 HTTP409，旧业务前像不变。独立追踪真实 `Path.replace` 返回 **WinError 3 / errno 2 FileNotFoundError**，已写好的同目录 stage 路径 233 字符、真实 stage 存在；64 字符实例键组成的 checkpoint 目标地址 **260 字符**，真实目标原本不存在。Windows 未启用对这类调用的长路径支持，目标达到 MAX_PATH；绝非凭猜测将 R02 归咎于权限策略、前端、或锁。原证 `windows-checkpoint-original-natural.json` 与 `.errors.jsonl`。特别说明，R02 原现场未保留 errno，本报告的根因证据来自独立同点、无故障注入的真实复现。

## 最小生产修复

- `c3_changes.py` 共享状态 JSON 路径只在 Windows 文件系统操作时转换为绝对 extended-length path（本地 `\\?\`、UNC `\\?\UNC\`）；同一实际目录/文件名、原实例 key、业务身份、权限与备份隔离都不改变。读取、存在检查、同目录暂存与原子替换一致，不把真正不存在的状态误判成截断路径。Linux 文件路径不变。
- 仅 WinError 5/32/33 进行最多五次同路径同权限操作尝试（20/50/100/200ms 间隔，合计 370ms），Windows 临时 share handle 可自动恢复；其他错误立即按原 409 拒绝。持续失败不会移除旧 checkpoint，不会让异常清理盖过受控 409，原模型权限不放宽。
- C4 `domain-checkpoints`、C5 `analysis-checkpoints` 共用该 helper；C6 SQLite journal 的存在检查和真实打开用同一扩展路径，防长路径造成历史虚假缺失。C3/C4 暂停或恢复预览持久失败回滚内存版本，C6 统一任务入口对 C3/C4 同样如此；C5 在首次 durable save 失败时不启动协调线程、不产生 ghost task、不复活新建子 scope。正在运行的 C5 若无法保存暂停检查点，明确停止并 invalidated、撤销子 scope，不把它显示为可恢复的已确认暂停，也不因回滚而重新放行迟到请求。

## 实际 Windows API 正负控

| 证据 | 实际验证 |
|---|---|
| `windows-checkpoint-fixed-complete.json` + `.errors.jsonl` | 真实长度260路径，6次正常生产暂停，原业务前像不变。通过 Windows `CreateFileW` 故意不共享删除，触发真实 WinError5/errno13 的目标替换失败：短暂持有的文件句柄释放后同次请求重试成功；持久锁返回409、旧 checkpoint 原始字节/旧版本不变、无 stage 残余，释放后同一候选版本可重新明确暂停。实际进程重启保留8个同ID/版本的 paused 候选，旧确认拒409、重新预览生成下一版本而非提交。 |
| `windows-checkpoint-shared.json` | C4真实暂停路径258、C5实际260状态文件、C6真实journal同会话/同身份；实际重启C4保留暂停版本、C5老授权失效但保留候选原始依据指针、C6仍读出相同会话。C6另外在SQLite真实原路径297字符实际建立和重启成功。 |
| `windows-checkpoint-shared-locks.json` | 最终回归包含上面共享路径以及真实Windows永久锁：C4直接与C6统一任务入口均409、旧身份版本/文件字节不变，不显示假暂停；C5启动保存失败409，旧任务集合/文件字节不变，0模型dispatch，释放后同实际明确预览可成功启动；C5正在合成本地真实调用时暂停失败，409、状态 invalidated、禁止迟到工具后继、业务不变。 |

测试使用真实生产 API、真实独立服务器进程和 Win32 文件句柄，不抛出伪造 Python OSError。`qa/g2_checkpoint_windows.py` 的 instrumentation 仅捕捉真实文件操作异常及路径长度，不改变真实调用；`qa/g2_checkpoint_shared_windows.py` 的 C5 使用合成原生协议 loopback，不计费且不接触用户数据。原 R02、旧长路径失败及锁错误应保留。首次修复验证的全部业务断言完成后，CPython3.10 默认 unprefixed `TemporaryDirectory.cleanup()` 还因新建长文件返回 WinError145（目录不空）；原 `windows-checkpoint-fixed.errors.jsonl` 保留，已安全清理确切隔离目录。随后 QA 专用 checked extended cleanup 实际成功、exit 0。此变更不替代实际生产长路径修复。

## 回归与验收范围

受影响 C3/C4/C5/C6 的独立固定协议 API 回归日志见 `windows-checkpoint-regression/`。G2 的真实 DeepSeek 报告和使用量证据未替换，业务协议未变、没有重新拨真实收费模型。这里是后端和实际 OS 修复，不替代 R03 浏览器最终复验或最终视觉验收、不提交推送。
