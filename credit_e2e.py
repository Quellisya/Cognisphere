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
    script.write_text(Path("server.py").read_text("utf8").replace("8765","8944").replace("Path(__file__).parent", "Path.cwd()"), encoding="utf8")
    process = subprocess.Popen([sys.executable, str(script)], env=dict(os.environ, PYTHONPATH=str(Path.cwd()) + os.pathsep + os.getenv("PYTHONPATH",""), COGNISPHERE_HOME=str(root)))
    try:
        for _ in range(60):
            assert process.poll() is None, "Local server failed"
            try:
                page.request.get("http://127.0.0.1:8944/api/session")
                page.goto("http://127.0.0.1:8944", wait_until="networkidle")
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
            reply = json.dumps(dict(questions=[f"{i}+1 A B C D" for i in range(10)],
                                    keys=["A"]*10, objectives=list(range(9))+[0]))
        if "证据缺口" in prompt:
            reply = json.dumps(dict(question="九加一？"))
        if "只评指定" in prompt:
            reply = json.dumps(dict(score=4,confidence="high",critical_error=False,sufficient=True,reason="正确"))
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
        import sqlite3
        from datetime import datetime, timezone, timedelta
        with sqlite3.connect(Path(path)/"database"/"cognisphere.db") as db:
            db.execute("CREATE TABLE IF NOT EXISTS cognitive_tasks (id TEXT PRIMARY KEY, snapshot TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS verification (task TEXT PRIMARY KEY, revision INTEGER, state TEXT)")
            criteria = [dict(dimension="理解", standard=f"加法{i}") for i in range(16)]
            history = [dict(passed=True, index=i, question=f"{i}+1",
                            at=(datetime.now(timezone.utc)-timedelta(days=0 if i==8 else 2)).isoformat())
                       for i in range(16)]
            db.execute("INSERT INTO cognitive_tasks VALUES ('fixture',?)", (json.dumps(dict(scope="数学",criteria=criteria)),))
            db.execute("INSERT INTO verification VALUES ('fixture',1,?)", (json.dumps(dict(history=history)),))
        db.close()
        page.get_by_text("配置试卷").click()
        page.get_by_label("考试范围").fill("数学")
        page.get_by_label("题型").select_option("单选")
        page.get_by_label("题数").fill("10")
        page.get_by_text("生成试卷").click()
        page.get_by_text("开始独立考试").click()
        for i in range(10):
            page.get_by_label(f"第 {i+1} 题回答").fill("A")
        expect(page.get_by_text("已保存", exact=True)).to_be_visible()
        other = browser.new_page()
        other.goto(page.url)
        other.get_by_text("配置试卷").click()
        other.get_by_text("继续考试").click()
        for tab in (page, other):
            tab.get_by_text("确认交卷").click()
            expect(tab.get_by_text("已交卷", exact=True)).to_be_visible()
        page.get_by_text("关闭试卷").click()
        page.get_by_text("记忆回响",exact=True).click()
        expect(page.get_by_text("到期共 7 项")).to_be_visible()
        expect(page.get_by_text("未来复习 · 9 项")).to_be_visible()
        page.keyboard.press("Escape")
        page.get_by_text("提交成果").click()
        page.get_by_label("成果原文").fill("演示加法")
        page.get_by_label("核验范围").fill("数学")
        page.get_by_label("难度").select_option("综合实践任务")
        page.get_by_label("独立产出").fill("算式与推导")
        page.get_by_label("验收标准").fill("加法9")
        page.get_by_text("确认并冻结").click()
        page.get_by_text("开始核验").click()
        page.get_by_label("本题回答").fill("九加一是十")
        page.get_by_text("提交回答").click()
        expect(page.get_by_text("本次实践抵扣 1 项到期复习")).to_be_visible()
