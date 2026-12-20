import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from tempfile import TemporaryDirectory
from threading import Thread
from time import sleep

from playwright.sync_api import sync_playwright, expect


class Provider(BaseHTTPRequestHandler):
    def do_POST(self):
        assert self.path == "/v1/chat/completions"
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        reply = json.dumps(dict(types=["考试", "实践"], scope="光学", deadline="2030-05-01"))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"choices": [{"message": {"content": reply}}]}).encode())


with TemporaryDirectory() as home, sync_playwright() as driver:
    provider = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
    Thread(target=provider.serve_forever, daemon=True).start()
    server = subprocess.Popen([sys.executable, "-c", "from pathlib import Path; __file__='server.py'; exec(Path(__file__).read_text('utf8').replace('8765', '18732'))"], env=dict(os.environ, COGNISPHERE_HOME=home))
    try:
        browser = driver.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.set_default_timeout(4000)
        for _ in range(50):
            assert server.poll() is None
            try:
                page.goto("http://127.0.0.1:18732")
                break
            except Exception:
                sleep(.1)
        click = lambda name: page.get_by_text(name, exact=True).click()
        click("创建工作区")
        page.get_by_label("主宇宙名称").fill("春分")
        page.get_by_label("本地目录").fill(os.path.join(home, "sky"))
        click("创建并进入")
        expect(page.get_by_role("heading", name="春分")).to_be_visible()
        click("本地兼容服务")
        page.get_by_label("服务地址").fill(f"http://127.0.0.1:{provider.server_port}/v1")
        page.get_by_label("模型名称").fill("alpha")
        page.get_by_label("消息").fill("光学考试和实践，2030-05-01 截止")
        click("讨论长期目标")
        page.get_by_label("可投入多少时间？").fill("每周五小时")
        click("下一步")
        page.get_by_label("如何验证成果？").fill("独立完成实验报告")
        click("下一步")
        expect(page.get_by_label("考试", exact=True)).to_be_checked()
        expect(page.get_by_label("实践", exact=True)).to_be_checked()
        click("保存目标")
        expect(page.get_by_text("光学 · 2030-05-01")).to_be_visible()
        page.get_by_label("消息").fill("光学考试和实践，2030-05-01 截止")
        click("讨论长期目标")
        page.get_by_label("可投入多少时间？").fill("每周五小时")
        click("下一步")
        page.get_by_label("如何验证成果？").fill("独立完成实验报告")
        click("下一步")
        expect(page.get_by_label("考试", exact=True)).to_be_checked()
        expect(page.get_by_label("实践", exact=True)).to_be_checked()
        page.get_by_label("想覆盖哪些内容？").fill("物理")
        click("保存目标")
        expect(page.get_by_text("物理 · 2030-05-01")).to_be_visible()
        click("切换服务")
        click("今日工作台")
        page.get_by_label("任务名称").fill("绘制光路图")
        page.get_by_label("同时推进光学").check()
        click("安排任务")
        expect(page.get_by_text("绘制光路图", exact=True)).to_be_visible()
        expect(page.get_by_text("剩余 35 分钟")).to_be_visible()
        click("标为完成")
        for scope in ("光学","物理"):
            expect(page.get_by_text(scope+" · 已完成 1/1")).to_be_visible()
        click("恢复待办")
        click("看板")
        page.get_by_label("改期").fill("2020-01-01")
        scope = page.locator("article").filter(has=page.get_by_text("光学 · 已完成 0/1", exact=True))
        def preview(option):
            scope.get_by_role("button", name="预览"+option).click()
        def reopen():
            click("返回宇宙")
            click("今日工作台")
            click("看板")
        preview("增时")
        expect(page.get_by_text("每日预算 60 → 85 分钟", exact=False)).to_be_visible()
        expect(page.get_by_label("每日预算")).to_have_value("60")
        reopen()
        expect(page.get_by_label("改期")).to_have_value("2020-01-01")
        preview("保持节奏")
        click("确认方案")
        expect(page.get_by_label("改期")).to_have_value("2020-01-01")
        preview("缩减范围")
        expect(page.get_by_text("其他目标保留该任务",exact=False)).to_be_visible()
        click("取消方案")
        preview("缩减范围")
        click("确认方案")
        reopen()
        expect(page.get_by_text("光学 · 已完成 0/0")).to_be_visible()
        expect(page.get_by_text("物理 · 已完成 0/1")).to_be_visible()
        click("预览增时")
        click("确认方案")
        reopen()
        expect(page.get_by_label("每日预算")).to_have_value("85")
        from datetime import date
        expect(page.get_by_label("改期")).to_have_value(date.today().isoformat())
    finally:
        provider.shutdown()
        provider.server_close()
        server.terminate()
        server.wait()
