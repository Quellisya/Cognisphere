"""Chrome-driven disposable backup and fresh-environment restore, no real workspace."""
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    root=Path(tmp)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1",0))
        port=probe.getsockname()[1]
    url=f"http://127.0.0.1:{port}"
    browser=pw.chromium.launch(channel="chrome")
    def launch(home):
        proc=subprocess.Popen([sys.executable,"-m","uvicorn","server:app","--host","127.0.0.1","--port",str(port)],
                              env=os.environ|{"COGNISPHERE_HOME":str(root/home)})
        for _ in range(100):
            if proc.poll() is not None: raise RuntimeError("fixture server exited")
            try:
                with urlopen(url+"/api/session",timeout=.3): return proc
            except OSError: time.sleep(.1)
        proc.terminate();proc.wait();raise RuntimeError("startup timeout")
    def page_for():
        page=browser.new_page()
        # Test-only adapter for the application's fixed native origin on a random isolated port.
        page.route(url+"/api/**",lambda route: route.fulfill(response=route.fetch(headers=route.request.headers|{"origin":"http://127.0.0.1:8765"})))
        page.goto(url)
        return page
    package=root/"download.zip"
    proc=launch("settings-a")
    try:
        page=page_for()
        result=page.evaluate("""async path=>{
          const s=await (await fetch('/api/session')).json();
          return (await fetch('/api/workspace',{method:'POST',headers:{'Content-Type':'application/json','X-Session':s.token},body:JSON.stringify({name:'Migration fixture',path})})).status
        }""",str(root/"first"))
        assert result==200,result
        page.reload()
        page.get_by_text("备份与迁移",exact=True).click()
        from picker_browser import pick_file
        previews = []
        page.on("response", lambda r: previews.append(r) if "/api/v1/backup?" in r.url else None)
        native = pick_file(page, page.get_by_role("button", name="导出工作区备份"), "cognisphere.zip")
        import base64
        assert len(previews) == 2
        assert "content-disposition" not in previews[-1].headers
        assert native == base64.b64decode(previews[-1].json()["data"])
        with page.expect_download() as saved:
            page.get_by_role("button",name="导出工作区备份").click()
        saved.value.save_as(package)
        assert package.stat().st_size>0
        page.close()
    finally: proc.terminate();proc.wait()
    proc=launch("settings-b")
    try:
        page=page_for()
        page.get_by_text("备份与迁移",exact=True).click()
        page.get_by_label("备份文件").set_input_files(package)
        page.get_by_label("新工作区绝对路径").fill(str(root/"restored"))
        page.get_by_role("button",name="恢复并打开新工作区").click()
        expect(page.get_by_role("heading",name="Migration fixture")).to_be_visible()
        expect(page.get_by_text(str(root/"restored"),exact=True)).to_be_visible()
        print("Chrome download -> separate settings folder -> restore -> reopened workspace: PASS")
        page.close()
    finally: proc.terminate();proc.wait();browser.close()
