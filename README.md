# 知穹 · Cognisphere v2.0.0

知穹是个人学习成果核验与认知建设工具，不是课程平台。从探索陌生知识、建立个人星图，到独立作答、到期复习与成果成长，用知识之间的关系展示真正掌握的内容。

## 快速开始（Windows x64）

1. 下载 GitHub Release 中的 Windows 完整 ZIP，核对发布页中的 SHA-256。准备 Python 3.13 x64（包含 venv 和 pip，并加入 PATH）。
2. 解压到新的、自己可写的本地目录。双击 START.cmd，首次自动安装并启动。分步命令行入口为 release/install.cmd 和 release/start.cmd。
3. 服务启动成功后打开 http://127.0.0.1:8765/ 。新建或选择工作区；原知识库放在程序目录之外。
4. 可配置自己的兼容 AI 服务并启用；无需反复为普通操作填写授权表。试着对向导说“帮我拓展机器学习的候选知识网络”，在预览中选择需要的知识并确认。
5. 从知识地块开始核验，查看到期复习和文明成长。退出时双击同一安装中的 STOP.cmd（或 release/stop.cmd），等待服务停止；只关闭浏览器不会停止后台服务。

更新前请独立备份数据并保留旧版，不直接覆盖旧安装。密钥、本机配置/数据库和个人知识原文不要公开分享。在线 AI 按服务商条款收费；本包不包含模型或密钥。

## Source and development

This is a clean source snapshot of the accepted product baseline, without private workspace data, historical screenshots/test outputs or incomplete local Git ancestry. The application code and authorized original project artwork are under Apache-2.0; see LICENSE and release/NOTICE.md for third-party notices.

Windows build prerequisites: Python 3.13 x64, Node.js 24 and npm 11. For a clean Git checkout, install frontend dependencies with npm ci in frontend, then npm run build; run node release_notices.mjs from the source root after the frontend build. For a complete offline-dependency Windows package, use python release/pack.py <new-output-directory> with network access for the locked build dependencies. The generated package includes the runtime wheel files, frontend output and notices. Do not use a personal installed app directory as source input.

This release provides a Windows local-browser application. Physical cross-machine operation, Docker image creation/import, full-scale complex scenarios and external CLI account compatibility are not claims of this release. See GitHub release notes for the validated scope.
