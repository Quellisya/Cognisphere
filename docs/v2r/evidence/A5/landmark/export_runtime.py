"""Standalone clean exporter. Only standard library and bundled Blender I/O; reads packed textures in the open .blend."""
from pathlib import Path
import sys,bpy,argparse
def run(out):
 rt=bpy.data.collections.get('A5_LANDMARK_RUNTIME');hp=bpy.data.collections.get('A5_LANDMARK_HIGH')
 if rt is None or hp is None:raise RuntimeError('Open the authentic A5 landmark .blend before exporting')
 old=(rt.hide_viewport,rt.hide_render,hp.hide_viewport,hp.hide_render);rt.hide_viewport=False;rt.hide_render=False;hp.hide_viewport=True;hp.hide_render=True
 view=bpy.context.view_layer;view.update()
 bpy.ops.object.select_all(action='DESELECT')
 for o in rt.objects:o.hide_set(False);o.select_set(True)
 view.objects.active=next(o for o in rt.objects if o.name=='LM.RT.Asset')
 out=Path(out).resolve();out.parent.mkdir(parents=True,exist_ok=True)
 if any(im.source=='FILE' and im.users and im.packed_file is None for im in bpy.data.images):raise ValueError('Disallowed unpacked file dependency')
 result=bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',export_yup=True,export_texcoords=True,export_normals=True,export_tangents=True,export_extras=True,use_selection=True,export_apply=True,export_animations=False,export_cameras=True,export_lights=False,export_materials='EXPORT',export_image_format='AUTO',export_keep_originals=False,export_copyright='Cognisphere project-original assets; repository Apache-2.0; no external models or images.')
 rt.hide_viewport,rt.hide_render,hp.hide_viewport,hp.hide_render=old;view.update()
 if 'FINISHED' not in result or not out.is_file():raise RuntimeError('No GLB output')
 print('A5 EXPORT',out,out.stat().st_size,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',required=True);av=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [];run(p.parse_args(av).out)
