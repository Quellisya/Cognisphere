# A5 · 折页馆组件如何成为矩阵乘法研究中心的入口

先看 [装好铭牌的正面原图](renders/research-front.png) 和 [同一装配的斜侧原图](renders/research-oblique.png)。正面右门页上方是三组真实凸起的方格，显示两个因子矩阵和它们的乘积。斜侧相机专门对准窗，不应该看得到门牌。想分清楚门、墙和窗各在哪里，先看[整段装配](renders/blender-assembly.png)，再看[门槛的接触磨损](renders/blender-threshold.png)。

这是 #117 的**可复用入口近景样件**，不是整座研究中心或整个星系。它沿用 A4 普通馆的构造语汇，但门、窗、墙板、连接件和可拆识别件均为本轮新作。没有创建知识、授予掌握、自动建楼或推进 G0 游戏运行时。

## 用什么验收

| 想检查什么 | 文件 | 应该看见什么 |
|---|---|---|
| 编辑门、窗或局部紧固件 | [Blender 高模](model/foldleaf-entry-hi.blend) | 场景 `A5_Foldleaf_Entrance_High` 的 347 个零件与 8 个接口；另一个 `A5_GLB_RUNTIME_ONLY` 是单独冻结的低模，不会替换高模 |
| 看运行时真实模型 | [基础入口 GLB](runtime/foldleaf-entry.glb) | 9 个网格批次；门页各自可动；不含摄影机、摄影棚地面或灯；不依赖外部纹理 |
| 换馆名不改门 | [实例装配预设](runtime/matrix-research-entry.json)、[可编辑铭牌](model/matrix-marker.blend)、[独立铭牌 GLB](runtime/matrix-marker.glb) | 载入预设会把铭牌卡到门页，单载基础入口没有铭牌。铭牌不是屏幕图层或平面贴图 |
| 比较两套真实渲染 | [Blender 装配拍摄记录](renders/research-register.json)、[运行查看器/实拍口径](../viewer/README.md) | 比较同一装配和相机，先看形状、表面、接缝和遮挡。不能把 Cycles 图片当浏览器截图 |
| 查看米制坐标和导出自检 | [镜头与接口合同](runtime/entry-contract.json)、[几何/纹理/命中审计](runtime/export-audit.json) | 有实际三角面命中，不是量到物体中心；玻璃光学参数和表面族可追溯 |

## 零件在这里为什么长这样

- **门。** 两片门各有真实转轴、铰节、销、固定耳、视窗开口与双玻璃。拉手有回折的脚、接头和局部磨亮的铜圈，不靠高亮平贴代替轮廓。折面雨篷的排水唇衔接到分段门框；分缝、倒角和紧固件随斜视角变形。
- **窗。** 外压条、周圈密封、两层玻璃和坡形窗台有不同深度；窗后还有陈列托件和遮光构件。通过外压条稳住第一轮廓，通过烟青玻璃辨认后方构件。窗口不是直接挖穿背景，也没有用整张发光图片冒充内部房间。近景可辨窗框进深，但较暗环境里透视仍克制。
- **墙与接点。** 矿灰/骨白面板分缝后有暗衬；门窗交界是双耳、销轴与防尘帽组成的裸露接点。内六角紧固件有真实凹槽。琥珀只作小标，不代表知识状态或操作按钮。
- **门槛。** 踏面下有斜坡过渡，脚步接触带与边部保留差异。划痕和两条局部接触迹由[确定性程序](source/make_threshold.py)生成；[磨损遮罩](textures/G11_threshold_wear-mask.png)只控制踏面材质，不能全楼刷一遍。通过 [3.752 米辅助近景](renders/blender-threshold.png)可检查钢面与外侧石铺地的分界。
- **研究中心标识。** 实例 `math.matrix-multiplication.research-center.entry` 引用 `generic.foldleaf.library.entry`，并挂入识别件 `math.matrix-multiplication.research-center.identity`。47 个真实网格里有独立可选的 12 格浮雕、乘号、等号、边框与两只安装座。青色提示因子，铜色提示结果；不能把这块牌认成“用户已掌握矩阵乘法”。普通馆、数学域研究入口、E17 专题地标三者不混同。

