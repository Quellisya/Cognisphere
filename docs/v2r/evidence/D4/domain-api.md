# D4 · 真实分类、原址与显式配方后端子门

运行真实隔离生产 Uvicorn API 与真实 SQLite/Markdown，6项均通过。未调用付费服务、未访问个人资料、未执行 GPU。属于 D4 后端小规模技术子门；独立完整业务/浏览器验收仍由独立 QA 执行，不代签阶段。

## 实现与安全边界

- `d4_reclassification.py` 单一签名影响预览/明确确认/取消入口。move/split/merge 移动所选实际主知识的归属组；可明确预览新建一个平级真实行星，非自然成长升格。合并分类不合并/删原笔记或知识身份。原手调地块 x/z 优先保留；目标已占/新增河廊时确定性选择实际安全候选并显示旧/新坐标；用户显式输入冲突坐标则拒绝，不背后重排。
- 持久 `d4_migration_ports`、同事务 `surface.persist(...,rehome=True)`、真实旧/新位置与事务回执。历史港口独立于正式关系，老A→B→C保留历史B、明确currentC；source missing / target archived/missing / sourceGone / at-current相应标记。旧址占位不计知识、成长或奖励；普通新地块/普通move/D1业已确认共享主归属迁移不能盖住他人历史原地址。保留所有原投影与共享引用，确需补目标投影仅一次；不建立任何正式知识航路。
- 实际 C3/C4/Surface/D1 域权限、noteRefs、项目/计划/证据影响预览；签名绑定工作区实例/真实关系与结构/笔记版本/权限与历史水位，重复requestKey只回放同请求持久回执。取消process-local撤销token无业务数据写，重启既有签名secret失效。任何读写权限放宽风险明确阻断。确认前移/拆/合/新星均无正式写。
- 仅 D4 显式环境路径可通过 server 内部严格 allowlist 改目标行星的配方字段；普通改名、普通PUT、学习成长不变。schema v1 与单调环境历史 revision 分离，精确恢复旧 type/seed（含历史legacy None），保其他原天空/坐标。目标前三族仅允许已保陆首区的实际既有24m footprint，或恢复完全一致旧配方时已记录的原位置/原港口；其他类型/外圈有既有知识或原址未证安全即明确阻断，不把天然海岸所有位置假称安全。运行时真实自然地貌和渲染由前端另验证。
- 历史建筑外观仅复原 B3 已批准的 style/scale 有限范围，保留其他配方字段、真实ID、位置、证据；新普通样式仍由 B3 入口，未复制评分/资源。
- `surface.navigation` 复用当前实际已读记录/链接并附独立 migrationPorts 与 D3 pendingLinks，不把候选/待核/迁移原址写入正式导航边。不额外为这些投影创建记录、学科或奖励。

## 实际结果（6/6）

1. 真手调(60,-136)的旧知识跨天体拆分，取消后完整数据库/文件零写且旧token确认拒绝；正式确认保原plot/knowledge/note ID、坐标/stage，并持久历史港口；重复同请求回执完全一致；原文不变、navigation.links与plot总数不变。
2. 普通地块move尝试覆盖既有历史港、显式迁移落真实已有地块/新增河廊均被拒绝。
3. 真明确确认新平级分类行星，再合并两个不同旧组至同一目标，知识总数及各实体原ID保留；A→B→C旧A港口记录不改历史B、实际current解析C；原文保持。
4. 新配方type+seed变化预览后取消零写，真正确认、按历史精确恢复 original recipe；有既有知识的未实测新类型明确阻断，不强制重定位。
5. 先真实B3修改有限style/scale，再D4从真实历史恢复；ID/x/z/stage/status/原始非外观配方不变。
6. 真实重启后所有历史、旧配方保留，读取未修改业务全库/原文。

原始回执 [domain-api-receipt.json](domain-api-receipt.json) SHA256 5564bbc4c0bf3feb3171f447609b30379261ccb4ead11087b28c650d20c7f59e。重现命令 `python -B -X utf8 qa/d4_domain_api.py --output <new file>`，使用项目已配置依赖的Python。

边界：本次未做复杂共享多域实际核验/评分贡献/学习计划/关系证据的独立大夹具、权限撤回/ABA负控覆盖全矩阵（QA另有安排），未做实际3D原址拾取、回到真实镜头及配方景物重建。不会以API字段或本报告冒签D4完整场景。
