# Project-original A4 study; see the repository LICENSE.
"""Offline original A4 massing only. Blender 5.3.1: --background --factory-startup --threads 5 --python city_blender.py -- --out .
Editable primitives and a deliberately modest CPU Cycles render, not a G0 or Web asset.
"""
from pathlib import Path
import argparse,sys,math,random,json,hashlib
sys.dont_write_bytecode=True
import bpy
from mathutils import Vector,Matrix,Euler
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from city_layout import *
ap=argparse.ArgumentParser();ap.add_argument('--out',default=str(HERE));ap.add_argument('--views',default=','.join(VIEW));ap.add_argument('--samples',type=int,default=5);ap.add_argument('--width',type=int,default=1456);ap.add_argument('--blend',action='store_true')
v=ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []);out=Path(v.out).resolve();out.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene;sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1
sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=v.samples;sc.cycles.use_denoising=True;sc.cycles.max_bounces=3;sc.cycles.diffuse_bounces=2;sc.cycles.glossy_bounces=1
sc.render.resolution_x=v.width;sc.render.resolution_y=round(v.width*9/16);sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB';sc.render.image_settings.color_depth='8';sc.render.film_transparent=False
sc.view_settings.view_transform='AgX';sc.view_settings.exposure=.05
try:sc.view_settings.look='AgX - Medium High Contrast'
except TypeError:pass
world=bpy.data.worlds.new('Atmosphere / pearl morning');world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.55,.68,.78,1);world.node_tree.nodes['Background'].inputs[1].default_value=.39;sc.world=world
sun=bpy.data.lights.new('Key / SW','SUN');sun.energy=3.65;sun.angle=.061;sun.color=(1,.87,.69)
so=bpy.data.objects.new('Sun / SW morning',sun);sc.collection.objects.link(so);so.rotation_euler=Vector((.57,.70,-.43)).to_track_quat('-Z','Y').to_euler()
def lin(x):s=int(x,16)/255.;return s/12.92 if s<=.04045 else ((s+.055)/1.055)**2.4
def rgb(h):return tuple(lin(h[i:i+2]) for i in [0,2,4])
M=[]
def material(name,h,rough=.75,metal=0.,emit=0.):
 mat=bpy.data.materials.new(name);mat.use_nodes=True;c=rgb(h)+(1.,);mat.diffuse_color=c;bs=mat.node_tree.nodes['Principled BSDF'];bs.inputs['Base Color'].default_value=c;bs.inputs['Roughness'].default_value=rough;bs.inputs['Metallic'].default_value=metal
 if emit:bs.inputs['Emission Color'].default_value=c;bs.inputs['Emission Strength'].default_value=emit
 M.append(mat);return len(M)-1
sea=material('Water / blue-grey','3b676d',.30,.22);shelf=material('Water shelf','618888',.40,.12);foam=material('Tide seams','aed1c8',.82)
cliff=material('Basalt / dark front','526469');cliff2=material('Ridge / mineral-grey','75817b');land=material('Valley / sage','9b9c82');sand=material('Intertidal / salt','b6b39a');heath=material('Highland / desaturated','878c7b');rock=material('Rock / slate','66736c')
road=material('Ceremonial avenue / slate','485e63');line=material('Transport inlay / silver','98ada9');slab=material('Plinths / limestone','a4aba0');ivory=material('Ivory composite','dfddd0',.53,.14);metal=material('Graphite ribs','42545a',.43,.42);glass=material('Recessed smoke glass','435f6a',.27,.48);copper=material('Beacon / restrained amber','c99550',.40,.5,.28);cyan=material('Cognitive core / desaturated aqua','78bdd0',.26,.52,.24);white=material('High panels','dedace',.68);trees=material('Orchard canopy','3e624f');gold=material('Wire / warmer metal','a78d65',.53,.32);roof=material('Rooftop / cool mineral','899a9a');lights=material('Roof seam','cec6ac',.75)
# Ground, rock and water use world-space scale noise; no raster textures.
def nodenoise(mi,c1,c2,frequency,rough=.65,bump_strength=.1,anis=(1,1,1)):
 mat=M[mi];nt=mat.node_tree;N=nt.nodes;ln=nt.links;bs=N['Principled BSDF']
 g=N.new('ShaderNodeNewGeometry');q=N.new('ShaderNodeVectorMath');q.operation='MULTIPLY';q.inputs[1].default_value=anis;ln.new(g.outputs['Position'],q.inputs[0])
 noise=N.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=frequency;noise.inputs['Detail'].default_value=4.0;noise.inputs['Roughness'].default_value=rough;ln.new(q.outputs['Vector'],noise.inputs['Vector'])
 ramp=N.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.21;ramp.color_ramp.elements[0].color=rgb(c1)+(1,);ramp.color_ramp.elements[1].position=.76;ramp.color_ramp.elements[1].color=rgb(c2)+(1,);ln.new(noise.outputs['Fac'],ramp.inputs['Fac']);ln.new(ramp.outputs['Color'],bs.inputs['Base Color'])
 n2=N.new('ShaderNodeTexNoise');n2.inputs['Scale'].default_value=frequency*15;n2.inputs['Detail'].default_value=2.2;ln.new(q.outputs['Vector'],n2.inputs['Vector']);bu=N.new('ShaderNodeBump');bu.inputs['Strength'].default_value=bump_strength;bu.inputs['Distance'].default_value=.29;ln.new(n2.outputs['Fac'],bu.inputs['Height']);ln.new(bu.outputs['Normal'],bs.inputs['Normal'])
