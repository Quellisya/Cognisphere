# A6｜同一座海湾，在三个真实 Web 渲染后端中运行

本目录是技术选型试验，不是可发布的知穹全产品。使用共同资产和雨夜航线，比较 Three.js WebGL2、Three.js 原生 WebGPU 与 Babylon.js WebGL2。三份运行器都使用实际引擎；无视频、图片或软件后端顶替。

## 从哪里看

- [复现步骤与测量定义](benchmark/README.md)：本机启动只读静态服务，从中文菜单切换引擎、档位、机位或探针规模。
- [同一套场景、相机与质量合同](common/README.md)：来源、模型、干净重建、冻结哈希与近景首撞距离。
- 实现及各自限制：[Three/WebGL2](three-webgl/README.md)、[Three/WebGPU](three-webgpu/README.md)、[Babylon/WebGL2](babylon/README.md)。
- [原始采集目录](results/)：`capture.json` 和 `frames.json` 是原始数据，`pose-*.png` 是路线结束后同一机位实际渲染的画面。不要仅凭出现截图就判候选通过，例如 Babylon 首次因 shader 编译失败而使用内部降级，整次对照被剔除。
- [独立审查](review.md)与最终比对报告共同决定本单能否关闭。整城、极端持续负载和 G0 仍须后续亲验。

## 复算

从仓库根运行 `python -B -X utf8 docs/v2r/evidence/A6/benchmark/check_runs.py --strict`。预期为 3 个引擎 ×（锁定 100 / 1000 / 10000 探针 + 自动 10000），合计 12 份有效记录。再次运行会另外产生记录；标准证据树不可覆盖，探索性复跑请存到树外。拒收记录留存，不可拿其速度统计作为正式比较。
