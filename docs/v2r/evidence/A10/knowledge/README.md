# A10 / 知识建筑主动展开后的独立展馆
场景不是城市建筑内部，也不改变星体分类。宿主保存导航来源、机位与授权上下文；进入同一知识点只创建其展馆投影。A9 runtime/session.mjs 中 K-ATTN、K-MATMUL 为稳定示例身份，A5 generic/runtime/matrix-research-entry.json 是研究中心入口资产，不是本馆的静态背景。首次呈现的课程结构是演示展陈，不是用户的笔记或经过验证的学习证据。
- art-direction.md 是先于模型落盘的五段式设计单。
- knowledge-space.mjs 可直接编辑：curricula 决定每馆的真实内容与连线；coords / ports 决定器材位置与管路；MeshStandardMaterial 调节漫反射、金属、发光及粗糙度；update(t) 接收秒，驱动探针和信号流。没有网络、字体、图片或数据库依赖。
- 创建：createKnowledgeSpace(THREE,{knowledgeId,domain})；root 加入宿主 THREE.Scene。cameraPose 使用 position/target/up 数组。知识标注 anchors 有自己的世界位置，局部根变换为恒等时可直接投影。独立阅读台/回退层由宿主负责，不能在进入时隐式调用笔记生成。
- 拾取：Raycaster.intersectObjects(room.picks.map(p=>p.object),false)，取最近命中的 object.userData.pickId，调用 room.select(id)，展示 title/description。除基座外，实体仪器和实际导管均可点击。select 无效 ID 不改变选择。anchors 一条语义仅一个，picks 一条语义可多 mesh。
- 阅读与退出：room.setFocused(true) 冻结动效；用 room.describe() 继承原 knowledgeId、选中内容和读者上下文。宿主保存和恢复实际探索相机；只销毁场景实例，不销毁笔记。dispose 可以安全重复调用。
- CPU 复现：在仓库根执行 node docs/v2r/evidence/A10/knowledge/test-knowledge.mjs。用项目 A8 的真实离线 Three r187 构建 128/150/150 个 Mesh，各馆 4 展台＋3 个关系展签，分别用默认相机投影、穿过同馆全部交互物体做第一命中断言。检查切换后选择未变、非法 ID 不覆盖、释放可重复。测试不代表浏览器 GPU、性能、文字可读性或 G0 人工验收。
- 图形交互：打开 A10/runtime 的联调页。在源建筑主动「展开」后验证：环绕查看后墙与展台侧面→点亮站台与关系→阅读→返回原机位。K-ATTN 应见 Q/K/V 信号梳；K-MATMUL 应见行列的不同高亮组合；通用实体应见成组的立书与书挡。不把点击关系直接视为掌握或学习成长。