"""Inspect the delivered GLB, not the author's loaded .blend. Requires numpy and Pillow; no network."""
from pathlib import Path
import sys,struct,json,math,hashlib,io,argparse
import numpy as np
from PIL import Image
p=argparse.ArgumentParser();p.add_argument('file',type=Path);p.add_argument('--cameras',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--compare',type=Path)
args=p.parse_args();b=args.file.read_bytes()
assert struct.unpack_from('<4sII',b,0)==(b'glTF',2,len(b));n,typ=struct.unpack_from('<II',b,12);assert typ==0x4E4F534A;g=json.loads(b[20:20+n]);length,typ=struct.unpack_from('<II',b,20+n);assert typ==0x004e4942
buf=b[28+n:28+n+length];assert len(buf)==length and not any('uri' in t for t in g['buffers']+g['images'])
vws=g['bufferViews'];ac=g['accessors']
dt={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}
width={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
def view(i):
 q=ac[i];v=vws[q['bufferView']];dtype=np.dtype(dt[q['componentType']]);k=width[q['type']];at=v.get('byteOffset',0)+q.get('byteOffset',0);stride=v.get('byteStride',dtype.itemsize*k);return np.ndarray((q['count'],k),dtype=dtype,buffer=buf,offset=at,strides=(stride,dtype.itemsize))
def mat(q):
 if 'matrix' in q:return np.asarray(q['matrix'],dtype=float).reshape(4,4).T
 x,y,z,w=q.get('rotation',[0,0,0,1]);r=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
 t=np.eye(4);t[:3,:3]=r@np.diag(q.get('scale',[1,1,1]));t[:3,3]=q.get('translation',[0,0,0]);return t
nodes=g['nodes'];visited={}
def visit(k,m):
 w=m@mat(nodes[k]);assert k not in visited;visited[k]=w
 for i in nodes[k].get('children',[]):visit(i,w)
for k in g['scenes'][g.get('scene',0)]['nodes']:visit(k,np.eye(4))
triangles=[];tot=0;uvdeg=0;verts=0;draws=0;notex=[];notangent=[];uvseen=[np.inf,np.inf,-np.inf,-np.inf]
for ni,w in visited.items():
 nd=nodes[ni];name=nd.get('name','');assert not name.startswith(('LM.HI.','A5_DayGround','Source.'))
 if 'mesh' not in nd:continue
 for prim in g['meshes'][nd['mesh']]['primitives']:
  attrs=prim['attributes'];assert prim.get('mode',4)==4 and 'POSITION' in attrs and 'NORMAL' in attrs
  local=view(attrs['POSITION']).astype('float64');pos=local@w[:3,:3].T+w[:3,3];ix=view(prim['indices']).ravel().reshape(-1,3);pts=pos[ix];triangles.append((name,pts));tot+=len(pts);verts+=len(pos);draws+=1
  if 'TEXCOORD_0' not in attrs:notex.append(name);continue
  uv=view(attrs['TEXCOORD_0']).astype('float64');assert np.isfinite(uv).all()
  uvseen=[min(uvseen[0],uv[:,0].min()),min(uvseen[1],uv[:,1].min()),max(uvseen[2],uv[:,0].max()),max(uvseen[3],uv[:,1].max())]
  uvw=uv[ix];a=uvw[:,1]-uvw[:,0];c=uvw[:,2]-uvw[:,0];uvdeg+=int(np.sum(np.abs(a[:,0]*c[:,1]-a[:,1]*c[:,0])<1e-12))
  if 'TANGENT' not in attrs:notangent.append(name)
def first_hit(eye,center):
 eye=np.array(eye);ray=np.array(center)-eye;ray/=np.linalg.norm(ray);dist=math.inf;obj=None;norm=None
 for name,tr in triangles:
  e1=tr[:,1]-tr[:,0];e2=tr[:,2]-tr[:,0];pp=np.cross(ray,e2);det=np.einsum('ij,ij->i',e1,pp);valid=np.abs(det)>1.e-11;fac=np.divide(1.,det,out=np.zeros_like(det),where=valid);s=eye-tr[:,0];u=fac*np.einsum('ij,ij->i',s,pp);q=np.cross(s,e1);v=fac*(q@ray);tt=fac*np.einsum('ij,ij->i',e2,q);ok=valid&(u>=-1.e-8)&(v>=-1.e-8)&(u+v<=1.0000001)&(tt>.005)
  if np.any(ok):
   vals=np.where(ok,tt,np.inf);j=np.argmin(vals)
   if vals[j]<dist:dist=float(vals[j]);obj=name;no=np.cross(e1[j],e2[j]);norm=(no/np.linalg.norm(no)).tolist()
 return dist,obj,norm
cams=json.loads(args.cameras.read_text(encoding='utf-8'));hits=[]
for c in cams['presets']:
 dist,nd,n=first_hit(c['camera'],c['target'])
 if not math.isfinite(dist):raise RuntimeError('Missed '+c['id'])
 diff=round(dist-c['surfaceDistanceM'],6);hits.append({'id':c['id'],'runtimeNode':nd,'highExpectedRuntimeNode':c['expectedRuntimeNode'],'runtimeFirstSurfaceM':round(dist,6),'deltaFromHighM':diff,'triangleNormal':n})
 if c['id'].startswith('v08-'):
  if abs(diff)>.007 or nd!=c['expectedRuntimeNode']:raise RuntimeError('Runtime inspection ray deviates: '+str(hits[-1]))
imlist=[]
for i in g['images']:
 v=vws[i['bufferView']];start=v.get('byteOffset',0);data=buf[start:start+v['byteLength']]
 with Image.open(io.BytesIO(data)) as im:
  im.load();sha=hashlib.sha256(im.convert('RGB').tobytes()).hexdigest();imlist.append({'name':i.get('name'),'mime':i.get('mimeType'),'width':im.width,'height':im.height,'bytes':len(data),'sha256Encoded':hashlib.sha256(data).hexdigest(),'sha256RGB':sha})
mats=[]
for m in g['materials']:
 q=m.get('pbrMetallicRoughness',{});mats.append({'name':m.get('name'),'baseTexture':q.get('baseColorTexture',{}).get('index'),'roughMetalTexture':q.get('metallicRoughnessTexture',{}).get('index'),'aoTexture':m.get('occlusionTexture',{}).get('index'),'normalTexture':m.get('normalTexture',{}).get('index'),'extensions':list(m.get('extensions',{}))})
assert not notex,'Missing UV: '+str(notex)
assert not notangent,'Missing tangent attribute in runtime: '+str(notangent)
assert uvdeg==0,'Runtime triangles with collapsed UVs: '+str(uvdeg)
assert any(k['normalTexture'] is not None for k in mats)
bounds=np.array([[v.reshape(-1,3).min(axis=0),v.reshape(-1,3).max(axis=0)] for _,v in triangles])
doc={'file':args.file.name,'sizeBytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'format':'standalone binary glTF 2.0, no external URIs','sceneNodes':len(visited),'meshNodes':sum('mesh' in nodes[k]for k in visited),'meshDatablocks':len(g['meshes']),'meshPrimitivesInstanced':draws,'gpuVertexSumInstanced':verts,'trianglesInstanced':tot,'trianglesWithZeroUVArea':uvdeg,'noTexcoordMeshes':notex,'missingTangentsOn':sorted(set(notangent)),'uvExtent':uvseen,'worldBoundsGLTF':[bounds[:,0].min(axis=0).round(5).tolist(),bounds[:,1].max(axis=0).round(5).tolist()],'cameraNodes':[nd['name']for nd in nodes if 'camera' in nd],'firstHits':hits,'materials':mats,'images':imlist,'extensionsUsed':g.get('extensionsUsed',[])}
if args.compare:doc['independentExportIdentical']=b==args.compare.read_bytes()
args.out.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:doc[k]for k in ('sizeBytes','sha256','trianglesInstanced','trianglesWithZeroUVArea','firstHits')},indent=2))
if args.compare and not doc['independentExportIdentical']:raise SystemExit('NOT BYTE IDENTICAL')
