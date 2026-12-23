"""Read A5's two self-contained glTF 2.0 specimens. Python 3 + NumPy + Pillow.

This deliberately validates the subset that these artifacts use, not every glTF.
It reads each active mesh/instance, all accessors and embedded image bytes, not
merely the exporter log or the bounding-box values reported in JSON.
"""
from __future__ import annotations
from pathlib import Path
from io import BytesIO
from hashlib import sha256
import argparse, json, math, struct
import numpy as np
from PIL import Image

TYPES={5120:np.dtype('i1'),5121:np.dtype('u1'),5122:np.dtype('<i2'),5123:np.dtype('<u2'),5125:np.dtype('<u4'),5126:np.dtype('<f4')}
DIMS={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
digest=lambda data:sha256(data).hexdigest()
def chk(ok,why):
    if not ok: raise ValueError(why)
def encode(doc): return json.dumps(doc,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def vec(a): return [round(float(v),7) for v in a]
def matrix(n):
    if 'matrix' in n:
        chk(not any(k in n for k in ('translation','rotation','scale')),'mixed matrix and TRS')
        return np.array(n['matrix'],dtype=float).reshape(4,4).T
    x,y,z,w=n.get('rotation',[0,0,0,1]); chk(abs(x*x+y*y+z*z+w*w-1)<.0001,'nonunit node quaternion')
    m=np.eye(4); m[:3,:3]=np.array([[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],[2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],[2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]])@np.diag(n.get('scale',[1,1,1]));m[:3,3]=n.get('translation',[0,0,0]);return m
def read_glb(data):
    chk(len(data)>=20,'short GLB')
    magic,version,nbytes=struct.unpack_from('<4sII',data)
    chk((magic,version,nbytes)==(b'glTF',2,len(data)),'bad header/version/length')
    ptr=12; chunks=[]
    while ptr<len(data):
        chk(ptr+8<=len(data),'truncated chunk header')
        n,k=struct.unpack_from('<I4s',data,ptr);ptr+=8
        chk(n%4==0 and ptr+n<=len(data),'invalid chunk length')
        chunks.append((k,data[ptr:ptr+n]));ptr+=n
    chk([k for k,_ in chunks]==[b'JSON',b'BIN\0'],'candidate must have one JSON + one binary chunk')
    doc=json.loads(chunks[0][1]);raw=chunks[1][1];chk(doc['asset']['version']=='2.0','wrong asset version')
    chk(len(doc.get('buffers',[]))==1 and 'uri' not in doc['buffers'][0],'candidate must be standalone, no external buffer')
    n=doc['buffers'][0]['byteLength'];chk(0<=len(raw)-n<=3,'padding beyond buffer length')
    return doc,raw[:n]

def inspect(path):
    path=Path(path); data=path.read_bytes();doc,raw=read_glb(data)
    views=doc.get('bufferViews',[]); buffers=[]
    for v in views:
        a=v.get('byteOffset',0);b=a+v['byteLength']
        chk(v['buffer']==0 and 0<=a<b<=len(raw),'bufferView out of range')
        buffers.append(memoryview(raw)[a:b])
    arrays=[];semantic_accessors=[]
    for i,a in enumerate(doc.get('accessors',[])):
        chk('sparse' not in a and 'bufferView' in a,'unsupported sparse/unbacked accessor')
        chk(a['componentType'] in TYPES and a['type'] in DIMS,'unsupported accessor format')
        dt=TYPES[a['componentType']];v=a['bufferView'];c=a['count'];d=DIMS[a['type']];off=a.get('byteOffset',0)
        stride=views[v].get('byteStride',dt.itemsize*d)
        chk(c>0 and stride>=dt.itemsize*d and off>=0 and off+(c-1)*stride+d*dt.itemsize<=len(buffers[v]),'accessor beyond bufferView')
        ar=np.ndarray((c,d),dtype=dt,buffer=buffers[v],offset=off,strides=(stride,dt.itemsize))
        if dt.kind=='f':chk(np.isfinite(ar).all(),'NaN/Inf accessor')
        for k,op in [('min',np.min),('max',np.max)]:
            if k in a:chk(np.allclose(a[k],op(ar,axis=0),rtol=2e-5,atol=2e-5),f'accessor {i} incorrect {k}')
        arrays.append(ar)
        meta={k:v for k,v in a.items() if k not in ('bufferView','byteOffset','min','max')};meta['contentsSHA256']=digest(ar.tobytes('C'));semantic_accessors.append(meta)
    images=[];semantic_images=[]
    for x in doc.get('images',[]):
        chk('uri' not in x and 'bufferView' in x,'missing embedded texture or external image URI')
        b=bytes(buffers[x['bufferView']]);im=Image.open(BytesIO(b));im.load()
        chk(Image.MIME[im.format]==x['mimeType'],'image payload and MIME disagree')
        desc={'name':x.get('name',''),'mime':x['mimeType'],'size':list(im.size),'channels':im.mode,'payloadBytes':len(b),'sha256':digest(b),'decodedRgbaSha256':digest(im.convert('RGBA').tobytes())}
        images.append(desc);sm={k:v for k,v in x.items() if k!='bufferView'};sm['decodedRgba']=desc['decodedRgbaSha256'];sm['size']=desc['size'];semantic_images.append(sm)
    tex=doc.get('textures',[])
    def slot(q):
        t=q['index'];chk(0<=t<len(tex),'material texture index out of range');src=tex[t]['source'];chk(0<=src<len(images),'texture image index out of range');return images[src]['name'] or f'image-{src}'
    mats=[];used=set();meshes=[];positions=[]
    for m in doc.get('materials',[]):
        p=m.get('pbrMetallicRoughness',{});slots={}
        for k,s in [('baseColor',p.get('baseColorTexture')),('metallicRoughness',p.get('metallicRoughnessTexture')),('occlusion',m.get('occlusionTexture')),('normal',m.get('normalTexture')),('emissive',m.get('emissiveTexture'))]:
            if s:slots[k]=slot(s)
        mats.append({'name':m.get('name',''),'baseColorFactor':p.get('baseColorFactor',[1]*4),'metallicFactor':p.get('metallicFactor',1),'roughnessFactor':p.get('roughnessFactor',1),'emissiveFactor':m.get('emissiveFactor',[0]*3),'alphaMode':m.get('alphaMode','OPAQUE'),'doubleSided':m.get('doubleSided',False),'textureImages':slots,'extensions':sorted(m.get('extensions',{}))})
    for mi,m in enumerate(doc.get('meshes',[])):
        mm={'name':m.get('name',''),'primitives':len(m['primitives']),'triangles':0,'verticesPerPrimitiveSum':0,'withUV0':0,'withNormal':0,'withTangent':0};pos=[]
        for p in m['primitives']:
            a=p['attributes'];chk(p.get('mode',4)==4,'non-triangle primitive in sample');pv=arrays[a['POSITION']];chk(pv.shape[1]==3,'invalid POSITION')
            if 'indices' in p:
                ix=arrays[p['indices']];chk(ix.shape[1]==1 and ix.dtype.kind=='u' and int(ix.max())<len(pv),'index out of bounds');count=len(ix)
            else:count=len(pv)
            chk(count%3==0,'partial triangle')
            for k,j in a.items():chk(len(arrays[j])==len(pv),'attribute-length mismatch')
            if 'material' in p:
                j=p['material'];chk(0<=j<len(mats),'invalid primitive material');used.add(j)
                if mats[j]['textureImages']:chk('TEXCOORD_0' in a,'textured primitive missing UV0')
            mm['triangles']+=count//3;mm['verticesPerPrimitiveSum']+=len(pv);mm['withUV0']+=int('TEXCOORD_0' in a);mm['withNormal']+=int('NORMAL' in a);mm['withTangent']+=int('TANGENT' in a);pos.append(pv)
        positions.append(pos);meshes.append(mm)
    nodes=doc.get('nodes',[]);scene=doc['scenes'][doc.get('scene',0)];seen=set();anch=[];instanceCount=instanceTriangles=instanceVertices=0
    mn=np.full(3,np.inf);mx=np.full(3,-np.inf);midx=set()
    def visit(i,parentM):
        nonlocal instanceCount,instanceTriangles,instanceVertices,mn,mx
        chk(0<=i<len(nodes) and i not in seen,'invalid, duplicate or cyclic active node');seen.add(i);n=nodes[i];wm=parentM@matrix(n);chk(np.isfinite(wm).all(),'nonfinite world transform')
        if 'mesh' in n:
            j=n['mesh'];chk(0<=j<len(meshes),'bad mesh reference');q=meshes[j];midx.add(j);instanceCount+=1;instanceTriangles+=q['triangles'];instanceVertices+=q['verticesPerPrimitiveSum']
            for arr in positions[j]:
                v=arr@wm[:3,:3].T+wm[:3,3];mn=np.minimum(mn,v.min(axis=0));mx=np.maximum(mx,v.max(axis=0))
        elif (n.get('extras') or any(s in n.get('name','').lower() for s in ('anchor','socket','pick','focus','return','mount','pivot'))):
            anch.append({'name':n.get('name',''),'worldGLTFm':vec(wm[:3,3]),'extras':n.get('extras',{})})
        for k in n.get('children',[]):visit(k,wm)
    for i in scene.get('nodes',[]):visit(i,np.eye(4))
    chk(instanceCount and np.isfinite(mn).all(),'empty active scene')
    semantic={k:v for k,v in doc.items() if k not in ('asset','buffers','bufferViews','accessors','images')}
    semantic['asset']={k:v for k,v in doc['asset'].items() if k!='generator'};semantic['accessors']=semantic_accessors;semantic['images']=semantic_images
    return {'file':path.name,'bytes':len(data),'sha256':digest(data),'decodedSceneSha256':digest(encode(semantic)),'generator':doc['asset'].get('generator'),'glTFVersion':doc['asset']['version'],'extensionsUsed':doc.get('extensionsUsed',[]),'activeNodes':len(seen),'meshInstances':instanceCount,'uniqueMeshCount':len(midx),'primitivesUniqueMeshSum':sum(meshes[i]['primitives'] for i in midx),'uniqueMeshTriangles':sum(meshes[i]['triangles'] for i in midx),'drawnInstanceTriangles':instanceTriangles,'drawnVertexAttributeRows':instanceVertices,'activeMeshBoundsGLTFm':{'min':vec(mn),'max':vec(mx)},'materialsDefined':len(mats),'materialsBoundByGeometry':len(used),'materials':mats,'images':images,'meshStatistics':meshes,'semanticEmptyNodes':anch,'animations':len(doc.get('animations',[]))}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('file',type=Path);ap.add_argument('--compare',type=Path);ap.add_argument('--out',type=Path)
    a=ap.parse_args();s=inspect(a.file)
    if a.compare:
        t=inspect(a.compare);s={'rawIdentical':s['sha256']==t['sha256'],'decodedSceneIdentical':s['decodedSceneSha256']==t['decodedSceneSha256'],'released':{k:s[k] for k in ('file','sha256','decodedSceneSha256','bytes','drawnInstanceTriangles')},'rebuilt':{k:t[k] for k in ('file','sha256','decodedSceneSha256','bytes','drawnInstanceTriangles')}}
    out=json.dumps(s,ensure_ascii=False,indent=2,allow_nan=False)
    if a.out:a.out.write_text(out+'\n',encoding='utf-8')
    else:print(out)
    if a.compare and not s['decodedSceneIdentical']:raise SystemExit(2)
if __name__=='__main__':main()
