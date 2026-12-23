"""Independent world-space first physical surface on active GLB triangles, reference pose.
Glass counts as an installed surface. This is a geometric ray, not an optical transmission test.
"""
import argparse,json
from pathlib import Path
import numpy as np
from inspect_glb import read_glb,DIMS,TYPES,matrix
def hit(path,eye,target):
    d,b=read_glb(Path(path).read_bytes());eye=np.array(eye,dtype=float);dr=np.array(target,dtype=float)-eye;dr/=np.linalg.norm(dr);best=None;bt=np.inf
    def arr(i):
        a=d['accessors'][i];v=d['bufferViews'][a['bufferView']];dt=TYPES[a['componentType']];dim=DIMS[a['type']];off=v.get('byteOffset',0)+a.get('byteOffset',0)
        return np.ndarray((a['count'],dim),dtype=dt,buffer=b,offset=off,strides=(v.get('byteStride',dt.itemsize*dim),dt.itemsize))
    def visit(i,m):
        nonlocal best,bt
        n=d['nodes'][i];m=m@matrix(n)
        if 'mesh' in n:
            mesh=d['meshes'][n['mesh']]
            for p in mesh['primitives']:
                xyz=arr(p['attributes']['POSITION'])@m[:3,:3].T+m[:3,3];idx=(arr(p['indices']).ravel() if 'indices' in p else np.arange(len(xyz))).reshape(-1,3)
                mn=xyz.min(axis=0);mx=xyz.max(axis=0);valid=np.abs(dr)>1e-13
                if ((~valid)&((eye<mn)|(eye>mx))).any():continue
                near=np.minimum((mn[valid]-eye[valid])/dr[valid],(mx[valid]-eye[valid])/dr[valid]).max();far=np.maximum((mn[valid]-eye[valid])/dr[valid],(mx[valid]-eye[valid])/dr[valid]).min()
                if far+1e-8<max(0,near) or near>bt+1e-7:continue
                a=xyz[idx[:,0]];u1=xyz[idx[:,1]]-a;u2=xyz[idx[:,2]]-a
                c=np.cross(dr,u2);det=np.einsum('ij,ij->i',u1,c);nz=np.abs(det)>1e-12
                inv=np.zeros_like(det);inv[nz]=1/det[nz];s=eye-a;u=inv*np.einsum('ij,ij->i',s,c);q=np.cross(s,u1);v=inv*(q@dr);t=inv*np.einsum('ij,ij->i',u2,q)
                ok=nz&(u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)&(t>=1e-6)&(t<bt)
                if not ok.any():continue
                j=np.flatnonzero(ok)[np.argmin(t[ok])];bt=float(t[j]);norm=np.cross(u1[j],u2[j]);norm/=np.linalg.norm(norm)
                mt=d['materials'][p['material']] if 'material'in p else {}
                best={'node':n.get('name',''),'mesh':mesh.get('name',''),'material':mt.get('name',''),'alphaMode':mt.get('alphaMode','OPAQUE'),'triangleInPrimitive':int(j),'hitGLTFm':(eye+bt*dr).tolist(),'faceNormalGLTF':norm.tolist(),'distanceM':bt}
        for k in n.get('children',[]):visit(k,m)
    for i in d['scenes'][d.get('scene',0)]['nodes']:visit(i,np.eye(4))
    if best is None:raise ValueError('no physical GLB triangle was hit')
    return best
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('glb',type=Path);a.add_argument('--eye',nargs=3,type=float,required=True);a.add_argument('--target',nargs=3,type=float,required=True);a.add_argument('--expect',type=float);a.add_argument('--tolerance',type=float,default=.01)
    o=a.parse_args();v=hit(o.glb,o.eye,o.target)
    if o.expect is not None:v['absoluteDifferenceM']=abs(o.expect-v['distanceM'])
    print(json.dumps(v,ensure_ascii=False,indent=2))
    if o.expect is not None and v['absoluteDifferenceM']>o.tolerance:raise SystemExit(3)
