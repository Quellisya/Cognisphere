"""CPU-only trusted browser actions. No G0 renders, no account, and no personal workspace."""
import argparse
import contextlib
import json
import os
import shutil
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PATHS = {
    "/": HERE / "test-browser.html",
    "/learning/test-browser.mjs": HERE / "test-browser.mjs",
    "/learning/learning.mjs": HERE / "learning.mjs",
    "/learning/fixture.mjs": HERE / "fixture.mjs",
    "/learning/knowledge-index.mjs": HERE / "knowledge-index.mjs",
    "/learning/learning.css": HERE / "learning.css",
    "/contract/registry.mjs": ROOT / "contract" / "registry.mjs",
}
TYPES = {".html": "text/html", ".mjs": "text/javascript", ".css": "text/css"}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        requested = urlsplit(self.path)
        p = PATHS.get(requested.path)
        if p is None or requested.query:
            self.send_error(404)
            return
        payload = p.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", TYPES[p.suffix] + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; style-src 'self'; img-src data:; "
                         "connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_):
        pass


@contextlib.contextmanager
def serve():
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as http:
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{http.server_port}"
        finally:
            http.shutdown()
            thread.join(timeout=2)


def find_chrome():
    guesses = [shutil.which("chrome"), shutil.which("chromium"), shutil.which("google-chrome")]
    for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if os.environ.get(key):
            guesses.append(Path(os.environ[key]) / "Google" / "Chrome" / "Application" / "chrome.exe")
            guesses.append(Path(os.environ[key]) / "Microsoft" / "Edge" / "Application" / "msedge.exe")
    return next((str(path) for path in guesses if path and Path(path).is_file()), None)


