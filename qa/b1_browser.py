"""B1/#86 Chrome acceptance through the real entry point. Temporary synthetic data only.

Build frontend/dist from this candidate first, then with Playwright installed run:
python -B -X utf8 qa/b1_browser.py --output <new evidence folder>
Run serially with other GPU jobs. This cannot substitute for creator G1 acceptance.
"""
import argparse
import _thread
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import socket
import sqlite3
import subprocess
import sys
import sysconfig
from threading import Event, Thread
from tempfile import TemporaryDirectory
from time import perf_counter, sleep
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "frontend" / "dist"
SIZE = {"width": 1366, "height": 768}
UNIVERSE = "B1 合成学习宇宙"
GALAXY, PLANET, SECOND, SATELLITE = "三棱镜实验星系", "光的折射", "可见光谱", "折射旁证卫星"
NOTE, MARKER = "折射知识验收记录", "合成资料：两种介质交界的折射规律。"
QUESTION = "如何解释两种介质交界发生折射？"
SCENE = "[data-testid=v2r-universe-scene]"
GPU_RESOURCE = re.compile(r"V2RUniverseScene|PlanetScene|webgpu|three\.module|\.(?:glb|gltf|ktx2|hdr|basis|wasm)$", re.I)
GPU_BINARY_MARKERS = (b"THREE.WebGLRenderer", b"WebGLRenderer: Error creating WebGL context", b"THREE.WebGPURenderer")

# Catch detached canvas probes, native successes, and actual draw calls.
# Only the dedicated capability-failure test changes any return values.
INSTRUMENT = r"""
(() => {
  const disabled = __DISABLED__;
  const log = {contexts: [], adapters: [], draws: 0, installed: []};
  Object.defineProperty(window, "__b1Graphics", {value: log});
  const wrap = (prototype, name, observe) => {
    if (!prototype) return;
    const d = Object.getOwnPropertyDescriptor(prototype, name);
    if (!d?.configurable || typeof d.value !== "function") return;
    const original = d.value;
    Object.defineProperty(prototype, name, {
      ...d, value: function(...args) { return observe.call(this, original, args); }
    });
    log.installed.push((prototype.constructor?.name || "?") + "." + name);
  };
  for (const proto of [globalThis.HTMLCanvasElement?.prototype, globalThis.OffscreenCanvas?.prototype]) {
    wrap(proto, "getContext", function(original, args) {
      if (!/^(?:webgl2|webgl|experimental-webgl|webgpu)$/.test(String(args[0]))) {
        return original.apply(this, args);
      }
      const event = {kind: String(args[0]), success: false};
      log.contexts.push(event);
      if (disabled) return null;
      const context = original.apply(this, args);
      event.success = !!context;
      return context;
    });
  }
  const gpu = globalThis.navigator?.gpu;
  if (gpu) {
    wrap(Object.getPrototypeOf(gpu), "requestAdapter", function(original, args) {
      const event = {success: false};
      log.adapters.push(event);
      if (disabled) return Promise.resolve(null);
      const result = original.apply(this, args);
      result.then(a => { event.success = !!a; }, () => {});
      return result;
    });
  }
  for (const proto of [globalThis.WebGLRenderingContext?.prototype, globalThis.WebGL2RenderingContext?.prototype]) {
    for (const name of ["drawArrays", "drawElements", "drawArraysInstanced", "drawElementsInstanced", "drawRangeElements"]) {
      wrap(proto, name, function(original, args) {
        const result = original.apply(this, args);
        log.draws++;
        return result;
      });
    }
  }
})();
"""

# Run unmodified production FastAPI on loopback; audit hook denies external
# DNS and network calls from the Python subprocess, with no model stubs.
SERVE = r"""
import ipaddress, os, sys
def audit(event, args):
    host = None
    if event == "socket.getaddrinfo":
        host = args[0]
    elif event in ("socket.connect", "socket.sendto") and isinstance(args[1], tuple):
        host = args[1][0]
    if isinstance(host, bytes):
        host = host.decode("ascii", errors="replace")
    if host in (None, "", "localhost"):
        return
    try:
        if ipaddress.ip_address(host).is_loopback:
            return
    except ValueError:
        pass
    print("B1_EXTERNAL_SOCKET_DENIED", file=sys.stderr, flush=True)
    raise PermissionError("B1 QA denies non-loopback sockets")
sys.addaudithook(audit)
import uvicorn
uvicorn.run("server:app", host="127.0.0.1", port=int(os.environ["COGNISPHERE_PORT"]),
            proxy_headers=False, access_log=False)
"""


