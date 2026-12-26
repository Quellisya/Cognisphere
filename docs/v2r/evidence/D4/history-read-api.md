# D4 · 历史原址读取权限补充复核

C2 `library.policy_for` 的 read/send 控制 AI/资料使用资格；现有 owner-local 手工原文入口可查看本人笔记，本补丁不改变该入口。正式/待核关系导航另有 D3 真实双端可读过滤。D4 历史原址是独立跨域访问能力，保有用户的旧分类理由、旧目标以及当前知识位置，不能因为某条历史曾经合法而绕过当前撤权。

公开 history 和 navigation 对实际旧原址域、历史目标域、当前目标域以及原文所有现时共享归属按现时 read 策略取严。任一拒绝时不返回完整历史行，显式历史入口仅提供匿名 `restrictedPortCount`。不返回原址ID/理由/变更ID/原文ID/知识及地块ID/旧或新目的地指针；真实旧ID不再出现在可授权导航快照。持久历史表、原址物理保留、普通本地原文均未删除或改写；内部环境安全检查仍考虑所有历史港口。

## 实际隔离 API 4/4
- 实际 A→B→C 跨三域迁移后撤回中转 B 读取权限：2条历史均隐藏，仅匿名计数；按各原址分别请求历史也只返回匿名数。校验独立敏感 reason、historyId、changeId、noteId、knowledgeId、plotId、toPlanetId 全部不出现。实际 `/api/v2/surface/navigation` 的 migrationPorts 空，旧ID不能作为历史导航候选；当前个人原文仍可通过正常手动接口读取，与原内容完全一致。业务 SQLite dump 和 Markdown 未改。
- 真实后端停服重启后，原撤权仍生效，历史和普通原文/正式数据未改变。
- 重新授权 B 后原记录完整返回；再独立撤回 A 原址、C 现目标，每次均隐藏全部历史，再授权后完全同ID、理由、位置；无正式写。
- 实际按 D1 预览确认归档及永久删除已非主归属的 A 行星；历史记录 sourceGone 为真，已不存在的原址不再进入可访问导航，原文仍存在且未改。

重现 `python -B -X utf8 qa/d4_history_read_api.py --output <new file>`，实际项目依赖 Python 环境。本记录是后端真实权限撤回/重启子门，不签 UI/全场景。

回执 [history-read-api-receipt.json](history-read-api-receipt.json) SHA256 df132658ab347e6aa5e0c2bae735d3302bdd129a7b390ce7f2b5cf92456a63b6。
