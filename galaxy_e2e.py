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
        reply = json.dumps(dict(name="光学", discussion="定义与范围、相关性、路径和连接", branches=["反射", "折射"]))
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
        page.get_by_label("消息").fill("研究光学")
        click("讨论星系")
        click("精简")
        expect(page.get_by_label("折射")).not_to_be_checked()
        click("全量")
        expect(page.get_by_label("折射")).to_be_checked()
        click("继续讨论")
        assert "光学" in page.get_by_label("消息").input_value()
        click("讨论星系")
        click("仅记录")
        page.reload()
        click("星系讨论记录")
        expect(page.get_by_text("定义与范围、相关性、路径和连接")).to_be_visible()
        expect(page.get_by_label("编辑星图")).to_have_count(0)
        expect(page.get_by_label("服务地址")).to_have_value(f"http://127.0.0.1:{provider.server_port}/v1")
        page.get_by_label("消息").fill("研究光学")
        click("讨论星系")
        click("自定义")
        page.get_by_label("折射").uncheck()
        sky = page.get_by_label("编辑星图")
        expect(sky).to_have_count(0)
        click("确认导入")
        expect(sky).to_contain_text("反射")
        expect(sky).not_to_contain_text("折射")
        page.reload()
        expect(sky).to_contain_text("光学")
        click("撤销星系导入")
        expect(sky).to_have_count(0)
        page.reload()
        expect(page.get_by_role("heading", name="春分")).to_be_visible()
        expect(sky).to_have_count(0)
    finally:
        provider.shutdown()
        provider.server_close()
        server.terminate()
        server.wait()
