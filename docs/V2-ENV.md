# V2 独立开发环境（#58）

从 148df76 后仅增加文档的 33cf03d 建立 dev/v2 和独立工作树 cog-v2-58（dev/v2-58）。在 V2 根目录执行以下命令。浏览器配置目录仅供 V2 使用。端口占用时保留原进程，查看 Docker 的绑定错误。

~~~powershell
docker compose -p cognisphere-v2 -f compose.v2.yaml up -d --build
& "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe" "--user-data-dir=$env:LOCALAPPDATA\Cognisphere-V2\Edge" http://127.0.0.1:8766
docker compose -p cognisphere-v2 -f compose.v2.yaml restart
docker compose -p cognisphere-v2 -f compose.v2.yaml down
~~~

前端沿用同源相对路径。设置 /data/settings 和工作区保存在 cognisphere-v2_universe。保留卷，不加 -v。更换宿主端口时同步修改 compose.v2.yaml 的回环映射、COGNISPHERE_PORT 及浏览器地址。容器内部仍监听 8765。直接运行 server.py 时此变量同时决定监听与受信任来源，默认 8765，须另外指定独立 COGNISPHERE_HOME。旧版验收脚本可能访问 8765，不用于并行环境。

## 验证记录

安装 requirements.txt 和 httpx、构建 frontend/dist 后运行 python v2_test.py。已验证占用端口报错、原监听仍可连接、拒绝错误主机、跨端口来源、错误或缺少会话，以及有效创建与保存。

Docker 实测使用独立项目 cog-v2-test58 和新卷 cog-v2-test58_universe。用 v2_test.check_workspace 传入指向 8766 的 httpx.Client 和 /data/test58，写入合成样本 V2 test / Alpha v1。restart 后 GET /api/session 返回原工作区和星系，down 再 up 后在独立临时 Edge 159.0.4402.72 配置下以 1366×768 打开并确认工作区名。测试容器已关闭，卷保留。V1 容器 c16e242a117f 启动时间和 cog-dev_universe 挂载未变，未读取个人数据。

- V1 镜像 sha256:34bbb593f0c1543a8c3e4bd16d62cad31eb2d7345ca019d321f53e73d7e8545b
- V2 镜像 sha256:3d25fd24de111abb2deb37ce121945cde94428ebf105405419f7997be7e07382
