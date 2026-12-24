# A7 实测｜地标与通用建筑库

**范围：#119 / G0.05 组装与构件交接。** 这是独立、可运行的模型组装工作台，不是个人知识系统、A8 地形航行或 G0 创作者签收。以开发分支 A6 基线 `c1e165ae0bec0acd14cd7d5df488ae43a9558742` 构建；A7 的最终 Git 提交由根协调者在独立复核后生成。本报告的 GLB、图像和采集文件均可从同目录复算 SHA-256。

![原生 WebGPU 运行中的完整矩阵乘法研究中心小景观](real-render-preview.png)

## 交付与制作

- **潮汐经纬仪。** 继承 A4 三环、悬浮球核、地块和 E1 位置，复用 A5 原始材料/几何字节。完成实体承重、南庭透窗展厅、连贯绕行步道及北站机房。黄铜旁通匣和青瓷换热匣为不同实物 GLB，可换于同一个能源插槽，无换位。
- **矩阵乘法研究中心。** 完整屋面、外壳、台阶/道路、花坛、屋内展陈、后台设备；用原版 A5 门窗和 12 格矩阵观察牌。近远模型保留同一建筑身份和接口；观察牌是自己的 GLB，独立拆装。
- **通用折页馆。** 17 个独立可拆组件、固定 24×20 米地块、正背/近远可看。墙段/雨篷/附属设施/透窗陈设按领域与种子现场组合，无预设城改名。
- **机械能量向导。** 三个模型均含本地原生部件动效；原样标识见三态清单。同一向导模拟档，不因换形态重建对话或用户权限。
- **管理恒星、机器学习行星与潮尺栈桥。** 保留 A4 的 `S-AI-00`、`P-ML-01`，行星初期和成熟仅改变可见聚落灯群。地表栈桥有真实近/远版、稳定东西连接器、独立六阶段组合与风杯旋转。

每个建模组交付原创五段式提示词、可编辑 Blender 原始工程、真实 GLB、构件/机位/锚点清单及复现代码。先完成整景和使用语义，未重复打磨已验 A5 接缝。场景收齐之后用同版 Three.js r187 实际渲染；原生 WebGPU 优先，不支持时向使用者明示 WebGL2 硬件兼容，拒绝明显软件后端。日间、夜间和阴天只调整灯光与反射；加入实体阴影，不假冒真实天气或文明状态。

## 实机验收表

| 核验点 | 预期 | 实际 |
| --- | --- | --- |
| 地标绕行、近景与拾取 | 拖拽改变机位、缩放可复位；E1 真实 1 米，不换图 | 原生指针拖拽、滚轮与复位通过；中心 DOM 点击命中三角面，E1 首撞 1.000000 m。见 [全貌](runtime/results/webgpu-buildings-02/landmark-overview.png) · [E1](runtime/results/webgpu-buildings-02/landmark-e1.png)。 |
| 地标完整背面和拆解 | 背面看全景；分件移动，复原精确 | 同镜头背面 [原位](runtime/results/webgpu-landmark-01/landmark-back.png) → [拆解](runtime/results/webgpu-landmark-01/landmark-back-exploded.png) → [复原](runtime/results/webgpu-landmark-01/landmark-back-restored.png)，30 个可见具名构件实际位移；相机和全部构件坐标恢复原值。 |
| 同位替换 | 两种实体几何使用同一个插槽、同机位验收 | [旁通](runtime/results/webgpu-buildings-02/landmark-north-bypass.png) · [换热](runtime/results/webgpu-buildings-02/landmark-north-exchanger.png) 两 PNG 同相机、不同可见实际 GLB，挂点均 [0,3,-32.5] m，地标身份与其他锚点不变。 |
| 建筑完整性、材料与可见陈设 | 近景 3–5 m；完整正背与透窗，不以单门代替 | 研究中心实际 4.281578 m、通用馆 4.010000 m；原版标牌拆下位置变化、装回复原。见 [研究中心背面](runtime/results/webgpu-buildings-02/research-back.png) · [入口](runtime/results/webgpu-buildings-02/research-entry.png) · [透窗日景](runtime/results/webgpu-buildings-02/research-window.png) · [透窗夜景](runtime/results/webgpu-buildings-02/research-window-night.png)。 |
| 可见运行细节 | 分件施工、拆解，不以整栋放大代替；切换近远真几何 | 实测 [部分装配](runtime/results/webgpu-buildings-02/research-assembly.png)、[爆炸图](runtime/results/webgpu-buildings-02/research-exploded.png)、操作完工及切至远景网格改变；通用馆和潮尺栈桥也有真实近远变化。地标本轮维持同一外观资产和 A5 近景结构，不将该档位菜单误报为地标另做完整 LOD。 |
| 未预设领域真实生成 | 输入现场组装；同输入复现，不换名 | 原生浏览器键入「潮间带微生物 / 73」两次得到同 GLB 字节、顶点摘要、部件 ID、布局和接口；「版画修复 / 21」顶点摘要和组合实际不同，稳定组件槽位与道路锚保持。见 [微生物](runtime/results/webgpu-world-01/generic-new-biota.png) · [版画修复](runtime/results/webgpu-world-01/generic-new-printcraft.png)。 |
| JR45–47 向导三态 | 实体、全息、图标，共用身份，纯文字草稿 | 依次真实点击 [实体](runtime/results/webgpu-world-01/guide-solid.png) / [全息](runtime/results/webgpu-world-01/guide-hologram.png) / [图标](runtime/results/webgpu-world-01/guide-icon.png) 再返回；原草稿仍在，三份 GLB SHA 不同，身份和档案 ID 不变。未启用麦克风、联网对话或长期记忆。 |
| JR54–57 管理恒星、行星和地表 | 同一管理恒星；成长不改变行星类型；地表合理拆装 | 目录一颗 [管理恒星](runtime/results/webgpu-world-01/management-star.png)，行星 [初期](runtime/results/webgpu-world-01/ml-planet-initial.png) → [成熟](runtime/results/webgpu-world-01/ml-planet-mature.png) 仅开启真实聚落发光网格，身份、归属和位置不变。 [潮尺栈桥](runtime/results/webgpu-world-01/tidalwalk-overview.png) 实际切近远及风杯运行。完整轨道到地表、跨天体导航与权限留后续关口。 |
| 离线、真实运行、隔离 | 不调用产品写接口，不套图；兼容路径可辨 | 回环只读服务、全新独立浏览器，应用外网、HTTP 写请求、坏响应、页面错误/警告均为 0。硬件原生 WebGPU 真实 GPUDevice 与非空 GPUQueue 提交，显式 WebGL2 验证 ANGLE/D3D11 及真实绘制缓冲；所有验收 PNG 2560×1600。不发放真实奖励，不写入知识。 |

