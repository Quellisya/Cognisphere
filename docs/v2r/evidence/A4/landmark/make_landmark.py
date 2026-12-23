# Cognisphere | A4 concept study | original parametric architecture, in metres.
# Blender 5.3.1: blender --background --factory-startup --python make_landmark.py -- [--out PATH] [--views all|hero,front,...] [--device auto|cpu] [--scale 100]
from pathlib import Path
import sys, math, argparse, json
import bpy, bmesh
from mathutils import Vector, Matrix
from math import sin, cos, pi, radians
argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
ap=argparse.ArgumentParser()
ap.add_argument('--out',type=Path,default=Path(__file__).resolve().parent)
ap.add_argument('--views',default='all')
ap.add_argument('--device',default='auto',choices=['auto','cpu'])
ap.add_argument('--scale',type=int,default=100)
ap.add_argument('--no-blend',action='store_true')
args=ap.parse_args(argv); out=args.out.resolve(); out.mkdir(exist_ok=True,parents=True)
if not 1 <= args.scale <= 200: raise ValueError('scale from 1 to 200')
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; sc.unit_settings.system='METRIC'; sc.unit_settings.scale_length=1
sc.render.engine='CYCLES'; sc.cycles.samples=24; sc.cycles.use_denoising=True
sc.render.threads_mode='FIXED'; sc.render.threads=6
device='CPU'
if args.device=='auto':
    pref=bpy.context.preferences.addons['cycles'].preferences
    try:
        pref.compute_device_type='OPTIX'; ds=pref.get_devices_for_type('OPTIX')
        if any(d.type=='OPTIX' for d in ds):
            for d in ds: d.use=d.type=='OPTIX'
            sc.cycles.device='GPU'; device='OPTIX: '+', '.join(d.name for d in ds if d.type=='OPTIX')
    except (RuntimeError,TypeError): pass
print('A4 DEVICE',device,flush=True)
sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'
sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGB'; sc.render.image_settings.color_depth='8'; sc.render.image_settings.compression=28
sc.render.resolution_percentage=args.scale; sc.render.film_transparent=False
world=bpy.data.worlds.new('Daylight | mineral coast'); sc.world=world; world.use_nodes=True
bg=world.node_tree.nodes.get('Background'); bg.inputs['Color'].default_value=(.55,.68,.80,1); bg.inputs['Strength'].default_value=.42
def coll(name,parent=None):
    c=bpy.data.collections.new(name); (parent or sc.collection).children.link(c); return c
SITE=coll('01 | Site & public foyer'); RINGS=coll('02 | Three independent rotors'); CORE=coll('03 | Floating instrument'); STATIC=coll('04 | Fixed saddles and bearings'); STUDY=coll('05 | Exploded bearing study - not part of building'); SET=coll('06 | Camera and studio')
STUDY.hide_render=True
def linear(v):
    v=v/255
    return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
materials={}
def material(key,name,h,rough,metal=0.,em=0.,trans=0.):
    m=bpy.data.materials.new(key+' | '+name); m.use_nodes=True
    rgb=tuple(linear(int(h[i:i+2],16)) for i in (0,2,4))+(1,)
    bs=m.node_tree.nodes.get('Principled BSDF'); bs.inputs['Base Color'].default_value=rgb
    bs.inputs['Roughness'].default_value=rough; bs.inputs['Metallic'].default_value=metal
    if trans: bs.inputs['Transmission Weight'].default_value=trans; bs.inputs['IOR'].default_value=1.47
    if em: bs.inputs['Emission Color'].default_value=rgb; bs.inputs['Emission Strength'].default_value=em
    m.diffuse_color=rgb; m['color_srgb']=h; m['roughness']=rough; m['metallic']=metal; m['emission']=em; m['transmission']=trans
    materials[key]=m; return m
material('M01','quarried slate','647675',.64)
material('M02','mineral concrete','9ca8a3',.7)
material('M03','warm bone enamel','e9deca',.28,.22)
material('M04','pearl alloy','c1ccc8',.32,.55)
material('M05','deep graphite','263841',.38,.45)
material('M06','machined steel','9faeaf',.23,.89)
material('M07','bronze bearing sleeve','ae8760',.33,.77)
material('M08','smoked blue laminate','24535d',.24,.32,trans=.12)
material('M09','jade secondary shell','40717a',.31,.48)
material('M10','localized amber glass','eeb368',.27,.13,em=.68)
material('M11','graphite seal','142630',.57,.02)
material('M12','cool edge glass','78a6a7',.25,.49)
material('M13','drawing stage','748484',.83)
material('M14','scale figures','475763',.63,.08)
material('M15','warm jacket','bd865b',.56)
material('M16','closed dark basin','426367',.26,.61)
def grp(name,c,parent=None,xyz=(0,0,0),basis=None):
    o=bpy.data.objects.new(name,None); c.objects.link(o); o.parent=parent; o.location=xyz
    if basis is not None: o.rotation_mode='QUATERNION'; o.rotation_quaternion=basis.to_quaternion()
    o.empty_display_size=2.2; return o
def V(x): return Vector(x)
I=Matrix.Identity(3); O=V((0,0,55))
def rz(a): return Matrix.Rotation(radians(a),3,'Z')
def rx(a): return Matrix.Rotation(radians(a),3,'X')
def frame(cols): return Matrix([tuple(x) for x in cols]).transposed()
def axes_of(n):
    n=V(n).normalized(); r=V((0,0,1)) if abs(n.z)<.9 else V((0,1,0))
    x=r.cross(n).normalized(); return x,n.cross(x).normalized(),n
