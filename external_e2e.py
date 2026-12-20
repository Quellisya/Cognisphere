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
    process = subprocess.Popen([sys.executable, "-c", "__file__='server.py';exec(open('server.py', encoding='utf8').read().replace('8765','8828'))"], env=dict(os.environ, COGNISPHERE_HOME=str(root)))
    try:
        for _ in range(60):
            assert process.poll() is None, "Local server failed"
            try:
                page.goto("http://127.0.0.1:8828", wait_until="networkidle")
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
        page.get_by_label("Markdown 原文").fill("Python 列表")
        page.get_by_text("保存笔记").click()
        expect(page.get_by_text("已保存")).to_be_visible()
        page.get_by_label("资源语言").select_option("中文")
        page.get_by_label("资源费用").select_option("免费")
        page.get_by_label("资源难度").select_option("入门")
        card = page.get_by_role("article").filter(has_text="Python")
        link = card.get_by_role("link").get_attribute("href")
        page.route(link, lambda route: route.abort())
        card.get_by_text("验证链接").click()
        expect(card).to_contain_text("无法验证")
        page.unroute(link)
        page.route(link, lambda route: route.fulfill(content_type="text/html", body="<html>Python</html>", headers={"Access-Control-Allow-Origin":"*"}))
        card.get_by_text("验证链接").click()
        expect(card).to_contain_text("链接可访问")
        card.get_by_text("收藏资源").click()
        expect(page.get_by_text("Python 教程.txt", exact=True)).to_be_visible()

