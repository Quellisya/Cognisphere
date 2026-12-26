"""G3 creator's live-provider trial in a separate synthetic workspace.

This does NOT activate or test any real service on launch. The user configures
and explicitly invokes the production guide UI (including online consent and
native-tool tests). Never load a personal workspace or inherited credential.
The original 8180 offline acceptance launcher remains independently usable.
"""
import argparse
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from uuid import uuid4
import json
import os
from pathlib import Path, PurePosixPath
from hashlib import sha256
import re
import sys
import threading
import time

import g3_manual as common

DEFAULT_PORT = 8190
common.AREA = common.TEMP_BASE / "cognisphere-g3-live-manual"
common.ACTIVE = common.AREA / "active.json"
common.MARKER = "cognisphere-G3-synthetic-live-provider-v1"
FROZEN_NAME = "g3-live-candidate.json"
FROZEN_SCHEMA = "cognisphere-g3-live-frozen-v1"
ORIGINAL_BUILD_IDENTITY = common.build_identity


def digest_file(path):
    h = sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def frozen_identity(required=False):
    """Verify an independently copied candidate, not merely a git checkout.

    The integration-owned manifest covers every file in the standalone tree.
    No directory symlinks/junctions, unchecked import shadowing, or unlisted
    dist assets. No writes to the candidate. Wrapper and daemon both verify.
    """
    repo = common.REPO.resolve()
    manifest = repo / FROZEN_NAME
    if not manifest.is_file():
        if required:
            raise RuntimeError("8190 必须使用已逐文件冻结的独立验收候选；拒绝共享开发目录。")
        return None
    if manifest.resolve() != manifest or manifest.is_symlink() or (repo / ".git").exists():
        raise RuntimeError("拒绝链接或共享 Git 开发目录中的冻结候选。")
    raw = manifest.read_bytes(); data = json.loads(raw.decode("utf-8-sig"))
    if data.get("schema") != FROZEN_SCHEMA or not isinstance(data.get("files"), dict):
        raise RuntimeError("冻结候选清单格式不匹配。")
    files = data["files"]
    baseline = data.get("baselineCommit", "")
    if not isinstance(baseline, str) or not re.fullmatch(r"[0-9a-f]{40}", baseline):
        raise RuntimeError("冻结候选缺少有效基线提交。")
    required_names = {"server.py", "guide_api.py", "verification.py", "echoes.py", "knowledge_map.py",
        "g3_learning_overview.py", "hydrology_atlas.json", "frontend/dist/index.html",
        "qa/g3_live_manual.py", "qa/g3_manual.py", "qa/g2_manual.py", "qa/g3_live_manual_start.cmd", "qa/g3_live_manual_stop.cmd"}
    if not required_names <= files.keys():
        raise RuntimeError("冻结候选缺少生产、运行素材或启动文件。")
    for relative, checksum in files.items():
        parsed = PurePosixPath(relative)
        if (not isinstance(relative, str) or not relative or relative == FROZEN_NAME or parsed.is_absolute()
                or parsed.as_posix() != relative or ".." in parsed.parts or "\\" in relative or ":" in relative
                or not isinstance(checksum, str) or not re.fullmatch(r"[0-9a-f]{64}", checksum)):
            raise RuntimeError("冻结候选清单包含不安全的文件路径或摘要。")
    canonical = json.dumps(files, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf8")
    candidate = sha256(canonical).hexdigest()
    if candidate != data.get("candidateSha256") or files["frontend/dist/index.html"] != data.get("indexSha256"):
        raise RuntimeError("冻结候选清单总摘要或入口摘要不匹配。")
    actual = set()
    for path in repo.rglob("*"):
        if path.is_symlink() or path.resolve() != path:
            raise RuntimeError("冻结候选含链接或联接点。")
        if path.is_file() and path != manifest:
            actual.add(path.relative_to(repo).as_posix())
    if actual != set(files):
        raise RuntimeError("冻结候选文件集合不匹配，缺失或多余文件拒绝运行。")
    for relative, checksum in files.items():
        path = repo / PurePosixPath(relative)
        if not path.is_file() or digest_file(path) != checksum:
            raise RuntimeError("冻结候选文件摘要不匹配：" + relative)
    assets = {PurePosixPath(name).name: checksum for name, checksum in files.items()
              if name.startswith("frontend/dist/assets/index-") and len(PurePosixPath(name).parts) == 4}
    if not assets:
        raise RuntimeError("冻结候选缺少实际前端入口资源。")
    return dict(indexSha256=files["frontend/dist/index.html"], gitHead=baseline, assets=assets,
                candidateSha256=candidate, manifestSha256=sha256(raw).hexdigest(),
                verifiedFileCount=len(files), distFileCount=sum(n.startswith("frontend/dist/") for n in files),
                runtimeRoot=str(repo), frozenRuntime=True)


def verify_servable(port, build):
    if build is None:
        return
    with common.httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=10) as client:
        root = client.get("/")
        if root.status_code != 200 or sha256(root.content).hexdigest() != build["indexSha256"]:
            raise RuntimeError("实际 HTTP 入口与独立冻结候选不一致。")
        for name, expected in build["assets"].items():
            r = client.get("/assets/" + name)
            if r.status_code != 200 or sha256(r.content).hexdigest() != expected:
                raise RuntimeError("实际 HTTP 前端资源与冻结候选不一致：" + name)


