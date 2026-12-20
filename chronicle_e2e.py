"""Chrome acceptance: real loopback server, disposable workspace; run after frontend build."""
import csv, json, os, sqlite3, subprocess, sys, time
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright, expect

with TemporaryDirectory(dir=Path.cwd()) as tmp, sync_playwright() as driver:
    root=Path(tmp)
    workspace=root/"workspace"
    port="8951"
    script=root/"server.py"
    script.write_text(Path("server.py").read_text("utf8").replace("8765",port).replace("Path(__file__).parent","Path.cwd()"),"utf8")
    browser=driver.chromium.launch(channel="chrome",downloads_path=root/"downloads")
    page=browser.new_page(timezone_id="UTC",accept_downloads=True)
    page.set_default_timeout(6000)
    proc=subprocess.Popen([sys.executable,str(script)],env=dict(os.environ,PYTHONPATH=os.pathsep.join(filter(None, [str(Path.cwd()), os.getenv("PYTHONPATH")])),COGNISPHERE_HOME=tmp))
    try:
        for _ in range(100):
            assert proc.poll() is None
            try:
                page.goto("http://127.0.0.1:"+port)
                break
            except Exception:
                time.sleep(.15)
        button=lambda s:page.get_by_role("button",name=s,exact=True)
        button("创建工作区").click()
        page.get_by_label("主宇宙名称").fill("编年验收")
        page.get_by_label("本地目录").fill(str(workspace))
        button("创建并进入").click()
        button("新建星系").click()
        page.get_by_label("名称",exact=True).fill("星云甲")
        button("保存").click()
        button("星云甲").click()
        page.get_by_label("名称",exact=True).fill("星云乙")
        button("保存").click()
        expect(button("星云乙")).to_be_visible()
        # Seed one past mastery event to exercise actual settlement without waiting a week.
        with sqlite3.connect(workspace/"database"/"cognisphere.db") as db:
            at=(datetime.now(timezone.utc)-timedelta(days=10)).isoformat()
            db.execute("CREATE TABLE IF NOT EXISTS contributions (id TEXT PRIMARY KEY,event TEXT)")
            db.execute("INSERT INTO contributions VALUES (?,?)",("fixture",json.dumps(dict(
                kind="M",name="核验例",at=at,raw=4,base=4,quality=1,growth=1,detail="例",dimensions=["理解"]))))
        db.close()
        page.reload()
        button("认知核心").click()
        expect(page.get_by_text("当前状态：1 个星图对象 · 已记录新增：1 个")).to_be_visible()
        button("新增天体结构 · 星云甲").click()
        expect(page.get_by_role("article")).to_contain_text("星云甲")
        button("定位当前对象 · 星云乙").click()
        expect(button("星云乙")).to_be_focused()
        button("认知核心").click()
        button("掌握突破 · 核验例").click()
        expect(page.get_by_role("article")).to_contain_text("理解")
        for mode in ["月","年"]:
            page.get_by_label("周期报告").select_option(mode)
            expect(page.get_by_text("本期新增 1.75 DP",exact=False).first).to_be_visible()
        summary=page.locator("summary").filter(has_text="修订 1").filter(has_text="1.75")
        summary.click()
        downloads={}
        from picker_browser import pick_file
        week=summary.inner_text().split(" 起")[0].split()[-1]
        for label,fmt in [("JSON","json"),("CSV","csv"),("Markdown","md")]:
            action=summary.locator("..").get_by_role("button",name=label,exact=True)
            name=f"weekly-{week}-r1.{fmt}"
            native=pick_file(page,action,name)
            with page.expect_download() as saved:
                action.click()
            response=page.request.get(f"http://127.0.0.1:{port}/api/v1/weekly/{week}/1/{fmt}")
            assert response.ok and name in response.headers["content-disposition"]
            assert saved.value.suggested_filename == name
            assert native == response.body() == saved.value.path().read_bytes()
            downloads[label]=response.text()
        summary.locator("..").get_by_text("查看或复制导出原文",exact=True).click()
        button("CSV 原文").click()
        expect(page.get_by_label("可复制的报告原文")).to_have_value(downloads["CSV"].replace("\r\n","\n"))
        snapshot=json.loads(downloads["JSON"])
        row=next(csv.DictReader(StringIO(downloads["CSV"])))
        assert snapshot["revision"]==1 and snapshot["dp"]==float(row["dp"])==1.75
        assert "fixture" in downloads["Markdown"] and "1.75" in downloads["Markdown"]
        print("PASS: change replay, rename navigation, breakthrough, month/year, three download actions and payloads")
    finally:
        browser.close()
        proc.terminate()
        proc.wait()
