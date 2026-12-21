import csv
import io
import re
from urllib.parse import urljoin
import os
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright, expect


@contextmanager
def service(root):
    (root / "notes.py").write_text(Path("notes.py").read_text("utf8").replace("8765","8948"), encoding="utf8")
    script = root / "server.py"
    clock = """
from datetime import datetime, timezone, timedelta
class Clock(datetime):
    @classmethod
    def now(cls, tz=None):
        day = int((Path(__file__).parent / "day").read_text())
        return cls(2030, 1, 1, tzinfo=timezone.utc) + timedelta(days=day)
verification.datetime = echoes.datetime = contributions.datetime = Clock
if 'weekly' in globals(): weekly.datetime = Clock
"""
    script.write_text(Path("server.py").read_text("utf8").replace("8765","8948").replace("Path(__file__).parent", "Path.cwd()").replace("app.mount(", clock + "app.mount("), encoding="utf8")
    process = subprocess.Popen([sys.executable, str(script)], env=dict(os.environ, PYTHONPATH=str(Path.cwd()) + os.pathsep + os.getenv("PYTHONPATH",""), COGNISPHERE_HOME=str(root)))
    try:
        for _ in range(60):
            assert process.poll() is None, "Local server failed"
            try:
                with socket.create_connection(("127.0.0.1", 8948), timeout=.2):
                    pass
                page.goto("http://127.0.0.1:8948", wait_until="networkidle")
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


def check_exports(dialog, label, snapshot):
    page.evaluate("() => Object.defineProperty(window, 'showSaveFilePicker', {value: undefined, configurable: true})")
    summary = dialog.locator("summary").filter(has_text=label + " · " + snapshot["start"])
    summary.click()
    panel = summary.locator("..")
    panel.get_by_text("查看或复制导出原文").click()
    preview = panel.get_by_label("可复制的报告原文")
    def read(fmt, prefix):
        panel.get_by_text(fmt + " 原文", exact=True).click()
        expect(preview).to_have_value(re.compile(prefix))
        text = preview.input_value()
        with page.expect_download() as pending:
            panel.get_by_role("button", name=fmt, exact=True).click()
        download = pending.value
        ext = "md" if fmt == "Markdown" else fmt.lower()
        filename = f"weekly-{snapshot['start']}-r{snapshot['revision']}.{ext}"
        assert download.suggested_filename == filename
        download.save_as(root / filename)
        assert (root / filename).read_text("utf8") == text
        return text

    assert json.loads(read("JSON", "[{]")) == snapshot
    rows = list(csv.DictReader(io.StringIO(read("CSV", "start,"))))
    markdown = read("Markdown", "# 周报").splitlines()
    assert markdown[0] == "# 周报 " + snapshot["start"]
    fields = {k: json.dumps(v, ensure_ascii=False) if isinstance(v, list) else str(v)
              for k, v in snapshot.items() if k != "components"}
    for kind in "EMRC":
        for metric in ("raw", "points"):
            fields[f"{kind}.{metric}"] = str(snapshot["components"][kind][metric])
    assert rows == [fields]
    assert dict(line[2:].split(": ", 1) for line in markdown[2:]) == fields


def check_restore(page, destination, reports):
    def get(route):
        response = page.request.get(urljoin(page.url, "/api/" + route))
        assert response.ok, response.status
        return response.json()

    session = get("session")
    routes = ["notes", "links", "tasks", "echoes", "contributions", "weekly?zone=UTC"]
    routes += [f"tasks/{task['id']}/verification" for task in get("v1/tasks")]
    expected = {route: get("v1/" + route) for route in routes}
    assert expected["weekly?zone=UTC"] == reports
    assert any(unit.get("last", {}).get("answer") == "循环回收退出的子进程"
               for unit in expected["echoes"]["due"])
    headers = {"Origin": urljoin(page.url, "/").rstrip("/"), "X-Session": session["token"]}
    backup = page.request.post(urljoin(page.url, "/api/v1/backup"), headers=headers)
    assert backup.ok, backup.status
    for status in (200, 422):
        result = page.request.post(urljoin(page.url, "/api/v1/restore"), headers=headers,
                                   params={"destination": str(destination)}, data=backup.body())
        assert result.status == status, result.text()
        restored = get("session")
        assert restored["workspace"]["path"] == str(destination)
        assert restored["bodies"] == session["bodies"]
        for route in routes:
            assert get("v1/" + route) == expected[route], route


