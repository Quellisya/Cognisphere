"""Export-only UV fix for real bevel edges of the meter swatches; does not alter saved geometry or renders.
Blender's procedural wall/bevel faces sometimes inherit collinear UVs. Rebuild the *same evaluated triangles*
in stable order. Use physical along-sheet UVs or an isometric metric chart on returns. Project-original.
"""
import bpy,math
from mathutils import Vector
from pathlib import Path
PRO=[(-.195,.003),(-.065,.003),(-.025,.007),(.005,.020),(.025,.040),(.042,.069),(.051,.105),(.057,.31),(.066,.352),(.09,.377),(.116,.393),(.149,.401),(.203,.401)]
def R(p):return tuple(round(float(x),7) for x in p)
def closest(y,z):
 near=(1e100,0.);s=0.
 for a,b in zip(PRO,PRO[1:]):
  dy=b[0]-a[0];dz=b[1]-a[1];ll=dy*dy+dz*dz;L=math.sqrt(ll);u=min(1.,max(0.,((y-a[0])*dy+(z-a[1])*dz)/ll));dd=(y-a[0]-u*dy)**2+(z-a[1]-u*dz)**2;near=min(near,(dd,s+u*L));s+=L
 return near[1]
def metric_clone(o,org):
 dep=bpy.context.evaluated_depsgraph_get();src=bpy.data.meshes.new_from_object(o.evaluated_get(dep),preserve_all_data_layers=True,depsgraph=dep);src.calc_loop_triangles()
 triangles=[];xx,yy,zz=org
 for t in src.loop_triangles:
  tri=[(R(src.vertices[src.loops[j].vertex_index].co),R(src.corner_normals[j].vector)) for j in t.loops]
  tri=min(tri,tri[1:]+tri[:1],tri[2:]+tri[:2]);p=[Vector(v[0]) for v in tri];n=(p[1]-p[0]).cross(p[2]-p[0]);ar=n.length
  if ar<1e-13:continue
  n.normalize();uv=[(.13+q.x-(xx-.735/2),.14+closest(q.y-yy,q.z-zz)) for q in p]
  a,b,c=uv;ratio=abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/ar
  if abs(n.x)>.28 or ratio<.71 or ratio>1.32:
   # Surface is a vertical return/end or a bevel. Use a non-collinear planar chart in metres.
   aim=Vector((1,0,0)) if abs(n.x)<.88 else Vector((0,1,0));tu=(aim-n*aim.dot(n)).normalized();tv=n.cross(tu).normalized()
   origin=Vector(org);uv=[(.13+(q-origin).dot(tu),.14+(q-origin).dot(tv)) for q in p]
  triangles.append(tuple((k[0],k[1],R(t)) for k,t in zip(tri,uv)))
 triangles.sort();p=[];n=[];uv=[];faces=[]
 for tri in triangles:
  s=len(p);faces.append((s,s+1,s+2))
  for co,no,tx in tri:p.append(co);n.append(no);uv.append(tx)
 me=bpy.data.meshes.new(o.name+' / explicit metric bevel UV0');me.from_pydata(p,[],faces);me.update();me.materials.append(o.data.materials[0]);ly=me.uv_layers.new(name='UVMap')
 for f in me.polygons:
  f.use_smooth=True
  for q in f.loop_indices:ly.data[q].uv=uv[me.loops[q].vertex_index]
 me.normals_split_custom_set(n);new=bpy.data.objects.new(o.name+' / meter-space',me);bpy.context.scene.collection.objects.link(new)
 for k,v in o.items():new[k]=v
 new['bevel_uv']='explicit nondegenerate sidewall charts in metres';bpy.data.meshes.remove(src)
 return new
def export(out):
 ids=['M02','M03','M05','M06','M07','M08','M09','M10'];obs=[]
 for i,k in enumerate(ids):
  iy,ix=divmod(i,4);obs.append(metric_clone(bpy.data.objects['Probe '+k],((ix-1.5)*.87,-.39 if iy else .34,.13 if iy else .63)))
 bpy.ops.object.select_all(action='DESELECT')
 for ob in obs:ob.select_set(True)
 bpy.context.view_layer.objects.active=obs[0]
 bpy.ops.export_scene.gltf(filepath=str(Path(out).resolve()),export_format='GLB',use_selection=True,export_apply=True,export_texcoords=True,export_normals=True,export_tangents=True,export_materials='EXPORT',export_extras=True,export_yup=True,export_cameras=False,export_lights=False)
 for o in obs:
  me=o.data;bpy.data.objects.remove(o,do_unlink=True);bpy.data.meshes.remove(me)