def serve(run, nonce, port):
    directory, marker = common.safe_run(run)
    if nonce != marker["nonce"] or port != marker["port"]:
        raise RuntimeError("验收实例 nonce 不匹配")
    frozen = frozen_identity(required=port == 8190)
    if frozen is not None and marker.get("build") != frozen:
        raise RuntimeError("父启动器与独立服务所验证的候选不是同一个版本。")
    # Independent home, workspace picker volume, archive/profile domain and
    # explicit dead fallback. Never inherit provider keys/URLs or personal
    # legacy files, even when this launcher is started from a configured shell.
    home = directory / "home"
    if home.exists() and (home.resolve() != home or home.is_symlink()):
        raise RuntimeError("验收配置目录无效")
    current = home / "current.json"
    if current.is_file() and not common.local_workspace_path(directory, common.read(current).get("path")):
        raise RuntimeError("拒绝恢复非本验收工作区")
    os.environ.update(COGNISPHERE_HOME=str(home), COGNISPHERE_PORT=str(port),
                      COGNISPHERE_VOLUME=str(directory), COGNISPHERE_AI_URL="http://127.0.0.1:9/v1")
    os.environ.pop("COGNISPHERE_AI_KEY", None)
    os.chdir(common.REPO)
    sys.path.insert(0, str(common.REPO))
    import server
    import guide_api
    import verification, echoes, contributions, weekly
    import uvicorn
    from fastapi.responses import JSONResponse
    if frozen is not None:
        expected_modules = {p.stem: p.resolve() for p in common.REPO.glob("*.py")}
        for name, module in list(sys.modules.items()):
            if name in expected_modules and module is not None:
                filename = getattr(module, "__file__", None)
                if not filename or Path(filename).resolve() != expected_modules[name]:
                    raise RuntimeError("实际运行模块未从独立冻结源加载：" + name)

    def local(value):
        return common.local_workspace_path(directory, value)

    def denied(message="只允许本次隔离合成验收工作区。"):
        return JSONResponse({"detail": message}, status_code=403)

    def seed_endpoint():
        try:
            data = common.read(directory / "seed-provider.json")
            return data["endpoint"] if data["nonce"] == nonce else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    # Synthetic seed only: reproduce realistic *synthetic* overdue review
    # records through the real verification endpoints, not through fake SQL.
    # No system-time change. Once fixture.json exists even a stale marker
    # cannot change real time; after initialization normal clock is restored.
    clock_path = directory / "seed-clock.json"
    if not (directory / "fixture.json").exists():
        class SeedClock(datetime):
            @classmethod
            def now(cls, tz=None):
                actual = datetime.now(tz)
                if (directory / "fixture.json").exists() or seed_endpoint() is None:
                    return actual
                try:
                    stamp = common.read(clock_path)
                    days = stamp.get("days")
                    if stamp.get("nonce") == nonce and type(days) is int and days in (-21, 0):
                        return actual + timedelta(days=days)
                except (OSError, ValueError, TypeError):
                    pass
                return actual
        for module in (verification, echoes, contributions, weekly):
            module.datetime = SeedClock

    def current_profile():
        # Used only to bound old local model interfaces, never to fetch/invoke
        # a model. Modern guide/C2/C5 use the original scoped service themselves.
        try:
            root = server.active_workspace()
            if not local(str(root)):
                return None
            with guide_api.LOCK:
                return guide_api.load_profile(home, guide_api.profile_id(root))
        except Exception:
            return None

    def denied_legacy_fields(value, endpoint, model):
        # Old interfaces accept model/endpoint in the browser body, but they
        # must not silently target arbitrary local servers or inherited online
        # credentials. Actual online guide interactions go through production
        # scoped routes, with the product's usual allowPaid/authorization gates.
        if isinstance(value, list):
            return any(denied_legacy_fields(v, endpoint, model) for v in value)
        if not isinstance(value, dict):
            return False
        for key, val in value.items():
            if key == "mode" and val == "online":
                return True
            if key == "allowPaid" and val is True:
                return True
            if key == "endpoint" and isinstance(val, str) and val and val != endpoint:
                return True
            if key == "model" and isinstance(val, str) and val and val != model:
                return True
            if denied_legacy_fields(val, endpoint, model):
                return True
        return False

    @server.app.middleware("http")
    async def isolate(req, call_next):
        if current.is_file():
            try:
                if not local(common.read(current).get("path")):
                    return denied()
            except (OSError, ValueError):
                return denied()
        if req.query_params.get("path") and not local(req.query_params.get("path")):
            return denied()
        payload = None
        if req.method in ("POST", "PUT", "PATCH") and "application/json" in req.headers.get("content-type", ""):
            try:
                payload = await req.json()
            except Exception:
                return denied("无效的请求。")
            if isinstance(payload, dict) and payload.get("path") and not local(payload["path"]):
                return denied()
        route = req.url.path
        if req.method == "POST" and route == "/api/workspace" and (not isinstance(payload, dict) or not local(payload.get("path"))):
            return denied()
        if req.method == "POST" and route == "/api/workspace/open" and not local(req.query_params.get("path")):
            return denied()
        if route in ("/api/v1/restore", "/api/chat", "/api/v1/provider"):
            return denied("不能导入个人备份或使用旧式共享密钥/模型通道。请在 AI 向导配置本工作区服务。")
        if req.method == "PUT" and route == common.GUIDE + "/settings":
            if not isinstance(payload, dict) or payload.get("useLegacy"):
                return denied("请为本合成工作区单独配置服务，不迁移个人密钥。")
            # Production guide settings performs HTTPS/loopback validation,
            # DPAPI persistence, redaction, exact workspace/revision checks.
            # Do NOT place the secret in this harness, log, or fixture receipt.
        if route.startswith("/api/v1/") and req.method in ("POST", "PUT", "PATCH") and isinstance(payload, dict):
            profile = current_profile()
            endpoint = seed_endpoint() or (profile.get("endpoint") if profile and profile.get("mode") == "local" else None)
            model = common.MODEL if seed_endpoint() else (guide_api.active_model(profile) if profile and profile.get("mode") == "local" else None)
            if denied_legacy_fields(payload, endpoint, model):
                return denied("此旧式核验入口须使用已配置的本地服务；在线向导和原生工具请使用工作区的正常授权入口。")
        return await call_next(req)

    # Access log disabled here so credential-bearing accidental URLs cannot be
    # retained in the isolated server log; production guide responses redact.
    service = uvicorn.Server(uvicorn.Config(server.app, host="127.0.0.1", port=port,
                                            proxy_headers=False, access_log=False))

    def monitor():
        while not service.should_exit:
            try:
                if common.read(directory / "stop.json").get("nonce") == nonce:
                    service.should_exit = True
                    return
            except (OSError, ValueError):
                pass
            time.sleep(.25)

    threading.Thread(target=monitor, daemon=True).start()
    service.run()


