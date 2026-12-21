"""Isolated browser acceptance and scale evidence for #56, using synthetic data only."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import platform
import socket
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, sleep
from urllib.parse import urlsplit
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:8765"


@contextmanager
def service(home):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{probe.getsockname()[1]}"
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "server:app", "--host", "127.0.0.1",
         "--port", urlsplit(url).netloc.split(":")[1], "--no-proxy-headers"],
        cwd=ROOT, env=os.environ | {"COGNISPHERE_HOME": str(home)},
    )
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError("Fixture server exited")
            try:
                with urlopen(url + "/api/session", timeout=.25) as response:
                    assert json.load(response)["workspace"] is None
                break
            except OSError:
                sleep(.1)
        else:
            raise TimeoutError("Fixture server did not start")
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=15)


def isolated_context(browser, url, blocked, viewport):
    context = browser.new_context(viewport={"width": viewport[0], "height": viewport[1]},
                                  reduced_motion="reduce", service_workers="block")
    def route_request(route):
        target = route.request.url
        if not target.startswith(url + "/"):
            blocked.append(urlsplit(target).netloc)
            route.abort()
        elif target.startswith(url + "/api/") and route.request.method != "GET":
            # Adapt the host's production fixed origin, not authorization or results.
            route.fulfill(response=route.fetch(headers=route.request.headers | {"origin": ORIGIN}))
        else:
            route.continue_()
    context.route("**/*", route_request)
    return context


def bodies(count):
    return [dict(id=f"fixture-{index}", name=f"Fixture {index}",
                 kind="星系" if index == 0 else "天体",
                 parent="" if index == 0 else f"fixture-{(index-1)//10}",
                 x=index % 99, y=(index*13) % 99, color="#88ccff")
            for index in range(count)]


def run(out, channel, quick):
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    measurements, blocked, page_errors = [], [], []
    with TemporaryDirectory(prefix="cognisphere-56-") as tmp, sync_playwright() as pw:
        root = Path(tmp)
        browser = pw.chromium.launch(channel=channel)
        with service(root / "home-a") as url:
            context = isolated_context(browser, url, blocked, (1366, 768))
            page = context.new_page()
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.goto(url)
            page.get_by_text("创建工作区", exact=True).click()
            page.get_by_label("主宇宙名称").fill("Acceptance fixture")
            page.get_by_label("本地目录").fill(str(root / "source"))
            page.get_by_text("创建并进入", exact=True).click()
            expect(page.get_by_role("heading", name="Acceptance fixture")).to_be_visible()
            for count in ((100,) if quick else (100, 1000, 10000)):
                session = page.request.get(url + "/api/session").json()
                headers = {"X-Session": session["token"], "Origin": ORIGIN}
                fixture = bodies(count)
                start = perf_counter()
                response = page.request.put(url + "/api/bodies",
                                            params={"path": str(root / "source")},
                                            headers=headers, data=fixture)
                assert response.ok, (count, response.status, response.text()[:500])
                assert len(response.json()) == count
                save_ms = round((perf_counter()-start)*1000, 1)
                print(json.dumps({"nodes": count, "save_and_decode_ms": save_ms}), flush=True)
                samples, api_samples, post_api_samples = [], [], []
                for _ in range(3):
                    start = perf_counter()
                    page.reload(wait_until="domcontentloaded", timeout=90000)
                    expect(page.locator(".celestial")).to_have_count(min(count, 200), timeout=90000)
                    samples.append(round((perf_counter()-start)*1000, 1))
                    timing = page.evaluate("""() => {
                        const api = performance.getEntriesByType("resource").find(
                            entry => new URL(entry.name).pathname === "/api/session");
                        return api ? [api.duration, performance.now() - api.responseEnd] : null;
                    }""")
                    assert timing and all(value >= 0 for value in timing), (count, timing)
                    api_samples.append(round(timing[0], 1))
                    post_api_samples.append(round(timing[1], 1))
                if count > 200:
                    page.get_by_label("搜索知识").fill(f"Fixture {count-1}")
                    page.get_by_text(f"定位 · Fixture {count-1}", exact=True).click()
                    expect(page.locator(f"#body-fixture-{count-1}")).to_be_focused()
                    expect(page.get_by_label("编辑星图").locator(f'option[value="fixture-{count-1}"]')).to_have_count(1)
                    page.get_by_label("搜索知识").fill("")
                measurements.append({"nodes": count, "save_and_decode_ms": save_ms,
                                     "reload_to_sky_ms": samples,
                                     "api_session_response_ms": api_samples,
                                     "session_response_to_probe_ms": post_api_samples,
                                     "reload_median_ms": statistics.median(samples)})
                print(json.dumps(measurements[-1]), flush=True)
            for width, height in ((960, 620), (1366, 768), (1920, 1080)):
                page.set_viewport_size({"width": width, "height": height})
                page.screenshot(path=out / f"fixture-{width}x{height}.png", timeout=90000)
            page.get_by_text("体验演示宇宙", exact=True).click()
            expect(page.get_by_role("heading", name="演示宇宙")).to_be_visible()
            expect(page.locator(".celestial")).to_have_count(0)
            page.get_by_text("退出演示", exact=True).click()
            expect(page.locator(f"#body-fixture-{count-1}")).to_have_count(1)
            # Reject the same mutation without a legitimate session token.
            denied = page.request.put(url + "/api/bodies",
                                      params={"path": str(root / "source")},
                                      headers=headers | {"X-Session": "wrong-fixture-token"}, data=[])
            assert denied.status == 403
            page.get_by_text("备份与迁移", exact=True).click()
            page.evaluate("window.showSaveFilePicker = undefined")
            with page.expect_download(timeout=90000) as saved:
                page.get_by_role("button", name="导出工作区备份").click()
            package = root / "download.zip"
            saved.value.save_as(package)
            assert package.stat().st_size > 0
            context.close()
        with service(root / "home-b") as url:
            context = isolated_context(browser, url, blocked, (1366, 768))
            page = context.new_page()
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.goto(url)
            page.get_by_text("备份与迁移", exact=True).click()
            page.get_by_label("备份文件").set_input_files(package)
            page.get_by_label("新工作区绝对路径").fill(str(root / "restored"))
            page.get_by_role("button", name="恢复并打开新工作区").click()
            expect(page.get_by_role("heading", name="Acceptance fixture")).to_be_visible(timeout=90000)
            restored = page.request.get(url + "/api/session").json()
            assert restored["workspace"]["path"] == str(root / "restored")
            assert {item["id"] for item in restored["bodies"]} == {item["id"] for item in fixture}
            context.close()
        report = {"revision": revision,
                  "python": platform.python_version(), "os": platform.platform(),
                  "browser": browser.version, "measurements": measurements,
                  "blocked_network_hosts": blocked, "page_errors": page_errors,
                  "restore": "passed (synthetic IDs in independent settings directory)"}
        (out / "scale.json").write_text(json.dumps(report, indent=2), encoding="utf8")
        browser.close()
    assert not blocked, f"Unexpected external browser requests: {blocked}"
    assert not page_errors, f"Browser exceptions: {page_errors}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--channel", default="chrome")
    parser.add_argument("--quick", action="store_true", help="Run the clean install workflow at 100 nodes")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    run(args.output.resolve(), args.channel, args.quick)
