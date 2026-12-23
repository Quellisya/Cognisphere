"""Verify a REOPENED A4 foldleaf.blend and every review deliverable. SPDX-License-Identifier: Apache-2.0."""
import bpy, json, math, hashlib, struct
from pathlib import Path
from xml.etree import ElementTree as ET
ROOT=Path(__file__).resolve().parent.parent
reg=json.loads((ROOT/'model/camera-register.json').read_text('utf8'))
expected=['01_EXTERIOR_verified','02_SECTION_exploded_parts','03_KNOWLEDGE_STUDIO_independent','04_PLOT_collected_unverified']
assert set(bpy.data.scenes.keys())==set(expected), list(bpy.data.scenes.keys())
assert Path(bpy.data.filepath).resolve()==(ROOT/'model/foldleaf-v01.blend').resolve()
ext,part,space,plot=[bpy.data.scenes[n] for n in expected]
keys='hero front right rear top portal_near window_near parts knowledge pending'.split()
assert set(reg['shots'])==set(keys)
def dims(p):
    with p.open('rb') as f: head=f.read(24)
    assert head[:8]==b'\x89PNG\r\n\x1a\n' and head[12:16]==b'IHDR', p
    return list(struct.unpack('>II',head[16:24]))
def close3(x,y): return all(abs(a-b)<.0001 for a,b in zip(x,y))
for k in keys:
    r=reg['shots'][k]; s=bpy.data.scenes[r['scene']]; cam=s.objects[r['camera']]
    assert cam.type=='CAMERA' and cam.data.type==r['projection'] and close3(cam.location,r['position_m']), k
    assert dims(ROOT/'renders'/(k+'.png'))==r['pixels'],(k,r['pixels'])
for k in ['front','right','rear','top']:
    x=reg['shots'][k];assert x['pixels']==[800,530] and x['ortho_width_m']==36 and x['projection']=='ORTHO'
hc=ext.objects['CAM_hero'];pc=plot.objects['CAM_pending']
assert close3(hc.location,pc.location) and close3(hc.rotation_euler,pc.rotation_euler) and hc.data.lens==pc.data.lens
assert reg['shots']['hero']['pixels']==reg['shots']['pending']['pixels']
def names(s,p):return [o for o in s.objects if o.name.startswith(p)]
assert [len(names(ext,'Leaf%d folded plate'%i)) for i in (1,2,3)]==[1,1,1]
assert len(names(ext,'Back ceramic vent blade'))==2
assert len(names(ext,'P01 door panel'))==2 and len(names(ext,'P01 outer jamb'))==2 and len(names(ext,'W01 laminated leaf'))==4
assert len(names(space,'Standing wave family'))==4
assert len(names(plot,'Salt grasses'))>0 and not any(names(plot,p) for p in ['Leaf','P01','W01','Plot plinth','Foundation course','Approach step','Back ceramic'])
for p in ['Door.1','Door.2','Door.3','Door.4','Door.5','Window.1','Window.2','Window.3','Window.4','Window.5','Window.6']: assert names(part,p),p
meet=[m for m in bpy.data.materials if m.name in reg['palettes'] and m.use_nodes]
assert len(meet)==len(reg['palettes'])==12
assert not list(bpy.data.libraries)
assert not [i for i in bpy.data.images if i.source=='FILE' and len(i.filepath)>0]
# Coordinates are on the exterior stone-jamb front face, within bounds, not distance to an arbitrary camera aim.
samples={'portal_near':(-2.45,-7.75,3.06),'window_near':(9.48,-7.51,3.78)}
dist={k:round(math.dist(reg['shots'][k]['position_m'],v),3) for k,v in samples.items()}
assert all(3<=d<=5 for d in dist.values())
# Compare raw solid cross-sections to diagram coordinates, including the intentionally trimmed glass at local X=1.78.
import ast
from mathutils import Vector
tree=ast.parse((ROOT/'source/make_plates.py').read_text('utf8'))
defs={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('door','window')}
def find_near(pattern,x,y=None):
    matches=names(ext,pattern); assert matches,pattern
    return min(matches,key=lambda a:abs(a.location.x-x)+(abs(a.location.y-y) if y is not None else 0))
