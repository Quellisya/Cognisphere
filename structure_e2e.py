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
        reply = json.dumps(dict(path=["人工智能", "机器学习", "深度学习", "注意力机制"], children=["Query", "Key", "Value"]))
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
        page.get_by_label("消息").fill("注意力机制")
        click("补齐结构")
        sky = page.get_by_label("编辑星图")
        expect(sky).to_have_count(0)
        page.get_by_label("接受 Value").uncheck()
        page.get_by_label("注意力机制归属").select_option(label="机器学习")
        assert page.evaluate("async () => (await fetch('/api/v1/contributions')).json()") == []
        current = page.evaluate("async () => (await fetch('/api/v1/weekly?zone=UTC')).json()")["current"]
        assert current["dp"] == 0 and current["event_ids"] == []
        click("确认补齐")
        for name in ["人工智能", "机器学习", "深度学习", "注意力机制", "Query", "Key"]:
            expect(sky).to_contain_text(name)
        expect(sky).not_to_contain_text("Value")
        page.reload()
        sky.select_option(label="天体 · 注意力机制")
        expect(page.get_by_label("上级").locator("option:checked")).to_have_text("机器学习")
        page.keyboard.press("Escape")
        expect(page.get_by_label("服务地址")).to_have_value(f"http://127.0.0.1:{provider.server_port}/v1")
        page.get_by_label("消息").fill("注意力机制")
        page.route("**/api/chat", lambda route: route.fulfill(json={"reply":"invalid"}), times=1)
        click("补齐结构")
        expect(page.get_by_text("结构格式无效，请重试")).to_be_visible()
        expect(page.get_by_label("消息")).to_have_value("注意力机制")
        click("补齐结构")
        expect(page.get_by_text("注意力机制 · 复用")).to_be_visible()
        click("确认补齐")
        expect(sky).to_contain_text("Value")
        expect(sky.locator("option")).to_have_count(8)
    finally:
        provider.shutdown()
        provider.server_close()
        server.terminate()
        server.wait()

