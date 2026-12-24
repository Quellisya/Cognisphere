# A2 · 空白宇宙、机械向导与隔离提案

这是 G0 前的本地证据界面，不是产品发布或真实 AI 工具调用。入口从 A2 统一运行时打开。只载入同包 ES 模块；挂载时加入同目录 `guide.css`（若宿主未加入），不需要模型、外部网络、麦克风或产品服务。初始空白个人宇宙的正式星系、恒星、星球、知识、关系计数全为 0。认知核心与向导是宿主场景实体，不算正式星体。

## 交给运行时的接口

```js
import { mountGuide } from '../guide/guide.mjs';

const guide = mountGuide({
  root: document.querySelector('#guide-panel'),
  trigger: '#guide-toggle',
  getScope: () => ({workspace:'personal', level:'overview'}),
  onChange(snapshot, {reason}) {
    // 拿 snapshot.guide.appearance 绑定 A7 实体/全息/图标。
  },
  onCreate(receipt) {
    // changed 且首次确认才调用；仅对 created 中的 planet 实例化几何。
    // receipt.domain 携带 id/name/galaxy/parentId/starId/seed/mode；A7 负责几何。
  },
  onLocate({id, kind, workspace}) {
    // 只执行运行时定位，不写图。
  }
});
```

- 星图默认全屏；挂载不会打开向导。运行时的认知核心建议入口调用 `open('suggestions')`，向导文字 `open('dialogue')`，手动创建 `open('manual')`。关闭面板与取消提案不同；关闭不丢草稿或待审范围。跳过引导关闭面板且保护空图。
- `update({workspace,level,selectionId,selectionLabel,focused})` 同步上下文。`workspace:'personal'` 为初始空图；`sample` 为明确选择的 A10 测试图副本，不与个人图混用。阅读、考试、冷启动笔记视图由 `level:'reading'|'exam'|'cold-note'` 或 `setFocused(true)` 标记。
- `inspect()` 返回拷贝：scope、图修订和计数、完整隔离提案与建议、时效、原始来源、回执、向导 ID/形态/草稿/权限、`panelOpen`、`activeView`、`bubble`。默认存内存；若宿主显式提供兼容 `storage`，只用 `cognisphere.v2r.a2.guide.v1:<workspace>`，不可用时保留内存且不覆写无效记录。
- `offerSuggestion({domain, galaxy?, seed?, source})` 只在隔离空间投递可审查记录，不建立任何图对象、不打开面板。建议来源带 `kind,label,eventId,version,input,note`。专注中仍写入建议区，但无气泡、不抢焦点、不弹面板；退出专注不会补弹。同一旧依据被暂缓、忽略、过期或失效后不重新弹。 `invalidateBasis({eventId,version,reason})` 按精确来源事件及版本，将尚未应用的建议标成「依据失效」，不改既有图或已应用历史。
- 每个工作区只有一位向导；实体 `solid`、全息 `hologram`、图标 `icon` 只改表现。三态保留 ID、对话、草稿、作用域及全部权限。外观真机验证需要运行时接入 A7，面板按钮本身不冒充三维证据。

## 可亲自复现