def clipbox(o,ox,oy,z):
    verts=[o.matrix_world @ v.co for v in o.data.vertices]
    assert min(v.z for v in verts)<z<max(v.z for v in verts),o.name
    l=max(1.78,min(v.x for v in verts)-ox);r=max(v.x for v in verts)-ox
    b=min(v.y for v in verts)-oy;t=max(v.y for v in verts)-oy
    return (l,b,r-l,t-b)
partsD=[find_near(n,x) for n,x in [('P01 outer jamb',2.60),('P01 inside reveal',2.28),('P01 gasket',2.16),('P01 door panel',1.058),('P01 leaf stile',2.014),('P01 rebated closing shoe',2.105),('P01 fixing channel',2.60)]]
partsW=[find_near(n,7.03+x,(-7.17+y if y is not None else None)) for n,x,y in [('W01 stone reveal',2.51,None),('W01 deep carrier',2.32,None),('W01 rubber gasket',2.21,None),('W01 inner glazing gasket',2.21,None),('W01 laminated leaf',0,.115),('W01 laminated leaf',0,.195)]]
for a,b,ox,oy,z in [('door',partsD,0,-7.18,3.41),('window',partsW,7.03,-7.17,3.53)]:
    assert len(defs[a])==len(b)
    for (_,q,_),o in zip(defs[a],b):
        c=clipbox(o,ox,oy,z)
        assert all(abs(h-j)<.0001 for h,j in zip(q,c)),(o.name,q,c)
# At each selected point, a ray must hit the evaluated bevelled jamb front face. Avoid a nominal corner cut away by bevel.
bpy.context.window.scene=ext
for k,v in samples.items():
    target=Vector(v);start=ext.objects['CAM_'+k].location
    o=(find_near('P01 outer jamb',-2.60) if k=='portal_near' else find_near('W01 stone reveal',9.54))
    tested=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    inv=tested.matrix_world.inverted();a=inv@start;b=inv@target;hit,point,_,_=tested.ray_cast(a,(b-a).normalized(),distance=(b-a).length+.01)
    assert hit and (tested.matrix_world@point-target).length<.001,(k,o.name,hit,point)

plates=['01-form','02-orthographic','03-assemblies','04-sections','05-spaces']
for name in plates: assert dims(ROOT/'plates'/(name+'.png'))==[1664,1120]
svg=ET.parse(ROOT/'plates/04-sections.svg').getroot()
assert svg.tag.split('}')[-1]=='svg'
items=[ROOT/'model/foldleaf-v01.blend',ROOT/'model/camera-register.json',*sorted((ROOT/'renders').glob('*.png')),*sorted((ROOT/'plates').glob('*'))]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
out={'scope':'A4 original design evidence, not runtime/approval','check':'PASS','blender':bpy.app.version_string,'projection':'Camera positions/width, identical hero/plot pose and resolution, source family presence, preverification no building, 10 PNG signatures and dimensions, 5 boards and SVG XML, external data paths checked from reopened file. Numeric checks alone do not certify appearance.','scene_objects':{s.name:len(s.objects) for s in [ext,part,space,plot]},'registered_material_count':len(meet),'linked_libraries':len(bpy.data.libraries),'file_image_dependencies':0,'dimensions':{k:reg['shots'][k]['pixels'] for k in keys},'section_to_model_solids_checked':13,'bevelled_jamb_raycast_confirmed':True,'camera_to_jamb_m':dist,'jamb_surface_sample_m':samples,'relative_file_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in items}}
(ROOT/'model/checks.json').write_text(json.dumps(out,indent=2)+'\n','utf8')
print('FOLDLEAF VERIFIED',out['scene_objects'],dist,len(items),'hashed')

