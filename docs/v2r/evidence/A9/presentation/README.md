# A9 隔离文明工作台：中文操作、回归与演出

这是 #121 的可运行面板模块，只负责界面与证据呈现。它没有存储 API、联网、学业授权或写入权限；唯一写入口是运行器传入的 `onIntent(id)`，只接受当前可执行的合成样板指令。没有从界面状态反推或生成任何学习分数、贡献、奖励、完工状态。真实浏览器取证由 A9 runtime 串行运行，本文的 Node 测试不代替实机/G0。

## 接入

`mountPresentation({root, onIntent, focusPlot, focusCore?})`，从 `presentation.mjs` 导入；HTML 以同源 `../presentation/presentation.css` 加载样式。返回 `{render,readUI,dispose}`；`render(view)` 消费运行器来自 Growth / Economy 的治理投影。读取回放状态用 `readUI()`，不要把它当账本。

- 状态：`view.growth` 给出地块、真实授权工程、canonical 知识、三个独立指标和目标条件；`view.economy` 给出统一余额/能量/用途/星系来源/DP/LDP 及回执；`view.comparison` 给出正式 fixture 回执；不在面板硬编码这些业务数值。
- 操作：`view.available` 按 `group` 展开独立实验，`enabled===true` 才有效。危险的假数据写入不是界面能力。显示 `lastAction` 的真实结果和拒绝原因。
- 回归由 `view.recovery.items` 提供实际完工清单及稳定来源；没有条目时不虚构完成。待抽查以独立警示显示，不把固定施工脚手架或经过时间写成完工百分比。
- 演出由 `view.ceremony.items[]` 提供 `{id,outcome,changed,plotId,knowledgeId,label,sourceRef,contributionId,evidenceId?}`。只有通过且实际变化的项进入镜头队列；失败、未覆盖、尚待核验或无变化项留在回溯清单。用户选择播放或重播才编排镜头；取消计时、返回、跳过、重播、逐项查看依据均是页面本地显示态，不调用 `onIntent`。支持减少动态偏好。可选 `focusCore` 用于真实核心镜头；没有时只回到认知核心汇总，不以城市地标冒充认知核心。
- 刷新重开由运行器对隔离样板存档进行读回和按已授权事实结算；面板的显隐、选中、跳过、回放进度不写存档或学习记录。损坏/权限故障会显示运行器的只读警示，不替换原文件。任何步的证据来源仅作安全文本显示，不自动当外链打开。

## 复检入口

`runtime/index.html?scope=buildings`、`?scope=offline`、`?scope=ledger` 是三个互不覆盖的合成场景。用真实指针点击：先在侧栏滚动至目标控件再点击；不要调用 session 方法代替点击。后台验收：同一 Chrome 原生分辨率、独立浏览器配置记录前后事实；当前侧栏显示的数据亦可从运行器只读描述对照。

| 对照 | 点击入口 | 必核结果 |
| --- | --- | --- |
| 双样板五期 | `build.ai` / `build.generic`；先 `build.recommend`、`build.plan`，随后收录、独立核验、20 秒施工、有效复习和本域实践 | 推荐及改级不收录、不核验；相同地块 ID/坐标五期，对照真实发展。目标逐条件显示当前值/最低条件，和掌握、实践、成熟独立。 |
| 真离线与反例 | 独立 `offline` scope 点击 `three.offline`，实际离开页面足够施工期，再打开同网址 | 仅已授权工程完工，未核验待建、待抽查仍保持；`recovery-trace` 显示源回执，`recovery-skip` 不改存档。不许让仍打开的常规页面代跑离线。重开两次不重奖。 |
| 环境时间分离 | 施工前后只切换运行器的环境时段下拉，与实际模拟墙钟快进操作分开 | 仅画面光照/天气和独立环境时间改变；同一项目授权、核验、资产和施工时钟不因环境预设修改。 |
| 部分通过、复苏与演出 | `sleep.prepare` → `time.long` → `sleep.batch`；开启回归与演出并依次播放、跳过、重播、退出、回溯 | 真通过两项分别复苏，邻居仅短暂回应，失败/未覆盖均留记录且镜头不访问。播放前后回执数、既有建设、余额不因展示变动。 |
| 资源及纠错 | `economy.compare`、周贡献及周结，买一次样式后两地应用、一个实体跨地移动及排除重复摆放、独立纠错及恢复 | 同样能量不同耗尽时间总产出相同，跨星系样式复用非重扣，实体保留单一真实位置；确认纠错有效阶段可回落但历史外观和已有资源保留。 |
| 损坏与隔离 | 只在全新测试配置放入孤立 A9 键的损坏串，另有禁止访问的虚拟正式工作区哨兵 | 面板显示不可写提示，保持坏串及哨兵完全一致；另一 A9 scope 可正常运行。不可向真实账户放入损坏数据。 |

真实数据的操作入口：`button[data-intent="<id>"]`。五个栏目用 `button[data-presentation-tab="<plots|goals|core|playback|evidence>"]`，单条依据通过 `button[data-presentation-action="..."][data-item-id="..."]`。展示按钮：`recovery-open`、`recovery-trace`、`recovery-skip`、`ceremony-play`、`ceremony-skip`、`ceremony-replay`、`ceremony-exit`、`ceremony-trace`。状态承载 `[data-plot-id][data-phase]`、`[data-project-status]`、`[data-field-value]`、`[data-target-met]`、`[data-ceremony-state]`、`[data-recovery-open]`、`[data-receipt-ok]`。关闭栏目不会虚构记录；回到证据面板可定位实际标识、结果和来源。

## 可重复的 CPU 回归

从仓库根执行：

 ```powershell
node --test docs/v2r/evidence/A9/presentation/test-presentation.mjs docs/v2r/evidence/A9/presentation/test-session-presentation.mjs
 ```

套件一用窄 DOM 模型及实际 Growth / Economy 投影，验证事件不篡改业务输入、队列取消、减少动态、五阶段、证据/错误纯文本、待抽查和只读回放。套件二直接调用真实可复用隔离会话管理器，使用有限内存存储与注入的墙钟，覆盖双样板施工、重开负控、损坏原样保留、部分核验及跳过重播的存档字节不变。这是函数和状态回归，不是 3D 浏览器实拍或最终验收。
