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
    server = subprocess.Popen([sys.executable, "-c", "from pathlib import Path; __file__='server.py'; exec(Path(__file__).read_text('utf8').replace('8765', '18731'))"], env=dict(os.environ, COGNISPHERE_HOME=home))
    try:
        browser = driver.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.set_default_timeout(4000)
        for _ in range(50):
            assert server.poll() is None
            try:
                page.goto("http://127.0.0.1:18731")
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
        click("今日工作台")
        page.get_by_label("任务名称").fill("绘制光路图")
        click("安排任务")
        expect(page.get_by_text("绘制光路图", exact=True)).to_be_visible()
        from datetime import date, timedelta
        tomorrow = (date.today()+timedelta(days=1)).isoformat()
        click("日历")
        page.get_by_label("改期").fill(tomorrow)
        click("今日")
        expect(page.get_by_text("绘制光路图", exact=True)).to_have_count(0)
        click("看板")
        click("标为完成")
        click("日历")
        expect(page.get_by_label("改期")).to_have_value(tomorrow)
        expect(page.get_by_text("恢复待办")).to_be_visible()
        page.get_by_label("每日预算").fill("30")
        rest = "周" + "一二三四五六日"[date.today().weekday()]
        page.get_by_label(rest,exact=True).check()
        page.get_by_label("启动时打开今日工作台").check()
        click("保存偏好")
        expect(page.get_by_text("偏好已保存")).to_be_visible()
        page.reload()
        expect(page.get_by_label("每日预算")).to_have_value("30")
        expect(page.get_by_label(rest,exact=True)).to_be_checked()
        page.get_by_label("任务名称").fill("折射实验")
        click("安排任务")
        click("看板")
        expect(page.get_by_label("改期").first).to_have_value((date.today()+timedelta(days=2)).isoformat())
        expect(page.get_by_text("恢复待办")).to_be_visible()
    finally:
        provider.shutdown()
        provider.server_close()
        server.terminate()
        server.wait()
