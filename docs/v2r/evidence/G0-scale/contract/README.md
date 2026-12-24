# S-B · 知识建筑、街区和配方合同

这是知穹 G0 的隔离合成资料，不是产品知识库、审批服务、评分系统或创作者放行记录。模块没有磁盘、浏览器存储、网络、GPU 或 AI 依赖；持久化由调用端明确保存、读取这个隔离快照。首次核验、权限、撤回证据及实体主归属仍由既有业务层负责。

## 接口和边界

| 调用 | 合同 |
|---|---|
| createRegistry({snapshot?, layout?, recipeFactory?, acceptGrowthEvent?}) | 支持 JSON 字符串或对象复开。校验独立 schema、地块归属与冲突、原位/旧址、配方、成长事件及可见阶段；损坏记录不恢复为空状态以掩盖问题。返回独立只读视图和明确写入方法。 |
| previewBatch(rows) / commitBatch(preview, {approvedKnowledgeIds, idempotencyKey}) | 按稳定 knowledgeId 描述新建、复用、归属冲突。只创建明确选中的条目；已存在条目不被重新命名、重新归类或覆盖配方。预览不会占地；确认时按授权子集的顺序分配。外部伪造/过期/未获准预览、重复键不同语义及意外失败不部分写入。 |
| get(id) / list({planetId?,topicId?,districtId?}) / districts({planetId?,topicId?}) | 分离的快照值，修改回传数据不会改注册表。建筑一对一归属知识，仍保留不显示几何的稳定地块。街区 bounds 和 cell 为米制球面切平面坐标，东向 x、南向 z，渲染器按 A8 世界坐标转换。buildingCount 包含待建地块，不代表 GPU 已装配或已核验数量。 |
| rename(id,name,{expectedVersion?}) | 改名不改变 knowledgeId、buildingId、地块、配方或已有学习阶段；可带记录版本。 |
| previewMigration(id,{planetId?,topicId?,plot?,…}) / commitMigration(preview,{approved:true,idempotencyKey}) | 冲突与过期拒绝，精确目标须属于预览的主题且空闲；选区、不搬旧址，确认后移同一建筑投影而非复制。旧地址导航 port 保留，resolvePlot(planetId,{x,z}) 返回原知识及当前址；不自动创建正式关系。 |
| previewRecipe(id,{style?,archetype?,seed?,components?,version?,artRevision?}) / commitRecipe(preview,{approved:true,idempotencyKey}) | 明确预览旧/新配方和记录版本，未确认零写入。只支持已安装的 S-C v1 原型、材质和 0–2 的 window/roof/equipment 组件；未提供字段保持原值，组件差异合并；既有艺术版本 1/2 独立持久化，旧 JSON 缺 artRevision 明确按 1，新建配方明确写 2；1→2 仅能显式预览批准，重新载入或更新生成器绝不会隐式升级。配方 schema version 迁移需未来显式安装的迁移路径。旧版未识别配方原样保留但不可编辑，不猜测替代资产。确认只增加记录版本、变更配方及回执，不改 ID、地块、阶段、核验证据或学习记录。重复提交返回同一回执，过期预览及未确认拒绝；可对最近配方编辑预览并明确撤销。 |
| previewUndo(idempotencyKey) / commitUndo(preview,{approved:true,idempotencyKey}) | 本地保守撤销：只对最后没有后续写入的新建批次、跨址迁移或配方编辑开放，可安全拒绝冲突。移除刚创建对象的占位、保留其它建筑与街区，不整城重分布。迁移逆向重用原址，保留曾到过的新址作为回访入口；配方撤销恢复旧配方与生成结果，不回退学习证据。不等同正式业务治理层的复杂撤回。 |
| addReference(id,{referenceId,fromPlanetId,fromTopicId},{approved:true}) | 允许多个独立引用；相同 referenceId 重放不复制，含义冲突拒绝。引用不是新建筑或新的证据。 |
| applyGrowthEvent({eventId,knowledgeId,evidenceId,kind,stage}) | 0 待建，首次核验为 1，成长可推进至 4。默认拒绝全部新事件；调用端须提供借助可信业务验收记录的同步 acceptGrowthEvent 适配。这里绝不将原始记录、按钮、渲染、时钟或自称 verified 当作核验。相同事件/知识范围内的重复证据不推进两次；纠错可降 effectiveStage 但保留已有历史 stage。 |
| serialize() / getReceipt(key) | 快照含布局、稳定配方、旧址、显式成长与收录回执，不含审批能力、密钥或任何真实库数据。原确认预览不随快照继承；重开以相同 key 查已提交回执，不重新执行。 |

