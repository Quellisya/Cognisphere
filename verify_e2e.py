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
    script.write_text(Path("server.py").read_text("utf8").replace("8765","8734").replace("Path(__file__).parent", "Path.cwd()"), encoding="utf8")
    process = subprocess.Popen([sys.executable, str(script)], env=dict(os.environ, PYTHONPATH=str(Path.cwd()) + os.pathsep + os.getenv("PYTHONPATH",""), COGNISPHERE_HOME=str(root)))
    try:
        for _ in range(60):
            assert process.poll() is None, "Local server failed"
            try:
                page.goto("http://127.0.0.1:8734", wait_until="networkidle")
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
    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = payload["messages"][-1]["content"]
        reply = "连接成功"
        if "question" in prompt:
            reply = json.dumps(dict(question="如何处理退出信号？"))
        elif "score" in prompt:
            reply = json.dumps(dict(score=4, confidence="high", critical_error=False,
                                    sufficient=True, reason="正确说明信号处理"))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"choices": [{"message": {"content": reply}}]}).encode())


with TemporaryDirectory(dir=Path.cwd()) as tmp, sync_playwright() as driver:
    root = Path(tmp)
    browser = driver.chromium.launch(channel="chrome")

    path = str(root / "知识库")
    page = browser.new_page()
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
        page.get_by_text("提交成果").click()
        page.get_by_label("成果原文").fill("已实现信号处理")
        page.get_by_label("核验范围").fill("Shell Lab")
        page.get_by_label("难度").select_option("综合实践任务")
        page.get_by_label("独立产出").fill("代码与复现实验")
        page.get_by_label("验收标准").fill("说明信号处理")
        page.get_by_text("增加标准").click()
        page.get_by_label("必需维度").last.select_option("回忆")
        page.get_by_label("验收标准").last.fill("演示子进程回收")
        page.get_by_text("确认并冻结").click()
        page.get_by_text("开始核验").click()
        expect(page.get_by_text("如何处理退出信号？")).to_be_visible()
        page.get_by_label("本题回答").fill("注册 SIGCHLD 处理函数，循环回收子进程")
        page.get_by_text("提交回答").click()
        expect(page.get_by_text("部分通过", exact=True)).to_be_visible()
        expect(page.get_by_text("理解 · 已点亮")).to_be_visible()
        expect(page.get_by_text("回忆 · 待补证")).to_be_visible()
        page.get_by_text("下一题").click()
        page.get_by_role("button", name="跳过本题").click()
        for mode in ["提示后", "自评"]:
            page.get_by_text("补证核验").click()
            page.get_by_label("作答方式").select_option(mode)
            page.get_by_label("本题回答").fill("waitpid 循环")
            page.get_by_text("提交回答").click()
            expect(page.get_by_text("回忆 · 待补证")).to_be_visible()
            page.get_by_text("提前结束").click()
        page.reload()
        page.get_by_text("提交成果").click()
        page.get_by_role("button", name="Shell Lab").click()
        page.get_by_text("补证核验").click()
        page.get_by_label("本题回答").fill("循环 waitpid(-1, &status, WNOHANG) 直到没有退出的子进程")
        page.get_by_text("提交回答").click()
        expect(page.get_by_role("heading", name="通过", exact=True)).to_be_visible()
