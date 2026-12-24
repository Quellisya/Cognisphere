# A7 · 矩阵乘法研究中心

开场从南入口走进折板馆：西展窗内用三个实体矩阵演示输入与输出；中脊下是工作台和设备架；绕到背面能看到换热风机和排水设施。三个屋脊、入口和整体地块在远近视图保持相同位置。道路、无障碍入口和服务道相连，绿化布置于入口两侧，不遮挡门窗。场景没有人物、UI、学习数据写入或奖励触发。

- [五段式制作提示](PROMPT.md)；[可编辑 Blender 文件](research-center.blend)（米制）；[资产装配清单](manifest.json)。
- 近景装配包含 research-center.glb、A5 原始 foldleaf-entry.glb 和 matrix-marker.glb。请用清单加载三件，单独打开壳体不含门牌。远景由 research-center-far.glb 替代三件，不重复绘制。清单和 A5 依赖须保留仓库相对路径。
- 清单中的 overview、back 是正背总览；near、oblique 是门和右侧窗的 3–5m 视点；window 对准西侧矩阵展柜。均以 glTF 右手、+Y 向上、米制记录。每个可装配部件有节点、阶段、爆炸方向；接口和拾取锚点独立。
- 原生文件可在帧 1–144 检查逐层装配；近景 GLB 自带 Research_Assembly 动画。交互式装配通过 manifest 同步原 A5 入口和独立标牌。拆下标牌不改变建筑身份，不应修改原 A5 文件。
- [输入与产物的哈希](source-check.json)、[CPU 几何和接口检查结果](cpu-audit.json)。测试量测视线到真实三角面的距离，不把相机到目标点的距离当作近景通过。CPU 记录不等于 WebGPU 真机视觉验收。
- 来源：A4 可编辑 Foldleaf 折板建筑、A5 已验收入口及标牌；新增装备、展陈、庭院、运动和分件均由本目录脚本生成。无下载纹理或第三方音画。

## 重建与检查
在构建仓库根目录执行，保留相邻 A4/A5 目录；运行 Blender 前须先取得唯一重任务时段。

~~~powershell
& 'E:\blender-5.3.1-windows-x64\blender.exe' -b -t 2 --python-exit-code 7 -P docs/v2r/evidence/A7/research/build_research.py
python -B -X utf8 docs/v2r/evidence/A7/research/test_research.py --write
~~~