for i in [cliff,cliff2,heath,rock]:nodenoise(i,'44584e','a5a694',.016,.68,.31,(1,.86,2.0))
nodenoise(land,'65775f','abb294',.023,.7,.13,(1,1.35,1));nodenoise(sand,'aaa195','d1bfa4',.033,.53,.10)
nodenoise(sea,'174453','629087',.013,.62,.35,(.65,2.5,1))
# A weak distance haze separates, but does not erase, the ridges and original silhouettes.
for mat in M:
 nt=mat.node_tree;N=nt.nodes;ln=nt.links;bs=N['Principled BSDF'];dep=N.new('ShaderNodeCameraData');mp=N.new('ShaderNodeMapRange');mp.clamp=True;mp.inputs['From Min'].default_value=540;mp.inputs['From Max'].default_value=5500;mp.inputs['To Max'].default_value=.43;ln.new(dep.outputs['View Distance'],mp.inputs['Value']);ee=N.new('ShaderNodeEmission');ee.inputs['Color'].default_value=(.44,.55,.59,1);ee.inputs['Strength'].default_value=.70;mx=N.new('ShaderNodeMixShader');ln.new(mp.outputs['Result'],mx.inputs[0]);ln.new(bs.outputs[0],mx.inputs[1]);ln.new(ee.outputs[0],mx.inputs[2]);ln.new(mx.outputs[0],N['Material Output'].inputs['Surface'])

def col(name):c=bpy.data.collections.new(name);sc.collection.children.link(c);return c
T=col('01 FIELD | original terrain and tide');C=col('02 LAND | plot network, bays, breakwaters');A=col('03 AI | district, landmark, suspended terraces');G=col('04 COMMON | alternate specimen, separate identity');L=col('05 GUIDE | cameras')
class B:
 def __init__(self,name,coll):self.name=name;self.c=coll;self.v=[];self.f=[];self.ma=[]
 def add(self,vs,fs,mat):
  n=len(self.v);self.v.extend(tuple(p) for p in vs);self.f.extend(tuple(x+n for x in f) for f in fs);self.ma.extend([mat]*len(fs) if isinstance(mat,int) else mat)
 def end(self):
  if not self.v:return
  me=bpy.data.meshes.new(self.name);me.from_pydata(self.v,[],self.f)
  for mt in M:me.materials.append(mt)
  me.polygons.foreach_set('material_index',self.ma);me.update();o=bpy.data.objects.new(self.name,me);self.c.objects.link(o);return o
def box(b,x,y,z,w,d,h,ma,ang=0):
 co,si=math.cos(ang),math.sin(ang);q=[(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]
 vs=[(x+co*a-si*c,y+si*a+co*c,Z) for Z in [z,z+h] for a,c in q];b.add(vs,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],ma)
def cyl(b,x,y,z,r,R,h,ma,n=32,sy=1,phase=0):
 vs=[(x+rad*math.cos(t*math.tau/n+phase),y+rad*math.sin(t*math.tau/n+phase)*sy,Z) for rad,Z in [(r,z),(R,z+h)] for t in range(n)]
 fs=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)];b.add(vs,fs,ma)
def pipe(b,p,q,r,ma,n=7):
 a,c=Vector(p),Vector(q);v=c-a
 if v.length<.01:return
 nrm=v.normalized();u=nrm.cross(Vector((0,0,1)) if abs(nrm.z)<.9 else Vector((0,1,0))).normalized();v2=nrm.cross(u).normalized()
 vs=[tuple(k+r*(u*math.cos(i*math.tau/n)+v2*math.sin(i*math.tau/n))) for k in (a,c) for i in range(n)];b.add(vs,[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],ma)
def ribbon(b,points,width,ma,dz=.75):
 pts=[]
 for i,(a,c) in enumerate(zip(points,points[1:])):
  n=max(1,math.ceil(math.dist(a,c)/15.))
  for k in range(n):pts.append((a[0]+k/n*(c[0]-a[0]),a[1]+k/n*(c[1]-a[1])))
 pts.append(points[-1]);vs=[]
 for i,(x,y) in enumerate(pts):
  a,c=pts[max(i-1,0)],pts[min(i+1,len(pts)-1)];dx=c[0]-a[0];dy=c[1]-a[1];dn=math.hypot(dx,dy) or 1
  for sig in [1,-1]:
   px=x-sig*dy/dn*width/2;py=y+sig*dx/dn*width/2
   vs.append((px,py,max(0,height(px,py))+dz))
 b.add(vs,[(i,i+1,i+3,i+2) for i in range(0,len(vs)-2,2)],ma)
def ring(b,rad,bw,depth,tilt,yaw,ma,pos=(0,0,55),n=108):
 # native XZ ring; radial outer diameter=2*rad. Apply X, then Z.
 R=Matrix.Rotation(math.radians(yaw),3,'Z') @ Matrix.Rotation(math.radians(tilt),3,'X');d=Vector(pos)
 vs=[]
 for k in range(n):
  a=k*math.tau/n
  for r,y in [(rad,-depth/2),(rad,depth/2),(rad-bw,depth/2),(rad-bw,-depth/2)]:vs.append(tuple(d+R@Vector((r*math.cos(a),y,r*math.sin(a)))))
 fs=[(4*k+j,4*((k+1)%n)+j,4*((k+1)%n)+(j+1)%4,4*k+(j+1)%4) for k in range(n) for j in range(4)];b.add(vs,fs,ma)