class Mesh:
    def __init__(self): self.v=[]; self.f=[]; self.k=[]
    def mesh(self,v,f,k):
        off=len(self.v);self.v.extend([tuple(p) for p in v]);self.f.extend([tuple(off+i for i in face) for face in f])
        self.k.extend(k if isinstance(k,list) else [k]*len(f))
    def box(self,center,dims,k,orient=I):
        h=V(dims)*.5; v=[]
        for x,y,z in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]:
            v.append(V(center)+orient@V((x*h.x,y*h.y,z*h.z)))
        self.mesh(v,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],k)
    def rod(self,a,b,r,k,vertices=20,r2=None):
        a,b=V(a),V(b); x,y,n=axes_of(b-a)
        v=[c+rr*(cos(2*pi*i/vertices)*x+sin(2*pi*i/vertices)*y) for c,rr in [(a,r),(b,r if r2 is None else r2)] for i in range(vertices)]
        f=[tuple(reversed(range(vertices))),tuple(range(vertices,vertices*2))]
        for i in range(vertices):
            j=(i+1)%vertices;f.append((i,j,vertices+j,vertices+i))
        self.mesh(v,f,k)
    def beam(self,a,b,w,h,k,up=(0,1,0)):
        a,b=V(a),V(b);z=(b-a).normalized(); y=V(up)-z*V(up).dot(z)
        if y.length<.01: y=V((0,0,1))-z*z.z
        y.normalize();x=y.cross(z).normalized()
        self.box((a+b)*.5,(w,h,(b-a).length),k,frame((x,y,z)))
    def poly(self,poly,lo,hi,k): # XY polygon extruded along Z
        n=len(poly); v=[(x,y,z) for z in (lo,hi) for x,y in poly]; f=[tuple(reversed(range(n))),tuple(range(n,n*2))]
        for i in range(n): j=(i+1)%n; f.append((i,j,n+j,n+i))
        self.mesh(v,f,k)
    def cheek(self,p,lo,hi,k): # XZ polygon extruded along Y
        n=len(p);v=[(x,y,z) for y in (lo,hi) for x,z in p];f=[tuple(range(n)),tuple(reversed(range(n,n*2)))]
        for i in range(n):j=(i+1)%n;f.append((i,n+i,n+j,j))
        self.mesh(v,f,k)
    def strip(self,ri,ro,d0,d1,a0,a1,k,steps=8,xy=False):
        v=[]; f=[]
        for i in range(steps+1):
            a=radians(a0+(a1-a0)*i/steps)
            for r,d in ((ri,d0),(ro,d0),(ro,d1),(ri,d1)):
                v.append((r*cos(a),r*sin(a),d) if xy else (r*cos(a),d,r*sin(a)))
        for i in range(steps):
            j=4*i
            for z in range(4): f.append((j+z,j+(z+1)%4,j+4+(z+1)%4,j+4+z))
        f.extend([(3,2,1,0),tuple(4*steps+x for x in range(4))]);self.mesh(v,f,k)
    def sphere(self,center,r,k,lon=16,lat=10):
        x,y,z=V(center); v=[(x,y,z-r)]
        for j in range(1,lat):
            f=-pi/2+pi*j/lat
            for i in range(lon):
                a=2*pi*i/lon;v.append((x+r*cos(f)*cos(a),y+r*cos(f)*sin(a),z+r*sin(f)))
        v.append((x,y,z+r));pol=[]
        for i in range(lon):
            j=(i+1)%lon;pol.append((0,1+j,1+i));pol.append((len(v)-1,1+(lat-2)*lon+i,1+(lat-2)*lon+j))
        for j in range(lat-2):
            for i in range(lon):
                k2=(i+1)%lon;a=1+j*lon;pol.append((a+i,a+k2,a+lon+k2,a+lon+i))
        self.mesh(v,pol,k)
    def obj(self,name,c,parent=None,bev=0,smooth=False):
        m=bpy.data.meshes.new(name); m.from_pydata(self.v,[],self.f);m.update()
        for k in dict.fromkeys(self.k): m.materials.append(materials[k])
        idx={mat.name.split(' | ')[0]:i for i,mat in enumerate(m.materials)}
        for p,k in zip(m.polygons,self.k): p.material_index=idx[k]
        # Recompute orientation separately for disjoint manifold components; solids are not boolean-unioned.
        bm=bmesh.new(); bm.from_mesh(m); bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(m);bm.free();m.update()
        if smooth:
            for p in m.polygons:p.use_smooth=True
            m.set_sharp_from_angle(angle=radians(33))
        obj=bpy.data.objects.new(name,m);c.objects.link(obj);obj.parent=parent
        if bev:
            b=obj.modifiers.new('Rounded production-intent edges','BEVEL'); b.width=bev;b.segments=2;b.limit_method='ANGLE';b.angle_limit=radians(21)
            try:
                n=obj.modifiers.new('Face normals','WEIGHTED_NORMAL');n.keep_sharp=True
            except RuntimeError: pass
        return obj
def sqfoot(x,y,w,d,z0,z1,k='M02'):
    m=Mesh();m.box((x,y,(z0+z1)/2),(w,d,z1-z0),k);return m
# Grounded civic plinth: stepping shoreline, concentric expansion joints, inhabited rear apron.
platform=Mesh();platform.rod((0,0,0),(0,0,.58),60,'M01',160)
for z0,z1,r,k in [(.58,.82,59.3,'M02'),(.82,1.15,57.5,'M02'),(1.15,1.51,55.5,'M02'),(1.51,1.90,53.5,'M02'),(1.90,2.30,51.5,'M02'),(2.30,2.67,49.5,'M02'),(2.67,3,47.5,'M02')]:
    platform.rod((0,0,z0),(0,0,z1),r,k,160)
platform.obj('C01 | crescent mineral terrace • 120m',SITE,bev=.045)
terrace=Mesh()
for ri,ro,z in [(33.8,34.0,3.012),(40.1,40.20,3.012),(47.0,47.17,3.014),(51.05,51.14,2.314),(55.0,55.12,1.523),(59.62,59.70,.592)]:
    for n in range(16):
        terrace.strip(ri,ro,z-.018,z,n*22.5+.1,(n+1)*22.5-.1,'M05' if n%4 else 'M07',8,xy=True)
for i in range(24):
    a=radians(i*15); terrace.beam((35*cos(a),35*sin(a),3.009),(47*cos(a),47*sin(a),3.009),.035,.016,'M01',up=(0,0,1))
