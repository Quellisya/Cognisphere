# 知穹近景共用材质｜cognisphere.surface-kit 0.1.0
A5 / #117。为子午环近件 `landmark.ai.core.ring-bay@0.1.0` 与通用研究馆近件 `generic.foldleaf.library.entry@0.1.0` 提供可编辑、可重建的一套表面，不新增城市、天气系统或最终引擎选型。**[先看八材质标定台](palette-studio.png)**。这是同灯离线对照，不是实时样件通关截图。

## 使用入口
- [family.json](family.json)：8 个正式材质号、基准色、粗糙/金属因子、每张文件路径、字节数和 SHA-256。承接 [A4 子午环原始色表](../../A4/landmark/make_landmark.py)；**M09 是玉青副壳，M10 才是琥珀点标**。
- [generate_maps.py](generate_maps.py)：周期值噪声、定向刻纹与毫米级高程变为原始色/切线法线/粗糙场；无第三方扫描、照片、模型或外部生成服务。生成器是可编辑着色源，不是从展示 JPG 反推的贴图。
- [blender_materials.py](blender_materials.py)：把三张 PNG 接入 Principled BSDF，并内嵌在 .blend，使用专门的 Occlusion 输出导出 AO，不把遮蔽乘进底色。[surface-studio.blend](surface-studio.blend) 可改源图连接、灯、袖面和样件；[surface-probe.glb](surface-probe.glb) 是可二次加载的标定件，区别于两个正式近件。
- [make_studio.py](make_studio.py)：生成两套实际米制几何、四盏灯、镜头与可移植 GLB；[verify_kit.py](verify_kit.py) 与 [verification.json](verification.json) 对照重建与实测。实际建筑样板见上级的[流程文件](../pipeline-contract.md)，不是这个色卡模型。

## 真实尺度与贴图约定
每族三张 RGB8 PNG，512×512；UV0 中一个单位覆盖 1 m，即 **512 texel/m、每 texel 约 1.95 mm**。这是近件底材密度，不会绘出亚像素的真实丝缕，锐利的槽、倒角、密封环、门缝由样件真实建模。M06、M07 的碎纹沿 +U 拉长，门槛将其对到本地 X，弧形承压面则令 U 沿切向。U/V 必须跟随真实尺并避免负比例翻镜。模型在 Blender 为米制 +Z，glTF 导出 +Y；坐标系转换不等于翻转正常贴图绿色。

|图/通道|如何读取|不能怎么用|
|---|---|---|
|`*_basecolor.png`|sRGB RGB 进 Base Color，本色含极轻的矿物/涂层变化。|不烘主光、阴影、发光、雨后反射或学习状态；不按线性 RGB 误读。|
|`*_normal.png`|Non-Color；切线坐标 +X 向 U、+Y 向 V、+Z 离开表面，OpenGL +Y。红绿编码倾角，蓝保持面外；强度 1。|不使用 DirectX −Y 设置，不当普通颜色图，不把强度翻倍抹掉外形。|
|`*_orm.png`|Non-Color；R 为接近白的微遮蔽，G 粗糙度，B 金属度。glTF 中同一纹理索引用作 occlusionTexture 与 metallicRoughnessTexture。|R 不是 roughness；读图时 roughnessFactor/metallicFactor 默认 1，不再乘色表均值。|
|`variants/M06_contact_mask.png`|单通道线性局部抛光范围，0 不变，1 是反复接触区。变体三张图只给实名接触面；CLAMP，不在全楼平铺。|不是全表面“做旧”开关，不是湿度、建筑等级或理解度。|

|号 / 表面|sRGB 基准|粗糙 / 金属中值目标|应用|
|---|---|---|---|
|M02 矿物基体|#9CA8A3|.67 / .00|台基、支承；最强的细颗粒，不要当发白噪点。|
|M03 骨白矿物涂层|#E9DECA|.32 / .01|门套、装甲、构筑面板；完好漆面按介电层，不因下面有金属就整块做金属。|
|M05 石墨粉末涂层|#263841|.44 / .03|深色支承、窗框，软高光略散。|
|M06 定向拉丝钢|#9FAEAF|.29 / .94|机械光边、通用馆门槛钢压条。纹理向 U 沿伸。|
|M07 亚光青铜轴套|#AE8760|.35 / .88|小拉手与轴套；不是建筑大面积镀金。|
|M08 烟青覆层|#24535D|.19 / .01|可独立启用 IOR 1.48、薄透射 0.15；不支持透射时返回同色保守的不透明基底。|
|M09 玉青副壳|#40717A|.35 / .04|不发光的普通次级壳面。|
|M10 琥珀定位条|#EEB368|.26 / .00|仅极少导向标记可另外发光。试片用强度 .30，通用面板不默认发光。|

