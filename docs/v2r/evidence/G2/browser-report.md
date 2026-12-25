# G2 固定响应实际浏览器回放 R07（独立技术验收）

## 结论及边界

R07 实际产品浏览器回放四段全部完成，进程退出码 0；仅本项固定响应浏览器证据 PASS。不是创建者/G3 最终验收、不代签用户，也不替代单独真实模型、原生 API 与 D/E 后续验收。所有业务/模型数据均为隔离合成，供应商为仅本机回环协议夹具，0 外部请求和真实费用。

候选源基础提交 `62c48eb2d2f571882f3f124a1e3131df3ee1ffad`，其后仅 G2 R06 候选显示修复及测试（构建已冻结，生产源与发布 dist 在实机首尾 291/112 项逐字节一致）。入口 `83d919422e340fc77e1ac7df37690c342ef1929413e189fa154a80e9468ef152`，场景 `2f7a4832111295ee1cbb72cd70eb59459dd898e232b63358c6c169a040815484`，index.html `05cbe943ea542bed6e40c811c0e99f8878298269dd4fff9a50ca18720b56c35a`。全部源/dist冻结哈希在结果 JSON 的 `source_inputs_sha256` / `dist_sha256` 字段。

真实环境：Chrome 159.0.8154.113，ANGLE Intel UHD D3D11，1366×768 / 390×844。启动前两次只读采样间隔36秒：50°C/0%/23MiB/CPU5.0%，50°C/0%/23MiB/CPU6.8%。运行166次 NVIDIA 守护采样 51–54°C，未触及 78°C 预停 /82°C 硬停；不干预其他程序。GPU在编码前已退出。

## 实际执行和证据

| 段 | 新实际执行的主要判据 | 回环模型协议调用 |
|---|---|---:|
| 01-course-and-AI | AT05 短自然命令发现/显式加载；无范围和授权不调用；同实际父域显式 @，匹配原生工具与后续回执；切学习只读 inspect_scope、不冒称 E1；普通问答不写 AI 笔记；普通建星与显式建域、第二项修改/暂停/取消、依赖闭包撤选；同名歧义；AT07 同进程增量第九章仅新笔记及合法投影，原笔记版本/地块/核验/任务均保持；AI 原笔记独立/修改历史/迁移同 ID；六种环境真实选择、取消无业务写、真实重启配方不变 | 28 |
| 02-cross-domain | C3 严格双端权限、现有批准失效/旧 API 拒绝/子任务不可授权；两边一次确认事件严格实际撤选；重合标签/原锚/键盘；此前 R02 失败处实际暂停→重预览同 ID→取消、拒旧版本；同键并发两 200 回执相同、竞争 200/409 与显式重新预览 | 1 |
| 03-candidates-and-space | JR43 实际本地核验/目标指标；四层候选与原始证据；忽略/备用模型同源依旧忽略，匹配原生回执；矩阵只复用原同 ID/地块；实际双分支模型并发2、超时/缺章、不当权限、歧义阻断独立虚拟内存可确认；真实预算拒绝/取消撤权，候选不正式。空宇宙零业务写/按需3D，三形星系/核心/背景、四独立轨道、近远视角、真实原A7图及移动屏；修复灰层详见下方 | 16 |
| 04-memory-and-restart | 实际允许与排除、双标签页迟到ABA、旧原文/摘要/索引及逐项删除、源清理保留长期记忆、物理 SQLite 与浏览器存储缺失、实际重启同 ID/草稿、旧授权不恢复/新权限同一任务仅剩余分支；现有正式数据不改、备份仅业务数据、新工作区身份独立；桌与390/向导三态（原A7实体和全息GLB，轻量图标不加载3D）/知识原文真实返回 | 16 |

257 个实机时间线事件、1842 个实际UI事件（1676 trusted）、1928 个回环 HTTP/61 模型协议调用。0 记录性外部请求、0 页面错误。129 原始PNG、7 本机服务原始日志（路径和合成密钥脱敏），完整 HTTP 和真实事件独立文件。

### R06 灰候选层错误复验

R06在真实独层勾选时先出现后消失，出现“无可分辨…候选”假空，不能据此前匹配判据签收。R07 在新构建运行相同实际切换：仅灰候选 `ready`、实际 DOM行=1、同 native candidate ID 连续三次≥100ms稳定观测、无假空。全部纯toggle额外候选 GET=0。同一镜头打开真实Guide，已画灰像素实际恰一帧擦除，600ms `drawCount2632` 不变；仍非正式关系。关闭Guide时延迟的只是一个真实同源GET（未使用伪造响应），真实 `loading`、`aria-busy=true` 且无旧行/假空；释放真实GET一次，`ready`恢复原灰ID，镜头差<1e-5。以下真实截图/录屏已目视核对：

- [实际独层灰候选，看得到无箭头路径](browser-run/03-candidates-and-space/actual-C5-native-only-candidates.png)
- [实际Guide遮罩，已擦除灰候选](browser-run/03-candidates-and-space/actual-G2-R07-suspended-candidate-erased-guide.png)
- [真实未完成GET、loading而非假空](browser-run/03-candidates-and-space/actual-G2-R07-refresh-real-pending-no-false-empty.png)
- [真实响应完成恢复同灰ID](browser-run/03-candidates-and-space/actual-G2-R07-restored-same-gray-candidate-ID.png)
- [真实A7实体向导模型旋转](browser-run/04-memory-and-restart/actual-C6-A7-solid-native-rotated.png)，[真实全息模型旋转](browser-run/04-memory-and-restart/actual-C6-A7-hologram-native-rotated.png)

