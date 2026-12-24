# A6 · 原生 WebGPU 候选（Three.js r187）

这是 #118 的一个候选，不是网页换皮或截图演示。三条路径只有一个共同的城市、天气、巡航、质量序列与 A5 原始 GLB；本目录只提供 WebGPU 设备、资产检查和绘制桥接，不自行选定引擎。

## 体验与复核

1. 从仓库根目录按 [公共评测入口](../benchmark/) 的说明启动该本地只读服务；在本机浏览器开 `/docs/v2r/evidence/A6/benchmark/index.html?engine=three-webgpu`。不使用 CDN、npm 安装、外部字体或网站服务。
2. 选择“锁定画质”或“自动适配”，在同一固定路线检查雨夜街区、地标球环与折页馆入口。两种模式始终交付真实的 2560×1600 绘图缓冲区，DPR=1；不能用降分辨率掩盖瓶颈。
3. 在本目录运行 `node --test --test-concurrency=1 test-native.mjs` 可离线复核原 GLB 的面数、UV/切线/贴图与依赖指纹；这不是 GPU 能力或帧率测试。需要重打依赖时使用 `node bundle-vendor.mjs <已安装且锁定版本的frontend/node_modules>`，Three 0.187.0、Rolldown 1.5.1，构建不联网。

## 如何确认不是“看上去像 WebGPU 的 WebGL”

- 显式请求高性能首选的 `GPUAdapter` 与 `GPUDevice`，只接受真正的 `GPUCanvasContext`。禁用 Three r187 默认的自动回退；`renderer.init()` 完成后还要验证 `renderer.backend.isWebGPUBackend`、后端实际设备与同一画布上下文三项。拒绝被浏览器标为后备以及明确的软件适配器。
- 硬件归属只认实际运行时的 adapter、设备能力和独立浏览器报告。不从 Windows 安装的显卡清单、模型名或 renderer 类名推断实际分配到 RTX 5070。若浏览器屏蔽精确型号，原生记录返回 `null`。
- 交互由共用的中文 harness 负责。固定/自适配用相同的 [Three 场景工厂](../three-webgl/three-scene.js) 和 [共同场景](../common/fixture.json)；一帧调用一次相机/世界更新与 draw，不单独启动演示循环。只在采集最终状态或截图前调用 `finish()`，不以每帧全队列阻塞人为惩罚 WebGPU。
- 来源：[Three.js 官方 WebGPURenderer 文档](https://threejs.org/docs/pages/WebGPURenderer.html) 说明默认回退的行为；[W3C WebGPU](https://www.w3.org/TR/webgpu/) 是原生适配器、设备与画布接口标准。项目内 Three 按 [MIT](vendor/THREE-LICENSE.txt) 分发；本地 bundle SHA-256 为 `38d9b7b105debbe7d5aa21b8293c2ec4719bb7974cfc935a71259e23956644af`。

性能、真实设备、加载停顿和原始视图以实测归档为准。不能把代码路径、CPU 测试或 A5 的照片作为本次 WebGPU 性能/G0 证明。

原生取证：仅观察此 GPUDevice 的实际队列，透传 Three 的 GPUQueue.submit，不提交测试用空帧。仅在冷启动的第一帧观察真实提交及该帧取得的真实交换纹理宽高，随即还原方法，计时航线不拦截调用。区分累计 JS render 调用次数与 native.observedQueue 中的首帧 calls、commandBuffers 和 swapTexture。CPU 单测不是 GPU 性能结论。
