"""Read-only loopback viewer. Real mode opens ONLY two named GLBs and their camera contracts; no application or personal storage."""
import argparse, hashlib, json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from fixture import fixtures
HERE=Path(__file__).resolve().parent
STATIC={'/':'index.html','/index.html':'index.html','/studio.css':'studio.css','/studio.js':'studio.js','/vendor/three.r187.js':'vendor/three.r187.js'}
MIME={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8'}
def digest(b):return hashlib.sha256(b).hexdigest()
def jsonread(p):return json.loads(p.read_bytes().decode('utf-8-sig'))
def fields(eye,target,up,fov,near,far,pixels,hit,poseid):
    assert len(eye)==len(target)==len(up)==3 and all(v==int(v) and v>0 for v in pixels)
    return dict(id=poseid,eye=eye,target=target,up=up,fovY=fov,near=near,far=far,aspect=pixels[0]/pixels[1],pixels=pixels,expectedHit=hit)
def registrations(root):
    defs=[('landmark.ai.core.ring-bay','V08','AI / 连接轴座','人工智能 · 巨环轴座','landmark/landmark-junction.glb','landmark/cameras.json'),('generic.foldleaf.library.entry','V07','GEN / 折页入口','通用文明 · 折页馆入口','generic/runtime/foldleaf-entry.glb','generic/runtime/entry-contract.json')]
    regs=[]
    for asset_id,key,short,name,glb,meta in defs:
        d=jsonread(root/meta); poses=[]; light={}
        if key=='V07':
            assert d['asset_id']==asset_id
            l=d['light'];light={'direction':l['incoming_source_vector_gltf'],'sunStrength':l['sun_strength_blender'],'worldRGB':l['world_rgb_linear'],'worldStrength':l['world_strength'],'sourceAngularDeg':l['sun_angular_deg'],'exposureEV':l['exposure_ev'],'approxCard':None}
            for k in ('front','oblique'):
                q=d['views'][k];v=q['gltf'];h=q['centre_hit']
                poses.append(fields(v['eye'],v['target'],v['up'],q['vfov_deg'],*q['clip_m'],q['pixels'],{'distance':h['distance_m'],'point':h['gltf_point_m'],'mesh':h['mesh']},'v07-'+k))
        else:
            assert d['asset'].split('@')[0]==asset_id
            l=d['lighting'];card=l['sourceNeutralAreaCard'];conv=lambda t:[t[0],t[2],-t[1]]
            light={'direction':l['sunDirectionToLightGltf'],'sunStrength':l['sunWattsPerSquareMeter'],'worldRGB':l['worldColorLinear'],'worldStrength':l['worldStrength'],'sourceAngularDeg':l['sunAngularDiameterDegrees'],'exposureEV':l['exposureEV'],'approxCard':{'position':conv(card['posBlender']),'target':conv(card['targetBlender']),'watts':card['watts'],'diameterM':card['diameterM']}}
            for k in ('v08-front','v08-oblique'):
                q=next(v for v in d['presets'] if v['id']==k)
                # Landmark contract is authored alongside its GLB, never infer camera distance from the asset bounding sphere.
                poses.append(fields(q['camera'],q['target'],q['up'],q['fovYDegrees'],q['near'],q['far'],[q['width'],q['height']],{'distance':q['surfaceDistanceM'],'point':q['target'],'mesh':q['highHitNode'],'runtimeMesh':q['expectedRuntimeNode']},k))
        buf=(root/glb).read_bytes()
        locked=jsonread(HERE/'asset-lock.json').get(asset_id)
        if not locked or digest(buf)!=locked['glbSHA256'] or digest((root/meta).read_bytes())!=locked['cameraSHA256']:
            raise RuntimeError('Source changed or not frozen for this preview: '+asset_id)
        regs.append((dict(id=asset_id,ident=key,short=short,name=name,poses=poses,light=light,glbSource=glb,contractSource=meta,contractSHA256=digest((root/meta).read_bytes())),buf))
    return regs
class Handler(BaseHTTPRequestHandler):
    server_version='CognisphereA5/1'
    def log_message(self,*args):pass
    def do_HEAD(self):self.reply(False)
    def do_GET(self):self.reply(True)
    def reply(self,body):
        name=urlsplit(self.path).path;host=self.headers.get('Host','')
        if host not in ('127.0.0.1:'+str(self.server.server_port),'localhost:'+str(self.server.server_port)) or self.headers.get('Sec-Fetch-Site')=='cross-site':
            self.send_error(403);return
        obj=self.server.pages.get(name)
        if obj is None:self.send_error(404);return
        mime,b=obj;self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(b)))
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self' blob:; font-src 'none'; worker-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        if body:
            try:self.wfile.write(b)
            except (ConnectionResetError,BrokenPipeError):pass
def server(root,port=0,fixture=False):
    regs=fixtures() if fixture else registrations(Path(root))
    srv=ThreadingHTTPServer(('127.0.0.1',port),Handler);pages={}
    for route,rel in STATIC.items():
        p=HERE/rel;pages[route]=(MIME[p.suffix],p.read_bytes())
    assets=[]
    for i,(entry,buf) in enumerate(regs):
        route='/asset/'+str(i)+'.glb';pages[route]=('model/gltf-binary',buf);assets.append(dict(entry,url=route,sha256=digest(buf)))
    if not fixture:
        preset_path='generic/runtime/matrix-research-entry.json';tag_path='generic/runtime/matrix-marker.glb'
        raw=(Path(root)/preset_path).read_bytes();pref=json.loads(raw.decode('utf-8-sig'));marker=(Path(root)/tag_path).read_bytes();locked=jsonread(HERE/'asset-lock.json')['matrix-research.identity']
        if digest(marker)!=locked['glbSHA256'] or digest(raw)!=locked['presetSHA256']:raise RuntimeError('Research entrance preset or part changed; refuse incomplete evidence.')
        if pref['instance_id']!='math.matrix-multiplication.research-center.entry' or pref['template']['asset_id']!=assets[1]['id'] or pref['template']['uri']!='foldleaf-entry.glb' or len(pref['attachments'])!=1:raise RuntimeError('Unexpected instance or template')
        at=pref['attachments'][0]
        if at['uri']!='matrix-marker.glb' or at['parent_node']!='P01_RightLeaf' or at['socket_id']!='DOOR_R_Pivot':raise RuntimeError('Declared research attachment cannot be located in this template')
        mi=dict(at,url='/asset/matrix-marker.glb',sha256=digest(marker),document=tag_path)
        assets[1]['installation']={'instanceId':pref['instance_id'],'subject':pref['subject'],'templateId':pref['template']['asset_id'],'presetSource':preset_path,'presetSHA256':digest(raw),'marker':mi}
        pages[mi['url']]=('model/gltf-binary',marker)
    catalog={'fixture':fixture,'assets':assets};pages['/catalog.json']=('application/json; charset=utf-8',json.dumps(catalog,ensure_ascii=False,separators=(',',':')).encode())
    srv.pages=pages;srv.catalog=catalog;return srv
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--port',type=int,default=0);ap.add_argument('--assets-root',type=Path,default=HERE.parent);ap.add_argument('--fixture',action='store_true',help='Synthetic pipeline test, NOT the real cohort');a=ap.parse_args()
    with server(a.assets_root,a.port,a.fixture) as srv:
        print('http://127.0.0.1:'+str(srv.server_port)+'/',flush=True)
        try:srv.serve_forever()
        except KeyboardInterrupt:pass
