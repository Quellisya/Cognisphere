"""#83. Run after building a clean archive of 148df76. Synthetic, loopback-only; writes a NEW output directory."""
import argparse, hashlib, http.client, json, os, platform, socket, subprocess, sys, threading, time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler
from playwright.sync_api import expect, sync_playwright

ORIGIN = "http://127.0.0.1:8765"
FROZEN = "148df76729d9624cb31523c3cc1eb796ef3649dd"
MESSAGE = "我想学人工智能，从注意力机制开始"
PLAN = json.dumps({"name":"人工智能","discussion":"先学习注意力","branches":["注意力机制"]}, ensure_ascii=False,separators=(",",":"))
# Only the absolute synthetic workspace path is hidden from pixels; original layout retained.
REDACT = """(() => {
  function mask(){for(const d of document.querySelectorAll('section.workspace-tools > div')){
    if(d.children.length===0 && /^[A-Za-z]:[\\\\/]/.test(d.textContent))d.style.visibility='hidden';
  }}
  new MutationObserver(mask).observe(document,{subtree:true,childList:true,characterData:true});
})();"""
VIEW = {'width':1366, 'height':768}

def jsonbytes(obj): return json.dumps(obj,ensure_ascii=False).encode()
def dump(path,data): path.write_bytes(json.dumps(data,indent=2,ensure_ascii=False).encode()+b"\n")
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def inventory(dist): return {p.relative_to(dist).as_posix():sha(p) for p in sorted(dist.rglob("*")) if p.is_file()}

class Guard(BaseHTTPRequestHandler):
    def log_message(self,*_): pass
    def do_CONNECT(self): self.send_error(403)
    def do_GET(self): self.send_error(403)
    def do_POST(self): self.send_error(403)
class Model(BaseHTTPRequestHandler):
    calls=[]
    def log_message(self,*_): pass
    def do_POST(self):
        if self.path != "/v1/chat/completions": return self.send_error(404)
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        msgs=body.get("messages",[]); user=[m["content"] for m in msgs if m["role"]=="user"]
        if self.headers.get('Authorization') or body.get("model")!="a1-synthetic" or len(user)!=1 or MESSAGE not in user[0]:
            return self.send_error(400)
        kind="ordinary" if user[0]==MESSAGE else "explicit-plan"
        self.calls.append(kind)
        raw=jsonbytes({"choices":[{"message":{"role":"assistant","content":PLAN}}]})
        self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