terrace.obj('C01a | radial movement joints',SITE)
basin=Mesh(); basin.rod((0,0,3.006),(0,0,3.05),22,'M05',120);basin.rod((0,0,3.055),(0,0,3.07),21.34,'M16',120)
for i in range(12): basin.strip(21.55,21.7,3.056,3.087,i*30+.15,(i+1)*30-.15,'M07',10,xy=True)
basin.obj('C01b | sealed central calibration plate',SITE,bev=.015)
# Entry loggia (south), low enough for the large open skyline. Opaque returns and recessed glazing are separate.
foy=Mesh()
for sign in (-1,1):
    p=[(sign*x,y) for x,y in [(4.1,-29.1),(12.8,-29.1),(24,-23),(25,-15),(19,-9),(13,-10),(8,-21),(4.1,-23)]]
    foy.poly(p,3.02,6.47,'M02')
    # Real clerestory void: masonry sill and head are separate, not a dark decal on a full-height wall.
    foy.box((sign*8.53,-30.14,4.055),(8.78,2.1,2.07),'M02')
    foy.box((sign*8.53,-30.14,6.238),(8.78,2.1,.462),'M02')
    for xx in (4.36,12.67):
        foy.box((sign*xx,-30.15,5.555),(.47,2.08,.94),'M02')
    roof=[(sign*x,y) for x,y in [(3.65,-31.8),(13.3,-31.8),(24.7,-23.2),(25.65,-14.9),(19,-8.5),(12.7,-9.5),(7.5,-20.9),(3.65,-22.8)]]
    foy.poly(roof,6.47,6.83,'M03')
    foy.box((sign*4.12,-30.47,4.79),(.48,2.0,3.55),'M04')
    # Tangential rainscreen cassettes on the entry wall either side of the recess.
    for j in range(4):
        x=sign*(5.48+j*1.9); foy.box((x,-31.28,4.08),(1.76,.16,1.82),'M03')
foy.box((0,-29.25,6.73),(9.2,5.0,.55),'M03');foy.box((0,-30.9,6.31),(8.9,1.05,.27),'M05')
foy.obj('C02 | south threshold and gallery wings',SITE,bev=.085)
doors=Mesh()
for x in (-2.8,-1.38,0,1.38,2.8):
    doors.box((x,-28.84,4.65),(.13,.30,3.37),'M06')
for x in (-2.07,-.69,.69,2.07):
    doors.box((x,-28.66,4.47),(1.27,.14,2.83),'M08')
    doors.box((x,-28.66,6.04),(1.27,.14,.17),'M12')
doors.box((0,-28.77,6.17),(5.82,.35,.18),'M06');doors.box((0,-28.83,5.94),(5.65,.16,.09),'M05')
for x in (-.23,.23):doors.rod((x,-28.93,4.07),(x,-28.93,4.55),.025,'M07',10)
doors.box((0,-28.94,3.06),(5.76,.7,.11),'M06')
for y in (-30.6,-30.36,-30.12): doors.box((0,y,3.037),(6.66,.07,.056),'M05')
doors.box((0,-30.79,6.143),(5,.08,.09),'M10')
doors.obj('C02b | 1.9m recess / glass doors + transom',SITE,bev=.018)
annex=Mesh()
for s in (-1,1):
    annex.poly([(s*x,y) for x,y in [(13,14),(26,11),(39,21),(34,30),(21,33),(12,26)]],3,5.12,'M01')
    annex.poly([(s*x,y) for x,y in [(12.8,13.9),(26,10.7),(39.4,21),(34.3,30.4),(21,33.4),(11.7,26)]],5.12,5.47,'M04')
    for q in range(7):
        annex.box((s*(19.1+.88*q),28.22,5.55),(.48,3.4,.19),'M05')
annex.obj('C02c | rear service galleries and vent array',SITE,bev=.06)
# The public path/ramp crosses stepped rings only in its reserved entrance strip.
ramp=Mesh()
def wedge_strip(x0,x1,y0,y1,z0,z1,k,base):
    ramp.mesh([(x0,y0,base),(x1,y0,base),(x1,y1,base),(x0,y1,base),(x0,y0,z0),(x1,y0,z0),(x1,y1,z1),(x0,y1,z1)],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],k)
wedge_strip(-3.7,3.7,-59.5,-43.8,.66,3.09,'M02',.59)
for x in (-3.76,3.76):wedge_strip(x-.10,x+.10,-59.5,-43.8,.85,3.21,'M04',.58)
ramp.obj('C02d | separate ceremonial access ramp',SITE,bev=.035)
# Low rail sampled from accessible plaza arcs, not a crown of repeated light posts.
rail=Mesh()
for start,end in ((8,58),(122,172),(190,230),(310,350)):
    for j in range(13):
        a=radians(start+(end-start)*j/12);x,y=27.8*cos(a),27.8*sin(a)
        rail.rod((x,y,3.03),(x,y,4.05),.047,'M06',8)
        if j:
            rail.rod((last[0],last[1],4.05),(x,y,4.05),.055,'M06',8)
        last=(x,y)
