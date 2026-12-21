# V1.0 全产品验收（#56）

测试边界：浏览器可观察行为、公开 HTTP 接口。所有自动数据为合成样本；模型使用各脚本自带的回环 mock。不自动读取用户工作区，不调用线上模型。通过 runner 不等于全部需求通过；下表是证据索引，不是签收结果。

## 复现

1. 使用待验收提交的干净工作树。依据 README 准备 Node、Python、应用依赖、固定锁文件的前端依赖、本机 Chrome、Python Playwright 和前端脚本需要的 playwright-core。后两者是 QA 依赖，不是应用运行依赖。
2. 在 frontend 内运行 `npm run build`，回到仓库根目录运行 `python qa/run_acceptance.py --output <新证据目录>`。脚本按顺序执行，运行期间不要启动另一轮旧版固定端口脚本；runner 查到占用时报告 blocked。
3. 使用 --only clean-workspace 只测 100 节点清洁工作区；完整随机回环端口流程：`python qa/run_acceptance.py --only scale --output <新证据目录>`。用 `git rev-parse HEAD` 和 `report.json` 绑定证据版本。不要将日志、临时数据库、截图或包默认纳入发布。
4. 打开 `scale.json` 和截图进行人工审查。当前脚本的 reload_to_sky_ms 记录三次刷新各自从导航开始到首屏出现 min(节点总数, 200) 个星图按钮的耗时，reload_median_ms 取其中位数。超过 200 个节点时，计时结束后另行搜索末项，断言焦点和编辑下拉选项。下方 12f05bd 基线计时至末项可定位，与当前首屏指标不可直接比较；保存时间含 HTTP 请求和 JSON 解码。这是结构化层级星图测量，不代表全部节点同时可见，不是语义关系密度、帧率、平移、任务或 AI 延迟基准。

## AC01–29 证据索引及缺口

| 编号 | 优先复现脚本 | 证据限制 |
|---|---|---|
| AC01 | search_e2e、structure_e2e | CNN/同体精确样本须复核 |
| AC02 | ai_e2e、galaxy_e2e | 候选拒绝和写图前后需对齐 AC 原例 |
| AC03 | structure_e2e | 模块属性及批量确认需逐项复核 |
| AC04 | structure_e2e、links_e2e | 回放不变、全环回验证须补齐 |
| AC05 | external_e2e、tasks_e2e | Shell Lab 路径以日志为准 |
| AC06 | planner_e2e、tasks_e2e | 分步草稿、人工修订冻结组合需复核 |
| AC07 | verify_e2e | 综合 ≥75 但单维 2 的精确边界须核对 |
| AC08 | verify_e2e、contributions_e2e | 部分通过与奖励只记一次的同一场景需复核 |
| AC09 | verify_e2e | 提示和低置信度的组合需复核 |
| AC10 | verify_e2e、links_e2e | 节点与关系独立判定需复核 |
| AC11 | verify_e2e、credit_e2e | 核对固定时钟的首次到期 |
| AC12 | credit_e2e、contributions_e2e | 全部间隔及封顶尚需独立证据 |
| AC13 | credit_e2e、contributions_e2e | 超期和新失败后的认知状态分别核验 |
| AC14 | verify_e2e、contributions_e2e | 同维度不同标准及历史 DP 的完整组合需复核 |
| AC15 | credit_e2e | 核对重复交卷/抵扣只记一次 |
| AC16 | galaxy_e2e、structure_e2e | 未确认嵌套候选无贡献事件且本周 DP 为零；同义批量去重待补 |
| AC17 | contributions_e2e、credit_e2e | 重命名、重建、重复交卷分别覆盖 |
| AC18 | contributions_e2e、前端单测 | 核对精确数值 0.00、5.00 |
| AC19 | contributions_e2e、前端单测 | 核对精确数值 10.34、13.70 和等级 |
| AC20 | contributions_e2e | 核对 7.92 及结算幂等 |
| AC21 | contributions_e2e | UTC 周一前后各一秒的合成事件分周；周日提交补证、模拟评分延迟至周二，断言提交周无事件且掌握奖励计入确认周 |
| AC22 | contributions_e2e、history_e2e | 复评降分后冲销引用旧事件，旧版与修订版均可读取；单独撤回待补 |
| AC23 | contributions_e2e、history_e2e | 浏览器比对两版 JSON/CSV/Markdown 导出原文与周报全字段；未操作系统保存对话框 |
| AC24 | backup_e2e、backup_browser、scale | 同包两次恢复到不同空目录，贡献、周报、累计及导出一致，同目录重复恢复拒绝；真实复习证据待补 |
| AC25 | ai_e2e、exam_e2e | mock 只能证明模拟故障；逐类缺少时补测 |
| AC26 | privacy_e2e、resources_e2e、scale | 不等同授权真实模型端到端试测 |
| AC27 | navigation_e2e、visual.e2e、scale | 全键盘、多语言与减少动态等补验依赖 #54 |
| AC28 | tasks_e2e、verify_e2e、contributions_e2e、scale | contributions_e2e 单工作区贯穿成果、补证、跨域连接、到期复习、周报和复评；禁用系统文件选择器后，通过浏览器下载两版三格式共六个文件，核对文件名及落盘文本与原文一致 |
| AC29 | scale、README / Docker Compose | scale 证明临时工作区初始化/迁移，而非全新安装或真实 API 切换 |

新增场景按 issues 依赖分别核对：外部学习、目标、计划、个性化、真实历史、维护、界面国际化与无障碍、源码与 Docker 发布。runner 自发现已提交的 Python *_e2e.py 和前端 *.e2e.mjs；个案严格以对应断言及实际日志为准。正式签收前另安排用户明确授权的真实模型和独立环境测试。浏览器路由阻断外部请求并记录，从 Chrome 端验证应用加载；不是 OS 断网或对旧脚本全局网络拦截。

当前可执行的单工作区组合链：浏览器创建空白工作区 → 公开接口装载 100 / 1,000 / 10,000 个合成节点 → 浏览器复载与三分辨率截图 → API 拒绝无效会话修改 → 浏览器导出备份 → 新 settings 目录启动后用浏览器恢复 → 验证 10,000 个节点 ID。该链不涵盖学习验收、奖励结算和带真实模型的复习全链路。


## 基线发现（应用 12f05bd，本地 Windows Chrome）

- 构建通过。前端单测 15/15；workspace、search、verify、contributions、credit、privacy 浏览器脚本通过。
- 100、1000、10000 节点保存并解码分别约 139、180、1442 毫秒；三次刷新到星图可定位末项的中位数约 179、304、16928 毫秒。万节点可恢复但首开过慢，不能判定流畅。
- 三分辨率的工作区截图生成；浏览器未观察到外部请求或未捕获异常。无效会话修改被拒，干净设置目录恢复了 10000 个合成节点。记录受同一设备其他 QA 并行负载影响，不能当发布性能门槛。
- 旧 visual.e2e 的视频录制缺少 Playwright FFmpeg；现在默认截屏，只有设置 COGNISPHERE_QA_VIDEO=1 才录像（需要安装 FFmpeg）。

补充时序复测：同一基线用 option value 作探针时，万节点中位数为 17.70 秒；浏览器 Resource Timing 的会话响应仅 152–191 毫秒，响应结束至探针观察成功相隔 15.68–19.57 秒。不能仅据此归因于一个函数；应优先对浏览器渲染、列表虚拟化和星图按区域绘制做进一步分析。
