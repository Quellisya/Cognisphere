"""B1 real-loopback server regression; no user data, external service, or browser.

Run from a checkout with the frontend built: python -B -X utf8 qa/b1_workspace_api.py
"""
import base64
from io import BytesIO
import json
import zipfile
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import sysconfig
from contextlib import closing, contextmanager
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

import httpx


REPO = Path(__file__).resolve().parents[1]
READS = ("notes", "structure", "links", "echoes", "goals", "planner", "contributions", "chronicle")
SWITCHED = "工作区已切换，请重新打开"


@contextmanager
def service(home):
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    env = dict(os.environ, COGNISPHERE_HOME=str(home), COGNISPHERE_PORT=str(port))
    env.pop("COGNISPHERE_VOLUME", None)
    env["COGNISPHERE_AI_URL"] = "https://example.invalid"
    env.pop("COGNISPHERE_AI_KEY", None)
    executable = sys.executable
    if os.name == "nt" and sys.prefix != sys.base_prefix:
        # The venv Windows redirector launches a second PID. Start its base
        # interpreter with the same venv libraries so termination owns the real server.
        executable = sys._base_executable
        env["PYTHONPATH"] = sysconfig.get_path("purelib")
    with (home.parent / f"service-{port}.log").open("w+", encoding="utf8") as log:
        process = subprocess.Popen(
            [executable, "-B", "-X", "utf8", str(REPO / "server.py")],
            cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            with httpx.Client(base_url=url, trust_env=False, timeout=5) as client:
                for _ in range(100):
                    if process.poll() is not None:
                        break
                    try:
                        response = client.get("/api/session")
                        if response.is_success:
                            break
                    except (httpx.ConnectError, httpx.TimeoutException):
                        pass
                    time.sleep(.1)
                else:
                    raise AssertionError("B1 loopback service did not start")
                if process.poll() is not None:
                    log.seek(0)
                    raise AssertionError(log.read())
                client.headers.update({
                    "Origin": url, "X-Session": response.json()["token"],
                })
                landing = client.get("/")
                assert landing.status_code == 200 and "text/html" in landing.headers["content-type"], landing.text
                yield client
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=8)


def ok(response):
    assert response.is_success, (response.request.url, response.status_code, response.text)
    return response.json()


def status(response, expected, detail=None):
    assert response.status_code == expected, (response.request.url, expected, response.status_code, response.text)
    if detail is not None:
        assert response.json()["detail"] == detail, response.text


def body(name, parent="", kind="星系", **fields):
    return dict(id=str(uuid4()), name=name, kind=kind, parent=parent, x=21, y=35,
                color="#88ccff", **fields)


def save(client, workspace, rows):
    return client.put("/api/bodies", params={"path": str(workspace)}, json=rows)


def select(client, workspace):
    return client.post("/api/workspace/open", params={"path": str(workspace)})


def capture(client, workspace, message):
    return client.post(
        "/api/v1/capture", params={"path": str(workspace)},
        headers={"Idempotency-Key": str(uuid4())}, json={"body": message, "source": "B1 合成测试"},
    )


def session(client):
    return ok(client.get("/api/session"))


def snapshot(workspace):
    dbfile = workspace / "database" / "cognisphere.db"
    with closing(sqlite3.connect(dbfile.as_uri() + "?mode=ro", uri=True)) as db:
        return dict(
            bodies=json.loads(db.execute("SELECT data FROM sky WHERE id=1").fetchone()[0]),
            changes=db.execute("SELECT COUNT(*) FROM chronicle_changes").fetchone()[0],
            contributions=db.execute("SELECT COUNT(*) FROM contributions").fetchone()[0],
        )