def seed_live(c, workspace):
    """Existing real G3 fixture plus honest *synthetic* learning examples."""
    fixture = common.seed(c, workspace)
    q = {"path": str(workspace)}
    def get(route, **fields):
        return common.request(c, "GET", route, params={**q, **fields})
    def post(route, **fields):
        return common.request(c, "POST", route, json={**q, **fields})
    def config(**fields):
        return common.request(c, "PUT", common.GUIDE + "/settings", json={**q, **fields})
    nav = get(common.SURFACE + "/navigation")
    plots = {p["name"]: p for p in nav["plots"]}
    old, vm, cache = (plots[key] for key in ("分块矩阵乘法", "虚拟内存", "高速缓存"))
    provider = ThreadingHTTPServer(("127.0.0.1", 0), common.FixtureProvider)
    provider.verification_calls = []; provider.dialog_calls = 0
    nonce = common.read(workspace.parent / "run.json")["nonce"]
    marker = workspace.parent / "seed-provider.json"
    clock = workspace.parent / "seed-clock.json"
    endpoint = f"http://127.0.0.1:{provider.server_port}/v1"
    common.dump(marker, dict(nonce=nonce, endpoint=endpoint))
    thread = threading.Thread(target=provider.serve_forever, daemon=True); thread.start()
    def mark(days): common.dump(clock, dict(nonce=nonce, days=days))
    def verify(plot, rounds, source):
        task = common.request(c, "POST", "/api/v1/tasks", params=q, json=dict(
            body_id=plot["knowledgeId"], source="学习日志", evidence=source, scope=plot["name"] + " · G3合成核验",
            difficulty="普通知识学习", output="仅为合成测试，不是本人学习成果",
            criteria=[dict(dimension="理解", standard="解释核心机制"), dict(dimension="应用", standard="提出独立应用例证")]))
        uri = "/api/v1/tasks/" + task["id"] + "/verification"
        state = get(uri)
        for _ in range(rounds):
            for action in ("ask", "answer"):
                state = common.request(c, "POST", uri, params=q, json=dict(action=action, revision=state["revision"],
                    mode="独立", endpoint=endpoint, model=common.MODEL, answer="G3 隔离合成协议回答"))
        assert len(state["history"]) == rounds and all(i["passed"] for i in state["history"])
        return task
    try:
        config(mode="local", endpoint=endpoint, model=common.MODEL)
        mark(-21)
        old_task = verify(old, 2, "G3 历史合成学习样例；非真实个人学习。实际测试时钟回放21天前。")
        mark(0)
        partial_task = verify(vm, 1, "G3 当前部分核验合成样例；非真实个人学习。")
    finally:
        # Restore before handing any real user/provider access to this service.
        try:mark(0);config(mode="skip")
        finally:
            provider.shutdown(); provider.server_close();thread.join(5)
            marker.unlink(missing_ok=True);clock.unlink(missing_ok=True)
    goal = common.request(c, "POST", "/api/v1/goals", params=q, json=dict(types=["探索"],
        scope="G3 CSAPP 合成复习路线", deadline=(datetime.now(timezone.utc).date()+timedelta(days=30)).isoformat(),
        budget="合成三阶段", outcome="仅用于亲验真实保存路线顺序", stages=[dict(node=p["knowledgeId"]) for p in (cache, vm, old)]))
    overview = get("/api/v2/learning-overview")
    old_actual = get("/api/v2/learning-overview", plotId=old["id"])["target"]
    partial = get("/api/v2/learning-overview", plotId=vm["id"])["target"]
    assert overview["growth"]["construction"] >= 2 and old_actual["state"] == "unlocked"
    assert old_actual["review"]["overdue"] == 2
    assert partial["state"] == "pending" and partial["verificationTasks"][0]["id"] == partial_task["id"] and partial["verificationTasks"][0]["remainingCriteria"] == 1
    assert provider.verification_calls == ["ask", "answer"]*3 and not marker.exists() and not clock.exists()
    assert get(common.GUIDE + "/settings")["mode"] == "skip"
    fixture.update(oldVerifiedPlot=old["id"],oldTaskId=old_task["id"],partialTaskId=partial_task["id"],
                   learningGoalId=goal["id"],historicalSyntheticClockDays=-21,realClockRestored=True,
                   additionalSyntheticVerificationProtocolCalls=provider.verification_calls,
                   overdueReviewCount=overview["learning"]["overdueReviewCount"])
    return fixture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "stop", "status", "serve"])
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--run")
    parser.add_argument("--nonce")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535 or args.port == 8180:
        parser.error("真实服务体验不得占用原 8180 验收入口。")
    if args.action == "serve":
        serve(args.run, args.nonce, args.port)
    elif args.action == "start":
        # 8190 is exclusively the immutable standalone candidate. Ordinary
        # repository smoke runs may use another port, never the creator port.
        frozen = frozen_identity(required=args.port == 8190)
        if frozen is not None:
            # Reuse verified manifest identity in the original launcher, no Git
            # command or mtime approximation in the standalone copy.
            common.build_identity = lambda: frozen_identity(required=True)
            if common.ACTIVE.exists():
                _, previous = common.safe_run(common.read(common.ACTIVE)["run"])
                if common.live(previous) and previous.get("build") != frozen:
                    raise RuntimeError("当前已有另一候选正在运行，请先明确停止旧候选；不覆盖其工作区。")
                if previous.get("port") != args.port and not args.fresh:
                    raise RuntimeError("上一合成运行端口不同；请先明确停止旧运行，再用 --fresh 创建新端口，保留原数据。")
        else:
            common.build_identity = ORIGINAL_BUILD_IDENTITY
        common.start(args.port, True if frozen else args.no_open, args.fresh, runner=__file__, reset_profile=False, seed_fn=seed_live)
        if frozen is not None:
            p, marker = common.safe_run(common.read(common.ACTIVE)["run"])
            if marker.get("build") != frozen:
                raise RuntimeError("运行候选回执不匹配。")
            try:
                verify_servable(marker["port"], frozen)
            except Exception:
                common.dump(p / "stop.json", {"nonce": marker["nonce"]})
                raise
            print("独立冻结候选实际 HTTP/JS/CSS 摘要通过：" + frozen["candidateSha256"])
            if not args.no_open:
                common.webbrowser.open(f"http://127.0.0.1:{marker['port']}/")
        print("仅本合成工作区；真实在线/本地模型须由本人配置并显式测试或发送，启动不调用真实模型。")
    elif args.action == "stop":
        common.stop()
    elif common.ACTIVE.exists():
        p, m = common.safe_run(common.read(common.ACTIVE)["run"])
        print("运行中" if common.live(m) else "未运行", f"http://127.0.0.1:{m['port']}/", p)
    else:
        print("未准备独立真实服务体验工作区。")


if __name__ == "__main__":
    main()
