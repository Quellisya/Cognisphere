"""Meridian Loom A5: fresh authored asset creation, split high/runtime. Blender 5.3.1."""
from pathlib import Path
import os,sys,argparse,json,math
HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE))
from geom_ops import *
from bearing import wheel
from scaffold import skyline,core_shell,context_supports
from finishes import prepare
from export_runtime import run as export
argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);ap.add_argument('--materials',type=Path,default=HERE.parent/'materials');ap.add_argument('--renders',default='none');ap.add_argument('--cpu',action='store_true');ap.add_argument('--runtime-detail',choices=('inspection','distance'),default='inspection')
args=ap.parse_args(argv);out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1.;sc.render.engine='CYCLES'
sc.render.resolution_x=1280;sc.render.resolution_y=800;sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB';sc.render.image_settings.color_depth='8';sc.view_settings.view_transform='AgX';sc.view_settings.look='None';sc.view_settings.exposure=0;sc.render.threads_mode='FIXED';sc.render.threads=2
sc.cycles.samples=32;sc.cycles.use_denoising=True
dev='CPU'
if not args.cpu:
 try:
  pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type='OPTIX';devices=pref.get_devices_for_type('OPTIX')
  if any(x.type=='OPTIX' for x in devices):
   for device in devices:device.use=device.type=='OPTIX'
   sc.cycles.device='GPU';dev='OptiX '+','.join(x.name for x in devices if x.type=='OPTIX')
 except (RuntimeError,TypeError):pass
palette=prepare(args.materials);print('A5 DEVICE',dev,flush=True)
def collection(name):
 c=bpy.data.collections.new(name);sc.collection.children.link(c);return c
class Builder:
 def __init__(self,high):
  self.hi=high;self.inspection=args.runtime_detail=='inspection';self.pre='LM.'+('HI.' if high else 'RT.');self.col=collection('A5_LANDMARK_'+('HIGH' if high else 'RUNTIME'));self.root=empty(self.pre+'Asset',self.col,extras={'asset_id':'landmark.ai.core.ring-bay','parent_asset_id':'landmark.ai.core','asset_version':'0.1.0','axis_blender':'Z-up metres; south is -Y','phase':'A5 production sample; not G0'})
 def place(self,k,buf,parent,detail,bevel=0,smoothing=True):
  return buf.object(self.pre+k,self.col,parent,palette,bevel,smoothing,{'part_id':'landmark.ai.core.ring-bay.'+k,'tier':'high' if self.hi else 'runtime','assembly':detail,'uv_contract':'UV0; hard-surface face-wise dominant-plane physical metre tile; true geometry borders'})
H=Builder(True);R=Builder(False)
for a in (H,R):
 print('A5 CONSTRUCT',a.pre,flush=True);r=skyline(a);core,cp,nr=core_shell(a);pivot,P,Q=context_supports(a);wheel(a,pivot)
 # Mechanical anchors do not acquire knowledge ownership or learning state.
 for key,xyz,sem in [('plinth',(0,0,0),'mount plane; geometric zero'),('pick',P,'select same landmark identity'),('focus',P+Q@V((.30,-4.49,.88)),'mechanical detail, not a knowledge object'),('return',(-70,-190,70),'spatial overview return hint'),('energy',cp,'local diagnostic port, not universe cognitive core')]:
  empty(a.pre+'Anchor.'+key,a.col,a.root,xyz,extras={'stable_id':'landmark.ai.core.ring-bay.anchor.'+key,'role':sem})
