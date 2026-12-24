"""Build editable metric Blender modules; run via build.py in Blender background."""
import math,bpy
from mathutils import Vector
from collections import defaultdict
from math import sin,cos,pi,sqrt
# Primitive faces are flat, with intentionally clipped corner profiles. Batches are
# per replaceable module, never by the whole asset. Positions in Blender Z-up metres.
PAL={"basalt":((.075,.11,.15),.22,.48),"porcelain":((.69,.76,.78),.3,.32),"pearl":((.87,.83,.71),.23,.31),"dark":((.035,.059,.084),.65,.32),"bronze":((.53,.29,.12),.78,.3),"teal":((.068,.25,.28),.51,.33),"glass":((.14,.36,.40),.02,.14),"warm":((1,.72,.35),.12,.27),"aqua":((.28,.96,.95),.13,.24),"plant":((.10,.29,.19),0,.8),"leaf":((.22,.41,.28),0,.74),"wood":((.39,.22,.13),.06,.58),"slab":((.31,.37,.40),.18,.62)}
MAT={}
def materials():
 for k,(c,m,r) in PAL.items():
  t=bpy.data.materials.new('Tidecourt.'+k); t.use_nodes=True
  p=t.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1);p.inputs['Metallic'].default_value=m;p.inputs['Roughness'].default_value=r
  if k in ['aqua','warm']:p.inputs['Emission Color'].default_value=(*c,1);p.inputs['Emission Strength'].default_value=.8 if k=='aqua' else 1.4
  if k=='glass':p.inputs['Alpha'].default_value=.24;t.diffuse_color=(*c,.24);t.surface_render_method='DITHERED';t.use_transparency_overlap=False
  MAT[k]=t
