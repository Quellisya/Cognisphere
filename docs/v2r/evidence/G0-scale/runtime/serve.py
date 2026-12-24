"""Isolated G0-scale read-only localhost preview; never opens product data."""
import argparse
import importlib.util
import threading
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from urllib.parse import unquote,urlsplit

HERE = Path(__file__).resolve().parent
SCOPE = HERE.parent
PREFIX = "/docs/v2r/evidence/G0-scale/"
ENTRY = PREFIX + "runtime/index.html"
spec = importlib.util.spec_from_file_location("a2_g0_scale_assets", SCOPE.parent/"A2"/"runtime"/"serve.py")
BASE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(BASE)
a2_assets = BASE.allowed
FILES = frozenset((
    "runtime/index.html","runtime/main.mjs","runtime/scale.css","runtime/scale-data.mjs","runtime/workspace.mjs",
    "runtime/scale-workbench.mjs","runtime/scale-fixture.worker.mjs","runtime/nav-scale.mjs","runtime/scale-pressure.mjs","contract/registry.mjs",
    "generator/building.mjs","generator/art-revision-2.mjs","streaming/streaming.mjs","learning/fixture.mjs",
    "learning/knowledge-index.mjs","learning/learning.mjs","learning/learning.css",
    "performance/telemetry.mjs",
))
def allowed(raw):
    try:
        url = urlsplit(raw)
        if url.scheme or url.netloc or url.fragment:return None
        path = unquote(url.path)
    except ValueError:
        return None
    if path == "/":path = ENTRY
    if not path.startswith("/") or "\\" in path or "\x00" in path or any(part in (".","..") for part in path.split("/")):
        return None
    # Constrain the new lane by exact name and resolved containment. A2 allowlist
    # remains unmodified on disk and serves only its already approved assets.
    if not path.startswith(PREFIX):return a2_assets(path)
    rel = str(PurePosixPath(path[len(PREFIX):]))
    if rel not in FILES:return None
    candidate = (SCOPE / rel).resolve()
    return candidate if candidate.is_relative_to(SCOPE) and candidate.is_file() else None

# Reuse the same previously checked read-only CSP / MIME behavior, but with this
# process-local allowlist. No wildcard directories, writes, or real workspace endpoints.
BASE.allowed = allowed
class Handler(BASE.Handler):
    def answer(self, body):
        if self.headers.get("Host", "") != "127.0.0.1:" + str(self.server.server_port):
            self.send_error(400, "Must use the loopback preview host")
            return
        super().answer(body)
    def do_POST(self):
        self.send_error(405, "Read-only isolated candidate")

@contextmanager
def serving(port=0):
    server = BASE.BASE.BASE.BASE.Server(("127.0.0.1", port), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:yield "http://127.0.0.1:" + str(server.server_port)
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8143)
    with serving(p.parse_args().port) as base:
        print(base+ENTRY, flush=True)
        try:threading.Event().wait()
        except KeyboardInterrupt:pass

