# G3 放行后主助手执行架构重构：S10（2026-12-26）

**记录与放行边界**（UTC+8）：16:10 创造者明确说：“将这些东西拆分成几个issue插入到后面的开发。然后不要继续卡在这里了”。16:13 补充：“将这个重构要求详细写清楚到后面的开发issue”。据此 G3 基础亲验放行，28/40，后续新增缺口不记为已完成。不增加原 40 主里程碑、44 主依赖边；以下 S10 五个独立 GitHub 工单始终单列，依次插入真实开发/验收。G3技术候选详见 [R03](evidence/G3/technical-candidate-report.md)，#124仍开放。保留原14:40反馈和失败历史，不将后续重构冒充当前功能。

## 实际反馈与实施顺序

| 补充工单 | 真实交付 | 生产与门禁 |
|---|---|---|
| [#126 S10-A](https://github.com/Quellisya/Cognisphere/issues/126) | 会话/任务预算授权、调用/费用/Token/时限、范围与撤销；授权内普通对话低阻力；高风险写入仍明确预览、批准。 | E1 #103 首要，#128/#129/#125 共同安全前置，G4 #110。 |
| [#128 S10-B](https://github.com/Quellisya/Cognisphere/issues/128) | 真正自然语言意图→Skill→原生产品工具→完整建星/建域预览与执行回执。“拓展CSAPP”真实产生候选知识网络；“帮我创建CNN星球”填完整定义、知识范围、星系/行星、候选关系、学习路线和去重冲突，可看一眼批准。 | E1 #103 计划与真实工具，E5 #107 正式掌握边界，G4；依赖 #126。 |
| [#129 S10-C](https://github.com/Quellisya/Cognisphere/issues/129) | 统一 AgentRunner 和 Codex CLI / Claude Code CLI 受限适配器；真实能力探测、用户现有CLI计费/配置、会话/任务scope、MCP/API工具、结构化事件和回执、取消与重启。 | E1 首版合同/配置/白名单，依赖#126/#128；E3/E4 接核验#125，G4安全审计，F2/F3发行复查。 |
| [#127 S10-D](https://github.com/Quellisya/Cognisphere/issues/127) | 学习成果评估优先，知识/路线定位进入真实核验记录、证明、正式/模拟成绩、目标缺口、逾期、下一步核验；原始笔记独立可选佐证，不删除已有数据。 | E1 定真实目标/计划定位接口，E3 #105/E4 #106 实际成绩证据，E5 #107/E6 #108/E7 #109，G4复算。 |
| [#125 S10-E](https://github.com/Quellisya/Cognisphere/issues/125) | 在线/本地/CLI统一实际核验协议；结构化标准/证据/成绩回执，明确模型选择、授权与预算、错误和迟返。 | E3/E4 接入，E6复用，G4复算，F2发行；依赖#126/#129，成果入口#127。 |

## 统一执行层重构详细合同

当前三个实际障碍：对话每条重复授权；CNN建星只有标题；“拓展CSAPP”只有对话文本而非工具执行。目标是知识管理与真实学习评估，不是自动生成教程或假掌握；现有内置 native-tool 执行保留为兼容备用。完整正文与真实可测用例见 [#129](https://github.com/Quellisya/Cognisphere/issues/129)，以下同步到仓库以避免最终返工。

- AgentRunner 接口 capabilities/start/events/cancel/resume/inspect（拟定）；InternalNativeRunner、CodexCliRunner、ClaudeCodeCliRunner，统一 versioned TaskEnvelope（workspace instance、scope、intent、Skill/model、预算、权限、requestId）与事件/实际回执（tool_request/tool_result/proposal_ready/completed/error/cancel/真实稳定ID/费量或未知/时限）。实际探测 CLI 指定可执行路径、安装版本、登录状态和非交互/MCP/结构化流支持；用户选既有CLI配置，不自动安装或复制key、不保证一定消耗订阅额度、未经授权不外发。
- 专属临时工作目录，仅白名单材料和产品 API/MCP 操作；stdin/JSON事件流、日志限量脱敏、timeout/stop/resume/重启/退出异常，不构造任意shell、不读取任意个人目录、不允许外接CLI直写SQLite、Markdown或绕过服务；工作区授权不等于允许访问其它磁盘或外发密钥。不存在能力/未安装/未登录/限制如实失败，用户可选择内置备用，不静默切换模型。
- 同一真实服务工具 schema：universe.list / knowledge.query（真实稳定ID、分页）；knowledge.expand（goal、范围、graph版本/焦点、候选六类关系，真实回执）；universe.draft.create（完整C4定义范围、星系行星、知识候选/关系/路线、去重冲突）；proposal.preview/commit（稳定提案版本、差异、显式用户批准且服务重新校验）；learning.evidence.verify/score.preview/review.schedule（实际task/criterion/proof、来源/版本、结构评分与复习）；task.inspect/stop/result（真实task状态/关联回执）。
- read 与 propose 在用户明确授权的同会话/任务内低阻力执行、不直接写正式知识；high-risk commit 继续走C3/C4/真实评分确认，预算授权不等同正式写权限。凭据、范围、预算、超时、并发可配置并撤销，迟返拒绝；输入实际只发授权所需数据。
- 官方接口依据： [Codex MCP](https://developers.openai.com/learn/docs-mcp)、[Codex exec --json](https://developers.openai.com/blog/eval-skills)、[Claude Code CLI CLI reference](https://code.claude.com/docs/en/cli-reference)。以用户本机实际版本能力探测为准。

## 独立验收与失败恢复

E1必须先交工具及预算实际可用接口、真实可调整学习计划；E3/E4尽早实做评分/证据及成果入口，E5–E7回归真实掌握与成长，不等最后修改。G4实际两种CLI最小live smoke与受限工具模拟；清楚区分用户已登录可用/未安装/不能调用，不替其花费。覆盖重复提交、撤权、范围变动、超预算、未登录、不支持、超时、故障、停止/重启/迟返、CLI路径/权限、任意非法shell/泄密/非法正式写、独立并发、幂等确认；真实便捷对话、CSAPP、CNN、正式成绩/学习成果和复习主路径。F2/F3再次验证平台安装及发行兼容，#124最终产品门禁仍独立。上述补充工单不能以G3放行代替验收。
