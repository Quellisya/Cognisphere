# 资料导入

安装 requirements.txt、Playwright 和 Chrome，运行 npm.cmd --prefix frontend run build，再运行 python resources_e2e.py，默认端口 8765。隔离端口 8927 实测 Chrome 通过。创建工作区并保存笔记后，可在私人资料中预览 Markdown、关联后检查出处、用相同内容的 TXT 检查重复提示。回归还覆盖文字 PDF、模拟断网后重试读取网页以及损坏 PDF 重试。

文件上限 10 MB，文本上限 200 万字符，使用 UTF-8。扫描 PDF 无 OCR。网页读取需目标允许跨域并返回 HTML，可改用保存的 HTML。网页仅保存提取的文字和出处，不执行脚本。私人资料不进入助手上下文。