rail.obj('C02e | public standing rail 1.05m',SITE)
def lathe_materials(R,W,H,n,idx):
    body=Mesh();face=Mesh(); detail=Mesh()
    # Thick dark web lives behind the rainscreen. Centreline wheel rail is the only full-radius envelope.
    body.strip(R-W+.18,R-.32,-H*.33,H*.33,0,360,'M05',240)
    body.strip(R-.55,R,-H*.235,H*.235,0,360,'M06',240)
    body.strip(R-W,R-W+.49,-H*.31,H*.31,0,360,'M04' if idx==0 else 'M06',240)
    arc=360/n
    for j in range(n):
        a=j*arc
        for side in (-1,1):
            d0,d1=sorted((side*H*.30,side*H*.48));d2,d3=sorted((side*H*.48,side*H*.5))
            mat=('M03' if j%6!=4 else 'M04') if idx==0 else ('M04' if idx==1 else ('M07' if j%5==0 else 'M06'))
            face.strip(R-W+.42,R-.35,d0,d1,a+.97,a+arc-.60,mat,9)
            # Outer cover strip is shorter and laps the inner plate, establishing its assembly direction.
            face.strip(R-W*.43,R-.49,d2,d3,a+1.37,a+arc-.96,mat,9)
            detail.strip(R-W+.54,R-W+.66,d2,d3,a+1.18,a+arc-1.16,'M07' if idx==0 else 'M05',7)
            if j%4==0:
                # Amber only on the register keys, not a neon ring.
                detail.strip(R-W*.50,R-W*.42,d2,d3,a+arc*.17,a+arc*.33,'M10',4)
            # Seam shoe, black shadow and two metal caps, masked by immediately adjacent pale panels.
            d4,d5=sorted((side*H*.345,side*H*.425))
            detail.strip(R-W+.48,R-.48,d4,d5,a-.33,a+.67,'M05',2)
            if idx==0:
                ang=radians(a+.18)
                for rr in (R-W+.87,R-1.05):
                    x,z=rr*cos(ang),rr*sin(ang); ys=side*H*.425
                    detail.rod((x,ys-.015*side,z),(x,ys+.057*side,z),.115,'M06',8)
    return body,face,detail
specs=[('R01',48,3.8,5.8,24,0,0),('R02',36.5,2.65,3.25,18,25,48),('R03',25,2.05,2.5,14,-58,-35)]
ring_roots={};rotors={}
for idx,(key,R,W,H,N,tilt,az) in enumerate(specs):
    rig=grp(key+'.plane | fixed axis',RINGS,xyz=O,basis=rz(az)@rx(tilt)); rig['diameter_outer_m']=2*R;rig['width_radial_m']=W;rig['width_axial_m']=H
    rotor=grp(key+'.rotor | rotate local Y only',RINGS,rig);rotor['design_motion']='Change local Y; tests must be made on the future production rig.'
    ring_roots[key]=rig;rotors[key]=rotor
    b,f,d=lathe_materials(R,W,H,N,idx); b.obj(key+'.spine | continuous rail',RINGS,rotor,.095 if idx==0 else .055,True);f.obj(key+'.armor | replaceable overlapping sectors',RINGS,rotor,.055,True);d.obj(key+'.keys | seam shoes and register marks',RINGS,rotor,.023,True)
# Core panels: original staggered meridians, short copper veins and separate surface instrument ports.
core=grp('K00 | independent floating cognitive core',CORE,xyz=O)
def sp(lat,az,r):
    return V((r*cos(lat)*cos(az),r*cos(lat)*sin(az),r*sin(lat)))
def piece(az0,az1,lo,hi,r,key):
    a=Mesh();v=[];f=[];nx=8;ny=5
    for rad in (r-.22,r):
        for iy in range(ny+1):
            lat=radians(lo+(hi-lo)*iy/ny)
            for ix in range(nx+1):
                az=radians(az0+(az1-az0)*ix/nx)+.24*sin(1.6*lat)
                v.append(sp(lat,az,rad))
    sz=(nx+1)*(ny+1)
    for iy in range(ny):
        for ix in range(nx):
            t=iy*(nx+1)+ix; fs=(t,t+1,t+nx+2,t+nx+1); f.append(tuple(reversed(fs)));f.append(tuple(y+sz for y in fs))
    edge=list(range(nx+1))+[j*(nx+1)+nx for j in range(1,ny+1)]+list(range(ny*(nx+1)+nx-1,ny*(nx+1)-1,-1))+[j*(nx+1) for j in range(ny-1,0,-1)]
    for j,t in enumerate(edge):
        u=edge[(j+1)%len(edge)];f.append((t,u,u+sz,t+sz))
    a.mesh(v,f,key);return a
shell=Mesh(); shell.sphere((0,0,0),15.62,'M05',64,36);shell.obj('K01 | graphite under-shell',CORE,core,smooth=True)
surf=Mesh()
for row,(lo,hi,n) in enumerate([(-87,-55,6),(-54,-27,8),(-26,-3,9),(-2,23,9),(24,53,8),(54,87,6)]):
    off=(row%2)*19+row*4
    for j in range(n):
        w=360/n; mm=['M08','M08','M09','M08','M08','M09','M08'][(j+row*2)%7]
        q=piece(j*w+off+.40,(j+1)*w+off-.40,lo,hi,16,mm)
        surf.mesh(q.v,q.f,q.k)
surf.obj('K02 | laminated sea-glass mantle • no imported textures',CORE,core,.035,True)
ports=Mesh()
def surface_port(lat,az,r):
    d=sp(radians(lat),radians(az),1); u,v,_=axes_of(d)
    ports.rod(d*15.88,d*16.08,r,'M06',48);ports.rod(d*16.081,d*16.12,r*.82,'M05',40);ports.rod(d*16.12,d*16.17,r*.55,'M08',40)
    for q in range(9):
        a=2*pi*q/9;p=d*16.09+(u*cos(a)+v*sin(a))*r*.90;ports.rod(p,p+d*.09,r*.047,'M07',8)
    for q in range(6):
        a=radians(10+q*14);b=radians(19+q*14);p=d*16.16+(u*cos(a)+v*sin(a))*r*.69;v2=d*16.16+(u*cos(b)+v*sin(b))*r*.69;ports.rod(p,v2,.055,'M10',8)
