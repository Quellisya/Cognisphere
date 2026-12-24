"""Blender 5.3.1, background -t 2. Build two real north-feed configurations."""
from pathlib import Path
import bpy,sys,math
sys.dont_write_bytecode=True
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P))
import model,cartridge_manifest
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.context.scene.unit_settings.system='METRIC';model.materials()
def barrel(b,x,y,z,r,lenx,m,n=16):
 p=[(x+d,y+r*math.cos(2*math.pi*j/n),z+r*math.sin(2*math.pi*j/n)) for d in (-lenx/2,lenx/2) for j in range(n)];b.poly(p,[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],m)
objs=[]
for kind in ('bypass','exchanger'):
 b=model.Batch('TC.Cartridge.'+kind,3)
 b.box(0,0,0,5.35,2.52,.22,'basalt',.22);b.box(0,0,.22,4.75,2.13,.12,'bronze',.15)
 for x in (-1.88,1.88):b.box(x,0,.34,.36,1.75,1.43,'dark',.06)
 # Four matched female port flanges; centers exactly meet the fixed copper pipes.
 for x in (-1,1):
  for y in (-.30,.28):
   barrel(b,x*2.89,y,2.2,.29,.22,'bronze');barrel(b,x*2.58,y,2.2,.18,.4,'dark')
 if kind=='bypass':
  for k,y in enumerate((-.40,.40)):
   barrel(b,0,y,2.20,.31,4.8,'bronze',24)
   for xx in (-1.48,1.48):barrel(b,xx,y,2.20,.37,.16,'dark')
   b.cyl((k-.5)*1.7,y,2.39,.17,.58,'dark');b.cyl((k-.5)*1.7,y,2.94,.39,.11,'bronze',20)
   b.cyl((k-.5)*1.7,y,3.04,.12,.07,'aqua',12)
  b.box(0,.93,.8,2.35,.25,.83,'teal',.10);b.box(0,1.07,1.32,1.81,.05,.1,'warm')
 else:
  b.box(0,0,.67,4.06,1.64,1.75,'teal',.3);b.box(0,0,2.34,4.45,1.85,.22,'porcelain',.28)
  for i in range(15):
   x=-1.73+i*.247;b.box(x,0,.68,.09,2.14,2.42,'porcelain',.04);b.box(x,0,3.10,.095,1.94,.095,'bronze',.03)
  for y in (-1.08,1.08):
   b.beam((-1.85,y,.81),(1.85,y,2.48),.18,.15,'dark');b.beam((-1.85,y,2.48),(1.85,y,.81),.18,.15,'dark')
 o=b.make();o['socket']='north-feed';o['variant']=kind;o['centerYup']=[0,3,-32.5];bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
 bpy.ops.export_scene.gltf(filepath=str(P/('north-'+kind+'.glb')),use_selection=True,export_format='GLB',export_extras=True,export_yup=True,export_animations=False,export_cameras=False,export_lights=False);objs.append(o)
# Source inspection display only. The two exported modules both keep the exact same local frame.
objs[0].location.x=-3.5;objs[1].location.x=3.5;bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(P/'north-service-cartridges.blend'),compress=True)
cartridge_manifest.apply()