def run(output=None, png=None):
    with serve() as local, sync_playwright() as p:
        chrome = p.chromium.launch(headless=True, executable_path=find_chrome(), args=[
            "--disable-gpu", "--disable-software-rasterizer", "--disable-background-networking",
            "--disable-extensions", "--renderer-process-limit=1", "--disable-sync", "--mute-audio",
        ])
        context = chrome.new_context(viewport={"width": 1366, "height": 768})
        context.add_init_script("""window.g0InjectedCounters={graphics:0,writes:0};
        window.g0LongTasks=[]; try{new PerformanceObserver(list=>list.getEntries().forEach(e=>g0LongTasks.push({start:e.startTime,duration:e.duration}))).observe({type:"longtask",buffered:true});}catch{}
        const c=HTMLCanvasElement.prototype.getContext;
        HTMLCanvasElement.prototype.getContext=function(kind,...args){
          if (String(kind).startsWith('webgl')||kind==='webgpu')g0InjectedCounters.graphics++;
          return c.call(this,kind,...args);
        };
        const set=Storage.prototype.setItem;
        Storage.prototype.setItem=function(...args){g0InjectedCounters.writes++;return set.apply(this,args);};
        const put=IDBFactory.prototype.open;
        IDBFactory.prototype.open=function(...args){g0InjectedCounters.writes++;return put.apply(this,args);};
        """)
        off_origin, requested, errors, checks, timings = [], [], [], [], {}
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: requested.append(request.url))
        def guard(route):
            if route.request.url.startswith(local + "/"):
                route.continue_()
            else:
                off_origin.append(route.request.url)
                route.abort()
        page.route("**/*", guard)
        t = time.perf_counter()
        page.goto(local, wait_until="domcontentloaded")
        page.wait_for_function("() => !!window.g0LearningHarness")
        page.locator("#turn").click()
        when_interacted = page.evaluate("() => g0LearningHarness.read()")
        assert when_interacted["camera"] == [6, 5, 13] and not when_interacted["ui"]["index"]["done"], when_interacted
        page.locator("#search-entry").click()
        dlg = page.get_by_role("dialog", name="轻量学习")
        dlg.wait_for()
        page.wait_for_function("() => g0LearningHarness.read().ui.index.done", timeout=25000)
        timings["coldToIndexReadyMs"] = round((time.perf_counter() - t) * 1000, 2)
        read = lambda: page.evaluate("() => g0LearningHarness.read()")
        s = read()
        first_open = s["events"][0]["indexAtOpen"]
        assert first_open["done"] is False and first_open["records"] < 100000, first_open
        checks.append("Original entry and dialog both usable during partial index build")
        assert s["ui"]["index"]["records"] == 100000, s
        assert s["ui"]["index"]["mapped"] == 10000, s
        assert s["ui"]["index"]["indexOnly"] == 90000, s
        assert dlg.locator("li[data-knowledge-id]").count() == 12
        checks.append("100000 records; 10000 actual registry projections; 12 result DOM rows")

        input_field = dlg.get_by_label("按知识名、别名或 ID 搜索")
        t = time.perf_counter()
        input_field.fill("ＣＡＣＨＥ　ＳＥＴ　ＩＮＤＥＸ")
        r = dlg.locator("[data-knowledge-id=G0-IDX-000001]")
        r.wait_for()
        timings["warmAliasInputToVisibleMs"] = round((time.perf_counter() - t) * 1000, 2)
        assert r.get_by_text("缓存组索引", exact=True).is_visible()
        assert r.get_by_role("button", name="定位建筑 缓存组索引").count() == 0
        t = time.perf_counter()
        r.get_by_role("button", name="阅读 缓存组索引", exact=True).click()
        dlg.get_by_text("条目摘要", exact=True).wait_for()
        timings["warmReadToVisibleMs"] = round((time.perf_counter() - t) * 1000, 2)
        assert timings["warmReadToVisibleMs"] <= 1000, timings
        assert read()["ui"]["knowledgeId"] == "G0-IDX-000001"
        assert dlg.get_by_text("缓存组索引", exact=True).is_visible()
        page.keyboard.press("Escape")
        assert not dlg.is_visible()
        after = read()
        assert after["camera"] == [6, 5, 13] and after["history"] == ["universe","G0S:planet-1"]
        assert after["paused"] is False
        assert page.locator("#search-entry").evaluate("(n) => n === document.activeElement")
        checks.append("NFKC alias, direct read below 1s, Escape real adapter snapshot and focus restore")

        page.locator("#turn").click()
        page.locator("#today-entry").click()
        today = read()
        assert today["paused"] is True and today["camera"] == [8, 7, 15]
        assert len(today["ui"]["queue"]["today"]) == 10
        assert len(set(today["ui"]["queue"]["today"])) == 10
        t = time.perf_counter()
        dlg.get_by_role("button", name="开始今日复习", exact=True).click()
        dlg.get_by_text("先回忆", exact=True).wait_for()
        timings["todayToFirstPromptMs"] = round((time.perf_counter() - t) * 1000, 2)
        assert timings["todayToFirstPromptMs"] <= 1000, timings
        visited = []
        for i in range(10):
            s = read()
            assert s["ui"]["view"] == "review" and s["ui"]["queue"]["cursor"] == i, s
            visited.append(s["ui"]["knowledgeId"])
            dlg.get_by_role("button", name="查看参考内容", exact=True).click()
            dlg.get_by_role("heading", name="参考内容", exact=True).wait_for()
            dlg.get_by_role("button", name=("下一项" if i < 9 else "结束本次预览"), exact=True).click()
        assert visited == today["ui"]["queue"]["today"]
        dlg.get_by_role("heading",name="本次复习预览已结束").wait_for()
        dlg.get_by_role("button",name="关闭轻量学习").click()
        assert read()["camera"] == [8, 7, 15]
        assert read()["ui"]["persistentWrites"] == 0
        checks.append("10 consecutive authorized due tasks, duplicate goals collapsed; no mastery writes")

        page.locator("#index-entry").click()
        planet = dlg.locator("[data-g0-field=planet]")
        topic = dlg.locator("[data-g0-field=topic]")
        district = dlg.locator("[data-g0-field=district]")
        assert planet.input_value() == "G0S:planet-1"
        topic.select_option(index=1)
        district.select_option(index=1)
        assert 1 <= dlg.locator("li[data-knowledge-id]").count() <= 12
        page.evaluate("() => g0LearningHarness.poisonNextLocate()")
        first = dlg.locator("li[data-knowledge-id]").first
        target = first.get_attribute("data-knowledge-id")
        first.get_by_role("button",name="定位建筑",exact=False).click()
        dlg.get_by_text("暂时不能定位这栋建筑。你仍可阅读和复习。").wait_for()
        first = dlg.locator("li[data-knowledge-id]").first
        assert first.get_attribute("data-knowledge-id") == target
        first.get_by_role("button",name="定位建筑",exact=False).click()
        page.wait_for_function("() => g0LearningHarness.read().ui.located===1")
        s = read()
        assert s["history"][-1] == target
        assert s["events"][-1]["plot"]["x"] == s["camera"][0]
        assert not dlg.is_visible()
        checks.append("planet, topic and district facets; explicit location failure recovers panel; same registry ID to the adapter")

        page.set_viewport_size({"width": 390, "height": 844})
        page.locator("#search-entry").click()
        input_field.fill("TLB")
        dlg.locator("[data-knowledge-id=G0-IDX-000009]").wait_for()
        dims = page.evaluate("""() => {
         const e=document.querySelector('.g0l-shell'),s=document.querySelector('.g0l-surface');
         return {oneColumn:s.scrollWidth<=s.clientWidth+1,dialogInside:e.getBoundingClientRect().right<=innerWidth+1,width:innerWidth,height:innerHeight};}""")
        assert dims["oneColumn"] and dims["dialogInside"], dims
        if png:
            page.screenshot(path=str(png))
        dlg.get_by_role("button",name="关闭轻量学习").click()
        checks.append("390x844 layout without horizontal overflow")
        long_tasks = page.evaluate("() => g0LongTasks")
        receipts = [e for e in read()["events"] if e["type"] == "interaction"]
        assert {e["kind"] for e in receipts if e["phase"] == "committed" and e["trusted"]} == {"search", "read", "review-first", "review-step"}, receipts
        assert {e["id"] for e in receipts if e["phase"] == "start"} == {e["id"] for e in receipts if e["phase"] != "start"}, receipts
        counters = page.evaluate("() => g0InjectedCounters")
        assert counters == {"graphics": 0, "writes": 0}, counters
        assert not errors and not off_origin, (errors,off_origin)
        summary = {"fixture": "CPU/no-3D browser harness; mocked camera adapter only",
                   "browser": chrome.version, "checks": checks, "timings": timings, "narrowViewport": dims,
                   "reviewVisited": visited, "moduleRequests": len(requested), "externalRequests": off_origin,
                   "pageErrors": errors, "instrumented": counters, "finalIndex": read()["ui"]["index"],
                   "indexTiming": read()["ui"]["indexTiming"], "firstOpenIndex": first_open,
                   "originalControlIndex": when_interacted["ui"]["index"], "fixturePreparationMs": s["fixturePreparationMs"],
                   "trustedReceipts": [e for e in receipts if e["phase"] == "committed"],
                   "longTasks": {"count": len(long_tasks), "maxMs": max((t["duration"] for t in long_tasks), default=0), "raw": long_tasks}}
        chrome.close()
        if output:
            output.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--png", type=Path)
    a = parser.parse_args()
    run(a.output,a.png)