for lat,az,r in [(13,-67,2.01),(-39,-133,.88),(29,110,1.36)]:surface_port(lat,az,r)
ports.obj('K03 | three discrete instrument ports',CORE,core,.016,True)
# Reusable wheel module in local XYZ: Y = roller axle; +Z = inward toward race.
def wheel_meshes():
    p={}
    wheel=Mesh()
    wheel.rod((0,-1.23,0),(0,1.23,0),2.00,'M05',56);wheel.rod((0,-1.08,0),(0,1.08,0),2.04,'M06',64)
    for y in (-1.22,1.20):
        wheel.rod((0,y-.04,0),(0,y+.04,0),1.98,'M07',56)
    p['rolling drum']=wheel
    axle=Mesh();axle.rod((0,-4.63,0),(0,4.63,0),.61,'M06',48)
    for sign in (-1,1):
        for off,rr,ww in [(1.49,1.23,.30),(2.45,.84,.26),(3.1,.91,.29)]:
            y=sign*off;axle.rod((0,y-ww*.5,0),(0,y+ww*.5,0),rr,'M07' if off<2 else 'M06',48)
    p['axle and collars']=axle
    profile=[(-2.56,-3.8),(2.08,-3.8),(2.22,-2.58),(1.74,-.95),(1.65,.86),(.99,1.57),(-.77,1.7),(-1.64,1.16),(-1.91,-.25)]
    for side in (-1,1):
        name='front' if side<0 else 'rear';lo,hi=sorted((side*3.25,side*4.22))
        m=Mesh();m.cheek(profile,lo,hi,'M04')
        m.cheek([(-2.14,-3.38),(1.73,-3.38),(1.75,-2.80),(-1.98,-2.80)],min(side*4.21,side*4.29),max(side*4.21,side*4.29),'M05')
        p[name+' cheek']=m
        face=Mesh()
        for st,en,rr,k in [(4.22,4.34,1.42,'M05'),(4.34,4.58,1.28,'M07'),(4.58,4.64,.95,'M05'),(4.64,4.71,.74,'M06')]:
            face.rod((0,side*st,0),(0,side*en,0),rr,k,48)
        face.rod((0,side*4.71,0),(0,side*4.76,0),.33,'M05',12)
        p[name+' bearing cover']=face
        fix=Mesh()
        for j in range(8):
            a=2*pi*j/8+pi/8;x,z=1.08*cos(a),1.08*sin(a)
            fix.rod((x,side*4.575,z),(x,side*4.61,z),.123,'M11',12)
            fix.rod((x,side*4.61,z),(x,side*4.71,z),.091,'M06',6)
        for x in (-1.58,1.28):
            for z in (-3.08,-2.41):
                fix.rod((x,side*4.23,z),(x,side*4.35,z),.13,'M06',6)
        fix.rod((.9,side*4.41,1.14),(.96,side*4.54,1.49),.103,'M07',12)
        fix.box((-1.18,side*4.31,-1.92),(.58,.09,.19),'M10')
        p[name+' captive fasteners']=fix
    return p
wms=wheel_meshes();blinks={}
def wheel_instance(name,root,scale=1.0,study=False):
    o={}
    for key,buf in wms.items():
        if key not in blinks:
            obj=buf.obj(name+' | '+key,STATIC,root,.037 if 'cheek' not in key else .085,True);blinks[key]=obj
        else:
            obj=blinks[key].copy();obj.name=name+' | '+key; (STUDY if study else STATIC).objects.link(obj);obj.parent=root
        obj.scale=(scale,)*3;o[key]=obj
    return o
# Two fixed exterior saddles (east and west), each taking a pair of wheels. One principal hero/diagram assembly is E1.
bases=Mesh();struts=Mesh();collars=Mesh();outer_centres=[]
for side in (-1,1):
    for j,deg in enumerate((-52,-69)):
        a=radians(deg if side==1 else -180-deg);u=V((cos(a),0,sin(a)));t=V((-sin(a),0,cos(a)));n=V((0,1,0));basis=frame((t,n,-u))
        pc=O+u*(48+2.04);name=('E' if side>0 else 'W')+str(j+1)
        root=grp('B.'+name+' | exterior roller',STATIC,xyz=pc,basis=basis)
        objs=wheel_instance('B.'+name,root)
        if name=='E1': bearing_anchor=pc.copy();bearing_basis=basis.copy()
        for s in (-1,1):
            foot=V((pc.x+side*(3.4 if j==0 else 2.4),s*(6.0 if j==0 else 5.2),3.37))
            top=pc+basis@V((0,s*3.73,-3.08))
            bases.box((foot.x,foot.y,3.29),(5.1,3.15,.58),'M05');bases.box((foot.x,foot.y,3.70),(4.75,2.95,.28),'M07')
            struts.beam(foot,top,3.3,1.5,'M03');struts.beam(foot+V((side*.78,s*.83,.13)),top+V((side*.78,s*.71,-.25)),.57,.21,'M06')
            collars.beam(foot+V((-side*1.25,s*.75,.3)),top+V((-side*.32,s*.81,-.24)),.34,.19,'M05')
        outer_centres.append(tuple(pc))
    # external ballast wing creates a grounded, less perfectly symmetrical arch silhouette
    xx=side
    bases.poly([(xx*x,y) for x,y in [(20,-8),(37,-12.3),(45.4,-6.1),(44,4.8),(37,10),(20,8)]],3.03,3.55,'M02')
bases.obj('S01 | isolated outer foundation pads',STATIC,bev=.12)
struts.obj('S02 | fixed bone-white splayed saddle struts',STATIC,bev=.15);collars.obj('S03 | joint reveal and tie plates',STATIC,bev=.035)
# Each smaller ring has its own rear stationary follower. The centre remains genuinely empty of support rods;
# these are bearing study positions for a later engineered model, not a claim of structural certification.
secondary=[]
for key,R,tilt,az,degree,scal,foot in [('R02',36.5,25,48,-40,.67,(17,39,3.38)),('R03',25,-58,-35,-168,.52,(-30,31,3.38))]:
    tr=rz(az)@rx(tilt);a=radians(degree);u=tr@V((cos(a),0,sin(a)));t=tr@V((-sin(a),0,cos(a)));n=tr@V((0,1,0))
    pc=O+u*(R+2.04*scal);basis=frame((t,n,-u));root=grp('B.'+key+' | fixed rear follower',STATIC,xyz=pc,basis=basis)
    wheel_instance('B.'+key,root,scal)
    base=Mesh();legs=Mesh();ties=Mesh();paths=[]
    for s in (-1,1):
        start=V(foot)+V((2.7*s,s*1.25,0))
        if key=='R02': elbow=V((start.x+1.5,start.y-3.1,19.0))
        else: elbow=V((start.x-1.8,start.y-3.5,43.8))
        top=pc+basis@V((0,s*3.73*scal,-2.94*scal))
        base.box((start.x,start.y,3.55),(4.2,3.05,.56),'M05')
        legs.beam(start,elbow,1.90,1.48,'M03');legs.beam(elbow,top,1.5,1.04,'M04')
        delta=V((s*.71,.65,0));ties.beam(start+delta,elbow+delta,.4,.29,'M05')
        ties.sphere(elbow,1.02,'M06',16,8);paths.append([list(start),list(elbow),list(top)])
    base.obj('S.'+key+' | service podium sockets',STATIC,bev=.13);legs.obj('S.'+key+' | stationary fork',STATIC,bev=.13);ties.obj('S.'+key+' | heel cap and ties',STATIC,bev=.05, smooth=True)
    secondary.append((key,paths))
