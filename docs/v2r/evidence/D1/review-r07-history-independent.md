# D1 R07 历史地块与核心学习 · 独立源码/证据审查
范围：真实浏览器 history-r07-attempt01 与域 API 回执，只读核验，未启动浏览器/GPU/模型或修改生产。城镇桥/设施由本人参与实现，故不代签其真实画面；等待独立 QA。不签 G3/#124 终极美术。

## 一致性与身份
候选基线2c8ccff25eade8549523591a7dfaea1c11b18724、indexSHA256 8a388f4bac1d97431098740c17396a90ecc8351ff0f1887c02427d1eb2c7c2ec。独立逐文件计算 229/229 productionInputs、115/115 frontend/dist、8/8 evidenceScripts SHA匹配。raw历史清单41条：40原路径准确、SHA一致；余一条 g2-browser-result.json 已改名 d1-history-result.json，其 SHA44118108efb08537a9297cea9e2ba04063317b60f1f8206694d7eee2aba1180a 完全一致，不宣称41原路径都匹配。102 trusted UI events、0 external attempts、0 page errors，隔离合成工作区。

三族原旧位置：滨海(415,-280)、岩谷(445,-260)、湿地(430,-130)。原始与之后记录逐字段完全相等，含 knowledgeId/plotId/原笔记/全部引用/recipe、status=pending、stage=0。中心及NW/SE附近水体false、水深0、保护 revision 对应API，witnessed/blocked[]。三族真实画布 hit merged:box:soil instanceId0、正确原plotId，实际旧地块绘制帧16/36/16；不是仅靠ID或截图。三族 focused_read_exact_return 的pre/restored完全等值、restoredEyeError=0.0、drawsWhileReading=0。三族 tables/files/database changes 均空、sameFormalData true。

## 新水域拒绝
浏览器历史实拍只有湿地业务409（新增河道及安全岸带拒绝）。湾岸/岩谷422是move参数 z≤-40的schema范围错误（请求88/37），不能当作水域拒绝证明。
独立域 API 回执及 qa/d1_hydrology_api.py:160-163 则逐族请求 original x+65、同z：(480,-280)、(510,-260)、(495,-130)，合法 z≤-40；逐一 assert preview/confirm HTTP409，full(ws)==snapshot。该API sourceCommit与浏览器一致，是两个互补证据；不能冒充浏览器三族均业务409。还覆盖合法普通新建(-60,-64)、显式移动保留历史保护、共享对象显式迁移后同正式ID/源。后两项独立事务不混入浏览器零写。
历史匿名 footprint只给typed flight传位置及版本，不产生业务身份或知识对象。

## 判定
历史地块身份/位置、原文阅读优先、停止3D与精确返回、合法水域拒绝与零写分项可通过。待QA最后独立水文真实画面及桥证据；不签所有最终艺术、六族完整城市、所有外圈数据或最终性能，不签G3。
