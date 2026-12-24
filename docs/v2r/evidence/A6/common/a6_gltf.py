"""Original, deterministic glTF 2 GLB writer for A6. This is editable source, not an engine."""
from pathlib import Path
from collections import defaultdict
from io import BytesIO
import json,math,struct
import numpy as np
from PIL import Image
F32="<f4"
def unit(a):
 a=np.asarray(a,dtype='f8')
 return a/max(1e-14,np.linalg.norm(a))
def png(a):
 b=BytesIO(); Image.fromarray(a).save(b,format="PNG",compress_level=9); return b.getvalue()
def enc(rgb):
 a=np.asarray(rgb,dtype='f8')
 return np.clip(np.rint(255*np.where(a<=.0031308,12.92*a,1.055*np.maximum(a,0)**(1/2.4)-.055)),0,255).astype('uint8')
def raw(x):return np.rint(np.clip(x,0,1)*255).astype('uint8')
class Faces:
 def __init__(self):self.pos=[];self.nrm=[];self.uv=[];self.col=[];self.idx=[]
 def poly(self,vertices,uv=None,col=None,n=None):
  pts=[np.asarray(t,dtype='f8') for t in vertices]
  normal=unit(np.cross(pts[1]-pts[0],pts[2]-pts[0])) if n is None else n
  if np.linalg.norm(normal)<.5:raise ValueError(('zero normal',vertices))
  npts=len(pts); k=len(self.pos);self.pos.extend(pts);self.nrm.extend([normal]*npts)
  axis=int(np.argmax(abs(np.array(normal))))
  self.uv.extend(uv if uv is not None else [(float(p[2]),float(-p[1])) if axis==0 else (float(p[0]),float(-p[1])) if axis==2 else (float(p[0]),float(p[2])) for p in pts])
  self.col.extend(col if col is not None else [(1.,1.,1.)]*npts)
  for i in range(1,npts-1):self.idx.extend((k,k+i,k+i+1))
 def grid(self,v,n,uv,col,indices):
  k=len(self.pos);self.pos.extend(v);self.nrm.extend(n);self.uv.extend(uv);self.col.extend(col);self.idx.extend(k+i for i in indices)
def footprint(x,z,w,d,rot=0,clip=0):
 w/=2;d/=2;c=min(w*.65,d*.65,clip)
 a=[(-w,-d),(-w,d),(w,d),(w,-d)] if not c else [(-w,-d+c),(-w,d-c),(-w+c,d),(w-c,d),(w,d-c),(w,-d+c),(w-c,-d),(-w+c,-d)]
 co=math.cos(rot);si=math.sin(rot);return [(x+co*p-si*q,z+si*p+co*q) for p,q in a]
def prism(g,loop,y1,y2,taper=1,roof=None):
  c=[sum(t[i] for t in loop)/len(loop) for i in (0,1)]
  a=[(x,y1,z) for x,z in loop];b=[(c[0]+(x-c[0])*taper,y2,c[1]+(z-c[1])*taper) for x,z in loop]
  for i in range(len(a)):
   j=(i+1)%len(a);g.poly([a[i],a[j],b[j],b[i]])
  (roof or g).poly(b)
def block(g,x,y,z,w,h,d,rot=0,clip=0,roof=None):
 prism(g,footprint(x,z,w,d,rot,clip),y,y+h,roof=roof)
def hilltex():
 """Nonphotographic originals: periodic 4 m pavement, ~7 m water; metal = 0 and no baked lighting."""
 N=256;yy,xx=np.mgrid[0:N,0:N];u=(xx+.5)/N*math.tau;v=(yy+.5)/N*math.tau
 def sig(u,v):return .46*np.sin(13*u+8*v)+.25*np.sin(23*u-31*v)+.15*np.cos(47*u+28*v)+.14*np.sin(29*u+52*v)
 p=sig(u,v);grain=.55*p+.45*sig(2*v,2*u)
 h=.7*p+.12*np.cos(3*u)+.18*np.sin(4*v)
 def norm(height,am):
  dx=(np.roll(height,-1,1)-np.roll(height,1,1))*.5*am;dy=(np.roll(height,-1,0)-np.roll(height,1,0))*.5*am
  vec=np.stack([-dx,dy,np.ones_like(dx)],axis=2);vec/=np.linalg.norm(vec,axis=2,keepdims=True)
  return raw(vec*.5+.5)
 # Pavement aggregate; seams and gutters separately modeled. No light direction painted into color.
 b=np.stack([.18+.019*grain,.207+.022*grain,.209+.025*grain],axis=2)
 puddle=(.5+.5*np.sin(u+2*v+.65*np.sin(3*u)))*(.5+.5*np.cos(3*u-v))
 pr=raw(np.stack([np.ones_like(p),.41+.12*p-.20*puddle,np.zeros_like(p)],axis=2))
 w=.58*np.sin(3*u+5*v+1.2*np.cos(2*u-v))+.25*np.sin(7*u-14*v+.58*np.sin(3*v))+.13*np.cos(16*u+27*v)+.04*np.sin(42*u-61*v)
 return {'QUAY_COLOR':png(enc(b)),'QUAY_ORM':png(pr),'QUAY_NORMAL':png(norm(h,.31)),'WATER_NORMAL':png(norm(w,.92))}