# A few recognizable 1.72m non-photographic witnesses set scale, with complete heads/arms and unmarked clothing.
figs=Mesh()
for j,(x,y,floorz) in enumerate([(-6.1,-35.5,3),(-6.9,-34.97,3),(4.7,-38.3,3),(8.3,-30.3,3),(13.9,-25.2,3),(-25.4,-11.2,3),(25.4,8.7,3)]):
    k='M15' if j in (1,3) else 'M14';e=.03*(j%3)
    for sig in (-1,1):
        figs.rod((x+sig*.13,y+sig*e,floorz+.08),(x+sig*.085,y,floorz+.86),.062,'M05',10,.086)
        figs.rod((x+sig*.18,y,floorz+1.29),(x+sig*.22,y-.08,floorz+.84),.053,k,10,.042)
    figs.rod((x,y,floorz+.76),(x,y,floorz+1.34),.15,k,14,.17)
    figs.sphere((x,y,floorz+1.56),.155,'M14',14,9)
figs.obj('C06 | public height figures • 1.72m',SITE,smooth=True)
# Original architectural second read: wing clerestories, curved service galleries, matte sluice ribs.
detail_shell=Mesh();loggia_glass=Mesh();canopy=Mesh()
for ss in (-1,1):
    # Two low stone service bridges read as architecture rather than four isolated display stands.
    poly=[(ss*x,y) for x,y in [(15.2,-4.1),(20.9,-8.5),(31.5,-10.2),(40.3,-6.9),(43.8,-2.1),(42.4,4.9),(34,8.0),(19.7,6.8)]]
    detail_shell.poly(poly,3.53,4.56,'M01'); detail_shell.poly([(x*1.002,y*1.007) for x,y in poly],4.56,4.78,'M04')
    # Roof skylight, framed on a folded diagonal, and a readable breadth hierarchy beside the door.
    skylight=[(ss*x,y) for x,y in [(9.6,-27.4),(12.5,-27.3),(19.7,-21.6),(20.1,-20),(17.3,-20.4),(10.6,-25.6)]]
    detail_shell.poly(skylight,6.84,6.97,'M05')
    sx=sum(x for x,y in skylight)/len(skylight);sy=sum(y for x,y in skylight)/len(skylight)
    detail_shell.poly([(sx+(x-sx)*.91,sy+(y-sy)*.89) for x,y in skylight],6.97,7.03,'M08')
    for j in range(5):
        cross=(ss*(11.4+1.17*j),-26.35+.90*j,7.058); orient=rz(-53 if ss==1 else 53)
        detail_shell.box(cross,(1.64,.105,.075),'M04',orient)
    roof_lip=Mesh()
    for j in range(5):
        cx=ss*(5.47+j*1.52)
        for dx in (-.68,.68): loggia_glass.box((cx+dx,-31.09,5.55),(.13,.26,.94),'M06')
        for zz in (5.13,5.96): loggia_glass.box((cx,-31.09,zz),(1.46,.26,.12),'M05')
        loggia_glass.box((cx,-30.94,5.55),(1.28,.046,.75),'M08')
        loggia_glass.box((cx,-31.461,5.92),(1.41,.11,.086),'M07')
        loggia_glass.box((cx,-31.450,5.24),(1.42,.15,.091),'M04')
        if j<4: loggia_glass.box((cx+ss*.64,-31.419,4.44),(.033,.05,.82),'M05')
    # Undercut punctuation and three guard bollards at threshold, not decorative all-over light.
    for j in range(3):
        p=(ss*(3.65+j*3.78),-33.26,3.01);canopy.rod(p,(p[0],p[1],3.77),.105,'M06',12,.074)
        canopy.rod((p[0],p[1],3.74),(p[0],p[1],3.80),.080,'M10',12)
    for j in range(14):
        cx=ss*(18.6+j*1.22); cy=-8.14-j*.088
        detail_shell.box((cx,cy,4.16),(.65,.11,.40),'M05',rz(-8*ss))
detail_shell.obj('C04 | service bridge cassettes and framed roof lanterns',SITE,bev=.055)
loggia_glass.obj('C04b | clerestory subframes, glass and weather lips',SITE,bev=.024);canopy.obj('C04c | threshold marker caps',SITE,bev=.021)
# Small calibrated register cassettes are asymmetric on purpose. They are bolted to the rotor, not the ground.
register=Mesh()
for j in [1,4,8,10,15,19,22]:
    a0=j*15+1.5;a1=a0+6.8
    for side in (-1,1):
        low,hi=sorted((side*2.788,side*2.895))
        register.strip(45.12,46.14,low,hi,a0,a1,'M05',9)
        for step in range(7):
            pa=a0+.64+step*.82
            register.strip(45.24,45.88 if step not in (0,6) else 46.0,low,hi,pa,pa+.18,'M06' if step!=0 else 'M10',2)
