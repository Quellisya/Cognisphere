"""blender.exe -b -t 2 -P <absolute path to this script>. No renderer launched."""
import bpy,sys,math,json,pathlib,tempfile,hashlib,time
sys.dont_write_bytecode=True
P=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(P))
import model,assemble
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.context.scene.unit_settings.system='METRIC';model.build()
# Only small grilles/fasteners disappear at far LOD; never hide glass, the public room or core.
trim=model.Batch('TC.15.NearServiceTrim',3)
for sign in [-1,1]:
 for i in range(8):
  x=sign*13.5+(i-3.5)*.87;trim.cyl(x,39.05,7.0,.095,.1,'bronze',8)
 for i in range(11):
  x=sign*9.25+(i-5)*.6;trim.box(x,-32.15,8.6,.32,.2,.13,'bronze',.03)
trim.make()
with tempfile.TemporaryDirectory(prefix='cognisphere-tidecourt-') as tmp:
 add=pathlib.Path(tmp)/'site.glb';bpy.ops.export_scene.gltf(filepath=str(add),export_format='GLB',export_extras=True,export_yup=True,export_animations=False,export_cameras=False,export_lights=False)
 assemble.build(add,P/'meridian-court.glb')
# Keep original polygonal, named site geometry in a dedicated editable collection; append
# exact A5 runtime parent/frames. High-model bearings remain editable in the linked source.
native=list(bpy.context.scene.objects)
def collection(name):
 c=bpy.data.collections.new(name);bpy.context.scene.collection.children.link(c);return c
site=collection('A7 / Tidal Court - editable polygon modules')
for o in native:
 for c in list(o.users_collection):c.objects.unlink(o)
 site.objects.link(o)
bpy.ops.import_scene.gltf(filepath=str(assemble.A5/'landmark-junction.glb'))
core=collection('A5 / Mechanical assembly - frozen coordinates')
for o in list(bpy.context.scene.objects):
 if o in native:continue
 for c in list(o.users_collection):c.objects.unlink(o)
 core.objects.link(o)
# Set custom properties for editable construction states, sockets and loop speeds.
entry=json.loads((P/'manifest.json').read_text('utf8'))['entries'][0]
for p in entry['parts']:
 o=bpy.data.objects.get(p['node'])
 if o:o['assembly_stage']=p['stage'];o['inspection_offset_yup']=p['explode']
for loop in entry['loops']:
 o=bpy.data.objects.get(loop['node'])
 if o:o['operating_axis_gltf']=loop['axis'];o['radians_per_second']=loop['radiansPerSecond']
sc=bpy.context.scene;sc['asset_id']='landmark.ai.core';sc['unit']='m';sc['motion_source']='assemble.py builds assemble & operate clips for GLB; transforms remain at installed state in this editable source.'
bpy.ops.file.pack_all();bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(P/'meridian-court.blend'),compress=True)
print('TIDECOURT COMPLETE', len(list(bpy.context.scene.objects)))
