"""Clean export of the detachable matrix plaque from its already-authored .blend."""
import bpy,sys
from pathlib import Path
args=sys.argv[sys.argv.index('--')+1:];assert len(args)==1
sc=bpy.context.scene;coll=bpy.data.collections['MATRIX_identity']
assert 'MatrixResearchRoot' in coll.objects
bpy.ops.object.select_all(action='DESELECT')
for obj in coll.objects:obj.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(Path(args[0]).resolve()),use_selection=True,export_format='GLB',export_yup=True,export_apply=True,export_texcoords=False,export_extras=True,export_materials='EXPORT',export_cameras=False,export_lights=False,export_animations=False)
