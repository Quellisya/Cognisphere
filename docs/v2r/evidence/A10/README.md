# A10 · 从宇宙总览飞进知识空间

这是知穹 V2 重建的 **A10 / #122 离线交互样板**。它面向机器学习星球的一段可以实际操作的流程：俯看总览，进入原生三维星系，亲手飞越云层，在同一个星球上找建筑，再把知识内容打开。它不是正式版，不使用个人数据，不改变真实学习状态，也不代表 G0 已通过。

## 本机怎么打开

在 **cog-v2r-build 仓库根目录**：

```powershell
python -B -X utf8 docs/v2r/evidence/A10/runtime/serve.py --port 8140
```

浏览器打开 [知穹 A10 · 样板](http://127.0.0.1:8140/docs/v2r/evidence/A10/runtime/index.html)。不要直接双击 HTML；浏览器需要通过本机 HTTP 加载 ES Modules 和几何资产。服务器只监听 127.0.0.1，只读，资源均来自仓库。同一页面可手动选择 [原生 WebGPU](http://127.0.0.1:8140/docs/v2r/evidence/A10/runtime/index.html?backend=webgpu) 或 [显式硬件 WebGL2](http://127.0.0.1:8140/docs/v2r/evidence/A10/runtime/index.html?backend=webgl2)。显式 WebGPU 不静默降到 WebGL2。

1. 点击「人工智能星系」，拖动、滚轮，从不同方向观察真实 3D 天体；点击「机器学习星球」进入固定的初始轨道。后续方向由操作者自己选。
2. 选「高速」，按住 **Shift + Q** 下降。看到穿云并接近地面后松开，改「探索」，用 **W/A/S/D** 选择方向；拖动改变朝向。**Q / E** 降低 / 提升高度，可随时用「冻结镜头」停稳。没有可播放的路线按钮。
3. 点击「注意力机制 · 东台」或「矩阵乘法 · 研究中心」的实际模型。第一击只聚焦该建筑和它的关联，显示侧栏；再选择「进入独立知识空间」才离开地表场景。可点击全息构件，进入专注阅读、试编辑个人样板笔记，再用返回逐层恢复实际来处。
4. 地图图例独立显示「正式知识航道」「临时自由跃迁」「编号学习路线」，灰度模式不靠颜色辨线；点击备考聚焦不会改变建筑布局或正式边。若想返回星系，先按 **E** 实际飞回至少 22.5 km 的轨道，再点「返回上层」。

## 实证和复验

- [取证报告](report.md)
- [东线原始帧与操作收据](runtime/results/east/) · [西线原始帧与操作收据](runtime/results/west/) · [原生 WebGL2 兼容取证](runtime/results/compat/)
- [东线连续飞行（无声）](runtime/results/east/manual-flight.webp) · [西线连续飞行（无声）](runtime/results/west/manual-flight.webp)
- 三段取证及坐标、画布、哈希、路线、权限与返回行为复核：`python -B -X utf8 docs/v2r/evidence/A10/runtime/verify.py`。
- 手动复跑浏览器动作可用 [capture.py](runtime/capture.py)，指定独立新输出目录，按 `east`、`west`（WebGPU）和 `compat`（WebGL2）串行运行。真实飞行录像取自当时画面的降采样，原尺寸证据另存 PNG；没有静态截图或视频代替互动。

本阶段只证明样板路线。未接工程的备用天体明确标记；跨星系临时自由跃迁不生成正式边。首次星系切换的冷编译、G0 的综合帧率/美术验收、正式笔记及数据权限均另行验证。
