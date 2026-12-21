"""Public API smoke and recovery checks, always in a fresh process."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.testclient import TestClient

BASE = "/api/v2/changes"
URL = "http://127.0.0.1:9071"


def interrupt(home, kind):
    os.environ.update(COGNISPHERE_HOME=home, COGNISPHERE_PORT="9071")
    from server import app
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    with TestClient(app, base_url=URL) as client:
        client.headers.update({"Origin": URL, "X-Session": client.get("/api/session").json()["token"]})
        if kind == "db":
            path = str(Path(home) / "sky")
            revision = client.post(BASE+"/read", params=dict(path=path)).json()["revision"]
            @event.listens_for(Engine, "after_cursor_execute")
            def crash(conn, cursor, statement, *args):
                if statement.startswith("INSERT INTO graph_changes"):
                    os._exit(71)
            client.post(BASE,json=dict(path=path, baseRevision=revision, proposalId="crash",
                version=1, selected=["new"], operations=[dict(action="新建", reason="合成",
                body=dict(id="new",name="new",kind="星系",parent="",x=1,y=2,color="#88ccff"))]))
        else:
            replace = Path.replace
            def crash_replace(source, target):
                if target.suffix == ".md":
                    os._exit(71)
                return replace(source, target)
            Path.replace = crash_replace
            client.post("/api/v1/capture",headers={"Idempotency-Key":str(uuid4())},
                        json=dict(body="恢复测试",source="合成"))


def run(home):
    os.environ.update(COGNISPHERE_HOME=home, COGNISPHERE_PORT="9071")
    from server import app
    with TestClient(app, base_url=URL) as client:
        client.headers.update({"Origin": URL, "X-Session": client.get("/api/session").json()["token"]})
        path = str(Path(home) / "sky")
        assert client.post("/api/workspace", json=dict(path=path, name="fixture")).is_success

        def read():
            response = client.post(BASE+"/read", params=dict(path=path))
            assert response.is_success, response.text
            return response.json()

        def create(uid, parent=""):
            return dict(action="新建", reason="入门", body=dict(id=uid, parent=parent,
                        kind="星系", name=uid, color="#88ccff", x=2, y=3))

        initial = read()
        assert initial["history"] == [] and initial["bodies"] == []
        request = dict(path=path, baseRevision=initial["revision"], proposalId="plan",
                       version=1, operations=[create("ai"), create("ml","ai")], selected=["ai"])
        result = client.post(BASE, json=request)
        assert result.is_success, result.text
        assert client.post(BASE, json=request).json() == result.json()
        assert [b["id"] for b in read()["bodies"]] == ["ai"]
        assert len(read()["history"]) == 1
        assert client.post(BASE, json={**request, "selected":["ml"]}).status_code == 409
        stale = client.post(BASE, json={**request, "proposalId":"later"})
        assert "星图" in stale.json()["detail"]["changes"]
        latest = read()["revision"]
        for ops in ([create("a","missing")], [create("a","b"),create("b","a")]):
            invalid = dict(request, proposalId="invalid", operations=ops, baseRevision=latest,
                           selected=[op["body"]["id"] for op in ops])
            assert client.post(BASE, json=invalid).status_code == 422
        assert client.post(BASE, json=request, headers={"X-Session":"bad"}).status_code == 403
        change = result.json()["changeId"]

        def undo():
            payload = dict(path=path, baseRevision=read()["revision"], changeId=change, reason="调整学习计划")
            return client.post(BASE+"/undo", json=payload)

        note = client.post("/api/v1/capture", headers={"Idempotency-Key":str(uuid4())},
                           json=dict(body="后续内容",source="合成")).json()
        def link(remove, rev):
            return client.put("/api/v1/links", headers={"X-Revision":str(rev)}, params=dict(remove=remove),
                              json=dict(node=note["id"],target="ai",kind="投影"))
        assert link(False,0).is_success
        assert undo().status_code == 409
        assert read()["bodies"][0]["id"] == "ai"
        assert link(True,1).is_success
        extra = create("unrelated")["body"]
        assert client.put("/api/bodies",params=dict(path=path),json=read()["bodies"]+[extra]).is_success
        assert undo().is_success
        assert [b["id"] for b in read()["bodies"]] == ["unrelated"]
        assert read()["history"][0]["undoOf"] == change
        assert client.get("/api/v1/notes").json() == [note]
        prior = read()
        for kind in ("db","note"):
            assert subprocess.run([sys.executable, __file__, home, kind]).returncode == 71
            if kind == "db":
                assert read() == prior
            else:
                assert sorted(n["body"] for n in client.get("/api/v1/notes").json()) == ["后续内容","恢复测试"]
                assert read()["bodies"] == prior["bodies"]


def test_approval():
    subprocess.run([sys.executable, __file__], check=True)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        interrupt(*sys.argv[1:])
        sys.exit(1)
    with TemporaryDirectory() as home:
        run(home)
