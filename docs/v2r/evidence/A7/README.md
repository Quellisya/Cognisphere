# A7｜可交互的知穹构件与微缩景观

这是 #119 分段验收工作台；不是知穹完整产品，不进行 G0 创作者验收或写入个人工作区。资产制作采用 [五段式提示词](../../ART_PROMPT_GUIDE.md)，先完成完整景观、周边连接及可见陈设，保留已验 A5 近景组件和 A4 设计，不为了多边形数量反复精修。

## 本地打开

从仓库根目录运行：

```powershell
python -B -X utf8 docs/v2r/evidence/A7/runtime/serve.py --port 8137
```

本机浏览器打开 `http://127.0.0.1:8137/docs/v2r/evidence/A7/runtime/index.html`。默认尝试原生 WebGPU；不支持时明确提示 WebGL2 兼容。在已知设备上可用 `?backend=webgpu` 或 `?backend=webgl2` 强制两条实际路径，拒绝软件后端。只监听本机。加载已经提交的 GLB、贴图与本地 Three，无需安装 npm 或连接网络。

- 拖拽环绕，滚轮缩放，Shift+拖拽平移；键盘聚焦画布时可用方向键、+/−、0。
- 从机位菜单检查全貌、背面、近景和展陈。切换真实近远场、日/夜/阴天、拆件和逐阶段装配；点击模型使用实际三角面拾取。
- 在地标使用「能源插槽」机位更换同一接头的两种实体模块；在研究中心把 12 格观察牌拆下并装回同一位置。
- 在「组合未预设领域」输入名称与整数种子；同输入应得到同样几何、接口、位置。不同领域/种子能组合出不同真实几何，不生成真实知识、不重发任何奖励。
- 向导三态之间切换保留同一模拟草稿和身份；机器学习行星成熟表现只增亮滨海文明灯群，不变为恒星。

[运行报告](report.md) · [总览原图](real-render-preview.png) · [原始硬件凭证](runtime/results/)

## 交付和验证

| 资产 | 浏览器条目 | 可编辑源、接口与清单 |
| --- | --- | --- |
| 潮汐经纬仪 | 中央三环与球核、南庭、北站可换件 | [landmark](landmark/) |
| 矩阵研究中心 | 折页研究中心、原 A5 门窗、可拆观察牌 | [research](research/) |
| 通用折页馆 | 近/远、离线实时组装及现场变体 | [generic](generic/) |
| 机械能量向导 | 实体、全息、图标，同一身份 | [guide](guide/) |
| 天体与地表 | S-AI-00、P-ML-01、真实潮尺栈桥近远组装 | [celestial](celestial/) |

```powershell
node --test docs/v2r/evidence/A7/runtime/test-runtime.mjs
python -B -X utf8 docs/v2r/evidence/A7/runtime/verify.py
```

CPU 回归不会启动 Blender 或浏览器。硬件实测脚本 `runtime/capture.py` 重用 A5 本地 Chrome driver；只在一个受控 GPU 槽空闲并低于 70 °C 时启动，逐次核查温度，达 82 °C 中止。若独立复跑请给全新输出目录，不能覆盖提交证据。准备用本机 Chrome、Pillow、websockets + nvidia-smi，记录真实硬件能力。实测四次（原生 WebGPU 三次、显式 WebGL2 一次），另有 [6.641 秒实际装配记录](real-assembly.webp)，测试成功不等于各设备或整个 G0 场景达标。

Three.js r187 + 官方 GLTFLoader 为 MIT。WebGPU 直接复用 A6 锁定包和真实后端检测、离线反射环境；本目录只为 WebGL2 兼容补充 A6 façade 里未导出的同版 AnimationMixer、Spherical、CubeTextureLoader 等。用 `node docs/v2r/evidence/A7/runtime/bundle-webgl.mjs <已按锁准备的 frontend/node_modules>` 本地重建，保留 MIT 许可证；交付包为运行时使用的字节原件。

6 个分件阶段对应地块→基础→骨架→围护→设施→投入运行。构件在模型的局部位置上独立移动并复位，非整座缩放。查看便携资产与 2560×1600 原生画布；浏览器截帧来自实际三维渲染。

