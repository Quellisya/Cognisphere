"""Independently re-export the editable research identity (no textures, fonts, external assets). Apache-2.0."""
from pathlib import Path
import bpy,argparse,sys,hashlib
p=argparse.ArgumentParser();p.add_argument('--out',required=True);args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
sc=bpy.context.scene;assert sc.name=='matrix_research_identity_authoring';col=bpy.data.collections['MATRIX_identity']
assert sc.objects['MatrixResearchRoot']['stable_id']=='math.matrix-multiplication.research-center.identity'
assert sum(x.type=='MESH' and x.name.startswith('MatrixCell.') for x in col.objects)==12 and not list(bpy.data.libraries)
dest=Path(args.out).resolve();dest.parent.mkdir(parents=True,exist_ok=True)
for o in list(sc.objects):o.select_set(o.name in col.objects)
bpy.ops.export_scene.gltf(filepath=str(dest),use_selection=True,export_format='GLB',export_yup=True,export_apply=True,export_texcoords=False,export_extras=True,export_materials='EXPORT',export_cameras=False,export_lights=False,export_animations=False)
print('CLEAN RESEARCH PLATE',hashlib.sha256(dest.read_bytes()).hexdigest(),flush=True)

