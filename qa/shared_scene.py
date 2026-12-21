from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

bodies = [
    dict(id=str(i), name=name, x=x, y=y, color=color, kind="天体", parent="")
    for i, name, x, y, color in [
        (3, "光的折射", 25, 37, "#62c7ff"),
        (4, "三棱镜", 69, 27, "#e9ae78"),
        (5, "可见光谱", 72, 73, "#ec7962"),
    ]
]

def fixture(route):
    url = urlsplit(route.request.url)
    if url.netloc != "127.0.0.1:9062":
        return route.abort()
    if url.path == "/api/session":
        return route.fulfill(json=dict(workspace=dict(name="合成夹具", path="fixture"), token="test", bodies=bodies))
    if url.path.startswith("/api/"):
        return route.fulfill(status=503, json={})
    root = Path("frontend/dist").resolve()
    asset = (root / (url.path.strip("/") or "index.html")).resolve()
    if not asset.is_relative_to(root):
        return route.abort()
    route.fulfill(path=asset)

with sync_playwright() as pw, pw.chromium.launch(channel="chrome", args=["--enable-unsafe-swiftshader"]) as browser:
    print(browser.version)
    page = browser.new_page(reduced_motion="reduce", viewport=dict(width=1366, height=768))
    page.route("**/*", fixture)
    page.set_default_timeout(4000)
    page.goto("http://127.0.0.1:9062/")
    def snapshot(mode):
        items = page.locator(".planets li")
        expect(items).to_have_count(3)
        page.screenshot(path=f"frontend/dist/j06-{mode}.png")
        return items.evaluate_all("""nodes => nodes.map(li => [
          li.querySelector('button').id, li.style.left, li.style.top,
          li.querySelector('i').ariaLabel, getComputedStyle(li.querySelector('i')).background,
          li.querySelector('button').ariaPressed
        ])""")
    personal = snapshot("personal")
    page.get_by_role("button", name="管理", exact=True).click()
    page.get_by_text("体验演示宇宙", exact=True).click()
    assert snapshot("demo") == personal
    page.get_by_text("退出演示", exact=True).click()
    assert snapshot("return") == personal
    page.emulate_media(reduced_motion="no-preference")
    page.locator(".planets canvas").wait_for()
    print("J06 shared scene OK")
