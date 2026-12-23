# A3 界面原作对照：从星图到阅读，再到建图提案

归属：G0-A3 / #115。索引编号 UI-01～UI-06；UI-04 分为空间与对象两张观察卡。这里是用于创造者查图的**参考证据**，不是知穹界面设计稿，也不是 A2、A4 或 G0 的验收结果。2026-12-23 核对官方作品页；对下列十幅「已看原图」另从发布者图片地址取原始字节，解码看图，核对图中布局并记录尺寸与 SHA-256（见末表）。未下载、入库或获得任何第三方图像、模型、UI 素材的再分发许可。

## 顺着同一条旅程看六景

| 六景与机位 | 纸上并排看什么 | 一眼判断读对没有 |
| --- | --- | --- |
| ① V01 空白个人宇宙 | UI-01 的暗色底板与 UI-02 的深空留白。只画认知核心、工作区名、向导和独立手动创建入口。 | 即使跳过向导也知道从哪里开始；参考中的行星和节点不搬进空宇宙。 |
| ② V02 已有星系 | UI-02 从上方斜看轨道与标签；UI-03 对照中央选点较清楚的相邻连线与退淡的外围网络。 | 读得出人工智能星系的恒星和所属行星；未收录候选不与既有对象混淆，筛选不移动手排位置。 |
| ③ V03 星球轨道 | UI-02 对照星系斜俯视与跟随单个目标的视图。 | 轨道以同一球体为主，能找出聚落、进入自由飞行及返回入口；不是点一下就在地图上弹详情。 |
| ④ V04～V06 飞入聚落 | UI-02 低空观察的操作证据只用来讨论方向、高度和退出；UI-01 对照哪些临时说明适合悬浮。 | 经过大气层、滨海城市到低空，地平线和地标连续；用户可改航向，HUD 不挤走风景。 |
| ⑤ V07～V10 建筑、空间与纯净阅读 | UI-03 → UI-04A → UI-04B → UI-05：一阶连接、就地聚焦、独立领域空间、平面正文分开比较。 | 点「注意力机制」仍在地表；主动展开才进入空间；阅读时可以专心看定义／笔记，退出能回原建筑和镜头。 |
| ⑥ V11～V12 独立向导与建图提案 | UI-06 对照输入及上下文附件、单独列出的变更与审查动作；这些不是同一类对象。 | V11 的单一输入可收起续谈；V12 能辨认这次将新增／复用／挂起什么，取消不改变星图。 |

## UI-01｜暗色玻璃应该放在哪里

