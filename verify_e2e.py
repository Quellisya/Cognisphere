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
    clock = """
from datetime import datetime, timezone, timedelta
class Clock(datetime):
    @classmethod
    def now(cls, tz=None):
        day = int((Path(__file__).parent / "day").read_text())
        return cls(2030, 1, 1, tzinfo=timezone.utc) + timedelta(days=day)
verification.datetime = echoes.datetime = Clock
"""
    script.write_text(Path("server.py").read_text("utf8").replace("8765","8947").replace("Path(__file__).parent", "Path.cwd()").replace("app.mount(", clock + "app.mount("), encoding="utf8")
    process = subprocess.Popen([sys.executable, str(script)], env=dict(os.environ, PYTHONPATH=str(Path.cwd()) + os.pathsep + os.getenv("PYTHONPATH",""), COGNISPHERE_HOME=str(root)))
    try:
        for _ in range(60):
            assert process.poll() is None, "Local server failed"
            try:
                page.goto("http://127.0.0.1:8947", wait_until="networkidle")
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
            assert "Shell Lab" in str(payload)
            if "模拟卷" in str(payload):
                reply = json.dumps(dict(questions=["甲", "乙"], answer="禁止泄露"))
            else:
                reply = json.dumps(dict(questions=["描述信号屏蔽过程", "设计退出测试"]))
        elif "question" in prompt:
            reply = json.dumps(dict(question="如何处理退出信号？"))
        elif "score" in prompt:
            reply = json.dumps(dict(score=self.score, confidence="high", critical_error=False,
                                    sufficient=True, reason="正确说明信号处理"))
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
        page.get_by_text("新建天体").click()
        page.get_by_label("名称", exact=True).fill("进程")
        page.get_by_role("dialog").get_by_text("保存").click()
        planet = page.get_by_role("button", name="进程", exact=True)
        expect(planet).to_have_attribute("title", "天体 · 未核验")
        page.get_by_text("提交成果").click()
        page.get_by_label("关联天体").select_option(label="进程")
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
        Provider.score = 2
        page.get_by_label("本题回答").fill("循环 waitpid(-1, &status, WNOHANG) 直到没有退出的子进程")
        page.get_by_text("提交回答").click()
        expect(page.get_by_text("回忆 · 待补证")).to_be_visible()
        expect(page.locator("summary").filter(has_text="独立")).to_have_count(2)
        Provider.score = 4
        page.locator("summary").filter(has_text="独立").last.click()
        for version in (2, 3):
            page.get_by_label("申诉理由").last.fill("原回答包含终止条件")
            page.get_by_label("补充证据").last.fill("无退出进程时 waitpid 返回零")
            page.get_by_text("提交复评").last.click()
            expect(page.get_by_text(f"复评 v{version} · 4/4", exact=False)).to_be_visible()
        page.reload()
        page.get_by_text("提交成果").click()
        page.get_by_role("button", name="Shell Lab").click()
        page.locator("summary").filter(has_text="独立").last.click()
        expect(page.get_by_text("原判 v1 · 2/4", exact=False)).to_be_visible()
        expect(page.get_by_text("原回答包含终止条件", exact=False)).to_have_count(2)
        expect(page.get_by_text("理解 · 已点亮")).to_be_visible()
        expect(page.get_by_role("heading", name="通过", exact=True)).to_be_visible()
        page.get_by_text("返回工作区").click()
        page.get_by_role("button", name="认知核心").click()
        expect(page.get_by_text("掌握 M · 2.00")).to_be_visible()
        expect(page.get_by_text("Shell Lab · 2.00")).to_have_count(1)
        page.get_by_role("button", name="关闭", exact=True).click()
        expect(planet).to_have_attribute("title", "天体 · 已点亮 2 · 稳定 · 星环")
        planet.click()
        page.get_by_label("名称", exact=True).fill("进程控制")
        page.get_by_role("dialog").get_by_text("保存").click()
        planet = page.get_by_role("button", name="进程控制", exact=True)
        expect(planet).to_have_attribute("title", "天体 · 已点亮 2 · 稳定 · 星环")
        page.get_by_role("button", name="记忆回响").click()
        expect(page.get_by_text("未来复习 · 2 项")).to_be_visible()

        expect(page.get_by_text("下次到期 · 2030-01-02 00:00 UTC")).to_be_visible()
        expect(page.get_by_text("独立通过后的间隔（天）1、3、7、14、30、60、120、180")).to_be_visible()
        day.write_text("1")
        page.reload()
        expect(planet).to_have_attribute("title", "天体 · 已点亮 2 · 待复习 · 星环")
        page.get_by_role("button", name="记忆回响").click()
        expect(page.get_by_text("今日安排 · 2 项 · 4 分钟")).to_be_visible()
        page.get_by_text("暂时跳过").first.click()
        expect(page.get_by_text("今日安排 · 1 项 · 2 分钟")).to_be_visible()
        page.reload()
        page.get_by_role("button", name="记忆回响").click()
        expect(page.get_by_text("今日安排 · 2 项 · 4 分钟")).to_be_visible()
        page.get_by_label("每日预算").select_option("0")
        page.reload()
        page.get_by_role("button", name="记忆回响").click()
        expect(page.get_by_text("今日安排 · 0 项 · 0 分钟")).to_be_visible()
        page.get_by_label("每日预算").select_option("12")
        page.get_by_text("预计到期日（按时独立通过）").first.click()
        expect(page.get_by_text("2030-01-02 → 2030-01-05 → 2030-01-12 → 2030-01-26 → 2030-02-25 → 2030-04-26 → 2030-08-24 → 2031-02-20").first).to_be_visible()

        stale = browser.new_page()
        stale.goto(page.url)
        stale.get_by_role("button", name="记忆回响").click()
        for tab in [page, stale]:
            tab.get_by_label("复习回答").first.fill("循环 waitpid 回收所有已退出子进程")
        page.get_by_text("确认复习评分").first.click()
        expect(page.get_by_text("独立正确 · 阶段 1 · 3 天")).to_be_visible()
        expect(page.get_by_text("今日安排 · 1 项 · 2 分钟")).to_be_visible()
        stale.get_by_text("确认复习评分").first.click()
        expect(stale.get_by_text("此周期已结束")).to_be_visible()

        stale.close()
        page.reload()
        page.get_by_role("button", name="认知核心").click()
        expect(page.get_by_role("dialog")).to_contain_text("复习 R · 0.25")
        expect(page.get_by_role("dialog")).to_contain_text("周期编号")

        for offset, score, hinted, expected in [
            (4, 2, False, "部分正确 · 阶段 1 · 2 天"),
            (6, 4, True, "提示后正确 · 阶段 0 · 1 天"),
            (7, 4, False, "独立正确 · 阶段 1 · 3 天"),
            (10, 1, False, "关键失败 · 阶段 0 · 1 天"),
        ]:
            day.write_text(str(offset))
            page.reload()
            page.get_by_role("button", name="记忆回响").click()
            expect(page.get_by_label("复习回答")).to_have_count(2)
            unit = page.locator("article").filter(has=page.get_by_label("复习回答")).last
            expect(unit.get_by_text("等价变题", exact=False)).to_be_visible()
            unit.get_by_text('自评能独立完成').click()
            expect(unit.get_by_text('抽查变题', exact=False)).to_be_visible()
            Provider.score = score
            unit.get_by_label("复习回答").fill("在多个进程同时退出时循环回收")
            if hinted:
                unit.get_by_label("使用过提示").check()
            unit.get_by_text("确认复习评分").click()
            expect(page.get_by_text(expected)).to_be_visible()
            expect(page.get_by_text({4:'吻合 0/1',6:'吻合 0/1',7:'吻合 1/2',10:'吻合 1/3'}[offset], exact=False)).to_be_visible()
        expect(page.get_by_text("Shell Lab · 记忆衰退")).to_be_visible()
        for offset, score, status in [
            (11, 2, "记忆衰退"), (12, 1, "记忆衰退"),
            (13, 1, "需重新学习"), (14, 4, "待复习"),
        ]:
            day.write_text(str(offset))
            page.reload()
            page.get_by_role("button", name="记忆回响").click()
            unit = page.locator("article").filter(has_text="等价变题")
            Provider.score = score
            unit.get_by_label("复习回答").fill("再次尝试")
            unit.get_by_text("确认复习评分").click()
            expect(unit).to_have_count(0)
            expect(page.get_by_text(f"Shell Lab · {status}", exact=True)).to_be_visible()
            expect(page.get_by_text(" · 优先重新核验", exact=False)).to_be_visible()

        if os.getenv("CHECK_TRUST"):
            dimension = page.get_by_text("自评吻合", exact=False).inner_text().split(" · ")[1]
            for n in range(4, 61):
                day.write_text(str(n * 181))
                page.reload()
                page.get_by_role("button", name="记忆回响").click()
                unit = page.locator("article").filter(has_text="等价变题").filter(has_text=f"Shell Lab · {dimension}")
                unit.get_by_text("自评能独立完成").click()
                expect(unit.get_by_text("抽查变题", exact=False)).to_be_visible()
                if n == 31:
                    page.get_by_role("button", name="关闭", exact=True).click()
                    page.get_by_role("button", name="认知核心").click()
                    expect(page.get_by_role("dialog")).to_contain_text("高可信自评 · 待核")
                    page.get_by_role("button", name="关闭", exact=True).click()
                    page.get_by_role("button", name="记忆回响").click()
                Provider.score = 1 if n == 11 else 4
                unit.get_by_label("复习回答").fill(f"第 {n} 次循环回收子进程")
                unit.get_by_text("确认复习评分").click()
                expect(unit).to_have_count(0)
                if n == 30:
                    other = page.locator("article").filter(has=page.get_by_label("复习回答"))
                    other.get_by_text("自评需要帮助").click()
                    expect(other.get_by_text("抽查变题", exact=False)).to_be_visible()
                    other.get_by_label("复习回答").fill("换一组输入设计退出测试")
                    other.get_by_text("确认复习评分").click()
                    expect(page.get_by_text("0/1 · 默认独立核验", exact=False)).to_be_visible()
                if n in (10, 30, 60):
                    label = {10:"8/10 · 部分可信",30:"27/30 · 高度可信",60:"57/60 · 减少抽查"}[n]
                    expect(page.get_by_text(label, exact=False)).to_be_visible()

        page.get_by_role("button", name="关闭", exact=True).click()
        page.get_by_text("配置试卷").click()
        page.get_by_label("试卷模式").select_option("摸底卷")
        page.get_by_label("已核验范围").select_option("Shell Lab")
        page.get_by_label("每题分值").fill("50")
        page.get_by_text("生成试卷").click()
        expect(page.get_by_text("摸底卷 · 120 分钟 · 100 分")).to_be_visible()
        expect(page.get_by_text("设计退出测试", exact=False)).to_be_visible()
        page.get_by_text("重新组卷").click()
        page.get_by_label("试卷模式").select_option("模拟卷")
        page.get_by_label("考试范围").fill("Shell Lab")
        page.get_by_text("生成试卷").click()
        expect(page.get_by_text("组卷失败", exact=False)).to_be_visible()
        expect(page.get_by_text("禁止泄露")).to_have_count(0)
