# A10 关系图层、临时航线与备考视图

范围：#122 的 JR91/JR103 合成样板。以下模块只画关系及交互提示，**不连接业务存档、权限检查服务、掌握记录或 AI**。A10 总运行器拥有实际摄像机、访问栈、状态标签和截图；本目录不假造实机报告或创作者验收。

## 三种可读的线

| 图层 | 三维几何和图标 | 出现时机 | 关掉之后 |
| --- | --- | --- | --- |
| 正式知识航道 | 两条并行连续细轨和中段菱形，带「正式航道／正式关联」贴签 | 打开正式层，且这条边在隔离输入内已授权且有独立证据 ID；地表选中建筑后只突出其一跳已确认关联 | 只隐藏画法，不删除定义 |
| 临时自由跃迁 | 短点划线、末段两对指向箭头，带「临时跃迁」贴签 | 用户明确选了既有目标。人工智能星系 G-AI 与计算机系统星系 G-SYSTEMS 没有正式边，也能出现临时线 | 图层关闭只隐藏；完成或取消由运行器清除临时状态，不建边 |
| 编号学习路线 | 较粗的长实段与短缺口、方框站标、01／02／03 编号及建筑名称 | 在地表启动「机器学习期末复习」聚焦后，依次高亮矩阵乘法、注意力机制、Transformer。对照馆可作为非目标，用真实材质弱化而不移位 | 关闭图层不自动结束聚焦；退出才恢复正式观图状态及真实原相机，由导航栈执行 |
| 待复核、候选 | 局部三角警记 / 空心标记，明确写「待复核」或「候选 · 未收录」 | 查看相关实体时提示。没有贯通正式光路，不加入一跳正式高亮或准备任务依据 | 既有标识保留于只读数据，不新增、升级、自动删边；不计入获准数 |

每条线由世界坐标的独立管段、包边及几何记号绘制，不受部分图形驱动仅支持 1 像素线宽限制；球面坐标继续用 A8 world API，地表实际位置取自 A9 site-plan。正式、临时、计划、待查是不同对象，不用更艳的颜色冒充关系状态。灰度检查见真实线型和投影视角；开关图例也用独立线型和符号。高亮的辅助形状不改变实体碰撞、拾取位置、建筑材质原值或正式关系。

## 接入

<pre><code>import {createRelations, SURFACE_ANCHORS} from '../relations/relations.mjs';
const rel = createRelations({THREE:T});
rel.setAnchors('universe', universe.targets.map(t => ({
  id:t.id, name:t.label, position:t.object.position.toArray(), status:'formal'
})));
rel.setAnchors('galaxy', galaxy.targets.map(t => ({
  id:t.id, name:t.label, position:t.object.position.toArray(), status:'formal'
})));
rel.setAnchors('surface', SURFACE_ANCHORS.map(a => ({
  ...a, position:planetPoint(a.x,sampleTerrain(a.x,a.z).height+6,a.z)
})));
rel.setScope('surface'); activeScene.add(rel.root);
rel.mountLabels(positionedStage, canvas); // CSP-local CSS, no clickable data behind labels
rel.updateLabels(activeCamera);          // after real camera projection
</code></pre>

