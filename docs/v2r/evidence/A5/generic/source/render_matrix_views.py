"""Render the actual research instance from the same fixed cameras as the web viewer. Apache-2.0."""
from pathlib import Path
import bpy,sys,json,hashlib,argparse
from mathutils import Vector
d=Path(__file__).resolve().parents[1];a=argparse.ArgumentParser();a.add_argument('--samples',type=int,default=16);a.add_argument('--threads',type=int,default=2);a.add_argument('--no-render',action='store_true');args=a.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
p=json.loads((d/'runtime/matrix-research-entry.json').read_text(encoding='utf8'));rec=p['attachments'][0];sc=bpy.context.scene;runtime=bpy.data.scenes['A5_GLB_RUNTIME_ONLY'];assert sc.get('asset_id')==p['template']['asset_id']
# Import the corresponding original editable marker, not a near substitute or a 2D label.
with bpy.data.libraries.load(str(d/'model/matrix-marker.blend'),link=False) as (lib,added):
    assert 'MATRIX_identity' in lib.collections;added.collections=['MATRIX_identity']
sc.collection.children.link(added.collections[0]);marker=added.collections[0].objects['MatrixResearchRoot']
anchor=sc.objects[rec['socket_id']];X,Y,Z=rec['translation_gltf_m'];marker.parent=anchor;marker.location=(X,-Z,Y);marker.rotation_euler=(0,0,0);marker.scale=rec['scale']
bpy.context.view_layer.update()
world=marker.matrix_world.translation;worldg=(world.x,world.z,-world.y)
assert (Vector(worldg)-Vector(rec['world_origin_gltf_m'])).length<5e-6
assert sc.objects.get('MatrixObservationPlate') and len([o for o in sc.objects if o.name.startswith('MatrixCell.')])==12
assert (Vector(runtime.objects['P01_RightLeaf'].location)-anchor.location).length<1.e-6
sc.cycles.device='CPU';sc.cycles.samples=args.samples;sc.render.threads_mode='FIXED';sc.render.threads=min(4,max(1,args.threads));sc.render.resolution_x=960;sc.render.resolution_y=640;sc.render.resolution_percentage=100
sump={'id':p['instance_id'],'marker_origin_actual_gltf_m':list(worldg),'template_native_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),'editable_high_signature':runtime['high_signature'],'marker_native_sha256':hashlib.sha256((d/'model/matrix-marker.blend').read_bytes()).hexdigest(),'marker_glb_sha256':rec['sha256'],'preset_sha256':hashlib.sha256((d/'runtime/matrix-research-entry.json').read_bytes()).hexdigest(),'attachment_count':1,'visible_matrix_cell_meshes':12,'source':'genuine base native geometry + attached original marker native collection, matching the browser instance preset','shots':{}}
from bpy_extras.object_utils import world_to_camera_view
for k in ['front','oblique']:
    cam=sc.objects['CAM_'+k];sc.camera=cam;dg=bpy.context.evaluated_depsgraph_get()
    role=sc.objects['MatrixObservationPlate']
    points=[world_to_camera_view(sc,cam,role.matrix_world@Vector(c)) for c in role.bound_box]
    xs=[pt.x*960 for pt in points];ys=[(1-pt.y)*640 for pt in points]
    marker_rect=[round(min(xs),1),round(min(ys),1),round(max(xs),1),round(max(ys),1)]
    hit,hp,_,_,ob,_=sc.ray_cast(dg,cam.location,(cam.rotation_euler.to_quaternion()@Vector((0,0,-1))).normalized(),distance=125)
    assert hit
    fp=d/'renders'/('research-'+k+'.png');item={'clipped_projection_marker_plate_px':marker_rect,'centre_ray_part':ob.name,'centre_ray_m':round((hp-cam.location).length,5),'camera':cam.name,'pixel_size':[960,640],'samples':sc.cycles.samples,'device':'CPU'}
    if not args.no_render:
        sc.render.filepath=str(fp);bpy.ops.render.render(write_still=True);item['png']=fp.name;item['sha256']=hashlib.sha256(fp.read_bytes()).hexdigest()
    sump['shots'][k]=item;print('MATRIX COMPOSITION',k,item,flush=True)
if not args.no_render:(d/'renders/research-register.json').write_text(json.dumps(sump,indent=2)+'\n','utf8')

