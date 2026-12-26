# G2 R08 独立补验复核（attempt04）

审查结论：**三项补测技术通过，可以交用户亲验；并非用户签收 G2。** 仍保持 22/40 与 #97 开放；用户明确验收之前不进入 D 阶段。R07 的组合技术复核与已完成真实 DeepSeek 专项继续有效，不需再次拨付费模型。未重跑 GPU 浏览器或重新编译，仅独立核查当前真实产物、实际 QA 判据、原始截图和日志、散列及录像映射。

## 固定版本与证据

- HEAD `0b4fc758c3bdcc8b3ba89aa3d690199d1a9ea6c8`；R08 声明无未提交生产源码，独立从当前候选复算 291 个源、112 个 dist、2 个 QA 脚本全部字节 SHA256 匹配。
- [R08 attempt04 结果](supplement-r08-attempt04/g2-browser-result.json) SHA256 `e77f181d3388eaa91c7e8feec065bd971c82b01b018aff3c7e865e9f460ae147`；[清单](supplement-r08-attempt04/SHA256SUMS.txt) SHA256 `8056f6e84c897d485694a660c9a41d7186e4797ee651fc191d4ea6426c5fa719`，35 项全部独立复算匹配，包含清单自身共36文件、32,943,807B。
- Chrome 159.0.8154.113 / ANGLE Intel UHD；3 场景均 passed，81.1535s 真实时间线，464 UI事件中438 trusted；629 回环 HTTP，16 个本地合成模型回调（J11 3、AT07 7、J02 6），外部请求0、页面错误0、峰值 NVIDIA 56°C。浏览器路由及后端 audit hook 限制回环；不含真实个人数据，无新增付费。
- [原始失败01](supplement-r08-attempt01/g2-browser-result.json)、[02](supplement-r08-attempt02/g2-browser-result.json)、[03](supplement-r08-attempt03/g2-browser-result.json) 保留：01 定位元素未出现，02 点击等待超时，03 J11 导航后的 CDP body 读取失败且 J02 断言失败；03 仅 AT07 pass，不能将它们整体计为成功或删除。在 attempt04 真实三场通过前不签收。

## 三项边界复核

### J11：A 中在飞请求直接切 B 后才放行

[独立场景原始回执](supplement-r08-attempt04/j11/j11-switch-late-result.json)、[B 已实际激活](supplement-r08-attempt04/j11/actual-J11-B-activated-before-releasing-A.png)、[B 草稿安全](supplement-r08-attempt04/j11/actual-J11-B-late-A-hidden-own-draft-intact.png) 。原脚本先验证两独立 workspace ID/profile hash，A/B 合成原文、会话和草稿快照。真实 native propose_changes 两路径同时受控 hold：UI 进入0ms、TCP 234ms；通过实际产品工作区选择器，B 已激活484ms；两路均至687ms才显式释放，无人工取消动作或提前响应。UI 随导航自动 ERR_ABORTED 是预期 transport 结果，不冒称该路收到409；仍联网的独立原 A 请求实际 HTTP409（工作区已切换），不是仅靠UI掩藏。旧 scope 访问 B 403、旧 A 路径409、A 会话 B 中404；两路第一 native call 后均无工具回执/后续调用，无候选登记。A/B 各自业务与会话快照前后相等，重返 A 无自动授权，无候选；独立目视 B 截图为只显示 B 独立草稿/离线配置。此补足昨日未实证的 hold→实际切换→释放组合。

### AT07：首轮新增第九章后独立完全同输入再次提案

三个独立原生提案/三组 call ID，首轮取消、第二轮提交、第三轮重新明确授权后提交复用；输入 SHA256 均为 `1bfac93fcbacf09c12df7698e34473fb21284cdf8897d0b435e0bb401c612828`，第三次 scope、proposal、nativeCall、changeId 均独立于第二次，不是复用旧 confirm requestKey。预览无业务写、取消无写；第二次只新增选中第九章，原 note/knowledge/plot、学习证据、固定坐标保持。第三次 [真实复用截图](supplement-r08-attempt04/at07/actual-AT07-independent-repeat-same-chapter-reuse.png) 明确第九章和原进程为“复用现有”，可选另一课本未勾选。实际第三次 createdKnowledge=[]，第九章 noteId `2908c2e0-5db7-5c18-a7ba-014bb469a5cb`、knowledgeId `f1298130-a808-515e-97c3-6d082bde8c92`、plotId `plot:f1298130-a808-515e-97c3-6d082bde8c92` 不变；所有25业务表/3原文文件快照仅新增审批审计记录 c4_blueprints/c4_commits，无业务写。原 note 版本、星体、投影边、学习、布局、奖励均不变。两个首次预览和提交前截图字节相同（同一显示状态），不能单独证明事务；独立的三个真实 native 交易、回执和数据快照才是判据。

### J02：真实 GUI 配置/超时/显式重试

同一个新合成会话，无模型时草稿保留未发送（0请求），通过可见 UI 配置本地兼容端点。线上凭据遮蔽且从未使用；首次中立连接请求实际保持 >15s，客户端15.078s返回失败（HTTP200 包含业务失败；非成功探针），provider 在客户端失败后释放。显式重试成功，再单独原生工具探针通过；中立请求没有原始素材或凭据。真实普通聊天第一成功 turn 后，下一条精确问题受控保持 >30s，实际客户端30.078s HTTP502，旧 turn/选中会话/草稿未丢且无成功 turn；[超时后草稿截图](supplement-r08-attempt04/j02/actual-J02-chat-deadline-retains-existing-conversation-and-draft.png) 可目视。用户实际通过发送按钮重试，原问题 payload SHA一致，原会话不同成功 turn，仅授权会话新增历史；16业务表及原文未改，回调无真实付费。连接成功与聊天成功、自然超时与模拟返回错误严格区分。

## 录像

[编码记录](supplement-r08-attempt04/video-encoding-verified.json)。独立验三原始ZIP JPEG 数/ZIP和MP4散列、每帧呈现索引的范围及单调性全部匹配。J11 127原图/226呈现帧/15.067秒，AT07 61/117/7.800秒，J02 37/757/50.467秒；总225原始JPEG/1100呈现帧，三个15fps静音视频。实际浏览器时间段依据 CDP 原始时间，不制造中间画面，静态等待重复源。未将低频静态截图录制当FPS性能测试；独审未另行重编码或启动浏览器，编码者已独立解码检视并记录视觉变化。三张关键实际 PNG 已目视对照；R07 主录像及失败原证保持原样。

## 交用户条件

原 review.md 对 R07 的历史边界和不足不追改；上述三项由同生产候选 R08 补上。技术上可交亲验，需保留隔离合成工作区、实际操作入口与用户验收清单；用户正式明确通过前不得关闭 #97、改正式22/40、签 G2 或推进 D。#124 多生态/城镇、美术与后续各门仍开放；本补测不代验 D/E，也不扩大真实 DeepSeek 费用或宣称模型普遍可靠。
