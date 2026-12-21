"""Run from the repository root after building frontend. All requests intercepted."""
from pathlib import Path
from playwright.sync_api import sync_playwright


def fixture(route):
    path = route.request.url.split("9068/")[-1]
    if path.startswith("api/session"):
        route.fulfill(json={"workspace": {"name": "Fixture", "path": "one"}, "token": "fixture"})
    elif path.startswith("api/"):
        route.fulfill(status=404)
    elif path.startswith("assets/") or not path:
        route.fulfill(path=Path("frontend/dist") / (path or "index.html"))
    else:
        route.abort()


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge")
    for width, height in [(1366, 768), (390, 844)]:
        page = browser.new_page(viewport={"width": width, "height": height})
        page.set_default_timeout(3000)
        page.route("**/*", fixture)
        page.goto("http://127.0.0.1:9068/")
        page.get_by_text("AI 向导", exact=True).click()
        entry = page.get_by_role("textbox", name="消息")
        entry.fill("Attention")
        page.get_by_text("收起向导").click()
        page.get_by_text("AI 向导", exact=True).click()
        assert entry.input_value() == "Attention"
        box = entry.bounding_box()
        assert box["y"] + box["height"] <= height
        drawer = page.locator(".workspace-tools")
        assert drawer.evaluate("e=>e.scrollWidth<=e.clientWidth")
        if width == 390:
            assert drawer.bounding_box()["width"] == width
        print(browser.version, width, height, box)
        page.close()
    browser.close()
