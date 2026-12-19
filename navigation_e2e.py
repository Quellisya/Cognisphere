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
    (root / "notes.py").write_text(Path("notes.py").read_text("utf8").replace("8765","8721"), encoding="utf8")
    script = root / "server.py"
    script.write_text(Path("server.py").read_text("utf8").replace("8765","8721").replace("Path(__file__).parent", "Path.cwd()"), encoding="utf8")
    process = subprocess.Popen([sys.executable, str(script)], env=dict(os.environ, PYTHONPATH=str(Path.cwd()) + os.pathsep + os.getenv("PYTHONPATH",""), COGNISPHERE_HOME=str(root)))
    try:
        for _ in range(60):
            assert process.poll() is None, "Local server failed"
            try:
                page.goto("http://127.0.0.1:8721", wait_until="networkidle")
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
        page.set_default_timeout(3500)

        def click(name):
            page.get_by_role("button", name=name, exact=True).click()

        galaxies = ["数学", "应用数学", "数学史"]
        for galaxy in galaxies:
            click("新建星系")
            page.get_by_role("dialog").get_by_label("名称").fill(galaxy)
            click("保存")
            expect(page.get_by_role("dialog")).to_have_count(0)
        click("捕获想法")
        page.get_by_label("Markdown 原文").fill("矩阵")
        page.get_by_label("来源").fill("讲义")
        click("保存笔记")
        page.get_by_label("投影至").select_option(label="数学")
        click("添加投影")
        expect(page.get_by_text("移除投影 · 数学")).to_be_visible()
        click("关闭")
        writes = []
        page.on("request", lambda r: writes.append(r.url) if r.method != "GET" else None)

        def send(text):
            page.get_by_label("统一输入").fill(text)
            page.get_by_label("统一输入").press("Enter")

        send("带我去数学星系")
        expect(page.get_by_role("button", name="数学", exact=True)).to_be_focused()
        send("展开它的关联")
        expect(page.get_by_text("数学的关联 · 矩阵")).to_be_visible()
        send("不对，我指的是应用数学")
        expect(page.get_by_role("button", name="应用数学", exact=True)).to_be_focused()
        send("定位学")
        click("选择 · 数学史")
        expect(page.get_by_role("button", name="数学史", exact=True)).to_be_focused()
        assert not writes
    browser.close()
