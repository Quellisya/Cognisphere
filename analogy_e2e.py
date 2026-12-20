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
        reply = json.dumps(dict(target="信息检索", shared="按查询与键的匹配度打分", difference="加权聚合与排序返回不同", limit="精确查找时失效"))
        if "mechanism" in body["messages"][-1]["content"]:
            reply = json.dumps(dict(mechanism=True, boundary=True, reason="解释准确", score=4, confidence="high", critical_error=False, sufficient=True))
        prompt = body["messages"][-1]["content"]
        if "question" in prompt:
            reply = json.dumps(dict(question="训练如何更新参数？"))
        elif "score" in prompt and "mechanism" not in prompt:
            reply = json.dumps(dict(score=3, confidence="high", critical_error=False, sufficient=True, reason="解释了梯度"))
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
        click = lambda name: page.get_by_text(name, exact=True).click()
        click("创建工作区")
        page.get_by_label("主宇宙名称").fill("春分")
        page.get_by_label("本地目录").fill(os.path.join(home, "sky"))
        click("创建并进入")
        expect(page.get_by_role("heading", name="春分")).to_be_visible()
        click("本地兼容服务")
        page.get_by_label("服务地址").fill(f"http://127.0.0.1:{provider.server_port}/v1")
        page.get_by_label("模型名称").fill("alpha")
        page.get_by_label("消息").fill("注意力机制")
        click("发现类比")
        for phrase in ["注意力机制 ↔ 信息检索", "按查询与键的匹配度打分", "加权聚合与排序返回不同", "精确查找时失效", "不等价"]:
            expect(page.get_by_text(phrase)).to_be_visible()
        click("拒绝类比")
        page.reload()
        expect(page.get_by_text("暂无类比航线")).to_be_visible()
        expect(page.get_by_label("服务地址")).to_have_value(f"http://127.0.0.1:{provider.server_port}/v1")
        page.get_by_label("消息").fill("注意力机制")
        click("发现类比")
        click("确认航线")
        expect(page.get_by_text("类比航线 · 待核验")).to_be_visible()
        page.reload()
        expect(page.get_by_text("类比航线 · 待核验")).to_be_visible()
        expect(page.get_by_text("注意力机制 ↔ 信息检索")).to_be_visible()
        expect(page.get_by_text("精确查找时失效")).to_be_visible()
        page.get_by_label("解释共同机制").fill("都根据查询计算候选相关性")
        expect(page.get_by_text("核验航线", exact=True)).to_be_disabled()
        page.get_by_label("解释类比边界").fill("注意力混合多个值，无法保证精确取回单条记录")
        click("核验航线")
        expect(page.get_by_text("类比航线 · 已点亮")).to_be_visible()
        page.reload()
        expect(page.get_by_text("类比航线 · 已点亮")).to_be_visible()
        expect(page.get_by_label("服务地址")).to_have_value(f"http://127.0.0.1:{provider.server_port}/v1")
        page.get_by_label("消息").fill("推荐系统")
        click("发现类比")
        click("确认航线")
        expect(page.get_by_text("类比航线 · 已点亮")).to_have_count(1)
        expect(page.get_by_text("类比航线 · 待核验")).to_have_count(1)
        click("提交成果")
        page.get_by_label("成果原文").fill("model.fit(x,y)\nmodel.evaluate(test_x,test_y)")
        page.get_by_label("核验范围").fill("TensorFlow 项目")
        page.get_by_label("难度").select_option("综合实践任务")
        page.get_by_label("独立产出").fill("训练与评估代码")
        page.get_by_label("验收标准").fill("解释训练步骤")
        click("增加标准")
        page.get_by_label("必需维度").last.select_option("应用")
        page.get_by_label("验收标准").last.fill("解释评估指标")
        click("确认并冻结")
        expect(page.get_by_text("理解 · 待补证")).to_be_visible()
        expect(page.get_by_text("应用 · 待补证")).to_be_visible()
        click("开始核验")
        page.get_by_label("本题回答").fill("反向传播计算损失梯度，优化器按梯度更新权重")
        click("提交回答")
        expect(page.get_by_text("理解 · 已点亮")).to_be_visible()
        expect(page.get_by_text("应用 · 待补证")).to_be_visible()
    finally:
        provider.shutdown()
        provider.server_close()
        server.terminate()
        server.wait()