def ellipsoid(b,x,y,z,rx,ry,rz,ma,n=30,m=15):
 vs=[]
 for j in range(m+1):
  lat=-math.pi/2+math.pi*j/m
  for i in range(n):
   a=i*math.tau/n;vs.append((x+rx*math.cos(lat)*math.cos(a),y+ry*math.cos(lat)*math.sin(a),z+rz*math.sin(lat)))
 b.add(vs,[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(m) for i in range(n)],ma)
def area(b,p,w,ma):ribbon(b,p,w,ma,1)
# Terrain is a single height field; coastline, reefs and upland stay identical across cameras and specimen.
field=B('Terrain | civic plain, forked ridge, asymmetric capes and tide islet',T);nx,ny=210,198;arr=[]
for j in range(ny):
 for i in range(nx):
  x=-1850+3700*i/(nx-1);y=-1600+3550*j/(ny-1)
  x+=4*math.sin(1.93*i+.76*j) if 0<i<nx-1 else 0;y+=3.8*math.cos(1.27*j-.44*i) if 0<j<ny-1 else 0
  arr.append((x,y,height(x,y)))
fs=[];ms=[]
for j in range(ny-1):
 for i in range(nx-1):
  a=j*nx+i;tri=[(a,a+1,a+nx+1),(a,a+nx+1,a+nx)] if (i+j)%2 else [(a,a+1,a+nx),(a+1,a+nx+1,a+nx)]
  for tr in tri:
   p,q,r=[arr[t] for t in tr];x,y,z=[sum(t[k] for t in (p,q,r))/3 for k in range(3)];dz=max(t[2] for t in (p,q,r))-min(t[2] for t in (p,q,r))
   ma=sand if -3<z<4.3 and y<coast(x)+35 else land if z<38 else rock
   if z>27 and ma==land and math.sin(x*.013+y*.010)>.7:ma=heath
   fs.append(tr);ms.append(ma)
field.add(arr,fs,ms);fo=field.end();fo.data.polygons.foreach_set('use_smooth',[True]*len(fo.data.polygons))
# Distant original ridges close the landscape; they are not substitute for the local coast.
f=B('Far relief | layered northern ranges',T);pts=[];faces=[];NX=140;NY=52
for j in range(NY):
 for i in range(NX):
  X=-7000+14000*i/(NX-1);Y=690+5400*j/(NY-1)
  front=1.-math.exp(-((Y-1840)/490)**2);a=130+68*math.sin(X*.002+1)+41*math.sin(X*.0053)
  zg=(18+max(0.,a)*(1+.45*math.sin(X*.003+Y*.005)))*math.exp(-((Y-2360-180*math.sin(X*.0018))/550)**2)+(260+155*math.cos(X*.0021+1)+60*math.sin(X*.006))*math.exp(-((Y-3910-190*math.sin(X*.002))/740)**2)
  pts.append((X,Y,-30+zg+17*math.sin(X*.016+Y*.01)*min(1,(Y-690)/800)))
for j in range(NY-1):
 for i in range(NX-1):
  a=j*NX+i;faces.extend([(a,a+1,a+NX+1),(a,a+NX+1,a+NX)])
f.add(pts,faces,rock);o=f.end();o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons))

# Water has shallow relief only, never crosses the central plot above mean sea level.
wa=B('Water | original fine wave facets',T);nx2,ny2=108,70;arr=[];fs=[]
for j in range(ny2):
 for i in range(nx2):
  x=-2800+i*5600/(nx2-1);y=-5200+j*5120/(ny2-1);z=-.72+.14*math.sin(y*.18+x*.041)+.09*math.sin(-y*.07+x*.12);arr.append((x,y,z))
for j in range(ny2-1):
 for i in range(nx2-1):
  a=j*nx2+i;fs.extend([(a,a+1,a+nx2+1),(a,a+nx2+1,a+nx2)])
wa.add(arr,fs,sea);wa.end()
shore=B('Tide seam | continuous coastline',T)
for dx in [3,11]:
 ps=[(-1370+10*k,coast(-1370+10*k)-dx) for k in range(275)]
 ribbon(shore,ps,1.8 if dx==3 else .7,foam,-.04)
shore.end()
# District plan: terraces, linked lanes, civic avenue, harbour fingers and court.
site=B('Public level | avenue, branching walks, quay',C)
roadpaths=[([(0,-170),(0,-64)],22),([(-540,105),(-450,78),(-320,62),(-100,62),(-61,41)],9),([(60,38),(101,61),(240,54),(320,76),(416,122)],9),([(-380,-97),(-252,-108),(-119,-97),(0,-105),(122,-121),(235,-115),(330,-137)],8),([(-360,178),(-205,200),(5,168),(201,194),(340,158)],8),([(-250,-107),(-244,-25),(-234,65),(-207,198)],7),([(220,-114),(223,-18),(240,71),(200,194)],7),([(-470,-34),(-319,-15),(-178,-8),(-68,0)],6),([(72,0),(174,-8),(285,18),(455,12)],6)]
for path,w in roadpaths:ribbon(site,path,w,road,.80);ribbon(site,path,.6,lights,.83)
for x in [-332,-185,-88,103,305]:
 ya=coast(x);ly=63 if abs(x)<210 else 82
 box(site,x,ya-ly/2,1.,7.,ly,1.75,roof)
 for dy in [0,16,32]:cyl(site,x+4.3,ya-ly+dy,-3.,1.,1.,6.,metal,7)