在录屏开启条件下实际 requestAnimationFrame 与 native draw 并行采样：empty core 256 实际绘帧 p50 18.1ms/p95 18.3ms/max18.4ms、0>33.4ms；三星系四图层249帧 p50 18.1ms/p95 24.3ms/max42.3ms、3>33.4ms。记录真实慢帧；不把录制下数据冒称未录制性能或跨设备SLA。摄像机交互、绘制和真正模型字节验证不是凭 DOM 值臆断。历史 C5 R08/R09 已有完整跨世界飞行/返回与地面候选证据；G2 新实际重点重新验证当前近远轨道四层及 C6 实际地面阅读返回，不重复全部先前重GPU飞行。

## 连续真实浏览器视频（全静音）

从 Chrome CDP `Page.startScreencast` 取得连续真实JPEG，保存原始ZIP、每帧时间戳和SHA（采样 everyNthFrame=3）；共8段1083真实原始帧，全部源时间戳单调，无录制错误。离线MP4固定15fps，使用实际采集时间映射2485呈现帧，165.667秒。正常静止间隔重复最后一帧，真实视窗改变或浏览器对元素截图时的临时视窗大小按实际比例留黑，不添加画面、背景音乐或声音。全部8个MP4实际解码并验证帧数、帧尺寸及不同内容；原始ZIP不丢弃。截取解码后的 C5 第500帧和C6实体向导第300帧作本次人眼对照（非另造视频）。

| 真实录屏段落（可直接打开） | 原始帧 | 呈现时长 s | MP4 SHA256 |
|---|---:|---:|---|
| [01-course-and-AI-01](browser-run/videos/01-course-and-AI-01-actual-silent.mp4) | 212 | 31.333 | `b54df3f7a4b28ef1e0fc82c760b2e47e7bc54ea60842798c2d75b4896d636ee5` |
| [01-course-and-AI-02](browser-run/videos/01-course-and-AI-02-actual-silent.mp4) | 4 | 1.133 | `c92af92a074e4b0aca64ce337d827573d2fe53f9b5a92330712e273aa6c19657` |
| [02-cross-domain-03](browser-run/videos/02-cross-domain-03-actual-silent.mp4) | 124 | 13.200 | `c4b767680796f7f4db5ab80ce30ed9def3f985fbb6985791d0420b8fecd9170c` |
| [03-candidates-and-space-04](browser-run/videos/03-candidates-and-space-04-actual-silent.mp4) | 426 | 67.667 | `ad70bd8fa38f4f05269c0ccf5cc621e7f71a7ced4ab3ddb8c457699ae3967b8f` |
| [04-memory-and-restart-05](browser-run/videos/04-memory-and-restart-05-actual-silent.mp4) | 153 | 22.600 | `868bc12dff8426c374cb66c13d868371fe5ecf92df3322e18d622a80984301f1` |
| [04-memory-and-restart-06](browser-run/videos/04-memory-and-restart-06-actual-silent.mp4) | 13 | 2.000 | `39f6eaef304ef8267da7af877dee480a1c8574544a2230d0ab582253c71c3f70` |
| [04-memory-and-restart-07](browser-run/videos/04-memory-and-restart-07-actual-silent.mp4) | 126 | 22.600 | `04fc9898f0a8a0fa666323c5bd9081431f805047b137fad54ac2dd060bc2aeaa` |
| [04-memory-and-restart-08](browser-run/videos/04-memory-and-restart-08-actual-silent.mp4) | 25 | 5.133 | `5637dbbb3e787d5346f18a570e17a87efd386688473fa853b4c57db50e4037ae` |

[原始存档及MP4逐帧映射/hash](browser-run/video-encoding-verified.json)，[完整浏览器结果：生产源/dist冻结、257事件](browser-run/g2-browser-result.json)，[可信UI事件](browser-run/trusted-browser-events.jsonl)，[真实HTTP日志](browser-run/browser.log)，[逐文件完整Manifest](browser-run/SHA256SUMS.txt)。

浏览器归档163文件 /150,245,412字节；其中ZIP 57,375,923字节、MP4 41,224,476字节。162条子manifest重新复算全部吻合。结果 SHA `4f5d83b36b4653d4af415828a18ece1d997be28a808d400a99b82f93fe21408d`。子manifest SHA `add96af929befe065159343d7000d999a71a5f2f7170ab715ad2c3f92008e68f`。

## 原始失败历史（不可冒称已通过）

- [R01](failed-attempts/run01/g2-browser-result.json)：AT07测试错误把新笔记必要投影也禁止；修测试只允许该新增投影，并严格保持原边/原图位/任务/核验；原视频ZIP保存。
- [R02](failed-attempts/run02/g2-browser-result.json)：实际暂停检查点409，WinError3真实目标路径长260。短测试根目录仅避免Python3.10测试清理问题；另外独立生产长路径及锁真实专项保留证明修复。
- [R03](failed-attempts/run03-preflight/g2-browser-result.json)、[R04](failed-attempts/run04-preflight/g2-browser-result.json)、[R05](failed-attempts/run05-preflight-only/preflight.json)：真实温度/负载预检拒绝，未启动 Chrome，未干预用户实验、未外呼。
- [R06](failed-attempts/run06/g2-browser-result.json)：修复检查点后实际灰独层发现 UI 假空竞态；569原始帧、日志与[失败截图](failed-attempts/run06/03-candidates-and-space/failed-last-visible.png)留档。经新前端构建/189单测后的 R07 完整重跑通过。

仍需用户 G2 创建者实际体验并做阶段验收，不能以本地固定回放代替真实供应商专项或最终美术/所有星球完整生态、D1/D4/#124/G5。