## 装配与材质

米制。Blender 的 +Z 向上、门外向 −Y；导入 glTF 为 `(x,z,−y)`，门外向 +Z。基础件原点在局部门槛中心；插回 A4 普通馆的变换写在合同，不占用 E17 地块。两门页聚合网格各有自己的真转轴，不是整面墙动。铭牌实际父节点 `P01_RightLeaf`，同 `DOOR_R_Pivot`；局部平移 `[−1.015,2.91,−0.018]`、单位四元数、比例 1。在闭门姿态，铭牌根世界坐标为 `[1.12,2.91,0.114]` 米（glTF）。牌面 0.960×0.345 米，随右门页移动。

骨白结构皮 M03、石墨 M05、拉丝钢 M06、古铜 M07、玉青 M09 直接引用[共用材质族](../materials/family.json)。1m/UV 平铺；颜色图为 sRGB，法线为 OpenGL +Y，ORM 三通道为 AO/粗糙度/金属度。窗使用单独两组有 transmission/IOR 的介质着色，不能在移植时当成深色不透明玻璃。只有 G11 踏面用本地 1024×256 三张图；磨损遮罩作为可编辑依据保留，不多占一个运行时纹理。铭牌的五种 PBR 材质都是常数，不含图片；GLB 删掉了无人使用的 UV 通道，原生文件中仍保留可编辑 UV。

## 同机位复核

| 镜头 | 高模首个实体 | 运行首个实体 | 读图目标 |
|---|---|---|---|
| 正面 `CAM_front` | 左门页立料 `Leaf vertical extrusion.001`，4.27292 m | `P01_LeftLeaf.surface`，4.28158 m | 立料边、铜拉手、铭牌；铭牌在 960×640 图中约占 x=603–774、y=152–222 |
| 斜侧 `CAM_oblique` | 窗外压条 `Glazing cap face.001`，4.60307 m | `W01_FixedCassette.surface`，4.60307 m | 双层进深、压条与墙接点；铭牌应在画幅左边界之外 |

两相机水平视场 63°、垂直 44.443°、画幅 960×640。正面 **8.658 mm** 的差来自射线擦过 18 mm 门页立料的倒角：高模用四段弧面，导出候选减少倒角段数；两个射线都在同一局部构件上。没有把相机往前挪来凑相同距离。斜侧两数误差低于 0.001 mm。定位、up 向量和命中点见 JSON；广角总装约 16.57 m，只用于认部件，不能当作 3–5 m 近检。

两张原生研究实例图统一使用 Cycles CPU、16 samples、AgX、0 EV；日光为 glTF 向光方向 (−5,9,7) 归一化，白光，Blender 强度 3、角度 6°；中性环境强度 0.48。实时引擎对环境积分、透光与阴影不同，不要求逐像素等色。模板原图可见[正](renders/blender-front.png)/[斜](renders/blender-oblique.png)，不拿裸模板图替代装牌后的对照。模板四张的渲染登记保留了拍摄时原生文件的 SHA；后续只因把修好的低模嵌入同一文件而改变原生文件 SHA。研究原图也保留拍摄时的铭牌导出 SHA；发货版本仅丢弃从未被使用的 UV，未更改原生形体、材质、姿态或拍摄图像。

## 从原生文件干净重导

Blender **5.3.1**。下面用 `blender` 表示该版本可执行文件；工作目录是本 README 所在的 generic/。要避免覆盖正在交付的文件，可先复制到空临时目录。一进程、两 CPU 线程串行即可，导出不需要 GPU、网络、A4 文件或查看器。

~~~powershell
# 只需对应已保存的 .blend 与导出脚本。out 可指向新建空目录。
blender --factory-startup --disable-autoexec -b -t 2 model/foldleaf-entry-hi.blend --python-exit-code 9 -P source/export_entry.py -- --out runtime/foldleaf-entry.glb
blender --factory-startup --disable-autoexec -b -t 2 model/matrix-marker.blend --python-exit-code 9 -P source/export_matrix_marker.py -- --out runtime/matrix-marker.glb
~~~

