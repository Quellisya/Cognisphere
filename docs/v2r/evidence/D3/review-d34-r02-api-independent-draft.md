# D3 + D4 R02 核心 API 独立技术审查（草稿，待真实浏览器）
范围：当前冻结候选的真实独立 API 证据与执行脚本，只读核查。未运行CPU重回归、浏览器或GPU；不签最终G3、最终艺术及实际导航画面。D4历史场景 helper本人参与制作，实际画面由独立QA验收。

## 一致性
现场 dist/index.html SHA256 459293f2a816fdcb2d1a95ba1142d6323ae4740e44d19749518bd51209011ae1，与D3 attempt02/03补证、D4 attempt01各自 indexSHA256一致。逐一核验三个候选清单生产文件249/249、dist123/123、通用脚本8/8、D2脚本13/13、D4脚本5/5。D3 attempt02当时6/6脚本匹配；补证后清单7/7匹配，同一生产构建未变。D3 supplement priorSHA与原失败回执逐字节匹配，使用同一真实隔离合成工作区，不冒称首次全过。

## D3 实际核心+失败补证
- attempt01热/负载预检失败，未启动浏览器，不能当产品实测。
- attempt02真实15/15本地巡检，0失败/0模型；真实跨域两端必需结构权限，任一deny阻断，撤权前的真实preview确认409，重新授权后旧preview仍409，重新正式审批才通过。撤销只撤实际先前提交，不移除后来的独立原文，同一原有关系仍有效。
- 现有关系13条依据（3原始claim/条件条目来自A/B，10转引不冒独立）。实际撤A的一个X依据后仍 same edgeId confirmed、independentCount2（A的Y/B的X）；撤尽后 same edgeId pending、独立0、有效图不再包含该关系；再恢复A原有X/Y两个proofId，同原13条proofId、同edgeId、confirmed、独立2，除撤回的B外12条有效（包括10转引仍非独立）。原关系保留、无复制。两端库read撤回时恢复被阻断，真实结构快照不变。
- attempt02的后置断言错误假定整体scope变更后旧ignored必仍有效，实际旧建议安全失效，因此原run仍为 failed（failure文本为空的AssertionError）；不将其状态改成pass。attempt03在相同隔离卷显示原记录同ID旧rev3 expired、无来源泄露；实际16/16新巡检形成同stable ID新rev，用户重新忽略后rev5；真重启保持同ID同rev且仍ignored，不重新进入pending，原 scoped undo保持。
- attempt03真实删除一个合成原文件（非用户资料），其SHA对应原版本，formalDiff仅该文件、0table/database变化，404原文，原稳定关系 pending、有效推断/导航移除、撤源片段不可复活；modelCalls/onlineCalls/cost皆0。
- D3证据为02已完成核心步骤+03补证联合使用，不隐去原失败，也不把只读校验代替实际浏览器。

## D4 实际 API
- attempt01 passed。显式move preview含真实受影响原文版本/引用、正式关系、学习目标及项目/核验依据；取消后旧token409，未自动应用。实际跨天体移动A的手调坐标 (60,-112) 保留，plotId/knowledgeId/noteId、recipe/stage1/unlocked/scale相等。明确merge让不同A/A2身份同归新域，不合并原文/学习成果；A2随后显式split到新天体并保持真实身份。原地址port bc783604…cb7c稳定，历史to仍中间星，current链式解析到最新实际归属 (60,-112)，重启仍同port。冲突preview必须拒绝或明确另列新坐标，而不是静默覆盖。
- 环境显式preview/cancel拒旧token；实际原wetland-archipelago seed1810027963→temperate-coast同seed historyRevision1，再明确恢复实际历史before配方，wetland-archipelago同seed historyRevision2。现有plot坐标/状态/身份不变；外观恢复真实历史slate/scale1且同plot。重启 sameBusiness=true，结构快照一致。
- D4受影响业务（核验、任务、学习计划、贡献与正式关系）业务快照保持；确认和恢复均非重复知识奖励。原址历史不自动生成 formal edge。
- 归档目标仍有共享所有权时永久删除被阻断并列真实迁移目的；显式归档/恢复后旧源星历史标记sourceArchived变化；删除空的旧港源球需要明确永久确认，随后sourceGone=true，原port历史current仍指向最新真实星球，不能强造已不存在的源球。
- 辅助真实domain-api-receipt与history-read-api-receipt（另小隔离实验）验证已占地/历史港/新河道显式冲突拒绝、旧型恢复/不安全地块block、重启no write，以及中间历史星/源/当前目的任一读拒绝时不泄漏旧ID/reason和current，恢复权限后原port精确复现且不写正式数据；删除旧球原文保留且无可访问旧港。由此消除先前源码疑虑。