for k in range(9):
 x=-375+k*91;y=coast(x)+18;box(site,x,y,max(1,height(x,y)+1),34.,7.,1.4,slab)
ribbon(site,[(-358+k*10,coast(-358+k*10)+24) for k in range(71)],4.3,line,1.25)
for x in [-18,18]:
 for y in [-147,-123,-98,-74]:box(site,x,y,1.4,2.,2.,5.8,ivory);box(site,x,y,7.2,1.35,1.35,.5,copper)
site.end()
# The paired AI specimen is the only one to include three concentric inclined rings.
# Read only sibling A4 originals (not external assets); append editable collections, never a stage photograph.
def original_assemblies(file,choose,label,owner,xy=(0,0,0),strip_studio=False):
 if not file.is_file():raise FileNotFoundError(str(file)+' / first rebuild the sibling concept source')
 with bpy.data.libraries.load(str(file),link=False) as (src,dst):
  selected=[k for k in src.collections if choose(k)]
  if not selected:raise RuntimeError('No architectural source collections in '+str(file))
  dst.collections=selected
 holder=bpy.data.collections.new(label+' | editable original components')
 for collection in dst.collections:
  if strip_studio:
   for ob in list(collection.objects):
    if 'studio floor' in ob.name.casefold():collection.objects.unlink(ob)
  collection.hide_render=False;collection.hide_viewport=False;holder.children.link(collection)
 inst=bpy.data.objects.new(label,None);inst.instance_type='COLLECTION';inst.instance_collection=holder;inst.location=xy;owner.objects.link(inst)
 inst['source_file']=str(file.relative_to(HERE.parent)).replace(chr(92),'/');inst['source_collections']=' | '.join(c.name for c in dst.collections)
 return inst
landmark_file=HERE.parent/'landmark'/'meridian-loom.blend';generic_file=HERE.parent/'generic'/'model'/'foldleaf-v01.blend'
original_assemblies(landmark_file,lambda n:n[:4] in ['01 |','02 |','03 |','04 |'],'AI0 | Meridian Loom / original geometry',A)
# Same field, but the generic district has axial stepped terraces, no ring or spherical core.
lm=B('GEN0 / alternate anchor | stepped twin observatory, not AI',G)
cyl(lm,0,0,0,57,57,3.2,slab,8,1,math.pi/8)
for s in [-1,1]:
 for k in range(4):
  yy=0+k*3;box(lm,s*18,yy,3.2+k*9,24-k*2.5,52-k*5,9,white if k%2==0 else roof)
 for k in range(3):box(lm,s*18,-10+k*7,40,6,2.4,7,metal)
box(lm,0,9,22,32,9,4,roof);box(lm,0,-30,4,53,6,2,slab);lm.end()
def house(b,x,y,w,d,h,kind,style,ang=0):
 z=max(0.,height(x,y))+.5
 ang=ang if style=='AI' else ang*.5
 def bx(dx,dy,dz,W,D,H,ma):box(b,x+dx*math.cos(ang)-dy*math.sin(ang),y+dx*math.sin(ang)+dy*math.cos(ang),z+dz,W,D,H,ma,ang)
 bx(0,0,-3.35,w*1.13,d*1.13,5.1,slab)
 if style=='AI' and kind==0:
  # Atrium research halls: twin blades, recessed luminous court.
  bx(0,0,1.75,w,d,h*.24,metal)
  for s in [-1,1]:
   bx(s*w*.29,0,h*.24+1.75,w*.31,d*.90,h*.70,white)
   bx(s*w*.29,0,h*.94+1.75,w*.33,d*.91,1.0,roof)
   bx(s*w*.29,-d*.455,h*.49,w*.22,1.2,h*.27,glass)
  bx(0,0,h*.52,w*.31,d*.65,max(1,h*.08),roof)
 elif style=='AI' and kind==1:
  cyl(b,x,y,z+1.75,w*.46,w*.40,h*.70,glass,10,d/w,ang);cyl(b,x,y,z+1.75+h*.70,w*.52,w*.43,h*.17,ivory,10,d/w,ang)
  cyl(b,x,y,z+h*.87+1.75,w*.30,w*.28,h*.10,roof,10,d/w,ang)
  for a in range(5):
   t=a*math.tau/5;pipe(b,(x+w*.45*math.cos(t),y+d*.45*math.sin(t),z+2),(x+w*.39*math.cos(t),y+d*.39*math.sin(t),z+h*.77),max(.6,w*.036),ivory,6)
 elif style=='AI':
  bx(0,0,1.75,w,d,h*.66,glass);bx(0,0,h*.66+1.75,w*1.06,d*1.06,h*.12,ivory);bx(-w*.12,d*.08,h*.78+1.75,w*.70,d*.70,h*.22,roof)
  for s in [-1,1]:bx(s*w*.455,0,h*.15,w*.07,d*.98,h*.55,ivory)
 else:
  bx(0,0,1.75,w,d,h*.41,white);bx(w*.07,0,h*.41+1.75,w*.83,d*.80,h*.32,glass);bx(w*.07,0,h*.73+1.75,w*.87,d*.85,1.6,roof)
  if kind in [0,2]:bx(-w*.05,0,h*.73+3.35,w*.49,d*.58,h*.20,ivory)
  if kind==1:cyl(b,x,y,z+h*.73+3.35,w*.27,w*.22,h*.24,metal,8,d/w)
