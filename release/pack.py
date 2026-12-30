"""Run from repository root on Windows x64 with Python 3.13 and npm."""
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import sysconfig
import zipfile

from email import message_from_bytes


def git(*args):
    return subprocess.check_output(["git", *args]).decode().strip()


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def files(root):
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(root.rglob("*")) if p.is_file()}


def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True)


if git("status", "--porcelain"):
    raise SystemExit("Commit packaging changes first. Clean checkout required.")
if sys.version_info[:2] != (3, 13) or sysconfig.get_platform() != "win-amd64":
    raise SystemExit("Build with Windows x64 Python 3.13")
out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=False)
src = out / "context"
app = out / "Cognisphere"
app.mkdir()
rev = git("rev-parse", "HEAD")
version = "COGNISPHERE-v2.0.0-Windows-x64"
run(sys.executable, "qa/release_static.py", "--revision", rev)
modules = git("show", rev + ":release/modules.txt").splitlines()
external = [line[1:] for line in git("show", rev + ":.dockerignore").splitlines()
            if line.startswith("!docs/") and line.endswith((".glb", ".mjs"))]
common = modules + git("ls-tree", "-r", "--name-only", rev, "release/licenses").splitlines() + ["hydrology_atlas.json", "LICENSE", "release/runtime.lock",
                    "release/NOTICE.md", "release/RECOVERY.md", "release/launcher.py",
                    "release/install.cmd", "release/start.cmd", "release/stop.cmd", "README.md", "START.cmd", "STOP.cmd"]
inputs = common + external + ["Dockerfile", ".dockerignore", "release_notices.mjs",
    "frontend/package.json", "frontend/package-lock.json", "frontend/tsconfig.json",
    "frontend/index.html", "frontend/public", "frontend/src", "release/compose.offline.yaml"]
run("git", "archive", "--format=zip", "-o", out / "source.zip", rev, "--", *inputs)
with zipfile.ZipFile(out / "source.zip") as z:
    z.extractall(src)
sources = files(src)
shutil.copyfile(src / "release/compose.offline.yaml", out / "compose.offline.yaml")
for name in common:
    (app / name).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src / name, app / name)
web = src / "frontend"
npm = shutil.which("npm.cmd")
run(npm, "ci", "--no-audit", "--no-fund", cwd=web)
run(npm, "run", "build", cwd=web)
run("node", "release_notices.mjs", cwd=src)
packages = json.loads((web / "dist/notices/packages.json").read_text("utf8"))
expected = {k: v["version"] for k, v in json.loads((web / "package-lock.json").read_text("utf8"))["packages"].items()
            if k and not v.get("dev") and not v.get("optional")}
actual = {p["package"]: p["version"] for p in packages}
if not expected.items() <= actual.items():
    raise SystemExit("Incomplete production npm inventory")
dist = app / "frontend/dist"
shutil.copytree(web / "dist", dist)
built = files(dist)
for name, sha in sources.items():
    if name.startswith("frontend/public/") and built.get(name[16:]) != sha:
        raise SystemExit("Missing public asset: " + name)
    if name.endswith(".glb") and sha not in built.values():
        raise SystemExit("Missing GLB: " + name)
run(sys.executable, "-I", "-m", "pip", "--isolated", "download", "--no-cache-dir",
    "--only-binary=:all:", "--require-hashes", "-r", app / "release/runtime.lock",
    "-d", app / "wheels")
licenses = {}
for wheel in (app / "wheels").glob("*.whl"):
    with zipfile.ZipFile(wheel) as z:
        meta = next(n for n in z.namelist() if n.endswith(".dist-info/METADATA"))
        msg = message_from_bytes(z.read(meta))
        names = [n for n in z.namelist() if ".dist-info/" in n and
                 any(w in n.lower() for w in ("license", "notice", "copying"))]
        licenses[wheel.name] = [msg.get("License-Expression") or msg.get("License"), names]
        for n in names:
            z.extract(n, app / "notices")
receipt = dict(version=version, commit=rev, platform=platform.platform(), python=sys.version,
               node=subprocess.check_output(["node", "-v"]).decode().strip(),
               backup=dict(defaultExport="cognisphere.backup.v2", taggedExport="cognisphere.backup.v3", modernImport=["cognisphere.backup.v1", "cognisphere.backup.v2", "cognisphere.backup.v3"], legacyExport="cognisphere.backup.v1"), sources=sources, wheels=licenses, files=files(app))
(app / "inventory.json").write_text(json.dumps(receipt, indent=2), "utf8")
archive = Path(shutil.make_archive(str(out / version), "zip", app))
(out / "SHA256SUMS").write_text("".join(f"{digest(p)}  {p.name}\n" for p in
                                        [archive, out / "source.zip", out / "compose.offline.yaml"]), "ascii")
(out / "pack.json").write_text(json.dumps(dict(commit=rev, source=digest(out / "source.zip"),
    compose=digest(out / "compose.offline.yaml"), windows=digest(archive)), indent=2), "ascii")
print(version, archive.stat().st_size, digest(archive))
