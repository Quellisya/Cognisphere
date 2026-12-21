import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.testclient import TestClient


def check(client, path):
    origin = "http://127.0.0.1:9060"
    client.headers.update({"Origin": origin, "X-Session": client.get("/api/session").json()["token"]})
    assert client.post("/api/workspace", json=dict(name="Fixture", path=path)).is_success
    bodies = [dict(id=i, name=i, kind="星系", parent="", color="#88ccff", x=1, y=2) for i in ("ai","math")]
    def save():
        return client.put("/api/bodies", params=dict(path=path), json=bodies)
    assert save().is_success

    def capture(source):
        return client.post("/api/v1/capture", json=dict(body="注意", source=source),
                           headers={"Idempotency-Key": str(uuid4())}).json()["id"]
    a, b = capture("model"), capture("mind")
    def link(target, revision, remove=False, kind="投影"):
        return client.put("/api/v1/links", headers={"X-Revision": str(revision)},
                          params=dict(remove=remove), json=dict(node=a, target=target, kind=kind))
    assert link("missing", 0).status_code == 422
    first = link("ai", 0).json()["links"][0]["id"]
    second = link("math", 1).json()["links"][1]["id"]
    assert link("math", 2).json()["revision"] == 2
    relation = link(b, 2, kind="对比").json()["links"][2]
    bodies[0]["name"] = "renamed"
    assert save().is_success

    def query(uid, projection=None):
        params = dict(path=path, entityId=uid)
        if projection:
            params.update(projectionId=projection)
        return client.get("/api/v2/neighborhood", params=params)
    assert query("ai").json()["notes"][0]["id"] == a
    assert query(b).json()["links"] == [relation]
    assert query(b, first).status_code == 404
    task = dict(source="学习日志", body_id=a, scope="注意", evidence="合成记录",
                difficulty="普通知识学习", output="摘要", criteria=[dict(dimension="理解", standard="解释")])
    frozen = client.post("/api/v1/tasks", json=task).json()
    assert query(b).json()["evidence"] == []
    for entry in (first, second):
        graph = query(a, entry).json()
        assert [row["id"] for row in graph["evidence"]] == [frozen["id"]]
        assert graph["reviews"] == []
        assert graph["entityId"] == a
        assert {n["id"]: n["source"] for n in graph["notes"]} == {a:"model", b:"mind"}
        assert {n["name"] for n in graph["bodies"]} == {"renamed", "math"}
    removed = bodies.pop(0)
    assert save().status_code == 409
    assert link("ai", 3, True).is_success
    assert save().is_success
    assert client.post("/api/v1/undo", headers={"X-Revision":"4"}).status_code == 409
    bodies.append(dict(removed, id=a))
    assert save().status_code == 409
    assert query(a, first).status_code == 404
    assert query(a, second).is_success
    synonym = capture("alias")
    assert client.post("/api/v1/merge", headers={"X-Revision": "4"},
                       json=dict(node=a, target=synonym)).is_success
    resolved = query(a, second).json()
    assert resolved["entityId"] == synonym
    assert [item["id"] for item in resolved["evidence"]] == [frozen["id"]]
    assert query(b).json()["evidence"] == []


def run_isolated():
    with TemporaryDirectory() as home:
        os.environ.update(COGNISPHERE_HOME=home, COGNISPHERE_PORT="9060")
        from server import app
        with TestClient(app, base_url="http://127.0.0.1:9060") as client:
            check(client, str(Path(home) / "space"))


def test_neighborhood():
    import subprocess
    import sys
    subprocess.run([sys.executable, __file__], check=True)


if __name__ == "__main__":
    run_isolated()
