# G0 补充第一轮独立复核（run-01，未放行 G0）

来源：[run-01/capture.json](run-01/capture.json) 与八份 raw 时间记录。执行本目录 audit-run01.mjs 比较每份 raw 的复算、重复汇总、可信操作、知识及建筑 ID、PNG尺寸/哈希、真实设备与 GPU 计数；生成 [run01-independent.json](run01-independent.json)。原始 run-01 不改。

## 冷操作口径

| 操作 | A2 历史真实转场 | run-01 实际转场 | 本次可信输入→首提交 / 目的提交 |
|---|---|---|---|
| 首进 AI 星系 | 72帧，最长74ms | 74帧，最长66.8ms（1次 >33.4ms） | 33.4 / 1295.1ms |
| Back 回总览 | 69帧，最长125ms | 77帧，最长18.7ms（0次 >33.4ms） | 10.6 / 1285.5ms |
| 再进 | 76帧，最长33ms | 77帧，最长19ms | 29.3 /1282.1ms |

候选独立可信 return-universe token 已明确，不能依据旧 raw sourceKind=enter 字符串误分类。

**121.3ms 不属于 run-01 实际 Back 转场。** 外层名称 cold-return 的采样窗包含等待真实点击前的时间：5532.3→5653.6ms 两帧均 galaxy；真实 Back 可信输入 5666.4ms，晚于该尖峰。此为进星系后等待返回期间的真实长间隔，必须保留，但不能把它误称为“返回动画121.3ms”。候选启动真实可操作标记约4145.2ms（A2旧3798.1ms），不宣称整体启动改善。

| 残余尖峰 | 前一 submit CPU | 下一 submit CPU | 前一次 submit-end→下一 rAF |
|---|---:|---:|---:|
| 首进 4247.8→4314.6，66.8ms | 5.1ms | 4.9ms | 60.7ms |
| Back 前 5532.3→5653.6，121.3ms | 4.4ms | 4.4ms |116.4ms |
| 千档静止 12173.1→12251.8，78.7ms | 5.0ms |4.3ms|71.8ms |

长任务 API 为 observed，以上采样无 >50ms 主线程长任务回报；CPU submit 只覆盖 gpu.draw，并不覆盖其它每帧/事件工作或 GPU 执行。三个残余真实间隔均不能仅从现有证据归因于 GPU、DOM、CDP、浏览器调度或初始化。卡顿尚未完全解决。

## 三档独立复核

RTX5070 Laptop / 原生 WebGPU device/queue/context；实绘 2560×1600。49次温度采样53–59℃；83个本地资产，外发、非 GET/HEAD、应用错误、网络失败响应均无。scene-enabled/eligible 不是逐栋像素可见；GPU draw 为整场景真实提交，不能将其当作程序化建筑独占计数。

| 配方总数 | ML星球配方 | 近/中/远实际装配配方 | scene-enabled已建结构 | 实际 GPU draw / triangles | 静态近景最低完整秒、p99、max |
|---|---:|---|---:|---|---|
|100|60|20/25/15|51|552 /642076|60FPS /18.7/18.8ms|
|1000|600|28/39/74|121|746 /650578|56FPS /18.6/78.7ms|
|10000|6000|28/39/77|123|749 /650974|60FPS /18.7/18.8ms|

三档均实际可信同一 G0S:k3 / building:G0S:k3 door-jamb 命中 tri 8、距离4.4054m；不是各档不同近景。万级配方是多星球（ML6000、CSAPP2000、潮汐2000），可装配邻域负载趋稳，但万栋同时可见未证；3.25s静止不能替代18s雨夜路线。千档存在尖峰，不能得出所有档稳定60FPS。

十万索引（10000 mapped / 90000 index-only）真实规范化别名定位 G0-IDX-000001；索引-only 无建筑入口。外层 CDP 查找119.71ms，打开可读正文15.75ms；真实首题10.66ms。网页可信输入→可读DOM标记分别1.20ms、0.40ms（与含自动化往返开销的外层计时区分）。10个唯一到期项均实际浏览，九个真实 next-review token 完成；每题三维计数932→932，真实相机/导航还原，零正式学习写入。

剩余仪器问题：alias 第一 search token incomplete（实际 DOM 结果等待成功），不能宣称该条浏览器内部计时完成。真实跨街区按精确 ID 得到 G0S:k1003 / building:G0S:k1003 / P-ML-01，district 1:3；组件未传事件，raw locate-building trusted=false，不作可信内部延迟；跨星球明确 G0S:k7 / building:G0S:k7 / G0S:P-CSAPP。均为显式定位跳转，共用 A8 地形模板，不冒充自由实飞。已报告集成代理修复并复验。

## 代码级可验证优化建议

先区分“RAF没回调”“回调发生但限帧门跳过”“主线程阶段工作”“GPU submit/等待”，保持真实2560×1600、路线、画质及门槛。

1. **覆盖完整正常回调。** runtime/main.mjs 中 run(t) 的约60Hz门、frame(t) 内 atlas/guide、world.update、scaleOps.tick、gpu draw 与结尾 labels/hud 是不同阶段。仅诊断模式在既有 RAF 回调入/出记录 raw timestamp、callback start/end、限帧是否跳过、实际 nextNormalFrame；提交阶段前后分时。使用有界数字数组，禁止新增 RAF、逐帧 JSON/draw/全场景检查。如果原RAF 6ms但提交66ms间隔，就复核 throttle/状态门；若RAF本身>50ms，取消门也不能解决。明确冷启、真首进、转场后静止、真Back输入及稳态窗口。
2. **先排除取证扰动。** 本次121.3ms在外层 phase 和 Back 真输入之间。测试计时中避免 a2.describe()/projectTargets() 等大对象读取、深拷贝、反复 DOM 几何查找；只查小旗标，以真实 user event id 分隔窗口，另记录 CDP endpoint 等待时间。固定同一入口以 fresh profile 对照隔离时窗，重复冷/热取样，分别有诊断/无诊断；若需 Chrome tracing，另做短诊断（main scheduler、GC、合成器及 GPU timeline），不混入压力基准，也不过滤已观察到的尖峰。
3. **依据证据优化非核心帧工序。** 只有 trace 证实 labels/HUD 周期工作占用时才使用稳定ID＋缓存/批量 DOM 写、合并布局读写、非紧要状态报告分帧；核心按键反馈不能等待。scaleOps.tick 的索引查询、构件装配、道路 rebuild、资源回收与 first visible 单列阶段；若单道不可抢占工序超预算，按构件/上传批拆分，保持旧可见批直到新批已就绪。不能靠减少真实逻辑记录、降近景质量或增加空白达标。
4. **图形侧验证。** A2已预暖15场景，候选首进仍有66.8ms；不要盲目进一步预暖整城。单独诊断保留实际 shader/program/geometry 缓存数量变化、独立测量窗口外 GPU drain。仅当存在真实新 shader 或上传在关键路径证据时预编译共享材质/逐帧排队。GPU timestamp/query 只有实际硬件支持时增加数据项，不改实际 render 路径；不逐帧调用 onSubmittedWorkDone 强迫管线串行。原近景造型、材质、真实输入、分辨率和热安全均不降级。

同真实输入做多次冷/热回执，报告 p50/p95/p99、最长、>33.4ms 与 >50ms，不以平均帧率抵消未处理尖峰。后续18s锁定/自适应雨夜密集程序化路线及城市全景/斜侧/多原型验证待第二轮。G0 不自签。

