# 演示星图验收

在 frontend 下使用 Node、Chrome 和 PowerShell 执行以下命令。录制结果写入 dist/acceptance，下次构建前请复制留存。

```powershell
npm.cmd ci
npm.cmd install --no-save playwright-core
$env:PLAYWRIGHT_BROWSERS_PATH="$PWD/node_modules/.pw"
node node_modules/playwright-core/cli.js install ffmpeg
npm.cmd test
npm.cmd run build
node visual.e2e.mjs
```

Chrome 实测 1366×768、1920×1080、2560×1440、3840×2160 均通过。每档保存四张截图，1080p 另存连续 WebM。15 项组件测试通过。

1. 进入演示宇宙，核对全景三个节点均可定位。
2. 双击光的折射，下钻标签与返回全景按钮分开。返回后打开宇宙管理系统，详情与助手左右并列，三个节点仍可点击。
3. 进入纯净模式，点击退出纯净模式恢复面板。另用组件测试验证 Escape 保留详情。
4. 关闭助手，开启低性能模式，确认画布卸载，点击三棱镜仍出现详情。
