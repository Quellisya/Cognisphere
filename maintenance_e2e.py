import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from tempfile import TemporaryDirectory
from threading import Event, Thread
interrupted = Event()
resumed = Event()
failed = Event()
from time import sleep

from playwright.sync_api import sync_playwright, expect


class Provider(BaseHTTPRequestHandler):
    def do_POST(self):
        assert self.path == "/v1/chat/completions"
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = body["messages"][-1]["content"]
        if "中断" in prompt:
            if not interrupted.is_set():
                interrupted.set()
                resumed.wait(10)
                return
            resumed.set()
        if "重试记录" in prompt and not failed.is_set():
            failed.set()
            self.send_error(503)
            return
        reply = json.dumps(dict( keyword="神经网络", title="注意力机制"))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"choices": [{"message": {"content": reply}}]}).encode())


with TemporaryDirectory() as home, sync_playwright() as driver:
    provider = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
    Thread(target=provider.serve_forever, daemon=True).start()
    from pathlib import Path
    script = Path(__file__).with_name("_maintenance_test_server.py")
    script.write_text(Path("server.py").read_text("utf8").replace("8765", "8925"), "utf8")
    server = subprocess.Popen([sys.executable, str(script)], env=dict(os.environ, COGNISPHERE_HOME=home))
    try:
        browser = driver.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.set_default_timeout(4000)
        for _ in range(50):
            assert server.poll() is None
            try:
                page.goto("http://127.0.0.1:8925")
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
        click("后台维护")
        page.get_by_label("维护方式").select_option("自动维护")
        page.get_by_label("允许本次自动添加关键词").check()
        page.get_by_label("记录原文").fill("多头注意力")
        click("提交维护")
        expect(page.get_by_text("已添加关键词 · 神经网络")).to_be_visible()
        click("撤销关键词")
        expect(page.get_by_text("关键词已撤销")).to_be_visible()
        click("确认标题")
        expect(page.get_by_text("注意力机制 · 已确认")).to_be_visible()
        page.get_by_label("维护方式").select_option("快速记录")
        page.get_by_label("记录原文").fill("重试记录")
        click("提交维护")
        click("重试")
        expect(page.get_by_text("快速记录 · 待确认")).to_be_visible()
        expect(page.get_by_text("重试记录", exact=True)).to_have_count(1)
        expect(page.get_by_text("已添加关键词 · 神经网络")).to_have_count(0)
        page.locator("details[open] article").filter(has_text="重试记录").get_by_role("button", name="取消").click()
        expect(page.get_by_text("快速记录 · 已取消")).to_be_visible()
        page.get_by_label("记录原文").fill("中断")
        click("提交维护")
        assert interrupted.wait(3)
        server.terminate()
        server.wait()
        server = subprocess.Popen([sys.executable, str(script)], env=dict(os.environ, COGNISPHERE_HOME=home))
        assert resumed.wait(6)
        page.reload()
        click("在线 API")
        click("后台维护")
        expect(page.get_by_text("快速记录 · 待确认")).to_be_visible()
        page.get_by_label("模型名称").fill("alpha")
        page.get_by_label("记录原文").fill("付费测试")
        expect(page.get_by_text("提交维护")).to_be_disabled()
        page.get_by_label("授权本次后台付费调用").check()
        expect(page.get_by_text("提交维护")).to_be_enabled()
    finally:
        provider.shutdown()
        provider.server_close()
        server.terminate()
        server.wait()
        script.unlink()