- **原作与类型：** Microsoft Windows / Fluent，官方设计指引中的材质样例，**不是产品场景截屏**。[Acrylic material 原作页](https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic) → *Acrylic in dark theme*；[已看原图：海岸日落前的暗色矩形样片](https://learn.microsoft.com/en-us/windows/apps/design/style/images/acrylic-dark-theme-base.png)。
- **视图／观察：** 日落海岸的天空、岩石和浪线在矩形外仍清晰；中央覆上一块横向暗色矩形，里面还有大片暖光和深色轮廓，却看不清浪线。原作另区分覆盖内容的临时面板与适合不透明的长期分栏。
- **取／舍：** 在 V01/V11 给临时浮层读出「属于这片星空」的上下文；长内容和审批文字使用安静、对比稳定的底板。设想同一段字依次经过星核高光和暗区，仍应可读；关闭透明度后仍分得清主次。不拷 WinUI 组件，不把每张卡叠一层玻璃，不让状态只靠透明度。

## UI-02｜星系远景与低空机位不是同一张壁纸

- **原作与类型：** NASA / NASA’s Eyes；[官方作品原页，Eyes on the Solar System 配图](https://science.nasa.gov/planetary-science/resources/)；[已看原图：内太阳系轨道](https://science.nasa.gov/wp-content/uploads/2024/08/eyes-screenshot-solarsystem.jpg?w=1024)。这是仿真应用画面，不是实拍宇宙、离线概念渲染或真实比例验收图。
- **视图／观察：** 左侧竖排四张活动卡，右侧黑色视窗的中心是太阳，水星、金星、地球、火星的细椭圆轨道与名字围绕它展开；地球附近还有航天器标注，文字显得密集。以此对比「哪些名字该随尺度出现」，而非把每条实际轨道当知识关系。知穹在 V02 借层次、遮挡与缩放后再给细节，不复制真实太阳系构成、轨道拟合、商标或 NASA 标签布局。
- **轨道／近地对照：** Jason Craig 的[火星跟随机位图页](https://science.nasa.gov/blogs/eyes/2026/05/14/psyche-mission-mars-flyby-event-added-to-eyes-on-the-solar-system-front-page/)在 *Camera is following Mars* 同段说明用户能解除跟随；[自由飞行图页](https://science.nasa.gov/blogs/eyes/2026/09/03/nasas-eyes-software-august-release-notes/)在 *Perseverance* 图注区说明近地自由机位可改变方向及高度。**两处核对原页和作者图注，未独立检查其图片像素，未实操实时应用。** 仅用于 V03～V06 的相机可控性对照，不证明知穹同球地形连续、实际帧率或触屏可用。NASA 素材须逐项看署名及限制，不能由「政府网站」推定全站可自由商用；见[官方媒体使用说明](https://www.nasa.gov/nasa-brand-center/images-and-media/)。

## UI-03｜只突出与当前建筑相关的关系

- **原作与类型：** Obsidian 官方帮助，[Graph view：操作及 Local Graph 一节](https://obsidian.md/help/plugins/graph)；[已看原图：官方文档库的图谱截图](https://raw.githubusercontent.com/obsidianmd/obsidian-help/master/en/Attachments/obsidian-graph-view.png)。
- **视图／观察：** 图为浅底，左栏是文件树，主画布中紫色 Start here 节点及向外的若干连线最清楚，外围网络与标签变淡；画面右侧没有展开的筛选设置。**它展示选点如何突出近邻，并非知穹场景，也不能仅凭这张图判断 local graph 深度。** 「本地关系图相对于当前笔记、深度可调」来自帮助正文，不是从截图猜出。
- **取／舍：** V07～V08 聚焦建筑时只强调一阶关联，V09 可进一步查询。用标签与线型区分正式关系、候选与临时学习路线；移除高亮不改实体坐标和关系。不引入力导自动重排，不按引用数给知识判定掌握，不把任意笔记链接认定为已核验关系。

## UI-04｜先聚焦对象，再主动进入独立空间

### UI-04A：对象上的短注不是专注阅读页

- **原作与类型：** Smithsonian Digitization Program Office，Voyager Story 作者工具。[Annotations Task 作品页](https://smithsonian.github.io/dpo-voyager/story/usage/annotations-task/)与[已看原图：左侧编辑树与右侧椅子构件标注](https://smithsonian.github.io/dpo-voyager/story/usage/annotations-task/annotations-task.jpg)；[Articles Task 作品页](https://smithsonian.github.io/dpo-voyager/story/articles-task/)与[已看原图：文章编辑器](https://smithsonian.github.io/dpo-voyager/story/articles-task/articles-editor.jpg)。都是真实工具截图；第二张是**编辑器**，不拿它充当阅读产品图。
- **视图／观察：** 标注图左侧是对象树与参数，右侧大视窗里是椅子构件的连接部位；「Ornament」小标签贴近装饰细节。底部编辑区不是面对读者的知识正文。另一张文章图上半是预览的 The Chair 图文，下半是带工具栏的文章编辑区；作者工具同时显示预览和编辑，不等于知穹的纯净阅读。取的是对象与解释的位置关系，不照搬面板左右方位；知穹详情可在右侧，不能误称参考图的检查栏在右侧。V07/V08 借「位置 → 详情」：在原地看注意力机制的位置、名称、与矩阵乘法的关系，详情不要遮住主体；短注不同时塞入原稿、证据和长对话。不要搬用标本、三维扫描、工具条和后台参数表。开源查看器不能代替展品的单项许可。

### UI-04B：独立知识空间不是建筑外壳内的走廊

- **原作与类型：** Google Arts & Culture 与 Mauritshuis（策展），介绍作者 Lucy Schwartz。[Meet Vermeer 原作介绍](https://blog.google/company-news/outreach-and-initiatives/arts-culture/art-gallery-your-pocket-see-vermeers-paintings-augmented-reality/)；[已看原图：虚拟展厅开顶斜俯视](https://storage.googleapis.com/gweb-uniblog-publish-prod/original_images/image2_zpNalzO.png)。这是官方发布的虚拟展厅效果图，**不是实景照片、双机位截图或实时交互证明**。从较高处斜俯看，浅色厚墙把空间分成几个相连的展间，画作悬在较暗的内壁；画面没有人物、手机边框或导航控件。
- **取／舍：** V09 可把概念和联系编成独特、可选对象的领域环境；「建筑详情 → 进入知识空间」应是明确动作，且可按真实来路退出。借展览如何让关联对象共处一室，不借实体博物馆装潢、不将 AR／摄像头／步行当入口，也不照搬任何画作、扫描、品牌与宣传构图。领域环境不是要建物理一致的完整室内；长文继续交给 V10。

## UI-05｜阅读时让世界暂时退场

- **原作与类型：** Microsoft Edge 支持，Immersive Reader。[官方说明中 Text preferences 和 Line focus 两节](https://support.microsoft.com/en-gb/education/learning-accelerators/use-immersive-reader-in-microsoft-edge-1)；[已看原图：字体与字距面板](https://support.microsoft.com/en-gb/education/learning-accelerators/media/textpreferencesir.png)、[已看原图：行聚焦](https://support.microsoft.com/en-gb/education/learning-accelerators/media/ir-line-focus.jpg)。截图来自已发布产品，不是独立 3D 场景。
- **视图／观察：** 第二张平视正文，中间一条横向亮带保留约三行文字，上下文仍看得见但被遮暗；第一张由独立控件调字号和间距，不借星空纹理区分段落。V10 应可关闭浮层，长段文字不随相机转动；标清「个人笔记／AI 笔记」，退出恢复原文的位置、再退出回到来处。行聚焦只是比较项，不新增必须实现的功能，不强制暗色、朗读或微软账户。

## UI-06｜向导谈话与整批授权是两个状态

- **原作与类型：** Microsoft / VS Code，Copilot 对话产品实截。[1.98 发布说明：Refined editor integration](https://code.visualstudio.com/updates/v1_98)与[已看原图：输入框、上下文、变更文件列表](https://code.visualstudio.com/assets/updates/1_98/copilot_edits_ui.png)；[Copilot harness 原始图页：Keep and Undo](https://code.visualstudio.com/blogs/2026/11/18/copilot-harness/)与[已看原图：另一版变更审查界面](https://code.visualstudio.com/assets/blogs/2026/11/18/keep-undo-changes.png)。
- **视图／观察：** 1.98 版上部明确写「1 file changed」：唯一变更文件是 chat.css，对应上方的 Keep／Undo。下部 Add Files 旁的 chatInputPart.ts、chatMarkdownContentPart.ts 是附加给对话的上下文，不是另外两个被修改的文件；再下方才是输入区。2026 年另一张原图列出六个变更文件，标题右侧有整批 Keep／Undo，styles.css 行有该项的操作；上下文输入在列表下方。两图不合成一个侧栏，也不是同一操作的连续截图。只借版面层级与逐项可查的粒度，不借其代码界面或 Copilot「先落盘、再保留或撤回」的语义。
- **V11 看意图：** 单一输入既能问「什么是注意力机制」也能请求建图。问定义只收到解释；明确请求 @Skill 后显示 Skill 与范围，可修改或暂存。侧栏收起，星图还能导航；对话和草稿回来仍在，不能把对话条数当作已建对象数。
- **V12 看承诺：** 显式「建立 CSAPP 星球并收录我选的知识」才进入整批预览，列复用／新建／无变化／待复核、依据、依赖和实际影响；可以只选独立项，冲突分支留下待确认。确认前不落正式对象；确认后用真实回执定位对象；暂停不是取消，取消不撤销已提交。普通建星保留旧规则，组合授权不得覆盖高影响项目。截图本身不证明这些行为；以本地规格与后续测试为准。

## 给创造者核对的四个停点

1. **V08 → V09：** 比较「建筑还在地表、短注就地打开」与「我主动进入另一种知识环境」两格。任何一格都不把单击建筑等同打开编辑器。
2. **V09 → V10：** 去掉星空、光路和粒子后，笔记归属、原文、返回和阅读位置还找得到吗？不能用视觉相似替代同一笔记身份。
3. **V11 → V12：** 用同一输入分别询问定义和要求批量建域；前者不出现「已创建」，后者在确认前没有新星。取消返回图仍不变。
4. **退回星图：** 候选聚焦、临时编号路线、学习结果互不冒充；退出后恢复同一焦点与机位。灰度、无透明和减少动效三种条件下仍能区分状态。A3 只让这些对照可复查，不能证明正式产品已通过。

## 母图复核记录

检查的是经正文链接取回的原图，仅在内存解码观察；SHA-256 用于将来核对同一版本，**不是授权或真实性证书**。两条只查 NASA 页面图注的资料不计入这十张。原作者可能更新服务器文件，散列改变时应重新看图，而非沿用下列观察。

| 原图（正文编号） | 像素宽 × 高 | SHA-256 |
| --- | --- | --- |
| UI-01 · acrylic-dark-theme-base.png | 800 × 450 | `1070c637e855c25267af0a4a22606c3253385f29070358919404742183e88b41` |
| UI-02 · eyes-screenshot-solarsystem.jpg?w=1024 | 1024 × 502 | `cfb6210a35bcfb6a58d9d8b1ea4c74b2bb62ce9449c0f801e2051230c63871e8` |
| UI-03 · obsidian-graph-view.png | 1989 × 1331 | `70d2b9f8aef3428fea490a9cdaf6fdc1b8071d95296b38d8e8d17c72a3e2f276` |
| UI-04A · annotations-task.jpg | 1296 × 839 | `9efdaae64c9e49e7ee3ca2536d922c1cc9e41da53a3beeb98700b425a619c0cc` |
| UI-04A · articles-editor.jpg | 1293 × 838 | `66d83be6c9aceb19d4c6cccc1521abed2aab650d21c2525b1f32068183969d6f` |
| UI-04B · image2_zpNalzO.png | 1574 × 1048 | `14927b8b57b8f1b142fa67b8694e705fe84bc337f89de5e6c72914574536844b` |
| UI-05 · textpreferencesir.png | 343 × 675 | `f1f377f8d312d6e0203c4a441e54a62b0c75ee7cb204715422cc7b04f02464a9` |
| UI-05 · ir-line-focus.jpg | 551 × 360 | `d129fac334d9ef1468942bcd550f0b27da47663cfa6387dd810105df22637159` |
| UI-06 · copilot_edits_ui.png | 500 × 237 | `af6c77c162cf5029a037e1fd2eb90aefcc64901e131e32cca1ba049f09496266` |
| UI-06 · keep-undo-changes.png | 827 × 444 | `b02644dba654eb2b8443b0f4e855ab889e643d007b1ba6148acab648d33320be` |

依据：[G0](../../G0.md)、[美术决定 M1–M30](../../ART_DECISIONS.md)、[视觉设计](../../VISUAL_DESIGN.md)、[交互规格](../../INTERACTION_SPEC.md)、[AI 向导](../../AI_SYSTEM.md)、[工具与 Skill 决策](../../TOOL_SKILL_REVIEW.md)。公开可访问不等于可搬运：以上均用链接回到发布者，未采用第三方图片作为样板资产；如将来需要复制，须另查图像、模型、商标与第三方权利。
