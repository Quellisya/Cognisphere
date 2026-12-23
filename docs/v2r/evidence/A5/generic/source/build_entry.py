"""Foldleaf A5 near-field slice. Native high detail, UV0 and packed maps. Apache-2.0."""
import bpy,math,json,sys,argparse
from pathlib import Path
from mathutils import Vector,Quaternion
from math import pi,sin,cos
ROOT=Path(__file__).resolve().parents[1]; MAPS=ROOT.parent/'materials'/'maps'
p=argparse.ArgumentParser();p.add_argument('--no-render',action='store_true');p.add_argument('--samples',type=int,default=16)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;sc.name='A5_Foldleaf_Entrance_High'
sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1
sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=a.samples;sc.cycles.use_denoising=True
sc.cycles.max_bounces=7;sc.cycles.transparent_max_bounces=5;sc.cycles.transmission_bounces=4
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB';sc.render.resolution_x=960;sc.render.resolution_y=640;sc.render.resolution_percentage=100
sc.view_settings.view_transform='AgX';sc.view_settings.exposure=0;sc.view_settings.gamma=1
world=bpy.data.worlds.new('Reference neutral environment');sc.world=world;world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.75,.78,.79,1);world.node_tree.nodes['Background'].inputs[1].default_value=.48
sund=bpy.data.lights.new('Fixed noon light','SUN');sund.energy=3.0;sund.angle=math.radians(6);sun=bpy.data.objects.new('Sun direction',sund);sc.collection.objects.link(sun)
sun.location=(-5,-7,9);sun.rotation_euler=(-sun.location).to_track_quat('-Z','Y').to_euler()
stdgroup=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree');stdgroup.interface.new_socket(name='Occlusion',in_out='INPUT',socket_type='NodeSocketFloat');stdgroup.nodes.new('NodeGroupOutput');stdgroup.nodes.new('NodeGroupInput')
def lin(x):return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def rgb(hexv):return tuple(lin(int(hexv[i:i+2],16)/255) for i in (0,2,4))+(1,)
def solid(n,c,metal,rough,em=0,trans=0):
    m=bpy.data.materials.new(n);m.use_nodes=True;x=m.node_tree.nodes.get('Principled BSDF')
    m.diffuse_color=rgb(c);x.inputs['Base Color'].default_value=rgb(c);x.inputs['Metallic'].default_value=metal;x.inputs['Roughness'].default_value=rough
    if em:x.inputs['Emission Color'].default_value=rgb(c);x.inputs['Emission Strength'].default_value=em
    if trans:x.inputs['Transmission Weight'].default_value=trans;x.inputs['IOR'].default_value=1.46
    return m
def mapped(key,base,path,normal_amp=1.):
    m=solid(key,base,.0,.5);nt=m.node_tree;bs=nt.nodes.get('Principled BSDF');t={}
    for suffix in ['basecolor','normal','orm']:
        fn=path.parent/(path.name+'_'+suffix+'.png')
        if not fn.is_file():raise FileNotFoundError('Required original map: '+str(fn))
        im=bpy.data.images.load(str(fn),check_existing=True);im.colorspace_settings.name='sRGB' if suffix=='basecolor' else 'Non-Color';im.pack();im.filepath='//'+fn.name
        node=nt.nodes.new('ShaderNodeTexImage');node.image=im;node.location=(-640,{'basecolor':220,'normal':-55,'orm':-340}[suffix]);t[suffix]=node
    norm=nt.nodes.new('ShaderNodeNormalMap');norm.inputs['Strength'].default_value=normal_amp;nt.links.new(t['normal'].outputs['Color'],norm.inputs['Color']);nt.links.new(norm.outputs['Normal'],bs.inputs['Normal'])
    sep=nt.nodes.new('ShaderNodeSeparateColor');nt.links.new(t['orm'].outputs['Color'],sep.inputs['Color'])
    nt.links.new(sep.outputs['Green'],bs.inputs['Roughness']);nt.links.new(sep.outputs['Blue'],bs.inputs['Metallic'])
    oc=nt.nodes.new('ShaderNodeGroup');oc.node_tree=stdgroup;nt.links.new(sep.outputs['Red'],oc.inputs['Occlusion'])
    nt.links.new(t['basecolor'].outputs['Color'],bs.inputs['Base Color']);m['family']=key;m['uv']='UV0 tangent +Y; one unit = one metre unless G11';return m
