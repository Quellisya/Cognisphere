"""Exercise the actual Windows archive in a new disposable directory."""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import Request, build_opener, ProxyHandler
import zipfile
from urllib.parse import urlencode
from urllib.error import HTTPError

archive = Path(sys.argv[1]).resolve()
root = archive.parent / "启动 QA"
root.mkdir()
with zipfile.ZipFile(archive) as z:
    z.extractall(root)
os.chdir(root)
receipt=json.loads(Path("inventory.json").read_text("utf8"))
assert receipt["backup"] == dict(defaultExport="cognisphere.backup.v2",
    taggedExport="cognisphere.backup.v3",
    modernImport=["cognisphere.backup.v1","cognisphere.backup.v2","cognisphere.backup.v3"], legacyExport="cognisphere.backup.v1")
os.environ.update(PATH=str(Path(sys.executable).parent) + ";" + os.environ["PATH"],
                  COGNISPHERE_HOME=str(root / "poison"), COGNISPHERE_AI_KEY="fixture",
                  COGNISPHERE_VOLUME=str(root / "forbidden"))
base = "http://127.0.0.1:8765"
http = build_opener(ProxyHandler({}))


def cmd(action, **kw):
    return subprocess.Popen(["cmd.exe", "/d", "/c", "release\\" + action + ".cmd"],
                            stdin=subprocess.DEVNULL, **kw)


def start():
    global proc
    proc = cmd("start")
    try:
        for _ in range(150):
            if proc.poll() is not None:
                raise RuntimeError("Launcher exited")
            try:
                with http.open(base, timeout=1) as response:
                    assert response.read() == Path("frontend/dist/index.html").read_bytes()
                return json.load(http.open(base + "/api/session", timeout=10))
            except OSError:
                time.sleep(.2)
        raise TimeoutError()
    except BaseException:
        stop()
        raise


def stop():
    assert cmd("stop").wait(10) == 0
    assert proc.wait(30) == 0


assert cmd("install").wait(180) == 0
adapter = root / "cli_mcp_stdio.py"
assert adapter.is_file(), f"Missing Windows entry point: {adapter}"
adapter_hash = sha256(adapter.read_bytes()).hexdigest()
assert receipt["files"][adapter.name] == receipt["sources"][adapter.name] == adapter_hash
with zipfile.ZipFile(archive.with_name("source.zip")) as source:
    assert sha256(source.read(adapter.name)).hexdigest() == adapter_hash
subprocess.run([root / ".venv/Scripts/python.exe", "-I", "-B",
                Path(__file__).with_name("stdio_smoke.py"), root], check=True, timeout=30)
print("PASS packaged CLI stdio entry point and source hash")
with socket.socket() as occupied:
    occupied.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    occupied.bind(("127.0.0.1", 8765))
    occupied.listen()
    assert cmd("start").wait(20) != 0
    assert occupied.getsockname()[1] == 8765
print("PASS occupied port refused")
early = cmd("start")
for _ in range(300):
    if Path(".profile/active").exists():
        break
    time.sleep(.01)
assert cmd("stop").wait(10) == 0
assert early.wait(30) == 0
print("PASS stop during startup")
session = start()
try:
    for asset in Path("frontend/dist").rglob("*.glb"):
        with http.open(base + "/" + asset.relative_to("frontend/dist").as_posix()) as response:
            assert response.read() == asset.read_bytes()
    print("PASS all packaged GLBs over loopback")
    assert session["workspace"] is None
    assert cmd("start").wait(20) != 0
    req = Request(base + "/api/workspace", json.dumps(dict(name="QA", path=str(root.parent / "合成 宇宙"))).encode(),
                  {"Content-Type": "application/json", "Origin": base, "X-Session": session["token"]})
    with http.open(req, timeout=30) as response:
        assert response.status == 200
    identity = json.load(http.open(base + "/api/session"))["workspaceId"]
    assert identity and not Path("poison").exists() and not Path("forbidden").exists()
    token=session["token"]
    def portable(route, body=b"", **query):
        url=base+route+("?"+urlencode(dict(query)) if query else "")
        headers={"Origin":base,"X-Session":token,"Content-Type":"application/octet-stream"}
        with http.open(Request(url,body,headers,method="POST"),timeout=30) as response:
            return response.read()
    current=Path(".profile/current.json")
    pointer=current.read_bytes()
    source=Path(json.loads(pointer)["path"])
    source_bytes={n:(source/n).read_bytes() for n in ("universe.json","database/cognisphere.db")}
    profiles=[]
    for label, endpoint in (("v1","/api/v1/backup"),("v2","/api/v2/portable/backup")):
        data=portable(endpoint)
        with zipfile.ZipFile(io.BytesIO(data)) as bk:
            assert json.loads(bk.read("manifest.json"))["format"]=="cognisphere.backup."+label
        dest=root.parent/("restored-"+label)
        assert not dest.exists()
        preview=json.loads(portable("/api/v2/portable/restore/preview",data,destination=str(dest)))
        assert preview["format"]=="cognisphere.backup."+label
        assert not dest.exists() and current.read_bytes()==pointer
        restored=json.loads(portable("/api/v2/portable/restore/confirm",data,destination=str(dest),previewToken=preview["previewToken"]))
        profiles.append(restored["profileInstanceId"])
        assert restored["workspaceId"]==identity and dest.is_dir() and json.loads(current.read_bytes())["path"]==str(dest)
        assert all((source/n).read_bytes()==b for n,b in source_bytes.items())
        assert json.loads((dest/"universe.json").read_text("utf8"))["profileInstanceId"]==profiles[-1]
        try:
            portable("/api/v2/portable/restore/preview",data,destination=str(dest))
        except HTTPError as exc:
            assert exc.code==422
        else: raise AssertionError("Existing restore target was accepted")
        portable("/api/workspace/open",path=str(source))
        assert current.read_bytes()==pointer
    assert len(set(profiles))==2
    print("PASS actual v2 export, legacy v1 export, v1/v2 preview/restore into separate profile instances")
finally:
    stop()
marker = Path(".profile/current.json")
original = marker.read_bytes()
marker.write_text("{", "utf8")
assert cmd("start").wait(20) != 0 and marker.read_bytes() == b"{"
marker.write_bytes(original)
index = Path("frontend/dist/index.html")
data = index.read_bytes()
index.unlink()
assert cmd("start").wait(20) != 0
index.write_bytes(data)
session = start()
try:
    assert session["workspaceId"] == identity and session["workspace"]["name"] == "QA"
finally:
    stop()
print("PASS install, HTTP, isolated workspace, duplicate refusal, stop, marker and asset faults, identity after restart")
