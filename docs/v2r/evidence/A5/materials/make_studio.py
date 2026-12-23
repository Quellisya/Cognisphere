"""Build native A5 swatch/UV studio and embedded glTF probe; headless CPU. No screenshots used as assets."""
import bpy,sys,math,json,argparse
from pathlib import Path
from mathutils import Vector
HERE=Path(__file__).resolve().parent;sys.dont_write_bytecode=True;sys.path.insert(0,str(HERE))
from blender_materials import make
arg=argparse.ArgumentParser();arg.add_argument('--out',type=Path,default=HERE);arg.add_argument('--samples',type=int,default=20);arg.add_argument('--skip-renders',action='store_true')
a=arg.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []);out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1;sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=a.samples;sc.cycles.seed=71;sc.cycles.use_denoising=True;sc.cycles.max_bounces=5
sc.render.resolution_x=1440;sc.render.resolution_y=900;sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB';sc.render.image_settings.color_depth='8';sc.view_settings.view_transform='AgX'
sc.view_settings.exposure=-.25;sc.world=bpy.data.worlds.new('Studio / neutral indirect');sc.world.use_nodes=True;sc.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.25,.29,.33,1);sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.31
def coll(n):
 c=bpy.data.collections.new(n);sc.collection.children.link(c);return c
P=coll('01 • Palette gallery');U=coll('02 • UV and exposure rig');E=coll('03 • Shared calibration lights');CV=coll('04 • Cameras')
def place(o,c):
 for cc in list(o.users_collection):cc.objects.unlink(o)
 c.objects.link(o);return o
def basic(n,c,r=.56,metal=0.0):
 m=bpy.data.materials.new(n);m.use_nodes=True;bs=m.node_tree.nodes['Principled BSDF'];bs.inputs['Base Color'].default_value=(*c,1);bs.inputs['Roughness'].default_value=r;bs.inputs['Metallic'].default_value=metal;return m