- Three WebGPU 包沿用 A6，兼容的 WebGL2 另用 A8 包。应用先加载本地 [relations.css](relations.css)；精确复拍可加 .a10-color-neutral-view 到场景画布使底图同时灰化，也要调用 setGrayscale(true) 使几何和标签自身在灰度下可核验。
- setScope 与 activeScene.add(rel.root) 一起切换当前层。可一次登记完各层合成锚点；setAnchors 再次给出相同输入可安全重放，试图通过同一层登记改变位置会拒绝。如完整真正换场景的对象列表不同，留用已登记配对锚点或在新的实例登记，不把加载成另一层伪称为原布局不变。没有内置的移动、改名、写边或进度提交入口。对测量用世界坐标不分配与挪位。
- select(id|null) 同步选择；relationsFor(id) 提供详情行、严格区分 confirmed / review。inspect().relatedIds 只含授权的一跳目标，不把待查或学习路径升级为已知。G-AI → G-MATH 的宇宙主航道为只读合成聚合条目；无关联 G-SYSTEMS 依旧能跳转。进入单一星系、地表或由空间退出时由本体导航处理相机位置，关系组件清除或呈现正确层级，不能替代实际访问历史。
- setLayer('formal'|'free'|'study', bool) 操作独立（free 等同内部 jump）。setJump(fromId,toId) 只画已登记实际目标，完成后 clearJump()；未知／候选目标不伪造成正式或自由跃迁线路。实际点击、飞行的前后回执由运行器保留。
- enterFocus('exam-review')／exitFocus() 只改变投影。进入前捕获亲自访问的摄像机、投影、筛选和当前选择；用 inspect().focus.relevantIds 让运行器弱化不相关的真实建筑，退出由拥有访问栈的导航控制器复原。不要用相似建筑重建一个伪造原机位；不要回滚由真实学习产生的合法记录。此样板不产生学习记录。
- 自带 mountControls(host,{onFocusChange,onLayerChange}) 是可选视图；面板模块已有自己的入口时不重复挂载。通用可测试选择器：input[data-a10-line-layer="formal"] / "free" / "study"，button[data-a10-focus="enter"] / "exit"。Label 层使用 [data-a10-relation-label="formal"] / "jump" / "study" / "review" / "candidate"，data-a10-relation-id 给予原显示对象 ID。
- await fingerprints() 独立计算只读场景定义和全部位置映射的 SHA-256，另报 edgeIds、relationshipCount、approvedCount、positionIds；inspect() 返回实际世界几何顶点/段数、可见图层、焦点、计划、临时状态和实际已投影标签坐标，**哈希不包含摄像机、开关与计划状态**。硬件回执还须比较导航保存的摄像机原始数值、实际模型变换和图层状态；不能只比较自家的局部哈希。
- dispose() 释放几何、材质与 DOM，不接触业务状态。

## 复算与浏览器取证

从仓库根运行：

    node --test docs/v2r/evidence/A10/relations/test-relations.mjs

11 项纯 CPU 测试采用两版真实 Three `BufferGeometry`、相机投影及可控最小 DOM 夹具。包括：确认边授权门槛、正式/待查/候选视觉与语义区别、真实双轨/点划/长划几何、灰度色差和非颜色线型／编号、未知身份拒绝、不连航道的双星系、三过滤开关、备考临时聚焦、转换前后 SHA 及前后端标识、屏幕后标签声明。CPU 只检查代码和已生成几何，不是 GPU 画面、飞行、A10 或 G0 验收。

建议保留以下真实 2560×1600 回执：

1. 由宇宙选中人工智能，再从它发起到 G-SYSTEMS 的实际导航。取临时断续箭头出现时截图与路由完成后截图；已确认的 AI—数学双轨仍有自己的状态，交互未增加关系数。
2. 在近地实际拾取注意力机制，验证正式一阶矩阵关联、高亮符和独立待复核状态；可展开详情。待查只有局部图标，不能出现貌似确认光路。
3. 记录地表投影/布局/相机/选中实体状态，进入备考，观察 01/02/03 及无关建筑弱化。见证相机可取约 x=-30、y=235、z=680 望向 x=-38、y=20、z=-68，仅用于辨识灰度线，不当作自由航线证据。可在此临时选对照馆→Transformer 与数学关联同时可见。依次关开三层，分别保存真实截图和实际图层状态；最后退出，核对位置的 SHA、获准边和真实物件变换/相机恢复。
4. 核对截图本身、实际 draw buffer 与显式后端日志；保留界面操作回执，不用预录/画好的示意图冒充 WebGPU 状态。

只需真实运行器调度 GPU；本模块未争用该设备队列。
