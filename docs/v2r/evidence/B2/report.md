# B2 · 真实个人行星的连续自由飞行

对应 [#87](https://github.com/Quellisya/Cognisphere/issues/87)，B1 已通过。**最终浏览器候选 run04 实跑退出 0；本报告提交独立审查，不放行 G1。**

## 候选版本与复现

基于 B1 04e17fc112971e9592ec946e25dcf63a8eff949a。该候选尚未提交时构建，实际 91 个源码输入及 26 个产物校验和保留在 [b2-result.json](browser-run/b2-result.json)，运行后已逐一核对当前候选，全部一致。入口 index.html SHA-256：ef485ddd71bb7476b49a8a53f2986bfff543de9f223d0bffec66c0e265c0705d。集成前端测试 22 文件／67 项全部通过，严格 TypeScript + Vite 构建成功（114 modules）。

[浏览器实跑脚本](../../../../qa/b2_browser.py)从实际 FastAPI 根页面开始。只用新临时托管工作区，手动创建一星系、一行星；非演示、非预置航线。浏览器只准产品回环访问，Python 服务阻断非回环解析／连接。先由正常带时区的工作区重开完成应用日历初始化，再冻结完整 SQLite 逻辑转储与资料摘要；两次实际飞行、返回、无 WebGL 反例之后均保持摘要不变。45 个浏览器回环响应，0 外部请求尝试，0 未捕获页面异常；飞行后无业务写入请求、未调用模型。

Windows／Chrome 159.0.8154.113，实际 WebGL2 为 Intel UHD ANGLE D3D11（非 SwiftShader）；桌面视口 1366×768，实际飞行画布缓冲区 1366×468。机器 RTX 5070 监控峰值 56°C，它只是温度监视，不能作为 NVIDIA 渲染证明。非 G0 全分辨率/帧率基准。

## 同一真实世界，两条自主航线

通过实际鼠标拖动改变星系、星球观察方向，进入同一实际个人行星的轨道。键盘方向键／指针拖动转向验证姿态实际改变。两次均从同一个真实轨道位姿派生，选择不同航向后按 Q 下降，进入实际云团；再按实际水平移动键斜降至两处不同陆地，继续下降到安全地面净空、平移、按 E 连续升回轨道。暂停及释放按键状态有效。返回按钮只还原已经实际访问过的轨道镜头，不代替真实升空。全程无设置测试姿态、路点或固定动画；生效的工作区、行星 ID 与世界生成身份保持不变。

|核验项|航线 A|航线 B|
|---|---:|---:|
|输入事件（trusted）|52|52|
|观测实际渲染姿态 / 原生绘制帧计数|330 / 4510|328 / 4405|
|轨道初始相对基准球海拔|46,000 m|46,000 m|
|实体云几何包含采样（含实际实例 0–3）|23|21|
|最低海拔（陆地）|52.983 m|30.531 m|
|实际三角网格最小净空|4.0985 m|4.0000 m|
|手动近地平移（真实坐标）|34.326 m|38.957 m|
|像素变化：裁除上方 HUD 后，平均绝对通道差 / 任一通道差≥4 的比例|1.491 / 12.813%|2.686 / 35.419%|
|按 E 手控升至实际海拔|45,293.997 m|46,433.955 m|
|返回原轨道相机误差|1.42e-9|1.42e-9|

两个近地终点相距 **416.745 m**。曲面坐标、海拔、朝向、真实三角网格高度与净空、云实体实例 ID／密度、原生绘制及时间连续采样均写入原始记录；逐样本验证球面半径不变量、时间和帧单调、相邻位移受实际飞行速度和时间约束，无穿地、无瞬移。观测采样不是逐个浏览器绘制帧，也不以绘制次数冒充显示器帧率。真实穿云判据不是高度带：云几何空间包含与正密度、实际云网格提交同时满足，峰值密度均为 1。

## 可观察证据

- [航线 A 真实连续采集](browser-run/approach-a-continuous.webp)与[航线 B 真实连续采集](browser-run/approach-b-continuous.webp)分别来自 82／83 张实时时序 JPG 样本，CPU 编码为 888×499 无声 WebP，保留实际采样间隔，30.122／30.350 秒。约每 0.32 秒采集，不是连续原生帧录像或预置动画。
- A：[轨道](browser-run/approach-a-02-orbit.png) · [实际云体](browser-run/approach-a-03-cloud-band.png) · [净空4m](actual-ground.png) · [回到轨道海拔](browser-run/approach-a-06-returned-orbit.png) · [恢复原行星视角](browser-run/approach-a-07-restored-selection.png)。
- B：[轨道](browser-run/approach-b-02-orbit.png) · [实际云体](browser-run/approach-b-03-cloud-band.png) · [另一处地貌](browser-run/approach-b-04-ground.png) · [回到轨道海拔](browser-run/approach-b-06-returned-orbit.png) · [恢复原行星视角](browser-run/approach-b-07-restored-selection.png)。
- 真实平移对照：[A前](browser-run/approach-a-parallax-before.png) / [A后](browser-run/approach-a-parallax-after.png)，[B前](browser-run/approach-b-parallax-before.png) / [B后](browser-run/approach-b-parallax-after.png)。均在输入释放后的实际绘制状态取像；像素比较排除上方四分之一 HUD，未以 HUD 数字变化充当视差。
- 原始轨迹 [A gzip](browser-run/approach-a-trace.json.gz) / [B gzip](browser-run/approach-b-trace.json.gz) 为逐字节无损压缩；解压后的 SHA-256 见 [RAW-SHA256SUMS](browser-run/RAW-SHA256SUMS.txt)。其中保存全部 sampled pose、trusted 键鼠事件、原始采样帧哈希及时间、各检查点状态。成品包逐文件校验见 [SHA256SUMS](browser-run/SHA256SUMS.txt)，[脱敏请求日志](browser-run/browser.log)不含查询参数、会话值或请求体。
- 工作台默认不构造图形上下文，不请求三维脚本／模型，真实返回工作台停止绘制。[显式无 WebGL](browser-run/09-no-webgl-no-flight.png)通过能力缺失注入验证，飞行按钮禁用并保留本人实体的可访问入口和返回工作台，不把降级画面冒充实时飞行。

## 失败修正过程及边界

保留实际失败记录而非改写为通过：[run01](browser-run/failed-attempts/run01-result.json)两条物理路线曾通过，但仅有云高度带证据、[平坦水面](browser-run/failed-attempts/run01-flat-water.png)不能证明可见地形视差，且首次新上下文带时区会话合法初始化 calendar 与空 weekly_reports，导致全表摘要不同。独立真实 HTTP 反验仅有两项初始化差异；最终真实重开后才冻结全摘要，无表豁免。补充真实云几何包含与三角网格净空检查。 [run02](browser-run/failed-attempts/run02-result.json)因视差比较的实际姿态在键释放后尚未稳定而失败，脚本增加真实 idle 绘制观察；[run03](browser-run/failed-attempts/run03-result.json)因检测到云实体在名义高度带之外就过早停止，实际 1012.08m、密度 0.365、实例3，最终要求继续手控至云实体包含且处于高度带，未降低要求。只有第四次完整候选验收通过。

对应 Q4、Q9、Q107、Q120、Q125／R4、R5、R7、JR59–60 的 B2 子范围：个人场景、实际环绕及俯仰、同球面连续飞行、独立航向、地貌、云实体、碰撞及轨道复位已实证。尚未证明 B3 的知识建筑、完整聚落及扩张、B4 的跨域关系、复习专注返回，G1 仍须创造者亲验。此阶段地形和云为轻量程序化表示，密云视角可能完全雾化，材质较简单；不宣称最终美术、任意设备性能和完整全天体航线。S08 轻量入口继续保留。