panelmat=basic('Studio interior / charcoal',(0.028,.049,.058),.52,.18);rail=basic('Shadow alloy',(.112,.14,.14),.31,.60);typeink=basic('Index / soft alloy',(.61,.66,.58),.44,.23);groundmat=basic('Platform / muted dark',(.026,.036,.039),.68)
def cube(n,loc,dim,mat,collection,r=.0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=place(bpy.context.object,collection);o.name=n;o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(mat)
 if r:
  f=o.modifiers.new('real edge radius','BEVEL');f.width=r;f.segments=3;f.affect='EDGES';o.modifiers.new('face-weighted normals','WEIGHTED_NORMAL')
 return o
def label(n,loc,txt,sz,col):
 cu=bpy.data.curves.new(n,'FONT');cu.body=txt;cu.size=sz;cu.align_x='CENTER';cu.extrude=.00065;cu.bevel_depth=.00015;o=bpy.data.objects.new(n,cu);col.objects.link(o);o.location=loc;o.rotation_euler.x=math.radians(86);cu.materials.append(typeink);return o
def area(n,loc,focus,e,w,h,tint):
 li=bpy.data.lights.new(n,'AREA');li.energy=e;li.shape='RECTANGLE';li.size=w;li.size_y=h;li.color=tint;o=bpy.data.objects.new(n,li);E.objects.link(o);o.location=loc;o.rotation_euler=(Vector(focus)-o.location).to_track_quat('-Z','Y').to_euler();return o
area('Softbox 01 / long neutral key',(-2.6,-2.2,3.6),(0,0,.38),550,2.65,.88,(.97,.98,1));area('Softbox 02 / narrow rim',(2.8,.30,2.75),(0,0,.45),470,.77,2.55,(.75,.85,1));area('Softbox 03 / small warm kicker',(-.70,1.85,2.4),(0,.2,.5),230,1.42,.62,(1,.84,.60));area('Softbox 04 / card reflection',(1.2,-2.6,.8),(0,0,.32),86,1.66,.21,(1,.92,.76))
cube('All views / floor',(0,0,-.13),(48,48,.18),groundmat,E,.02)
def cam(n,loc,target,ortho):
 cu=bpy.data.cameras.new(n);cu.type='ORTHO';cu.ortho_scale=ortho;cu.clip_start=.02;cu.clip_end=60;o=bpy.data.objects.new(n,cu);CV.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();return o
gc=cam('A / palette',(1.15,-5.5,2.65),(0,.05,.55),4.03);uc=cam('B / seam and weather',(.97,-4.9,2.42),(0,.04,.45),3.26)
def curved(n,x,y,z,width,mat,c,ufirst=.10,vfirst=.13,profile_scale=1):
 prof=[(-.195,.003),(-.065,.003),(-.025,.007),(.005,.020),(.025,.040),(.042,.069),(.051,.105),(.057,.31),(.066,.352),(.09,.377),(.116,.393),(.149,.401),(.203,.401)]
 prof=[(a*profile_scale,b*profile_scale) for a,b in prof];vs=[];fs=[];uvs=[];s=0
 for j,(yy,zz) in enumerate(prof):
  if j:s+=math.dist(prof[j-1],prof[j])
  for side in [0,1]:vs.append((x+(side-.5)*width,y+yy,z+zz));uvs.append((ufirst+width*side,vfirst+s))
  if j:
   k=(j-1)*2;fs.append((k,k+1,k+3,k+2))
 mesh=bpy.data.meshes.new(n);mesh.from_pydata(vs,[],fs);mesh.update();uv=mesh.uv_layers.new(name='UVMap');assert uv.name=='UVMap'
 for f in mesh.polygons:
  f.use_smooth=True
  for l in f.loop_indices:uv.data[l].uv=uvs[mesh.loops[l].vertex_index]
 o=bpy.data.objects.new(n,mesh);c.objects.link(o);mesh.materials.append(mat);o['tile_width_m']=1.;o['uv_mapping']='U = physical width, V = accumulated actual surface arclength'
 so=o.modifiers.new('Backing / actual thickness','SOLIDIFY');so.thickness=.017;so.offset=-1;so.use_even_offset=True
 be=o.modifiers.new('Softened 2.5mm edges','BEVEL');be.width=.0025;be.segments=2
 return o
ids=['M02','M03','M05','M06','M07','M08','M09','M10'];ports=[]
for iy in range(2):
 front=iy==1;yy=-.39 if front else .34;z=.13 if front else .63
 cube('Tier '+str(iy),(0,yy+.07,(z-.047)*.5),(3.61,.57,z+.003),panelmat,P,.029)
 for ix in range(4):
  k=ids[iy*4+ix];xx=(ix-1.5)*.87;mat=make(k,transmissive=(k=='M08'),emissive=(k=='M10'))
  o=curved('Probe '+k,xx,yy,z,.735,mat,P,.13,.14);ports.append(o)
  cube('Caliper base '+k,(xx,yy-.145,z-.008),(.778,.146,.045),rail,P,.007)
  label('Catalog '+k,(xx,yy-.229,z-.013),k,.044,P)
  for j in range(8):
   cube(k+' scale '+str(j),(xx-.310+j*.024,yy-.193,z+.014),(.0016,.011 if j%4 else .021,.0009),typeink,P)
# Separate stress rig. The rear diagnostic surface has geometry/UV split at x=0:
# left spans U=[0,1] and right spans U=[1,2]; tangent/roughness remain continuous.
base=make('M06');protected=make('M06',name='M06.P.covered');dry=make('M06',name='M06.P.outdoor.dry');wet=make('M06',name='M06.P.outdoor.wet',exposure=1)
used=make('M06',name='M06.P.precise-contact',contact=True);wet.use_fake_user=True
cube('Rig upper shelf',(0,.28,.30),(2.24,.53,.59),panelmat,U,.019)
for j in range(2):curved('Seam coupon '+str(j),-.5+j,.24,.61,1.,base,U,j,.13,.74)
label('Rear identity',(0,-.003,.54),'01 / CONTINUOUS 2 m      |      U = 1      |      BRUSH AXIS U',.038,U)
cube('Rig lower shelf',(0,-.39,.045),(2.62,.59,.15),panelmat,U,.019)
outdoor=None
for j,(name,mat) in enumerate([('COVER',protected),('CONTACT',used),('EXPOSED',dry)]):
 xx=(j-1)*.83;o=curved('Front '+name,xx,-.38,.131,.70,mat,U,.15,.16,.84);outdoor=o if j==2 else outdoor
 label('Coupon '+name,(xx,-.697,.088),name,.038,U)
for xx in [-.012,.012]:cube('Seam reference tab',(xx,-.025,.60),(.008,.030,.018),typeink,U,.001)
def show(group,camera):
 P.hide_render=P!=group;U.hide_render=U!=group;P.hide_viewport=P.hide_render;U.hide_viewport=U.hide_render;sc.camera=camera
show(P,gc)
bpy.context.preferences.filepaths.save_version=0;sc.render.filepath='//palette-studio.png';bpy.ops.wm.save_as_mainfile(filepath=str(out/'surface-studio.blend'),compress=True)
# Ship a compact, separate GLB of the eight actual mapped coupons, no labels, rooms, or cameras.
from export_probe import export as export_probe
export_probe(out/'surface-probe.glb')
if not a.skip_renders:
 for name,group,camera,mm in [('palette-studio',P,gc,dry),('calibration-dry',U,uc,dry),('calibration-exposed',U,uc,wet)]:
  show(group,camera);outdoor.data.materials[0]=mm;sc.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
