"""#59 frozen V1 replay. Exit 1 for unmet V2 expectations."""
from contextlib import contextmanager
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from uuid import uuid4
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright
from full_product_browser import ROOT, ORIGIN, bodies

REV = "148df76729d9624cb31523c3cc1eb796ef3649dd"
URL = "http://127.0.0.1:9059"
SIZE = {"width": 1366, "height": 768}
PLAN = '{"name":"人工智能","discussion":"先学习注意力","branches":["注意力机制"]}'


def fixtures():
    optics = bodies(3)
    for item, (name, x, y) in zip(optics, [
        ("三棱镜", 69, 27), ("光的折射", 25, 37), ("可见光谱", 72, 73)
    ]):
        item.update(name=name, x=x, y=y)
    small = bodies(6)
    for item, (name, parent) in zip(small, [
        ("人工智能", None), ("数学", None), ("心理学", None),
        ("注意", 0), ("矩阵乘法", 1), ("注意", 2)
    ]):
        item.update(name=name, kind="星系" if parent is None else "天体",
                    parent="" if parent is None else f"fixture-{parent}",
                    x=22 + int(item["id"][-1]) * 8, y=40)
    large = bodies(10000)
    large[9998].update(parent="fixture-200")
    large[997].update(parent="", kind="星系")
    large[998].update(name="缺少前置：线性代数")
    large[999].update(name="注意", parent="fixture-1")
    large[1000].update(name="注意", parent="fixture-2")
    return optics, small, large


@contextmanager
def record(page, out):
    # Only JPEG pixels and relative times. Network traces would contain session tokens.
    frames = []
    cdp = page.context.new_cdp_session(page)

    def append(event):
        frames.append([event["metadata"]["timestamp"], event["data"]])
        cdp.send("Page.screencastFrameAck", {"sessionId": event["sessionId"]})

    cdp.on("Page.screencastFrame", append)
    cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 80})
    yield
    cdp.send("Page.stopScreencast")
    assert len(frames) > 5
    (out / "replay.html").write_text(
        '<meta charset=utf-8><img id="shot" style="max-width:100%"><script>const f='
        + json.dumps(frames) + """
        function play(i) {
          document.querySelector('img').src='data:image/jpeg;base64,'+f[i][1]
          if (i+1<f.length) setTimeout(()=>play(i+1),1000*(f[i+1][0]-f[i][0]))
        }
        play(0)</script>""", encoding="utf8")


def seed_notes(api, headers, folder):
    def capture(body):
        response = api.post(URL + "/api/v1/capture", data=dict(body=body, source="fixture"),
                            headers=headers | {"Idempotency-Key": str(uuid4())})
        assert response.ok, response.text()
        return response.json()["id"]

    matrix = capture("矩阵乘法")
    attention = capture("机器学习中的注意")
    capture("LOCAL-ONLY-59")
    private = folder / "严格本地"
    private.mkdir()
    marker = next(p for p in folder.glob("*.md") if "LOCAL-ONLY-59" in p.read_text("utf8"))
    marker.rename(private / marker.name)
    assert any(m["strict"] and "LOCAL-ONLY-59" in m["excerpt"]
               for m in api.get(URL + "/api/materials").json())
    for rev, (node, target, kind) in enumerate([
        (matrix, "fixture-1", "投影"), (matrix, "fixture-0", "投影"),
        (attention, matrix, "依赖")
    ]):
        response = api.put(URL + "/api/v1/links", headers=headers | {"X-Revision": str(rev)},
                           data=dict(node=node, target=target, kind=kind))
        assert response.ok, response.text()
    assert api.post(URL + "/api/v1/resources/" + matrix + "?save=true", data=b"matrix example",
                    headers=headers | {"X-Source": "matrix.txt",
                                       "Content-Type": "application/octet-stream"}).ok
    return api.get(URL + "/api/v1/links").json()