def base_run(client, area):
    one, two = area / "一号空间", area / "二号空间"
    assert session(client)["workspace"] is None and session(client)["bodies"] == []
    for read in READS:
        status(client.get(f"/api/v1/{read}", params={"path": str(one)}), 409)
    status(save(client, one, []), 409)

    # Trailing separators must not create a different scope in navigation state.
    assert ok(client.post("/api/workspace", json={"name": "春分", "path": str(one) + "/"})) == {
        "name": "春分", "path": str(one),
    }
    manifest = json.loads((one / "universe.json").read_text("utf8"))
    assert session(client)["bodies"] == []
    assert ok(client.get("/api/v1/notes", params={"path": str(one)})) == []
    assert ok(client.get("/api/v1/echoes", params={"path": str(one)}))["due"] == []

    domain = body("计算机系统")
    [persisted] = ok(save(client, one, [domain]))
    assert persisted["id"] == domain["id"] and persisted["kind"] == "星系"
    assert "celestial" not in persisted and "management-star" not in json.dumps(persisted)
    p1 = body("CSAPP", domain["id"], "天体", celestial="行星")
    p2 = body("操作系统", domain["id"], "天体", celestial="行星")
    moon = body("课程实验", p1["id"], "天体", celestial="卫星")
    current = ok(save(client, one, [domain, p1]))
    current = ok(save(client, one, current + [p2, moon]))
    assert [x["id"] for x in current] == [domain["id"], p1["id"], p2["id"], moon["id"]]
    assert current[1]["x"] == p1["x"] and current[1]["y"] == p1["y"]

    # A role-less inherited hierarchy is not migrated or erased by the new optional field.
    inherited = body("旧分支", p2["id"], "天体")
    inherited_deep = body("旧分支下级", inherited["id"], "天体")
    current = ok(save(client, one, current + [inherited, inherited_deep]))
    assert not any("celestial" in x for x in current[-2:])
    old_client = next(x.copy() for x in current if x["id"] == p1["id"])
    del old_client["celestial"]
    old_client.update(x=67, y=14)
    current = ok(save(client, one, [old_client if x["id"] == old_client["id"] else x for x in current]))
    assert current[1]["id"] == p1["id"] and current[1]["celestial"] == "行星"
    assert current[1]["x"] == 67 and current[1]["y"] == 14 and current[3]["parent"] == p1["id"]

    pristine = snapshot(one)
    assert pristine["contributions"] == 0
    errors = [
        (current + [body("无星系", kind="天体", celestial="行星")], 422),
        (current + [body("卫星的卫星", moon["id"], "天体", celestial="卫星")], 422),
        (current + [body("未标类型且不直接位于星系", inherited["id"], "天体", celestial="卫星")], 422),
        (current + [body("将星系标为行星", celestial="行星")], 422),
        ([dict(x, celestial=None) if x["id"] == p1["id"] else x for x in current], 409),
        ([dict(x, kind="星系") if x["id"] == p1["id"] else x for x in current], 409),
        ([dict(x, parent="") if x["id"] == p1["id"] else x for x in current if x["id"] != domain["id"]], 422),
    ]
    for rows, code in errors:
        status(save(client, one, rows), code)
        assert snapshot(one) == pristine

    mine = ok(capture(client, one, "# 缓存\n仅一号空间可见。"))
    structure = ok(client.put(
        "/api/v1/links", params={"path": str(one)}, headers={"X-Revision": "0"},
        json={"node": mine["id"], "target": p1["id"], "kind": "投影"},
    ))
    assert structure["revision"] == 1
    linked = snapshot(one)

    assert ok(client.post("/api/workspace", json={"name": "冬至", "path": str(two)}))["path"] == str(two)
    assert session(client)["bodies"] == []
    yours = ok(capture(client, two, "# 语境\n仅二号空间可见。"))
    assert ok(client.get("/api/v1/notes", params={"path": str(two)})) == [yours]
    for read in READS:
        status(client.get(f"/api/v1/{read}", params={"path": str(one)}), 409, SWITCHED)
    scoped_a = {"path": str(one)}
    scoped_b = {"path": str(two)}
    assert [item["id"] for item in ok(client.get("/api/materials", params=scoped_b))] == [yours["id"]]
    status(client.get("/api/materials", params=scoped_a), 409, SWITCHED)
    status(client.get("/api/v1/weekly", params={**scoped_a, "zone": "UTC"}), 409, SWITCHED)
    status(client.get("/api/v1/weekly/2026-12-14/1/md",
                      params={**scoped_a, "preview": "true"}), 409, SWITCHED)
    status(client.post("/api/v1/backup", params={**scoped_a, "preview": "true"}), 409, SWITCHED)
    status(client.post(f"/api/v1/resources/{mine['id']}", params={**scoped_a, "save": "true"},
                       content=b"synthetic", headers={"Content-Type": "application/octet-stream",
                                                      "X-Source": "synthetic.txt"}), 409, SWITCHED)
    status(client.post("/api/chat", params=scoped_a, json={
        "mode": "local", "model": "fixture", "endpoint": "http://127.0.0.1:1", "prompt": "stale",
    }), 409, SWITCHED)
    assert not (area / "settings" / "usage.db").exists(), "Stale chat cannot register a call"
    status(save(client, one, current), 409, SWITCHED)
    status(capture(client, one, "不能写到二号空间"), 409, SWITCHED)
    for method, route, data in [
        ("PUT", "links", {"node": mine["id"], "target": p1["id"], "kind": "投影"}),
        ("PUT", "planner", {"version": 0}),
        ("POST", "contributions", {"node": p1["id"], "explanation": "合成", "endpoint": "", "model": ""}),
        ("POST", "contributions/connection", {"link": "absent", "category": "C",
                                               "explanation": "合成", "endpoint": "", "model": ""}),
        ("POST", "merge", {"node": mine["id"], "target": yours["id"]}),
        ("POST", "echoes/absent/prediction", {"cycle": "absent", "independent": True}),
        ("POST", "echoes/absent", {"cycle": "absent", "answer": "合成", "endpoint": "", "model": ""}),
    ]:
        status(client.request(method, f"/api/v1/{route}", params={"path": str(one)},
                              headers={"X-Revision": "0"}, json=data), 409, SWITCHED)
    status(client.post("/api/v1/undo", params={"path": str(one)}, headers={"X-Revision": "0"}), 409, SWITCHED)
    assert ok(client.get("/api/v1/notes")) == [yours] and session(client)["bodies"] == []

    status(select(client, area / "missing"), 422)
    assert session(client)["workspace"]["path"] == str(two)
    status(client.post("/api/workspace", json={"name": "碰撞", "path": str(one)}), 409)
    assert session(client)["workspace"]["path"] == str(two)
    assert ok(select(client, one))["name"] == "春分"
    assert session(client)["bodies"] == current
    assert ok(client.get("/api/v1/notes", params={"path": str(one)})) == [mine]
    # A correctly scoped preview exports only A after recovery.
    packed = ok(client.post("/api/v1/backup", params={**scoped_a, "preview": "true"}))
    with zipfile.ZipFile(BytesIO(base64.b64decode(packed["data"]))) as bundle:
        assert json.loads(bundle.read("universe.json")) == manifest
        note_names = [name for name in bundle.namelist() if name.startswith("knowledge/")]
        assert len(note_names) == 1 and mine["id"] in note_names[0]
    assert ok(client.post(f"/api/v1/resources/{mine['id']}", params=scoped_a,
                          headers={"Content-Type": "application/octet-stream"})) == {
        "items": [], "preview": None,
    }
    assert [item["id"] for item in ok(client.get("/api/materials", params=scoped_a))] == [mine["id"]]
    status(client.get("/api/v1/notes", params={"path": str(two)}), 409, SWITCHED)
    assert snapshot(one) == linked

    return one, current, mine, manifest


def run():
    assert (REPO / "frontend" / "dist" / "index.html").is_file(), "Build frontend first"
    with TemporaryDirectory(prefix="cog-b1-api-") as temporary:
        area = Path(temporary).resolve()
        home = area / "settings"
        with service(home) as client:
            one, bodies, note, manifest = base_run(client, area)
            old_token = session(client)["token"]
        with service(home) as client:
            after = session(client)
            assert after["token"] != old_token
            assert after["workspace"] == {"name": "春分", "path": str(one)}
            assert after["bodies"] == bodies
            assert ok(client.get("/api/v1/notes", params={"path": str(one)})) == [note]
            assert json.loads((one / "universe.json").read_text("utf8")) == manifest
            assert snapshot(one)["contributions"] == 0
    print("B1 real-loopback API: blank/new, typed + legacy hierarchy, 7 rejected mutations, stale scopes, recovery+restart passed")


if __name__ == "__main__":
    run()

