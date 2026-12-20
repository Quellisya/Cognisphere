"""Run fixture acceptance scripts sequentially, keeping per-case logs and honest status."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


def load_steps(output, browser_channel=None):
    py = [*sorted(ROOT.glob("*_e2e.py")), ROOT / "backup_browser.py"]
    js = [*sorted(FRONTEND.glob("*.e2e.mjs")), FRONTEND / "checks/planets.mjs"]
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    return [(ROOT, "scale", [sys.executable, "-B", "qa/full_product_browser.py",
                             "--output", str(output)]),
            (ROOT, "clean-workspace", [sys.executable, "-B", "qa/full_product_browser.py",
                                       "--quick", "--output", str(output / "clean-workspace")]),
            (FRONTEND, "frontend-unit", [npm or "npm", "test"]),
            *((ROOT, script.stem, [sys.executable, "-B", script.name, *(["--browser-channel", browser_channel]
               if script.stem == "release_e2e" and browser_channel else [])]) for script in py),
            *((FRONTEND, script.stem, ["node", str(script.relative_to(FRONTEND))]) for script in js)]


def busy_ports(command, folder):
    source = folder / next((part for part in command[1:] if part.endswith((".py", ".mjs"))), "")
    if not source.is_file():
        return []
    # Legacy fixtures use literal loopback ports; never direct a test at an existing service.
    ports = set(map(int, re.findall(r"(?:127\.0\.0\.1:|\bport:\s*)(\d+)", source.read_text("utf-8"))))
    # These fixtures interpolate their port into the URL. Release runs without Compose.
    ports.update({"release_e2e.py": [8955], "chronicle_e2e.py": [8951]}.get(source.name, []))
    busy = []
    for port in sorted(ports):
        try:
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", port))
        except OSError:
            busy.append(port)
    return busy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New directory for logs/screenshots")
    parser.add_argument("--only", metavar="CASE", action="append", help="Select named case(s); default all")
    parser.add_argument("--timeout", type=int, default=300, help="Timeout per case in seconds")
    parser.add_argument("--browser-channel", help="Use an installed channel for the release check, e.g. chrome")
    args = parser.parse_args()
    output = args.output.resolve()
    steps = load_steps(output, args.browser_channel)
    available = {name for _, name, _ in steps}
    if unknown := set(args.only or ()) - available:
        parser.error(f"unknown cases {sorted(unknown)}; choose from {sorted(available)}")
    output.mkdir(parents=True, exist_ok=False)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    results = []
    for folder, name, command in steps:
        if args.only and name not in args.only:
            continue
        start = perf_counter()
        with (output / f"{name}.log").open("wb") as log:
            if ports := busy_ports(command, folder):
                status = f"blocked: ports already occupied {ports}"
            else:
                try:
                    proc = subprocess.run(command, cwd=folder, stdout=log, stderr=subprocess.STDOUT,
                                          timeout=args.timeout,
                                          env=os.environ | {"PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"})
                    status = "passed" if proc.returncode == 0 else f"failed: exit {proc.returncode}"
                except (OSError, subprocess.TimeoutExpired) as error:
                    status = f"blocked: {error}"
            log.write(f"\nAcceptance runner: {status}\n".encode())
        results.append(dict(case=name, status=status, seconds=round(perf_counter()-start, 2)))
        (output / "report.json").write_text(json.dumps(dict(revision=revision, results=results), indent=2),
                                            encoding="utf-8")
        print(f"{name}: {status}", flush=True)
    return 0 if all(case["status"] == "passed" for case in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
