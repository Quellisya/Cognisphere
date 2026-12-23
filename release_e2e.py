"""Public deployment seam: clean local session and fully local browser assets."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect

def check(compose=False, browser_channel=None):
    port = 8765 if compose else 8955
    origin = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryDirectory() as tmp:
        process = None if compose else subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "server:app", "--host", "127.0.0.1", "--port", str(port)],
            env=dict(os.environ, COGNISPHERE_HOME=tmp, COGNISPHERE_PORT=str(port)))
        try:
            for _ in range(120):
                if process is not None and process.poll() is not None:
                    raise RuntimeError("fixture service exited")
                try:
                    with urlopen(origin + "/api/session", timeout=1) as response:
                        session = json.load(response)
                    break
                except OSError:
                    time.sleep(.25)
            else:
                raise RuntimeError("fixture service did not start")
            assert session["workspace"] is None and session["token"], "use a fresh fixture, never personal data"
            with sync_playwright() as driver:
                browser = driver.chromium.launch(channel=browser_channel)
                context = browser.new_context(service_workers="block")
                page = context.new_page()
                external, errors = [], []
                def guard(route):
                    parsed = urlsplit(route.request.url)
                    if parsed.scheme in ("http", "https") and (parsed.scheme + "://" + parsed.netloc) != origin:
                        external.append(route.request.url)
                        return route.abort()
                    route.continue_()
                context.route("**/*", guard)
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                page.on("response", lambda res: errors.append(str(res.status)) if res.status >= 400 else None)
                page.goto(origin, wait_until="networkidle")
                expect(page.get_by_text("创建工作区", exact=True)).to_be_visible()
                assert not external and not errors, (external, errors)
                browser.close()
        finally:
            if process is not None:
                process.terminate()
                process.wait(timeout=15)

if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--compose", action="store_true")
    args.add_argument("--browser-channel")
    opts = args.parse_args()
    check(opts.compose, opts.browser_channel)
    print("PASS: clean session, visible entry and no external asset requests")
