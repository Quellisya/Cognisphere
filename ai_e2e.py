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
        reply = body["model"] + "/" + body["messages"][-1]["content"]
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
        page.get_by_text("本地兼容服务", exact=True).click()
        page.get_by_label("服务地址").fill(f"http://127.0.0.1:{provider.server_port}/v1")
        model = page.get_by_label("模型名称")
        model.fill("alpha")
        page.get_by_text("测试连接").click()
        expect(page.get_by_text("连接成功")).to_be_visible()
        model.fill("beta")
        prompt = page.get_by_label("消息")
        prompt.fill("hello")
        page.get_by_text("发送", exact=True).click()
        expect(page.get_by_text("beta/hello")).to_be_visible()
        provider.shutdown()
        provider.server_close()
        prompt.fill("草稿")
        page.get_by_text("发送", exact=True).click()
        expect(page.get_by_text("连接失败", exact=False)).to_be_visible()
        expect(prompt).to_have_value("草稿")
        page.get_by_text("切换服务").click()
        page.get_by_text("跳过", exact=True).click()
        page.reload()
        expect(page.get_by_text("配置 AI")).to_be_visible(timeout=2000)
        page.get_by_text("创建工作区").click()
        page.get_by_label("主宇宙名称").fill("春分")
    finally:
        provider.shutdown()
        provider.server_close()
        server.terminate()
        server.wait()

