"""A8 assembly preview: loopback only; precise offline asset allowlist, no HTTP writes."""
import argparse, threading
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import unquote,urlsplit
HERE=Path(__file__).resolve().parent
A8=HERE.parent
ROOT=A8.parents[3]
A7={'landmark','research','generic','celestial'}
A8_LANES={'terrain','city','atmosphere','flight','environment'}
A5={'generic/runtime/foldleaf-entry.glb','generic/runtime/matrix-marker.glb','landmark/landmark-junction.glb'}
A6={'three-webgpu/native-proof.mjs','three-webgpu/vendor/three-webgpu.r187.mjs',
    *('common/reflection/'+a+'.png' for a in ('px','nx','py','ny','pz','nz'))}
EXT={'.html':'text/html; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.js':'text/javascript; charset=utf-8',
 '.css':'text/css; charset=utf-8','.json':'application/json; charset=utf-8','.glb':'model/gltf-binary',
 '.png':'image/png','.webp':'image/webp','.txt':'text/plain; charset=utf-8','.bin':'application/octet-stream'}
RUNTIME={'index.html','style.css','world.mjs','backend.mjs','lighting.mjs','main.mjs','vendor/three.r187.js','vendor/THREE-LICENSE.txt'}
def allowed(url):
    s=unquote(urlsplit(url).path)
    if not s.startswith('/') or '\\' in s or '\0' in s or any(x in ('.','..') for x in s.split('/')):return None
    if s=='/':s='/docs/v2r/evidence/A8/runtime/index.html'
    p=PurePosixPath(s[1:]); q=p.parts
    if len(q)<5 or q[:3]!=('docs','v2r','evidence') or p.suffix.lower() not in EXT:return None
    v=q[3]; tail='/'.join(q[4:]); sub='/'.join(q[5:])
    if v=='A5': yes=tail in A5
    elif v=='A6':yes=tail in A6
    elif v=='A7':yes=q[4] in A7 and (sub=='manifest.json' or sub=='generate.mjs' or p.suffix in ('.glb','.png','.bin'))
    elif v=='A8':yes=q[4]=='runtime' and sub in RUNTIME or q[4] in A8_LANES and not any(part.startswith('.') or part in ('tests','results','__pycache__') for part in q[5:]) and p.suffix in ('.mjs','.js','.json','.glb','.png','.webp','.bin')
    else:return None
    if not yes:return None
    f=ROOT.joinpath(*q).resolve()
    try:f.relative_to((A8.parent/v).resolve())
    except ValueError:return None
    return f if f.is_file() else None
class Server(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=True
class Handler(SimpleHTTPRequestHandler):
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
            with f.open('rb') as r:
                try:
                    for chunk in iter(lambda:r.read(131072),b''):self.wfile.write(chunk)
                except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass
    def do_GET(self):self.answer(True)
    def do_HEAD(self):self.answer(False)
    def log_message(self,*a):pass
@contextmanager
def serving(port=0):
    s=Server(('127.0.0.1',port),Handler);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
    try:yield 'http://127.0.0.1:'+str(s.server_port)
    finally:s.shutdown();s.server_close();t.join(timeout=2)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=8138);a=p.parse_args()
    with serving(a.port) as base:
        print(base+'/docs/v2r/evidence/A8/runtime/index.html',flush=True)
        try:threading.Event().wait()
        except KeyboardInterrupt:pass
