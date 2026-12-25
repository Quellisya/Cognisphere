# C6 / #96 + #124 · 同一向导，真实三态视觉接入

**制作范围：实际产品向导视觉组件与原 A7 素材的按需加载。** 本目录仅说明视觉资产及组件级测试，不能代替 C6 真实业务、记忆权限、跨会话恢复、实际浏览器视觉验收或 G2 签收。

## 原身份与资源保留

- [A7 三态制作卡](../../A7/guide/brief.md)、[模型与原始合同](../../A7/guide/README.md)、[A7 manifest](../../A7/guide/manifest.json)。原造型“潮翼”是视觉族，而不是用户的姓名、独立人格、知识星系、管理恒星或认知核心。三个原生 GLB、可编辑 `guide-editable.blend`、Blender 源 `build.py` 保持原样。
- A7真实图像：[实体](../../A7/runtime/results/webgpu-world-01/guide-solid.png)、[全息](../../A7/runtime/results/webgpu-world-01/guide-hologram.png)、[原3D图标](../../A7/runtime/results/webgpu-world-01/guide-icon.png)。C6轻量体和线框图标分别依据原翼片、灯眼、暗环、非对称尾部和青色骨架绘制，而非替换为通用星形/新角色。参考 [A2 统一表现](../../A2/guide/README.md) 与 [G1 视觉生产路线](../../G1/visual-production-roadmap.md)、[五段式艺术提示](../../../ART_PROMPT_GUIDE.md)。
- [C6GuideVisual.tsx](../../../../../frontend/src/C6GuideVisual.tsx) 原创、可编辑内嵌矢量与受控三态组件；[样式](../../../../../frontend/src/c6-guide-visual.css) 采用共用玻璃视觉、读写稳定底色、明确按钮选中、聚焦和低透明模式。[C6GuideModel.tsx](../../../../../frontend/src/C6GuideModel.tsx) 为原始 A7 GLB 的独立可旋转实际模型视窗。[C6GuideVisual.test.tsx](../../../../../frontend/src/C6GuideVisual.test.tsx) 验证视觉切换、同身份、按需加载及草稿互不影响。

|状态|轻量界面（默认无3D）|仅经显式3D启用|素材|
|---|---|---|---|
|icon 简化图标|32–48px 轻量 SVG：双翼、暖瞳、暗材质与单尾|仍使用同一轻量图标，无需载入小型GLB|A7 原 icon GLB 与源继续保留；产品 SVG 不冒充该模型渲染|
|hologram 全息投影|纯 SVG 保留同眼、翼缘、扫描弧，于局部玻璃浮层|选中后按需加载 A7 原 hologram GLB，真实深度与旋转|115,876 bytes A7 original hash 26b4e291…|
|solid 实体向导|未启用 3D 不请求 GLB，回退同身份图标|选择后按需加载 A7 原 solid GLB，实体与原原生动画|210,988 bytes A7 original hash 4fd15c50…|

轻量组件从不导入 Three/GLTFLoader 模块。仅当宿主实际允许显式3D外观且用户选择 solid/hologram，才渲染 React.lazy 的独立模块。实际模型视窗独立于知识/宇宙相机，可使用鼠标/键盘或按钮旋转和重置。原 A7 动画片段低频使用；系统减少动态时冻结 t=0、离开视口/文档隐藏时停止动画，切换/退出清理渲染器、几何和动画。若 WebGL 或资源失败诚实显示轻量回退，不声称实际模型已绘制。用于实机检查的 `data-c6-guide-model-drawn=true` 直接由真实 A7 mesh 的 onAfterRender 触发。

## 五段制作输入

1. **场景与建模**：原 A7 小于一米微型浮游机械向导作为同一身份。实体可在用户明确开启3D外观时旋转检查；全息在阅读、工作台与对话中作为独立小型浮层；简化图标默认用于入口、聊天、轻量学习。不自动覆盖原文、改变主视角或新增导航业务对象。
2. **风格**：保留原 A7 骨白陶瓷、墨蓝底盘、青色翼、琥珀灯眼与青铜轴；精致克制的科技微缩造型。玻璃面板仅坐落实际界面；低透明阅读模式保持稳定底色，无巨大光晕或闪烁，不抢知识内容。颜色外另用文字和边框显示已选状态。
3. **细节**：实体直接复用原 GLB，包含真实陶瓷盖板、承重翼肋、前眼框架、顶部信号鳍、背部能量尾与原装配；原模型并未重新导出。全息轻量 SVG 保留原线框翼、断续肋、窄空间扫描弧、原色暖眼和偏心尾；显式 3D 时使用原线框 GLB。图标保留两翼/两级明度/暖瞳/短尾且小屏可识别。用户改名从真实业务属性传入，不让造型增加身份；同一组件共享可访问名称、原身份标签、键盘焦点，不嵌死文本于艺术模型。宽窄视口玻璃面板均可读。
4. **动效**：轻量图标和轻量全息默认静止，减少动态与长时间学习友好；实际 A7 模型复用原完整动画片段，默认仅其自身小幅翼动和芯脉动，不影响学习界面。明确选择才显示并可关闭；显示时手动旋转局部模型，不移动知识宇宙。
5. **限制**：视觉组件只接受受控外观模式、显示姓名和显式许可；不读写用户设置信息、记忆、草稿、知识证据、权限、服务或模型调用，外观切换不是授权。所有 SVG 路径可改，无网络贴图或新 GLB；不改变原 A7 源资产、GLB 身份或历史。默认及轻量全息不得启动 WebGL/WebGPU/加载GLB。C6 实际集成还需验证真实图标/全息/实体同一向导及输入草稿、权限和历史不受影响；此处不是业务或 G2 签收。

## 受控接口

```tsx
<C6GuideBadge name={name} decorative={false} />
<C6GuideVisual form={form} name={name} allow3D={explicit3DAllowed}
  onFormChange={setForm}/>
```

`C6GuideForm='icon'|'hologram'|'solid'`。当前业务向导显示名称由宿主真实用户设置提供，初始默认“认知向导”。`C6_GUIDE_ID='guide.workspace'` 来自 A7视觉身份，不能作为权限或业务授权键。
供实际回归：`data-c6-guide-identity`、`data-c6-guide-form`、`data-c6-guide-requested-form`、`data-c6-guide-3d`；实际模型 `data-c6-guide-model-form/state/drawn`、`data-c6-guide-asset`，真实显示由 mesh 渲染回调触发，与静态图标明确区分。

## 组件与资产检查

`cd frontend; npx vitest run src/C6GuideVisual.test.tsx --environment jsdom`：**3/3**。验证默认图标、轻量全息、改名/模式切换同一身份、禁用情况下 solid 诚实回退且从未加载模型；显式许可选择真实懒加载模块、切回 icon 取消显示、同一草稿保留；SVG 可访问名称、装饰 aria-hidden 和实例唯一渐变。测试使用模型加载 mock 来确认动态导入边界，不宣称实际3D绘制。原资产 SHA256 与 A7 manifest 完全一致，见 [source-audit.json](source-audit.json)。未执行 Blender/另构建/GPU。
