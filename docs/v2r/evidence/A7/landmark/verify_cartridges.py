"""Check distinct, exchangeable, actual geometry without rendering."""
from assemble import read,ROOT as P
import json,hashlib,struct,sys
from pathlib import Path
d=json.loads((P/'manifest.json').read_text('utf8'))['entries'][0]
models={m['id']:m for m in d['models']};parts={a['id']:a for a in d['parts']}
variants=d['variants'][0];assert variants['defaultId']=='bypass'
ry={}
for opt in variants['options']:
 key=opt['id'];m=models[parts[opt['visibleParts'][0]]['model']];assert m['position']==[0,3,-32.5]
 p=P/m['src'];g,b=read(p);assert len([n for n in g['nodes'] if 'mesh' in n])==1;pts=[];tri=0
 for mesh in g['meshes']:
  for pr in mesh['primitives']:
   ac=g['accessors'][pr['attributes']['POSITION']];v=g['bufferViews'][ac['bufferView']];off=v.get('byteOffset',0)+ac.get('byteOffset',0);stride=v.get('byteStride',12);pts.extend(struct.unpack_from('<fff',b,off+stride*i) for i in range(ac['count']));tri+=g['accessors'][pr['indices']]['count']//3
 for x in (-3,3):
  for z in (.30,-.28):
   hits=[v for v in pts if abs(v[0]-x)<.00002 and abs(((v[1]-2.2)**2+(v[2]-z)**2)**.5-.29)<.001]
   assert len(hits)>=16,(key,x,z,len(hits))
 ry[key]={'triangles':tri,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'verifiedFourPortFaces':True}
assert ry['bypass']['triangles']!=ry['exchanger']['triangles'];result={'variantId':variants['id'],'stableLandmarkId':d['identity']['id'],'socketYup':d['anchors']['moduleSlot.north'],'options':ry,'blendSHA256':hashlib.sha256((P/'north-service-cartridges.blend').read_bytes()).hexdigest()};print(json.dumps(result,indent=2))
if '--save' in sys.argv:(P/'cartridges-audit.json').write_text(json.dumps(result,indent=2)+'\n','utf8')
