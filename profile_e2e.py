"""Run after frontend build: python profile_e2e.py (local Chrome, no provider)."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os, subprocess, sys, time, sqlite3, json
from playwright.sync_api import sync_playwright, expect

with TemporaryDirectory(dir=Path.cwd()) as tmp, sync_playwright() as driver:
    root = Path(tmp)
    script = root / "server.py"
    script.write_text(Path("server.py").read_text("utf8").replace("8765","8950").replace("Path(__file__).parent","Path.cwd()"), encoding="utf8")
    proc = subprocess.Popen([sys.executable, str(script)], env=dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, (str(Path.cwd()), os.getenv('PYTHONPATH')))), COGNISPHERE_HOME=tmp))
    try:
        browser = driver.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.set_default_timeout(3500)
        for _ in range(80):
            try:
                page.goto("http://127.0.0.1:8950", wait_until="networkidle")
                break
            except Exception:
                assert proc.poll() is None
                time.sleep(.1)
        page.get_by_text("创建工作区").click()
        page.get_by_label("主宇宙名称").fill("画像验收")
        page.get_by_label("本地目录").fill(str(root / "sky"))
        page.get_by_text("创建并进入").click()
        expect(page.get_by_role("heading", name="画像验收")).to_be_visible()
        day = "2026-01-05T12:00:00+00:00"
        with sqlite3.connect(root / "sky/database/cognisphere.db") as db:
            db.execute("CREATE TABLE IF NOT EXISTS contributions (id TEXT PRIMARY KEY,event TEXT)")
            for kind, dims in [("E", []), ("M", ["理解","应用","迁移"]), ("R", [])]:
                event = dict(kind=kind, dimensions=dims, name="轨道推演", at=day, raw=1, detail="已验证的来源", base=1, quality=1, growth=1)
                db.execute("INSERT INTO contributions VALUES (?,?)", (kind+"-fixture", json.dumps(event)))
        db.close()
        for replay in range(2):
            page.get_by_role("button", name="打开中心天体画像").click()
            profile = page.get_by_role("region",name="六维认知画像")
            for dimension, source in zip(["广度","理解","实践","迁移","稳定","持续"],"EMMMRE"):
                row = profile.locator("details").filter(has=page.locator("summary",has_text=dimension))
                row.locator("summary").click()
                expect(row).to_contain_text(source+"-fixture")
            history = page.get_by_role("region",name="成就历史")
            expect(history.locator("li")).to_have_count(3)
            hide = page.get_by_label("隐藏称号")
            if not replay:
                hide.check()
            expect(hide).to_be_checked()
            expect(history).to_be_visible()
            page.reload()
        print("PASS: central body, all six dimensions, durable history, hidden titles and no replay duplicates")
    finally:
        proc.terminate()
        proc.wait()