# Dedicated Foldleaf exterior comes directly from the originating native scene.
 # South facade has actual mullions, rain hoods and recessed roof equipment, visible at mid-distance.
 if kind!=1 or style!='AI':
  for side in [-1,1]:
   for k in range(3):
    xx=w*(side*.25+(k-1)*.057)
    bx(xx,-d*.462,h*.29+.9,.35 if w<32 else .5,d*.08,max(1,h*.30),metal)
  bx(-w*.18,-d*.12,h*(.77 if style=='COMMON' else .91)+2,w*.19,d*.21,.8,metal)

def floater(b,x,y,z,scale):
 cyl(b,x,y,z-4*scale,4*scale,13*scale,4*scale,metal,8);cyl(b,x,y,z,12.8*scale,11.7*scale,1.3*scale,ivory,8)
 cyl(b,x,y,z+1.3*scale,6.8*scale,6.2*scale,5.5*scale,glass,8);cyl(b,x,y,z+6.8*scale,7.8*scale,7.2*scale,1.6*scale,roof,8)
 for sx,sy in [(1,0),(-.5,.86),(-.5,-.86)]:
  pipe(b,(x+sx*10*scale,y+sy*10*scale,z-.8*scale),(x+sx*9*scale,y+sy*9*scale,z-2.3*scale),.55*scale,copper,6)
for style,K in [('AI',A),('COMMON',G)]:
 rr=random.Random(42 if style=='AI' else 83)
 b=B(style+' / modular blocks | roads open',K)
 for y in [-79,-41,26,100,143,236,285]:
  for x in range(-400,435,38):
   X=x+rr.uniform(-5,5);Y=y+rr.uniform(-6,6);w=rr.uniform(17,30);d=rr.uniform(14,25)
   if abs(X)<65 and Y<90 or math.hypot(X,Y)<90 or (abs(X-223)<17) or abs(X+242)<19 or abs(Y-175)<7:continue
   if style=='AI' and abs(X-225)<26 and abs(Y-75)<25:continue
   if not on_land(X,Y) or height(X,Y)>61:continue
   if style=='COMMON' and abs(X-100)<28 and abs(Y+50)<30:continue
   if style=='COMMON' and (int((x+410)/38)+int((y+83)/35))%5==0:continue
   if style=='AI' and Y>60 and any((X-xx)**2+(Y-yy)**2<20**2 for xx,yy in [(-186,111),(-151,131),(-168,165),(153,128),(179,148),(323,106),(-318,123),(202,129),(222,150),(-312,69),(101,156)]):continue
   if rr.random()<.12:continue
   k=rr.choice([0,1,2]);h=rr.uniform(7,19)+(19 if k==0 and abs(X)>115 and Y>75 and rr.random()<.35 else 0)
   house(b,X,Y,w,d,h,k,style,rr.uniform(-.12,.12))
 for k,(x,y,w,d,h) in enumerate([(-147,-45,52,42,31),(134,-42,47,35,37),(-153,115,54,42,45),(157,127,48,52,41),(225,75,36,34,32)]):
  if style=='AI' and x==225 and y==75:continue
  if style=='COMMON' and x==134 and y==-42:continue  # protect the 24x20m Foldleaf campus and its sightline
  house(b,x,y,w,d,h,k%3,style)
 if style=='COMMON':original_assemblies(generic_file,lambda n:n.startswith('EXT_'),'GEN1 | generic.foldleaf.library / original geometry',G,(100,-50,height(100,-50)),True)
 if style=='AI':
  for x,y,z,ss in [(265,62,38,1.15),(253,119,53,.80),(301,92,43,.70)]:floater(b,x,y,z,ss)
 b.end()
# Native meter-space simplification of growth/anchor_site(stage=3); no change of identity.
# Local site (0,0) = east terrace (+225,+75). Individual masonry ribs remain geometry.
e17=B('E17 | K-ATTN | evidence hall state 3',A)
def cham17(cx,cy,z,w,d,h,mater,c=.43,ribs=False):
 c=min(c,w*.21,d*.21);x=cx+225;y=cy+75
 q=[(x-w/2+c,y-d/2),(x+w/2-c,y-d/2),(x+w/2,y-d/2+c),(x+w/2,y+d/2-c),(x+w/2-c,y+d/2),(x-w/2+c,y+d/2),(x-w/2,y+d/2-c),(x-w/2,y-d/2+c)]
 e17.add([(a,b,Z) for Z in (z,z+h) for a,b in q],[tuple(range(7,-1,-1)),tuple(range(8,16))]+[(i,(i+1)%8,(i+1)%8+8,i+8) for i in range(8)],mater)
 if ribs:
  for a,b in zip(q,q[1:]+q[:1]):
   length=math.dist(a,b);n=max(2,int(length/.64))
   if length<=2:continue
   for j in range(1,n):
    X=a[0]+(b[0]-a[0])*j/n;Y=a[1]+(b[1]-a[1])*j/n
    pipe(e17,(X,Y,z+.045),(X,Y,z+h-.05),.046,ivory,5)
