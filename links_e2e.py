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

        galaxies = ["数学", "人工智能"]
        for galaxy in galaxies:
            click("新建星系")
            page.get_by_role("dialog").get_by_label("名称").fill(galaxy)
            click("保存")
        click("捕获想法")
        body = page.get_by_label("Markdown 原文")
        body.fill("线性代数")
        page.get_by_label("来源").fill("讲义")
        click("保存笔记")
        for galaxy in galaxies:
            page.get_by_label("投影至").select_option(label=galaxy)
            click("添加投影")
            expect(page.get_by_text("移除投影 · " + galaxy)).to_be_visible()
        click("关闭")
        page.reload()
        for galaxy in galaxies:
            page.get_by_label("按星系筛选").select_option(label=galaxy)
            click("线性代数")
            expect(page.get_by_label("来源")).to_have_value("讲义")
            if galaxy == "数学":
                body.fill("线性代数\n矩阵")
                click("保存笔记")
                expect(page.get_by_text("已保存")).to_be_visible()
            else:
                expect(body).to_have_value("线性代数\n矩阵")
                click("移除投影 · 人工智能")
                expect(page.get_by_text("移除投影 · 人工智能")).to_have_count(0)
            click("关闭")
        expect(page.get_by_text("线性代数", exact=True)).to_have_count(0)
        page.reload()
        click("线性代数")
        expect(body).to_have_value("线性代数\n矩阵")
        click("关闭")
        click("捕获想法")
        body.fill("机器学习")
        click("保存笔记")
        page.get_by_label("联系类型").select_option(label="依赖")
        for _ in range(2):
            with page.expect_response("**/links?remove=false"):
                click("建立联系")
        page.reload()
        click("机器学习")
        expect(page.get_by_text("依赖 · 线性代数", exact=True)).to_have_count(1)
        expect(page.get_by_text("2 条笔记")).to_be_visible()
        click("关闭")
        for view, title in zip(["星图","知识树","关系网络","列表"], ["A","B","C","D"]):
            click(view)
            current = page.get_by_role("button", pressed=True, name="机器学习", exact=True)
            current.click()
            body.fill("机器学习\n" + title)
            click("保存笔记")
            expect(page.get_by_text("已保存")).to_be_visible()
            click("关闭")
        click("星图")
        current.click()
        expect(body).to_have_value("机器学习\nD")
    browser.close()
