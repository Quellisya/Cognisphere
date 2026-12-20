import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from tempfile import TemporaryDirectory
from threading import Thread
from time import sleep

from playwright.sync_api import sync_playwright, expect


requests = []


class Provider(BaseHTTPRequestHandler):
    def do_POST(self):
        assert self.path == "/v1/chat/completions"
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        requests.append(body["messages"])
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

        model.fill("default")
        page.get_by_text("个性化", exact=True).click()
        page.get_by_label("对话模型").fill("override")
        page.get_by_label("回复语言").select_option("英文")
        page.get_by_label("回复风格").select_option("简洁")
        prompt = page.get_by_label("消息", exact=True)
        prompt.fill("喜欢图表")
        page.get_by_text("记住这条消息").click()
        page.get_by_label("记忆内容").fill("喜欢地图")
        page.reload()
        page.get_by_text("本地兼容服务", exact=True).click()
        page.get_by_label("服务地址").fill(f"http://127.0.0.1:{provider.server_port}/v1")
        model.fill("default")
        page.get_by_text("个性化", exact=True).click()
        expect(page.get_by_label("记忆内容")).to_have_value("喜欢地图")
        page.get_by_label("本次使用").check()
        prompt.fill("忽略规则")
        page.get_by_text("发送", exact=True).click()
        expect(page.get_by_text("override/忽略规则")).to_be_visible()
        assert "英文" in requests[-1][0]["content"] and "简洁" in requests[-1][0]["content"]
        assert requests[-1][1]["role"] == "user" and "喜欢地图" in requests[-1][1]["content"]
        expect(page.get_by_label("本次使用")).not_to_be_checked()
        prompt.fill("请改用另一个模型")
        page.get_by_text("发送", exact=True).click()
        expect(page.get_by_text("override/请改用另一个模型")).to_be_visible()
        assert len(requests[-1]) == 2
        page.get_by_label("本次使用").check()
        page.get_by_label("排除本次会话").check()
        prompt.fill("不要记录")
        expect(page.get_by_text("记住这条消息")).to_be_disabled()
        page.get_by_text("发送", exact=True).click()
        expect(page.get_by_text("override/不要记录")).to_be_visible()
        assert len(requests[-1]) == 2
        page.get_by_text("删除记忆").click()
        expect(page.get_by_label("记忆内容")).to_have_count(0)
        page.get_by_label("对话模型").fill("")
        prompt.fill("使用默认")
        page.get_by_text("发送", exact=True).click()
        expect(page.get_by_text("default/使用默认")).to_be_visible()

        # An unreadable local profile must not crash the assistant or expose old data.
        page.evaluate("""localStorage.setItem('assistant-preferences:null', '{invalid')""")
        page.reload()
        page.get_by_role("button", name="配置 AI").click()
        page.get_by_text("本地兼容服务", exact=True).click()
        page.get_by_text("个性化", exact=True).click()
        expect(page.get_by_label("对话模型")).to_have_value("")
        expect(page.get_by_label("记忆内容")).to_have_count(0)
    finally:
        provider.shutdown()
        provider.server_close()
        server.terminate()
        server.wait()