def e17mass(x,y,z,w,d,h,main):
 cham17(x,y,z,w+.60,d+.60,.35,slab)
 cham17(x,y,z+.35,w,d,h*.22,roof,ribs=True);cham17(x,y,z+.35+h*.22,w-.23,d-.23,h*.50,glass,ribs=True)
 cham17(x,y,z+.35+h*.72,w+.12,d+.12,h*.28,ivory,ribs=True);cham17(x+.13,y+.10,z+.35+h,w-.85,d-.63,.17,roof)
 if main:
  for j in range(3):
   xx=x-w*.27+j*w*.25
   cham17(xx,y,z+.52+h,.32,d*.85,.23,ivory,.08);cham17(xx,y+d*.21,z+.52+h,w*.16,.68,.32,metal,.14)
  box(e17,225+x+.02,75+y-d/2-.022,z+.36,1.20,.08,1.42,metal);cham17(x,y-d/2-.17,z+1.75,1.65,.52,.15,lights,.08)
 else:cham17(x,y,z+h+.50,w*.55,d*.32,.36,roof,.2,True)
cham17(0,1.4,-.08,13.4,9.6,.12,slab,.7)
for k in range(6):cham17(-2.4,-3.7-.25*k,-.12*k,4.4,.42,.24,slab,.1)
e17mass(0,1.4,.12,7.6,4.8,3.86,True);e17mass(-5.35,3.70,0,2.60,3.20,2.18,False);e17mass(5.35,3.30,0,2.90,3.10,2.37,False)
cham17(-4.10,.15,1.55,2.10,.60,.25,ivory,.15);cham17(4.15,.15,1.55,1.98,.66,.25,ivory,.16)
ob=e17.end();ob['concept_id']='E17.K-ATTN';ob['state']=3;ob['site_m']=[225.,75.,0.];ob['south_entrance']=True

# Three civic districts rise in groups from the harbour toward the ridge. Everything
# remains below the anchor's 103m crown; the west observatory and east research spine
# use radically different volumes, rather than increasing the same house type.
district=B('AI2 / windward archives, cascade courts, studio spine',A)
def stepped_tower(x,y,h,w,d,sgn):
 z=height(x,y);box(district,x,y,z-3,w*1.45,d*1.3,5.2,slab)
 for j,f in enumerate([1,.81,.65]):
  lev=[0,.40,.72][j]*h;H=[.40,.32,.28][j]*h;cx=x+sgn*j*w*.06
  box(district,cx,y+j*1.3,z+2+lev,w*f,d*(1-j*.11),H,glass)
  box(district,cx,y+j*1.3,z+2+lev+H-.90,w*f+1.5,d*(1-j*.11)+1.65,1.35,ivory)
  for v0 in [-1,1]:
   xx=cx+v0*w*f*.47
   pipe(district,(xx,y-d*(1-j*.11)*.48,z+2+lev),(xx-v0*1.9,y-d*(1-j*.11)*.48,z+2+lev+H),.83,ivory,6)
  for lvl in range(1,max(1,int(H/4.4))):
   box(district,cx,y-d*(1-j*.11)*.51,z+lev+2+4.2*lvl,w*f,.55,.47,line)
 for xx in [-1,1]:
  pipe(district,(x+sgn*w*.1+xx*w*.19,y+2,z+h),(x+sgn*w*.16+xx*w*.16,y+2,z+h+5.4),.64,metal,6)
def lenticular(x,y,h,rad):
 z=height(x,y);cyl(district,x,y,z-1,rad*1.2,rad*1.2,3.5,slab,12,.75)
 for n,f in enumerate([1,.92,.82,.69]):
  zz=z+2.5+n*h/4;cyl(district,x,y,zz,rad*f,rad*f-.6,h/4,glass,14,.75);cyl(district,x,y,zz+h/4-1,rad*f+1.4,rad*f+1,.85,ivory,14,.75)
 for n in range(7):
  t=n*math.tau/7;pipe(district,(x+rad*math.cos(t),y+rad*.75*math.sin(t),z+2),(x+rad*.68*math.cos(t+.20),y+rad*.52*math.sin(t+.20),z+h+1),.9,ivory,6)
for x,y,h,w,d,sg in [(-186,111,59,19,23,-1),(-151,131,48,20,25,-1),(-168,165,38,23,30,-1),(153,128,54,17,23,1),(179,148,37,21,22,1),(323,106,29,15,20,1),(-318,123,34,15,21,-1)]:
 stepped_tower(x,y,h,w,d,sg)
for x,y,h,r in [(202,129,45,14),(222,150,33,12),(-312,69,28,18),(101,156,31,11)]:lenticular(x,y,h,r)
pipe(district,(-178,119,29),(-156,127,29),1.65,roof,6);pipe(district,(160,133,24),(173,145,24),1.4,roof,6)
# twin covered quays: low irregular ribbons prevent the research high-rise group becoming a uniform wall.
for west in [True,False]:
 for i in range(8 if west else 6):
  xx=(-285+18*i) if west else (130+18*i);yy=coast(xx)+42
  box(district,xx,yy,height(xx,yy),15,12,4.5,glass);box(district,xx,yy,height(xx,yy)+4.5,18,14,1.0,ivory)
  for off in [-6,6]:pipe(district,(xx+off,yy-6,1),(xx+off,yy-6,5),.39,ivory,5)
district.end()

green=B('Riparian canopy | district parks',C);rr=random.Random(211);
for mx,my,rx,ry in [(-330,9,40,13),(-186,146,23,11),(306,-58,23,11),(360,94,23,13),(120,217,45,13),(-7,229,44,14),(295,175,40,11)]:
 for n in range(12):
  x=mx+rr.uniform(-rx,rx);y=my+rr.uniform(-ry,ry);z=height(x,y);q=rr.uniform(2,4)
  cyl(green,x,y,z,.5,.45,q,metal,5);ellipsoid(green,x,y,z+q+1,q,q*.8,q*1.1,trees,7,4)