## 一次照明，看出三种不同现象
[干态](calibration-dry.png)与[仅露天片受湿](calibration-exposed.png)用同一台相机、相同四灯/曝光和几何。后排是一条 2 m 钢尺形带，左右两个独立几何分片的 UV 在 U=1 相接；前排 **COVER** 是受保护的标准钢，**CONTACT** 是使用痕迹，**EXPOSED** 是同一块钢在干/湿条件下的变化。磨损只集中在约 6.48% 的试材面积（遮罩 >5%），主要改变粗糙/微法线，不涂大片灰白色。湿处理只把最后一片的粗糙度乘至 .52；不换纹理、不改变遮罩、不发放学习奖赏，也不是整座城市天气系统。展示板固定视角刻度仅供比较，不是地标一米或普楼三～五米的实际测距报告。

## 独立再现
先保留 `generate_maps.py` 和 Blender 两个脚本及仓库 LICENSE。普通 Python 使用 NumPy / Pillow；版本由 family.json 记录。Blender 可完全离线、CPU 执行；命令只在当前材料目录写输出。

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
python -B -X utf8 generate_maps.py
& 'E:\blender-5.3.1-windows-x64\blender.exe' --background --factory-startup --threads 4 --python-exit-code 13 --python make_studio.py -- --samples 20
python -B -X utf8 verify_kit.py --blender 'E:\blender-5.3.1-windows-x64\blender.exe'
```

复检器在自己新建的临时子目录重生全部 PNG，并可通过独立的 Blender 空场景再次导出。它从 GLB 二进制中提取每个材质引用的三张图逐像素与源比较，不把文件名或 Blender 截图当作入包证据；检查 UV0、切线、双用途 ORM，横跨接缝的数学周期/邻像素差、板面三角形 UV 面积比和 +Y 法线方向。相邻采样本来不应完全相同，所以不以强行复制末列作“无缝”证明。

**来源及界限。** 本目录模型、场景、贴图、源程序及渲染均为本项目原创，沿用仓库 [Apache-2.0 许可](../../../../../LICENSE)。Blender / NumPy / Pillow 是制作工具，没打包第三方艺术内容；没有从 A3 参考图提取贴图。格式核对参见 [Khronos glTF 2.0 材质规范](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#materials) 与 [Blender glTF 导出说明](https://docs.blender.org/manual/en/latest/addons/import_export/scene_gltf2.html)。这是 **A5 原材和制程验证**；实时双资产、浏览器机型、实际镜头距离及创造者审美另验，不以离线棚拍代替。

### 此次实际结果与检查边界
- 打开[接缝与受湿图板](tile-and-exposure.jpg)：上排不带物理边缘，斜光横跨 U=1，直接检查贴图；下排是同一 Blender 摄影机的真实分体试片，边缘的亮线是厚度／倒角反光，不拿它混充 UV 证明。[出图程序](draw_tile_audit.py)直接使用原始色、法线与 ORM。
- 2026-12-23 本机 Blender 5.3.1：八材质展台源文件含 **27 张 packed 图、零外部库**。实际原帧均 1440×900、20 samples、Cycles CPU。受湿与干态保持同四盏灯、相机和几何；4.502% 像素有任一 RGB 通道相差至少 8/255。缺帧续拍限 CPU 两线程，没有降低采样、纹理或分辨率；此数字不是 G0 全景帧率。
- 第一次独立重导暴露了目标清晰的问题：自动生成的侧缘曾有 1,504/3,232 个三角面 UV 退化。现在 [export_probe.py](export_probe.py) 从原件实有的三角形、外形及角法线出发，只给厚度和倒角必要的局部米制展开，不把板换成另一模型。修后检查 **3,232/3,232 面 UV 非退化**，最小 UV/实物面积比 0.8392，大面中值 1.0。通过[逐角点/节点比较器](compare_exports.py)后，独立工厂重导的 GLB 和基准 GLB **整文件 SHA-256 均为 11086884c320dd94086e72495f58aea3a4a8a2b3a831923d1f6a507ae4d54c15**。28 张 PNG 与 family.json 逐字节相同；GLB 中 24 个贴图角色逐像素相同。
- 使用遮罩定量边界：解析零值的五像素边带与未磨损原片完全一致；236 千量级的非磨损区不能因量化而被当作大面积磨损。8 位遮罩中共有 **233,779** 个舍入为零的像素，原浮点遮罩极小但仍非零时，224 个像素的粗糙度差 1/255，其余不变。实际磨损中心粗糙度约为原来的 55%。只用 [verification.json](verification.json) 所列数字，不把舍入叫作彻底不同的材质。
- [实际双样件逐槽证据](assets-verified.json)与[核验源码](check_asset_materials.py)：遍历当前 glTF 场景的可达节点、网格及材质，按角色解码每张源图，比较所有 RGB 像素；同时记是否使用 UV0、切线及同索引 AO，不以文件名当作通过。可重复：`python -B check_asset_materials.py --asset ../generic/runtime/foldleaf-entry.glb --asset ../landmark/landmark-junction.glb --out assets-verified.json`。近件的自制密封、门槛磨迹或透明层是额外材料，不被冒称为共用库。两建筑的浏览器、距离、交互及独立审查结论仍见上级模块。