def ok(response):
    assert response.ok, f"{response.status} for {urlsplit(response.url).path}"
    return response.json()


def spare_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@contextmanager
def server(root, port, attempt):
    home, volume = root / "settings", root / "volume"
    volume.mkdir(exist_ok=True)
    home.mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("COGNISPHERE_", "OPENAI_", "DEEPSEEK_"))}
    env.update(COGNISPHERE_HOME=str(home), COGNISPHERE_VOLUME=str(volume),
               COGNISPHERE_PORT=str(port), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    log_path = root / f"server-{attempt}.log"
    url = f"http://127.0.0.1:{port}"
    opener = build_opener(ProxyHandler({}))
    executable = sys.executable
    if os.name == "nt" and sys.prefix != sys.base_prefix:
        # Own the real Windows server PID, not a venv redirector.
        executable = sys._base_executable
        env["PYTHONPATH"] = sysconfig.get_path("purelib")
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    with log_path.open("wb") as log:
        proc = subprocess.Popen([executable, "-B", "-X", "utf8", "-c", SERVE],
                                cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                creationflags=creationflags)
        try:
            for _ in range(150):
                assert proc.poll() is None, "Isolated server exited"
                try:
                    with opener.open(url + "/api/session", timeout=.25) as response:
                        assert bool(json.load(response)["workspace"]) == (attempt > 1)
                    break
                except OSError:
                    sleep(.1)
            else:
                raise TimeoutError("Isolated server did not start")
            yield url, volume
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
            # Keep raw logs transient: backend exceptions can contain local paths.
            log.flush()
            assert "B1_EXTERNAL_SOCKET_DENIED" not in log_path.read_text("utf8", errors="replace")


def graphics(page):
    return page.evaluate("() => ({...window.__b1Graphics, canvases: document.querySelectorAll('canvas').length})")


def button(scope, label):
    return scope.get_by_role("button", name=label, exact=True)


def wb(page):
    return page.locator("[data-v2r-workbench]")


def scene(page):
    return page.locator(SCENE)


def elapsed(start):
    return round((perf_counter() - start) * 1000, 2)


class Evidence:
    def __init__(self, output, root):
        self.output, self.root, self.started = output, root, perf_counter()
        self.phase = "starting"
        self.timeline, self.network, self.external, self.errors = [], [], [], []

    def mark(self, step, **extras):
        self.phase = step
        self.timeline.append({"step": step, "elapsed_ms": elapsed(self.started), **extras})
        print(json.dumps(self.timeline[-1], ensure_ascii=False), flush=True)

    def clean(self, value):
        return value.replace(str(self.root), "[test directory]").replace(str(ROOT), "[candidate checkout]")

    def page(self, browser, url, *, disabled=False, mode="no-preference"):
        c = browser.new_context(viewport=SIZE, locale="zh-CN", timezone_id="UTC",
                                reduced_motion=mode, service_workers="block")
        c.add_init_script(INSTRUMENT.replace("__DISABLED__", "true" if disabled else "false"))
        own = urlsplit(url).netloc

        def restrict(route):
            target = urlsplit(route.request.url)
            if target.scheme != "http" or target.netloc != own:
                self.external.append({"step": self.phase, "host": target.hostname,
                                      "type": route.request.resource_type})
                route.abort("blockedbyclient")
            else:
                route.continue_()

        c.route("**/*", restrict)
        c.on("response", lambda r: self.network.append(dict(
            step=self.phase, method=r.request.method, path=urlsplit(r.url).path,
            status=r.status, type=r.request.resource_type)))
        p = c.new_page()
        p.set_default_timeout(9000)
        p.on("pageerror", lambda err: self.errors.append(
            {"step": self.phase, "error": self.clean(str(err))}))
        return c, p

    def shot(self, page, stem):
        # Mask any shown absolute test path to omit the OS user account name.
        path_text = page.get_by_text(re.compile(re.escape(str(self.root)), re.I))
        page.screenshot(path=self.output / f"{stem}.png", mask=[path_text],
                        mask_color="#182334", timeout=20000, animations="disabled")

    def save(self, report):
        report.update(timeline=self.timeline, external_attempts=self.external, page_errors=self.errors,
                      loopback_response_count=len(self.network))
        (self.output / "b1-result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf8")
        (self.output / "browser.log").write_text(
            "\n".join(json.dumps(row, ensure_ascii=False) for row in self.network) + "\n", "utf8")
        files = sorted(p for p in self.output.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
        (self.output / "SHA256SUMS.txt").write_text(
            "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in files), "utf8")


def light(page):
    expect(wb(page)).to_be_visible()
    expect(wb(page).get_by_role("heading", name="知识工作台", exact=True)).to_be_visible()
    expect(scene(page)).to_have_count(0)
    probe = graphics(page)
    assert "HTMLCanvasElement.getContext" in probe["installed"], probe
    assert not any(probe[k] for k in ("contexts", "adapters", "draws", "canvases")), probe
    resources = page.evaluate("performance.getEntriesByType('resource').map(r => new URL(r.name).pathname)")
    assert not [p for p in resources if GPU_RESOURCE.search(p)], resources
    for path in set(resources):
        if path.startswith("/assets/") and path.endswith(".js"):
            bundle = DIST / "assets" / Path(path).name
            if bundle.is_file():
                raw = bundle.read_bytes()
                assert not any(marker in raw for marker in GPU_BINARY_MARKERS), path
    return probe | {"resource_count": len(resources), "3d_resource_count": 0}



def state(page, url):
    data = ok(page.request.get(url + "/api/session"))
    return data["workspace"], data["bodies"]  # token intentionally omitted


def workspace_identity(page, url, volume):
    active, _ = state(page, url)
    path = Path(active["path"]).resolve(strict=True)
    assert active["name"] == UNIVERSE and path.is_relative_to(volume.resolve())
    return json.loads((path / "universe.json").read_text("utf8"))["id"], path


def named_workspace(page, evidence, url, volume):
    managed = page.locator('input[type="hidden"][name="path"]')

    def form():
        button(page, "创建工作区").click()
        page.get_by_label("主宇宙名称", exact=True).fill(UNIVERSE)
        expect(managed).not_to_have_value("", timeout=10000)
        path = Path(managed.input_value()).resolve()
        assert path.is_relative_to(volume.resolve()) and not path.exists()
        return path

    def submit():
        with page.expect_response(lambda r: r.request.method == "POST" and urlsplit(r.url).path == "/api/workspace") as response:
            button(page, "创建并进入").click()
        return response.value

    evidence.mark("workspace_nonempty_rejection")
    blocked = form()
    blocked.mkdir()
    (blocked / "nonempty-fixture.txt").write_text("B1 synthetic rejection sentinel", "utf8")
    assert submit().status == 409
    expect(page.get_by_role("alert")).to_contain_text("无法创建")
    assert state(page, url) == (None, []) and not (blocked / "universe.json").exists()
    evidence.shot(page, "01-rejected-workspace")
    button(page, "取消").click()

    evidence.mark("empty_personal_first_visit")
    good = form()
    assert good != blocked
    started = perf_counter()
    ok(submit())
    result = light(page)
    expect(wb(page).locator("[data-celestial-id]")).to_have_count(0)
    assert state(page, url)[1] == [] and ok(page.request.get(url + "/api/v1/notes")) == []
    evidence.mark("default_after_create", click_to_workbench_ms=elapsed(started), graphics=result)
    evidence.shot(page, "02-empty-workbench")
    return workspace_identity(page, url, volume)


def create(page, label, name, x, y, *, parent, evidence, url, interrupt=False):
    button(wb(page), label).click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_be_visible()
    field = dialog.get_by_label("名称", exact=True)
    field.fill(name)
    expect(dialog.get_by_role("combobox", name="上级", exact=True)).to_have_value(parent)
    dialog.get_by_role("spinbutton", name=re.compile(r"^横坐标")).fill(str(x))
    dialog.get_by_role("spinbutton", name=re.compile(r"^纵坐标")).fill(str(y))
    if interrupt:
        before = state(page, url)[1]
        route_url = re.compile(r"/api/bodies(?:\?|$)")
        requests = []

        def fail_one(route):
            if route.request.method == "PUT":
                requests.append("aborted")
                route.abort("failed")
            else:
                route.fallback()

        page.route(route_url, fail_one)
        try:
            button(dialog, "保存").click()
            expect(dialog.get_by_role("alert")).to_contain_text("保存失败")
            expect(field).to_have_value(name)
            assert requests == ["aborted"] and state(page, url)[1] == before
            evidence.shot(page, "04-interrupted-save")
            evidence.mark("failed_save_keeps_draft_and_storage")
        finally:
            page.unroute(route_url, fail_one)
    with page.expect_response(lambda r: r.request.method == "PUT" and urlsplit(r.url).path == "/api/bodies") as saved:
        button(dialog, "保存").click()
    [body] = [item for item in ok(saved.value) if item["name"] == name]
    expect(dialog).to_have_count(0)
    assert body["id"] and body["parent"] == parent and body["x"] == x and body["y"] == y
    return body


def select(page, body):
    item = wb(page).locator(f'[data-celestial-id="{body["id"]}"]')
    expect(item).to_have_accessible_name(body["name"])
    expect(page.get_by_role("dialog")).to_have_count(0)
    item.click()
    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(wb(page)).to_have_attribute("data-scope-id", body["id"])
    expect(wb(page).get_by_role("heading", name=body["name"], exact=True)).to_be_visible()


def seed_due_review(path, planet):
    # A synthetic dated fixture in the real review schema, not a performed
    # evaluation. The browser consumes the real queue and never calls a model.
    task = dict(scope=PLANET, body_id=planet, title="合成复习夹具", source="B1 QA",
                criteria=[dict(dimension="理解", standard="解释折射规律")])
    state = dict(revision=1, count=1, current=None, history=[
        dict(index=0, question=QUESTION, passed=True, mode="独立", score=4,
             at=(datetime.now(timezone.utc) - timedelta(days=3)).isoformat())])
    with sqlite3.connect(path / "database" / "cognisphere.db") as db:
        db.execute("CREATE TABLE IF NOT EXISTS cognitive_tasks (id TEXT PRIMARY KEY, snapshot TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS verification (task TEXT PRIMARY KEY, revision INTEGER, state TEXT)")
        db.execute("INSERT INTO cognitive_tasks VALUES (?,?)", ("b1-test-review", json.dumps(task)))
        db.execute("INSERT INTO verification VALUES (?,?,?)", ("b1-test-review", 1, json.dumps(state)))


def check_learning(page, evidence, url, path, planet_id):
    evidence.mark("direct_note_search_read_review")
    button(wb(page), "捕获想法").click()
    editor = page.get_by_role("dialog")
    editor.get_by_label("Markdown 原文").fill(NOTE + "\n\n" + MARKER)
    editor.get_by_label("来源", exact=True).fill("B1 合成来源")
    with page.expect_response(lambda r: r.request.method == "POST" and urlsplit(r.url).path == "/api/v1/capture") as saved:
        button(editor, "保存笔记").click()
    note = ok(saved.value)
    expect(editor.get_by_role("status")).to_contain_text("已保存")
    button(editor, "关闭").click()
    expect(editor).to_have_count(0)
    tools = page.get_by_role("complementary", name="工作台工具")
    if tools.is_visible():
        button(tools, "返回工作台").click()

    search = wb(page).get_by_role("searchbox", name="搜索知识、星系或天体")
    search.fill(NOTE)
    match = wb(page).locator(f'[data-note-id="{note["id"]}"]')
    expect(match).to_have_accessible_name(NOTE)
    began = perf_counter()
    match.click()
    expect(page.locator("[data-v2r-reader]")).to_contain_text(MARKER)
    evidence.mark("read_same_persisted_note", click_to_read_ms=elapsed(began), note_id=note["id"])
    assert note["id"] in {row["id"] for row in ok(page.request.get(url + "/api/v1/notes"))}
    evidence.shot(page, "05-direct-note")
    button(page.locator("[data-v2r-reader]"), "返回笔记列表").click()
    seed_due_review(path, planet_id)
    began = perf_counter()
    button(wb(page), "今日复习").click()
    reviews = page.locator("[data-v2r-reviews]")
    expect(reviews).to_contain_text(QUESTION)
    answer = reviews.get_by_label("复习回答", exact=True)
    expect(answer).to_be_visible()
    evidence.mark("synthetic_due_item_via_real_queue", click_to_prompt_loaded_ms=elapsed(began), graphics=light(page))
    answer.scroll_into_view_if_needed()
    evidence.shot(page, "06-offline-review")


def draw(page, parent, expected_ids):
    panel = scene(page)
    expect(panel).to_be_visible(timeout=25000)
    expect(panel).to_have_attribute("data-scope-id", parent)
    expect(panel).to_have_attribute("data-renderer", "webgl2", timeout=25000)
    canvas = panel.get_by_test_id("v2r-space-canvas")
    expect(canvas).to_be_visible()
    for identity in expected_ids:
        expect(canvas).to_have_attribute("data-rendered-ids", re.compile(re.escape(identity)), timeout=25000)
        expect(panel.locator(f'[data-body-id="{identity}"]')).to_be_visible()
    assert set(expected_ids) <= set(json.loads(canvas.get_attribute("data-rendered-ids")))
    probe = graphics(page)
    assert any(c["kind"] == "webgl2" and c["success"] for c in probe["contexts"]) and probe["draws"] > 0, probe
    return probe


def positions(page, expected_ids):
    rows = scene(page).locator("[data-body-id]").evaluate_all(
        """nodes => nodes.map(e => [e.dataset.bodyId, e.dataset.bodyX, e.dataset.bodyY,
                     e.dataset.sceneX, e.dataset.sceneY, e.dataset.sceneZ])""")
    subset = {key: values for key, *values in rows if key in expected_ids}
    assert set(subset) == set(expected_ids) and all(None not in v for v in subset.values()), rows
    return subset


def exit_scene(page, parent):
    button(page, "返回工作台").click()
    expect(scene(page)).to_have_count(0)
    expect(wb(page)).to_have_attribute("data-scope-id", parent)
    assert graphics(page)["canvases"] == 0
    before = graphics(page)["draws"]
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    assert graphics(page)["draws"] == before, "WebGL drew after return to workbench"
    expect(button(wb(page), "查看三维场景")).to_be_focused()



def workspace_digest(path):
    db_path = path / "database" / "cognisphere.db"
    with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
        sql = "\n".join(db.iterdump()).encode("utf8")
    note_files = sorted(
        (f.relative_to(path).as_posix(), sha256(f.read_bytes()).hexdigest())
        for f in (path / "knowledge").rglob("*.md"))
    return sha256(sql + json.dumps(note_files, ensure_ascii=False).encode("utf8")).hexdigest()


def check_scenes(page, evidence, url, path, sky):
    galaxy, first, second, satellite = sky
    expected_ids = [first["id"], second["id"]]
    page.reload(wait_until="domcontentloaded")
    light(page)
    select(page, galaxy)
    evidence.mark("personal_explicit_opt_in_3d")
    began = perf_counter()
    button(wb(page), "查看三维场景").click()
    probe = draw(page, galaxy["id"], expected_ids)
    coords = positions(page, expected_ids)
    assert {key: xyz[:2] for key, xyz in coords.items()} == {
        b["id"]: [str(b["x"]), str(b["y"])] for b in (first, second)}
    star = scene(page).locator('[data-role=management-star]')
    expect(star).to_have_count(1)
    expect(star).to_have_attribute("data-projection-id", f'management-star:{galaxy["id"]}')
    first_draw = elapsed(began)
    expect(scene(page)).to_have_attribute("data-asset-state", "loaded", timeout=25000)
    model_canvas = scene(page).get_by_test_id("v2r-space-canvas")
    approved_ids = [f'management-star:{galaxy["id"]}', *expected_ids]
    for identity in approved_ids:
        expect(model_canvas).to_have_attribute("data-drawn-asset-ids", re.compile(re.escape(identity)), timeout=25000)
    draw_buffer = model_canvas.evaluate("canvas => [canvas.width, canvas.height]")
    evidence.mark("real_webgl_personal", click_to_observed_first_draw_ms=first_draw,
                  submitted_approved_asset_ids=approved_ids, canvas_pixels=draw_buffer,
                  graphics=probe, coordinates=coords)
    evidence.shot(page, "07-personal-same-scene")
    assert star.bounding_box()["height"] >= 44
    star.click()
    details = page.get_by_test_id("v2r-management-details")
    expect(details).to_be_visible()
    expect(scene(page)).to_have_attribute("data-scope-id", galaxy["id"])
    expect(details.locator('[data-stat="planets"]')).to_have_text("2")
    expect(details.locator('[data-stat="moons"]')).to_have_text("1")
    details.scroll_into_view_if_needed()
    evidence.shot(page, "07b-derived-management-star")
    button(details, "收起管理详情").click()
    expect(details).to_have_count(0)
    assert state(page, url)[1] == sky, "Derived management star added a persisted body"
    evidence.mark("one_derived_management_star", planets=2, satellites=1, persisted_body_count=len(sky))
    scene(page).locator(f'[data-body-id="{first["id"]}"]').click()
    draw(page, first["id"], [first["id"], satellite["id"]])
    expect(page.get_by_role("dialog")).to_have_count(0)
    evidence.shot(page, "07a-planet-satellite")
    button(scene(page), "返回上一视角").click()
    draw(page, galaxy["id"], expected_ids)
    assert positions(page, expected_ids) == coords
    exit_scene(page, galaxy["id"])

    evidence.mark("open_management")
    # The existing backup panel asks for a directory proposal through a
    # non-mutating POST. Await that setup before checking demo traffic.
    location = page.expect_response(lambda r: r.request.method == "POST"
                                    and urlsplit(r.url).path == "/api/workspace/location")
    with location as proposal:
        button(wb(page), "管理").click()
    proposed = Path(ok(proposal.value)["path"]).resolve()
    assert proposed.is_relative_to(path.parent.resolve()) and not proposed.exists()
    compare = button(page.get_by_role("complementary", name="工作台工具"), "以当前结构预览")
    expect(compare).to_be_visible()
    evidence.mark("same_real_structure_in_read_only_demo")
    before = len(evidence.network)
    saved_bytes = workspace_digest(path)
    compare.click()
    galaxy_in_demo = scene(page).locator(f'[data-body-id="{galaxy["id"]}"]')
    expect(galaxy_in_demo).to_be_visible(timeout=25000)
    galaxy_in_demo.click()
    draw(page, galaxy["id"], expected_ids)
    assert positions(page, expected_ids) == coords
    expect(scene(page).locator('[data-role=management-star]')).to_have_count(1)
    expect(scene(page)).to_have_attribute("data-asset-state", "loaded", timeout=25000)
    for identity in approved_ids:
        expect(scene(page).get_by_test_id("v2r-space-canvas")).to_have_attribute(
            "data-drawn-asset-ids", re.compile(re.escape(identity)), timeout=25000)
    evidence.shot(page, "08-demo-same-scene")
    scene(page).locator(f'[data-body-id="{first["id"]}"]').click()
    draw(page, first["id"], [first["id"], satellite["id"]])
    button(scene(page), "返回上一视角").click()
    draw(page, galaxy["id"], expected_ids)
    assert positions(page, expected_ids) == coords
    button(page, "退出演示").click()
    expect(wb(page)).to_have_attribute("data-scope-id", galaxy["id"])
    tools = page.get_by_role("complementary", name="工作台工具")
    if tools.is_visible():
        button(tools, "返回工作台").click()

    evidence.mark("builtin_demo_isolation")
    button(wb(page), "体验演示宇宙").click()
    expect(button(page, "退出演示")).to_be_visible()
    expect(scene(page).locator('[data-body-id="demo-optics"]')).to_be_visible(timeout=25000)
    expect(scene(page).locator(f'[data-body-id="{first["id"]}"]')).to_have_count(0)
    expect(wb(page)).not_to_be_visible()
    evidence.shot(page, "09-builtin-demo")
    button(page, "退出演示").click()
    expect(wb(page)).to_be_visible()
    writes = [q for q in evidence.network[before:] if q["path"].startswith("/api/")
              and q["method"] in {"POST", "PUT", "DELETE", "PATCH"}]
    assert not writes, writes
    assert workspace_digest(path) == saved_bytes
    assert state(page, url)[1] == sky
    evidence.mark("isolation_verified", no_mutations=True, workspace_digest_unchanged=True)


def run(browser, root, evidence):
    port = spare_port()
    with server(root, port, 1) as (url, volume):
        context, page = evidence.page(browser, url)
        try:
            evidence.mark("offline_welcome")
            began = perf_counter()
            page.goto(url, wait_until="domcontentloaded")
            expect(button(page, "创建工作区")).to_be_visible()
            assert state(page, url) == (None, [])
            opening = graphics(page)
            assert not any(opening[k] for k in ("contexts", "adapters", "draws", "canvases")), opening
            evidence.mark("welcome_ready", navigation_to_create_ms=elapsed(began))
            uid, path = named_workspace(page, evidence, url, volume)
            kwargs = dict(evidence=evidence, url=url)
            galaxy = create(page, "新建星系", GALAXY, 33, 64, parent="", **kwargs)
            assert galaxy["kind"] == "星系"
            select(page, galaxy)
            evidence.shot(page, "03-first-galaxy-click")
            first = create(page, "新建行星", PLANET, 21, 37, parent=galaxy["id"], interrupt=True, **kwargs)
            second = create(page, "新建行星", SECOND, 69, 61, parent=galaxy["id"], **kwargs)
            select(page, first)
            satellite = create(page, "添加卫星", SATELLITE, 52, 48, parent=first["id"], **kwargs)
            select(page, satellite)
            assert first["kind"] == second["kind"] == satellite["kind"] == "天体"
            assert first["celestial"] == second["celestial"] == "行星" and satellite["celestial"] == "卫星"
            sky = [galaxy, first, second, satellite]
            assert state(page, url)[1] == sky
            evidence.mark("manual_hierarchy", bodies=sky)
            nav = wb(page).get_by_role("navigation", name="天体导航")
            button(nav, "返回上一级").click()
            button(nav, "返回上一级").click()
            expect(wb(page)).to_have_attribute("data-scope-id", galaxy["id"])
            manage_star = wb(page).locator(f'[data-management-star-id="management-star:{galaxy["id"]}"]')
            expect(manage_star).to_have_count(1)
            switch = button(manage_star, "管理恒星")
            before_star = workspace_digest(path)
            switch.click()
            details = wb(page).locator("[data-management-star-detail]")
            expect(details.locator("div").filter(has_text="直属行星").filter(has_not_text="卫星").locator("dd")).to_have_text("2")
            expect(details.locator("div").filter(has_text="直属行星的卫星").locator("dd")).to_have_text("1")
            expect(details).to_contain_text(GALAXY)
            evidence.shot(page, "03a-light-management-star")
            switch.click()
            expect(details).to_have_count(0)
            assert workspace_digest(path) == before_star
            evidence.mark("light_management_star_no_3d", graphics=light(page))
            check_learning(page, evidence, url, path, first["id"])
            assert state(page, url)[1] == sky
            check_scenes(page, evidence, url, path, sky)
        finally:
            context.close()

    with server(root, port, 2) as (url, volume):
        context, page = evidence.page(browser, url, mode="reduce")
        try:
            evidence.mark("restart_server_and_new_browser_context")
            began = perf_counter()
            page.goto(url, wait_until="domcontentloaded")
            clean = light(page)
            samples = [elapsed(began)]
            assert workspace_identity(page, url, volume)[0] == uid
            assert state(page, url)[1] == sky
            assert NOTE in ok(page.request.get(url + "/api/v1/notes"))[0]["body"]
            evidence.shot(page, "10-reopened-workbench")
            for _ in range(3):
                began = perf_counter()
                page.reload(wait_until="domcontentloaded")
                light(page)
                samples.append(elapsed(began))
            evidence.mark("restored_stable_ids", navigation_to_workbench_ms=samples, graphics=clean,
                          profile="reduced motion, HTTP cache disabled by Playwright routing")
            button(wb(page), "关闭工作区").click()
            button(page, "打开工作区").click()
            button(page, UNIVERSE).click()
            light(page)
            assert workspace_identity(page, url, volume)[0] == uid
            assert state(page, url)[1] == sky
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            light(page)
            evidence.shot(page, "10a-mobile-workbench")
            evidence.mark("manual_open_keeps_identity", mobile_viewport=[390, 844])
        finally:
            context.close()

        context, page = evidence.page(browser, url, disabled=True, mode="reduce")
        try:
            evidence.mark("webgl_unavailable_semantic_fallback")
            page.goto(url, wait_until="domcontentloaded")
            light(page)
            select(page, galaxy)
            button(wb(page), "查看三维场景").click()
            panel = scene(page)
            expect(panel).to_have_attribute("data-renderer", "unavailable", timeout=25000)
            for body in (first, second):
                expect(panel.locator(f'[data-body-id="{body["id"]}"]')).to_have_accessible_name(re.compile(re.escape(body["name"])))
            probe = graphics(page)
            assert probe["contexts"] and not any(g["success"] for g in probe["contexts"]) and probe["draws"] == 0
            evidence.shot(page, "11-no-webgl-same-scene")
            exit_scene(page, galaxy["id"])
            assert state(page, url)[1] == sky
        finally:
            context.close()
    assert not evidence.external, "Browser attempted external network"
    assert not evidence.errors, "Unhandled browser errors"
    assert not [q for q in evidence.network if q["method"] == "POST"
                and (q["path"].startswith("/api/chat") or q["path"].startswith("/api/v1/verify"))]


def provenance():
    entry = DIST / "index.html"
    if not entry.is_file():
        raise RuntimeError("Build this candidate's frontend/dist before testing")
    assets = [entry, *(DIST / "assets").glob("*.js"), *(DIST / "assets").glob("*.css"),
              *(DIST / "assets").glob("*.glb"), *(DIST / "assets").glob("*.gltf")]
    tracked = subprocess.check_output(
        ["git", "-c", "core.quotepath=false", "ls-files", "--cached", "--others", "--exclude-standard", "--",
         "frontend/src", "frontend/index.html", "frontend/package-lock.json", "server.py", "notes.py",
         "approval.py", "workspace_picker.py"],
        cwd=ROOT, encoding="utf8").splitlines()
    return dict(
        source_inputs_sha256={p: sha256((ROOT / p).read_bytes()).hexdigest()
                              for p in sorted(set(tracked)) if (ROOT / p).is_file()},
        source_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        production_source_uncommitted=bool(subprocess.check_output(
            ["git", "status", "--porcelain", "--", "frontend/src", "server.py", "workspace_picker.py"], cwd=ROOT)),
        dist_sha256={p.relative_to(DIST).as_posix(): sha256(p.read_bytes()).hexdigest() for p in sorted(assets)},
        system=platform.platform(), python=platform.python_version(),
        fixture="Temporary managed volume; locally synthetic contents (not Docker or real user data).",
        boundary="B1 only; not B2–B4/G1, full J05–J06, or model grading.",
        network_policy="Browser route allowlist plus backend Python audit hook; only production loopback.")


@contextmanager
def thermal_guard(enabled, report):
    if not enabled:
        yield
        return
    samples, stop, interrupted = [], Event(), Event()
    report["nvidia_samples"] = samples
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    started = perf_counter()

    def sample():
        values = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=temperature.gpu,utilization.gpu,memory.used",
             "--format=csv,noheader,nounits"], text=True, creationflags=flags, timeout=5)
        row = [tuple(map(int, line.split(","))) for line in values.strip().splitlines()]
        samples.append({"elapsed_ms": elapsed(started), "devices": row})
        return row

    assert all(temp < 70 and load < 40 for temp, load, _ in sample()), "NVIDIA preflight temperature or load too high"

    def watch():
        while not stop.wait(1.0):
            try:
                if all(temp < 78 for temp, _, _ in sample()):
                    continue
                report["thermal_stop"] = "NVIDIA reached the 78°C pre-stop threshold"
            except (OSError, subprocess.SubprocessError, ValueError):
                report["thermal_stop"] = "NVIDIA thermal monitoring failed"
            if not stop.is_set():
                interrupted.set()
                _thread.interrupt_main()
            return

    watcher = Thread(target=watch, daemon=True, name="b1-thermal-guard")
    watcher.start()
    try:
        yield
    except KeyboardInterrupt:
        if interrupted.is_set():
            raise RuntimeError(report["thermal_stop"]) from None
        raise
    finally:
        stop.set()
        watcher.join(timeout=6)
        report["nvidia_peak_c"] = max(t for s in samples for t, _, _ in s["devices"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, required=True, help="New evidence directory")
    ap.add_argument("--channel", default="chrome")
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--guard-nvidia", action="store_true", help="Abort at 78°C, require cool idle NVIDIA preflight")
    args = ap.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory(prefix="cognisphere-b1-") as tmp, sync_playwright() as p:
        root = Path(tmp)
        evidence = Evidence(out, root)
        result = {"status": "failed"}
        try:
            result.update(provenance())
            with thermal_guard(args.guard_nvidia, result):
                chrome = p.chromium.launch(channel=args.channel, headless=not args.headed,
                                           args=["--disable-background-networking", "--disable-sync", "--no-first-run"])
                result["runtime"] = dict(browser=chrome.version, channel=args.channel, headed=args.headed, viewport=SIZE)
                try:
                    cdp = chrome.new_browser_cdp_session()
                    gpu = cdp.send("SystemInfo.getInfo")["gpu"]
                    result["runtime"]["gpu_devices"] = [dict(vendor=d.get("vendorString"), device=d.get("deviceString"),
                                                               driver=d.get("driverVersion")) for d in gpu["devices"]]
                    result["runtime"]["gl_renderer"] = (gpu.get("auxAttributes") or {}).get("glRenderer")
                    cdp.detach()
                    run(chrome, root, evidence)
                finally:
                    chrome.close()
            result["status"] = "passed"
        except Exception as failure:
            result["failure"] = dict(step=evidence.phase, kind=type(failure).__name__,
                                     message=evidence.clean(str(failure)))
            raise
        finally:
            evidence.save(result)


if __name__ == "__main__":
    main()