green.end()
# Original windward tree belts hug the valley flanks rather than covering the city.
pine=B('Silvics | headland heath and ridge belts',C);rr=random.Random(772)
for i in range(1200):
 x=rr.uniform(-980,980);y=rr.uniform(-690,940);z=height(x,y)
 if not on_land(x,y) or (abs(x)<430 and -180<y<320) or z<8 or z>149:continue
 if math.sin(x*.02+y*.018)+math.sin(x*.032-y*.019)<-.18:continue
 for n in range(7):
  X=x+rr.uniform(-13,13);Y=y+rr.uniform(-9,9);Z=height(X,Y);q=rr.uniform(2.1,5.1)
  if Z<2:continue
  cyl(pine,X,Y,Z-.5,.38,.27,q*1.25,metal,5)
  if n%3: cyl(pine,X,Y,Z+.4*q,q*.73,0,q*2.4,trees,7,.77);cyl(pine,X+.10*q,Y,Z+1.24*q,q*.62,0,q*1.98,trees,7,.79)
  else:ellipsoid(pine,X,Y,Z+q*1.55,q,q*.83,q*1.13,trees,7,4)
pine.end()

# Surface ripples and pale breaker lines make tidal depth legible, without using image textures.
wave=B('Bay glints and intertidal breakers',T);rr=random.Random(6344)
for k in range(490):
 x=rr.uniform(-1250,1250);y=rr.uniform(-1400,-180)
 if on_land(x,y) or coast(x)-y<17:continue
 ln=rr.uniform(4,28);wid=rr.uniform(.18,.76);vtx=[]
 for j in range(5):
  xx=x+j*ln/4;yy=y+.44*math.sin(x+y+j*.8);W=wid*math.sin(math.pi*j/4)
  vtx.extend([(xx,yy-W,-.30),(xx,yy+W,-.30)])
 wave.add(vtx,[(j,j+1,j+3,j+2) for j in range(0,8,2)],shelf if k%8 else foam)
wave.end()
# Working port: bridges, small harbour markers and crane gantries form a readable human-scale shoreline.
port=B('Harbour infrastructure | quay apron and markers',C)
for x in [-332,-185,-88,103,305]:
 y=coast(x)
 box(port,x,y+6,max(.8,height(x,y+6)+.5),15,13,2.2,slab)
 for X in [x-4,x+4]:pipe(port,(X,y+7,2),(X,y-5,10),.49,metal,5)
 pipe(port,(x-6,y-5,10),(x+6,y-5,10),.45,ivory,5);pipe(port,(x,y-4,10),(x,y-14,9.2),.4,metal,5)
for x in [-122,-117,-111,116,122]:
 y=coast(x)-6;ellipsoid(port,x,y,1.0,1.6,5.9,.95,ivory,10,4);box(port,x,y+.35,1.58,2.2,3.9,.82,glass)
for k in range(9):
 x=-169+k*39;y=-101+5*math.sin(k);box(port,x,y,1.4,2.5,5.8,1.7,ivory if k%3 else copper)
port.end()
# Hand placed actual low-density cloud volumes outside the town: another viewpoint can look around them.
cloud=bpy.data.materials.new('Cloud / soft original density');cloud.use_nodes=True;nt=cloud.node_tree;N=nt.nodes;ln=nt.links
N.remove(N['Principled BSDF']);vol=N.new('ShaderNodeVolumeScatter');vol.inputs['Color'].default_value=(.85,.91,.94,1);vol.inputs['Anisotropy'].default_value=.13;ln.new(vol.outputs['Volume'],N['Material Output'].inputs['Volume'])
tc=N.new('ShaderNodeTexCoord');dist=N.new('ShaderNodeVectorMath');dist.operation='DISTANCE';dist.inputs[1].default_value=(.5,.5,.5);ln.new(tc.outputs['Generated'],dist.inputs[0]);mapr=N.new('ShaderNodeMapRange');mapr.inputs['From Min'].default_value=.18;mapr.inputs['From Max'].default_value=.50;mapr.inputs['To Min'].default_value=1;mapr.inputs['To Max'].default_value=0;mapr.clamp=True;ln.new(dist.outputs['Value'],mapr.inputs['Value'])
no=N.new('ShaderNodeTexNoise');no.inputs['Scale'].default_value=3.0;no.inputs['Detail'].default_value=3;ln.new(tc.outputs['Generated'],no.inputs['Vector']);ng=N.new('ShaderNodeMapRange');ng.inputs['From Min'].default_value=.33;ng.inputs['From Max'].default_value=.68;ng.inputs['To Min'].default_value=0;ng.inputs['To Max'].default_value=.016;ng.clamp=True;ln.new(no.outputs['Fac'],ng.inputs['Value'])
mul=N.new('ShaderNodeMath');mul.operation='MULTIPLY';ln.new(ng.outputs['Result'],mul.inputs[0]);ln.new(mapr.outputs['Result'],mul.inputs[1]);ln.new(mul.outputs[0],vol.inputs['Density'])
for k,(x,y,z,rx,ry,rz) in enumerate([(-540,-660,440,410,210,52),(750,-800,530,470,170,58),(660,-1120,760,280,160,43),(-660,-632,454,200,140,32)]):
 cb=B('Cloud bank '+str(k),T);ellipsoid(cb,x,y,z,rx,ry,rz,0,20,10);o=cb.end();o.data.materials.clear();o.data.materials.append(cloud)