stone=mapped('M03_BoneShell','E9DECA',MAPS/'M03',.72)
coal=mapped('M05_Graphite','263841',MAPS/'M05',.85)
metal=mapped('M06_BrushedMetal','9FAEAF',MAPS/'M06',.75)
brass=mapped('M07_AnodizedBronze','AE8760',MAPS/'M07',.72)
joint=mapped('M09_JadeShingle','40717A',MAPS/'M09',.72)
wear=mapped('G11_TreadWear','4B5659',ROOT/'textures'/'G11_threshold',.87)
seal=solid('G02_EPDM_seal','263034',.02,.87);smoke=solid('M08_SmokeGlass_dual','A3BDBC',.025,.125,trans=.92);amber=solid('M10_PinpointAmber','EEB368',.15,.38,.25)
liner=solid('G08_InsetLiner','586A6A',.12,.78);darkglass=solid('G09_InnerGlass','91A9AA',.02,.145,trans=.93);matte=solid('G10_StudioGround','465156',.00,.89)
collections={};cur='';cnt=0
def group(n):
    global cur;cur=n
    if n not in collections:
        col=bpy.data.collections.new(n);sc.collection.children.link(col);collections[n]=col
def obj(n,me,ma=None):
    global cnt
    ob=bpy.data.objects.new(n,me);collections[cur].objects.link(ob)
    if ma is not None:me.materials.append(ma)
    ob['assembly']=cur;ob['part_id']=n;cnt+=1;return ob
def uv_loop(me,worldc,kind='planar'):
    layer=me.uv_layers.new(name='UVMap');ox,oy,oz=worldc
    for face in me.polygons:
        n=face.normal;axis=max(range(3),key=lambda k:abs(n[k]))
        for li in face.loop_indices:
            v=me.vertices[me.loops[li].vertex_index].co;x,y,z=v.x+ox,v.y+oy,v.z+oz
            if kind=='tread' and axis==2:u=(x+2.55)/5.10;v0=(y+1.20)/1.28
            elif kind=='tread' and axis==1:u=(x+2.55)/5.10;v0=(.015 if n.y<0 else .97)+(z+.074)/1.28*(1 if n.y<0 else -1)
            elif kind=='tread':u=(y+1.20)/5.1;v0=(z+.074)/1.28
            elif axis==2:u=x;v0=y*(1 if n.z>0 else -1)
            elif axis==1:u=x*(1 if n.y<0 else -1);v0=z
            else:u=y*(1 if n.x>0 else -1);v0=z
            layer.data[li].uv=(u,v0)
def mesh(n,v,f,ma,pos=(0,0,0),bevel=.012,normals=None,uv='planar'):
    me=bpy.data.meshes.new(n);me.from_pydata(v,[],f);me.update();o=obj(n,me,ma);o.location=pos;uv_loop(me,pos,uv)
    if normals:
        for fc in me.polygons:
            if fc.index in normals:fc.use_smooth=True
    if bevel:
        mod=o.modifiers.new('G03_Rounded_machining','BEVEL');mod.width=bevel;mod.segments=4 if bevel>.008 else 3;mod.limit_method='ANGLE';mod.angle_limit=.12;mod.harden_normals=True
    return o
def block(n,x,y,z,w,d,h,ma,b=.015):
    A,B,C=w/2,d/2,h/2
    return mesh(n,[(-A,-B,-C),(A,-B,-C),(A,B,-C),(-A,B,-C),(-A,-B,C),(A,-B,C),(A,B,C),(-A,B,C)],
        [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],ma,(x,y,z),min(b,A*.42,B*.42,C*.42))