register.obj('R01.registers | seven ceramic index pockets and steel teeth',RINGS,rotors['R01'],.019,True)
# Three short, disjoint data traces follow a sphere panel seam; no encoded state, no emissive planetary atmosphere.
etch=Mesh()
for lo,az0,az1 in [(23.47,-128,-45),(-2.5,16,72),(-26.53,-79,-37)]:
    la=radians(lo)
    for j in range(19):
        a1=radians(az0+(az1-az0)*j/19)+.24*sin(1.6*la);a2=radians(az0+(az1-az0)*(j+1)/19)+.24*sin(1.6*la)
        etch.rod(sp(la,a1,15.94),sp(la,a2,15.94),.068,'M07' if j%6 else 'M10',8)
etch.obj('K04 | recessed broken copper meridians',CORE,core,smooth=True)

# Same linked wheel meshes, not an unrelated redraw. Offset only along the shared local shaft axis.
study_root=grp('E00 | original bearing exploded in working order',STUDY)
exploded=wheel_instance('EX',study_root,1,True)
offsets={'rolling drum':0.,'axle and collars':0.,'front cheek':-2.5,'front bearing cover':-4.3,'front captive fasteners':-5.7,'rear cheek':2.5,'rear bearing cover':4.3,'rear captive fasteners':5.7}
for k,v in exploded.items():v.location.y=offsets[k]
study_stage=Mesh();study_stage.box((0,0,-4.19),(220,220,.40),'M13');study_stage.obj('E01 | clean exploded stage',STUDY)
# Continuous cyclorama behind the isolated concept; no false geographic horizon. Not a landscape asset.
ground=Mesh();backdir=V((75,232,0)).normalized();across=V((backdir.y,-backdir.x,0));surf=[]
for q,z in [(-850.,-.23),(70.,-.23)]+[(70+125*sin(pi*i/64),-.23+125*(1-cos(pi*i/64))) for i in range(1,33)]+[(195,680)]:
    for side in (-1,1): surf.append(backdir*q+across*side*575+V((0,0,z)))
ground.mesh(surf,[(i,i+1,i+3,i+2) for i in range(0,len(surf)-2,2)],'M13')
floor=ground.obj('S00 | curved daylight studio - outside building',SET,smooth=True)
def camera(name,loc,look,lens=45,ortho=0):
    dat=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,dat);SET.objects.link(o);o.location=loc
    o.rotation_euler=(V(look)-V(loc)).to_track_quat('-Z','Y').to_euler()
    dat.clip_start=.05;dat.clip_end=3000;dat.lens=lens;dat.sensor_width=36
    if ortho:dat.type='ORTHO';dat.ortho_scale=ortho
    return o
cams={}
cams['hero']=camera('01 • Southwest perspective',(-75,-232,82),(0,0,43.4),39.8)
cams['front']=camera('02 • S orthographic, look +Y',(0,-250,49),(0,0,49),ortho=138)
cams['side']=camera('03 • E orthographic, look -X',(250,0,49),(0,0,49),ortho=138)
cams['top']=camera('04 • Plan, +Y north',(0,0,300),(0,0,0),ortho=138);cams['top'].rotation_euler=(0,0,0)
cams['back']=camera('05 • N orthographic, look -Y',(0,250,49),(0,0,49),ortho=138)
cams['joint']=camera('06 • Principal east lower bearing',bearing_anchor+V((7.4,-15.5,6.1)),bearing_anchor+V((0,-.5,.40)),55)
cams['entry']=camera('07 • South portal assembly',(10.3,-47.0,7.7),(.0,-28.99,4.82),52)
cams['exploded']=camera('08 • Bearing shaft, exploded',(15.5,-10.7,10.2),(0,0,-.4),ortho=24.5)
# Exact 1m to an evaluated visible bearing-cover face; not a browser test. Origin/reference points use metres.
bpy.context.view_layer.update()
probe_aim=bearing_anchor+bearing_basis@V((.51,-4.66,.32));probe_dir=(bearing_basis@V((-.28,.94,-.18))).normalized()
probe_start=probe_aim-probe_dir*1.9
hit,probe_loc,probe_norm,face_i,probe_obj,wm=sc.ray_cast(bpy.context.evaluated_depsgraph_get(),probe_start,probe_dir,distance=3.1)
if not hit or 'B.E1' not in probe_obj.name: raise RuntimeError('Detail ray did not hit the intended original E1 bearing: '+str(probe_obj))
cams['contact']=camera('09 • bearing plate physical 1m probe',probe_loc-probe_dir,probe_loc,25.5);probe_origin=probe_loc-probe_dir
def light(name,kind,xyz,target,power,size,color):
    dat=bpy.data.lights.new(name,kind);dat.energy=power;dat.color=color
    if kind=='AREA':dat.shape='DISK';dat.size=size
    else: dat.angle=radians(size)
    o=bpy.data.objects.new(name,dat);SET.objects.link(o);o.location=xyz;o.rotation_euler=(V(target)-V(xyz)).to_track_quat('-Z','Y').to_euler();return o
light('Sun through coastal haze','SUN',(-86,-72,144),(0,0,14),2.42,9.0,(1,.90,.75))
light('Soft skylight','AREA',(55,-48,120),(0,0,48),96000,66,(.73,.86,1))
light('Long silver rim','AREA',(-32,88,96),(0,0,45),135000,71,(.74,.90,1))
light('Threshold fill','AREA',(12,-76,29),(0,-2,31),32000,38,(1,.88,.70))
# Landmark assembly identifiers are stable between plates; overlays and foundations are not rotor children.
sc['study']='A4 design-stage concept; none of these stills constitutes a real-time gate test.'
sc['coordinate_contract']='m / Z up / south entrance -Y / drawing north +Y / foundation anchor (0,0,0)'
sc['source_assets']='Original Python geometry and flat Principled materials; no imported models, maps, textures or reference reproductions.'
sc.camera=cams['hero'];sc.render.resolution_x=1440;sc.render.resolution_y=960
STUDY.hide_viewport=True
for scr in bpy.data.screens:
    for area in scr.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.shading.type='SOLID';space.shading.color_type='MATERIAL';space.overlay.show_overlays=False
            space.region_3d.view_distance=175;space.region_3d.view_location=(0,0,44);space.region_3d.view_perspective='CAMERA'