def replay(browser, tmp, out):
    page = browser.new_page(viewport=SIZE, reduced_motion="reduce", service_workers="block")
    page.clock.set_fixed_time("2026-06-01T08:00:00Z")
    page.set_default_timeout(6000)
    failures = []

    def intercept(route):
        req = route.request
        if not req.url.startswith(URL + "/"):
            route.abort()
        elif req.url == URL + "/api/chat":
            route.fulfill(json={"reply": PLAN})
        elif req.method != "GET":
            route.fulfill(response=route.fetch(headers=req.headers | {"origin": ORIGIN}))
        else:
            route.continue_()

    page.route("**/*", intercept)
    session = lambda: page.request.get(URL + "/api/session").json()
    assert session()["workspace"] is None
    headers = {"X-Session": session()["token"], "Origin": ORIGIN}
    button = lambda name: page.get_by_role("button", name=name, exact=True)

    def create(label, sky):
        path = str(tmp / label)
        assert page.request.post(URL + "/api/workspace", headers=headers,
                                 data=dict(path=path, name="合成宇宙")).ok
        assert session()["bodies"] == []
        if sky:
            result = page.request.put(URL + "/api/bodies", headers=headers,
                                      params={"path": path}, data=sky)
            assert result.ok, result.text()[:200]
            assert len(session()["bodies"]) == len(sky)
        page.goto(URL, wait_until="networkidle")
        expect(page.get_by_role("heading", name="合成宇宙")).to_be_visible()

    def shot(name):
        page.screenshot(path=out / (name + ".png"))

    optics, small, large = fixtures()
    with record(page, out):
        create("A", [])
        shot("01-empty")
        if not button("向导").count() and not page.get_by_label("消息", exact=True).count():
            failures.append("J01 no guide button or message input")
        button("本地兼容服务").click()
        page.get_by_label("模型名称", exact=True).fill("fixture")
        page.get_by_label("消息", exact=True).fill("我想学人工智能，从注意力机制开始")
        button("发送").click()
        expect(page.get_by_text(PLAN, exact=True)).to_be_visible()
        shot("02-send")
        if not button("确认导入").count():
            failures.append("J03 ordinary send shows raw plan without confirmation")
        assert session()["bodies"] == []
        create("optics", optics)
        target = page.locator("#body-fixture-1")
        shot("03-personal")
        target.click()
        dialog = page.get_by_role("dialog")
        expect(dialog.get_by_label("名称")).to_have_value("光的折射")
        shot("04-edit")
        if dialog.get_by_text("保存", exact=True).is_visible():
            failures.append("J05 click opens editor")
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        shot("05-return")
        button("体验演示宇宙").click()
        expect(button("光的折射")).to_be_visible()
        shot("06-demo")
        button("光的折射").click()
        expect(page.get_by_label("天体详情")).to_be_visible()
        shot("07-details")
        button("关闭详情").click()
        button("退出演示").click()
        expect(target).to_be_visible()
        create("B", small)
        links = seed_notes(page.request, headers, tmp / "B" / "knowledge")
        page.reload(wait_until="networkidle")
        page.get_by_text("备份与迁移", exact=True).click()
        page.evaluate("window.showSaveFilePicker = undefined")
        shot("08-export")
        package = out / "D.zip"
        with page.expect_download() as saved:
            button("导出工作区备份").click()
        saved.value.save_as(package)
        (out / "damaged.zip").write_bytes(package.read_bytes()[:100])
        page.get_by_label("备份文件").set_input_files(package)
        page.get_by_label("新工作区绝对路径").fill(str(tmp / "restored"))
        button("恢复并打开新工作区").click()
        expect(page.get_by_text(str(tmp / "restored"), exact=True)).to_be_visible()
        assert session()["bodies"] == small or all(
            a.items() <= b.items() for a, b in zip(small, session()["bodies"], strict=True))
        assert page.request.get(URL + "/api/v1/links").json() == links
        shot("09-restored")
    create("C", large)
    (out / "C.json").write_text(json.dumps(large, ensure_ascii=False), encoding="utf8")
    print(browser.version, out, failures)
    return int(bool(failures))


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory(prefix="fixture59-") as directory, sync_playwright() as pw:
        tmp = Path(directory)
        subprocess.run(["git", "diff", "--exit-code", REV, "--", "frontend"], cwd=ROOT, check=True)
        subprocess.run(["git", "archive", "-o", tmp / "src.zip", REV, "*.py"], cwd=ROOT, check=True)
        with ZipFile(tmp / "src.zip") as archive:
            archive.extractall(tmp)
        shutil.copytree(ROOT / "frontend/dist", tmp / "frontend/dist")
        with socket.socket() as check:
            check.bind(("127.0.0.1", 9059))
        proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "server:app", "--port",
                                 "9059", "--no-proxy-headers", "--no-access-log"], cwd=tmp,
                                env=os.environ | {"COGNISPHERE_HOME": str(tmp / "home")})
        try:
            for _ in range(100):
                assert proc.poll() is None
                try:
                    with urlopen(URL + "/api/session", timeout=.5):
                        break
                except OSError:
                    time.sleep(.1)
            else:
                raise TimeoutError(URL)
            with pw.chromium.launch(channel="chrome") as browser:
                return replay(browser, tmp, out)
        finally:
            proc.terminate()
            proc.wait(timeout=15)


if __name__ == "__main__":
    raise SystemExit(run(Path(sys.argv[1]).resolve()))