def extr_xz(n,verts,y0,y1,ma,b=.012):
    # profile (x,z) must be CCW: front normal -Y
    vc=[(x,y,z) for y in [y0,y1] for x,z in verts];N=len(verts);fs=[tuple(range(N)),tuple(reversed(range(N,2*N)))]+[(i,i+N,(i+1)%N+N,(i+1)%N) for i in range(N)]
    return mesh(n,vc,fs,ma,bevel=b)
def extr_yz(n,verts,x0,x1,ma,b=.012,uv='planar'):
    vc=[(x,y,z) for x in [x0,x1] for y,z in verts];N=len(verts)
    fs=[tuple(reversed(range(N))),tuple(range(N,2*N))]+[(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)]
    return mesh(n,vc,fs,ma,bevel=b,uv=uv)
def stick(n,A,B,w,d,m,b=.01):
    A=Vector(A);B=Vector(B);o=block(n,*((A+B)*.5),w,d,(B-A).length,m,b);o.rotation_quaternion=(B-A).to_track_quat('Z','Y');o.rotation_mode='QUATERNION';return o
def cylinder(n,A,B,r,ma,nside=20,b=.003):
    A=Vector(A);B=Vector(B);h=(B-A).length
    v=[(r*cos(i*2*pi/nside),r*sin(i*2*pi/nside),z) for z in [-h*.5,h*.5] for i in range(nside)]
    fs=[tuple(range(nside-1,-1,-1)),tuple(range(nside,2*nside))]+[(i,(i+1)%nside,(i+1)%nside+nside,i+nside) for i in range(nside)]
    o=mesh(n,v,fs,ma,tuple((A+B)/2),b,normals=(set(range(2,len(fs))) if nside>=12 else None));o.rotation_mode='QUATERNION';o.rotation_quaternion=(B-A).to_track_quat('Z','Y');return o
def socket(n,x,y,z,r=.045):
    # Solid captive screw with recessed dark six-sided cavity, front (-Y), no pasted-on cross.
    N=12;v=[];fs=[];rads=[(r,y+.006),(r,y-.019),(r*.56,y-.019),(r*.49,y-.007)]
    for R,Y in rads:
        for i in range(N):
            angle=i*2*pi/N;rad=R if len(v)<2*N or i%2==0 else R*.8660254
            v.append((x+rad*cos(angle),Y,z+rad*sin(angle)))
    for j in range(3):
        for i in range(N):
            k=(i+1)%N;fs.append((j*N+i,j*N+k,(j+1)*N+k,(j+1)*N+i))
    fs.append(tuple(3*N+i for i in range(N)));return mesh(n,v,fs,metal,bevel=.001)
def both(x0,x1,z,w,h,ma,depth=.05,y=0):
    for x in [x0,x1]:block('Retainer',x,y,z,w,depth,h,ma)
def gasket_frame(n,x,y,z,w,h,t,d,ma):
    for k in [-1,1]:
        block(n+' vertical',x+k*(w*.5-t*.5),y,z,t,d,h,ma,.005)
        block(n+' horizontal',x,y,z+k*(h*.5-t*.5),w-2*t,d,t,ma,.005)
# Sliced house axes: A4 original origin translated +(0,7.18,-.91).
group('A00_Masonry')
# Backer remains behind construction; front seams genuinely recess.
for x,w in [(-3.61,1.36),(3.65,1.32),(10.00,1.16)]:
    block('Shadow backer',x,.49,2.98,w,.59,6.10,coal,.022)
    for iz in range(4):
        lo=[-.04,1.08,2.75,4.52][iz];hi=[1.08,2.75,4.52,6.02][iz]
        x0=x-w*.5+.022;x1=x+w*.5-.022
        # Individually faceted with narrow diagonal shoulder; no continuous bright outline.
        profile=[(x0,lo+.019),(x1-.08,lo+.019),(x1,lo+.095),(x1,hi-.022),(x0+.10,hi-.022),(x0,hi-.125)]
        extr_xz('Pressure formed wall plate',profile,-.195+(iz%2)*.016,.40,stone if iz in (1,3) else joint,.028)
        if iz==2:
            for b in [-1,1]:socket('Plate locking plug',x+b*(w*.5-.14),-.204,hi-.14,.033)
