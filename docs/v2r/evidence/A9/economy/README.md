# A9｜隔离模拟经济与可复算的文明账目

范围：[#121](https://github.com/Quellisya/Cognisphere/issues/121) 的 JR31–35、JR83–89、JR92 资源支线，以及 JR65 确证误评的边界。这个模块不读个人工作区、浏览器环境时钟、网络、正式奖励服务，也不会写入正式数据。画面、模型、离线施工和核验由各自模块负责；账本只消费已接受的隔离增长回执，不输出掌握度、施工许可或建设等级。

## 数值仅供复验

| 量 | 夹具设定 |
| --- | --- |
| 有效贡献 | 只接受模拟增长模块的正向合格回执；掌握、复习、实践的 DP 在增长夹具中定义 |
| 即时资源 | 2 × DP |
| 有限学习能量 | 12 × DP，累积不因退出或跨日清空 |
| 转化结果 | 3 资源／1 能量；以千分单位整数结算，不因分批或毫秒间隔舍入丢失 |
| 阶段阈值 | 已结算 LDP 为 0 / 12 / 50 / 180 / 2000；未周结 DP 只是预计 |
| 转化速率 | 1 / 2 / 4 / 8 / 12 能量／秒；只变速、不变产出 |
| 细节 | 各有效学习维度由已结算贡献独立追踪，达到各自显示上限 1000 后不再增加；还可学习、积累 LDP 与发放资源 |
| 样例装饰 | 极光样式 8、潮汐样式 12、推演纪念碑 10／件、潮纹灯塔 6／件；购买只检查余额和类别 |

以上都是标注的 **A9 模拟常量，不是产品的周规则、等级曲线或价格决策**；此处以 UTC 周一 00:00 固定证据重放。速率在该生效边界之前、之后分段计算，穷尽能量立刻停。用同一 48 能量、8 即时资源，速度 1 的组在 48 秒耗尽，速度 4 的组在 12 秒耗尽，两组最终均得 144 转化资源，余额 152。夹具另放入三个不同的确认回执，周结升档、独立纠错降档、随后真实新回执恢复；已到账资源、外观、样式、实体和历史修订不倒扣、不重放。**未转化能量的正式纠错处理在 JR65 尚未决定**：此模拟为证明速率守恒，只保留已发能量不追加，不将它定为正式规则。

## 状态及回执约定

- 钱包全宇宙唯一。每个星系的有效／已结算 DP、已发能量、立即及转化所得、消费去向分列；消费不会更改原始的学习来源和学习积分。未分配的比对初始 LDP 明示为合成基线，不伪称某个星系的证据。
- 样式永久持有、跨星系免费反复应用。实体按件生成独立 ID，只有一个当前位置；可移动/收纳再摆，不扣款，不允许无实体 ID 的第二份或两个实体占同一个模拟槽位。不接受掌握度、积分、建筑级别等为可购买项。
- 每个指令有 ID、墙钟 UTC epoch 毫秒与预期修订号。相同已确认 ID 与同一来源回执重复提交不变；同 ID 内容冲突、跨回执重复证据、旧修订、余额不足、无效数量、时钟回拨均明确失败，失败不会部分改账。
- 储存只输出带版本与完整性校验的可重放字符串；恢复不隐式结算，重开后以真实模拟墙钟另做 `advance`。孤立坏记录抛出 `CORRUPT` 并由调用方保留原件，不重置正式或隔离账目。非安全校验仅防意外损坏，不是认证。内存 reducer 需要由同一个权威隔离会话快照串行调用；同修订并发只有首笔可以在更新后的快照上执行，第二笔以 `STALE_REVISION` 拒绝。它不承诺跨浏览器标签的事务；持久副本的比较/排他写由运行器负责。
- 装饰与集中演出完全分离。跳过、退出、重播或切换环境时钟不派发账本指令；时间真实前进的自动转化也不是按观看发奖。
- 不把保留历史外观理解为有效等级仍高。纠错只改既有周结快照的有效修订、后续计算率与恢复标记，保留原历史版本与过去账目。修正前产生的资源、安放的饰品与过往外观丝毫不删。

## 运行器接入

~~~js
import {
  createEconomyState, applyGrowthEconomyEffects, reduceEconomy,
  projectEconomy, serializeEconomy, restoreEconomy,
} from './economy.mjs';
import {compareConversion} from './fixture.mjs';

// t 是运行器墙钟，不是天气或行星时间。
let state = createEconomyState(t);
state = applyGrowthEconomyEffects(state, acceptedGrowthResult.effects);
state = reduceEconomy(state,{id:'reopen-1',type:'advance',atMs:nextWallMs,expectedRevision:state.revision});
const isolated = serializeEconomy(state);  // 由唯一模拟状态写手与增长快照原子保存。
const reopened = restoreEconomy(isolated);
const readonly = projectEconomy(reopened);  // 读，可传 atMs 预览但不改账。
const comparison = compareConversion({atMs:t});
~~~

传给 `applyGrowthEconomyEffects` 的是隔离增长 reducer 原样返回的 `effects`，先处理回执再将两侧调到同一时间；权限判断不由展示页面接管。只有内控型的 `award` / `correct` 接口可写合成账目，不向界面开放任意 DP 或纠错数字。可展示的内容包括 `weekEstimatedDp`、`lastSettledWeek.dp`（不是当周预计）、`ldp`、`balance`、`storedEnergy`、`stage`、`historicalStage`、`needsRecovery`、`core.details`、`contributions`、`decorations`、`entries`。每条资源回执可跟回 `receiptId`、`knowledgeId`、`evidenceId`、`sourceRef`，转化还保存来源批次及实际速率区间。支出没有学习输出。

## CPU 复算

~~~powershell
node --test docs/v2r/evidence/A9/economy/test-economy.mjs
node docs/v2r/evidence/A9/economy/verify-fixture.mjs
~~~

17/17 通过。负控包含真增长 reducer 三份核验→周结→有效纠错保持余额、修订冲突、重开/重试、跨星系样式及实体、数量和余额与坏输入、经济与表现隔离、较长学习轨迹达上限、小步/大步连续转化守恒、时钟回拨、坏档重放。这里未运行 Blender 或 GPU；完整 UI、视觉、离线重开联合实机由 A9 集成负责人验收，不以该模块替代 #121 或 G0。
