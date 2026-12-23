"""Very narrow second-line comparison for a static Blender UV float32 export.

Use only AFTER strict byte/decoded-scene comparisons. This is not a catch-all mesh
epsilon. Reject any physical-byte changes outside UV attributes (including signed
normals/tangents, indices, textures); reject any disallowed JSON difference.
"""
from copy import deepcopy
from pathlib import Path
import numpy as np
from inspect_glb import read_glb
DELTAMAX=2e-6
TEXELMAX=.002

def attempt(pa,pb,max_texture_dimension):
    da,a=read_glb(Path(pa).read_bytes());db,b=read_glb(Path(pb).read_bytes());allowed=[]
    def fail(k):return {'equivalent':False,'reason':k,'changedUVAccessors':allowed}
    if len(a)!=len(b):return fail('binary payload length differs')
    if len(da.get('accessors',[]))!=len(db.get('accessors',[])):return fail('accessor counts differ')
    dimension=max(1,int(max_texture_dimension))
    ca,cb=deepcopy(da),deepcopy(db)
    for d in (ca,cb):d.get('asset',{}).pop('generator',None)
    # Every role for each candidate accessor must be TEXCOORD_n, not just its first use.
    roles={}
    def use(i,role):roles.setdefault(i,set()).add(role)
    for m in da.get('meshes',[]):
        for p in m['primitives']:
            if 'indices'in p:use(p['indices'],'indices')
            for k,i in p['attributes'].items():use(i,k)
            for t in p.get('targets',[]):
                for k,i in t.items():use(i,'morph:'+k)
    for s in da.get('skins',[]):
        if 'inverseBindMatrices'in s:use(s['inverseBindMatrices'],'skin')
    for anim in da.get('animations',[]):
        for s in anim.get('samplers',[]):
            use(s['input'],'anim-input');use(s['output'],'anim-output')
    mask=np.zeros(len(a),dtype=bool);allowedmax=0.
    def array(doc,raw,ac):
        v=doc['bufferViews'][ac['bufferView']];off=v.get('byteOffset',0)+ac.get('byteOffset',0);step=v.get('byteStride',8);count=ac['count']
        return np.ndarray((count,2),dtype='<f4',buffer=raw,offset=off,strides=(step,4)),off,step
    for i,aa in enumerate(da.get('accessors',[])):
        rr=roles.get(i,set())
        if not rr or not all(x.startswith('TEXCOORD_') for x in rr):continue
        ab=db['accessors'][i]
        if aa.get('componentType')!=5126 or aa.get('type')!='VEC2' or 'sparse' in aa:continue
        if {k:v for k,v in aa.items() if k not in ('min','max')}!={k:v for k,v in ab.items() if k not in ('min','max')}:return fail(f'UV accessor {i} metadata differs')
        for k in ('min','max'):
            if (k in aa)!=(k in ab):return fail(f'UV {i} bound presence differs')
            if k in aa:
                dd=np.max(np.abs(np.array(aa[k])-np.array(ab[k])))
                if dd>DELTAMAX or dd*dimension>TEXELMAX:return fail(f'UV {i} declared bounds drift')
                ca['accessors'][i].pop(k);cb['accessors'][i].pop(k)
        ar,off,st=array(da,a,aa);br,off2,st2=array(db,b,ab)
        if (off,st)!=(off2,st2):return fail(f'interleaved layout for {i} differs')
        # Compare the physical component representation, including +0 and -0.
        ch=ar.view('<u4')!=br.view('<u4')
        if not ch.any():continue
        delta=np.abs(ar.astype(np.float64)-br.astype(np.float64));mx=float(delta.max())
        if not np.isfinite(mx) or mx>DELTAMAX or mx*dimension>TEXELMAX:return fail(f'UV {i} actual drift {mx}')
        rows,cols=np.nonzero(ch);beg=off+rows*st+cols*4
        for k in range(4):mask[beg+k]=True
        allowedmax=max(allowedmax,mx);allowed.append({'accessor':i,'roles':sorted(rr),'differentFloatComponents':int(ch.sum()),'largestAbsUV':mx,'maxTexelAtLargestImage':mx*dimension})
    if ca!=cb:return fail('JSON differs outside generator or UV bounds')
    changed=np.frombuffer(a,'u1')!=np.frombuffer(b,'u1')
    if (changed&~mask).any():return fail('non-UV binary bytes changed')
    return {'equivalent':True,'reason':'only declared float32 TEXCOORD components may vary within both caps; other JSON and payload bytes identical','changedUVAccessors':allowed,'changedBinaryBytes':int(changed.sum()),'maxAbsUV':allowedmax,'largestEmbeddedImageDimensionPx':dimension,'maxDisplacementTexels':dimension*allowedmax,'upperBounds':{'UV':DELTAMAX,'texels':TEXELMAX}}