## 技术判定
当前真实 API 组合足以通过 D3/D4 核心业务技术分项，未见新增硬阻碍。仍等待 QA 实际浏览器：D3正式/待证/临时路线视觉隔离与原文回返；D4取消/确定及真实跨星原港→当前地块、返回真实历史、历史环境只读/实际恢复。D4场景 helper本人的代码不代签自己的画面。G3总体验收、全产品最终美术和真人创造者验收仍独立。

## Final R02 browser receipts / final technical judgment

The following final independent QA captures supersede the earlier pending-browser conclusion, not the preserved failed attempts. All use production index SHA256 `459293f2a816fdcb2d1a95ba1142d6323ae4740e44d19749518bd51209011ae1`; current final manifest comparison: 249/249 production, 123/123 dist, 8/8 general scripts, 13/13 D2, 7/7 D3, 5/5 D4. Production baseline HEAD `05f149c7232acb031ed12dab839cb7dafbb618e8`. Browser candidate-input SHA D3 `4fb67676f6de7d39238e12b50f14c842fd4c2f46ef129cc9601dc7b548a4ca35`; D4 final `606528c98b8316f9e69c86b35ed2fb6529a2044835cb962b5036088bd17a8de1`; sole manifest difference is `qa/d4_browser.py` locator/test-only, no production or dist difference.

- D3 `D3/browser-r02-attempt01/d3-browser-result.json`, SHA256 `cde024f1070d73bc84b53f9a37ef69d2c4b93ccec2bcd3cf5684d86bb5dd0b42`, passed. 51 trusted events, 187 loopback responses, zero outbound attempts/page errors/models. Actual authored links and four distinct semantic layers; actual confirmed directional navigation from source to destination across two worlds, 254 native samples over progress 0→1; source plot/camera and scroll restored exactly (error 0, scroll 0→0). Withdrawal keeps same relation ID but draws only the pending layer (no semantic route); restoration same relation and actual proof ID. Combined with API attempt02 and supplement03, technical D3 PASS.
- D4 `D4/browser-r02-attempt01/d4-browser-result.json`, SHA256 `03c5a0ec7574be2330f9fdb761d73b807d207180fe3e96a48889f4ed3285256d`, remains failed (target-star label selector timed out; no fabricated pass). Final `D4/browser-r02-attempt02/d4-browser-result.json`, SHA256 `cf1ae1758c44b5ceebf7c4dd09bb8ca30e08e3d6abf5288520f6723cee57d76c`, passed. Actual signed move preview canceled with no formal write; explicit confirmation retains manually set (60,-112), stable plot/knowledge/note. Actual former site displays only its historical marker (not a plot or formal relation), actual cross-world history jump 254 native samples to current real plot; back camera error 0, no formal write. 24 trusted events, 77 loopback responses, zero outbound attempts/page errors; D4 API01 and independent permission receipt cover replay, history across further moves/restart, original text and no automatic relationship/reward writes. Combined technical D4 PASS.

Scope: technical D3 and D4 pass on fixed production bytes and real independent QA; no extra GPU run or self-sign of D4 scene aesthetics. G3 and #124 final creator/product acceptance remain separately pending; aesthetic polish is not claimed, and no additional decorative work is prerequisite to this technical judgment.