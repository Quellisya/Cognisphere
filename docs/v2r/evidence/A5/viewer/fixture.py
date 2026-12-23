"""Self-contained GLB geometry only for an EXPLICIT --fixture smoke run; never served as a substitute for missing artwork."""
import json, struct
from math import sqrt

def cube_glb(width, depth, name):
    x,y,z=width/2,width/2,depth/2
    faces=[([(x,-y,-z),(x,y,-z),(x,y,z),(x,-y,z)],(1,0,0)),([(-x,-y,z),(-x,y,z),(-x,y,-z),(-x,-y,-z)],(-1,0,0)),([(-x,y,-z),(-x,y,z),(x,y,z),(x,y,-z)],(0,1,0)),([(-x,-y,z),(-x,-y,-z),(x,-y,-z),(x,-y,z)],(0,-1,0)),([(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)],(0,0,1)),([(x,-y,-z),(-x,-y,-z),(-x,y,-z),(x,y,-z)],(0,0,-1))]
    pos=[];normals=[]
    for vs,n in faces:
        for i in (0,1,2,0,2,3):pos.extend(vs[i]);normals.extend(n)
    p=struct.pack('<'+str(len(pos))+'f',*pos);b=p+struct.pack('<'+str(len(normals))+'f',*normals)
    h={'asset':{'version':'2.0','generator':'A5 synthetic pipeline only'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'name':name,'mesh':0}],'meshes':[{'name':name,'primitives':[{'attributes':{'POSITION':0,'NORMAL':1},'material':0}]}],'materials':[{'name':'Synthetic alloy','pbrMetallicRoughness':{'baseColorFactor':[.32,.47,.42,1],'metallicFactor':.4,'roughnessFactor':.42}}],'buffers':[{'byteLength':len(b)}],'bufferViews':[{'buffer':0,'byteLength':len(p)},{'buffer':0,'byteOffset':len(p),'byteLength':len(p)}],'accessors':[{'bufferView':0,'componentType':5126,'count':len(pos)//3,'type':'VEC3','min':[-x,-y,-z],'max':[x,y,z]},{'bufferView':1,'componentType':5126,'count':len(pos)//3,'type':'VEC3'}]}
    j=json.dumps(h,separators=(',',':')).encode();j+=b' '*(-len(j)%4)
    return struct.pack('<4sII',b'glTF',2,28+len(j)+len(b))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(b),b'BIN\0')+b

def fixtures():
    result=[]
    for i,(w,d,dist) in enumerate(((.72,.4,1),(2.13,1,4))):
        poses=[]
        for slot,e in enumerate(([0,0,1],[.36,.12,sqrt(1-.36**2-.12**2)])):
            target=[0,0,d/2];eye=[target[j]+v*dist for j,v in enumerate(e)]
            poses.append({'id':('fixture-front','fixture-oblique')[slot],'eye':eye,'target':target,'up':[0,1,0],'fovY':44,'near':.01,'far':50,'aspect':1.6,'pixels':[960,600],'expectedHit':{'distance':dist,'point':target,'mesh':'fixture-box-'+str(i)}})
        result.append(({'id':'fixture-'+str(i),'ident':'DEV.0'+str(i),'short':'SMOKE','name':'合成样件 '+str(i+1),'poses':poses},cube_glb(w,d,'fixture-box-'+str(i))))
    return result
