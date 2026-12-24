"""A2: read-only local asset server, never opens an actual workspace."""
import argparse, importlib.util, threading
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

HERE = Path(__file__).resolve().parent
A2 = HERE.parent
ROOT = A2.parents[3]
SPEC = importlib.util.spec_from_file_location("a10_a2_assets", A2.parent / "A10/runtime/serve.py")
BASE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BASE)
EXT = BASE.EXT
ENTRY = "/docs/v2r/evidence/A2/runtime/index.html"
RUNTIME = {"index.html","style.css","main.mjs","planet-scene.mjs","workspace.mjs","workbench.mjs","offline-review.mjs"}
LANES = {"guide", "space", "performance", "visual", "controls"}

def allowed(raw):
    s=unquote(urlsplit(raw).path)
    if s=="/":s=ENTRY
    if not s.startswith("/") or "\\" in s or "\0" in s or any(x in (".","..") for x in s.split("/")):return None
    p=PurePosixPath(s[1:]);q=p.parts
    if len(q)<5 or q[:3]!=("docs","v2r","evidence") or p.suffix.lower() not in EXT:return None
    if q[3:5]==('A7','guide') and len(q)==6 and q[5] in {'guide-view.mjs','guide-solid.glb','guide-hologram.glb','guide-icon.glb','manifest.json'}:
        parent=(A2.parent/'A7'/'guide').resolve()
        f=(parent/q[5]).resolve()
        if f.is_relative_to(parent) and f.is_file():return f
        return None
    if q[3]!="A2":return BASE.allowed(s)
    if q[4]=="runtime":
        ok=len(q)==6 and q[5] in RUNTIME
    else:
        ok=q[4] in LANES and p.suffix.lower() in (".mjs",".js",".css",".json",".glb",".png",".webp",".bin") and not any(x.startswith(".") or x in ("test","tests","results","__pycache__","source") for x in q[5:]) and not p.name.startswith(("test-","verify."))
    if not ok:return None
    f=ROOT.joinpath(*q).resolve()
    try:f.relative_to(A2.resolve())
    except ValueError:return None
    return f if f.is_file() else None

class Handler(BASE.Handler):
    def answer(self,body):
        f=allowed(self.path)
        if not f:self.send_error(404);return
        self.send_response(200)
        for k,v in {'Content-Length':str(f.stat().st_size),'Content-Type':EXT[f.suffix.lower()],
          'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',
          'Permissions-Policy':'microphone=(), camera=(), geolocation=()',
          'Content-Security-Policy':"default-src 'self'; connect-src 'self' blob:; img-src 'self' blob: data:; script-src 'self' blob:; style-src 'self'; worker-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}.items():
            self.send_header(k,v)
        self.end_headers()
        if body:
            with f.open("rb") as r:
                try:
                    for chunk in iter(lambda:r.read(131072),b""):self.wfile.write(chunk)
                except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass

@contextmanager
def serving(port=0):
    s=BASE.BASE.BASE.Server(("127.0.0.1",port),Handler);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
    try:yield "http://127.0.0.1:"+str(s.server_port)
    finally:s.shutdown();s.server_close();t.join(timeout=2)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--port",type=int,default=8142);a=p.parse_args()
    with serving(a.port) as base:
        print(base+ENTRY,flush=True)
        try:threading.Event().wait()
        except KeyboardInterrupt:pass