for x,w in [(0,5.74),(7.03,5.54)]:
    block('Soffit interior closure',x,.39,5.93,w,.61,.67,coal,.025)
# Light baffles, rails and display objects actually behind the glass make parallax legible.
for i in range(7):
    z=1.36+i*.393
    extr_yz('Deep window sun blade',[(.53,z),(.87,z+.096),(.87,z+.135),(.53,z+.038)],4.73,9.32,joint,.005)
for x in [5.23,8.13]:
    block('Interior book bracket',x,.817,2.38,.078,.12,1.54,metal,.013)
    for j in range(3):block('Faint standing folio edge',x+.17+j*.11,.824,2.57+j*.04,.053,.116,.59+j*.044,liner,.008)
for x in [-1.49,1.49]:
    block('Door vision deep rear reveal',x,.86,2.01,.064,.14,2.55,stone,.012)
# Rear interior surface visible behind glass, contained in slice, NOT a full hall.
block('Interior wall shade',3.14,1.28,2.89,14.72,.23,5.85,liner,.03)
for i in range(15):block('Rear quiet rib',-3.60+i*.98,1.065,2.81,.055,.11,5.54,coal,.006)
group('A01_Soffit')
# Central folded weather hood, asymmetric service end cuts, and under-soffit light recess.
extr_xz('Folded canopy left',[(-3.26,5.38),(-.16,5.53),(-.16,5.71),(-3.26,5.57)],-1.17,.70,joint,.028)
extr_xz('Folded canopy right',[(-.16,5.53),(3.22,5.43),(3.22,5.61),(-.16,5.71)],-1.17,.70,joint,.028)
for X,Z in [(-3.18,5.46),(-.16,5.58),(3.14,5.51)]:block('Fascia waterproof tie',X,-.59,Z,.059,1.66,.215,metal,.006)
for k in [-1,1]:
    stick('Hood knee',(k*2.67,-.12,4.77),(k*2.67,-1.01,5.36),.13,.18,coal)
    block('Hood mounting plate',k*2.67,-.08,4.83,.30,.12,.62,metal,.021)
    for zz in [4.61,5.04]:socket('Hood anchor bolt',k*2.67,-.15,zz,.029)
block('Recessed hood channel',0,-.915,5.445,3.38,.15,.13,coal,.018)
block('Frosted slot under canopy',0,-.928,5.378,2.72,.060,.022,amber,.005)
group('P01_FixedFrame')
for k in [-1,1]:
    # Stone sleeve built in segments with a recessed joint; reveal remains full depth.
    for iz,(lo,hi) in enumerate([(0,.52),(.52,2.06),(2.06,3.48),(3.48,4.73)]):
        x=k*2.59;w=.49;cc=.028 if iz in [0,3] else .045
        prof=[(x-w/2,lo+.013),(x+w/2-.048,lo+.013),(x+w/2,lo+.061),(x+w/2,hi-.012),(x-w/2+.048,hi-.012),(x-w/2,hi-.060)]
        extr_xz('Jamb dressed stone '+str(iz),prof,-.55,.67,stone,cc)
    block('Continuous jamb shadow joint',k*2.55,.12,2.34,.36,.94,4.66,seal,.024)
    block('Folded reveal back-leg',k*2.265,.015,2.22,.17,.96,4.44,coal,.018)
    block('Split zinc outer stop',k*2.18,-.391,2.22,.058,.14,4.43,metal,.007)
    block('Front jamb thermal break',k*2.153,.165,2.18,.062,.11,4.33,seal,.008)
    for iz,zz in enumerate([.34,2.00,3.71]):
        block('Flush access cover',k*2.57,-.558,zz,.198,.039,.122,coal,.012)
        socket('Service screw',k*2.57,-.581,zz,.027)
    for z0 in [.38,2.15,3.72]:
        block('Hinge shoe fixed',k*2.12,-.037,z0,.185,.14,.305,metal,.021)
        cylinder('Fixed hinge knuckle',(k*2.135,-.132,z0-.137),(k*2.135,-.132,z0-.019),.047,brass)
        cylinder('Fixed hinge knuckle',(k*2.135,-.132,z0+.055),(k*2.135,-.132,z0+.162),.047,brass)
        cylinder('Hinge spindle',(k*2.135,-.132,z0-.15),(k*2.135,-.132,z0+.17),.023,metal,16)