class Batch:
 def __init__(self,name,stage):self.name=name;self.stage=stage;self.v=[];self.f=[];self.mi=[]
 def poly(self,v,f,m):
  i=len(self.v);self.v.extend(v);self.f.extend([tuple(i+j for j in face) for face in f]);self.mi.extend([m]*len(f))
 def prism(self,xy,z,h,m):
  n=len(xy); self.poly([(x,y,z) for x,y in xy]+[(x,y,z+h) for x,y in xy],[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],m)
 def box(self,x,y,z,sx,sy,h,m,c=.0,rot=0):
  a,b=sx/2,sy/2;c=min(c,a*.82,b*.82)
  p=[(-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)] if c>.001 else [(-a,-b),(a,-b),(a,b),(-a,b)]
  self.prism([(x+u*cos(rot)-v*sin(rot),y+u*sin(rot)+v*cos(rot)) for u,v in p],z,h,m)
 def cyl(self,x,y,z,r,h,m,n=24,r2=None):
  r2=r if r2 is None else r2; a=[2*pi*i/n for i in range(n)];self.poly([(x+r*cos(t),y+r*sin(t),z) for t in a]+[(x+r2*cos(t),y+r2*sin(t),z+h) for t in a],[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],m)
 def ring(self,x,y,z,ri,ro,h,a0,a1,m,n):
  for i in range(n):
   a,b=a0+(a1-a0)*i/n,a0+(a1-a0)*(i+1)/n;self.prism([(x+ri*cos(a),y+ri*sin(a)),(x+ro*cos(a),y+ro*sin(a)),(x+ro*cos(b),y+ro*sin(b)),(x+ri*cos(b),y+ri*sin(b))],z,h,m)
 def beam(self,start,end,w,d,m):
  p,q=Vector(start),Vector(end); u=(q-p).normalized();a=u.cross(Vector((0,0,1)))
  if a.length<.01:a=u.cross(Vector((0,1,0)))
  a.normalize();b=u.cross(a);a*=w*.5;b*=d*.5
  self.poly([tuple(o+s*a+t*b) for o in (p,q) for s,t in [(-1,-1),(1,-1),(1,1),(-1,1)]],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
 def make(self,origin=(0,0,0)):
  me=bpy.data.meshes.new(self.name+'.mesh');me.from_pydata([tuple(v[i]-origin[i] for i in range(3)) for v in self.v],[],self.f);me.update();o=bpy.data.objects.new(self.name,me);bpy.context.collection.objects.link(o);o.location=origin; o['stage']=self.stage;o['replaceableModule']=self.name
  keys=list(dict.fromkeys(self.mi))
  for k in keys:me.materials.append(MAT[k])
  for poly,k in zip(me.polygons,self.mi):poly.material_index=keys.index(k)
  return o
def stairs():
 b=Batch('TC.01.Arrival',0)
 # Tops meet A5 podium at 3 m (r50) and 1.8m (r60).
 for k in range(8): b.box(-3.1,-57.2+k*.96,1.8,8.8,1.0,(k+1)*.15,'slab',.08)
 b.beam((2.1,-58,1.87),(2.1,-49,3.08),6.8,.17,'porcelain')
 for x in (-7.7,5.6):
  for j in range(5): b.cyl(x,-57.6+2*j,1.8+j*.27,.075,1.1,'bronze',10)
  b.beam((x,-57.6,2.9),(x,-49.6,3.98),.11,.13,'bronze')
 for y in range(-48,-31,2):
  b.box(0,y,3.01,13,1.94,.09,'slab',.09);b.box(-4.8,y,3.10,.13,1.66,.03,'bronze')
 b.make()
def pavilion():
 frame=Batch('TC.02.SouthGallery.frame',1); fit=Batch('TC.03.SouthGallery.interior',2);skin=Batch('TC.04.SouthGallery.glazing',3);roof=Batch('TC.05.SouthGallery.canopy',3);lights=Batch('TC.06.SouthGallery.lamps',4)
 for side in (-1,1):
  x=side*9.25;y=-26
  frame.box(x,y,3,13.5,9.6,.42,'slab',.82);frame.box(x,y+4.25,3.42,13.4,.52,5.5,'dark',.14)
  for xx in [x-6.2,x,x+6.2]:
   frame.box(xx,y-4.3,3.41,.43,.5,5.4,'dark',.04)
   frame.beam((xx,y+3.7,3.4),(xx,y+2.6,8.8),.42,.45,'bronze')
  for yy in (y-4.4,y+4.05):
   for z in (3.55,7.77,8.35):skin.box(x,yy,z,13.2,.19,.19,'bronze')
   for i in range(7):skin.box(x-6.3+2.1*i,yy,3.6,.12,.15,4.7,'dark')
   for i in range(6):skin.box(x-5.25+2.1*i,yy,3.78,1.97,.065,3.96,'glass')
  for side2 in (-1,1):
   xx=x+6.58*side2;skin.box(xx,y,3.75,.075,8.2,4.35,'glass')
   for dy in (-3.6,-1.2,1.2,3.6):skin.box(xx,y+dy,3.55,.16,.14,4.84,'dark')
  # Readable interior: benches, ticket/workstanding consoles, open wall shelving.
  for i in (-1,1):
   xx=x+3.1*i;fit.box(xx,y-1.65,3.43,3.5,.61,.45,'basalt',.1);fit.box(xx,y-1.65,3.88,3.8,.83,.18,'wood',.1);fit.box(xx,y-1.30,4.06,3.65,.15,.61,'wood',.04)
   fit.box(xx,y+1.5,3.43,2.7,1.16,1.3,'teal',.16);fit.box(xx,y+1.5,4.72,2.95,1.3,.14,'porcelain',.11);fit.box(xx,y+1.65,4.86,1.4,.15,.72,'dark',.05);lights.box(xx,y+1.55,5.07,1.17,.03,.33,'aqua')
  for i in range(6):
   xx=x-5+i*2;fit.box(xx,y+3.85,4.2,1.56,.33,2.5,'teal',.1);lights.box(xx,y+3.63,5.4,1.2,.04,.12,'warm')
  for i in range(7):
   xx=x-5.5+i*1.83;roof.beam((xx,y+3.6,8.45),(xx,y-6.1,9.23),.25,.31,'bronze')
  roof.box(x,y-.9,8.83,14.8,11.5,.53,'porcelain',1.15);roof.box(x,y-.9,9.35,13.0,9.77,.2,'basalt',.82);roof.box(x,y-5.7,8.60,11,.14,.17,'dark');lights.box(x,y-5.72,8.56,10.4,.09,.08,'warm')
  for i in (-1,0,1): lights.box(x+i*3.9,y,7.91,2.8,.26,.12,'warm',.07)
 # Portal connecting wings, two physical sliding leaves & hardware.
 frame.box(0,-27,3.05,5.65,5.4,.36,'slab',.35)
 for x in (-2.54,2.54):frame.box(x,-28,3.4,.62,.72,5.5,'dark',.08)
 frame.box(0,-28,8.61,5.7,.74,.45,'bronze',.08)
 for x in (-1.12,1.12):
  skin.box(x,-28.51,3.45,2.17,.1,4.7,'glass');skin.box(x*0.08,-28.54,3.42,.09,.2,4.83,'bronze');skin.box(x,-28.5,3.4,2.2,.16,.15,'dark');skin.box(x,-28.5,8.08,2.2,.16,.18,'dark')
 roof.box(0,-28.5,9.0,6.0,7,.44,'pearl',.65);lights.box(0,-31.81,8.9,4.3,.08,.11,'aqua')
 for b in [frame,fit,skin,roof,lights]:b.make()
def exterior():
 for side in (-1,1):
  b=Batch('TC.07.'+('East' if side>0 else 'West')+'Promenade',1); lamps=Batch('TC.08.'+('East' if side>0 else 'West')+'Beacons',4)
  # Arc gallery and benches along circular podium clear of ring bearing envelope.
  for i in range(7):
   a=-1.04+i*.30
   if side<0:a=pi-a
   lo=a-.115;hi=a+.115
   b.ring(0,0,3.01,41.0,46.0,.15,lo,hi,'slab',9);b.ring(0,0,3.18,44.6,45.65,.68,lo+.02,hi-.02,'basalt',8);b.ring(0,0,3.86,44.45,45.8,.18,lo+.015,hi-.015,'wood',8)
   for delta in (-.122,.122):
    t=a+delta;x,y=47.6*cos(t),47.6*sin(t);b.cyl(x,y,3,.12,1.12,'bronze',8);lamps.cyl(x,y,4.12,.18,.14,'warm',12)
   b.ring(0,0,4.03,47.52,47.69,.1,lo,hi,'dark',9)
  for j in range(3):
   x=side*(11.+j*4.4);y=-37.+j*.72;b.box(x,y,3,3.9,2,.57,'porcelain',.37);b.box(x,y,3.57,3.45,1.58,.1,'basalt',.25)
   for q in range(5):b.cyl(x-1.2+.57*q,y+sin(q*2)*.24,3.62,.5,.62+(q%3)*.23,'leaf' if q%2==0 else 'plant',7,.19)
  b.make();lamps.make()
def service():
 b=Batch('TC.11.North.exchange',2);p=Batch('TC.12.North.pipes',2);l=Batch('TC.13.North.beacons',4)
 for s in (-1,1):
  x=s*13.5;y=35.0;b.box(x,y,3.0,10,9,.51,'slab',1);b.box(x,y,3.51,8.8,7.2,3.2,'teal',.73);b.box(x,y,6.71,9.6,8,.36,'porcelain',.9)
  for j in range(12):b.box(x-3.63+j*.66,y+3.54,4.4,.26,.38,1.8,'dark',.06)
  b.box(x,y-3.53,3.55,2.1,.22,2.6,'dark',.13);l.box(x,y-3.68,5.8,1.67,.05,.13,'aqua')
  for i in (-1,1):
   xx=x+i*2.1;b.cyl(xx,y,7.05,1.61,.38,'dark',32)
   b.ring(xx,y,7.42,1.42,1.66,.22,0,2*pi,'bronze',32)
   fan=Batch('TC.14.Fan.'+('E' if s>0 else 'W')+('A' if i>0 else 'B'),4)
   fan.cyl(xx,y,7.43,.38,.23,'bronze',18)
   for t in range(7):
    a=t*2*pi/7;fan.box(xx+.78*cos(a),y+.78*sin(a),7.50,1.10,.39,.1,'pearl',.14,a+.24)
   fan.make((xx,y,7.5))
  for j in range(2):
   yy=32.2+j*.58;p.beam((x,yy,5.2),(s*3,yy,5.2),.26,.26,'bronze');p.beam((s*3,yy,5.2),(s*3,yy,3.15),.26,.26,'bronze')
  for yy in (28.0,30.5):
   b.box(x,yy,3,8.1,.62,.1,'basalt',.10)
   for j in range(12):b.box(x-3.6+.65*j,yy,3.10,.12,.56,.025,'bronze')
 b.make();p.make();l.make()
def build():
 materials();stairs();pavilion();exterior();service()