# An actual sky gradient (no imported picture) and three correctly scaled harbour craft
# establish warm/cool depth without tinting the entire model or obscuring the ring.
wn=world.node_tree;wN=wn.nodes;wL=wn.links;tcw=wN.new('ShaderNodeTexCoord');sep=wN.new('ShaderNodeSeparateXYZ');wL.new(tcw.outputs['Normal'],sep.inputs[0])
zr=wN.new('ShaderNodeValToRGB');zr.color_ramp.elements[0].position=.01;zr.color_ramp.elements[0].color=(.65,.72,.70,1);zr.color_ramp.elements[1].position=.64;zr.color_ramp.elements[1].color=(.19,.39,.57,1);wL.new(sep.outputs['Z'],zr.inputs['Fac']);wL.new(zr.outputs['Color'],wN['Background'].inputs['Color'])
craft=B('Harbour departures | physical 11m hulls and wake cuts',C)
for j,(x,y,yaw) in enumerate([(-162,-350,.32),(88,-301,-.57),(325,-388,.64)]):
 cs,sn=math.cos(yaw),math.sin(yaw)
 def wc(dx,dy,z):return x+dx*cs-dy*sn,y+dx*sn+dy*cs,z
 form=[(-1.4,-3.4),(-.98,-4.6),(0,-5.6),(.98,-4.6),(1.4,-3.4),(1.37,3.4),(.80,5.1),(-.8,5.1),(-1.37,3.4)]
 craft.add([wc(a*(1.0 if k else .64),b*(1.0 if k else .92),-.9 if k==0 else .42) for k in [0,1] for a,b in form],[tuple(range(8,-1,-1)),tuple(range(9,18))]+[(n,(n+1)%9,(n+1)%9+9,n+9) for n in range(9)],ivory)
 P=wc(0,.86,.42);box(craft,*P,1.80,3.08,.96,glass,yaw);P=wc(0,.90,1.38);box(craft,*P,2.02,3.61,.22,roof,yaw);pipe(craft,wc(.45,0,1),wc(.45,0,3.25),.055,copper,5)
 for sign in [-1,1]:
  craft.add([wc(sign*a,b,-.28) for a,b in [(1.20,3.0),(1.52,3.4),(5.9,22),(13.2,37),(7.8,23)]],[(0,1,2,3,4)],foam)
craft.end()
for name,(loc,target,lens) in VIEW.items():
 c=bpy.data.cameras.new(name);c.type='PERSP';c.lens=lens;c.sensor_width=36;c.clip_start=.5;c.clip_end=18000;o=bpy.data.objects.new(name,c);L.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
# A physical orthographic camera; exactly 2,100 m across, north up.
cd=bpy.data.cameras.new('plan-north');cd.type='ORTHO';cd.ortho_scale=2100;cd.clip_end=9000
plan=bpy.data.objects.new('plan-north',cd);L.objects.link(plan);plan.location=(-60,-140,3200);plan.rotation_euler=(0,0,0)

def setup(view):
 A.hide_render=('generic' in view);G.hide_render=not A.hide_render
 A.hide_viewport=A.hide_render;G.hide_viewport=G.hide_render
 sc.camera=bpy.data.objects[view]
 sc.render.resolution_x=1365 if view=='plan-north' else v.width;sc.render.resolution_y=1001 if view=='plan-north' else round(v.width*9/16)
# Record parents after appending. Relative sources, plain SHA-256, no external runtime link.
if v.blend:
 srcs=[landmark_file,generic_file,HERE.parent/'growth'/'build_growth.py']
 manifest={'units':'meters, +X east +Y north +Z up','mode':'original editable A4 concept, not runtime',
  'inputs':{str(f.relative_to(HERE.parent)).replace(chr(92),'/'):hashlib.sha256(f.read_bytes()).hexdigest() for f in srcs},
  'instances':{o.name:{'relative_file':o['source_file'],'collections':o['source_collections'],'location':list(o.location)} for o in bpy.data.objects if 'source_file' in o},
  'landmark':{'center_m':[0,0,0],'sphere_center_m':[0,0,55],'sphere_diameter_m':32,'podium_m':120,'ring_outer_m':[96,73,50],'radial_band_m':[3.8,2.65,2.05],'axial_width_m':[5.8,3.25,2.5]},
  'east_terrace':{'id':'E17.K-ATTN','site_m':[225,75,0],'primary_center_xy':[225,76.4],'primary_body_wdh_m':[7.6,4.8,3.86],'state':3,'method':'remodel from original shared dimensions, not same mesh'},
  'foldleaf':{'id':'generic.foldleaf.library','origin_m':[100,-50,0],'entry':'-Y'},
  'external_libraries':sorted({o.library.filepath for o in bpy.data.user_map() if o.library})}
 if manifest['external_libraries']:raise RuntimeError('Native A4 file must not rely on external asset libraries')
 (out/'linked-concepts.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

setup('v05-ai')
if v.blend:
 sc.render.filepath='//v05-ai.png';bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(out/'bay-study.blend'),compress=True)
for name in [i.strip() for i in v.views.split(',') if i.strip()]:
 if name not in VIEW and name!='plan-north':raise ValueError(name)
 setup(name);sc.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