class Provider(BaseHTTPRequestHandler):
    score = 4
    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = payload["messages"][-1]["content"]
        reply = "连接成功"
        if "跨域审核" in prompt:
            reply = json.dumps(dict(valid=True, level=2, independent=True, supported=True))
        elif "发现核验" in prompt:
            evidence = json.loads(payload["messages"][-2]["content"])["资料"]
            synonym = evidence["name"] == "命令行实验室" and any(
                name == "Shell Lab" for name, detail in evidence["previous"])
            reply = json.dumps(dict(valid=not synonym, supported=True))
        elif "补齐" in prompt:
            reply = json.dumps(dict(path=["系统", "Shell Lab"], children=["信号","进程","作业"]))
        elif "试卷" in prompt:
            assert "Shell Lab" in str(payload)
            if "模拟卷" in str(payload):
                reply = json.dumps(dict(questions=["甲", "乙"], answer="禁止泄露"))
            else:
                reply = json.dumps(dict(questions=["描述信号屏蔽过程", "设计退出测试"]))
        elif "question" in prompt:
            reply = json.dumps(dict(question="如何处理退出信号？"))
        elif "score" in prompt:
            if "WNOHANG" in str(payload) and day.read_text() == "-2":
                day.write_text("0")  # Final grade arrives on Tuesday.
            reply = json.dumps(dict(score=self.score, confidence="high", critical_error=False,
                                    sufficient=True, reason="正确说明信号处理"))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"choices": [{"message": {"content": reply}}]}).encode())


