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
    script.write_text(Path("server.py").read_text("utf8").replace("8765","19445").replace("Path(__file__).parent", "Path.cwd()"), encoding="utf8")
    process = subprocess.Popen([sys.executable, str(script)], env=dict(os.environ, PYTHONPATH=str(Path.cwd()) + os.pathsep + os.getenv("PYTHONPATH",""), COGNISPHERE_HOME=str(root)))
    try:
        for _ in range(60):
            assert process.poll() is None, "Local server failed"
            try:
                page.request.get("http://127.0.0.1:19445/api/session")
                page.goto("http://127.0.0.1:19445", wait_until="networkidle")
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
        if "根据标准评估" in prompt:
            reply = json.dumps(dict(score=4,confidence="high",critical_error=False,sufficient=True,reason="正确"))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"choices": [{"message": {"content": reply}}]}).encode())


with TemporaryDirectory(dir=Path.cwd()) as tmp, sync_playwright() as driver:
    root = Path(tmp)
    browser = driver.chromium.launch(channel="chrome")

    path = str(root / "知识库")
    page = browser.new_page()
    page.set_default_timeout(6000)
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
        import sqlite3
        with sqlite3.connect(Path(path)/"database"/"cognisphere.db") as db:
            db.execute("CREATE TABLE IF NOT EXISTS cognitive_tasks(id TEXT PRIMARY KEY,snapshot TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS verification(task TEXT PRIMARY KEY,revision INTEGER,state TEXT)")
            for i in range(600):
                task = dict(scope="数学" if i<300 else "语文", criteria=[dict(dimension="理解",standard=f"概念{i}")])
                history = [dict(index=0, passed=True, at="2020-01-01T00:00:00+00:00", question=f"说明概念{i}")]
                db.execute("INSERT INTO cognitive_tasks VALUES (?,?)",(str(i),json.dumps(task)))
                db.execute("INSERT INTO verification VALUES (?,1,?)",(str(i),json.dumps(dict(history=history))))
            db.execute("CREATE TABLE IF NOT EXISTS long_goals(id TEXT PRIMARY KEY,snapshot TEXT)")
            db.execute("INSERT INTO long_goals VALUES (?,?)",("g",json.dumps(dict(scope="语文",outcome="文学", types=["考试"], budget="10分钟", deadline="2030-01-01", stages=[]))))
        db.close()
        page.get_by_role("button", name="记忆回响").click()
        expect(page.get_by_text("到期共 600 项",exact=False)).to_be_visible()
        page.get_by_label("每日预算").select_option("10")
        page.get_by_role("button", name="开始抽测").click(timeout=3000)
        expect(page.get_by_label("复习回答")).to_have_count(5)
        page.get_by_role("button", name="暂时跳过").first.click()
        expect(page.get_by_label("复习回答")).to_have_count(4)
        page.get_by_label("复习回答").first.fill("用自己的话解释概念并举例")
        page.get_by_role("button", name="确认复习评分").first.click()
        expect(page.get_by_text("实测 1 项 · 独立正确 1 项 · 未测 599 项")).to_be_visible()
        expect(page.get_by_text("预计高风险 599 项")).to_be_visible()
        page.get_by_label("恢复星系").select_option(label="数学",timeout=2000)
        page.get_by_label("复习频率").select_option(label="暂停")
        expect(page.get_by_label("复习回答")).to_have_count(0)
        page.reload()
        page.get_by_role("button", name="记忆回响").click()
        page.get_by_label("恢复星系").select_option(label="数学")
        expect(page.get_by_label("复习频率")).to_have_value("暂停")
        page.get_by_label("复习频率").select_option(label="低频")
        expect(page.get_by_label("复习回答")).to_have_count(1)
        page.get_by_label("记忆意图").select_option(label="仅收录")
        expect(page.get_by_label("复习回答")).to_have_count(0)
        page.get_by_label("恢复目标").select_option(label="文学")
        expect(page.get_by_text("实测 0 项 · 独立正确 0 项 · 未测 0 项")).to_be_visible()
        page.get_by_label("恢复星系").select_option("")
        expect(page.get_by_label("复习回答")).to_have_count(5)
        provider.shutdown()
        print("PASS")
