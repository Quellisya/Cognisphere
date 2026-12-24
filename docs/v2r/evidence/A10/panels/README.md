# A10 建筑详情与专注阅读

A10/工单 #122 的面板和合成笔记。全屏实时三维仍由 A10 运行器提供；这里没有场景截图、独立假路由或读写正式工作区的适配器。

- **首次拾取只聚焦：** 运行器命中已核验合成建筑后给面板 detail，读定义、一阶关联和笔记；不触发任何进入动作。必须点「进入独立知识空间」才 dispatch enterKnowledge。待复核、候选或未知状态的行不提供正式航道入口。
- **全息与阅读分开：** knowledge 只把真实三维选中的 holoNode 说明放在侧栏，主动点「专注阅读」才覆盖纯净读屏。小屏侧栏限制可见高度，未覆盖处继续由真实画布交互。纯读屏在面板内保留键盘焦点，未设计另一套场景。
- **两类笔记完全隔离：** 预置的人工合成个人示例与预置 AI 来源示例有不同 ID、版本、来源。AI 只读；不生成、改写或触发核验/贡献。个人编辑只在运行器显式允许的当前内存副本中。保存需预期版本匹配；已存原稿不随草稿或引用变化。一个原文一个 ID，矩阵笔记可在注意力入口作为同一记录查看。
- **真实来路：** 运行器的访问栈记录焦点、相机、投影、筛选与草稿详情。进入引用前，面板在有编辑器时先发 noteDraft，记录原文本/选区/编辑器滚动；notePosition 记录纯读屏滚动。真实返回时还原入口。冷链接仅按指定 ID 打开原文，失败明示，无相似笔记兜底；「前往所属建筑」和「今日工作台」为目的地，不是历史。没有伪返程。
- **仅切显示：** 视图与路线面板发出只读显示意图，实线正式航道、虚线自由跃迁、点划线编号学习路线，不靠颜色单独编码。聚焦提示与退出按钮不改建筑、布局、拓扑、记录或计分。真实叠加由 ../relations 渲染。
- 全部词句和链接仅作合成检验。无真实个人笔记、网络模型、键值持久化、上传、背景请求、外部字体或窗体提交。

## 运行接口

从 ../runtime 加载 `../panels/panels.css` 和 `mountPanels({root,dispatch})`，在真实场景或 UI 状态更新后调用 `panel.update(view)`。`mode` 可为 hidden / tools / detail / knowledge / reading / cold-note。View 其余字段：

| 字段 | 用途 |
| --- | --- |
| building | {id,title,definition,label,status,notes,relations} 构建详情。关系的可跳转状态仅 confirmed/approved/formal；输入来自真实合成图，不由面板发明。 |
| noteId, note | 指定稳定 ID 及实际查得且有权访问的 note；可没有 building（冷链接）。给了无效 ID 时禁止回退第一篇。 |
| editable, editing, draft | editable:true 仅可显式编辑个人；editing:true 或匹配 noteId 的 draft 可显示编辑器。draft 保存 value、selectionStart、selectionEnd、scrollTop、expectedVersion；保存或放弃后清空 draft。 |
| readerScrollTop, historyDepth | 导航帧的真实滚动位置、来路深度。冷链接强制无来路，goBuilding 仅在笔记有主归属且运行器允许时显示。 |
| holoNode | 实际全息选中 {id,title,description,noteId?}；不传则只示操作提示。 |
| projection, layerVisibility, focus, goals | map/tree/network/list；{formal,free,study}；临时 {id,title} 与目标列表。showTools 控制是否在当前面板呈现。 |
| canGoBuilding, canWorkbench, status | 可选动作能力及文本回执；内容均经 textContent 显示，非 HTML。 |

注：完整验收运行器在别处提供返回栈和显式边界；不要对当前面板自动绑全局键盘。运行器可先尝试 `panel.handleEscape()`，未处理再返回真实上层。`panel.inspect()` 不导出笔记内容或草稿；`editorState()` 仅内部 CPU/隔离验收可用。关闭入口或销毁后不留事件监听。

- 意图为 {type,...}：enterKnowledge {id}、selectRelation {id,targetId}、reading/openNote/editNote/discardDraft {noteId}、noteDraft/saveNote {noteId,value,selectionStart,selectionEnd,scrollTop,expectedVersion}、notePosition {noteId,scrollTop}、back、close、focusGoal {id}、exitFocus、toggleLayer {id,enabled}、projection {id}、goBuilding {id}、workbench。
- `createSyntheticNoteSession()` 提供 get、notesForBuilding、save 三种内存方法；与 `demoBuilding(id,session,relationships)` 共用 A9 `K-ATTN / K-MATMUL / K-TRANSFORMER / K-GENERIC`。对照站和主站引用同一笔记，不把建筑投影当作笔记身份。
- 稳定浏览器选择器：`[data-a10-action=enter-knowledge]`、`[data-a10-action=reading]`、`[data-a10-action=open-note][data-note-id='note.matrix.personal']`、`[data-a10-action=edit-note]`、`#a10-personal-editor`、`[data-a10-action=save-note]`、`[data-a10-action=back]`、`[data-a10-action=toggle-layer][data-layer-id=study]`。未展开「笔记」或「视图与路线」时用对应 details 的 summary。

## CPU 对照与浏览器操作

`node --test docs/v2r/evidence/A10/panels/test-panels.mjs`

测试包含 DOM 意图、真实 history.mjs 历史与原镜头、草稿选区和滚动返程、只读 AI、稳定笔记引用／权限边界、冷链接、图层与临时聚焦。窄 DOM 不是 GPU、原生浏览器或无辅助真人验收。A10 运行器安排 GPU 实测，面板线没有启动 GPU。

实操建议：从真实画布拾取注意力建筑，核对标题仍显示「建筑聚焦 · 仍在地表」和一阶关联；进入空间并选全息节点，点专注阅读，进入个人笔记编辑，在草稿未保存时点矩阵原文引用，回读后按返回／Esc 检查文本、选区、滚动与原投影，同一 AI 原稿不变。继续逐层返回原镜头。另用全新进程按 stable note ID 直接进入，核对没有伪造的来路，并对照不存在 ID。工具层切换编号路线不生成任何写入。记录仅为隔离样板，不代签 G0。