block('Lintel coarse carrier',0,.115,4.57,5.13,1.03,.37,coal,.036)
for x,w in [(-1.76,1.64),(0,1.81),(1.76,1.64)]:
    extr_xz('Lintel linked face',[(x-w/2,4.55),(x+w/2,4.55),(x+w/2,4.99),(x+w/2-.08,5.08),(x-w/2,5.08)],-.48,.42,stone,.04)
block('Door head extrusion',0,-.195,4.40,4.43,.36,.17,metal,.020)
block('Door head black rubber',0,.18,4.30,4.32,.10,.06,seal,.006)
for k,grp in [(-1,'P01_LeftLeaf'),(1,'P01_RightLeaf')]:
    group(grp);cx=k*1.055
    # Frame has a genuine through-vision opening, not a solid sheet behind painted teal.
    gasket_frame('Continuous rebated backplate',cx,.278,2.18,2.104,4.30,.121,.13,coal)
    for zmid,high in [(.52,.92),(3.65,1.00)]:block('Door solid infill backing',cx,.278,zmid,1.91,.13,high,coal,.02)
    # Exact inset daylight slot: translucent pane framed over a deep, neutral backing.
    for off in [-.987,.987]:
        block('Leaf vertical extrusion',cx+off,.120,2.16,.125,.20,4.25,joint,.018)
        block('Recessed stile weather edge',cx+off,.002,2.16,.045,.068,4.12,metal,.008)
    block('Seating shoe between leaf and gasket',k*2.105,.219,2.17,.110,.139,4.29,metal,.006)
    for lo,hi in [(.10,.60),(.64,.98),(3.08,4.18)]:
        l=cx-.917;r=cx+.917
        extr_xz('Sandwich skin segment',[(l,lo),(r-.083,lo),(r,lo+.083),(r,hi),(l+.09,hi),(l,hi-.09)],.083,.233,joint if lo==.64 else coal,.020)
    gasket_frame('Laminated vision light seal',cx,.112,2.04,1.83,1.98,.046,.106,seal)
    block('Laminate surface',cx,.108,2.04,1.75,.040,1.87,smoke,.008)
    for ho in [1.01,3.07]:
        block('Vision light captive retainer',cx,-.002,ho,1.82,.153,.093,metal,.011)
        for oo in [-.80,.80]:socket('Retainer countersink',cx+oo,-.087,ho,.019)
    # Small original three-fold wayfinding glyph, relieved into one solid panel; not an interactive control.
    if k==1:
        for dx,hi in [(-.103,.104),(0,.180),(.10,.124)]:
            stick('Original fold mark left',(cx+.34+dx-.035,.052,3.57),(cx+.34+dx,.052,3.57+hi),.021,.028,brass,.006)
            stick('Original fold mark right',(cx+.34+dx,.052,3.57+hi),(cx+.34+dx+.035,.052,3.57),.021,.028,brass,.006)
    for zz in [.40,2.17,3.75]:
        block('Leaf moving hinge shoe',k*2.03,-.026,zz,.176,.14,.10,coal,.008)
        cylinder('Moving knuckle',(k*2.135,-.132,zz-.032),(k*2.135,-.132,zz+.022),.046,metal)
    # Bent pull, rectangular returning legs, small wear collars rather than emissive handles.
    x=k*.364
    for zz in [1.02,1.90]:
        block('Pull concealed backing',x,-.011,zz,.202,.084,.20,coal,.026)
        cylinder('Pull mounting ferrule',(x,-.050,zz),(x,-.156,zz),.074,metal,24)
        stick('Pull angled stand-off',(x,-.135,zz),(x,-.294,zz+.042 if zz<1.1 else zz-.042),.083,.078,brass,.023)
    cylinder('Satin grip',(x,-.292,1.059),(x,-.292,1.866),.052,brass,28,.010)
    for zz in [1.093,1.831]:cylinder('Grip ferrule',(x,-.292,zz-.017),(x,-.292,zz+.017),.056,metal,24)
    for b in range(3):block('Grip traction insert',x,-.342,1.40+b*.066,.053,.012,.018,seal,.002)
    for i in range(7):block('Kick plate drain groove',cx+(i-3)*.153,-.008,.31,.089,.023,.025,seal,.004)
    block('Door lower sweep',cx,.11,.070,2.04,.19,.10,seal,.007)
