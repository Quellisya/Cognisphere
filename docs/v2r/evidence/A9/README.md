# A9｜潮弧共生带 · 动态文明与离线施工

这是 #121 的隔离可操作样板，用于查验建设资格、区域与实践差异、日后回归及独立账目。**不是个人宇宙、真实核验或 G0 创作者签收。** A9 复用 A8 的单球面、滨海地形、道路、海堤、视角约定及 A7 已验证的地标、研究设施、通用装配规则。扩充美术优先完整街区、用途差异、入口与街道衔接、可见设备与动效，不以多边形数量或过细局部为目标。

## 本机打开

```powershell
python -B -X utf8 docs/v2r/evidence/A9/runtime/serve.py --port 8139
```

访问 `http://127.0.0.1:8139/`。默认尝试原生 WebGPU，确实不支持时显示明确的硬件 WebGL2 兼容标签；可通过 `?backend=webgpu` 与 `?backend=webgl2` 分别验。绘制缓冲是原生 2560×1600，浏览器 CSS 显示可缩。工作台只监听本机；无需安装依赖或连接互联网即可浏览。右栏可收起，拖拽环绕，滚轮拉近。从海湾、代表街区、港口、矩阵研究、东台和通用地块检查实物。

- **双样板：** 右栏分别选择 AI 东台和通用折页地块。收录后仅有标桩；等级建议和改级只是规划。独立核验授予施工，等待或用「模拟时钟前进 20 秒」完成。实践和两份独立复习配合施工，展示成熟街区。实践只计稳定的一项设施，通过后仍等自己施工完成，复习不能代替它。两样板的五态保留相同身份和原坐标；通用样板对应独立模拟实体，通过相邻的比较站投影，不声称两颗实际产品星球合并。
- **现场组合：** 在左下输入陌生领域与整数种子后点「现场组合」。沿用 A7 本地模块，在浏览器立即拼真实几何；同种子重放与新种子不同。不是把已有场景换名字，不授予收录、分数、工程许可或奖励。
- **离线三工程：** 建议以 `?scope=offline` 在空白隔离会话测试，点「准备三种工程」，查看注意力机制已获得施工许可、Transformer 待建、矩阵研究旧主体保留但升级待抽查。在 15 秒施工样板时限内离开浏览器页面，超过时限后回到相同地址；只有获授权工程完工。独立重开记录之后可查看、跳过或追溯。不要删除个人数据；新建浏览器配置即可获得空白模拟。
- **休眠／复苏：** 「准备相邻已核验投影」→「模拟时钟前进 45 天」，再选「执行部分通过综合核验」。两个合成项目通过并复苏；已收录项目失败、另一个没覆盖。可在回归与演出页播放、退出、跳过或重播；逐项证据和已自动结算的资源不由播放控制。只相关的 Transformer 短时响应，不改掌握、复习日，不加分。天气选项不改变模拟核验时钟或持久记录。
- **资源与装饰：** 建议使用 `?scope=ledger`。运行快慢转换比较、准备合成周贡献、到下周查看周结；余额与累计贡献分开。一次买样式可跨两个样板应用；单件实例任意移位不再扣减、不能复制。确认独立纠错后有效阶段减、已获样式和建筑保留，不追回已到资源；恢复需要新证据并进入新的结算，不因重播而获得。
- **数据：** 仅写入 `cognisphere.v2r.a9.sandbox.v1.<scope>`，不存在真实用户源或产品存储 API。不同范围互不影响；失效快照不会自动覆盖。调时仅改变隔离场景规则，明确标为合成，不是正式成长阈值。

## 作者源与复验

作者源按 [五段式美术规范](../../ART_PROMPT_GUIDE.md) 编写。[街区原创构件](neighborhood/) · [动态文明](civilization/) · [成长规则](growth/) · [资源](economy/) · [只读演出与证据界面](presentation/) · [运行器](runtime/)。

```powershell
node --test docs/v2r/evidence/A9/growth/test-growth.mjs docs/v2r/evidence/A9/economy/test-economy.mjs docs/v2r/evidence/A9/presentation/test-presentation.mjs docs/v2r/evidence/A9/presentation/test-session-presentation.mjs docs/v2r/evidence/A9/runtime/test-session.mjs
node docs/v2r/evidence/A9/neighborhood/verify.mjs
node docs/v2r/evidence/A9/civilization/verify.mjs
python -B -X utf8 docs/v2r/evidence/A9/runtime/test-serve.py
python -B -X utf8 docs/v2r/evidence/A9/runtime/verify.py
```

`capture.py --group BUILDINGS|OFFLINE|LEDGER|COMPAT --backend webgpu|webgl2 --out <全新输出文件夹>` 的组名使用小写。另有 `record-construction.py --out <全新目录>` 采集真实连续浏览器画面；需要实际硬件参考机、Chrome、nvidia-smi、Python 的 Pillow/websockets。严格串行使用同一 GPU 槽，启动 <70°C、达到 82°C 中止；不要在用户使用其他场景或同时 Blender 渲染时跑，不能覆盖原回执。无声 WebP 只是实机截帧预览，工作台不加载该文件。

[实测报告](report.md) · [独立复核](review.md) · [原始实机图](real-render-preview.png) · [无声实际施工记录](real-construction.webp)。通过此工单不意味着长期性能/弱硬件/整项目工作流或 G0 通过。
