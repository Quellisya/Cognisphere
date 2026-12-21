from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from urllib.parse import urlsplit

def fixture(route):
    path = urlsplit(route.request.url).path
    if urlsplit(route.request.url).netloc != '127.0.0.1:9066':
        return route.abort()
    if path == '/api/session':
        route.fulfill(json=dict(workspace=dict(name="我的知识宇宙",path="fixture"),token="test",bodies=[]))
    elif path.startswith('/api/'):
        route.fulfill(status=503,json={})
    else:
        root = Path('frontend/dist').resolve()
        asset = (root / (path.strip('/') or 'index.html')).resolve()
        if not asset.is_relative_to(root):
            return route.abort()
        route.fulfill(path=asset)

with sync_playwright() as pw, pw.chromium.launch(channel='chrome') as browser:
    print(browser.version)
    page=browser.new_page(reduced_motion='reduce')
    page.route("**/*",fixture)
    page.set_default_timeout(2600)
    def button(name):
        return page.get_by_role("button",name=name,exact=True)
    for w,h in [(1366,768),(1920,1080),(960,620),(390,844)]:
        page.set_viewport_size(dict(width=w,height=h))
        page.goto("http://127.0.0.1:9066/")
        create=button("和向导创建第一个星系")
        expect(create).to_be_visible()
        page.screenshot(path=f"frontend/dist/sky-{w}.png")
        create.click()
        expect(button("收起向导")).to_be_focused()
        page.keyboard.press("Escape")
        expect(create).to_be_focused()
        button("管理").click()
        expect(button("返回星图")).to_be_focused()
        search=page.get_by_role("searchbox",name="搜索知识")
        search.fill("注意力")
        button("新建星系").click()
        page.get_by_label("名称",exact=True).fill("合成测试")
        button("取消").click()
        expect(search).to_have_value("注意力")
        button("体验演示宇宙").scroll_into_view_if_needed()
        page.keyboard.press("Escape")
        expect(button("管理")).to_be_focused()
        button("管理").click()
        expect(search).to_have_value("注意力")
        button("返回星图").click()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth && document.documentElement.scrollHeight<=innerHeight")
        print(w,h,"OK")
