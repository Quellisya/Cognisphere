import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright, expect


@contextmanager
def service(root):
    process = subprocess.Popen([sys.executable, "server.py"], env=dict(os.environ, COGNISPHERE_HOME=str(root)))
    try:
        for _ in range(60):
            assert process.poll() is None, "Local server failed"
            try:
                page.goto("http://127.0.0.1:8765", wait_until="networkidle")
                break
            except Exception:
                time.sleep(.1)
        yield
    finally:
        process.terminate()
        process.wait()


with TemporaryDirectory(dir=Path.cwd()) as tmp, sync_playwright() as driver:
    root = Path(tmp)
    browser = driver.chromium.launch(channel="chrome")

    path = str(root / "知识库")
    page = browser.new_page()
    with service(root):
        page.get_by_text("创建工作区").click()
        page.get_by_label("主宇宙名称").fill("春分")
        page.get_by_label("本地目录").fill(path)
        page.get_by_text("创建并进入").click()
        expect(page.get_by_role("heading", name="春分")).to_be_visible()
    page = browser.new_page()
    with service(root):
        expect(page.get_by_text(path, exact=True)).to_be_visible()
        expect(page.get_by_role("heading", name="春分")).to_be_visible()
        expect(page.get_by_role("button", name="认知核心")).to_be_visible()
        expect(page.get_by_text("尚无知识节点")).to_be_visible()
        page.get_by_text("创建工作区").click()
        page.get_by_label("主宇宙名称").fill("冬至")
        page.get_by_label("本地目录").fill(str(Path(__file__).resolve() / "blocked"))
        page.get_by_text("创建并进入").click()
        expect(page.get_by_role("alert")).to_contain_text("无法创建")
        page.reload()
        expect(page.get_by_text(path, exact=True)).to_be_visible()
        expect(page.get_by_role("heading", name="春分")).to_be_visible()
    browser.close()
