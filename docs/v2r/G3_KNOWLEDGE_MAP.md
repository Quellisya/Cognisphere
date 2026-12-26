# G3 知识拓展网络后端交接

本分支仅交付个人工作区的候选图服务。G3 等待主 Agent 集成与创造者验收。前置 #100、#101 在 GitHub 原生 blocked_by 中均已关闭。

## 调用顺序

沿用本地会话 Origin 和 X-Session。下表省略所有请求都要传的 path。M 为 /api/v2/knowledge-map。POST 默认传 JSON，graphs 的两个方法都传查询参数。浏览器同源 GET 缺少 Origin 时用 POST。

|操作|请求|返回与约束|
|---|---|---|
|读取|GET 或 POST M/graphs?path=…&scopeId=…|Graph[]，只读当前工作区、完全相同星系集合的图。需要有效父范围，重启后重新建范围。|
|外发预览|POST M/preview，传 scopeId、goal、version、focus、maxInputChars、maxOutputTokens、timeoutSeconds|首次 version=0、focus=[]。后续传图版本和 1–10 个焦点节点 ID。可选 maxFeeCents、allowPaid（默认 false）、skillId/skillVersion（默认 builtin:analysis v1）。返回 C5 previewToken、graphId、prompt、分支、服务与预算。此步不调用模型。|
|启动和查询|POST /api/v2/analysis/start 传 previewToken，GET /api/v2/analysis/tasks/{id}?path=…|用户确认外发后才启动。一次拓展含一个分支、两次调用。使用状态、usage、branches 和 version，图候选不放入 C5 items。|
|暂停与恢复|POST /api/v2/journal/tasks/analysis/{id}/pause 或 /resume|传 journal 任务 version。恢复需要同一目标、焦点、图版本和星系集合的新父范围、新 previewToken。已发出的请求可能消耗预算。|
|保存建议|POST M/merge，传 taskId、version（ready 的 C5 任务版本）|返回 Graph。相同任务重试返回当前图，过时任务 409。未合并结果不跨重启恢复。|
|选择导入|POST M/import-preview，传 scopeId、graphId、version（图版本）、selected（1–100 个节点 ID）、planetId|必须已有范围内行星和当前 C3 scope-grant 的 domain 授权。返回 C4 预览。个人库同名冲突拒绝整批，请撤选后重新预览。|
|撤选|POST /api/v2/domain/preview，传 proposalId、expectedVersion、selected|保留 galaxy、planet 和仍选中的节点 ID。全部撤选用 /api/v2/domain/{proposalId}/cancel 传 version。改目标或改内容须从图重新选择。|
|确认|POST /api/v2/domain/{proposalId}/confirm，传 version、requestKey|明确确认预览后才建待核验占位和 pending 地块。C4 的地块投影照常存在，不写图中语义关系、成绩或奖励。初始有效期 300 秒，撤选不续期。按 C4 回执幂等。|

## DTO 与存储

- Graph 含 id、goal、galaxyIds、version、nodes、edges、history。节点和边都有 id、taskId、version、modelSuggested=true、source、reason、uncertainty。来源是模型声明，未经独立核验。节点有 title。边有 sourceId、targetId、kind。包含从整体到部分，先修从基础到后续，应用从概念到用途，类比与对比无向。
- history 每条含 version、taskId、model、skillId、skillVersion、focus、at（Unix 秒）、changes（当次变化的完整节点或边）。重复内容只记任务，不升版。Pydantic 返回模型见 knowledge_map.py。
- 本机服务数据目录 knowledge-maps 下按实例隔离，原子替换 JSON。稳定 ID 由实例、星系集合、规范化目标和标题派生。仅做精确规范化去重，同名异义需在标题加限定词，未做同义消歧。未接入跨设备备份。现有服务进程内锁串行合并，未验证多进程共享目录。
- 只发送目标、选中焦点标题及 C5 任务和 Skill 指令，不读取个人原文作为模型证据。生成覆盖面与引文可靠性需人工检查。禁止发送的范围拒绝预览。工作区或策略失效、图版本冲突、撤权和过期均须重新预览。不要自动重试付费调用。

## 本地证据

在指定隔离工作树执行 python -B -X utf8 qa/g3_map_api.py。测试沿用 B1 回环服务，需 frontend/dist/index.html，本次仅复制本仓库静态入口供启动检查，无 UI 构建或验收。初始路由未实现时返回 405。修复前审查发现外发策略、过时任务、同名投影、断开分支、零计数回执与重复升版风险，已收紧检查。

合成 CSAPP 目标、六节点五类边、七节点增量、预算不足、暂停后重新授权恢复、相同结果不升版、并发合并和确认、过时版本、撤权、改写目标、两项撤选一项、重启、同名重复导入、跨范围隔离、禁发均通过。短时限单独服务将 C3 TTL 置为两秒，过期确认和修改均被拒绝。C3/C4/C5/C6 原回环脚本通过。未使用线上 API，未验证真实模型、个人资料、前端或创造者验收。

文档检查记录：当前稀疏检出排除了 docs/v2r/evidence，直接执行报 A1 missing evidence。独立临时目录初次缺原始决策文件、随后缺术语表；复制当前 docs 和 GLOSSARY.md，并从基线 git archive 展开原证据后，未修改的 check.py 通过（40 tickets, 44 edges, 27 passed）。


## 主 Agent 集成补充（G3 仍待重新验收）

原独立 Codex 后端提交 `80092334961b29d6223018effbd9c72fe09c8045` 及其文件原始哈希已保留。合入后范围安全复核新增：当前实际未归档星系和原生工具能力在预览、外发与迟返核对；同焦点增量只允许真新节点/当前焦点，旧未选节点和边的完全相同回显无写入，冲突或新边越范围拒绝；六种候选关系（包含、先修、应用、类比、对比、相关）独立。导入前与 C4 提交守卫核对当前/历史的精确 noteId、formal knowledgeId、原址和已核验证据；不能把原知识恢复成新待建，也不覆盖旧历史。已知两次模型费用总额高于用户预算时预览拒绝，不开始第一笔请求。

同一个目标与完全相同的授权星系集合定义持久拓展图身份。空星系范围用于概念探索，不得自动迁移到后来创建的另一星系；如需导入，应明确在实际目标范围进行新的拓展。图本身模型候选、没有个人正式边或奖励；仅显式选择/授权/预览/C4 确认的真实节点进入个人待建。浏览器同源读取用 POST query 并带现有 X-Session。

同进程可通过既有C5/C6受控暂停、新scope明确恢复；已合并拓展图保存后可重启重新授权读取。未合并的原始模型候选及外发目标正文不会自动保存进历史任务账本；重启后原未合并候选不能冒充已恢复。用户可以重新明确授权生成，旧非私密任务回执与已保存图不丢失，不自动付费/重试。
