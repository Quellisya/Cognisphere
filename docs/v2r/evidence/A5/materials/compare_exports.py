"""Canonical comparison for an independent glTF re-export; do not compare numbered lists blindly."""
import json,struct,hashlib
import numpy as np
from pathlib import Path
def digest(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def signature(g,b,get):
 mats=g['materials'];meshes=g['meshes'];graph=[];out={}
 for me in meshes:
  ps=[]
  for pr in me['primitives']:
   at=pr['attributes'];keys=sorted(at);ids=get(g,b,pr['indices']).ravel().reshape(-1,3)
   vert=np.concatenate([get(g,b,at[k]).astype('f8') for k in keys],axis=1);vert=np.rint(vert*1000000).astype('<i8')
   # Reindex or reordering is immaterial. Keep each triangle's orientation plus every exported attribute.
   tri=[]
   for a,q,c in ids:
    w=[vert[a].tobytes(),vert[q].tobytes(),vert[c].tobytes()];tri.append(min(w[0]+w[1]+w[2],w[1]+w[2]+w[0],w[2]+w[0]+w[1]))
   ps.append((mats[pr['material']]['name'],keys,len(tri),hashlib.sha256(b''.join(sorted(tri))).hexdigest()))
  out[me['name']]=sorted(ps)
 for n in g['nodes']:
  row=[n.get('name'),meshes[n['mesh']]['name'] if 'mesh' in n else None,[g['nodes'][i].get('name') for i in n.get('children',[])],n.get('matrix'),n.get('translation'),n.get('rotation'),n.get('scale'),n.get('extras')];graph.append(row)
 def img_name(tex):
  return g['images'][g['textures'][tex['index']]['source']]['name']
 ms={}
 for m in mats:
  t=m.get('pbrMetallicRoughness',{});props={k:v for k,v in m.items() if k not in ('pbrMetallicRoughness','normalTexture','occlusionTexture')}
  props['PBR']={k:dict({kk:vv for kk,vv in x.items() if kk!='index'},image=img_name(x)) if isinstance(x,dict) and 'index' in x else x for k,x in t.items()}
  for k in ('normalTexture','occlusionTexture'):
   if k in m:props[k]=dict({key:v for key,v in m[k].items() if key!='index'},image=img_name(m[k]))
  ms[m['name']]=props
 return {'geometry_uv_normals_tangents_material_winding_1e6':digest(out),'reachable_node_transforms':digest(sorted(graph,key=lambda r:r[0])),'material_parameters_and_named_slots':digest(ms)}
def export_order(g):
 return {'image': [v.get('name') for v in g['images']],'material':[v.get('name') for v in g['materials']],'mesh':[v.get('name') for v in g['meshes']],'node':[v.get('name') for v in g['nodes']]}
