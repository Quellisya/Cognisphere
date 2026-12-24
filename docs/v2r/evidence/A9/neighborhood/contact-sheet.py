"""Offline CPU triangle contact sheet of the six exported glTF roots; diagnostic, NOT a WebGL screenshot."""
from pathlib import Path
import json,struct,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont
here=Path(__file__).parent
raw=(here/'six-buildings.glb').read_bytes();L=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+L]);blob=memoryview(raw)[28+L:]
def array(acc):
    a=doc['accessors'][acc];v=doc['bufferViews'][a['bufferView']]
    return np.frombuffer(blob,dtype='<f4',count=a['count']*3,offset=v.get('byteOffset',0)).reshape(-1,3)
def unit(v):
    a=np.array(v);return a/np.linalg.norm(a)
def geom(n):
    mi=doc['meshes'][n['mesh']]['primitives'][0];v=array(mi['attributes']['POSITION']).astype(float)
    v*=n['scale'];qx,qy,qz,qw=n['rotation'];q=np.array([qx,qy,qz]);v+=2*np.cross(q,np.cross(q,v)+qw*v)
    v+=n['translation'];return v.reshape(-1,3,3),np.array(doc['materials'][mi['material']]['pbrMetallicRoughness']['baseColorFactor'][:3])
def srgb(a):
    a=np.clip(a,0,1);return tuple(np.uint8(np.where(a<=.0031308,a*12.92,1.055*a**(1/2.4)-.055)*255))
def tile(root,rev):
    W,H=400,268;ss=2
    eye=unit([-.76 if rev else .80,.56,-1 if rev else 1]);rt=unit(np.cross([0,1,0],eye));up=np.cross(eye,rt);basis=np.array([rt,-up,eye])
    li=unit([-.55,1,.73]);chunks=[];mins=[];maxs=[]
    for cid in root['children']:
        vs,col=geom(doc['nodes'][cid]);project=vs@basis.T;mins.append(project[:,:,:2].min(axis=(0,1)));maxs.append(project[:,:,:2].max(axis=(0,1)))
        for tr,pr in zip(vs,project):
            n=np.cross(tr[1]-tr[0],tr[2]-tr[0]);ll=np.linalg.norm(n)
            if ll==0 or np.dot(n,eye)<=0:continue
            n/=ll;shade=.47+.64*max(0,np.dot(n,li))+.07*max(0,n[1]);chunks.append((pr[:,2].copy(),pr[:,:2].copy(),srgb(col*shade)))
    lo=np.array(mins).min(axis=0);hi=np.array(maxs).max(axis=0);factor=min((W-52)/(hi[0]-lo[0]),(H-40)/(hi[1]-lo[1]));center=(lo+hi)/2
    back=(231,236,232);im=Image.new('RGB',(W*ss,H*ss),back);d=ImageDraw.Draw(im)
    pix=np.empty((H*ss,W*ss,3),dtype=np.uint8);pix[:]=back;zb=np.full((H*ss,W*ss),-np.inf,np.float32)
    for depth,xy,c in chunks:
        pts=((xy-center)*factor+[W/2,H/2])*ss
        x0=max(0,math.floor(pts[:,0].min()));x1=min(W*ss-1,math.ceil(pts[:,0].max()));y0=max(0,math.floor(pts[:,1].min()));y1=min(H*ss-1,math.ceil(pts[:,1].max()))
        if x1<x0 or y1<y0:continue
        A,B,C=pts;e=B-A;f=C-A;den=e[0]*f[1]-f[0]*e[1]
        if abs(den)<1e-8:continue
        yy,xx=np.mgrid[y0:y1+1,x0:x1+1];u=((xx+.5-A[0])*f[1]-(yy+.5-A[1])*f[0])/den;v=(e[0]*(yy+.5-A[1])-e[1]*(xx+.5-A[0]))/den
        z=depth[0]+u*(depth[1]-depth[0])+v*(depth[2]-depth[0]);dst=zb[y0:y1+1,x0:x1+1];mask=(u>=-1e-6)&(v>=-1e-6)&(u+v<=1.000001)&(z>dst)
        dst[mask]=z[mask];pix[y0:y1+1,x0:x1+1][mask]=c
    im=Image.fromarray(pix)
    return im.resize((W,H),Image.Resampling.LANCZOS)
def font(n):
    for p in [r'C:\Windows\Fonts\segoeui.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']:
        if Path(p).exists():return ImageFont.truetype(p,n)
    return ImageFont.load_default()
roots=[doc['nodes'][i] for i in doc['scenes'][0]['nodes']];out=Image.new('RGB',(1236,1254),(242,244,241));d=ImageDraw.Draw(out)
d.text((24,12),'TIDEBAY  /  ARCHITECTURAL STUDIES',fill=(35,59,66),font=font(27))
d.text((24,51),'Six real parcel kits  |  Front and reverse  |  CPU orthographic inspection  |  Cognisphere A9',fill=(66,88,91),font=font(15))
for i,r in enumerate(roots):
    c=i%3;row=i//3;x=12+c*408;y=83+row*582
    d.text((x+6,y),f"{i+1:02d}   {r['name'].upper()}   /   {len(r['children'])} PARTS",fill=(40,65,68),font=font(15))
    out.paste(tile(r,False),(x,y+28));out.paste(tile(r,True),(x,y+298))
out.save(here/'six-buildings-preview.jpg',quality=90,subsampling=0)