group('A02_Threshold')
# Five-sided sill nose shows a real undercut at 3 m. Single local UV over the full tread.
extr_yz('Threshold worn cap',[(-1.20,-.074),(.08,-.074),(.08,.116),(-.88,.116),(-1.11,.087),(-1.20,.024)],-2.55,2.55,wear,.017,'tread')
for k in [-1,1]:
    block('Sill side angle',k*2.50,-.58,.063,.080,1.12,.149,metal,.008)
    for yy in [-.28,-.81,-1.03]:
        # Front screws on edge; top anchor washer and zinc pin read in oblique views.
        cylinder('Top wear washer',(k*2.39,yy,.115),(k*2.39,yy,.124),.037,seal,18,0)
        cylinder('Tread lock',(k*2.39,yy,.124),(k*2.39,yy,.132),.027,metal,6,.002)
for xx in [-1.81,-1.28,-.75,-.22,.31,.84,1.37,1.90]:
    block('Perforated drain lane',xx,-.22,.121,.405,.061,.019,seal,.006)
for z in [.035,.059]:block('Recessed nose spline',0,-1.112,z,4.83,.040,.014,seal,.002)
# Window kit: recess, twin panes, removable casement, four jointed narrow lights.
group('W01_FixedCassette');wx=7.03;w=5.02;z0=1.12;h=3.14
for side in [-1,1]:
    xx=wx+side*2.51
    for lo,hi in [(z0-.08,z0+1.1),(z0+1.1,z0+2.23),(z0+2.23,z0+h+.12)]:
        block('Window return dressed block',xx,.007,(lo+hi)/2,.272,.718,hi-lo-.021,stone,.024)
    block('Window steel chase',wx+side*2.32,.123,z0+h/2,.147,.56,h,metal,.016)
    block('Window spring clip channel',wx+side*2.23,-.133,z0+h/2,.066,.22,h-.04,coal,.010)
for zz in [z0,z0+h]:
    block('Window weather beam',wx,.034,zz,w+.27,.76,.25,stone,.028)
    block('Window thermal transom socket',wx,-.174,zz,w-.26,.23,.111,coal,.012)
for iz in [0,1]:
    yy=.112+iz*.080
    for side in [-1,1]:block('Lipped glazing gasket',wx+side*2.21,.123+iz*.09,z0+h/2,.059,.10,h-.09,seal,.007)
    block('Twin fog pane',wx,yy,z0+h*.5,w-.49,.024,h-.25,smoke if iz==0 else darkglass,.003)
for yy in [-.176,-.028]:
    for xx in [wx-1.255,wx,wx+1.255]:
        block('Two part intermediate mullion',xx,yy,z0+h/2,.095,.16,h-.17,metal if yy<-.1 else coal,.010)
for xx in [wx-1.255,wx,wx+1.255]:
    block('Glazing cap face',xx,-.272,z0+h/2,.066,.039,h-.20,joint,.007)
block('Subdivided horizontal bar',wx,-.152,z0+h*.62,w-.30,.253,.101,coal,.010)
block('Independent header cover trim',wx,-.290,z0+h*.62,w-.26,.049,.074,metal,.006)
for side in [-1,1]:
    for zz in [z0+.20,z0+1.25,z0+h-.24]:
        block('Window plug receiving plate',wx+side*2.44,-.352,zz,.130,.035,.17,coal,.013);socket('Window cap screw',wx+side*2.44,-.373,zz,.026)
