"""Windows foreground launcher. Never discover or kill a process by port."""
import argparse
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import socket
import subprocess
import sys
import sysconfig

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / ".profile"
STOP = PROFILE / "stop"
ACTIVE = PROFILE / "active"
ENV = ROOT / ".venv"
PY = ENV / "Scripts/python.exe"


def verify():
    for name, digest in json.loads((ROOT / "inventory.json").read_text("utf8"))["files"].items():
        path = ROOT / name
        if not path.is_file() or path.resolve() != path or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"Damaged file: {name}. Extract again to a fresh directory.")


def install():
    if sys.version_info[:2] != (3, 13) or sysconfig.get_platform() != "win-amd64":
        raise SystemExit("Requires Python 3.13 x64 on PATH")
    if ENV.exists():
        raise SystemExit("Existing environment. Use start or extract a fresh copy.")
    subprocess.run([sys.executable, "-I", "-m", "venv", str(ENV)], check=True)
    subprocess.run([str(PY), "-I", "-m", "pip", "--isolated", "install", "--no-index",
                    "--no-cache-dir", "--only-binary=:all:", "--require-hashes",
                    "--find-links", "wheels", "-r", "release/runtime.lock"], check=True)
    subprocess.run([str(PY), "-I", "-m", "pip", "--isolated", "check"], check=True)
    print("Installed. Run release/start.cmd")


def serve(port):
    import uvicorn

    class LocalServer(uvicorn.Server):
        async def on_tick(self, counter):
            return STOP.exists() or await super().on_tick(counter)

    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind(("127.0.0.1", port))
        marker = PROFILE / "current.json"
        if marker.exists():
            workspace = Path(json.loads(marker.read_text("utf8"))["path"])
            if not workspace.is_absolute() or not all((workspace / p).is_file() for p in
                    ("universe.json", "database/cognisphere.db")):
                raise SystemExit("Workspace unavailable. Restore its location before restarting.")
        os.environ.update(COGNISPHERE_HOME=str(PROFILE), COGNISPHERE_PORT=str(port))
        sys.path.insert(0, str(ROOT))
        config = uvicorn.Config("server:app", host="127.0.0.1", port=port,
                                proxy_headers=False, access_log=False)
        server = LocalServer(config)
        print(f"Open http://127.0.0.1:{port} after startup completes. Ctrl+C to stop.", flush=True)
        server.run(sockets=[sock])
        if not server.started:
            raise SystemExit("Startup failed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["install", "start", "stop"])
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    os.chdir(ROOT)
    for key in list(os.environ):
        if key.upper() not in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "COMSPEC",
                               "USERPROFILE", "LOCALAPPDATA", "APPDATA", "SYSTEMDRIVE"}:
            del os.environ[key]
    os.environ["PATH"] = str(Path(os.environ["SYSTEMROOT"]) / "System32")
    if PROFILE.resolve() != PROFILE or ENV.resolve() != ENV:
        raise SystemExit("Unexpected redirected profile or environment")
    if args.action == "stop":
        if not ACTIVE.exists():
            raise SystemExit("No active launcher. If starting, wait for startup and retry.")
        STOP.touch()
        print("Stop requested. Wait for the launcher to exit.")
        return
    if args.action == "install":
        verify()
        return install()
    if not 1 <= args.port <= 65535:
        parser.error("Invalid port")
    PROFILE.mkdir(exist_ok=True)
    with (PROFILE / "run.lock").open("a+b") as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise SystemExit("Profile already running") from None
        ACTIVE.unlink(missing_ok=True)
        STOP.unlink(missing_ok=True)
        ACTIVE.touch()
        try:
            verify()
            if not STOP.exists():
                serve(args.port)
        finally:
            ACTIVE.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Launch failed ({type(exc).__name__}): {exc}") from None
