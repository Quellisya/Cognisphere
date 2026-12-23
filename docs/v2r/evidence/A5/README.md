# A5 · 两件能重新导出的 Blender 样件

**看什么：** 同一处 E1 机械轴盖，离它 1 米时能否区分压盖、刻度、支座和后部环壳？在门前走向侧面时，能否分清门扇的厚度、窗的退进、压条和局部磨损？用两种不同方法回答：Blender 打开原件，浏览器实际加载 GLB。图纸、离线源渲和浏览器截图分开保存。

[直接打开 1 米实时原图](v08-webgl-1m.png)（与工作台正面原帧逐字节一致；不是 Blender 离线渲染）。

## 先看图，再看模型

| 核对 | 原生 Blender 图 | 运行时原始像素 |
| --- | --- | --- |
| V08 轴盖 · 正面 | [地标正面](landmark/source-v08-front.png) | [浏览器正面](viewer/proof/landmark-front.png) |
| V08 同一轴盖 · 斜侧 | [地标斜侧](landmark/source-v08-oblique.png) | [浏览器斜侧](viewer/proof/landmark-oblique.png) |
| V07 研究中心入口 · 正面门扇 | [入口正面](generic/renders/research-front.png) | [浏览器正面](viewer/proof/generic-front.png) |
| V07 研究中心入口 · 斜侧窗体 | [入口斜侧](generic/renders/research-oblique.png) | [浏览器斜侧](viewer/proof/generic-oblique.png) |

[地标对照板](comparison/landmark-source-live.jpg) · [门窗对照板](comparison/generic-source-live.jpg) · [1 米近模从退稿到终稿的实物对比](comparison/e1-near-revision.jpg) · [完整实测、限制与下一步](report.md) · [独立复查](review.md)

## 接手件

| 内容 | 存档 |
| --- | --- |
| 中央机械地标研究段，不是恒星也不是个人认知核心 | [可编辑源](landmark/meridian-junction-high.blend) · [实际 GLB](landmark/landmark-junction.glb) · [安装件](landmark/modules.json) · [相机与首表面](landmark/cameras.json) |
| 标准入口 + 实际矩阵乘法研究中心实例，不等于 E17 或整栋研究楼 | [可编辑源](generic/model/foldleaf-entry-hi.blend) · [实际 GLB](generic/runtime/foldleaf-entry.glb) · [装配/相机/选取锚](generic/runtime/entry-contract.json) · [矩阵研究中心实例](generic/runtime/matrix-research-entry.json) · [可拆实体铭牌](generic/runtime/matrix-marker.glb) |
| 原创材质族 | [材质母表](materials/family.json) · [原生校准棚](materials/surface-studio.blend) · [贴图、校准与限制](materials/README.md) |
| 移交边界 | [坐标与接口](pipeline-contract.md) · [本体与软件的来源许可](origin-and-rights.md) · [源与运行总清单](asset-manifest.json) |
| 运行证据 | [可复现的本地浏览器检查](viewer/report.md) · [其中的 Three.js 软件说明](viewer/viewer-notice.md) · [完整原图索引与指纹](comparison/frame-sources.json) |

出包时另有[完整文件指纹](SHA256SUMS.txt)，不依赖 Blender 或联网即可先运行 `python -B docs/v2r/evidence/A5/pipeline/package_index.py check`，确认所有源、图像、运行件、许可证与复验报告均为同一批。

## 从空目录复验

以下为仓库根的 PowerShell 示例。先把两件 .blend 留在原处，脚本会复制到两个**临时空目录**，不要在 A4 或正式用户工作区重建；已有 GLB 只作为比较对象。这里使用 Blender 5.3.1，Python、NumPy、Pillow 的数值/像素版本见材质母表。命令不会交网络服务，不部署、不改游戏数据。两线程只限实时资源占用，不降低模型质量、像素或采样。

```powershell
$a = 'docs/v2r/evidence/A5'
$b = 'E:\blender-5.3.1-windows-x64\blender.exe'
$env:OPENBLAS_NUM_THREADS='2'; $env:OMP_NUM_THREADS='2'
python -B -X utf8 -m unittest discover -s "$a/pipeline" -p "test_*.py"
python -B -X utf8 "$a/pipeline/check_texture_build.py" --out "$env:TEMP/a5-textures-check.json"
python -B -X utf8 "$a/pipeline/rebuild_assets.py" --blender $b --out "$env:TEMP/a5-source-runtime-check.json"
python -B -X utf8 "$a/pipeline/check_installation.py" --blender $b --out "$env:TEMP/a5-matrix-entry-check.json"
python -B -X utf8 "$a/pipeline/verify_poses.py" --out "$env:TEMP/a5-poses-check.json"
```

不要双击 HTML 代替实测；GLB 需要同源本地 HTTP。[运行工作台](viewer/index.html)应通过同目录的 [serve.py](viewer/serve.py) 启动。运行检查与完整 G0 的 2560×1600、30 FPS 正式航线是两件事。这里保留源机位原像素和完整截图，不上采样来冒称完成 G0。

[上一步：A4 的原创概念](../A4/README.md) · [G0 原规则](../../G0.md) · [需求矩阵](../../REQUIREMENTS_MATRIX.md)。