记录的参考形状：

    {knowledgeId:"G0S:k17",buildingId:"building:G0S:k17",name:"缓存概念",
     aliases:["cache"],planetId:"P-CSAPP",planetName:"计算机系统",
     topicId:"T-CACHE",topicName:"缓存",districtId:"district:P-CSAPP:0:0",
     districtName:"缓存",plot:{x:24,z:0},
     recipe:{version:1,artRevision:2,seed:734,archetype:"arcade",style:"jade",
             components:{equipment:0,roof:1,window:2}},
     stage:0,effectiveStage:0,version:1,formerPlots:[]}

配方 schema version、artRevision 和已选组件持久化。旧档及旧配方回执无需改动原档，读取时艺术版本缺省为 1，下一次序列化明确写 1。新普通知识建筑明确使用艺术版本 2；确认预览 artRevision:2 才能升级旧艺术，撤销恢复原艺术；旧记录恢复不调用配方工厂，S-C 不在发现未知版本时暗中更换固定造型。默认样板原型 arcade、terrace、rotunda 和色系 jade、copper、slate 均不携带知识语义；稳定散列仅用于可复现艺术变化，不用于安全或冲突判定。

### 地表增量分配

星球按主题分配带街道间隙的网格街区。优先填充既有主题空位，再选距离主题起点较近、与现有街区相接的边界格；若被其他主题包围，选共享道路可接近的最近合法区块并保存子街区来源 connection。旧地点不重新排列，人工迁移前必须明确确认。曾被迁出的地点保留给旧址导航，不参与自动空地分配。记录持久化的是选定的网格位置，不是每次按知识数量重算。布局参数可在隔离地形入口配置，既有快照的布局不受新默认值影响。S-D 的可见分区、地形/道路实际表现和运行负载另测。

### 最小接入示例

    import {createRegistry,fixtureRegistry} from "./registry.mjs";
    const registry=createRegistry();
    const draft=registry.previewBatch([{knowledgeId:"CSAPP:cache",name:"缓存",
      planetId:"P-CSAPP",topicId:"T-CACHE"}]);
    // UI 或经过授权的调用者提交明确确认的标识。
    registry.commitBatch(draft,{approvedKnowledgeIds:["CSAPP:cache"],idempotencyKey:"sample:confirm"});
    const same=createRegistry({snapshot:JSON.stringify(registry.serialize())});
    // 遮挡、流式、搜索等样板用此夹具，而不是复用真实工作区。
    const benchmark=fixtureRegistry(10000,{planetIds:["G0S:p1","G0S:p2","G0S:p3"],staged:true});

### 可复验与未验证

在仓库根目录运行：

    node --test docs/v2r/evidence/G0-scale/contract/registry.test.mjs
    node --test docs/v2r/evidence/G0-scale/contract/interop.test.mjs

第一组验证百 → 千 → 万真实配方记录的增量分配、重开、同一 ID 及位置追踪，另测拒绝边界、授权、重复、旧址、撤销、纠错以及已安装配方变更的无授权、并发、回执复开和版本兼容负控，含旧快照及旧回执缺 artRevision 的兼容、新建艺术版本 2 与显式迁移及撤销。第二组直接用 S-C 的 describeBuilding 遍历万级已持久化配方，检验部件与成长状态在恢复后的兼容，且确认外观编辑真正改变 S-C 当前描述器，撤销后描述器精确恢复，旧艺术描述在新生成器和重开之后完全一致，显式艺术升级产生新版描述；CPU 部件描述不等同于全部场景实例已创建。10k 回执依次包含多个星球和高密街区，不用八面体探针，不声称十万栋已渲染。阶段性 S-B 上传没有打开 Chrome/Blender 或占用 GPU，没有触及 A2 证据或正式知识库。用户入口的实飞、热状态开始复习、真实 WebGPU 帧时间、近景和完整创作者验收由集成测试补齐。

