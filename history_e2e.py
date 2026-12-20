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
    page = browser.new_context().new_page()
    with service(root):
        page.get_by_text("创建工作区").click()
        page.get_by_label("主宇宙名称").fill("春分")
        page.get_by_label("本地目录").fill(path)
        page.get_by_text("创建并进入").click()
        expect(page.get_by_role("heading", name="春分")).to_be_visible()
        page.set_default_timeout(3500)

        def click(name):
            page.get_by_role("button", name=name, exact=True).click()

        for title in ["数学", "代数", "矩阵"]:
            click("捕获想法")
            page.get_by_label("Markdown 原文").fill(title)
            page.get_by_label("来源").fill(title + "讲义")
            click("保存笔记")
            expect(page.get_by_text("已保存")).to_be_visible()
            click("关闭")
        click("矩阵")
        page.get_by_label("目标笔记").select_option(label="代数")
        click("建立联系")
        expect(page.get_by_text("依赖 · 代数")).to_be_visible()
        click("关闭")
        click("代数")
        page.get_by_label("目标笔记").select_option(label="数学")
        click("预览合并")
        expect(page.get_by_text("矩阵 → 依赖 → 数学")).to_be_visible()
        editor = page.context.new_page()
        editor.goto(page.url, wait_until="networkidle")
        editor.get_by_role("button", name="代数", exact=True).click()
        editor.get_by_label("Markdown 原文").fill("过时草稿")
        click("确认合并")
        expect(page.get_by_text("2 条笔记")).to_be_visible()
        with editor.expect_response("**/capture") as save:
            editor.get_by_role("button", name="保存笔记").click()
        assert save.value.status == 409
        expect(editor.get_by_role("status")).to_contain_text("合并 · 代数 → 数学")
        editor.close()
        page.reload()
        click("矩阵")
        expect(page.get_by_text("依赖 · 数学")).to_be_visible()
        click("关闭")
        click("数学")
        expect(page.get_by_text("合并来源 · 代数讲义")).to_be_visible()
        click("关闭")
        stale = page.context.new_page()
        stale.goto(page.url, wait_until="networkidle")
        stale.set_default_timeout(3500)
        for tab in (page, stale):
            tab.get_by_text("变更历史", exact=True).click()
            expect(tab.get_by_text("合并 · 代数 → 数学", exact=True)).to_be_visible()
        click("撤销上次变更")
        expect(page.get_by_text("3 条笔记")).to_be_visible()
        click("矩阵")
        expect(page.get_by_text("依赖 · 代数")).to_be_visible()
        click("关闭")
        with stale.expect_response("**/undo") as response:
            stale.get_by_role("button", name="撤销上次变更").click()
        assert response.value.status == 409
        expect(stale.get_by_role("alert")).to_contain_text("撤销 · 合并 · 代数 → 数学")
        page.reload()
        expect(page.get_by_text("3 条笔记")).to_be_visible()
        click("代数")
        expect(page.get_by_label("来源")).to_have_value("代数讲义")
    browser.close()
