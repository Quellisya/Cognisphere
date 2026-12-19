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
        reply = json.dumps(dict(target="信息检索", shared="按查询与键的匹配度打分", difference="加权聚合与排序返回不同", limit="精确查找时失效"))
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
        click("发现类比")
        for phrase in ["注意力机制 ↔ 信息检索", "按查询与键的匹配度打分", "加权聚合与排序返回不同", "精确查找时失效", "不等价"]:
            expect(page.get_by_text(phrase)).to_be_visible()
        click("拒绝类比")
        page.reload()
        expect(page.get_by_text("暂无类比航线")).to_be_visible()
        click("配置 AI")
        click("本地兼容服务")
        page.get_by_label("消息").fill("注意力机制")
        click("发现类比")
        click("确认航线")
        expect(page.get_by_text("类比航线 · 待核验")).to_be_visible()
        page.reload()
        expect(page.get_by_text("类比航线 · 待核验")).to_be_visible()
        expect(page.get_by_text("注意力机制 ↔ 信息检索")).to_be_visible()
        expect(page.get_by_text("精确查找时失效")).to_be_visible()
    finally:
        provider.shutdown()
        provider.server_close()
        server.terminate()
        server.wait()



