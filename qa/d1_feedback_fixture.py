"""Seed the D1 comparison in a fresh real personal workspace, with no paid service."""
from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from uuid import uuid4

import httpx

import g2_manual as manual
from b1_browser import spare_port


CONVERSATION = "G2 合成长对话 · 布局基线"
SUBJECTS = ("高速缓存", "虚拟内存", "矩阵乘法", "条件概率", "缓存局部性", "页表", "分块", "条件事件")
MODEL = "G2-local-synthetic-only"


def loopback_only(event, args):
    if event == "socket.connect" and isinstance(args[1], tuple) and args[1][0] != "127.0.0.1":
        raise PermissionError("D1 feedback verification only allows IPv4 loopback sockets")


def read_json(client, method, route, **params):
    return manual.request(client, method, route, **params)


@contextmanager
def synthetic_provider(run, client, query):
    provider = manual.ThreadingHTTPServer(("127.0.0.1", 0), manual.FixtureProvider)
    provider.calls = 0
    endpoint = f"http://127.0.0.1:{provider.server_port}/v1"
    marker = run / "seed-provider.json"
    manual.dump(marker, {"nonce": manual.read(run / "run.json")["nonce"], "endpoint": endpoint})
    worker = Thread(target=provider.serve_forever, daemon=True)
    worker.start()
    try:
        yield provider, endpoint
    finally:
        try:
            read_json(client, "PUT", manual.GUIDE + "/settings", json={**query, "mode": "skip"})
        finally:
            provider.shutdown()
            provider.server_close()
            worker.join(timeout=5)
            marker.unlink(missing_ok=True)


def long_conversation(client, run, query):
    route = manual.JOURNAL + "/conversations"
    with synthetic_provider(run, client, query) as (provider, endpoint):
        read_json(client, "PUT", manual.GUIDE + "/settings", json={
            **query, "mode": "local", "endpoint": endpoint, "model": MODEL,
        })
        convo = read_json(client, "POST", route, json={**query, "title": CONVERSATION, "recording": "allow"})
        prompts = []
        for i, subject in enumerate(SUBJECTS, 1):
            prompt = f"【G2 合成第 {i} 轮】请解释{subject}的概念与一个练习例。"
            prompts.append(prompt)
            result = read_json(client, "POST", manual.GUIDE + "/chat", json={
                **query, "prompt": prompt, "conversationId": convo["id"], "conversationVersion": convo["version"],
            })
            assert result["conversationTurnId"]
            detail = read_json(client, "GET", route + "/" + convo["id"], params=query)
            convo = detail["conversation"]
        assert provider.calls == len(SUBJECTS)
    assert prompts == [turn["prompt"] for turn in detail["turns"]]
    return convo, prompts


@contextmanager
def real_workspace(scratch_root=None):
    sys.addaudithook(loopback_only)
    with TemporaryDirectory(prefix="d1-feedback-", dir=scratch_root) as scratch:
        manual.TEMP_BASE = Path(scratch).resolve()
        manual.AREA = manual.TEMP_BASE / "cognisphere-g2-manual"
        manual.ensure_area()
        port, nonce = spare_port(), uuid4().hex
        assert port != manual.DEFAULT_PORT
        run = manual.AREA / f"run-d1-{nonce[:8]}"
        run.mkdir()
        path = run / "workspace"
        query = {"path": str(path)}
        manual.dump(run / "run.json", {"run": str(run), "marker": manual.MARKER, "nonce": nonce, "port": port})
        previous = {name: os.environ.get(name) for name in (
            "COGNISPHERE_HOME", "COGNISPHERE_PORT", "COGNISPHERE_AI_URL", "COGNISPHERE_AI_KEY", "COGNISPHERE_VOLUME",
        )}
        service = Thread(target=manual.serve, args=(run, nonce, port), daemon=True)
        service.start()
        url = f"http://127.0.0.1:{port}"
        try:
            with httpx.Client(base_url=url, timeout=25, trust_env=False) as client:
                end = monotonic() + 15
                while True:
                    try:
                        session = read_json(client, "GET", "/api/session", timeout=0.5)
                        break
                    except httpx.TransportError:
                        if not service.is_alive() or monotonic() > end:
                            raise
                        sleep(0.1)
                assert not session["workspace"], "An isolated D1 run must start without an active workspace"
                client.headers.update({"Origin": url, "X-Session": session["token"]})
                seed = manual.seed(client, path)
                convo, prompts = long_conversation(client, run, query)
                settings = read_json(client, "GET", manual.GUIDE + "/settings", params=query)
                assert settings["mode"] == "skip" and not settings["configured"]
                denied = client.put(manual.GUIDE + "/settings", json={**query, "mode": "online"})
                assert denied.status_code == 403
                yield url, run, path, client, seed, convo, prompts
        finally:
            manual.dump(run / "stop.json", {"nonce": nonce})
            service.join(timeout=8)
            for name, value in previous.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
            assert not service.is_alive(), "Isolated service did not stop"
