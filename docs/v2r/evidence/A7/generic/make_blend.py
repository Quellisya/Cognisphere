"""Open the deterministic A7 GLB in Blender, preserving the selectable slot meshes and their construction channels.
Usage: blender -b -t 2 --python make_blend.py .  No Cycles, screenshot or GPU work."""
from pathlib import Path
import bpy, json
here=Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
bpy.context.scene.unit_settings.system='METRIC'
bpy.context.scene.unit_settings.scale_length=1
scene=bpy.context.scene
scene.name='A7 Foldleaf | assembled base'
scene.render.fps=24
bpy.ops.import_scene.gltf(filepath=str(here/'foldleaf.glb'),merge_vertices=True)
# glTF animation has independent node translations and scales. Open at the assembled frame.
scene.frame_start=1
scene.frame_end=132
scene.frame_set(128)
m=json.loads((here/'manifest.json').read_text(encoding='utf8'))['entries'][0]
objmap={o.get('stableSlot'):o for o in scene.objects if o.get('stableSlot')}
assert len(objmap)==len(m['slots']), (set(objmap),len(m['slots']))
categories={}
for s in m['slots']:
    ob=objmap[s['id']]
    assert ob.type=='MESH' and len(ob.data.polygons)>0
    typ=s['kind']
    if typ not in categories:
        col=bpy.data.collections.new('A7 · '+typ)
        scene.collection.children.link(col)
        categories[typ]=col
    for col in list(ob.users_collection): col.objects.unlink(ob)
    categories[typ].objects.link(ob)
for f in ['PROMPT.md','generate.mjs','bake.mjs','make_blend.py','manifest.json','checks.json']:
    tx=bpy.data.texts.new(f);tx.write((here/f).read_text(encoding='utf8'))
bpy.context.view_layer.update()
from mathutils import Vector
for area in bpy.context.screen.areas if bpy.context.screen else []:
    if area.type=='VIEW_3D':
        area.spaces.active.region_3d.view_distance=43
        area.spaces.active.region_3d.view_location=(0,0,5)
        area.spaces.active.region_3d.view_rotation=(Vector((0,0,5))-Vector((26,-34,22))).to_track_quat('-Z','Y')
        area.spaces.active.shading.color_type='MATERIAL'
bpy.ops.wm.save_as_mainfile(filepath=str(here/'foldleaf-editable.blend'),compress=True)
print('A7_EDITABLE',len(objmap),sum(len(x.data.polygons) for x in objmap.values()),'triangles',len(bpy.data.actions),'actions',scene.frame_current)
