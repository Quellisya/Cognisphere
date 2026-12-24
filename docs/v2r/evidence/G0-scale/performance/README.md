# G0 补充：卡顿诊断、采样与验收取证

## 冻结基线（旧实机记录，只读复算）

来源：[A2 原始压力与冷操作回执](../../A2/runtime/results/performance/capture.json)（SHA-256 dea296817ed8e28b8b367ad8a089463a5190c7cba226bf5fa20012eef8cd7149）；[A2 独立报告](../../A2/performance/report.md)。旧样板 RTX 5070 Laptop／原生 Chrome WebGPU／画布 2560×1600。GPU/资产初始化及 15 项预暖后，导航到真实可操作约 3798.1ms。

| A2 可信实际点击 | 首次提交 | 目的画面提交 | 提交帧数 | p99 / 最长 | >33.4ms | 原始帧定位 |
|---|---:|---:|---:|---:|---:|---|
| 首次总览→AI 星系，ID 1 | 30.0ms | 1282.9ms | 72 | 74 / 74ms | 1 | 零起第 2 帧；3901.0→3975.0ms；非目的帧 |
| 首次 AI 星系→真实返回总览，ID 2 | 7.3ms | 1299.8ms | 69 | 125 / 125ms | 2 | 零起第 1 帧；5178.6→5303.6ms；第 14 帧另有 33.9ms；均非目的帧 |
| 再进同一星系，ID 3 | 32.1ms | 1290.2ms | 76 | 33 / 33ms | 0 | 热次，与首进分开 |
| 进入行星轨道，ID 4 | 20.0ms | 1605.3ms | 96 | 28.3 / 28.3ms | 0 | 不替代首进/返回 |

