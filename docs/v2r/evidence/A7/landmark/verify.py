"""CPU-only geometry/interchange evidence; not a substitute for rendered screenshots."""
from pathlib import Path
import sys,hashlib,json
import numpy as np
from assemble import read
P=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
d,b=read(P/'meridian-court.glb');a,b0=read(P.parents[1]/'A5'/'landmark'/'landmark-junction.glb')
for k in ('meshes','materials','bufferViews','accessors','images','textures','nodes'):assert d[k][:len(a[k])]==a[k],k
assert b[:len(b0)]==b0
names={n.get('name'):i for i,n in enumerate(d['nodes'])}
assert len(names)==len(d['nodes'])
def acc(i):
 a=d['accessors'][i];v=d['bufferViews'][a['bufferView']];t={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']];width={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']];size=np.dtype(t).itemsize
 return np.ndarray((a['count'],width),dtype=t,buffer=b,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',width*size),size))
def transform(n):
 if 'matrix' in n:return np.array(n['matrix']).reshape(4,4).T
 x,y,z,w=n.get('rotation',[0,0,0,1]);m=np.eye(4);m[:3,:3]=np.array([[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],[2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],[2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]])@np.diag(n.get('scale',[1,1,1]));m[:3,3]=n.get('translation',[0,0,0]);return m
triangles=[];groups=[];extents={}
def visit(i,p):
 n=d['nodes'][i];w=p@transform(n)
 if 'mesh'in n:
  verts=[]
  for pr in d['meshes'][n['mesh']]['primitives']:
   pos=acc(pr['attributes']['POSITION']);v=pos@w[:3,:3].T+w[:3,3];inds=acc(pr['indices']).ravel().reshape(-1,3);triangles.append(v[inds]);groups.extend([n['name']]*len(inds));verts.extend([v.min(0),v.max(0)])
  extents[n['name']]=[np.min(verts,axis=0),np.max(verts,axis=0)]
 for k in n.get('children',[]):visit(k,w)
for i in d['scenes'][d['scene']]['nodes']:visit(i,np.eye(4))
tri=np.concatenate(triangles);e1=tri[:,1]-tri[:,0];e2=tri[:,2]-tri[:,0];entry=json.loads((P/'manifest.json').read_text('utf8'))['entries'][0]
def ray(cam):
 p=np.array(cam['position']);v=np.array(cam['target'])-p;v=v/np.linalg.norm(v);h=np.cross(v,e2);det=np.einsum('ij,ij->i',h,e1)
 with np.errstate(divide='ignore',invalid='ignore'):
  s=p-tri[:,0];u=np.einsum('ij,ij->i',s,h)/det;q=np.cross(s,e1);vv=q@v/det;t=np.einsum('ij,ij->i',q,e2)/det;t=np.where((abs(det)>1e-10)&(u>=-1e-7)&(vv>=-1e-7)&(u+vv<1.0000001)&(t>0),t,np.inf)
 i=t.argmin();return dict(node=groups[i],distance=float(t[i]))
rays={k:ray(v) for k,v in entry['cameras'].items()}
for k in ('near','nearOblique'):assert abs(rays[k]['distance']-1)<1e-4,rays[k]
bounds=np.array([np.min(tri,axis=(0,1)),np.max(tri,axis=(0,1))]);assert np.allclose(bounds,[[-60,0,-60],[60,103,60]],atol=.01),bounds
for p in entry['parts']:
 if p['model']=='court': assert p['node'] in names
 else: assert p['node']=='$root'
assert len([p for p in entry['parts'] if p['model']=='court'])==29
for anim in d['animations']:
 for s in anim['samplers']:
  t=acc(s['input']).ravel();v=acc(s['output']);assert np.all(np.diff(t)>0) and len(v)==len(t)
for t in [0,1,2,3,4]:assert any(p['stage']==t for p in entry['parts'])
assert set(x['name'] for x in d['animations'])=={'assemble','operate'}
assert next(x for x in d['materials'] if x['name']=='Tidecourt.glass')['alphaMode']=='BLEND'
r={'status':'passed CPU geometry/bytes; see A7 browser receipts for visual checks','assetId':entry['id'],'glbSHA256':sha(P/'meridian-court.glb'),'blendSHA256':sha(P/'meridian-court.blend'),'manifestSHA256':sha(P/'manifest.json'),'triangles':int(len(tri)),'meshes':len(d['meshes']),'nodes':len(d['nodes']),'replaceableParts':len(entry['parts']),'addedSiteNodes':len([n for n in extents if n.startswith('TC.')]),'unchangedA5BinaryPrefixBytes':len(b0),'distanceToSurface':rays,'boundsYup':bounds.tolist(),'clips':[x['name'] for x in d['animations']]}
print(json.dumps(r,ensure_ascii=False,indent=2))
if '--save' in sys.argv:(P/'audit.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n','utf8')
