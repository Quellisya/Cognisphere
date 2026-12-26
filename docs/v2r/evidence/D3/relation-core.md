# D3 #100 · 关系及原始依据核心回归（开发子项，非总验收）

基线 D2 checkpoint 05f149c。只补 C3 现有语义，不重写 D2 候选账本或正式审批。

- evidence.restore 是现有 C3 的显式预览操作，只接受已撤回的稳定 proofId/relationId。创造者手动预览、核当前两端和原始来源权限，原始锚点及依赖有效；不允许重新填写结论或版本、不自动恢复已永久丢失原文或撤权资料。原证明身份/序号、关系身份、适用条件保持。同原文无关修改后的唯一定位可复用已有版本核验。
- proof_state 增加 sourceConflict（真实同一来源内部立场冲突）与 independentConflict（独立来源的相反结论）分别显示。复制/转引/同一笔记来源不增加独立票；同源确切矛盾与独立矛盾均保持 pending，不伪造新的支持。原总 conflict、状态及旧引用兼容。
- pending_links(db,ctx,rows=None) 单独只读元数据；待证且当前两端读策略允许、主归属/共享投影所在至少一个有效行星方可呈现。无依据正文、无正式航行资格；原 effective_links、推理和贡献检查不改。实际产品 UI 路径由独立装配/验收完成。
- 实际 production loopback qa/d3_relation_api.py（隔离合成源、零外部/模型）：普通提及、稳定原文引用均不建边；两独立原始依据提交、撤回一份仍有效、最后撤回同关系待证，不进入已确认链接集合；读取权限撤回使待证路标隐藏且原依据恢复被阻断；原文锚失效拒恢复；恢复原始片段后预览确认沿用同proofId，同requestKey 幂等；重启保身份，真实C3撤销；同源相反立场与独立新来源相反立场分别产生对应冲突，不重复计独立票。两次实际本地测试通过，旧 test_d2_scanner.py 6/6通过。
- 未以本子项签 D3 全链；真实 UI 三层导航、候选拒绝/恢复与星图画面、既有全回归、最终 #124 创造者复验仍由各独立QA完成。
- 源 SHA256：c3_changes.py B2273031321B83E0C00839B9C8D1A406E44CF09AEF0320BB9B751632F9F5F165；qa/d3_relation_api.py 22AD88B945812C96D14129E9B4133D0D80C13B7F49162922B52444AF23A50CFB。

## 安全补充 R02（原开发首轮记录保留）
独立源码审查发现旧关系只读投影的原文读取权限缺口。现两端严格当前read策略筛选（不可读则整关系不显示），单独证据源撤权时保关系真实状态、匿名脱敏计数，不保来源ID、版本、指针、标题、摘录或独有claim/conditions；历史入口、已有幂等receipt亦按当前权限脱敏，不改原始历史。旧允许域幂等结果不变。归档唯一本域端点不进入effective_links，原正式状态与证据历史保留；不能恢复其原依据，实际恢复该归档行星后同一稳定关系重新可见。未归属合法源仍可读取、核验。
实际同一隔离loopback测试追加第三来源域撤权、独有claim和条件脱敏，验证GET relations、旧幂等receipt、history无源ID/version/title/excerpt/独有claim/conditions。端点读撤权整边不返回、pending隐藏、旧receipt空relationStates、新restore预览targets/前后为空且确认拒绝；D1真实archive/restore验证待证及已确认边导航状态，原历史保留。复跑PASS。
最终安全冻结（替代上节首轮源码哈希）：c3_changes.py F11762456E51DAED8F74C324D5F3983373EDBEA72F74579D3EF930DE4735F600；approval.py 1B6E3DF398D5C84C335058D59589AACC9F4AE16850A53D3238A3D8366A5A072C；qa/d3_relation_api.py 556BE52C9439D31693719BE2F4BC176EEF538481A0BA6A54E12A2F4AFBE3D24C。
本开发子项不签浏览器/全部产品回归门。实际导航装配侧另保证confirmed及pending均取严格端点读取权限。
