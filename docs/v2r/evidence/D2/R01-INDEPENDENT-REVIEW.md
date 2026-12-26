# D2 R01 独立真实验收（技术结论，非用户最终签收）

## 冻结基线

- 生产入口 index SHA256 `e3ac71627f5f495cd55caa496e358cf2fd56a0e3f224a80c6d6d80af551be2a4`；集成候选清单 `technical/candidate-build-r01.json` SHA256 `768725e58d76f1452eedda7e791d1c0bd521ded0ccb49c10605c690003307e2a`（242 production inputs / 118 dist）。独立各最终通过的分项在运行前后复算生产输入、dist、HEAD一致，源码无改动。QA入口修复不属于生产候选。
- 所有实际操作仅在专属隔离合成库与本机真实 Uvicorn、真实 Chromium 执行。没有个人笔记，没有付费模型、外部访问、自动生成AI笔记、自动正式关系写入或文明增长。
- 先10K CPU/API，再来源证据，再浏览器，均串行独占。每次均有双窗口 thermal.jsonl，原始实际失败退出保留。此报告不是个人用户验收、D4/G3全功能、正式发布、外部付费模型或所有设备认证。
  
## 实际主巡检门：PASS

`api-r01-attempt03/d2-api-result.json`，实际 exit0，前后真实候选复算一致。
- 隔离卷 9,999 个物理Markdown（真实逐文件生产解析和 /api/v1/notes 校验），3个用户式真实 formal plot（含实际原文移走至独立隔离文件的第10,000项），真实 canonical catalog / workset 10,000个不同ID。已收录的原文和正式知识不重复计数。
- 实际 full job `303ff1d3-be24-4793-bbdf-a6d9bcccb23c`，256预算已经实际处理并暂停，9,744未访，cursor256。正常终止真实Uvicorn再启动之后，同job ID、版本、generation、worksetRevision、cursor、256已提交行逐项不变；恢复后10000/10000，9999 scanned，1 failed 正是预先移走的真实 formal 源、0 skipped，0未访。已提交256行后续仍逐项不变。job createdAt→updatedAt 62.899s（含暂停/重启；不等同纯计算耗时）。原始实际 workset 文件、expected fixture 均保留。
- 跨域实际#201与#9999的原文真实稳定note链接到候选 `eafadba8-5cff-5668-b38c-cf8196593c7d`，携带真实源ID/版本，无审批不建关系。实际忽略状态跨进程保留。
- 编辑#9999的源（唯一主动允许的变化：note_operations、note_versions及该原文文件），真实 incremental 4/4、0失败、5.284s，精确逆向闭包9999→201→202→203，实际工作集只含4个实际ID；9,996未受影响。完整 before/after正式表、文件、数据库元数据一致（相对授权编辑之后），未自动写任何知识、关系或奖励。真实 full cancel at96/10000，9904未访，取消回执后状态/游标1.25s观察无变化；独立集成 fence 测试补强晚返不落盘。
- finalUsage modelCalls=0, onlineCalls=0, cost=0；正式快照逐表均无变化。已保实际隔离合成库供复核；不得当用户数据。

## 原始依据独立性及撤回：PASS

`provenance-r01-attempt02/d2-provenance-result.json`，实际 exit0。
- 15个真正独立合成笔记置于两域，真实 C3 两次批准原始 A 两个条件（X/Y），独立 B 仅X，10份转引不是独立证据，原始 C 未知仅明示链接不是验证证据。实际正式关系审批前共13条依据，其中3个有效独立片段（A的2个条件，B的1个）。
- 原A撤回后真实规则：精确声明 X 仍由 B 证实，Y 失去支持；同正式关系稳定ID保留pending但有效导航边消失；A/10转引失效、B独立有效，真实独立片段计数3→1。
- 未知 C 直接申请正式预览被拒422；正常 A 的 D2 建议通过实际C3预览取得真实 proposalId，未确认。撤回后旧建议 expired/canPreview false、无陈旧依据；旧C3确认实际409 suggestion-version；真实增量 evidence-review 指向原正式关系ID。所有禁止写入实际逐表无业务副作用，usage 0/0/0。