class GLB:
 def __init__(self):
  self.d={'asset':{'version':'2.0','generator':'Cognisphere A6 original deterministic authoring, v1'},'scene':0,'scenes':[{'name':'Arclight tidebay / rain survey','nodes':[]}],'nodes':[],'meshes':[],'materials':[],'images':[],'textures':[],'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}],'accessors':[],'bufferViews':[]}
  self.buf=bytearray();self.order={};self.groups={};self.matids={};self.info={}
 def blob(self,b,target=None):
  while len(self.buf)%4:self.buf.append(0)
  v={'buffer':0,'byteOffset':len(self.buf),'byteLength':len(b)}
  if target:v['target']=target
  self.d['bufferViews'].append(v);self.buf.extend(b);return len(self.d['bufferViews'])-1
 def tex(self,n,b):
  self.d['images'].append({'name':n,'bufferView':self.blob(b),'mimeType':'image/png'})
  self.d['textures'].append({'name':n,'sampler':0,'source':len(self.d['images'])-1});return len(self.d['textures'])-1
 def mat(self,n,c,r,m=0,e=None,**extras):
  pbr={'baseColorFactor':[*c,1.],'metallicFactor':m,'roughnessFactor':r};o={'name':n,'pbrMetallicRoughness':pbr}
  if e:o['emissiveFactor']=e
  if extras:o['extras']=extras
  self.d['materials'].append(o);self.matids[n]=len(self.d['materials'])-1;return o
 def group(self,n,extra):
  self.groups[n]=defaultdict(Faces);self.info[n]=extra;return self.groups[n]
 def acc(self,a,typ,component,target,bounds=False):
  k={'bufferView':self.blob(a.tobytes(),target),'type':typ,'componentType':component,'count':len(a)}
  if bounds:k['min']=a.min(axis=0).tolist();k['max']=a.max(axis=0).tolist()
  self.d['accessors'].append(k);return len(self.d['accessors'])-1
 def finish(self,path):
  for n,gg in self.groups.items():
   prims=[];tri=0
   for m,f in gg.items():
    if not f.idx:continue
    p=np.asarray(f.pos,F32);nn=np.asarray(f.nrm,F32);uv=np.asarray(f.uv,F32);co=np.asarray(f.col,F32)
    idx=np.asarray(f.idx,'<u4' if len(p)>65535 else '<u2'); attrs={'POSITION':self.acc(p,'VEC3',5126,34962,True),'NORMAL':self.acc(nn,'VEC3',5126,34962),'TEXCOORD_0':self.acc(uv,'VEC2',5126,34962)}
    if co.min()<.999 or co.max()>1.001:attrs['COLOR_0']=self.acc(co,'VEC3',5126,34962)
    if 'normalTexture' in self.d['materials'][self.matids[m]]:
     # Mikk-compatible orthonormal per-vertex tangents for our explicit planar UV charts.
     ix=idx.reshape(-1,3);e1=p[ix[:,1]]-p[ix[:,0]];e2=p[ix[:,2]]-p[ix[:,0]];u1=uv[ix[:,1]]-uv[ix[:,0]];u2=uv[ix[:,2]]-uv[ix[:,0]]
     det=u1[:,0]*u2[:,1]-u1[:,1]*u2[:,0]
     if np.any(abs(det)<1e-9):raise ValueError(n+': collapsed source UV')
     tt=(e1*u2[:,1,None]-e2*u1[:,1,None])/det[:,None];bb=(e2*u1[:,0,None]-e1*u2[:,0,None])/det[:,None]
     T=np.zeros_like(p);B=np.zeros_like(p)
     for k in range(3):np.add.at(T,ix[:,k],tt);np.add.at(B,ix[:,k],bb)
     T-=nn*np.sum(T*nn,axis=1,keepdims=True);T/=np.maximum(np.linalg.norm(T,axis=1,keepdims=True),1e-7)
     hand=np.where(np.sum(np.cross(nn,T)*B,axis=1)<0,-1.,1.)
     attrs['TANGENT']=self.acc(np.c_[T,hand].astype(F32),'VEC4',5126,34962)
    prims.append({'attributes':attrs,'indices':self.acc(idx,'SCALAR',5125 if idx.dtype.itemsize==4 else 5123,34963),'material':self.matids[m],'mode':4});tri+=len(idx)//3
   if prims:
    mid=len(self.d['meshes']); self.d['meshes'].append({'name':n,'primitives':prims})
    self.d['scenes'][0]['nodes'].append(len(self.d['nodes'])); self.d['nodes'].append({'name':n,'mesh':mid,'extras':{**self.info[n],'triangleCount':tri}})
  while len(self.buf)%4:self.buf.append(0)
  self.d['buffers']=[{'byteLength':len(self.buf)}];j=json.dumps(self.d,separators=(',',':'),allow_nan=False).encode();j+=b' '*((-len(j))%4)
  with path.open('wb') as f:f.write(struct.pack('<4sII',b'glTF',2,28+len(j)+len(self.buf)));f.write(struct.pack('<I4s',len(j),b'JSON'));f.write(j);f.write(struct.pack('<I4s',len(self.buf),b'BIN\x00'));f.write(self.buf)