extr_yz('Window drip sill',[(-.61,z0-.245),(-.35,z0-.285),(.34,z0-.165),(.34,z0-.094),(-.55,z0-.153),(-.61,z0-.155)],wx-2.73,wx+2.73,joint,.010)
for i in range(5):block('Sill weep',wx+(i-2)*.86,-.533,z0-.21,.088,.095,.024,seal,.004)
# Intermediate structure: substantial external bearing clevis is not a simple lit line.
group('J01_ClevisJoint')
x=3.642
block('Baseline gasket at plate edge',x,-.215,2.75,.119,.035,5.66,seal,.005)
for zz in [1.21,3.46]:
    prof=[(x-.293,zz-.235),(x+.184,zz-.235),(x+.305,zz-.11),(x+.305,zz+.186),(x+.204,zz+.260),(x-.305,zz+.260),(x-.305,zz-.100)]
    extr_xz('Six-sided splice backplate',prof,-.286,-.185,coal,.018)
    for near in [-1,1]:
        for hi in [-1,1]:socket('Clevis backplate socket',x+near*.203,-.291,zz+hi*.132,.037)
    for k in [-1,1]:
        leaf=x+k*.128
        extr_yz('Clevis cheek stepped',[(-.444,zz-.112),(-.301,zz-.157),(-.252,zz-.127),(-.252,zz+.147),(-.398,zz+.147),(-.475,zz+.065)],leaf-.038,leaf+.038,metal,.010)
    cylinder('Visible shear pin',(x-.198,-.391,zz+.008),(x+.198,-.391,zz+.008),.060,brass,20,.007)
    cylinder('Split dust cap',(x-.232,-.391,zz+.008),(x-.198,-.391,zz+.008),.071,coal,12,.004)
stick('Oblique shackle web',(x,-.390,1.23),(x,-.390,3.47),.12,.11,joint,.015)
block('Gradation indicator housing',3.64,-.404,2.567,.199,.106,.287,coal,.019)
block('Single local amber stroke',3.64,-.465,2.559,.042,.028,.139,amber,.003)
# End returns + window plinth protect the frame, avoid a floating sample from cameras.
group('A03_Plinth')
for x,w in [(-3.51,1.55),(3.70,1.52),(7.04,5.79),(10.22,.98)]:
    block('Lower plinth backer',x,.17,.36,w,.86,.77,coal,.026)
    for z in [.12,.50]:block('Plinth belt course',x,-.221,z,w-.042,.32,.34,liner,.018)
for xx in [-4.02,10.51]:block('Termination side face',xx,.41,2.70,.20,1.43,5.69,coal,.026)
# Studio receiver excluded from runtime asset bounds; GLB embeds only building forms.
group('STUDIO_not_exported');block('Neutral paving',2,-.4,-.185,50,42,.19,matte,.003)
lightdef={'preset':'neutral dry noon','incoming_source_vector_blender':[-5,-7,9],'incoming_source_vector_gltf':[-5,9,7],'sun_strength_blender':3.0,'light_color_srgb':'#FFFFFF','sun_angular_deg':6,'world_strength':.48,'world_rgb_linear':[.75,.78,.79],'view_transform':'AgX','exposure_ev':0,'renderer':'Cycles CPU','samples':a.samples}
views={}
def cam(key,loc,look,angle=61):
    c=bpy.data.cameras.new(key);c.type='PERSP';c.sensor_fit='HORIZONTAL';c.sensor_width=36;c.lens=18/math.tan(math.radians(angle/2));c.clip_start=.06;c.clip_end=125
    o=bpy.data.objects.new('CAM_'+key,c);sc.collection.objects.link(o);o.location=loc;q=(Vector(look)-o.location).to_track_quat('-Z','Y');o.rotation_euler=q.to_euler()
    xf=lambda v:[float(v[0]),float(v[2]),-float(v[1])]
    views[key]={'camera':o.name,'eye_blender':list(loc),'target_blender':list(look),'gltf':{'eye':xf(loc),'target':xf(look),'up':xf(q@Vector((0,1,0)))},'hfov_deg':angle,'vfov_deg':math.degrees(2*math.atan(math.tan(math.radians(angle/2))*640/960)),'pixels':[960,640],'lens_mm':c.lens,'sensor_fit':'HORIZONTAL','clip_m':[.06,125]}