## 实际浏览器三入口及青穹：PASS（互补原始证据）

`browser-r01-attempt01/` 和 `browser-r01-attempt02/` 同生产真实两次 1366×768 Chrome 的入口与3D部分均实际通过：
- 工作台按钮真实POST发起巡检；核心、向导提示、3D星图实际同一个建议ID/revision。候选层默认不显示，经显式启用显示候选；从3D建议页返回同一3D相机位置和目标，误差0。原始真实屏幕截图/录像保留。
- 青穹新SVG真实加载 `/d2-guide/guide-icon.svg`，默认轻量模式无GLB/无3D；轻量全息2D、实体不可用。显式3D后同 `guide.workspace` 身份，真实 `/d2-guide/guide-solid.glb`、`/d2-guide/guide-hologram.glb` state=loaded、drawn=true；真实实际状态按钮选中、画面可见。其美术细节不是核心验收门。
- attempt02实际HTTP POST暂缓/恢复200，实际状态变化已过。attempt03 最后补证（不重复GPU）是 exit0，实际同候选恢复完整链见 `browser-r01-attempt03/d2-browser-result.json`：同 ID core/guide rev1，暂缓后恢复rev3、390×844 向导打开同ID/rev3，横向溢出0，完整业务指纹无变化。全部三次实际 page_errors=[]、external_attempts=[]。此处是实际Chrome桌面浏览器响应式宽度，不是物理手机设备。
- 代表图：attempt02/desktop-scan-and-suggestion/actual-orbit-candidate-entry.png；actual-orbit-same-suggestion.png；actual-explicit-solid-guide.png；actual-explicit-3d-hologram.png；same-identity-lightweight-icon.png。最后真实手机宽度图 attempt03/390-suggestion/390-guide-suggestion-detail.png。原始网络回执、可信点击事件与录像均保留。

## 失败和控制，不删除或降低断言

1. API attempt01 exit1: QA Python模块导入path（没有实际巡检）。补PYTHONPATH。
2. API attempt02 exit1: 实际10000全部完成、跨域候选真实出现，但全表 fingerprint 见唯一 calendar 生效。attempt03在任何D2调用前从真实 GET /api/session（无zone）证明 calendar schema null→`CREATE TABLE calendar (id INTEGER PRIMARY KEY, zone TEXT, first_week TEXT)`，前后 rows=[]，仅这一schema变化，其他表/文件/数据库元数据零差。生产现有 server.session→weekly.settle 初次建立空表，不是巡检写入。最后用真实初始化完成后的全部表 fingerprint，无忽略表；最终通过。
3. provenance attempt01 exit1: 真实 C3批准、候选和初次源撤回发生，QA读取条件X/Y时忽略实际 API claimStates 英文转小写标准化，KeyError。attempt02仅QA按同标准化进行实际精确断言，最终过。
4. Browser attempt01 exit1:真实核心三入口、三态模型、暂缓通过，恢复点击实际200，但独立API查询先于异步POST提交（竞态）。attempt02等待实际 POST200 再查，恢复已通过。Browser attempt02 exit1 最后发现 analogies 和 analogy_reviews schema变化。attempt03独立真实 GET /api/v1/analogies（D2之前）实际返回[]，前空表不存在，后两张实际空表 rows=[]，其它表/文件/数据库元数据零差。旧 server.analogy_database 初次读建立两空表，非业务写入；最终通过完整 fingerprint。旧 attempt 不改成通过，原始失败图片/日志/录像保留。
5. 旧浏览器子目录自动生成 SHA256SUMS.txt 后将 inherited g2-browser-result.json 原字节重命名为 d2-browser-result.json；旧索引不回写，统一新独立清单使用实际新文件路径，保持原始历史记录。

独立技术结论：D2 #99 本轮实际核心门满足。最终技术通过与Git提交由总架构负责人签署，不在此代理作外部/用户通过宣告。

