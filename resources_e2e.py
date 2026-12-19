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
    process = subprocess.Popen([sys.executable, "server.py"], env=dict(os.environ, COGNISPHERE_HOME=str(root)))
    try:
        for _ in range(60):
            assert process.poll() is None, "Local server failed"
            try:
                page.goto("http://127.0.0.1:8765", wait_until="networkidle")
                break
            except Exception:
                time.sleep(.1)
        yield
    finally:
        process.terminate()
        process.wait()


with TemporaryDirectory(dir=Path.cwd()) as tmp, sync_playwright() as driver:
    root = Path(tmp)
    browser = driver.chromium.launch(channel="chrome")

    path = str(root / "知识库")
    page = browser.new_page()
    with service(root):
        page.get_by_text("创建工作区").click()
        page.get_by_label("主宇宙名称").fill("春分")
        page.get_by_label("本地目录").fill(path)
        page.get_by_text("创建并进入").click()
        expect(page.get_by_role("heading", name="春分")).to_be_visible()
        page.set_default_timeout(3000)
        page.get_by_text("捕获想法").click()
        page.get_by_label("Markdown 原文").fill("信号日志")
        page.get_by_text("保存笔记").click()
        expect(page.get_by_text("已保存")).to_be_visible()
        upload = page.get_by_label("资料文件")
        upload.set_input_files(dict(name="算法.md", mimeType="text/plain", buffer=b"# FFT"))
        expect(page.get_by_text("# FFT")).to_be_visible()
        page.get_by_text("关联资料").click()
        expect(page.get_by_text("算法.md", exact=True)).to_be_visible()
        upload.set_input_files(dict(name="copy.txt", mimeType="text/plain", buffer=b"# FFT"))
        expect(page.get_by_text("重复内容", exact=False)).to_be_visible()
        doc = browser.new_page()
        doc.set_content("<p>Fourier</p>")
        upload.set_input_files(dict(name="book.pdf", mimeType="application/pdf", buffer=doc.pdf()))
        expect(page.get_by_text("Fourier")).to_be_visible()
        url = "https://reference.invalid/fft"
        page.route(url, lambda route: route.abort())
        page.get_by_label("网页地址").fill(url)
        page.get_by_text("读取网页").click()
        expect(page.get_by_text("读取失败", exact=False)).to_be_visible()
        page.unroute(url)
        page.route(url, lambda route: route.fulfill(content_type="text/html", body="<p>Transform</p>",
                                                   headers={"Access-Control-Allow-Origin": "*"}))
        page.get_by_role("button", name="重试", exact=True).click()
        expect(page.get_by_text("Transform", exact=True)).to_be_visible()
        upload.set_input_files(dict(name="broken.pdf", mimeType="application/pdf", buffer=b"not pdf"))
        expect(page.get_by_text("读取失败", exact=False)).to_be_visible()
        page.get_by_role("button", name="重试", exact=True).click()
        expect(page.get_by_text("读取失败", exact=False)).to_be_visible()