cam('front',(-.65,-4.20,2.12),(0,.10,2.14),63)
cam('oblique',(5.05,-4.45,2.58),(7.02,-.23,2.63),63)
cam('assembly',(10,-15,7.4),(3.642,-.469,2.558),55)
cam('threshold',(-1.38,-3.70,1.58),(-.65,-.43,.16),52)
sc.camera=bpy.data.objects['CAM_front'];bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
for name,r in views.items():
    eye=Vector(r['eye_blender']);aim=Vector(r['target_blender']);hit,pt,norm,_,ob,_=sc.ray_cast(dg,eye,(aim-eye).normalized(),distance=120)
    assert hit,name
    r['centre_hit']={'mesh':ob.name,'assembly':ob['assembly'],'distance_m':round((pt-eye).length,5),'blender_point_m':list(pt),'gltf_point_m':[pt.x,pt.z,-pt.y],'occlusion':'first hit against evaluated source geometry, no hidden proxy or camera target'}
for name in ['front','oblique']:assert 3<=views[name]['centre_hit']['distance_m']<=5,(name,views[name])
anchors={
 'ORIGIN_Installation':[(0,0,0),'threshold centre / geometry; local (0,0,0) corresponds to A4 world (0,-7.18,0.91)'],
 'DOOR_L_Pivot':[(-2.135,-.132,0),'left leaf hinge axis +Z'], 'DOOR_R_Pivot':[(2.135,-.132,0),'right leaf hinge axis +Z'], 
 'WINDOW_FrameSocket':[(7.03,0,1.12),'A4 front right W01 sill; +X along rail'],'WALL_ClipSocket':[(3.642,-.391,1.218),'lower double shear pin; axis +X'],
 'FOCUS_Entry':[(0,-.03,2.14),'explicit exterior selection; not a learning event'],'PICK_Casement':[(7.034,-.27,2.62),'stable window target; no transparent overlay mesh'],
 'RETURN_Exterior':[(0,-.67,.09),'A4 outside return marker']}
group('ANCHORS')
for name,(pos,kind) in anchors.items():
    ob=obj(name,None);ob.location=pos;ob.empty_display_size=.11;ob['purpose']=kind
sc['asset_id']='generic.foldleaf.library.entry';sc['parent_template_id']='generic.foldleaf.library';sc['protocol']='0.1.0';sc['purpose']='A5 trial asset only; not runtime product, verification or construction'
bpy.context.preferences.filepaths.save_version=0
contract={'protocol':'0.1.0','asset_id':sc['asset_id'],'parent_id':sc['parent_template_id'],'file':'foldleaf-entry.glb','metres':True,'conversion':'glTF (x,z,-y) from Blender; Blender +Z up, outside faces -Y; glTF outside +Z','pivot_blender':[0,0,0],'a4_world_from_local':'(x, y-7.18, z+0.91)','light':lightdef,'views':views,'anchors':{n:{'blender_m':list(v[0]),'gltf_m':[v[0][0],v[0][2],-v[0][1]],'function':v[1]} for n,v in anchors.items()},'nonapplied':'no learning state, no LOD switching or runtime physics'}
(ROOT/'runtime/entry-contract.json').write_text(json.dumps(contract,indent=2)+'\n','utf8')
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'model/foldleaf-entry-hi.blend'),compress=True)
print('FOLDLEAF A5 HIGH',cnt,[(n,r['centre_hit']['mesh'],r['centre_hit']['distance_m']) for n,r in views.items()],flush=True)
if not a.no_render:
    for key in views:
        sc.camera=bpy.data.objects[views[key]['camera']];sc.render.filepath=str(ROOT/'renders'/('blender-'+key+'.png'));bpy.ops.render.render(write_still=True)

