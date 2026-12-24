"""Read-only, loopback-only static server for the A6 three-engine prototype.
Only the A6 runtime subfolders and frozen public A5 runtime GLBs may be served.
"""
from pathlib import Path,PurePosixPath
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from contextlib import contextmanager
from urllib.parse import urlsplit,unquote
import argparse,mimetypes,threading
HERE=Path(__file__).resolve().parent; A6=HERE.parent; REPO=A6.parents[3]
ALLOWED_A5={'docs/v2r/evidence/A5/landmark/landmark-junction.glb','docs/v2r/evidence/A5/generic/runtime/foldleaf-entry.glb','docs/v2r/evidence/A5/generic/runtime/matrix-marker.glb'}
WEB_DIRS={'common','benchmark','three-webgl','three-webgpu','babylon'}
EXT={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json; charset=utf-8','.glb':'model/gltf-binary','.bin':'application/octet-stream','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.wasm':'application/wasm','.env':'application/octet-stream','.ktx2':'image/ktx2','.hdr':'image/vnd.radiance','.basis':'application/octet-stream','.wgsl':'text/plain; charset=utf-8','.fx':'text/plain; charset=utf-8'}
def allowed(request):
 p=unquote(urlsplit(request).path)
 if not p.startswith('/') or '\\' in p or '\0' in p or any(k in ('.','..') for k in p.split('/')):return None
 if p=='/':p='/docs/v2r/evidence/A6/benchmark/index.html'
 pp=PurePosixPath(p[1:]);parts=pp.parts
 if pp.as_posix() not in ALLOWED_A5:
  if len(parts)<6 or parts[:4]!=('docs','v2r','evidence','A6') or parts[4] not in WEB_DIRS:return None
 if pp.suffix.lower() not in EXT:return None
 f=(REPO.joinpath(*parts)).resolve();base=(A6 if len(parts)>3 and parts[3]=='A6' else REPO/'docs/v2r/evidence/A5').resolve()
 try:f.relative_to(base)
 except ValueError:return None
 return f if f.is_file() else None
class Server(ThreadingHTTPServer):
 daemon_threads=True;allow_reuse_address=True
class Handler(SimpleHTTPRequestHandler):
 def serve(self,body=True):
  f=allowed(self.path)
  if not f:self.send_error(404);return
  self.send_response(200);self.send_header('Content-Length',str(f.stat().st_size));self.send_header('Content-Type',EXT[f.suffix.lower()]);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
  self.send_header('Content-Security-Policy',"default-src 'self'; connect-src 'self' blob:; img-src 'self' blob: data:; script-src 'self' blob: 'wasm-unsafe-eval'; style-src 'self'; worker-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'");self.end_headers()
  if body:
   with f.open('rb') as src:
    try:
     for chunk in iter(lambda:src.read(128*1024),b''):self.wfile.write(chunk)
    except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass
 def do_GET(self):self.serve()
 def do_HEAD(self):self.serve(False)
 def log_message(self,*a):pass
@contextmanager
def serving(port=0):
 s=Server(('127.0.0.1',port),Handler);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
 try:yield 'http://127.0.0.1:'+str(s.server_port)
 finally:s.shutdown();s.server_close();t.join(timeout=2)
if __name__=='__main__':
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--port',type=int,default=8136);a=ap.parse_args()
 with serving(a.port) as root:
  print('浏览器打开 '+root+'/docs/v2r/evidence/A6/benchmark/index.html',flush=True)
  try:threading.Event().wait()
  except KeyboardInterrupt:pass