1. [旧取证脚本](../../A2/runtime/capture.py#L223) 以隔离的全新 Chrome profile、真实 ray 选中 G-AI、点击可见 Back 按钮取证，等待目的层再复点；从公开诊断钩子读取 raw 戳及事件。
2. [集成运行时](../../A2/runtime/main.mjs#L141) 转场开始保存输入、信任标识和唯一 ID；[正常绘制路径](../../A2/runtime/main.mjs#L380) 在真实 draw 后登记该 rAF，下一正常目的场景 draw 单列。普通循环约 60Hz 调度提交，18s 雨夜路径是独立未限帧 draw；不能用后者的平均 FPS 掩盖前者尖峰。
3. [启动仪器](../../A2/performance/warmup.mjs#L84) 保存 rAF 戳及 CPU 侧 submit-end，不能直接区分主线程长任务或 GPU 执行时长。旧运行时仅看标签是否包含 return，真实 Back 恰不含该字。[旧独审](../../A2/performance/audit.py#L316) 与本复算只在同文档时钟、可信输入、前序进入、同一转场 ID/开始、成功 universe/map restore、已提交目的画面同时成立时派生 return，保留原 sourceKind=enter。

首次进/返本有约 1250ms 镜头演进，尖峰并非动画整体时长。两次最长间隔后的 rAF 戳到 submit-end 均约 10.8ms，其前一个分别约 9.2ms / 6.5ms。这不能定位缺失时间在浏览器调度、帧间主线程工作、GPU 或合成器等待；已有预暖也不足以排除寿命、可见性或新变体引发的延迟初始化。**这些是历史参照，不是重新现场复跑或对创造者轻微卡顿的已确认复现。**

## 候选接入

[telemetry.mjs](telemetry.mjs) 只订阅长任务和可见性事件，不创建自身动画循环、网络/存储、GPU drain、额外 draw 或额外场景遍历。默认不启用，需隔离评审操作。数据只包括专用样本键、计数、相对时钟，无真实笔记、外发调用及授权变更。

~~~js
import {createTelemetry,attachBrowserObservers} from './performance/telemetry.mjs';
const perf=createTelemetry();
perf.start({fixture:'sample-10k-rain-night',mode:'locked',backend:'webgpu',
            quality:'highest',nativeSize:[canvas.width,canvas.height]});
attachBrowserObservers(perf);
const w=perf.beginWindow('controlled-route');
const key=perf.beginInteraction('enter-galaxy', actualInputEvent);
// 已有真实 rAF 绘制中，不另开计时循环或添加 draw：
const submitStartMs=performance.now();
drawExistingScene();
const submitEndMs=performance.now();
perf.frame({rafMs,submitStartMs,submitEndMs,phase:'enter-galaxy'});
perf.markInteraction(key,'first-submit',submitEndMs);
// 首个实际目的地 draw 标 destination-submit；结束标 complete。
// 轻量模式把知识正文提交到 DOM 后标 dom-ready，不伪造 draw。
perf.endWindow(w);
const result=perf.stop(); // 在计时结束后再导出 JSON
~~~

- 互动键：`enter-galaxy` / `return-universe` / `enter-planet` / `return-galaxy` / `cross-district` / `locate-building` / `search` / `open-knowledge` / `start-review` / `next-review` / `return-exploration`。在真实处理器接受输入时登记，只有确实到达才 complete；取消走 cancelInteraction。dom-ready 是正文提交到 DOM，不代表物理屏幕显示完成。
- `beginWindow/endWindow` 隔开冷启动/首进/返回/稳定路线/轻量阅读。rAF 只记录**既有真实提交帧**；轻量阅读窗口可为零 3D 帧，不是 0 FPS 的 3D 失败。原始长间隔保留，完整秒含空秒；未支持 longtask 编为 unsupported，不能当作观测到零长任务。后台页、超采样上限或无效戳有明确 invalidReasons。CPU 提交耗时不是 GPU 渲染或物理扫描帧率。
- 用 `checkpoint('resource-decode',{durationMs})` 等记录一次性任务、资源构建/装载，或者计时窗口外的 GPU drain。`observeCounts` 按秒/操作边界取已有计数，不要每帧遍历：logicalKnowledge、recipeCount、assembledBuildings、visibleBuildings、aggregatedBuildings、aggregateProxies、residentDistricts、queuedBuilds、drawCalls、triangles、textures、geometries、indexRecords；未知值留空。已提交批次实例不等于逐栋屏幕可见，报告须声明来源。
- 同设备、同视角和原生分辨率、同天气与路线、等价冷/热状态区分原版和新版；若实际出现新尖峰，用浏览器长任务、CPU 分段与解码/装配记录同钟对齐再优化。先隔离图形首场初始化、切区同步装配、标签/HUD 重建的假设；不以移动尖峰到入口或偷偷降画质求过关。

## 实机复验清单（仍待 root 安排）

- 启动时收集设备、真实后端、真正 draw buffer、画质档、实际温度与精确采样时窗；同一时间一个 GPU 负载，按现有 <70℃ 开测、78℃预停、82℃硬限制。仪器不伪造 GPU/VRAM/硬件采样。
- 原生 2560×1600 下分别进行 100/1,000/10,000 可实际装配建筑配方，密集区视察、跨街区及星球、往返释放；实际分件建筑和近景截图不能以八面体替代。十万合成知识索引单独验，明确两种负载不同。
- 真实首进/返回和跨区途中的原始尖峰、p50/95/99、长任务及资源数分别报告；日常探索 60FPS 目标，极端最低整秒 30FPS 原 G0 目标不降，锁档/自动分列且报告实际触发。测量窗口中不截图、录屏或 drain。
- 走真实入口：热状态搜索结果挂载本地知识、开启第 1 项复习目标 ≤1 秒；连续 10 项与关闭 3D 对照；只选择主动定位才加载场景。保留原美术近景、原知识 ID、授权、学习证据和真实返回。CPU 算术复算、真实 GPU 取证及创造者验收三者不能互代。

~~~powershell
node --test docs/v2r/evidence/G0-scale/performance/telemetry.test.mjs
node docs/v2r/evidence/G0-scale/performance/audit.mjs a2
node docs/v2r/evidence/G0-scale/performance/audit.mjs candidate <候选原始采样.json>
~~~

本次已完成 CPU 自检、原证据复算与取证接口。未启动 Chrome/Blender/GPU、未改冻结 A2、未触碰真实用户库。候选浏览器接入、真实回执及创造者复验仍需另做。