1. 空白个人宇宙打开「机械向导」，查看「离线模拟」。打出 `我想了解注意力机制` 并发送；只出现说明，修订仍为 0。输入含“创建”疑问、引用或否定时也不创建提案。定位只找当前隔离图中唯一匹配。
2. 发送 `创建机器学习星球`。先阅读「新增」「候选」和来源；**仅确认**才建立人工智能星系、它的唯一一颗管理恒星、机器学习星球。四条知识仅是候选，核心建议区另存回顾记录。取消整次提案时图完全不变；从「认知核心 · 建议区」的「打开提案」找回同一提案，看到新版本。旧版本不能批准。
3. 在同一宇宙发送 `创建机器学习星球并收录我选的知识`，已有层级显示「复用」。只勾「线性回归」不勾「决策树」，确认后新增前者且仍是未核验，后者保留为候选。若只勾两者间关系却不勾任一必要端，整份确认失败且不落库。不选必要新上层同样拒绝。
4. 从真实创建入口选择「创建星球」，输入任意新领域（例：`高山冰川`；所属 `地球科学`；种子 `701`）。从输入到提案的领域、上层和种子保持一致；只有明确确认才向运行时吐出新的 A7 几何描述。输入为空或种子不在 0 至 4294967295 内不写图。重复确认不重建，原有对象稳定 ID 不变。
5. 差异样板在「已有星图」复用机器学习时，把「与数学星系的潜在前置」标为权限锁定、按钮不可勾选。没有假造两端授权，不读取另一个星系的库，也不写生产图。
6. 切实体/全息/图标，记录展示同一向导身份和草稿。打开笔记/考试保持安静，在专注时另外投递一条测试建议；退出打开认知核心，条目仍在。点击「查看依据」观察精确来源；「暂缓」「忽略」「已过期」「依据失效」各自独立，旧建议不能绕过审阅审批。

## 自动化定位

| 动作 | 选择器或稳定标识 |
| --- | --- |
| 宿主容器・触发 | `#guide-panel` ・ `#guide-toggle`（统一运行时提供） |
| 面板・收起・跳过 | `#a2-guide-view` ・ `#a2-guide-close` ・ `#a2-guide-skip` |
| 输入・模式・发送 | `#a2-guide-text` ・ `#a2-guide-intent` ・ `#a2-guide-send` |
| 手动创建 | `#a2-guide-manual` ・ `#a2-guide-domain` ・ `#a2-guide-galaxy` ・ `#a2-guide-seed` ・ `#a2-guide-preview-create` |
| 形态 | `#a2-guide-form-solid` ・ `#a2-guide-form-hologram` ・ `#a2-guide-form-icon` |
| 提案与版本 | `#a2-guide-proposal[data-proposal-id][data-proposal-version]` |
| 选择与锁定 | `input[data-guide-check="<id>"]` ・ `[data-guide-item="<id>"][data-guide-kind]` |
| 取消、确认、回执 | `#a2-guide-cancel` ・ `#a2-guide-confirm` ・ `[data-guide-receipt][data-guide-revision]` |
| 稳定第一星 | 星系 `A2-galaxy-n14j47`、管理恒星 `A2-star-1vnnmq`、星球 `A2-planet-718cz4` |
| 稳定候选 | 线性回归 `A2-knowledge-1nsk13n`、决策树 `A2-knowledge-1tsrg57` |
| 建议及动作 | `#a2-guide-suggestions` ・ `[data-guide-suggestion-id][data-guide-status]` ・ `[data-guide-suggestion][data-guide-action="review"]`（另有 source/defer/ignore/resume） |
| 气泡与非交互来源 | `#a2-guide-bubble` ・ `#a2-guide-dismiss-bubble` ・ `[data-guide-basis-id]` |

## 验证与边界

从仓库根运行 `node --test docs/v2r/evidence/A2/guide/test-guide.mjs docs/v2r/evidence/A2/guide/test-dom.mjs`。13 个状态用例覆盖空图、对话与意图、首次明确写入、取消与旧版本、只选候选、依赖与旧基线、未知领域种子、跨域和个人/样板隔离、三形态保存、阅读静默、建议状态、重复与本地存储失败、存储中错误内容。另外 2 个 CPU DOM 事件用例覆盖实际模块的可见控件、焦点、取消重开、回执、未知种子和静默建议，不模拟布局或绘制。测试结果不代表统一入口录屏、正式业务可用或 G0 通过。

取舍依据见 `docs/v2r/G0.md`、`AI_SYSTEM.md`、`PRODUCT_SPEC.md`、`INTERACTION_SPEC.md`、旅程讨论 JR31–32/36–37/44–47/54–60/90、`docs/v2r/evidence/A1/report.md`（真实首击与普通对话）及 `docs/v2r/evidence/A7/guide/`（向导三态）。

