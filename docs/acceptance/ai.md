# 首次对话

安装项目依赖、Playwright Python 和 Chrome，确保测试端口 8968 空闲。执行 `npm --prefix frontend run build` 和 `python ai_e2e.py`。Chrome 回归通过。本机 HTTP 测试服务接收连接测试和切换后的模型请求，停止服务后输入保留，跳过后刷新仍可编辑工作区名称。

实际使用时启动 `python server.py`，访问 http://127.0.0.1:8765 。选择本地兼容服务，填写回环 HTTP 地址（含 /v1）和已安装模型名。选择“在线 API”，填写模型名称、HTTPS 基址（默认 https://api.openai.com/v1）和 API 密钥，点击“保存配置”。地址不含 /chat/completions。服务设置对所有工作区生效，清除界面配置后回退到 COGNISPHERE_AI_KEY 和 COGNISPHERE_AI_URL。Windows 本机使用当前用户的 DPAPI 加密保存。Docker 和其他系统仅在服务进程内保留密钥，服务重启后需重新输入。两种模式均使用 OpenAI 兼容的 chat/completions 非流式单轮接口。点击测试连接，再发送问题检查实际回答。测试会发送 Reply OK，在线调用可能收费。浏览器保存模型名、本地地址与选择，密钥仅在服务端。未实测商业服务或真实模型。

## 权限与预算

在 knowledge 下创建名为“严格本地”的目录，把需保护的 Markdown 放入其中。该目录及子目录的笔记禁止附加给任何模型，移出目录即解除限制。其余笔记按所在目录、资料版本和服务逐次勾选授权，仅发送预览的前 400 字。服务端复核版本和目录。手动粘贴到消息中的文本按用户输入发送。模型只返回纯文本，无操作工具。

启动前可设 COGNISPHERE_LOCAL_FEE（默认 0）、COGNISPHERE_ONLINE_FEE（默认未知），按每次请求预估人民币金额。COGNISPHERE_DAY_LIMIT 与 COGNISPHERE_MONTH_LIMIT 默认不限，均以元为单位，最多两位小数。设置限额时未知费用会阻止付费调用。按本机日期、跨工作区累计，测试及失败尝试都在发起前计入，实际账单以服务商为准。

完成上述构建后运行 python privacy_e2e.py。Chrome 实测通过，严格本地笔记不可发送，授权笔记的指令文本仅作为资料进入本机测试服务，计费两次各 0.25 元后 0.50 元日限额阻止后续测试和对话，草稿保留。
