"""Offline read-only A7 workbench. Listen only on loopback; serve explicit asset paths."""
import argparse, threading
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import unquote,urlsplit
HERE=Path(__file__).resolve().parent
A7=HERE.parent
ROOT=A7.parents[3]
LANES={'landmark','research','generic','guide','celestial'}
A5={'landmark/landmark-junction.glb','generic/runtime/foldleaf-entry.glb','generic/runtime/matrix-marker.glb'}
A6={
 'three-webgpu/native-proof.mjs','three-webgpu/vendor/three-webgpu.r187.mjs',
 *('common/reflection/'+a+'.png' for a in ('px','nx','py','ny','pz','nz'))
}
EXT={'.html':'text/html; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8',
 '.json':'application/json; charset=utf-8','.glb':'model/gltf-binary','.png':'image/png','.txt':'text/plain; charset=utf-8'}
RUNTIME_FILES={'index.html','style.css','core.mjs','backend.mjs','scene.mjs','main.mjs','vendor/three.r187.js','vendor/THREE-LICENSE.txt'}
def allowed(request):
    p=unquote(urlsplit(request).path)
    if not p.startswith('/') or '\\' in p or '\0' in p or any(k in ('.','..') for k in p.split('/')):return None
    if p=='/':p='/docs/v2r/evidence/A7/runtime/index.html'
    pp=PurePosixPath(p[1:]);pieces=pp.parts
    if len(pieces)<6 or pieces[:3]!=('docs','v2r','evidence'):return None
    variant=pieces[3]
    tail='/'.join(pieces[4:])
    if variant=='A5':permit=tail in A5
    elif variant=='A6':permit=tail in A6
    elif variant=='A7':
        lane=pieces[4];rel='/'.join(pieces[5:])
        permit=(lane=='runtime' and rel in RUNTIME_FILES) or (lane in LANES and (rel=='manifest.json' or pp.suffix.lower()=='.glb' or lane=='generic' and rel=='generate.mjs'))
    else:return None
    if not permit or pp.suffix.lower() not in EXT:return None
    path=ROOT.joinpath(*pieces).resolve()
    try:path.relative_to((A7.parent/variant).resolve())
    except ValueError:return None
    return path if path.is_file() else None
class Server(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=True
class Handler(SimpleHTTPRequestHandler):
    def answer(self,body):
        f=allowed(self.path)
        if not f:self.send_error(404);return
        self.send_response(200)
        headers={
          'Content-Length':str(f.stat().st_size),'Content-Type':EXT[f.suffix.lower()],
          'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',
          'Permissions-Policy':'microphone=(), camera=(), geolocation=()',
          'Content-Security-Policy':"default-src 'self'; connect-src 'self' blob:; img-src 'self' blob: data:; script-src 'self' blob:; style-src 'self'; worker-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        }
        for k,v in headers.items():self.send_header(k,v)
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
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=8137);a=p.parse_args()
    with serving(a.port) as base:
        print(base+'/docs/v2r/evidence/A7/runtime/index.html',flush=True)
        try:threading.Event().wait()
        except KeyboardInterrupt:pass

