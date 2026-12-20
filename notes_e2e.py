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
        page.set_default_timeout(3000)
        page.get_by_text("捕获想法").click()
        body = page.get_by_label("Markdown 原文")
        source = page.get_by_label("来源")
        body.fill("# 光谱\n**蓝移**")
        source.fill("讲义")
        page.get_by_text("保存笔记").click()
        expect(page.get_by_text("已保存")).to_be_visible()
        folder = Path(path) / "knowledge"
        moved = folder / "天文" / "观察.md"
        moved.parent.mkdir()
        next(folder.glob("*.md")).rename(moved)
        page.reload()
        page.get_by_role("button", name="# 光谱", exact=True).click()
        expect(body).to_have_value("# 光谱\n**蓝移**")
        expect(source).to_have_value("讲义")
        body.fill("红移")
        source.fill("课本")
        page.get_by_text("保存笔记").click()
        expect(page.get_by_text("已保存")).to_be_visible()
        page.reload()
        page.get_by_role("button", name="红移", exact=True).click()
        expect(source).to_have_value("课本")
        body.fill("本地草稿")
        moved.write_text(moved.read_text("utf8").replace("红移", "外部修改"), "utf8")
        page.get_by_text("保存笔记").click()
        expect(page.get_by_text("外部修改", exact=True)).to_be_visible()
        expect(body).to_have_value("本地草稿")
        page.reload()
        page.get_by_role("button", name="外部修改", exact=True).click()
        expect(body).to_have_value("外部修改")
    browser.close()
