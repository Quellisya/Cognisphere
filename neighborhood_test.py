import os
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.testclient import TestClient
from qa.c3_test_helpers import fixture_relation


class Model(BaseHTTPRequestHandler):
    def do_POST(self):
        prompt = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["messages"][-1]["content"]
        result = (dict(score=4, confidence="high", critical_error=False, sufficient=True, reason="正确")
                  if "score" in prompt else dict(question="如何分配权重？"))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(dict(choices=[dict(message=dict(content=json.dumps(result)))])).encode())


def check(client, path):
    origin = "http://127.0.0.1:9064"
    client.headers.update({"Origin": origin, "X-Session": client.get("/api/session").json()["token"]})
    assert client.post("/api/workspace", json=dict(name="Fixture", path=path)).is_success
    bodies = [dict(id=i, name=i, kind="天体" if i == "ai" else "星系", parent="", color="#88ccff", x=1, y=2) for i in ("ai","math")]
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
    relation = fixture_relation(client,path,a,b,"对比")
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
    with HTTPServer(("127.0.0.1", 0), Model) as service:
        Thread(target=service.serve_forever, daemon=True).start()
        for revision, action in enumerate(("ask", "answer")):
            result = client.post(f"/api/v1/tasks/{frozen['id']}/verification", json=dict(
                action=action, revision=revision, answer="按相关度归一化",
                endpoint=f"http://127.0.0.1:{service.server_port}", model="fixture"))
            assert result.is_success, result.text
        service.shutdown()
    assert result.json()["history"][0]["passed"]
    awards = client.get("/api/v1/contributions").json()
    assert awards
    assert link("math", 3).json()["revision"] == 3
    assert query(b).json()["evidence"] == []
    for entry in (first, second):
        graph = query(a, entry).json()
        assert [row["id"] for row in graph["evidence"]] == [frozen["id"]]
        assert len(graph["reviews"]) == 1
        assert graph["reviews"][0]["scope"] == "注意"
        assert client.get("/api/v1/contributions").json() == awards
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
    # A modern merge cannot silently repoint the earlier confirmed relation.
    assert client.post("/api/v1/merge", headers={"X-Revision": "4"},
                       json=dict(node=a, target=synonym)).status_code==409
    plan=client.post("/api/v2/changes/preview",json=dict(path=path,title="独立撤回合成关系",
        operations=[dict(id="remove",kind="relation",action="remove",reason="明确解除再测合并",relation=relation)])).raise_for_status().json()
    client.post("/api/v2/changes/"+plan["proposalId"]+"/confirm",
        json=dict(path=path,version=plan["version"],requestKey=str(uuid4()))).raise_for_status()
    assert client.post("/api/v1/merge", headers={"X-Revision": "5"},
                       json=dict(node=a, target=synonym)).is_success
    resolved = query(a, second).json()
    assert resolved["entityId"] == synonym
    assert [item["id"] for item in resolved["evidence"]] == [frozen["id"]]
    assert query(b).json()["evidence"] == []


def run_isolated():
    with TemporaryDirectory() as home:
        os.environ.update(COGNISPHERE_HOME=home, COGNISPHERE_PORT="9064")
        from server import app
        with TestClient(app, base_url="http://127.0.0.1:9064") as client:
            check(client, str(Path(home) / "space"))


def test_neighborhood():
    import subprocess
    import sys
    subprocess.run([sys.executable, __file__], check=True)


if __name__ == "__main__":
    run_isolated()
