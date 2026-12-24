# S-D · 隔离知识建筑分区流式加载

## 接入

本模块不读取或写入学习/证据库，不创建知识，不依赖网络或模型服务。输入为 S-B 已批准且复制分离的建筑记录，几何由 S-C 版本化配方和共享构件生成。A8 接入示例：

~~~js
import {createScaleStreamer,createScaleThreeAdapter} from './streaming/streaming.mjs';
import {createBuildingKit} from './generator/building.mjs';
const kit = createBuildingKit(THREE);
const adapter = createScaleThreeAdapter({
  THREE, parent:scene, kit, ownsKit:true,
  placeRecord(group, row) {
    const {x,z}=row.plot;
    placeAt(THREE,group,x,sampleTerrain(x,z).height,z);
  }
});
const stream=createScaleStreamer({planetId,adapter});
const n=await stream.setRecordsAsync(detachedRegistryRecords,{signal});
if(n===null) return; // 取消、关停或已被新数据替换
// 相机循环（planetLocal() 的东向、相对地面高度、南向）
stream.tick({x:local[0],z:local[2],altitude:local[1]-sampleTerrain(local[0],local[2]).height});
~~~

- 初次索引可用同步构造/修改（仅在无交互时），优先异步替换保持旧快照可用。异步准备每 128 工序或 3ms 软预算让出事件循环，完整快照成功才原子替换。取消或被较新的同步／异步请求替换返回 null。它不会自动把读取变成写入，也没有 worker/GPU 依赖。
- 切换星球调用 `setPlanet(id)`；搜索明确点「定位」时调用 `setTarget(knowledgeId)`，必要时先切所属星球。远目标分区优先组装，可以预载而未可见，不自动飞行/更改相机。退出聚焦 `setTarget(null)`。
- 轻量学习时不调用 `tick`，可隐藏 `adapter.root`；复习的内容与身份来自知识索引。回到真实镜头恢复 tick，不依赖 3D 才能学习。
- `adapter.root` 可纳入 Three 射线拾取。以 `adapter.resolveHit(hit)` 判定真实近景/中景知识 ID、待建阶段，或远景空间聚合。远景命中仅返回分区，不作为某栋建筑的点入口。集成层依然负责地形遮挡／真实历史。
- `dispose()` 停止调度，移除场景根并释放本模块实例缓冲。若组件库同时被其他场景共享，保留默认 `ownsKit:false`，并在所有使用者退出后另行 dispose 组件库。

## 运行行为

- 地块一经持久化，其 ID、主题归属、坐标、配方或阶段不由本模块重算。网格切分只是渲染索引（不覆盖主题街区）。重命名不重建几何，作废／迁移／阶段变更记录使旧投影立即隐藏。
- 每颗星球索引到 48m 快速查询格，细分每块最多 24 个配方。重规划固定范围、最多查看 256 个候选小块，不扫描全星球。相机平移、抬升达 7m，显式目标/数据改变时才重规划。LOD 设迟滞，网格在几百米高度仍能展示远景轮廓，到最大相对地面高度后彻底停止常规加载。
- 近景实际装配可独立拾取的全部构件；中景与远景按网格、几何及共享材质分簇成真实 `InstancedMesh`。远景大簇均匀抽样同一批实际建筑配方及待建地块，数量分开记，不是假叫做模型的八面体探针。待建不画屋顶或完工状态。
- 每 tick 默认最多四道装配工序、3.5ms 软预算；单道不可抢占，单帧超预算有计数。定向相邻预取；相机快速变换或切换星球取消过期装配；旧 LOD 到新 LOD 就绪才替换。回收队列默认每 tick 最多两块，超过 48 块当即同步回收超量部分，以保持常驻上限。共享材质不随分区释放。
- `stats().visibleByLOD` 分开记录场景启用的分区、代表记录、真配方装配、待建地块、结构、场景中的网格，以及实例化构件数量。已创建但分组不可见的预取不计入。它不是像素可见数量、GPU draw calls、每秒帧数或现场验收结论，因例如 Three 视锥/深度测试仍会进一步筛选。

## CPU 复核

~~~powershell
node --test docs/v2r/evidence/G0-scale/streaming/streaming.test.mjs
~~~

测试使用真实 S-B 100/1,000/10,000 知识配方、S-C 生成器和离线 Three r187（实际 CPU 几何和实例缓冲，无渲染器）。固定相机角落位置的一次诊断中，100/1,000/10,000 各用例所在星球分为 60、600、6,000 个记录；初始化后代表并实际采样组装的近/中/远配方数分为 20/29/11、26/43/77、26/43/77；各自初次查询只查看 22、203、256 个非空小块，静止时不重复检索。数字依场景而异，不是可视上限保证。万级使用合成记录，不代表万栋高清同时在显存。真实 GPU 帧时间、主入口连续实飞/雨夜、3–5m 美术和全套 G0 需在独立集成候选复检。
## Art2 近景真实部件共享（第二轮）

- 普通 near 不再逐栋逐部件创建对象。按 tile 内共享形状、材质及阴影属性批处理不透明部件。玻璃独立 Mesh 与保留原世界位置，可按实际深度独立排序。所有原有 near 部件、变换、材质和近景阴影保留；不是降低近景 LOD。
- near/mid 的每个实际实例由 `mesh.userData.scaleRows[instanceId]` 精确反查 `{knowledgeId,buildingId,stage,role,partIndex}`；独立透明Mesh／展开组件通过 `userData.scalePart` 使用同一映射。真实 `Raycaster` 的三角面命中仍由 Three 执行，不使用建筑包围盒冒充门柱三角。
- 选中实体只为检查/施工回放暂时展开：`adapter.setExpanded(knowledgeId|null)` 返回可见实体 Group 或 null，待目标加载后自动展开；`adapter.setReplay(knowledgeId,progress|null)` 根据该真实记录阶段的 S-C `sampleAssembly` 取样，progress 0–1，不写成长数据；`adapter.setRecipePreview(knowledgeId,recipe|null)` 在已加载且可见的近景按候选配方呈现（未加载返回 null；无效配方不更改当前视图）。传 null 恢复同一批次渲染。展开时只压紧该实体原实例缓冲及映射，并隐藏它的原独立玻璃；恢复批次后索引顺序完整还原。活跃展开槽仅一个，不堆积实体或复制知识。
- 新计数：`assembledParts` 为原配方对应真实部件总数；`presentedParts` 为当前实例数＋独立玻璃数＋展开可见部件数；`renderObjects` 为场景启用的真实网格对象数（仍非 GPU draw call）。`transparentParts`、`expandedParts` 分开。以同 tile 的 4 栋 stage4、art2 真实配方为 CPU 对照，590 个部件全部保留（582 个实例＋8 个透明玻璃），590 个不批处理的网格对象降为 36 个场景对象。实际 GPU 性能仍由 S-F 实测。
- CPU 新负控：逐一核对四栋 stage4 art2 建筑的全部 590 部件的几何、材质、partIndex、角色、变换和 shadow（浮点矩阵误差 < 2×10^-4m），门柱真实三角射线取回 faceIndex 和正确 knowledgeId/role，非法 instanceId 拒绝；回放/预览只隐藏目标自身原件，未核验地块不能生成建成屋顶，取消完整恢复。另含持久化 artRevision:1 的旧配方复现、普通改名不重新装配、显式切换 artRevision:2 后才刷新近景；共 14 项测试通过。
