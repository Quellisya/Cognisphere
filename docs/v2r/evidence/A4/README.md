# A4 · 潮汐学城原创设定集

**从这里打开：[九页 PDF](creator-preview.pdf)** ｜ [完全离线 HTML 图册](creator-preview.html)。这两份是便携预览；精读门窗毫米标注请打开下面的原始大图或 SVG。A4 是制作概念，不是成品界面、游戏录像或 G0 美术通过。

| 想看什么 | 从哪张图开始 | 对照要点 |
| --- | --- | --- |
| 山谷怎样把人引到中央巨构 | [轨道定位册](city/README.md) → [海湾／山脊全景](city/v05-ai.png) → [南轴低空](city/v06-ai.png)；[同地形的通用文明](city/v05-generic.png) · [北向平面](city/plan-north.png) | 远处认海湾和双脊，近处认三环、双支座与低阶台基。通用中央公共中庭与街区折页馆是两栋建筑。 |
| 专属地标究竟有几层 | [构图草模](landmark/hero.png) · [正](landmark/front.png) / [侧](landmark/side.png) / [后](landmark/back.png) / [俯](landmark/top.png) · [节点放大](landmark/joint.png) / [部件与真实剖切板](landmark/assembly-board.png) / [专属构造详册](landmark/landmark.md) | 三个不同倾角的环是独立几何。投影重叠不等于实体穿插；静帧不等于已经通过动画或动力学验收。 |
| 通用建筑的窗是否真的有厚度 | [三折轮廓](generic/plates/01-form.png) · [四个正交方向](generic/plates/02-orthographic.png) · [门窗拆解](generic/plates/03-assemblies.png) · **[实际剖切 SVG](generic/plates/04-sections.svg)** | 跟着剖线看门框、钢托、两片玻璃和密封的位置。门、窗檐下与露天饰面的湿润、磨损位置不同。详见[折页馆交接](generic/README.md)与[在城市中的实际放置](city/generic-detail.png)。 |
| 单恒星如何发展而不“升星” | [同机位：初生与繁荣](growth/S01-system.png) · [东台地五个阶段和装饰反例](growth/S02-site.png) · [城市中同锚点的楼](city/e17-detail.png) · [逐项依据](growth/growth.md) | 星与行星身份不变；待建不动土，首次核验后才施工，真实实践支持独立设施；装饰不记掌握。 |
| 人如何从空图建星、打开知识 | [K01 空图／普通对话／选择性收录](direction/K01-first-orbit.png) · [K02 原位／独立知识场／专注阅读](direction/K02-read-the-building.png) | 个人核心是折面晶种，不是领域恒星或城市机械球。K02 左格取自 S02 第 4 格的同一原始矢量子树，不另找一栋楼“演”注意力机制。 |
| 如何接手或反查图源 | [共同尺度与材质规范](design-contract.md) · [研究范围与测试](report.md) · [A3 前置原作](../A3/references.md) | A3 用公开原作作参考；A4 图、草模和界面为本项目原创，未把他人素材作贴图或运行资产。 |

### 可编辑源文件

- [整座滨海城概念场景](city/bay-study.blend) 与[城市生成稿](city/city_blender.py)；
- [机械环源场景](landmark/meridian-loom.blend) 与[环段制作稿](landmark/make_landmark.py)；
- [折页馆源场景](generic/model/foldleaf-v01.blend) 与[组件制作稿](generic/source/build_folio.py)；
- [S01 系统](growth/S01-system.svg)、[S02 地块](growth/S02-site.svg)、[K01 首次入口](direction/K01-first-orbit.svg)、[K02 知识空间](direction/K02-read-the-building.svg) 均可编辑。
- [组合板生成器](direction/make_handbook.py) 只读取同目录树内的原创图片；[跨图结构核验](direction/verify_handoff.py)仅读取，不改项目。
