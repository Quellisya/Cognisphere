"""After npm run build, exercise personal navigation against synthetic HTTP responses."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from playwright.sync_api import sync_playwright, expect


def exercise(page):
    bodies = [dict(id=str(i), parent=str(i-1) if i else "", name=name,
                   x=25+i*25, y=40, color="#88ccff", kind="星系" if i < 2 else "天体")
              for i, name in enumerate(["人工智能", "学习", "注意"])]

    bodies.append(dict(bodies[0], id="3", x=70, name="数学"))

    def respond(route):
        if "/session?" in route.request.url:
            route.fulfill(json=dict(token="fixture", workspace=dict(name="测试", path="fixture"), bodies=bodies))
        elif route.request.method == "PUT" and "/bodies?" in route.request.url:
            route.fulfill(json=route.request.post_data_json)
        else:
            route.fulfill(status=404)

    page.set_default_timeout(2500)
    page.route("**/api/**", respond)
    page.goto("http://127.0.0.1:9063")
    button = lambda name: page.get_by_role("button", name=name, exact=True)
    sky = page.get_by_role("group", name="全景")
    expect(button("数学")).to_be_visible()
    page.mouse.move(500, 400)
    page.mouse.down()
    page.mouse.move(530, 420)
    page.mouse.up()
    page.mouse.wheel(0, -100)
    expect(sky).not_to_have_css("transform", "matrix(1, 0, 0, 1, 0, 0)")
    expect(sky).not_to_have_css("transform", "matrix(1, 0, 0, 1, 30, 20)")
    original = sky.get_attribute("style")
    button("人工智能").click()
    expect(page.locator("dialog[open]")).to_have_count(0)
    button("管理").click()
    page.keyboard.press("Escape")
    expect(button("学习")).to_be_visible()
    button("学习").tap()
    button("注意").press("Enter")
    button("更多").click()
    button("编辑外观").click()
    page.keyboard.press("Escape")
    expect(button("注意")).to_be_focused()
    button("更多").click()
    button("编辑外观").click()
    page.get_by_label("名称", exact=True).fill("注意力")
    button("保存").click()
    expect(button("注意力")).to_be_focused()
    page.keyboard.press("Escape")
    expect(button("学习")).to_be_focused()
    button("返回全景").click()
    expect(button("人工智能")).to_be_focused()
    expect(sky).to_have_attribute("style", original)
    button("数学").press("Enter")
    expect(page.get_by_text("空星系", exact=True)).to_be_visible()
    button("返回上一级").click()
    expect(button("数学")).to_be_focused()


with ThreadingHTTPServer(("127.0.0.1", 9063), partial(SimpleHTTPRequestHandler, directory="frontend/dist")) as server:
    Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        try:
            exercise(browser.new_page(has_touch=True, reduced_motion="reduce"))
        except Exception as error:
            print(str(error), flush=True)
            raise
        print("PASS", flush=True)
        browser.close()
    server.shutdown()
