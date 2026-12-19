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
        page.set_default_timeout(3500)

        def click(name):
            page.get_by_role("button", name=name, exact=True).click()
        click("捕获想法")
        body = page.get_by_label("Markdown 原文")
        body.fill("遗传算法\n交叉和变异")
        page.get_by_label("来源").fill("优化讲义 §3")
        click("保存笔记")
        expect(page.get_by_text("已保存")).to_be_visible()
        click("关闭")
        search = page.get_by_label("搜索知识")
        search.fill("类似自然选择的算法")
        page.get_by_label("自然语言检索").check()
        click("遗传算法")
        expect(page.get_by_label("来源")).to_have_value("优化讲义 §3")
        click("关闭")
        click("捕获想法")
        body.fill("组合优化")
        click("保存笔记")
        page.get_by_label("联系类型").select_option(label="应用")
        click("建立联系")
        expect(page.get_by_text("关联已更新")).to_be_visible()
        click("关闭")
        expect(page.get_by_role("button", name="组合优化")).to_be_visible()
        search.fill("遗传算法")
        expect(page.get_by_role("button", name="遗传算法")).to_have_count(1)

        page.route("**/concepts.json", lambda route: route.fulfill(body="{"))
        page.reload()
        page.get_by_label("自然语言检索").check()
        expect(page.get_by_text("概念索引不可用，仍可关键词检索")).to_be_visible()
        search.fill("交叉")
        click("遗传算法")
        expect(body).to_have_value("遗传算法\n交叉和变异")