## 实机证据与边界

Windows Chrome **159.0.8154.108**，RTX **5070 Laptop GPU**；WebGPU 适配器标识 `nvidia/blackwell`，显卡型号由本机记录与 CDP 提供。实际画布与交换纹理均 `2560×1600`，不是用 CSS 放大。GPU 专槽串行，温度起测低于 70 °C，每轮复核，82 °C 则中止。制作 Blender CPU-only、2 线程、单进程轮转；本文没有宣称所有机器跑得一样。

接受 4 份硬件回执 / 29 张可解码原始 PNG。固定地标 E1 的单资产缓存后样本为 63 个浏览器帧间隔，P50 6.1 ms、P95 6.2 ms、P99/最慢 6.4 ms，超过 33.4 ms 为 0。该短样本不是整城、弱机、长跑或 G0 的最低帧率证明，也不等于 GPU raw timing。

[研究中心分件组装实机记录](real-assembly.webp)：96 张真实 Chrome 画面定时截取并压为 6.641 秒无声动画。画质验收的静帧为 2560×1600 原件；录像按整帧 0.5× 缩至 1280×800，仅供看连续变化。[录像凭证](real-assembly.json) 给出帧数、时间、来源和 SHA。录像从运行器采集，运行器自身不播放该录像。

初次建筑 GPU 快照在矩阵标牌按钮选择条件过窄时停止，已修正并完整重测；初次 Chrome screencast 只有 1 帧，作废，改为定时原生全画幅截帧。两次失败未用于统计。最终截图保留原始合成环境，没有个人空间资料，不是离线 Blender 渲染。

复现及测试见 [README](README.md)。四个目录：[建筑](runtime/results/webgpu-buildings-02/capture.json) · [天体与向导](runtime/results/webgpu-world-01/capture.json) · [WebGL2](runtime/results/webgl2-compat-01/capture.json) · [地标背面补验](runtime/results/webgpu-landmark-01/capture.json)。 `node --test .../runtime/test-runtime.mjs` 4/4（实际模型装配、边界和稳定身份）；`python -B -X utf8 .../runtime/verify.py` 逐条回读硬件、图像 SHA 与资产 SHA。

后续 A8/A9 复用可替换模块、结构与本地生成规则，在实际滨海地貌和持续负载中复看画质；完整飞行、G0 十二机位、使用正式核验数据的成长与知识导航、长期/弱机性能和创作者亲验没有在 A7 签核。
