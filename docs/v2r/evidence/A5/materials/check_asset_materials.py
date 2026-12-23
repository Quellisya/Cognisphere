"""Check source-image identity of actual rendered primitives, not material labels; no network."""
from pathlib import Path
import io,json,hashlib,argparse
from PIL import Image
from verify_kit import glb
HERE=Path(__file__).resolve().parent
def pix(blob):
 with Image.open(io.BytesIO(blob)) as i:return (i.width,i.height,hashlib.sha256(i.convert('RGB').tobytes()).hexdigest())
def scan(p,maps):
 g,bb=glb(p);images={};scene=g['scenes'][g.get('scene',0)];nodes=g['nodes'];visited=set();stack=list(scene.get('nodes',[]));prims=[]
 while stack:
  n=stack.pop()
  if n in visited:continue
  visited.add(n);nd=nodes[n];stack.extend(nd.get('children',[]))
  if 'mesh' in nd:
   for pr in g['meshes'][nd['mesh']]['primitives']:prims.append((nd.get('name',str(n)),pr))
 uses={}
 for n,pr in prims:
  if 'material' not in pr:continue
  ix=pr['material'];uses.setdefault(ix,[]).append((n,pr['attributes']))
 for idx,im in enumerate(g.get('images',[])):
  if 'bufferView' not in im:raise ValueError(str(p)+': image is not embedded')
  vw=g['bufferViews'][im['bufferView']];start=vw.get('byteOffset',0);images[idx]=pix(bb[start:start+vw['byteLength']])
 out={}
 for ix,uses_ix in uses.items():
  mat=g['materials'][ix];r=mat.get('pbrMetallicRoughness',{});hits={}
  for role,slot in [('basecolor',r.get('baseColorTexture')),('normal',mat.get('normalTexture')),('orm',r.get('metallicRoughnessTexture'))]:
   if not slot:continue
   tex=g['textures'][slot['index']];im=tex.get('source');hits[role]=maps.get((role,images.get(im))) if im is not None else None
  same_set=all(hits.get(r) for r in ['basecolor','normal','orm']) and len(set(hits.values()))==1
  if not any(hits.values()):continue
  ao=mat.get('occlusionTexture',{}).get('index')==r.get('metallicRoughnessTexture',{}).get('index') and 'occlusionTexture' in mat
  out[mat['name']]={'image_source_ids':hits,'all_three_raw_pixels_match_one_family':bool(same_set),'uses_orm_for_occlusion':bool(ao),'normal_strength':mat.get('normalTexture',{}).get('scale',1),'visible_mesh_nodes':[u[0] for u in uses_ix],'all_used_prims_have_uv0':all('TEXCOORD_0' in u[1] for u in uses_ix),'all_used_prims_have_tangents':all('TANGENT' in u[1] for u in uses_ix)}
 confirmed=sorted({m['image_source_ids']['basecolor'] for m in out.values() if m['all_three_raw_pixels_match_one_family'] and m['all_used_prims_have_uv0'] and m['uses_orm_for_occlusion']})
 return {'file':str(p.relative_to(HERE.parent)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'all_scene_primitive_count':len(prims),'visible_embedded_three_map_families':confirmed,'matched_materials':out}
def main():
 a=argparse.ArgumentParser();a.add_argument('--asset',action='append',type=Path,required=True);a.add_argument('--out',type=Path);args=a.parse_args()
 db=json.loads((HERE/'family.json').read_text(encoding='utf8'));m={}
 for k,rec in {**db['materials'],**db['variants']}.items():
  for role,file in rec['maps'].items():m[(role,pix((HERE/file['file']).read_bytes()))]=k
 docs=[scan(x.resolve(),m) for x in args.asset]
 if args.out:args.out.write_text(json.dumps({'surface_kit':db['id']+'@'+db['version'],'how':'reachable scene node/primitive and all 3 texture slots; decode and compare every RGB pixel, flags report glTF usage','assets':docs},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 for row in docs:print(row['file'],row['sha256'],row['visible_embedded_three_map_families'])
 assert all(r['visible_embedded_three_map_families'] for r in docs),'An asset has no live surface-kit material with all three source maps'
if __name__=='__main__':main()