# Bake only the separate runtime tier: preserve art-directed high modifiers. The exported triangles
# have explicit non-degenerate metric UVs for glTF MikkTSpace, including thin bevels and caps.
def bake_rt(B):
 bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
 dropped=0;fixed_uv=0
 for ob in list(B.col.objects):
  if ob.type!='MESH':continue
  old=ob.data;ev=ob.evaluated_get(dg);mesh=bpy.data.meshes.new_from_object(ev,preserve_all_data_layers=True,depsgraph=dg)
  ob.modifiers.clear();ob.data=mesh;bpy.data.meshes.remove(old);mesh.name=ob.name
  bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY',ngon_method='BEAUTY')
  def numerical_sliver(q):
   # BMesh calc_area is float; explicitly work on stored vertex positions in double.
   a,b,c=[tuple(v.co) for v in q.verts];u=tuple(x-y for x,y in zip(b,a));v=tuple(x-y for x,y in zip(c,a))
   normal=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]);area2=math.hypot(*normal)
   return area2<2.e-12 or (area2<2.e-8 and area2<max(math.dist(a,b),math.dist(a,c),math.dist(b,c))*1.e-6)
  flat=[q for q in bm.faces if numerical_sliver(q)];dropped+=len(flat)
  if flat:bmesh.ops.delete(bm,geom=flat,context='FACES')
  bm.to_mesh(mesh);bm.free();mesh.update()
  uv=mesh.uv_layers.active;vv=mesh.vertices;ll=mesh.loops
  for face in mesh.polygons:
   loops=list(face.loop_indices);uu=[uv.data[i].uv.copy() for i in loops];p=uu[1]-uu[0];q=uu[2]-uu[0]
   if abs(p.x*q.y-p.y*q.x)>1.e-10:continue
   n=face.normal;a=max(range(3),key=lambda k:abs(n[k]));sign=1 if n[a]>=0 else -1
   co=[vv[ll[i].vertex_index].co.copy() for i in loops];base=co[0]
   for li,v in zip(loops,co):
    x,y,z=v-base;uv.data[li].uv=(sign*y,z) if a==0 else ((-sign*x,z) if a==1 else (sign*x,y))
   fixed_uv+=1
  mesh.update()
 return {'zeroAreaGeometryRemoved':dropped,'bevelUVsReprojected':fixed_uv}
uvfix=bake_rt(R)
from calibrated_uv import table as apply_uv_chart
apply_uv_chart('apply',HERE/'bevel-uv.cal')
setc=collection('A5_RENDER_STUDIO');world=bpy.data.worlds.new('A5 Noon | neutral sky');sc.world=world;world.use_nodes=True;bg=world.node_tree.nodes['Background'];bg.inputs['Color'].default_value=(.72,.72,.72,1);bg.inputs['Strength'].default_value=.36
sun=bpy.data.lights.new('A5 noon (-5,-7,+9)','SUN');sun.energy=2.4;sun.color=(1,1,1);sun.angle=math.radians(4)
so=bpy.data.objects.new('A5 Noon sun',sun);setc.objects.link(so);so.location=(-50,-70,90);so.rotation_euler=(-V(so.location)).to_track_quat('-Z','Y').to_euler()
# A neutral light booth is paired with a shared day-light. No decorative HDRI or ground is exported.
# Soft fill cards simulate broad studio reflections for source macro; approximate in viewer with neutral environment.
def area(name,pos,target,power,size):
 l=bpy.data.lights.new(name,'AREA');l.energy=power;l.shape='DISK';l.size=size;l.color=(1,1,1);o=bpy.data.objects.new(name,l);setc.objects.link(o);o.location=pos;o.rotation_euler=(V(target)-V(pos)).to_track_quat('-Z','Y').to_euler()
area('Neutral reflection card',(-19,-22,50),P,1800,14)
a_dim=1.6
def gl(v):return [round(q,7)for q in (v[0],v[2],-v[1])]
def vec(q):return [round(float(x),7) for x in q]
def cam(name,pos,target,fovy,col,owned=None,near=.035):
 data=bpy.data.cameras.new(name);data.type='PERSP';data.sensor_fit='HORIZONTAL';data.sensor_width=36;data.lens=36/(2*a_dim*math.tan(math.radians(fovy)/2));data.clip_start=near;data.clip_end=600
 obj=bpy.data.objects.new(name,data);col.objects.link(obj);obj.parent=owned;obj.location=V(pos);unit=(V(target)-V(pos)).normalized();quat=unit.to_track_quat('-Z','Y');obj.rotation_euler=quat.to_euler()
 return obj,quat@V((0,1,0))
