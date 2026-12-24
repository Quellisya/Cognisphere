# A6 Three.js r187 / WebGL2 对照路径

这是 G0.04 的对照候选，不是新的产品引擎选型或 G0 放行。与 Three/WebGPU 共用 `three-scene.js`：同一冻结 GLB 原件、贴图、场景、节点前缀、相机、天气、灯光和质量档；两者只更换实际渲染后端。没有远端纹理、替代模型、预录画面或备用图形后端。公共浏览器壳负责资源校验、相机和帧时间采样，本路径自身不发起资源 URL 请求。Three 对内嵌 PNG 的 `blob:` 解码不访问网络。

## 重跑

从仓库根目录运行（Node CPU 测试不启动浏览器或 GPU）：

```powershell
node --test docs/v2r/evidence/A6/three-webgl/test-cpu.mjs
python -B docs/v2r/evidence/A6/benchmark/serve.py --port 8136
```

后一条是仅在环回地址启动的静态服务器。由串行 GPU 测试负责者打开 `http://127.0.0.1:8136/docs/v2r/evidence/A6/benchmark/index.html?engine=three-webgl&mode=locked&nodes=10000`。自动档使用相同入口的 `mode=adaptive`，每轮以 L0 启动。环境支持报告以实际浏览器选择的 GPU 和后端为准，`powerPreference` 只是请求；若浏览器不公开硬件字符串，以集成侧 Chrome GPU 诊断复核，不将隐去显卡名称当作已证明硬件型号。

| 档 | 雨线 | 方向阴影图 | 点光 | 不变项 |
| --- | ---: | ---: | ---: | --- |
| L0 锁定 | 2048 | 2048² | 12 | 2560×1600 内部画布，128px 六面反射、四个远景组、地貌、近景几何、材质和贴图 |
| L1 | 1024 | 2048² | 12 | 同上 |
| L2 | 1024 | 1024² | 12 | 同上 |
| L3 | 1024 | 1024² | 5 | 同上 |

设备方面，取 WebGL 2.0 上下文，强制 DPR 1、无默认 MSAA，拒绝明显软件渲染；实际 drawingBuffer 每帧核对。Three r187 保留原生阴影比较，同一 PCF 五点 Vogel 采样不是字面 3×3 方形滤波。画质降级只在公共测量器触发时执行，自动档是否实际降级以原始事件为准。每帧 CPU 提交不单独等 GL；首次加载、静帧证据和末帧同步单记，不计作 GPU 时间/显示帧率。

## 证据范围

- CPU 测试读实际四份 GLB 和全部哈希锁定资源，使用真实 Three GLTFLoader 组装 252 个源网格与 49 个原贴图对象。PNG 测试桩只读取头部宽高，**不证明浏览器图像解码、GPU 画质或性能**。
- GLB 要求单一内嵌 BIN；缺失或外部 URI 被拒绝。CPU 负控也验证更换几何、解除贴图绑定、隐藏远景组时保护检查会失败；实际运行返回几何、材质贴图身份和可见性结果。
- Q128 的 100/1000/10000 是同一字节输入的轻量八面体前缀参数，不等于复杂建筑数量。分别记录逻辑前缀、主相机绘制回调中的实例数与整个渲染器提交计数；实例提交数量不是逐实例的实际像素可见数。
- GPU、帧、硬件、中文交互和画面对照证据以公共报告、原始浏览器记录和截图为准，此处不代记通过。

## 依赖来源

`vendor/three.r187.js` 从仓库 `frontend/package-lock.json` 的 `three@0.187.0` 和官方 GLTFLoader，以同锁 `rolldown@1.5.1` 打包。再打包命令 `node docs/v2r/evidence/A6/three-webgl/bundle-vendor.mjs <已按锁安装的node_modules路径>` 不下载依赖；使用已提交的 bundle 时运行端无需 npm。Three 和 GLTFLoader 为 MIT，保留原许可证和版权声明。`THREE-LICENSE.txt` 为 npm 包中的原文件。

- bundle SHA-256：`938be065778bc656022d277ffb4aa1ea5b5085b9a8f6548ea6f9c9b83072e0a7`
- MIT 原文 SHA-256：`8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc`

