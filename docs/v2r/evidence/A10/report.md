# A10 / #122 · 自主飞行、建筑和独立知识空间

## 判定边界

这是本地互动与实机证据，**不是 G0 放行或正式产品交付**。模型、图谱、目标和笔记使用明确标识的隔离合成数据。不打开真实个人库，不发模型请求，不写正式关系、学习数值、奖励或知识图谱；编辑只保存在当次样板会话的内存。备选星系的真实三维可访问，其下未接通的天体明确告知，不假装各星球都有城市。

## 对应需求

| 核验 |实际行为与可查看的原始证据 |
| --- | --- |
| JR56–60 · 2.5D 到真实 3D | 总览以固定向前的视向平移与缩放；选择后，实际星系场景先进入总览的同一坐标桥接，再进入可拖动环绕的 3D 场景。主星系只有一颗管理星，P-ML-01 沿用身份；「计算机系统」是另一真实星系。见 [真实计算机星系](runtime/results/east/independent-systems-galaxy.png)、[原始星系](runtime/results/east/returned-to-original-galaxy.png)和[返回总览](runtime/results/east/returned-to-original-universe.png)。 |
| 同一星球连续自由飞行 | 星系预览与 A8 地表共用球形地形几何位置和坐标；A9 街区、A7 建筑按原世界锚点接入。把轨道镜头通过同一比例和基底匹配到 A8，沿航向实际穿越同一云密度场，不换地图、视频或定轨。两次从 46 km 起步，飞行分别使用 Q/D 与 Q/A、真实鼠标拖拽与 W。见[东线](runtime/results/east/manual-flight.webp)、[西线](runtime/results/west/manual-flight.webp)。 |
| 先见建筑、再进入空间 | 选择经核验的实际网格三角面，先保持地表并突出一跳确认关系，同时展示侧栏；待复核不会变成确认光路。主动进入后是真正独立的 3D 呈现、可拖动及拾取全息构件，不是侧栏上的静止建筑图。东线 [注意力机制](runtime/results/east/independent-knowledge-space.png)，西线 [矩阵乘法](runtime/results/west/independent-knowledge-space.png)。 |
| 专注与真实返回 | 独立空间再进专注阅读和个人笔记编辑；AI 样例与个人笔记分离，前者只读，无自动生成。以用户实际点击构造访问栈，从阅读退回空间再退回建筑，核对相机、建筑和「关系网」投影；继续退出返回原地表。东线另外实际按 E 飞回轨道，再返回原星系、原总览。见[专注阅读](runtime/results/west/focused-reading.png)、[恢复建筑](runtime/results/west/restored-original-building.png)及[真实返轨](runtime/results/east/actual-manual-return-to-orbit.png)。 |
| JR91/JR103 · 三类线、灰度与备考聚焦 | 正式航道为连续双轨与菱形，临时自由跃迁为点划和箭头，学习路线用长段、缺口与编号站标。灰度场景里可读 01 矩阵乘法、02 注意力机制、03 Transformer。开关只控制显示；退出备考后恢复原镜头和图层，不改坐标、边或证据。跨星系临时线实际到达后消失，并无新增边。见[三类灰度](runtime/results/east/gray-three-distinct-layers.png)、[只隐藏正式线](runtime/results/east/formal-only-hidden.png)、[退出还原](runtime/results/east/study-exit-original-view.png)。 |

## 机器与原始凭据

**3 组真实硬件取证、29 张原始 2560×1600 PNG、2 条无声实录。** Windows，Chrome 159.0.8154.108，NVIDIA GeForce RTX 5070 Laptop GPU；单槽串行，三组峰值分别为 64 / 65 / 55°C。

| 场次 | 真实画布 / 原始图 | 航行或兼容结果 |
| --- | --- | --- |
| WebGPU 东线 | 2560×1600，18 张 | 46 km → 83.39 m；云内密度峰值 0.823；2035 条下降过程的逐帧输入与坐标；51 帧 / 14.813 s 的画面实录。随后实际飞回 25.99 km。 |
| WebGPU 西线 | 2560×1600，9 张 | 同起点 → 84.04 m；云内密度峰值 0.807；2087 条下降过程的逐帧输入与坐标；51 帧 / 14.833 s 的画面实录。 |
| WebGL2 显式兼容 | 2560×1600，2 张 | Chrome 硬件 WebGL2，实际从总览进入星系、拖拽改变高度后进入同一个球面轨道。未运行全套知识场景和降落。 |

起点重合（0 m），东/西结束位置相差 204.08 m，同一高度的最大横向间隔 137.41 m。全程星球局部与原球面世界坐标逆换算误差小于 2.19×10⁻¹¹ m；星系挂接 P‑ML‑01 时等坐标投影差为 1.55×10⁻¹⁵ 以内。返轨验收覆盖 6108 条同一世界的逐帧记录，过云及回轨期间路线 ID 为空、时间序列未重置。

物理飞行之外，轨道桥接有 60–62 个实际呈现采样，最大记录间隔 43.9 ms；回星系有 57 个样本、最大 31.1 ms。**冷进 AI 星系存在约 1.0–1.25 秒长间隔**：两条 WebGPU 线路各只有 3 次实际采样，兼容 WebGL2 只有 2 次；另一独立星系的初次切换有 34 次采样但最大间隔 383.2 ms。这里的计数是镜头过渡样本，不是持续帧率，不能代替 G0 压测。

独立命令复验：Node 39/39，回环 HTTP 2/2，项目规格 8 个既成阶段通过（该数不计正在交接的 A10）。

原生 WebGPU 是实际适配器、设备、队列、上下文与交换纹理，不是 WebGL 回退；显式 WebGL2 使用硬件画布。每个原始 PNG 解码尺寸为 2560×1600，动画则使用原画面抓取的 1280×800 无声逐帧样本，是取证附件，不是页面运行资源。收据含浏览器可信输入、命中三角面、世界坐标帧、温度、精确的来处、图谱/布局 SHA 及逐请求原始资源 SHA。隔离 Chrome 使用拒绝外联代理；实际页面无外部读取、写请求和错误。

- [东线原始记录](runtime/results/east/capture.json)
- [西线原始记录](runtime/results/west/capture.json)
- [显式 WebGL2 原始记录](runtime/results/compat/capture.json)
- [校验汇总](runtime/results/verification.json)

## 仍要进入 A2 / G0 的事项

- 冷启动的第一次星系切入存在 Shader 编译长间隔。冷帧数如上，不能把三维桥接正确等同为每次切换流畅。综合 A2 要做预加载 / 暖机与真实冷启动过渡复验；G0 再独立核对原生分辨率下的 FPS 和美术。
- WebGL2 仅取证总览、独立三维环绕与实际共享球体轨道入口；主飞行、阅读、编辑与备考实录是原生 WebGPU，未声称所有设备和浏览器全流程通过。
- 候选材质、更多视角与极端场景、正式业务数据和创作者本人的最终完整手动验收均不在本证据的放行范围。

## 命令复验

```powershell
node --test (Get-ChildItem docs/v2r/evidence/A10 -Recurse -Filter 'test-*.mjs' -File).FullName
python -B -X utf8 docs/v2r/evidence/A10/runtime/test-serve.py
python -B -X utf8 docs/v2r/evidence/A10/runtime/verify.py
python -B -X utf8 docs/v2r/check.py
```