H.col.hide_viewport=False;R.col.hide_viewport=True;R.col.hide_render=True
bpy.context.view_layer.update();deps=bpy.context.evaluated_depsgraph_get()
def near_point(kind,aim,outward,dist,fovy,expect):
 outward=V(outward).normalized()
 hit,loc,normal,ix,obj,m=sc.ray_cast(deps,V(aim)+outward*4.0,-outward,distance=8.0)
 if not hit or not obj.name.startswith('LM.HI.'+expect):raise RuntimeError(f'{kind} probe expected {expect}, hit '+str(getattr(obj,'name',None)))
 pos=loc+outward*dist; good,h2,n2,face2,ob2,m2=sc.ray_cast(deps,pos,-outward,distance=dist+.05)
 if not good or (h2-loc).length>.0015:raise RuntimeError(kind+' 1m central ray intercepted')
 c,up=cam('Source.'+kind,pos,loc,fovy,setc)
 cr,up2=cam('LM.RT.camera.'+kind,pos,loc,fovy,R.col,R.root);cr['preset_id']=kind
 rec={'id':kind,'units':'m','projection':'perspective','aspect':a_dim,'fovYDegrees':fovy,'fovXDegrees':round(math.degrees(2*math.atan(a_dim*math.tan(math.radians(fovy)/2))),6),'near':.035,'far':600,'surfaceDistanceM':round((pos-loc).length,6),'expectedRuntimeNode':obj.name.replace('LM.HI.','LM.RT.'),'highHitNode':obj.name,'camera':gl(pos),'target':gl(loc),'normal':gl(normal.normalized()),'up':gl(up),'direction':gl(-outward),'gltfCoordinateSystem':'Y-up, right-handed; [x,z,-y] of Blender','blenderWorld':{'camera':vec(pos),'target':vec(loc),'normal':vec(normal.normalized()),'up':vec(up),'ray':vec(-outward)},'width':1280,'height':800,'sourceFile':('source-'+kind+'.png')}
 return c,rec
# Inspection patch combines stamped ID, terminal of scale, socketed outer-fastener and nested shoulder.
aim=P+Q@V((.226,-4.472,.862))
cameras={};data=[]
for name,aim1,axis,dist,fovy,expect in [
 ('v08-front',aim,Q@V((0,-1,0)),1.0,51.0,'E1.Front.'),
 ('v08-oblique',aim,Q@V((.50,-.825,.259)),1.0,51.0,'E1.Front.'),
 ('ring-splice',V((45.62*cos(math.radians(308.2)),-2.75,55+45.62*sin(math.radians(308.2)))),V((.215,-.948,.235)),2.35,48.0,'R01.'),
 ('core-port',cp+nr*.20,nr+V((.16,0,.12)),2.8,49.0,'Core.'),
]:
 c,meta=near_point(name,aim1,axis,dist,fovy,expect);cameras[name]=c;data.append(meta)
overview,up=cam('Source.assembly',(-62,-199,67),(0,0,49),36.0,setc,near=.16);cameras['assembly']=overview
assembly_detail,up=cam('Source.service-context',P+V((8.8,-17.2,7.4)),P+V((0,-1.4,.35)),32.0,setc,near=.08);cameras['service-context']=assembly_detail
# A short editable studio ground, never in the RT selection.
ground=Part();ground.box((0,0,-.82),(2000,2000,1.5),'STONE');floor=ground.object('A5_DayGround',setc,None,palette,0,False)
sc.camera=cameras['v08-front'];sc['source_version']='landmark.ai.core.ring-bay@0.1.0';sc['up_axis']='meter +Z';sc['A5']='original offline high and export-ready runtime. Not engine acceptance.'
bpy.context.preferences.filepaths.save_version=0
for screen in bpy.data.screens:
 for ar in screen.areas:
  if ar.type=='VIEW_3D':
   s=ar.spaces.active;s.overlay.show_overlays=False;s.shading.color_type='MATERIAL';s.region_3d.view_distance=4;s.region_3d.view_location=aim;s.region_3d.view_perspective='CAMERA'
