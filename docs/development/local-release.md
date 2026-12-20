# 本地启动 / Local quick start

只在本机访问 http://127.0.0.1:8765 （不要用 localhost 或局域网 IP）。初次构建要联网下载依赖。构建完成后可断网使用本地功能；外部资源链接和在线模型是例外。不要设置公网代理或把服务绑定到局域网。
Use the exact loopback URL above. Setup needs internet; built-in local features work after disconnecting. Optional external links and online models are not offline features.

## Docker Compose

在仓库根目录运行 / From the repository root:
```sh
docker compose up --build -d
```
选择「创建工作区」，目录填 **/data/my-universe**（容器内空目录，不是宿主机路径）。配置和工作区都在项目命名卷中。停止用 `docker compose down`，不要加 `-v`。以后离线启动用 `docker compose up --no-build --pull never -d`。
Create a workspace at **/data/my-universe** in the container. The named volume keeps settings and workspaces across restarts. Do not use `down -v` on personal data. To move or back up an installation, stop it and back up the entire data volume while stopped. Restore to an empty volume, preserve /data paths, and test on a copy before switching versions. Code rollback alone does not roll back workspace data.

## 从源码运行 / From source

Use Node 24 LTS and Python 3.13+ in a checkout you trust.
```sh
npm ci --prefix frontend
npm --prefix frontend run build
python -m venv .venv
```
Windows PowerShell:
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server.py
```
Linux / macOS:
```sh
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python server.py
```
选择一个空的绝对路径建库。停止用 Ctrl+C。备份和恢复时先停服，一起复制整个工作区和配置目录（默认用户目录下的 .cognisphere，或 COGNISPHERE_HOME）。在副本上验收，再升级；不要把个人工作区放在仓库里。
Use a new absolute directory. For backup or rollback stop the service first, copy the complete workspace plus settings directory, retain original absolute paths, and restore to a separate test copy before using personal data. There is no automatic cross-path migration promise.

## 可复现验收 / Verification

Install Playwright in the test venv (`python -m pip install playwright` and `python -m playwright install chromium`); use the venv's Python for the following:
- Source: `python release_e2e.py` (or add `--browser-channel chrome` for installed Chrome).
- Container: on a machine with Docker Linux engine running and port 8765 free, use a **new** project name: `docker compose -p cognisphere55-fixture up --build -d`, then `python release_e2e.py --compose`. This check requires a fresh session; never use an existing personal volume. Stop only this fixture: `docker compose -p cognisphere55-fixture down`.
- Automated workflow exercises both startup paths. Browser test blocks external requests and checks the first screen, local assets and session; it does not attest all optional feature paths.

## 素材与贡献安全 / Notices & safe contributions

The top-level Apache-2.0 license applies to project code; third-party packages and fonts retain their own terms. Production frontend dependencies and exact versions are in frontend/package-lock.json. Direct packages React, React DOM, React Three Fiber, Three.js, XYFlow and KaTeX declare MIT. KaTeX fonts are separate: preserve embedded rights and reserved names; [upstream font notice](https://github.com/KaTeX/KaTeX/issues/339) identifies SIL OFL 1.1. Browser assets are built locally, not fetched from a CDN. No external visual reference screenshots are part of the Docker context. Do not infer a license for new artwork from the project's code license. Before public distribution, review and include all applicable transitive, base image and font notices for the actual delivered image; this local setup is not publication approval.

只用合成示例复现问题，不提交笔记、附件、数据库、个人目录、配置文件、密钥或含个人数据的日志。新素材必须注明来源和再分发依据。疑似泄密先撤销凭据，私下联系维护者，不要在公开 issue 粘贴敏感内容。
Use synthetic fixtures only. Never commit personal notes, attachments, databases, keys or private logs. Record asset source and redistribution terms. Report security concerns privately to maintainers and redact sensitive information.
