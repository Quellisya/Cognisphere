"""J14. Run python migration_e2e.py from repo root. No listening sockets."""
import errno
import io
import json
import os
import sqlite3
import subprocess
import sys
import zipfile
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

V1 = "148df76729d9624cb31523c3cc1eb796ef3649dd"


def seed(client, path):
    client.post("/api/workspace", json=dict(name="合成宇宙", path=str(path))).raise_for_status()
    bodies = [dict(id=str(uuid4()), name=name, kind="星系", parent="", x=x, y=50, color="#88ccff")
              for name, x in [("数学", 25), ("心理学", 75)]]
    client.put("/api/bodies", params=dict(path=str(path)), json=bodies).raise_for_status()
    a, b = [client.post("/api/v1/capture", headers={"Idempotency-Key": str(uuid4())},
                        json=dict(body=note, source="fixture")).raise_for_status().json()["id"]
            for note in ["# 注意\n矩阵", "# 注意\n心理学"]]
    for revision, (target, kind) in enumerate([(b, "对比"), *[(body["id"], "投影") for body in bodies]]):
        client.put("/api/v1/links", headers={"X-Revision": str(revision)},
                   json=dict(node=a, target=target, kind=kind)).raise_for_status()
    client.post("/api/v1/resources/"+a+"?save=true", headers={"X-Source": "sample.txt",
                "Content-Type": "application/octet-stream"}, content=b"J14 sample").raise_for_status()

    # Seed historical achievements only. V1 settles both report revisions and grades a real review.
    prior = (datetime.now(timezone.utc)-timedelta(days=9)).isoformat()
    database = path/"database/cognisphere.db"
    with closing(sqlite3.connect(database)) as db:
        task = dict(scope="数学", criteria=[dict(dimension="理解", standard="加法")])
        state = dict(history=[dict(passed=True, index=0, question="1+1", at=prior)])
        db.execute("CREATE TABLE IF NOT EXISTS cognitive_tasks(id TEXT PRIMARY KEY,snapshot TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS verification(task TEXT PRIMARY KEY,revision INTEGER,state TEXT)")
        db.execute("INSERT INTO cognitive_tasks VALUES ('task',?)", (json.dumps(task),))
        db.execute("INSERT INTO verification VALUES ('task',1,?)", (json.dumps(state),))
        for key in ("award", "late"):
            db.execute("INSERT INTO contributions VALUES (?,?)", (key, json.dumps(dict(kind="M", raw=2, at=prior))))
            db.commit()
            client.get("/api/v1/weekly?zone=UTC").raise_for_status()
    unit = client.get("/api/v1/echoes").raise_for_status().json()["due"][0]
    grade = dict(score=3, reason="正确", confidence="high", critical_error=False, sufficient=True)
    with patch("verification.complete", return_value={"reply": json.dumps(grade)}):
        client.post("/api/v1/echoes/"+unit["id"], json=dict(cycle=unit["cycle"], answer="2",
                    endpoint="local", model="fixture")).raise_for_status()


def snapshot(client):
    def get(route):
        return client.get("/api/v1/"+route).raise_for_status().json()
    weekly = get("weekly?zone=UTC")
    assert weekly["lifetime"] > 0 and any(len(rows) == 2 for rows in weekly["history"])
    echoes = get("echoes")
    assert echoes["upcoming"] and echoes["states"]["数学"]["items"][0]["result"] == "独立正确"
    archive = client.post("/api/v1/backup").raise_for_status().content
    with zipfile.ZipFile(io.BytesIO(archive)) as package:
        attachments = json.loads(package.read("manifest.json"))["attachments"]
    assert len(attachments) == 1
    return archive, dict(bodies=client.get("/api/session").json()["bodies"], notes=get("notes"),
                         links=get("links"), attachments=attachments, reviews=echoes,
                         contributions=get("contributions"), reports=weekly)


def phase(root, action):
    frozen = action in ("seed", "rollback")
    if frozen:
        sys.path.insert(0, str(root/"v1"))
    settings = action if frozen else "candidate"
    os.environ.update(COGNISPHERE_PORT="9061", COGNISPHERE_HOME=str(root/settings))
    import server
    assert Path(server.__file__).parent == (root/"v1" if frozen else Path.cwd())
    # Frozen V1 requires this literal Origin header. TestClient never opens a socket.
    with TestClient(server.app, base_url="http://127.0.0.1:9061") as client:
        client.headers.update({"Origin": "http://127.0.0.1:8765" if frozen else "http://127.0.0.1:9061",
                               "X-Session": client.get("/api/session").json()["token"]})
        package, baseline = root/"original.zip", root/"baseline.json"
        if action == "seed":
            seed(client, root/"original")
            data, expected = snapshot(client)
            package.write_bytes(data)
            baseline.write_text(json.dumps(expected))
            return

        data = package.read_bytes()

        def restore(folder, content=data):
            return client.post("/api/v1/restore", params=dict(destination=str(root/folder)), content=content)

        if action == "interrupt":
            with patch.object(Path, "replace", side_effect=lambda *_: os._exit(77)):
                restore("interrupted")
        elif action == "restart":
            assert client.get("/api/session").json()["workspace"]["path"] == str(root/"first")
        else:
            restore(action+"-copy" if frozen else action).raise_for_status()
        if action == "first":
            assert restore("first").status_code == 422
            assert restore("broken", data[:len(data)//2]).status_code == 422
            with patch.object(Path, "write_bytes", side_effect=OSError(errno.ENOSPC, "disk full")):
                assert restore("full").status_code == 507
            assert client.get("/api/session").json()["workspace"]["path"] == str(root/"first")
        actual = snapshot(client)[1]
        for key, value in json.loads(baseline.read_text()).items():
            assert actual[key] == value, (action, key, actual[key], value)
        print(action, "matched", list(actual), flush=True)


def drill(root):
    files = subprocess.check_output(["git", "archive", "--format=zip", V1, "*.py"])
    with zipfile.ZipFile(io.BytesIO(files)) as archive:
        archive.extractall(root/"v1")
    (root/"v1/frontend/dist").mkdir(parents=True)
    for action in ("seed", "first", "interrupt", "restart", "second", "rollback"):
        result = subprocess.run([sys.executable, __file__, str(root), action])
        assert result.returncode == (77 if action == "interrupt" else 0), action


if __name__ == "__main__":
    if len(sys.argv) == 3:
        phase(Path(sys.argv[1]), sys.argv[2])
    else:
        with TemporaryDirectory() as directory:
            drill(Path(directory))
