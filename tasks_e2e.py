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
        page.get_by_text("提交成果").click()
        page.get_by_label("成果原文").fill("已实现信号处理")
        page.get_by_label("核验范围").fill("Shell Lab")
        page.get_by_label("难度").select_option("综合实践任务")
        page.get_by_label("独立产出").fill("代码与复现实验")
        page.get_by_label("验收标准").fill("说明信号处理")
        page.get_by_text("增加标准").click()
        page.get_by_label("验收标准").last.fill("演示子进程回收")
        page.get_by_label("必需维度").last.select_option("应用")
        page.reload()
        page.get_by_text("提交成果").click()
        expect(page.get_by_label("成果原文")).to_have_value("已实现信号处理")
        expect(page.get_by_label("核验范围")).to_have_value("Shell Lab")
        expect(page.get_by_label("难度")).to_have_value("综合实践任务")
        expect(page.get_by_label("独立产出")).to_have_value("代码与复现实验")
        expect(page.get_by_label("必需维度").last).to_have_value("应用")
        expect(page.get_by_label("验收标准").last).to_be_editable()
        page.get_by_text("确认并冻结").click()
        expect(page.get_by_text("待核验 · 尚未点亮")).to_be_visible()
        page.reload()
        page.get_by_text("提交成果").click()
        expect(page.get_by_label("成果原文")).to_have_value("")
        page.get_by_role("button", name="Shell Lab").click()
        expect(page.get_by_label("难度")).to_be_disabled()
        expect(page.get_by_label("验收标准").last).to_have_value("演示子进程回收")
        expect(page.get_by_label("验收标准").last).to_be_disabled()
        page.get_by_role("button", name="返回工作区", exact=True).click()
        page.get_by_text("捕获想法").click()
        page.get_by_label("Markdown 原文").fill("信号日志\n阅读了一遍")
        page.get_by_text("保存笔记").click()
        expect(page.get_by_text("已保存")).to_be_visible()
        page.keyboard.press("Escape")
        page.get_by_text("提交成果").click()
        page.get_by_text("新建任务").click()
        page.get_by_label("从日志导入").select_option(label="信号日志")
        expect(page.get_by_label("成果原文")).to_have_value("信号日志\n阅读了一遍")
        expect(page.get_by_label("核验范围")).to_have_value("信号日志")
        page.get_by_label("核验范围").fill("信号处理")
        page.get_by_text("确认并冻结").click()
        expect(page.get_by_label("独立产出")).to_be_editable()
        expect(page.get_by_text("待核验 · 尚未点亮")).to_have_count(0)
