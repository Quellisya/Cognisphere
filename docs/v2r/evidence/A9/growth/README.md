# A9｜独立施工与学习驱动模拟

仅验证 [#121 / G0.07](https://github.com/Quellisya/Cognisphere/issues/121) 的规则。所有数据和时间都是合成的，**不读写正式工作区、不联网、不开渲染、不代替 G0/G4**。原始口径见 [文明系统](../../../CIVILIZATION_SYSTEM.md)、[学习核验](../../../LEARNING_SYSTEM.md)、[联合访谈](../../../JOURNEY_REVIEW.md) JR31–35、JR48–53、JR83–89、JR92 及 [A4 同位成长示例](../../A4/growth/growth.md)。

## 可重放的同位证据

| 行为 | 权威结果 | 可见层 |
|---|---|---|
| 天体/地块天然存在，尚未收录 | 不计分母，不进入施工账 | Phase 0 自然 |
| 收录、浏览、建议等级或手动改级 | 仅收录改变核验分母；建议和手动选型只是外观计划 | Phase 1 待建 |
| 首次独立核验通过 | 同一规范知识的各投影在固定锚点解锁基础施工；一份合格证据最多一次贡献 | Phase 2 授权施工 |
| 授权施工完工并有后续复习 | 原址建筑投入运行；复习发展成熟细节，不制造实践设施 | Phase 3 主体与庭院 |
| 深度掌握、有效复习与当地独立实践均具备 | 主体最高等级封顶，实践设施和成熟细节各有独立依据 | Phase 4 完整街区 |

用于演示的 AI 锚点为 `P-ML-01|E17` / `K-ATTN`（东 225、南 −75 米），通用锚点为 `P-GENERIC-A9|E17` / `K-GENERIC`（东 254、南 −72 米）。通用和 AI 是相互隔离的逻辑星球模板；可在一张验收地图并排投影进行对照，不能将其身份混用。矩阵乘法 `K-MATMUL` 在两个星球共享掌握和复苏，`D-ML` 与 `D-GENERIC` 的应用设施分别核验。附属实验室是一座功能建筑，不增加知识分母；装饰不进入本模块。

三项指标分别提供正式掌握度（或待核验）、可追溯的实践积累/设施和有效复习成熟度。各指标不能互相替代，不计算合成目标分；`evaluateGrowthTarget` 仅检查事先约定的逐项门槛。汇总掌握以正式核验点按权重计算，候选不计覆盖，投影不复制任何知识记录。普通复习/观察/新一次常规尝试不把历史已确认的成绩覆盖为较低分；只有独立且定位到具体证据的评分纠错才能降低有效等级，已完成的实体、历史阶段及原评分版本仍可查询。无确证的休眠只是风险外观；直接有效复习可以恢复，同成果的其他实际通过项各自复苏，仅关联的休眠邻居短暂响应然后归静，不改掌握、最近通过时间或贡献。

## 模块与接线

```js
import {
  createGrowthState, getGrowthScenarios, projectGrowth, replayGrowth,
  reduceGrowth, serializeGrowth, restoreGrowth, traceGrowthEvidence
} from './growth.mjs';

const start = 1700000000000; // 测试用显式墙钟，不是星球环境时钟
const demo = getGrowthScenarios(start);
const before = replayGrowth(createGrowthState(start), demo.offline.before).state;
const reopened = restoreGrowth(serializeGrowth(before));
const done = reduceGrowth(reopened, demo.offline.reopen);
console.log(projectGrowth(done.state).plots);
console.log(done.effects); // 仅 attention 工地 completion，不再奖励
```

- `reduceGrowth(state, command) → { state, accepted, reason, effects, outcomes }` 纯计算，无浏览器存储依赖。所有指令含唯一 `id`、`type` 和单调不倒退的 `atMs` 毫秒墙钟；相同操作可重放，内容不同却复用同一 ID 明确拒绝。重复证据以系统提供的规范证据 ID 和知识项识别，重命名建筑、换投影或改动作类型不能重复成长。模拟调用只能向模拟循环执行，不能根据 AI 建议伪造生产核验。
- `projectGrowth(state, atMs)` 返回脱离源对象的 `plots / knowledge / projects / practiceProjects / contributions / coverage / history / targets`。已授权项目含 `authorizedAtMs`、`startsAtMs`、`finishAtMs`；预览 `stageProgress < 1` 不提交。渲染器只在到期时提交 `tick`，或真重开时显式 `mode:'reopen'`，不每帧写档。待抽查所有授权时间为空，只显示固定未完工状态。只有先前有授权的工序能离线完成；没有墙钟就不能从天气或昼夜推断施工。
- `serializeGrowth` 只生成此模拟命名空间的初始状态与已接受事件日志。恢复时重新验证并重放，不信任外部派生余额、施工阶段或伪造历史；失败由沙盒宿主报告，绝不改个人数据。同一离线交易已结算后，无论立刻刷新或等待都不会再次完成或发放。
- `getGrowthScenarios(start).phases.ai/generic` 各五份独立可重放命令列表，所有阶段共用一个固定地块与知识 ID。演出消费 `history` 和 `traceGrowthEvidence(state, evidenceId, knowledgeId?)`，**不**调用核验与奖励动作。跳过、退出和重播不得改变此源数据。
- 给 economy 的稳定回执 `type:'contribution'`、`contributionId/receiptId`、规范知识/证据、来源星系、来源位置、维度、模拟 DP；在有效贡献发生时发出，不从动画或完工再发。真实纠错只产生独立的 `contribution-correction`（包含原回执、独立纠错证据、修订量与发生时刻），不抹除原回执。收到账、兑换和分段计速由独立 economy 模块处理。

### 可用指令的专属字段

| 操作 | 除 id/type/atMs 外的字段 |
|---|---|
| collect | knowledgeId |
| recommend / planTier | knowledgeId，重要性/已确认关联/目标贴合三值分别 `importance/relationshipCount/goalAlignment`，或直接选择 `tier` standard / specialized / landmark |
| verify | knowledgeId, independent:true, evidenceId, sourceRef, score(0–100)，可选 outcome |
| review | knowledgeId, independent:true, evidenceId, sourceRef |
| practice | knowledgeId, domainId, projectId, evidenceId, sourceRef, independent（通过/失败必须为 true），可选 outcome/version |
| selfAssess | knowledgeId, projectId, trusted:true, score，可选 siteId；仅首次正式核验后可开待抽查增量 |
| spotCheck | knowledgeId, projectId, independent:true, evidenceId, sourceRef, score，只对指定待抽查项目决定 |
| correct | knowledgeId, targetEvidenceId, evidenceId（纠错证据）, independent:true, sourceRef, correctedScore（可置 null 撤销该条依据） |
| verifyBatch | items（仅 verify/review/practice 子项），可选共用 sourceRef；保留通过、失败、待补、未覆盖和重复，不重复记奖 |
| tick | mode（online/reopen），只接显式模拟墙钟；天气、行星时钟、倍速字段直接拒绝 |

演示数字：独立通过例门槛 60，主体等级例区间从 60/80/100 起；基础、扩建、实践安装分别 15/18/14 秒，休眠 60 秒，邻居响应 4.5 秒；这些都只是让验收可重复的参数。实际筛选规则、评分权重、真实区间、复习频率、信任或经济系数不采用这些演示数字。人工验收、真实浏览器重开、GPU 和完整城市表现由 A9 整体验收记录复核。

## 本地 CPU 验证

从仓库根运行：

```powershell
node --test docs/v2r/evidence/A9/growth/test-growth.mjs
```

不需安装包或运行浏览器。覆盖双模板五阶段、待建/施工/待抽查离线对照、证据归属、错误抽查、项目投影、目标约束、休眠复苏、纠错保留与账目、重复操作、命名空间和不可越权的天气输入。

