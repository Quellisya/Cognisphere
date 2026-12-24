# A8｜从轨道穿云，飞进真实的潮弧海湾

这是知穹 #120（G0.06）的**离线连续飞行工作台**。不会打开或写入真实学习库，不代替 A9 动态文明、A10 知识空间或 G0 创作者验收。

## 在本机打开

从仓库根运行：

```powershell
python -B -X utf8 docs/v2r/evidence/A8/runtime/serve.py --port 8138
```

Chrome 打开 `http://127.0.0.1:8138/docs/v2r/evidence/A8/runtime/index.html`。默认尝试实际原生 WebGPU，不支持时明确重新进入硬件 WebGL2 兼容路径。可用 `?backend=webgpu` 或 `?backend=webgl2` 严格选择。运行产物本地齐全，不需 npm 下载或在线服务。服务只绑定回环并拒绝写方法，不会公开起站。

1. 轨道画面的贝形岸线和锚点是同一球体真实坐标。点击「从轨道降入海湾」观看连续实时飞行，也可全程接管；点击「跨生态飞行」看海湾、盐沼、林坡、岩脊与内陆草甸。
2. 鼠标拖拽环视，W/A/S/D 前后侧移，Q/E 升降；方向键转向，滚轮微调，触屏亦有按住控制。手动指令能中断引导，切换驾驶不会瞬移。暂停移动不暂停环境时间。
3. 在同一机位选择晨曦、正午、黄昏、夜晚、雨后；可按实际生态单独设置天气，加速、暂停、锁定环境。锁定后调节控件不可用。实际重开后恢复环境，不凭历史模拟发放任何学习奖励。
4. 原生绘制缓冲固定 2560×1600，不把 CSS 尺寸当作 GPU 分辨率。绘制吃紧应报告差距，不在 A8 评审中自行降低尺寸。

## 可复用的实现

- [共享球面/局部米制](runtime/world.mjs)：半径 36 km 的虚构行星，中心 `[0,-36000,0]`，中央地标海面基准 `[0,0,0]`，+X 东、−Z 北。地形、建筑、相机、天气共址。近景资产继续米制。不是地球比例物理仿真。
- [地形](terrain/) · [城市](city/) · [大气](atmosphere/) · [飞行](flight/) · [环境时钟与锁定](environment/)。原 A7 潮汐经纬仪、研究中心、通用折页馆、潮尺栈桥与 A5 可拆矩阵牌仍是原资产，街区实例和生态群落新增，核心 ID 保持。
- 近远风险点：土地/水面由同一几何数据导出，不在高度阈值切换地形；普通建筑控制近远结构和叶片密度，地标保留近景原建模。云是实际球面云团物理范围，非转场图片。天空和海面使用程序生成材质与真实摄影机方向。
- 峡湾地貌、静态浮空平台和街区现阶段不赋予动态生产、交通、居民或学习核验含义；等 A9/A10。

## 证据与复测

[实测报告](report.md) · [轨道到地表实机录制](real-descent.webp) · [原始图片与回执](runtime/results/)。

```powershell
node --test docs/v2r/evidence/A8/runtime/test-runtime.mjs
node --test docs/v2r/evidence/A8/flight/test-flight.mjs
node --test docs/v2r/evidence/A8/environment/test-environment.mjs
python -B -X utf8 docs/v2r/evidence/A8/runtime/verify.py
```

硬件采集 `runtime/capture.py --group descent|environment|ecology|compat --backend webgpu|webgl2 --out <不存在的目录>`，`runtime/record-descent.py --out <新的 WebP>`。在同一安全槽串行、起测 <70℃ 并接近空载、达到 82℃ 中止；重新测试不得覆盖已有回执。录屏离线无声，不成为运行器的输入。保留 4 个浏览器分组原始尺寸与视频缩放注明，避免把近场短线或截图误作 G0 性能及审美验收。

Three.js r187/WebGPU 复用 A6 官方 Three.js MIT 分发；WebGL2 从相同版本官方 Three.js 与 GLTFLoader 独立打包，许可在 [THREE-LICENSE](runtime/vendor/THREE-LICENSE.txt)，`runtime/bundle-webgl.mjs` 可从本地锁定版本 Three 0.187.0 / Rolldown 1.5.1 重建。A6 的反射立方贴图限本地读取，A8 整体地形、天空、云层、坡林及街区为项目原创且保留可编辑生成源。