若**编辑了高模**，先对工作副本执行一次以下冻结步骤，再照上段导出。只有维护者需要运行 `--freeze-native`；它在副本中保存已三角化、带法线与冻结 UV 的 `A5_GLB_RUNTIME_ONLY` 场景，与保留修改器的高模并存，不把修改器应用到作者的门窗模型。高模签名失配会拒绝普通导出，以免从旧低模悄悄发布。

~~~powershell
blender -b -t 2 model/foldleaf-entry-hi.blend --python-exit-code 9 -P source/export_entry.py -- --freeze-native model/foldleaf-entry-hi.blend
~~~

要从脚本重建作品而非只导出，请先复制完整目录和相邻的 `materials/maps/`。踏面图生成需要 Python、NumPy 与 Pillow；Blender 用自身 Python。先重建高模，再冻结、导出，最后复拍。原生 .blend 文件含 Blender 本身的保存信息，不承诺全新建模时 .blend 容器逐字节相同；核对交付用 GLB 和有意义的几何。

~~~powershell
python source/make_threshold.py
blender -b -t 2 --python-exit-code 9 -P source/build_entry.py -- --no-render --samples 16
# 接着执行上面的 --freeze-native，再导出 foldleaf-entry.glb
blender -b -t 2 --python-exit-code 9 -P source/build_matrix_marker.py
blender -b -t 2 model/foldleaf-entry-hi.blend --python-exit-code 9 -P source/render_views.py -- --views front oblique assembly threshold --out-dir renders --threads 2 --samples 16
blender -b -t 2 model/foldleaf-entry-hi.blend --python-exit-code 9 -P source/render_matrix_views.py -- --samples 16 --threads 2
~~~

## 冻结线与复验结果

| 文件 | SHA-256 |
|---|---|
| 基础高模 + 低模源 `foldleaf-entry-hi.blend` | `db0602c94ab95b1665d10d81f212e1523d3eee6c4c22f3224399c53208ba0219` |
| `foldleaf-entry.glb`（6,717,540 B） | `eeb43663b474580341a59b642ce5759cd02bc3e2e87b754c566379de453982a6` |
| `matrix-marker.glb`（994,952 B） | `f28d6058346454f9ce572e6e4b6678e5d814edbab5d96381f5f6a7ae6ee1834a` |
| `matrix-research-entry.json` | `603806257670fe7e77d9d099bd0c933670e3de52112b75a7e57975ac37b9f513` |

基模 **136,196 高模三角 → 35,280 运行三角**。44 个材质图元均含 UV 与切线，18 张图实际打包并在表面引用。低模去除 224 个零或接近零面积面；UV 冻结格 1/65,536，最大 1024 纹素图上误差 ≤0.007813 纹素。最终没有零面积面、零长切线或坍缩 UV 面。[审计文件](runtime/export-audit.json)列出修复数和最差误差。独立验收从指定原生文件与唯一导出脚本在干净环境重导，基模和铭牌都与上表**逐字节相同**；铭牌从零生成脚本重跑，其导出件和装配 JSON 也逐字节重现。

若要亲自复跑严格比较，执行 `python source/verify_delivery.py --blender blender`。它会创建四个空输入/输出目录、启动两个独立 Blender 进程，分别只给一个原生文件和一个导出脚本；在全新字节与交付件完全一致时才返回成功。见[本机重导回执](runtime/clean-repro.json)与[可再运行的验证器](source/verify_delivery.py)。

这些结果说明此部件可复导；不证明目标游戏已经在 2560×1600 达到 30 fps，也不能代替查看器来源相机的实际成像或人对风格的验收。本样件几何、浮雕图形、相机、纹理和生成脚本都是本项目原创，未引入现成模型、字体、商标图或素材商店贴图；随[项目许可证](../../../../../LICENSE)及 [A5 来源与权利说明](../origin-and-rights.md)管理。
