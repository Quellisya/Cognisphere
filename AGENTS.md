## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues for `Quellisya/Cognisphere`. See `docs/agents/issue-tracker.md`.

### Triage labels

This repository uses the five default triage labels. See `docs/agents/triage-labels.md`.

### Domain docs

This is a single-context repository with a root `GLOSSARY.md` and ADRs under `docs/adr/`. See `docs/agents/domain.md`.

## V2 重建执行约束

执行入口为 [新版总规格](docs/v2r/PRODUCT_SPEC.md) 与 GitHub #82。旧 #57–81 停止派工，保留历史。先读 docs/v2r/ 的 PRODUCT_VISION、PROGRESS、REQUIREMENTS_MATRIX、ACCEPTANCE、相关领域规格和原始 Q/R，再查 GitHub 原生阻塞关系。前置须已关闭且本地证据通过。旧排期和 2.5D 限制按新版修订。禁止以演示代替个人宇宙。

在隔离工作树、端口和卷中复现，禁止动冻结 V1 或覆盖他人改动。提交时更新进度、证据和未完成项，运行 python docs/v2r/check.py。由独立审查人反查需求与实测。G0/G1/G3/G5 须创造者明确确认，G5 另需三名非开发者无提示通过。按 DECISIONS 的 R58–60 管理变更。不得自行降低标准、改测试掩盖失败或擅自发布。

G0 开工先读 docs/v2r/G0.md、ART_DECISIONS.md 及建模、材质、资产规范。A3 可与 A1 并行。禁止用截图、预录、换名样板代替实时生成。记录实际分辨率及降级项。不得把美术规划批准当作 G0 放行。


A7 及后续美术须先读 [建筑及微缩景观制作提示词规范](docs/v2r/ART_PROMPT_GUIDE.md)，按场景建模、风格、完整细节、动效、限制的五段式编写每栋资产提示词；完整度、细节和体验优先于无感知局部精修。A6 锁定条件不变。