with TemporaryDirectory(dir=Path.cwd()) as tmp, sync_playwright() as driver:
    root = Path(tmp)
    browser = driver.chromium.launch(channel="chrome")

    path = str(root / "知识库")
    page = browser.new_page(timezone_id="UTC")
    day = root / "day"
    day.write_text("-2")  # Sunday, before the confirmation week.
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
        page.set_default_timeout(10000)
        page.get_by_text("提交成果").click()
        page.get_by_label("成果原文").fill("已实现信号处理")
        page.get_by_label("核验范围").fill("Shell Lab")
        page.get_by_label("难度").select_option("综合实践任务")
        page.get_by_label("核心知识").check()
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
        current = page.request.get(urljoin(page.url, "/api/v1/weekly?zone=UTC")).json()["current"]
        assert current["start"] == "2029-12-31" and current["components"]["M"]["raw"] > 0
        page.get_by_text("返回工作区").click()
        page.get_by_role("button", name="认知核心").click()
        expect(page.get_by_role("dialog")).to_contain_text("掌握 M · 2.00")
        page.locator("summary").filter(has_text="Shell Lab").click()
        expect(page.get_by_role("dialog")).to_contain_text("理解、回忆")
        page.get_by_role("button", name="关闭", exact=True).click()
        expect(page.get_by_label("服务地址")).to_have_value(f"http://127.0.0.1:{provider.server_port}/v1")
        page.get_by_label("消息").fill("Shell Lab")
        page.get_by_text("补齐结构").click()
        page.get_by_text("确认补齐").click()
        expect(page.get_by_label("编辑星图")).to_contain_text("信号")
        page.reload()
        page.get_by_role("button", name="认知核心").click()
        expect(page.get_by_role("dialog")).to_contain_text("探索 E · 0.00")
        page.get_by_label("发现对象").select_option(label="Shell Lab")
        page.get_by_label("范围与关联").fill("Shell Lab 关注作业控制，进程通过信号通知 shell 更新作业状态，与系统调度有关")
        page.get_by_text("确认并核验发现").click()
        expect(page.get_by_role("dialog")).to_contain_text("探索 E · 2.00")
        page.get_by_label("发现对象").select_option(label="信号")
        page.get_by_text("确认并核验发现").click()
        expect(page.get_by_text("该对象已计入首次发现")).to_be_visible()
        page.get_by_role("button", name="关闭", exact=True).click()
        page.get_by_label("编辑星图").select_option(label="天体 · 信号")
        page.get_by_role("dialog").get_by_label("名称").fill("Signals")
        page.get_by_role("button", name="保存", exact=True).click()
        expect(page.get_by_label("编辑星图")).to_contain_text("Signals")
        page.get_by_label("编辑星图").select_option(label="天体 · Signals")
        page.get_by_role("button", name="删除", exact=True).click()
        page.get_by_text("确认删除").click()
        page.get_by_text("新建天体", exact=True).click()
        page.get_by_role("dialog").get_by_label("名称").fill("Signals")
        page.get_by_role("button", name="保存", exact=True).click()
        expect(page.get_by_label("编辑星图")).to_contain_text("Signals")
        page.get_by_role("button", name="认知核心").click()
        page.get_by_label("发现对象").select_option(label="Signals")
        page.get_by_label("范围与关联").fill("Signals 关联到进程")
        page.get_by_text("确认并核验发现").click()
        expect(page.get_by_text("该对象已计入首次发现")).to_be_visible()
        expect(page.get_by_role("dialog")).to_contain_text("探索 E · 2.00")
        page.get_by_role("button", name="关闭", exact=True).click()
        page.get_by_text("新建天体", exact=True).click()
        page.get_by_role("dialog").get_by_label("名称").fill("命令行实验室")
        page.get_by_role("button", name="保存", exact=True).click()
        expect(page.get_by_label("编辑星图")).to_contain_text("命令行实验室")
        page.get_by_role("button", name="认知核心").click()
        page.get_by_label("发现对象").select_option(label="命令行实验室")
        page.get_by_label("范围与关联").fill("通过信号管理进程和作业状态")
        page.get_by_text("确认并核验发现").click()
        expect(page.get_by_text("待核验，请补充独立说明或检查重复")).to_be_visible()
        expect(page.get_by_role("dialog")).to_contain_text("探索 E · 2.00")
        page.get_by_role("button", name="关闭", exact=True).click()
        page.get_by_text("提交成果").click()
        page.get_by_label("成果原文").fill("已实现信号处理")
        page.get_by_label("核验范围").fill("Shell 作业管理")
        page.get_by_label("难度").select_option("高难度综合项目")
        page.get_by_label("独立产出").fill("代码与复现实验")
        page.get_by_label("验收标准").fill("说明信号处理")
        page.get_by_text("确认并冻结").click()
        page.get_by_text("开始核验").click()
        page.get_by_label("本题回答").fill("注册 SIGCHLD 处理函数，循环回收子进程")
        page.get_by_text("提交回答").click()
        expect(page.get_by_role("heading", name="通过", exact=True)).to_be_visible()
        page.get_by_text("返回工作区").click()
        page.get_by_role("button", name="认知核心").click()
        expect(page.get_by_role("dialog")).to_contain_text("Shell 作业管理 · 0.00")
        page.reload()
        for title in ["线性代数", "机器学习"]:
            page.get_by_text("捕获想法").click()
            page.get_by_label("Markdown 原文").fill(title)
            page.get_by_text("保存笔记").click()
            if title == "机器学习":
                page.get_by_label("联系类型").select_option(label="依赖")
                page.get_by_text("建立联系").click()
                expect(page.get_by_text("依赖 · 线性代数", exact=True)).to_be_visible()
            page.get_by_role("button", name="关闭", exact=True).click()
        page.get_by_role("button", name="认知核心").click()
        page.get_by_label("跨域证据").fill("线性神经网络的多层计算可以通过矩阵乘法结合律合并")
        page.get_by_text("核验跨域成果").click()
        expect(page.get_by_role("dialog")).to_contain_text("连接 C · 1.00")
        page.get_by_label("贡献类别").select_option("E")
        page.get_by_text("核验跨域成果").click()
        expect(page.get_by_text("同一关系已计入贡献")).to_be_visible()
        day.write_text("1")
        page.reload()
        page.get_by_role("button", name="记忆回响").click()
        unit = page.locator("article").filter(has_text="Shell Lab").first
        unit.get_by_label("复习回答").fill("循环回收退出的子进程")
        unit.get_by_text("确认复习评分").click()
        expect(page.get_by_text("独立正确 · 阶段 1 · 3 天")).to_be_visible()
        page.reload()
        page.get_by_role("button", name="认知核心").click()
        expect(page.get_by_role("dialog")).to_contain_text("复习 R · 0.50")
        dialog = page.get_by_role("dialog")
        expect(dialog).to_contain_text("累计拓知值 0.00")
        expect(dialog).to_contain_text("H 0.88")
        day.write_text("15")
    with service(root):
        page.get_by_role("button", name="认知核心").click()
        expect(dialog).to_contain_text("有效周报 · 3")
        expect(dialog).to_contain_text("静默期")
        page.reload()
        page.get_by_text("提交成果").click()
        dialog.get_by_role("button", name="Shell Lab", exact=True).click()
        page.locator("summary").filter(has_text="独立").last.click()
        Provider.score = 1
        page.get_by_label("申诉理由").last.fill("漏判错误")
        page.get_by_label("补充证据").last.fill("没有给出终止条件")
        page.get_by_text("提交复评").last.click()
        expect(page.get_by_text("复评 v2", exact=False)).to_be_visible()
        page.reload()
        page.get_by_role("button", name="认知核心").click()
        expect(dialog).to_contain_text("有效周报 · 3")
        expect(dialog).to_contain_text("累计拓知值 1.79")
        expect(dialog).to_contain_text("修订 2")
        expect(dialog).to_contain_text("旧版 1")
        expect(dialog).to_contain_text("掌握 M · 0.00")
        reports = page.request.get(urljoin(page.url, "/api/v1/weekly?zone=UTC")).json()
        assert reports["history"][-1][0]["event_ids"] == []
        revised, original = reports["history"][-2]
        assert revised["corrections"] and revised["dp"] < original["dp"]
        assert any(c["original"] in original["event_ids"] for c in revised["corrections"])
        for label, snapshot in [("修订 2", revised), ("旧版 1", original)]:
            check_exports(dialog, label, snapshot)
        restored_path = root / "恢复副本"
        check_restore(page, restored_path, reports)
        path = str(restored_path)
        provider.shutdown()

    # Synthetic confirmed events spread over five local dates, so H = 1.
    import sqlite3
    from datetime import date, timedelta
    with sqlite3.connect(Path(path) / "database" / "cognisphere.db") as db:
        for week in (1, 2):
            for offset in range(5):
                day_at = date(2030, 1, 21) + timedelta(days=7*(week-1)+offset)
                for kind, raw in zip("EMRC", [3,4,3,1]):
                    event = dict(kind=kind, raw=raw*week/5, name="样例", at=f"{day_at}T10:00:00+00:00",
                                 dimensions=[], base=raw, detail="样例")
                    db.execute("INSERT INTO contributions VALUES (?,?)", (f"{day_at}{kind}", json.dumps(event)))
        for uid, at in [("before", "2030-02-10T23:59:59+00:00"), ("after", "2030-02-11T00:00:01+00:00")]:
            event = dict(kind="E", raw=1, name=uid, at=at, dimensions=[], base=1, detail=uid)
            db.execute("INSERT INTO contributions VALUES (?,?)", (uid, json.dumps(event)))
    db.close()
    day.write_text("49")
    with service(root):
        page.get_by_role("button", name="认知核心").click()
        expect(dialog).to_contain_text("5.00 · 拓界")
        expect(dialog).to_contain_text("7.92 · 深耕")
        expect(dialog).to_contain_text("0.00 · 静默期")
        reports = page.request.get(urljoin(page.url, "/api/v1/weekly?zone=UTC")).json()
        assert [rows[0]["start"] for rows in reports["history"] if "before" in rows[0]["event_ids"]] == ["2030-02-04"]
        assert [rows[0]["start"] for rows in reports["history"] if "after" in rows[0]["event_ids"]] == ["2030-02-11"]