def stats(B):
 B.col.hide_viewport=False;bpy.context.view_layer.update();d=bpy.context.evaluated_depsgraph_get();unique=set();ntri=0;verts=0;objects=0;zeroUV=0
 for ob in B.col.objects:
  if ob.type!='MESH':continue
  objects+=1;eo=ob.evaluated_get(d);mm=eo.to_mesh(preserve_all_data_layers=True,depsgraph=d);mm.calc_loop_triangles();ntri+=len(mm.loop_triangles);verts+=len(mm.vertices)
  if not mm.uv_layers:zeroUV+=1
  unique.add(ob.data.name);eo.to_mesh_clear()
 return {'meshObjects':objects,'uniqueMeshDatablocks':len(unique),'evaluatedTriangles':ntri,'evaluatedVertexSum':verts,'uvMissingMeshes':zeroUV}
hstats=stats(H);rstats=stats(R);R.col.hide_viewport=True;H.col.hide_viewport=False;H.col.hide_render=False;R.col.hide_render=True
bpy.context.view_layer.update()
cams={'asset':'landmark.ai.core.ring-bay@0.1.0','presets':data,'lighting':{'sunDirectionToLightBlender':[-5,-7,9],'sunDirectionToLightGltf':[-5,9,7],'sunWattsPerSquareMeter':2.4,'sunAngularDiameterDegrees':4,'sunColorLinear':[1,1,1],'worldColorLinear':[.72,.72,.72],'worldStrength':.36,'sourceNeutralAreaCard':{'posBlender':[-19,-22,50],'targetBlender':vec(P),'watts':1800,'diameterM':14},'viewTransform':'AgX','look':'None','exposureEV':0}}
(out/'cameras.json').write_text(json.dumps(cams,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
modules={'schema':'0.1.0','id':'landmark.ai.core.ring-bay','parent':'landmark.ai.core','semantics':'city central mechanical landmark only; not universe root or domain management star','base':'974bdc1d03133f17378ab19717e7edb1be18a091','software':bpy.app.version_string,'unit':'metre','space':'Blender +Z / glTF Y-up [x,z,-y]','high':hstats,'runtime':rstats,'runtimePreparation':uvfix,'runtimeDetail':args.runtime_detail,'runtimeDetailPolicy':'inspection front E1 only: 72-sided circular screw heads (physical 6-sided drives), 96-sided washers, 192/128-sided cover profiles, true recessed split weather seals; distance retains original lighter front','bearingCenterBlender':vec(P),'bearingCenterGltf':gl(P),'mainRotorCenterGlTF':[0,55,0],'wheelRadius':2.04,'ringEnvelopeRadii':[44.2,48.0],'crew':'Cognisphere A5 original','packedImages':[{'image':im.name,'w':im.size[0],'h':im.size[1],'sha256OriginalPNG':im.get('kit_map_sha256','')}for im in sorted(bpy.data.images,key=lambda q:q.name) if im.packed_file],'runtimeModules':[{'node':o.name,'parent':o.parent.name if o.parent else None,'type':o.type,'localOrigin':vec(o.location),'worldBlender':vec(o.matrix_world.translation),'worldGltf':gl(o.matrix_world.translation),'part':o.get('part_id') or o.get('stable_id') or o.get('module_id') or o.get('asset_id') or None,'assembly':o.get('assembly') or o.get('role') or o.get('motion') or None} for o in sorted(R.col.objects,key=lambda x:x.name)]}
(out/'modules.json').write_text(json.dumps(modules,indent=2)+'\n',encoding='utf-8')
print('A5 METRICS',hstats,rstats,flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'meridian-junction-high.blend'),compress=True)
export(out/'landmark-junction.glb')
choice=list(cameras) if args.renders=='all' else [] if args.renders=='none' else args.renders.split(',')
for k in choice:
 sc.camera=cameras[k];sc.render.filepath=str(out/('source-'+k+'.png'));print('A5 RENDER',k,flush=True);bpy.ops.render.render(write_still=True)
print('A5 COMPLETE',flush=True)
