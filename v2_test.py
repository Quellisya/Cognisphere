import os
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory


def test_busy_port():
    with TemporaryDirectory() as home, socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        result = subprocess.run(
            [sys.executable, "server.py"], capture_output=True, timeout=12,
            env=dict(os.environ, COGNISPHERE_HOME=home, COGNISPHERE_PORT=str(port)))
        assert result.returncode and str(port).encode() in result.stderr, result.stderr
        with socket.create_connection(listener.getsockname(), timeout=2):
            listener.accept()[0].close()


def test_isolated_origin():
    from fastapi.testclient import TestClient
    from pathlib import Path
    with TemporaryDirectory() as home:
        os.environ.update(COGNISPHERE_HOME=home, COGNISPHERE_PORT="8766")
        from server import app
        with TestClient(app, base_url="http://127.0.0.1:8766") as client:
            check_workspace(client, str(Path(home) / "sky"))


def check_workspace(client, path):
    token = client.get("/api/session").json()["token"]
    headers = {"Origin": "http://127.0.0.1:8766", "X-Session": token}
    data = {"name": "V2 test", "path": path}
    for bad in [{"Origin": headers["Origin"]}, headers | {"Origin": "http://127.0.0.1:8765"},
                headers | {"Host": "example.org"}, headers | {"X-Session": "wrong"}]:
        assert client.post("/api/workspace", headers=bad, json=data).status_code in (400, 403, 422)
    assert client.get("/api/session").json()["workspace"] is None
    assert client.post("/api/workspace", headers=headers, json=data).json() == data
    bodies = [{"name": "Alpha", "kind": "星系", "parent": "", "x": 20, "y": 40, "color": "#88ccff"}]
    for attempt in [headers | {"Origin": "https://example.org"}, {}, headers]:
        response = client.put("/api/bodies", params={"path": path}, headers=attempt, json=bodies)
        if attempt is headers:
            assert response.status_code == 200, response.text
        else:
            assert response.status_code in (403, 422)
    assert client.get("/api/session").json()["bodies"][0]["name"] == "Alpha"


if __name__ == "__main__":
    test_busy_port()
    test_isolated_origin()
