# 天体详情验收

在 frontend 中执行 npm ci、npm test 和 npm run build。安装 Chrome，运行 npm install --no-save --package-lock=false playwright-core@1.66.1，再执行 node details.e2e.mjs。

本次 7 项 DOM 测试及 Chrome 回归通过。进入演示，悬停光的折射可看到通往三棱镜的航线，可见光谱变暗。依次单击光的折射和三棱镜，右侧面板随之更新四项信息。聚焦关闭按钮后按 Esc，焦点回到三棱镜。窄屏可滚动底部详情。资源和证据均为演示条目。
