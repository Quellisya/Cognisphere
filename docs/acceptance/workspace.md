# #11 本地工作区

在仓库根目录使用 Python 3.11+、Node 22.12+，浏览器测试需安装 Chrome。

```powershell
python -m pip install -r requirements.txt playwright
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend test
python workspace_e2e.py
python server.py
```

访问 http://127.0.0.1:8765 ，无需登录。选择创建工作区，填写名称和本机新目录或空目录的绝对路径。服务仅绑定 IPv4 回环，最后成功创建的路径保存在 ~/.cognisphere/current.json。Vite 单独运行仅供界面预览。

实测构建成功，前端 5 项测试通过。Chrome 临时工作区回归通过，创建“春分”后重启服务和浏览器上下文，显示原名称、路径、认知核心和空库提示。尝试在普通文件下创建子目录，显示失败提示，刷新仍为原库。测试时保持 8765 端口空闲。