bpy.context.preferences.filepaths.save_version=0
if not args.no_blend: bpy.ops.wm.save_as_mainfile(filepath=str(out/'meridian-loom.blend'),compress=True)
# Exact art-directed views; all four orthos share 138m image span and identical 840px square resolution.
dims={'hero':(1440,960), 'front':(840,840),'side':(840,840),'top':(840,840),'back':(840,840),'joint':(1000,690),'entry':(1000,690),'exploded':(1080,750),'contact':(880,600)}
selected=list(cams) if args.views=='all' else ([] if args.views=='none' else args.views.split(','))
for k in selected:
    if k not in cams: raise ValueError('Unknown camera '+k)
    orth=k in ['front','side','top','back']; exp=k=='exploded'
    for c in [SITE,RINGS,CORE,STATIC]: c.hide_render=exp
    STUDY.hide_render=not exp; STUDY.hide_viewport=not exp; floor.hide_render=orth or exp
    sc.render.film_transparent=orth;sc.render.image_settings.color_mode='RGBA' if orth else 'RGB'
    sc.camera=cams[k];sc.render.resolution_x,sc.render.resolution_y=dims[k]
    sc.cycles.samples=40 if k in ('hero','joint','contact') else (26 if not orth else 18)
    sc.render.filepath=str(out/(k+'.png'));print('A4 VIEW',k,flush=True);bpy.ops.render.render(write_still=True)
for c in [SITE,RINGS,CORE,STATIC]: c.hide_render=False
STUDY.hide_render=True;STUDY.hide_viewport=True;floor.hide_render=False
bpy.context.view_layer.update()
def bounds(cols):
    coords=[]
    for col in cols:
        for ob in col.objects:
            if ob.type=='MESH':coords.extend([ob.matrix_world@V(p) for p in ob.bound_box])
    return [[round(min(v[i] for v in coords),4) for i in range(3)],[round(max(v[i] for v in coords),4) for i in range(3)]]
def actual_measured_ring(key):
    # Measure original ring vertex envelopes in their own plane (not orientation-dependent world AABB).
    oblist=[ob for ob in RINGS.objects if ob.type=='MESH' and ob.parent==rotors[key]]
    vv=[v.co for ob in oblist for v in ob.data.vertices]
    return {'rmin_m':round(min(math.hypot(v.x,v.z) for v in vv),4),'rmax_m':round(max(math.hypot(v.x,v.z) for v in vv),4),'full_axial_width_m':round(max(v.y for v in vv)-min(v.y for v in vv),4),'num_parts':len(oblist)}
measure={}
for key,R,W,H,N,tilt,az in specs:measure[key]={'measured':actual_measured_ring(key),'sectors':N,'tilt_X_deg':tilt,'then_azimuth_Z_deg':az}
def swept_dist(point,spec):
    key,R,W,H,N,tilt,az=spec;p=(rz(az)@rx(tilt)).transposed()@(V(point)-O);rr=math.hypot(p.x,p.z)
    return math.hypot(max(R-W-rr,rr-R,0),max(abs(p.y)-H*.5,0))
# Sample axial centre-lines of stationary legs vs conservative moving ANNULAR boxes; not dynamics/contact stress.
gaps=[]
for key,paths in secondary:
    for i,path in enumerate(paths):
        for si,spec in enumerate(specs):
            g=min(swept_dist(V(a).lerp(V(b),t/100),spec) for a,b in zip(path,path[1:]) for t in range(101))
            gaps.append({'leg':key+'-'+str(i),'against':spec[0],'centreline_min_m':round(g,3)})
res={'phase':'A4 concept; not production/G0','blender':bpy.app.version_string,'device':device,'unit':'metre','baseline':'19ecac4b9e483ab8c50f75f3bd3d48384e8e4f76','anchor':[0,0,0],'sphere_center':[0,0,55],'assembly_object_bounds_m':bounds([SITE,RINGS,CORE,STATIC]),'rings':measure,'outer_wheel_centers':[[round(a,3) for a in q] for q in outer_centres],'rear_fork_screen':gaps,'source_mesh_objects':sum(1 for c in [SITE,RINGS,CORE,STATIC] for ob in c.objects if ob.type=='MESH'), 'exploded_linked_parts':len(exploded),'views':{k:{'w':round(dims[k][0]*args.scale/100),'h':round(dims[k][1]*args.scale/100),'projection':o.data.type,'orthoscale_m':o.data.ortho_scale if o.data.type=='ORTHO' else None,'lens_mm':o.data.lens if o.data.type=='PERSP' else None,'camera_m':[round(v,4) for v in o.location]}for k,o in cams.items()}}
res['contact_probe']={'target_mesh':probe_obj.name,'view':'contact.png','physical_central_ray_to_surface_m':round((probe_origin-probe_loc).length,6),'world_hit_m':[round(n,6) for n in probe_loc]}
from bpy_extras.object_utils import world_to_camera_view
def projected(cam,xyz):
    sc.render.resolution_x,sc.render.resolution_y=dims[cam];sc.render.resolution_percentage=100
    p=world_to_camera_view(sc,cams[cam],V(xyz))
    return [round(p.x,6),round(1-p.y,6)]
res['plate_anchors_uv']={}
for name,p in [('wheel',(0,0,1.6)),('axle',(.2,2.5,.35)),('front cheek',(-1.6,-6.35,-2.3)),('front bearing cover',(0,-8.93,.73)),('front fasteners',(0,-10.39,1.0)),('rear cheek',(-1,6.4,-1.4)),('rear cover',(0,8.9,.8)),('rear fasteners',(0,10.31,1.06))]:
    res['plate_anchors_uv'][name]=projected('exploded',p)
res['ring_shell_pair_clearance_lower_bounds_m']={'R01_vs_R02':round(44.2-math.hypot(36.5,3.25/2),3),'R02_vs_R03':round(33.85-math.hypot(25,2.5/2),3)}
(out/'measurements.json').write_text(json.dumps(res,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
print('A4 DONE',device,measure,flush=True)

