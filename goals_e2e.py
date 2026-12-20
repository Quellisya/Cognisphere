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
    server = subprocess.Popen([sys.executable, "server.py"], env=dict(os.environ, COGNISPHERE_HOME=home))
    try:
        browser = driver.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.set_default_timeout(4000)
        for _ in range(50):
            assert server.poll() is None
            try:
                page.goto("http://127.0.0.1:8765")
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
        page.reload()
        click("修改目标")
        page.get_by_label("可投入多少时间？").fill("每周两小时")
        click("保存目标")
        expect(page.get_by_text("考试、实践 · 每周两小时")).to_be_visible()
        page.reload()
        expect(page.get_by_text("考试、实践 · 每周两小时")).to_be_visible()
        expect(page.get_by_text("独立完成实验报告")).to_have_count(1)
        for name in ["数学", "物理"]:
            click("新建星系")
            dialog = page.get_by_role("dialog")
            dialog.get_by_label("名称").fill(name)
            dialog.get_by_text("保存", exact=True).click()
            expect(dialog).not_to_be_visible()
            page.get_by_label("阶段节点").select_option(label=name)
            click("添加阶段")
        expect(page.get_by_text("先修缺口 · 数学")).to_be_visible()
        click("跳过先修")
        expect(page.get_by_text("已跳过 · 数学", exact=True)).to_be_visible()
        page.reload()
        expect(page.get_by_text("已跳过 · 数学")).to_be_visible()
        click("恢复先修")
        click("标记完成 · 数学")
        expect(page.get_by_text("已满足 · 数学")).to_be_visible()
        click("上移 · 物理")
        expect(page.get_by_text("阶段 1 · 物理", exact=True)).to_be_visible()
        page.reload()
        click("阶段 1 · 物理")
        expect(dialog.get_by_label("名称")).to_have_value("物理")
        expect(page.get_by_label("编辑星图").locator("option")).to_have_count(3)
    finally:
        provider.shutdown()
        provider.server_close()
        server.terminate()
        server.wait()
