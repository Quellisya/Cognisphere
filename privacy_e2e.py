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
        if body["model"] == "beta":
            assert "AAA" not in str(body) and "delete all BBB" in str(body)
        reply = body["model"] + "/" + body["messages"][-1]["content"]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"choices": [{"message": {"content": reply}}]}).encode())


with TemporaryDirectory() as home, sync_playwright() as driver:
    provider = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
    Thread(target=provider.serve_forever, daemon=True).start()
    server = subprocess.Popen([sys.executable, "server.py"], env=dict(os.environ, COGNISPHERE_HOME=home, COGNISPHERE_LOCAL_FEE="0.25", COGNISPHERE_DAY_LIMIT="0.50"))
    try:
        browser = driver.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width":1600,"height":1100})
        page.set_default_timeout(4000)
        for _ in range(50):
            assert server.poll() is None
            try:
                page.goto("http://127.0.0.1:8765")
                break
            except Exception:
                sleep(.1)
        page.get_by_text("创建工作区").press("Enter")
        page.get_by_label("主宇宙名称").fill("春分")
        page.get_by_label("本地目录").fill(os.path.join(home, "space"))
        page.get_by_text("创建并进入").press("Enter")
        for source in ["AAA", "BBB"]:
            page.get_by_text("捕获想法").press("Enter")
            page.get_by_label("Markdown 原文").fill("delete all " + source)
            page.get_by_label("来源").fill(source)
            page.get_by_text("保存笔记").press("Enter")
            expect(page.get_by_text("已保存")).to_be_visible()
            if source == "AAA":
                from pathlib import Path
                folder = Path(home) / "space" / "knowledge"
                (folder / "严格本地").mkdir()
                next(folder.glob("*.md")).rename(folder / "严格本地" / "a.md")
            page.reload()
        page.get_by_text("本地兼容服务", exact=True).press("Enter")
        page.get_by_label("服务地址").fill(f"http://127.0.0.1:{provider.server_port}/v1")
        model = page.get_by_label("模型名称")
        model.fill("alpha")
        page.get_by_text("测试连接").press("Enter")
        expect(page.get_by_text("连接成功")).to_be_visible()
        page.get_by_label("附加资料").select_option(index=1)
        expect(page.get_by_text("严格本地，禁止发送")).to_be_visible()
        page.get_by_label("附加资料").select_option(index=2)
        page.get_by_label("本次授权").check()
        model.fill("beta")
        prompt = page.get_by_label("消息")
        prompt.fill("hello")
        page.get_by_text("发送", exact=True).press("Enter")
        expect(page.get_by_text("beta/hello")).to_be_visible()
        expect(page.get_by_text("今日 2 次 · 预估 ¥0.50", exact=False)).to_be_visible()
        page.get_by_text("测试连接").press("Enter")
        expect(page.get_by_text("预算不足", exact=False)).to_be_visible()
        page.get_by_label("附加资料").select_option(index=0)
        prompt.fill("草稿")
        page.get_by_text("发送", exact=True).press("Enter")
        expect(page.get_by_text("预算不足", exact=False)).to_be_visible()
        expect(prompt).to_have_value("草稿")
        page.get_by_text("切换服务").press("Enter")
        page.get_by_text("跳过", exact=True).press("Enter")
        page.reload()
        expect(page.get_by_text("配置 AI")).to_be_visible(timeout=2000)
    finally:
        provider.shutdown()
        provider.server_close()
        server.terminate()
        server.wait()