def serve(handler):
    server=ThreadingHTTPServer(("127.0.0.1",0),handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server
def gen_port():
    with closing(socket.socket()) as s:
        s.bind(("127.0.0.1",0));return s.getsockname()[1]
def main(root,out):
    out.mkdir(parents=True,exist_ok=False)
    run=out.parent/(out.name+"-private");run.mkdir(exist_ok=False)
    vol,home=run/"synthetic-volume",run/"settings"
    vol.mkdir();home.mkdir(); assert not list(vol.iterdir()) and not list(home.iterdir())
    dist=root/"frontend"/"dist";manifest=inventory(dist);assert 'index.html' in manifest
    dump(out/"build-sha256.json",manifest)
    port=gen_port()
    if port in (8765,8766,8955): raise RuntimeError("reserved test port")
    base=f"http://127.0.0.1:{port}"
    model,guard=serve(Model),serve(Guard)
    local=build_opener(ProxyHandler({}));responses=[];observations={};steps=[];errors=[];blocked=[]
    ident={"frozen_revision":FROZEN,"synthetic_home_new":True,"synthetic_volume_new":True,"app_loopback_port":port,
          "provider_loopback_port":model.server_address[1],"browser_deny_proxy_port":guard.server_address[1],"original_8765_contacted":False,
          "port_routing":"Browser canonical origin routed to independent loopback ASGI process; preserve browser Origin and session. Every browser request is intercepted. Network fallback proxy loops to a deny-only local port (no loopback exemptions).",
          "logical_origin":ORIGIN,"provider":"deterministic local HTTP fixture; real V1 /api/chat and all workspace paths exercised",
          "viewport":VIEW,"time_zone":"UTC","browser_clock":"2026-06-01T08:00:00Z","python":platform.python_version(),"platform":platform.system()+" "+platform.release(),
          "source_build_asset_count":len(manifest)}
    scrub=["COGNISPHERE_HOME","COGNISPHERE_VOLUME","COGNISPHERE_PORT","DEEPSEEK_API_KEY","OPENAI_API_KEY","LLM_API_KEY","OPENAI_BASE_URL","PYTHONPATH"]
    env={k:v for k,v in os.environ.items() if k not in scrub}
    env.update(COGNISPHERE_HOME=str(home),COGNISPHERE_VOLUME=str(vol),PYTHONDONTWRITEBYTECODE="1")
    def session():
        with local.open(base+"/api/session",timeout=3) as r: return json.load(r)
    def names(): return [b['name'] for b in session()['bodies']]
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","server:app","--host","127.0.0.1","--port",str(port),"--no-access-log","--no-proxy-headers"],
                          cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            if proc.poll() is not None: raise RuntimeError("isolated service exited")
            try: start=session();break
            except OSError: time.sleep(.15)
        else: raise TimeoutError("startup")
        assert start["workspace"] is None and not start.get("bodies")
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--disable-component-update","--disable-sync","--proxy-bypass-list=<-loopback>"],
                proxy={"server":f"http://127.0.0.1:{guard.server_address[1]}","bypass":"<-loopback>"})
            ident["browser"]="Chrome "+browser.version
            def context(logical):
                c=browser.new_context(viewport=VIEW,locale="zh-CN",timezone_id="UTC",service_workers="block",reduced_motion="reduce")
                c.add_init_script(script=REDACT)
                def transport(route):
                    r=route.request;p=urlsplit(r.url)
                    if p.scheme+"://"+p.netloc!=logical:
                        blocked.append(p.scheme+"://"+p.netloc);return route.abort()
                    target=p.path+('?' + p.query if p.query else '')
                    # Backend receives the browser's own Origin, never one synthesized by this test.
                    headers={k:v for k,v in r.all_headers().items() if k not in ('host','connection','accept-encoding','content-length','proxy-connection')}
                    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=15)
                    try:
                        conn.request(r.method,target,body=r.post_data_buffer,headers=headers);resp=conn.getresponse(); data=resp.read()
                        responses.append({'mode':'raw-port' if logical==base else 'canonical','method':r.method,'path':p.path,'status':resp.status,
                                          'origin':'absent' if not headers.get('origin') else ('canonical' if headers['origin']==ORIGIN else 'raw-port' if headers['origin']==base else 'other')})
                        h={k:v for k,v in resp.getheaders() if k.lower() not in ('transfer-encoding','connection','content-length')}
                        route.fulfill(status=resp.status,headers=h,body=data)
                    finally: conn.close()
                c.route("**/*",transport)
                page=c.new_page();page.clock.set_fixed_time("2026-06-01T08:00:00Z");page.set_default_timeout(8500)
                page.on("pageerror",lambda e:errors.append(type(e).__name__))
                return c,page
            ng,n=context(base);n.goto(base,wait_until="networkidle");n.get_by_role("button",name="创建工作区",exact=True).click()
            expect(n.get_by_label("主宇宙名称")).to_be_visible()
            n.wait_for_timeout(300)
            assert any(a["mode"]=="raw-port" and a["path"]=="/api/workspace/location" and a["status"]==403 for a in responses)
            assert session()["workspace"] is None;ng.close()
            c,p=context(ORIGIN)
            btn=lambda s:p.get_by_role("button",name=s,exact=True)
            label=lambda s:p.get_by_label(s,exact=True)
            def shot(s):
                p.wait_for_timeout(1000)
                p.screenshot(path=out/(s+".png"),timeout=15000)
            def moment(s): steps.append({"t":round(time.perf_counter()-t0,3),"event":s});print(s,flush=True)
            frames=run/"frames";frames.mkdir()
            import base64
            frame_ts=[]
            cdp=c.new_cdp_session(p)
            def frame(rec):
                (frames/f"{len(frame_ts):05d}.jpg").write_bytes(base64.b64decode(rec["data"]));frame_ts.append(rec["metadata"]["timestamp"])
                cdp.send("Page.screencastFrameAck",{"sessionId":rec["sessionId"]})
            cdp.on("Page.screencastFrame",frame)
            cdp.send("Page.startScreencast",{"format":"jpeg","quality":79})
            t0=time.perf_counter()
            p.goto(ORIGIN,wait_until="networkidle");expect(btn("创建工作区")).to_be_visible()
            moment("01 clean welcome: no existing workspace");shot("01-welcome")
            btn("创建工作区").click();label("主宇宙名称").fill("A1 合成宇宙")
            expect(p.locator("form").filter(has=label("主宇宙名称")).get_by_text("自动保存到 Docker 持久卷，无需填写本机路径。",exact=True)).to_be_visible()
            btn("创建并进入").click()
            expect(p.get_by_role("heading",name="A1 合成宇宙")).to_be_visible();p.wait_for_timeout(500)
            observed=session()['workspace'];assert Path(observed['path']).resolve().is_relative_to(vol.resolve()) and names()==[]
            assert p.locator('section.workspace-tools > div').evaluate_all("(ds)=>ds.some(d=>/^[A-Za-z]:/.test(d.textContent)&&getComputedStyle(d).visibility==='hidden')")
            observations["empty"]={"accessible_buttons_all_scroll":p.get_by_role("button").count(),"buttons_intersecting_viewport":p.get_by_role("button").evaluate_all("(bs)=>bs.filter(b=>{const r=b.getBoundingClientRect();return r.bottom>0 && r.right>0 && r.top<innerHeight && r.left<innerWidth && r.width && r.height;}).length"),"guide_button_count":btn("向导").count(),"message_input_count":label("消息").count(),"body_count":len(names())}
            assert not btn("向导").count() and not label("消息").count()
            moment("02 personal blank: no guide button, no message input");shot("02-empty")
            core=btn("打开中心天体画像");expect(core).to_be_visible();core.click()
            aside=p.locator("aside").filter(has=btn("关闭"));expect(aside).to_be_visible()
            assert not label("消息").count() and not btn("向导").count() and names()==[]
            observations["core_first_click"]={"button":"打开中心天体画像","panel_visible":True,"message_input_count":0,"created_bodies":0}
            moment("02a actual first personal click on central star: opens cognitive profile, not a conversation");shot("02a-core-first-click")
            aside.get_by_role("button",name="关闭",exact=True).click();expect(aside).to_have_count(0)
            btn("本地兼容服务").scroll_into_view_if_needed();moment("02b scroll to service options");shot("02b-service-options")
            btn("本地兼容服务").click();expect(label("服务地址")).to_be_visible();label("模型名称").scroll_into_view_if_needed()
            moment("03 choosing 本地兼容服务 reveals configuration before chat");shot("03-first-click")
            label("服务地址").fill(f"http://127.0.0.1:{model.server_address[1]}/v1");label("模型名称").fill("a1-synthetic");p.locator("fieldset.chat > label > textarea").fill(MESSAGE)
            btn("发送").click();expect(p.get_by_text(PLAN,exact=True)).to_be_visible()
            assert names()==[] and not btn("确认导入").count()
            observations['ordinary_send']={"raw_json_visible":True,"proposal_confirm_buttons":0,"body_count":0}
            moment("04 ordinary send: JSON visible, no confirmation and no knowledge created");shot("04-send")
            p.locator("fieldset.chat > label > textarea").fill(MESSAGE);btn("讨论星系").click();expect(btn("确认导入")).to_be_visible()
            assert names()==[];moment("05 explicit discussion: proposal shown before writes");shot("05-explicit-preview")
            btn("继续讨论").click();expect(btn("确认导入")).to_have_count(0);assert names()==[]
            p.locator("fieldset.chat > label > textarea").fill(MESSAGE);btn("讨论星系").click();btn("确认导入").click()
            expect(p.get_by_text("已导入星系",exact=True)).to_be_visible()
            assert names()==["人工智能","注意力机制"]
            btn("撤销星系导入").click();expect(btn("撤销星系导入")).to_have_count(0);assert names()==[]
            moment("06 explicit approval created two objects; undo restored empty graph")
            def create(kind,name,x,y,parent=None):
                btn("新建"+kind).click(); d=p.get_by_role("dialog")
                d.get_by_label("名称",exact=True).fill(name)
                d.get_by_label("横坐标 (%)",exact=True).fill(str(x));d.get_by_label("纵坐标 (%)",exact=True).fill(str(y))
                if parent:d.locator("select[name=parent]").select_option(label=parent)
                d.get_by_role("button",name="保存",exact=True).click();expect(d).to_have_count(0)
            create("星系","三棱镜",69,27)
            create("天体","光的折射",25,37,"三棱镜")
            create("天体","可见光谱",72,73,"三棱镜")
            # Reopen the actual entry URL to prove persistence and return controls to their default state.
            p.reload(wait_until="networkidle")
            target=[b for b in session()["bodies"] if b["name"]=="光的折射"][0]
            # Persisted V1 IDs come from browser-generated UUIDs; locating by DOM id avoids selecting a menu item.
            node=p.locator('[id="body-'+target["id"]+'"]');expect(node).to_be_visible()
            moment("07 personal chart created through UI and reopened");shot("06-personal")
            node.click();dialog=p.get_by_role("dialog")
            expect(dialog.get_by_label("名称",exact=True)).to_have_value("光的折射")
            expect(dialog.get_by_role("button",name="保存",exact=True)).to_be_visible()
            moment("08 first personal node click opens the edit form");shot("07-edit")
            p.keyboard.press("Escape");expect(dialog).to_have_count(0);expect(node).to_be_visible()
            btn("体验演示宇宙").click();expect(btn("光的折射")).to_be_visible()
            moment("09 explicit opt-in demo");shot("08-demo")
            btn("光的折射").click();expect(p.get_by_label("天体详情")).to_be_visible()
            moment("10 demo first click on same label opens details, not the editor");shot("09-details")
            btn("关闭详情").click();btn("退出演示").click();expect(node).to_be_visible()
            assert names()==["三棱镜","光的折射","可见光谱"];p.wait_for_timeout(300)
            observations["navigation"]={"personal_click":"editor","demo_click":"details","personal_graph_unchanged_after_demo":True,"semantic_parity":"same labels and three optical objects; not shared IDs or identical datasets"}
            moment("11 exit demo: unchanged personal chart, editor closed");shot("10-return")
            cdp.send("Page.stopScreencast");cdp.remove_listener("Page.screencastFrame",frame)
            final_ts=tuple(frame_ts);dump(run/"frame-times.json",final_ts)
            assert len(frame_ts)>10 and Model.calls==["ordinary","explicit-plan","explicit-plan"]
            assert not blocked and not errors
            c.close();browser.close()
            ident["captured_frames"]=len(final_ts);ident["duration_seconds"]=round(final_ts[-1]-final_ts[0],3)
            ident["fixture_calls"]=Model.calls;ident["page_external_requests"]=blocked;ident["uncaught_page_errors"]=errors
            dump(out/"environment.json",ident);dump(out/"observations.json",observations);dump(out/"events.json",steps)
            (out/"browser.log").write_text("\n".join(json.dumps(r) for r in responses)+"\n",encoding="utf8")
    finally:
        proc.terminate();proc.wait(timeout=15);model.shutdown();model.server_close();guard.shutdown();guard.server_close()
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("frozen",type=Path);a.add_argument("out",type=Path);args=a.parse_args();main(args.frozen.resolve(),args.out.resolve())
