import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright, expect


@contextmanager
def service(root):
    script = root / "server.py"
    script.write_text(Path("server.py").read_text("utf8").replace("8765","8938").replace("Path(__file__).parent", "Path.cwd()"), encoding="utf8")
    process = subprocess.Popen([sys.executable, str(script)], env=dict(os.environ, PYTHONPATH=str(Path.cwd()) + os.pathsep + os.getenv("PYTHONPATH",""), COGNISPHERE_HOME=str(root)))
    try:
        for _ in range(60):
            assert process.poll() is None, "Local server failed"
            try:
                page.request.get("http://127.0.0.1:8938/api/session")
                page.goto("http://127.0.0.1:8938", wait_until="networkidle")
                break
            except Exception:
                time.sleep(.1)

        yield
    finally:
        process.terminate()
        process.wait()


import json
from threading import Thread
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Provider(BaseHTTPRequestHandler):
    score = 4
    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = payload["messages"][-1]["content"]
        reply = "连接成功"
        if "试卷" in prompt:
            reply = json.dumps(dict(questions=["计算 $x^2$", "编写代码"]))
        if "单选" in prompt:
            reply = json.dumps(dict(questions=["1+1 A.2 B.3 C.4 D.5","1+2 A.2 B.3 C.4 D.5"], keys=["A","B"], modules=["整数","加法"]))
        if "批改" in prompt and self.score:
            reply = json.dumps(dict(grades=[dict(score=4,basis="推导缺失",cause="遗漏步骤",advice="补写推导"),dict(score=0,basis="未作答",cause="漏答",advice="补写答案")]))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"choices": [{"message": {"content": reply}}]}).encode())


with TemporaryDirectory(dir=Path.cwd()) as tmp, sync_playwright() as driver:
    root = Path(tmp)
    browser = driver.chromium.launch(channel="chrome")

    path = str(root / "知识库")
    page = browser.new_page()
    day = root / "day"
    day.write_text("0")
    with service(root):
        provider = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
        Thread(target=provider.serve_forever, daemon=True).start()
        page.get_by_text("本地兼容服务", exact=True).click()
        page.get_by_label("服务地址").fill(f"http://127.0.0.1:{provider.server_port}/v1")
        page.get_by_label("模型名称").fill("alpha")
        page.get_by_text("测试连接").click()
        expect(page.get_by_text("连接成功")).to_be_visible()
        page.get_by_text("创建工作区").click()
        page.get_by_label("主宇宙名称").fill("春分")
        page.get_by_label("本地目录").fill(path)
        page.get_by_text("创建并进入").click()
        expect(page.get_by_role("heading", name="春分")).to_be_visible()
        page.set_default_timeout(3000)
        page.get_by_text("配置试卷").click()
        page.get_by_label("考试范围").fill("数学")
        page.get_by_text("生成试卷").click()
        page.get_by_text("开始独立考试").click()
        page.get_by_label("第 1 题回答").fill("$x^2$\nprint(x)")
        page.get_by_label("标记第 1 题").check()
        expect(page.get_by_text("已保存", exact=True)).to_be_visible()
        time.sleep(2)
    with service(root):
        page.get_by_text("配置试卷").click()
        page.get_by_text("继续考试").click()
        expect(page.get_by_label("第 1 题回答")).to_have_value("$x^2$\nprint(x)")
        expect(page.get_by_label("标记第 1 题")).to_be_checked()
        expect(page.get_by_text("剩余 119:", exact=False)).to_be_visible()
        other = browser.new_page()
        other.goto(page.url)
        other.get_by_text("配置试卷").click()
        other.get_by_text("继续考试").click()
        page.get_by_text("确认交卷").click()
        other.get_by_text("确认交卷").click()
        expect(other.get_by_text("已交卷", exact=True)).to_be_visible()
        expect(page.get_by_text("已交卷", exact=True)).to_be_visible()

        page.emulate_media(media="print")
        expect(page.get_by_role("dialog")).to_have_css("background-color","rgb(255, 255, 255)")
        expect(page.get_by_text("print(x)", exact=False).last).to_be_visible()
        assert page.pdf().startswith(b"%PDF")
        page.emulate_media(media="screen")
        page.get_by_text("关闭试卷").click()
        page.get_by_text("配置试卷").click()
        expect(page.get_by_text("查看答卷")).to_have_count(1)
        page.get_by_text("查看答卷").click()
        Provider.score = 0
        page.get_by_text("本地模型批改").click()
        expect(page.get_by_text("模型不可用，保留待核验状态")).to_be_visible()
        expect(page.get_by_text("待核验", exact=True)).to_have_count(2)
        Provider.score = 4
        page.get_by_text("本地模型批改").click()
        expect(page.get_by_text("数学 · 已评 2/2 · 4/20 分")).to_be_visible()

        page.get_by_text("关闭试卷").click()
        page.get_by_text("配置试卷").click()
        page.get_by_label("考试范围").fill("数学")
        page.get_by_label("题型").select_option("单选")
        page.get_by_text("生成试卷").click()
        page.get_by_text("开始独立考试").click()
        page.get_by_label("第 1 题回答").fill(" a ")
        page.get_by_label("第 2 题回答").fill("C")
        page.get_by_text("确认交卷").click()
        expect(page.get_by_text("整数 · 已评 1/1 · 10/10 分")).to_be_visible()
        expect(page.get_by_text("加法 · 已评 1/1 · 0/10 分")).to_be_visible()
        expect(page.get_by_text("标准选项 B", exact=False)).to_be_visible()
        page.get_by_label("第 2 题错因").fill("进位失误")
        page.get_by_text("确认专项计划").click()
        expect(page.get_by_text("专项计划已加入目标")).to_be_visible()
        page.get_by_text("关闭试卷").click()
        page.get_by_text("配置试卷").click()
        page.get_by_text("查看答卷").first.click()
        expect(page.get_by_label("第 2 题错因")).to_have_value("进位失误")
