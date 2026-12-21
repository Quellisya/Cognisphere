import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.testclient import TestClient


def check(c, path):
    c.headers.update({"Origin": "http://127.0.0.1:9070", "X-Session": c.get("/api/session").json()["token"]})
    assert c.post("/api/workspace", json=dict(name="Fixture", path=path)).is_success
    sky = [dict(id=f"b{i}", name=f"星系{i}", kind="星系", parent="b201" if i == 9999 else "",
                color="#88ccff", x=1, y=2) for i in range(10000)]
    assert c.put("/api/bodies", params=dict(path=path), json=sky).is_success

    def lookup(q):
        r = c.post("/api/v2/retrieve", json=dict(path=path, query=q))
        assert r.is_success, r.text
        return r.json()

    hit = lookup("帮我找星系9999")
    assert hit["results"][0]["id"] == "b9999" and "b201" in hit["answer"]
    assert lookup("星系")["omitted"] == 9990
    assert "未知" in lookup("找不到的词")["answer"]
    def capture(body):
        return c.post("/api/v1/capture", json=dict(body=body, source="fixture"),
                      headers={"Idempotency-Key": str(uuid4())}).json()["id"]

    a, b, alias = map(capture, ["矩阵乘法", "向量", "矩阵积"])
    for i, (target, kind) in enumerate([("b9999", "投影"), (b, "应用")]):
        assert c.put("/api/v1/links", headers={"X-Revision": str(i)},
                     json=dict(node=a, target=target, kind=kind)).is_success
    assert c.post("/api/v1/merge", headers={"X-Revision":"2"}, json=dict(node=a,target=alias)).is_success
    task = dict(source="学习日志", body_id=a, scope="计算训练", evidence="合成记录",
                difficulty="普通知识学习", output="摘要", criteria=[dict(dimension="理解", standard="解释")])
    tid = c.post("/api/v1/tasks", json=task).json()["id"]
    assert lookup("矩阵乘法")["results"][0]["id"] == alias
    assert alias in lookup("向量")["answer"]
    assert all(v in lookup("计算训练")["answer"] for v in (tid, alias, "b9999", "b201"))
    assert c.post("/api/v2/retrieve", json=dict(path=path+"2", query="b201")).status_code == 409
    secret = capture("PRIVATE_ONLY")
    folder = Path(path) / "knowledge"
    private = folder / "严格本地"
    private.mkdir()
    (folder / f"{secret}.md").rename(private / f"{secret}.md")
    assert "PRIVATE_ONLY" not in lookup("PRIVATE_ONLY")["answer"]

    from http.server import HTTPServer, BaseHTTPRequestHandler
    from threading import Thread
    import json
    requests = []

    class Model(BaseHTTPRequestHandler):
        def do_POST(self):
            requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"choices":[{"message":{"content":"ok"}}]}')

    with HTTPServer(("127.0.0.1", 0), Model) as service:
        Thread(target=service.serve_forever, daemon=True).start()
        endpoint = f"http://127.0.0.1:{service.server_port}"
        items = {m["id"]: m for m in c.get("/api/materials").json()}

        def send(uid, **changes):
            grant = dict(items[uid], model="fixture", purpose="explain", service=endpoint)
            data = dict(mode="local", model="fixture", prompt="explain", endpoint=endpoint, grant=grant)
            return c.post("/api/chat", json={**data, **changes})

        assert send(secret).status_code == 403
        assert send(b, model="other").status_code == 403
        assert send(b, prompt="other").status_code == 403
        assert send(b, endpoint=endpoint+"/new").status_code == 403
        os.environ["COGNISPHERE_AI_URL"] = "https://changed.invalid/v1"
        assert send(b).status_code == 403
        os.environ["COGNISPHERE_AI_URL"] = "https://initial.invalid/v1"
        assert send(b).is_success
        with (folder / f"{b}.md").open("a") as note:
            note.write("edited")
        assert send(b).status_code == 403
        assert len(requests) == 1
        payload = json.dumps(requests, ensure_ascii=False)
        assert "向量" in payload and "PRIVATE_ONLY" not in payload and "矩阵积" not in payload
        service.shutdown()


def test_retrieval():
    import subprocess
    import sys
    subprocess.run([sys.executable, __file__], check=True)


if __name__ == "__main__":
    with TemporaryDirectory() as home:
        os.environ.update(COGNISPHERE_HOME=home, COGNISPHERE_PORT="9070",
                          COGNISPHERE_AI_URL="https://initial.invalid/v1", COGNISPHERE_AI_KEY="")
        from server import app
        with TestClient(app, base_url="http://127.0.0.1:9070") as client:
            check(client, str(Path(home) / "space"))
