# 首次对话

安装项目依赖、Playwright Python 和 Chrome，确保 8765 端口空闲。执行 `npm --prefix frontend run build` 和 `python ai_e2e.py`。Chrome 回归通过。本机 HTTP 测试服务接收连接测试和切换后的模型请求，停止服务后输入保留，跳过后刷新仍可编辑工作区名称。

实际使用时启动 `python server.py`，访问 http://127.0.0.1:8765 。选择本地兼容服务，填写回环 HTTP 地址（含 /v1）和已安装模型名。在线模式需启动前在服务端设置 COGNISPHERE_AI_KEY，可用 COGNISPHERE_AI_URL 指定 HTTPS 基址（默认 https://api.openai.com/v1）。两种模式均使用 OpenAI 兼容的 chat/completions 非流式单轮接口。点击测试连接，再发送问题检查实际回答。测试会发送 Reply OK，在线调用可能收费。浏览器保存模型名、本地地址与选择，密钥仅在服务端。未实测商业服务或真实模型。
