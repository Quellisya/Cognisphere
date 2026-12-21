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
    fixture = """
import os, workspace_picker
workspace_picker.browse = lambda existing: os.environ['PICKED_FOLDER']
__file__ = 'server.py'
exec(compile(open('server.py',encoding='utf8').read().replace('8765','8969'),'server.py','exec'))
"""
    process = subprocess.Popen([sys.executable, "-c", fixture],
                               env=dict(os.environ, COGNISPHERE_HOME=str(root), PICKED_FOLDER=path))
    try:
        for _ in range(60):
            assert process.poll() is None, "Local server failed"
            try:
                page.goto("http://127.0.0.1:8969", wait_until="networkidle")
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
        page.get_by_text("浏览文件夹", exact=True).click()
        expect(page.get_by_label("本地目录")).to_have_value(path)
        page.get_by_text("创建并进入").click()
        expect(page.get_by_role("heading", name="春分")).to_be_visible()
        with page.expect_navigation():
            page.get_by_text("打开工作区", exact=True).click()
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
        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        for kind, name in [("星系", "数学"), ("天体", "代数")]:
            button("新建" + kind).click()
            page.get_by_label("名称", exact=True).fill(name)
            if kind == "天体":
                page.get_by_label("上级").select_option(label="数学")
            button("保存").click()
            expect(button(name)).to_be_visible()
        button("代数").click()
        page.get_by_label("横坐标").fill("72")
        page.get_by_label("颜色").select_option(label="琥珀")
        button("保存").click()
        expect(page.get_by_role("dialog")).to_have_count(0)
    page = browser.new_page()
    with service(root):
        expect(button("代数")).to_have_css("color", "rgb(255, 187, 85)")
        button("代数").click()
        expect(page.get_by_label("横坐标")).to_have_value("72")
        expect(page.get_by_label("上级").locator("option:checked")).to_have_text("数学")
        button("取消").click()
        button("数学").click()
        page.get_by_label("上级").select_option(label="代数")
        button("保存").click()
        expect(page.get_by_role("alert")).to_contain_text("归属环")
        button("取消").click()
        button("数学").click()
        button("删除").click(timeout=2000)
        expect(page.get_by_role("dialog")).to_contain_text("代数将移至认知核心")
        button("取消").click()
        page.reload()
        button("代数").click()
        expect(page.get_by_label("上级").locator("option:checked")).to_have_text("数学")
        button("取消").click()
        button("数学").click()
        button("删除").click()
        button("确认删除").click()
        expect(button("数学")).to_have_count(0)
        page.reload()
        button("代数").click()
        expect(page.get_by_label("上级").locator("option:checked")).to_have_text("认知核心")
    browser.close()
