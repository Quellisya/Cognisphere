"""Disposable Chrome smoke; use a private backend port and the app's canonical browser origin."""
import json,os,socket,subprocess,sys,time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from playwright.sync_api import sync_playwright,expect

def smoke():
    with TemporaryDirectory() as tmp,sync_playwright() as pw:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        base="http://127.0.0.1:"+str(port)
        server=subprocess.Popen([sys.executable,"-m","uvicorn","server:app","--host","127.0.0.1","--port",str(port)],
            env=dict(os.environ,COGNISPHERE_HOME=tmp))
        try:
            for _ in range(120):
                try:
                    with urlopen(base+"/api/session",timeout=1): break
                except OSError:time.sleep(.1)
            browser=pw.chromium.launch(channel=os.environ.get("COG_BROWSER","chrome"))
            page=browser.new_page(accept_downloads=True)
            page.route("http://127.0.0.1:8765/**",lambda r:r.fulfill(response=r.fetch(url=base+r.request.url.split(":8765",1)[1])))
            page.goto("http://127.0.0.1:8765")
            btn=lambda name:page.get_by_role("button",name=name,exact=True)
            def create(name):
                btn("创建工作区").click()
                page.get_by_label("主宇宙名称").fill(name)
                page.get_by_label("本地目录").fill(str(Path(tmp)/name))
                btn("创建并进入").click()
                expect(page.get_by_role("heading",name=name,exact=True)).to_be_visible()
            create("SyntheticSender")
            # Seed only disposable fixture data, via the same sky API the editor uses.
            sky=[dict(id=i,name=n,kind="星系" if not parent else "天体",parent=parent,x=20,y=30,color="#de99ff")
                 for i,n,parent in [("SENDER_A","Alpha",""),("SENDER_B","Beta","SENDER_A"),("SENDER_C","Gamma","")]]
            sky.extend(dict(sky[2],id=f"extra-{i}",name=f"Extra {i}") for i in range(999))
            status=page.evaluate("""async ([path,bodies])=>{const s=await(await fetch('/api/session')).json();
                return (await fetch('/api/bodies?path='+encodeURIComponent(path),{method:'PUT',headers:{'Content-Type':'application/json','X-Session':s.token},body:JSON.stringify(bodies)})).status}""",
                [str(Path(tmp)/"SyntheticSender"),sky])
            assert status==200
            root=Path(tmp)/"SyntheticSender"
            (root/"knowledge"/"private.md").write_text("PRIVATE_NOTE_MARKER",encoding="utf8")
            (root/"attachments"/"private.txt").write_text("SENSITIVE_ATTACHMENT_MARKER",encoding="utf8")
            import sqlite3
            from contextlib import closing
            with closing(sqlite3.connect(root/"database"/"cognisphere.db")) as db:
                db.execute("CREATE TABLE synthetic_private(api_key, chat, score, growth)")
                db.execute("INSERT INTO synthetic_private VALUES ('KEY_MARKER','CHAT_MARKER','SCORE_MARKER','GROWTH_MARKER')")
                db.commit()
            def sky_history():
                changes=page.evaluate("async()=> (await(await fetch('/api/v1/chronicle')).json())")
                return sorted(row["object_id"] for row in changes if row["kind"]=="sky")
            assert sky_history()==sorted(body["id"] for body in sky)
            page.reload()
            trigger=btn("公开模板")
            expect(trigger).to_be_visible()
            trigger.focus();page.keyboard.press("Enter")
            choice=page.get_by_label("Extra 998",exact=True)
            expect(choice).to_be_enabled()
            choice.focus();page.keyboard.press("Space");expect(choice).to_be_checked()
            page.keyboard.press("Escape");expect(trigger).to_be_focused()
            expect(page.locator('dialog[aria-label="公开模板"] input[type=checkbox]')).to_have_count(0)
            trigger.press("Enter");expect(choice).not_to_be_checked()
            page.keyboard.press("Escape");expect(trigger).to_be_focused()
            btn("公开模板").click()
            page.get_by_label("Alpha",exact=True).check();page.get_by_label("Gamma",exact=True).check()
            page.get_by_label("包含星图外观").check()
            page.get_by_text("选择公开资源和路线",exact=True).click()
            page.get_by_label("归属或起点").select_option("SENDER_A")
            page.get_by_label("公开资源编号").fill("ISBN:9780262033848");btn("加入公开书目").click()
            page.get_by_label("路线终点").select_option("SENDER_B");btn("加入路线").click()
            btn("预览公开内容").click()
            from picker_browser import pick_file
            native = pick_file(page, btn("下载公开模板"), "cognisphere-public.json")
            with page.expect_download() as dl:btn("下载公开模板").click()
            out=Path(tmp)/"template.json";dl.value.save_as(out);raw=out.read_text("utf8");p=json.loads(raw)
            assert native == out.read_bytes()
            assert all(s not in raw for s in ("MARKER","SENDER_","SyntheticSender","private.md","private.txt"))
            assert len(p["nodes"])==3 and len(p["resources"])==len(p["routes"])==1
            btn("关闭模板").click();create("SyntheticReceiver")
            def credits(): return page.evaluate("async()=>await(await fetch('/api/v1/contributions')).json()")
            before=credits()
            def prepare():
                btn("公开模板").click();btn("导入模板").click()
                page.get_by_label("模板文件").set_input_files(str(out))
                page.get_by_label("Alpha",exact=True).check();btn("检查重复项").click()
            prepare();expect(page.get_by_text("新增 2",exact=False)).to_be_visible()
            btn("确认导入分支").click();expect(page.get_by_role("dialog",name="公开模板")).not_to_be_visible()
            bodies=page.evaluate("async()=> (await(await fetch('/api/session')).json()).bodies")
            assert [b["name"] for b in bodies]==["Alpha","Beta"] and bodies[1]["parent"]==bodies[0]["id"]
            assert sky_history()==sorted(body["id"] for body in bodies)
            assert bodies[0]["color"]=="#de99ff" and credits()==before
            prepare();expect(page.get_by_text("重复 2",exact=False)).to_be_visible()
            btn("制作模板").click();page.get_by_text("选择公开资源和路线",exact=True).click() if not page.get_by_label("公开资源编号").is_visible() else None
            expect(btn("选择 Alpha：ISBN:9780262033848")).to_be_visible();expect(btn("选择 Alpha → Beta")).to_be_visible()
            browser.close()
            print("PASS: redacted download, selected branch import, public resources/routes/style, duplicate preview after reload")
        finally:
            server.terminate();server.wait()
if __name__=="__main__":smoke()
