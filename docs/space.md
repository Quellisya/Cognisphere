# 原创深空环境（#3）

星云与星尘由本项目 Space.tsx 的固定随机种子和 Canvas 渐变在本机生成。项目原创，随项目代码使用，无第三方素材或额外授权要求，未使用参考图像。

在 frontend 下运行 npm ci、npm test 和 npm run build。安装 Chrome 和测试工具（npm install --no-save --package-lock=false playwright-core@1.66.1）后执行 node space.e2e.mjs。

本次验证通过 3 个 DOM 测试和生产构建。Chrome 在阻断非本机请求后加载构建产物，两层画布均绘出内容，指针移向左上时近景水平位移大于远景。启用减少动态并移动指针后，两层水平位移均为零。
