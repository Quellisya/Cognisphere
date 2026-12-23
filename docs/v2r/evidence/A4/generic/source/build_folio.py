"""Cognisphere A4 original concept: Foldleaf Archive. Run with Blender 5.3.1 -b -t 4 -P this_file -- [--only key ...]. SPDX-License-Identifier: Apache-2.0"""
import bpy, math, sys, json, argparse
from pathlib import Path
from mathutils import Vector
from math import sin,cos,pi
ROOT=Path(__file__).resolve().parent.parent
ap=argparse.ArgumentParser();ap.add_argument('--only',nargs='*');ap.add_argument('--samples',type=int,default=6);ap.add_argument('--no-render',action='store_true')
args=ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
for d in ['model','renders']: (ROOT/d).mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
# These are sRGB swatches; Blender shader values are linear.
def l(c):
    n=c/255;return n/12.92 if n<=.04045 else ((n+.055)/1.055)**2.4
M={}
def mat(id,hexv,metal,rough,glow=0):
    c=tuple(l(int(hexv[j:j+2],16)) for j in (0,2,4))+(1,)
    m=bpy.data.materials.new(id);m.diffuse_color=c;m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=c;p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
    if glow:p.inputs['Emission Color'].default_value=c;p.inputs['Emission Strength'].default_value=glow
    M[id]=m;return id
stone=mat('M01_Mineral','75838A',.03,.78); ivory=mat('M02_BoneCeramic','CFD1C1',.08,.51); dark=mat('M03_BlueBasalt','36444D',.05,.76); zinc=mat('M04_PatinatedAlloy','668A88',.64,.37); glass=mat('M05_SmokeGlass','526D7B',.32,.20); steel=mat('M06_Steel','59656A',.69,.32); rubber=mat('M07_Seals','202C34',.02,.85); amber=mat('M08_AmberGuide','DAAC77',.25,.37,.13); teal=mat('M09_SoftCyan','8ABDB6',.33,.33,.25); earth=mat('M10_Earth','58645F',.0,.95); reed=mat('M11_Reeds','697F70',.0,.91); wall=mat('M12_WallLining','9DAAA6',.10,.68)
gp=M[glass].node_tree.nodes.get('Principled BSDF');gp.inputs['Transmission Weight'].default_value=.56;gp.inputs['IOR'].default_value=1.46
# Original, procedural microsurface only: no image textures or external files.
for mid,scale,strength,distance in [(stone,41,.16,.021),(ivory,68,.10,.012),(zinc,92,.09,.012),(dark,29,.15,.018)]:
    mt=M[mid];nt=mt.node_tree;coords=nt.nodes.new('ShaderNodeTexCoord');noise=nt.nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=scale;noise.inputs['Detail'].default_value=2
    bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=strength;bump.inputs['Distance'].default_value=distance;nt.links.new(coords.outputs['Object'],noise.inputs['Vector']);nt.links.new(noise.outputs['Fac'],bump.inputs['Height']);nt.links.new(bump.outputs['Normal'],nt.nodes.get('Principled BSDF').inputs['Normal'])
scene0=bpy.data.scenes[0];scene0.name='01_EXTERIOR_verified'
world=bpy.data.worlds.new('Original studio sky');world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.49,.56,.63,1);world.node_tree.nodes['Background'].inputs[1].default_value=.46
scenes=[];shots={};colls={};cur=None;owner=None
def scene(name,first=False):
    global cur,owner
    s=scene0 if first else bpy.data.scenes.new(name);s.world=world;s.unit_settings.system='METRIC'
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=args.samples;s.cycles.use_denoising=True
    s.cycles.max_bounces=4;s.cycles.diffuse_bounces=2;s.cycles.glossy_bounces=2;s.cycles.transmission_bounces=2
    s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.image_settings.compression=70;s.render.resolution_percentage=100
    s.view_settings.view_transform='AgX';s.view_settings.exposure=.45
    cur=s;owner=s.collection;scenes.append(s);return s
def collection(name):
    global owner
    c=bpy.data.collections.new(name);cur.collection.children.link(c);owner=c;return c
def obj(name,mesh,m=None):
    o=bpy.data.objects.new(name,mesh);owner.objects.link(o)
    if m and mesh: mesh.materials.append(M[m])
    return o
def mesh(name,verts,faces,m,bevel=0):
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update();o=obj(name,me,m)
    if bevel:
        a=o.modifiers.new('Manufactured edge','BEVEL');a.width=bevel;a.segments=2;a.limit_method='ANGLE'
    return o
def box(name,x,y,z,dx,dy,dz,m,bevel=.025):
    a,b,c=dx/2,dy/2,dz/2
    v=[(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)]
    o=mesh(name,v,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m,min(bevel,a*.37,b*.37,c*.37));o.location=(x,y,z);return o
def prism(name,profile,y0,y1,m,b=.025):
    # profile: counterclockwise in local X/Z, front (-Y) face has outward normal -Y
    v=[(x,y,z) for y in (y0,y1) for x,z in profile];n=len(profile);faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]+[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]
    return mesh(name,v,faces,m,b)
def beam(n,a,b,w,d,m):
    va,vb=Vector(a),Vector(b);o=box(n,*((va+vb)/2),w,d,(vb-va).length,m,min(w,d)*.12);o.rotation_euler=(vb-va).to_track_quat('Z','Y').to_euler();return o
def pipe(n,points,r,m):
    d=bpy.data.curves.new(n,'CURVE');d.dimensions='3D';d.resolution_u=1;d.bevel_depth=r;d.bevel_resolution=2
    sp=d.splines.new('POLY');sp.points.add(len(points)-1)
    for p,v in zip(sp.points,points):p.co=(*v,1)
    return obj(n,d,m)
def cylinder(n,A,B,r,m,steps=10):
    a,b=Vector(A),Vector(B);vv=[];length=(b-a).length
    for zz in [-length*.5,length*.5]:
      for i in range(steps): vv.append((r*cos(2*pi*i/steps),r*sin(2*pi*i/steps),zz))
    o=mesh(n,vv,[tuple(reversed(range(steps))),tuple(range(steps,steps*2))]+[(i,(i+1)%steps,(i+1)%steps+steps,i+steps) for i in range(steps)],m);o.location=(a+b)/2;o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return o
def mark(name,loc,kind):
    a=obj(name,None);a.location=loc;a.empty_display_size=.27;a['semantic']=kind;return a
def keyfill():
    data=bpy.data.lights.new(cur.name+'.sun','SUN');data.energy=2.7;data.angle=.20
    ob=bpy.data.objects.new('SUN direction',data);cur.collection.objects.link(ob);ob.rotation_euler=(.53,-.62,-.4)
    for name,loc,powr,col,size in [('Cool fill',(13,-20,16),4200,(.72,.86,1),15),('Warm rim',(-12,15,20),5200,(1,.86,.68),12)]:
        a=bpy.data.lights.new(name,'AREA');a.energy=powr;a.shape='DISK';a.size=size;a.color=col;o=bpy.data.objects.new(name,a);cur.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector((0,0,4))-o.location).to_track_quat('-Z','Y').to_euler()
def shot(key,loc,aim,size=None,lens=48,px=(920,600)):
    d=bpy.data.cameras.new(key);d.type='ORTHO' if size else 'PERSP';d.lens=lens
    if size:d.ortho_scale=size
    ob=bpy.data.objects.new('CAM_'+key,d);cur.collection.objects.link(ob);ob.location=loc;ob.rotation_euler=(Vector(aim)-ob.location).to_track_quat('-Z','Y').to_euler()
    if key=='top':ob.rotation_euler=(0,0,0)
    d.clip_start=.05;d.clip_end=220;shots[key]=(cur,ob,px)
    if not cur.camera:cur.camera=ob
def flat(n,base,w=150):
    box(n,0,0,base-.10,w,w,.20,dark,0)
def portal(x,y,z,n):
    # Wall opening 4.72 x 4.55, ground anchored. Exterior is -Y.
    for side in [-1,1]:
        xx=x+2.60*side
        box(n+' outer jamb',xx,y+.05,z+2.36,.50,1.24,4.72,ivory,.06)
        box(n+' inside reveal',x+2.28*side,y+.11,z+2.21,.20,1.04,4.42,steel,.017)
        box(n+' gasket',x+2.16*side,y+.39,z+2.10,.08,.10,4.20,rubber,.008)
        box(n+' fixing channel',xx,y-.59,z+2.29,.18,.07,4.34,zinc,.010)
        for zz in [.46,2.14,4.02]:
            cylinder(n+' visible bolt',(xx,y-.633,z+zz),(xx,y-.655,z+zz),.036,steel,8)
        leaf=x+1.058*side
        box(n+' door panel',leaf,y+.40,z+2.07,2.065,.10,4.12,glass,.014)
        box(n+' rebated closing shoe',x+2.105*side,y+.40,z+2.07,.100,.12,4.12,zinc,.008)
        for off in [-.956,.956]:box(n+' leaf stile',leaf+off,y+.313,z+2.07,.105,.12,4.12,zinc,.013)
        for height in [.18,.83,3.93]:box(n+' leaf rail',leaf,y+.30,z+height,2.065,.16,.115,zinc,.012)
        cylinder(n+' handle',(x+.37*side,y+.16,z+1.06),(x+.37*side,y+.16,z+1.83),.045,amber,10)
        for hh in [1.08,1.81]:cylinder(n+' handle mount',(x+.37*side,y+.15,z+hh),(x+.37*side,y+.34,z+hh),.041,steel,8)
    box(n+' bridge lintel',x,y+.05,z+4.75,5.70,1.22,.53,ivory,.045)
    box(n+' soffit',x,y-.21,z+4.41,4.70,.82,.16,zinc,.022)
    box(n+' contact light',x,y-.45,z+4.307,2.25,.065,.038,amber,.006)
    box(n+' weather sill',x,y+.05,z+.052,4.73,1.4,.104,steel,.014)
def window(x,y,z,w,h,n):
    # Outside cap -> reveal -> gasket -> two glass planes -> backup frame.
    for k in [-1,1]:
        xx=x+k*w/2
        box(n+' stone reveal',xx,y+.02,z+h/2,.27,.72,h+.32,ivory,.04)
        box(n+' deep carrier',x+k*(w/2-.19),y+.12,z+h/2,.14,.56,h,steel,.012)
        box(n+' rubber gasket',x+k*(w/2-.30),y+.13,z+h/2,.045,.09,h-.16,rubber,.005)
        box(n+' inner glazing gasket',x+k*(w/2-.30),y+.22,z+h/2,.045,.09,h-.16,rubber,.005)
    for ho in [0,h]:
        box(n+' head sill',x,y+.04,z+ho,w+.27,.78,.26,ivory,.028)
    box(n+' outward drip',x,y-.375,z-.12,w+.45,.34,.09,zinc,.014)
    for off in [.115,.195]:box(n+' laminated leaf',x,y+off,z+h/2,w-.49,.024,h-.24,glass,.006)
    for xx in [-w*.25,0,w*.25]:
        box(n+' vertical mullion',x+xx,y-.015,z+h/2,.093,.30,h-.18,zinc,.011)
    box(n+' transom',x,y-.005,z+h*.62,w-.34,.29,.11,zinc,.011)
    for k in [-1,1]:
        for zz in [.30,h-.28]:
            cylinder(n+' frame fastener',(x+k*(w/2-.06),y-.39,z+zz),(x+k*(w/2-.06),y-.414,z+zz),.035,steel,8)
def scale_person(x,y,z):
    for k in [-1,1]:beam('Scale legs',(x+.10*k,y,z+.1),(x+.105*k,y,z+.84),.115,.13,rubber)
    box('Scale torso',x,y,z+1.13,.42,.20,.60,rubber,.085)
    for k in [-1,1]:beam('Scale arms',(x+.205*k,y,z+1.38),(x+.28*k,y-.025,z+.88),.096,.12,rubber)
    cylinder('Scale head',(x,y,z+1.45),(x,y,z+1.72),.117,rubber,12)
s=scene('01_EXTERIOR_verified',True);collection('EXT_01_foundation')
flat('studio floor',-.08);box('Plot plinth 24x20',0,0,.16,24,20,.32,stone,.10);box('Foundation course',0,.30,.34,22.65,16.75,.42,dark,.055)
box('Hall floor',0,.36,.62,21.55,15.3,.60,ivory,.052)
for k,h in enumerate([.16,.33,.51,.69,.84]):
    box('Approach step '+str(k+1),0,-9.7+k*.43,h/2,6.85,.71,h,stone,.032)
for off in [-1,1]:
    box('Landing cheek',off*3.73,-8.36,.52,.48,2.83,.62,ivory,.056)
    box('Landing ribbon',off*3.73,-8.36,.86,.13,2.75,.047,zinc,.01)
collection('EXT_02_structural_shell')
box('Lower rear wall',0,7.41,3.62,20.25,.80,5.4,stone)
for xx in [-10.18,10.18]:box('Long wall base',xx,.14,1.82,.67,14.92,1.83,dark)
# Each arch-shaped roof leaf has two folded planes with a physical thin edge, no symbolic ring.
profiles=[(-10.64,-7,-3.30,6.72,9.70,7.02),(-3.71,1.2,4.29,10.12,15.55,10.44),(3.88,7.3,10.64,7.12,10.48,6.86)]
for k,(a,m,b,za,zm,zb) in enumerate(profiles):
    name='Leaf'+str(k+1)
    collection('EXT_03_'+name+'_folded_roof')
    prism(name+' folded plate',[(a,za-.36),(m,zm-.36),(b,zb-.36),(b,zb),(m,zm),(a,za)],-7.75,8.02,zinc,.027)
    for y in [-7.84,7.94]:
        prism(name+' edge fascia',[(a,za-.39),(m,zm-.39),(b,zb-.39),(b,zb+.09),(m,zm+.09),(a,za+.09)],y,y+.13,ivory,.021)
    for u,v,zu,zv in [(a,m,za,zm),(m,b,zm,zb)]:
        for idx in range(1,5):
            t=idx/5;xx=u+(v-u)*t;zz=zu+(zv-zu)*t
            box(name+' zinc standing seam',xx,.1,zz+.042,.071,15.76,.082,steel,.009)
    box(name+' ridge cap',m,.10,zm+.085,.15,15.90,.16,zinc,.013)
    for y in [-6.68,0,6.82]:
        beam(name+' underside rafter',(a+.14,y,za-.47),(m,y,zm-.44),.28,.24,ivory)
        beam(name+' underside rafter',(m,y,zm-.44),(b-.14,y,zb-.47),.28,.24,ivory)
    # triangle-shaped, real infill behind eaves; diagonal battens show thickness.
    low=min(za,zb)-.41
    for y in [-7.10,7.43]:
      prism(name+' gable return',[(a+.18,low),(b-.18,low),(b-.18,zb-.40),(m,zm-.43),(a+.18,za-.40)],y,y+.14,glass,.013)
      for idx in range(1,13):
        xx=a+(b-a)*idx/13;zz=za+(zm-za)*(xx-a)/(m-a) if xx<m else zm+(zb-zm)*(xx-m)/(b-m)
        if zz-low>.6: box(name+' facade screen',xx,y-.055,(low+zz-.37)/2,.078,.20,max(.14,zz-.39-low),zinc,.011)
    for xx,zcap in [(a+.22,za-.36),(b-.22,zb-.36)]:
      for yy in [-6.91,-3.50,.1,3.7,7.18]:
        box(name+' compression pier',xx,yy,(.95+zcap)/2,.45,.50,zcap-.95,ivory,.053)
        box(name+' socket',xx,yy,1.16,.61,.62,.53,steel,.04)
# High clerestory sides between lower two leaves and center roof
for xi,ca,zz in [(-3.63,10.12,7.20),(4.14,10.32,7.35)]:
    box('Raised clerestory glass',xi,.24,(ca+zz)/2,.14,14.73,ca-zz,glass)
    for yy in range(-6,8,2):box('Clerestory division',xi,yy,(ca+zz)/2,.27,.13,ca-zz,steel,.012)
collection('EXT_04_envelope_and_rear')
for side in [-1,1]:
    xx=side*10.17
    for yy in [-5.42,-1.84,1.76,5.35]:
        box('Recessed side daylight',xx,yy,4.55,.16,3.18,3.24,glass,.011)
        box('Side glazing transom',xx,yy,5.3,.28,3.17,.11,zinc,.010)
        for u in [-1.54,0,1.54]:box('Side mullion',xx,yy+u,4.56,.28,.10,3.25,zinc,.012)
    for yy in [-6.98,-3.55,.1,3.62,7.07]:box('Side structural pier',xx,yy,4.02,.45,.47,6.30,ivory,.045)
    for yy in [-4.35,1.8]:
        beam('Side buttress foot',(xx+side*.73,yy,.89),(xx+side*.05,yy,4.44),.26,.48,stone)
for xx in [-8.65,-6.35,6.35,8.65]:
    box('Rear recess',xx,7.88,3.94,1.42,.08,3.56,glass,.01)
    for uu in [-.71,.71]:box('Rear rolled edge',xx+uu,7.94,3.95,.09,.11,3.67,zinc,.013)
for xx in [-2.8,-.98,.98,2.8]:
    box('Vertical rear acoustic slat',xx,7.96,5.42,.72,.23,7.66,ivory,.042)
box('Rear gallery screening',0,7.55,8.10,7.48,.37,4.18,glass)
for xx in [-7.0,7.08]:
    box('Front base course',xx,-6.85,1.48,5.85,.63,1.10,stone)
    box('Front concealed upper panel',xx,-6.82,5.91,6.07,.47,1.39,wall)
    for u in [-3.0,3.0]:box('End panel',xx+u,-6.91,3.35,.62,.61,4.77,stone)
for xx in [-3.58,3.56]:box('Portal flanking relief',xx,-6.78,5.40,1.33,.62,8.96,stone,.05)
box('High tympanum',0,-6.89,7.93,5.92,.35,4.28,glass)
for i in range(-9,10):
    if i%2==0:box('Tympanum louvers',i*.31,-7.10,7.92,.097,.27,4.20,zinc,.012)
# Shaded privacy blades and return panels behind fenestration; do not fill the portal void.
for xx in [-6.88,7.03]:
    for iz in range(5):box('Interior shade blade',xx,-6.30,2.31+iz*.61,4.85,.24,.048,steel,.009)
for xx in [-3.33,3.32]:
    for zt in [2.10,4.22,6.35,8.48]:
        box('Stonework service joint',xx,-7.106,zt,1.10,.028,.035,rubber,.006)
for xx in [-9.79,-3.92,4.01,9.92]:
    for zt in [1.42,3.07,4.72]:
        box('Compression joint strap',xx,-7.20,zt,.32,.09,.11,zinc,.01)
collection('EXT_05_portal_and_windows');portal(0,-7.18,.91,'P01')
for xx in [-6.88,7.03]: window(xx,-7.17,2.03,5.02,3.14,'W01')
for k in [-1,1]:
    beam('Canopy knee',(k*2.73,-7.40,5.58),(k*2.73,-8.71,6.40),.17,.18,steel)
box('Entrance rain hood',0,-7.43,6.48,6.09,3.13,.18,zinc,.052)
box('Canopy light return',0,-8.92,6.39,5.95,.07,.11,ivory,.012)
# Off-centre back service chimney gives rear/top a readable difference; reaches plot z=18.
collection('EXT_06_vent_and_identifiers')
for xx in [-1.53,-.71]:
    prism('Back ceramic vent blade',[(xx-.24,8.82),(xx+.24,8.82),(xx+.24,17.43),(xx-.24,18.0)],4.46,5.85,ivory,.041)
box('Vent dark throat',-1.12,5.18,12.80,.41,.98,7.60,dark,.021)
for i in range(7):box('Vent fin',-1.12,5.13,14.67+i*.36,.62,1.13,.058,zinc,.01)
scale_person(-4.70,-8.05,.34);mark('ANCHOR_plot',(0,0,0),'stable conceptual plot');mark('ANCHOR_entry',(0,-7.85,1.0),'outdoor focus return');mark('ANCHOR_glass',(7.03,-7.56,3.62),'glazing inspection')
keyfill();shot('hero',(31,-44,23),(0,0,6.6),lens=45,px=(1040,680))
shot('front',(0,-65,8.9),(0,0,8.9),36,px=(800,530));shot('right',(65,0,8.9),(0,0,8.9),36,px=(800,530));shot('rear',(0,65,8.9),(0,0,8.9),36,px=(800,530))
shot('top',(0,0,64),(0,0,0),36,px=(800,530))
shot('portal_near',(-2.22,-11.75,3.06),(-.55,-6.99,3.15),lens=27,px=(940,620))
shot('window_near',(8.45,-11.58,3.78),(7.15,-6.99,3.74),lens=27,px=(940,620))
# Separate assembly study scene. Crop to one jamb/threshold, not a cutaway of the entire hall.
s=scene('02_SECTION_exploded_parts');collection('STUDY_01_door_jamb');flat('neutral ground',-.18,60)
def U(n,xx,y,w,h,d,bar,m):
    for k in [-1,1]:box(n+' cheek',xx+k*(w/2-bar/2),y,h/2,bar,d,h,m)
    box(n+' lintel',xx,y,h-bar/2,w-2*bar,d,bar,m)
U('Door.1 deep stone',-4.8,2.3,5.78,5.04,1.24,.50,ivory);U('Door.2 carrier',-4.8,.82,4.91,4.53,.56,.19,steel)
U('Door.3 service gasket',-4.8,-.03,4.60,4.28,.09,.08,rubber)
for i in [-1,1]:
    xx=-4.8+i*1.06;box('Door.4 operable leaf',xx,-1.11,2.05,2.04,.10,4.11,glass)
    for d in [-.94,.94]:box('Door.4 frame',xx+d,-1.19,2.05,.11,.13,4.1,zinc)
    cylinder('Door.4 pull',(xx-i*.68,-1.29,1.02),(xx-i*.68,-1.29,1.82),.042,amber)
box('Door.5 threshold',-4.8,-2.12,.09,4.7,1.25,.17,steel)
collection('STUDY_02_window_jamb')
for ix,(yy,dd,bar,matid) in enumerate([(2.3,.72,.26,ivory),(.95,.55,.16,steel),(.13,.09,.065,rubber)]):
    x=4.12;h=3.55;w=5.45-ix*.30
    U('Window.'+str(ix+1),x,yy,w,h,dd,bar,matid)
    box('Window sill',x,yy,bar/2,w-2*bar,dd,bar,matid)
for yy in [-.62,-1.0]:box('Window.4 glass layer',4.12,yy,1.70,4.60,.028,3.08,glass,.005)
for u in [-2.33,-1.16,0,1.16,2.33]:box('Window.5 clamp',4.12+u,-1.58,1.73,.094,.23,3.16,zinc,.01)
box('Window.6 drip',4.12,-2.25,.11,5.25,.38,.12,zinc,.012)
keyfill();shot('parts',(12,-25,11),(0,0,2.3),19.7,px=(940,620))
# Independent illustrative knowledge space. It is NOT the physical interior of the exterior.
s=scene('03_KNOWLEDGE_STUDIO_independent');collection('SPACE_01_shell')
box('Interior studio floor',0,1,-.18,15.1,12.8,.34,dark,.07)
for side in [-1,1]:
    xx=side*7.2;box('Side acoustic liner',xx,1,2.85,.46,12.2,5.7,stone,.06)
    for yy in [-3.8,-1.2,1.45,4.08,6.30]:
        box('Acoustic rib',xx-side*.28,yy,2.65,.37,.14,5.30,zinc,.035)
        box('Wall plinth',xx-side*.40,yy,.50,.30,1.60,.80,dark)
box('Quiet dark knowledge wall',0,7.04,3.27,14.6,.35,6.55,dark,.065)
for xx in [-5.92,-4.28,-2.64,-1.0,.64,2.28,3.92,5.56]:box('Staggered absorbent panel',xx,6.77,3.33,1.4,.17,5.62,wall,.049)
for yy in [-2.95,.65,4.44]:
    for side in [-1,1]:
        beam('Ceiling wing',(side*7.1,yy,5.24),(side*3.44,yy,6.22),.32,.29,ivory)
        beam('Inset floor trace',(side*5.7,yy-1,.025),(side*3.9,yy+1,.025),.032,.032,teal)
collection('SPACE_02_resonance_field')
# Wave section above a rectilinear table gives this space its acoustics grammar.
box('Demonstration rail',0,3.73,.28,8.5,2.86,.55,steel,.06)
for i in [-1,1]:
    box('Wave support',i*3.92,3.73,1.56,.18,.71,2.62,ivory)
for j in range(4):
    pts=[(-3.88+7.76*i/96,3.41+j*.235,2.43+(.55+j*.095)*sin(2*pi*2*i/96)) for i in range(97)]
    pipe('Standing wave family',pts,.032+(j==2)*.014,teal if j!=2 else amber)
for i,xx in enumerate([-5.38,-3.84,3.44,5.16]):
    zz=2.36+(i%2)*.48;box('Holographic source plaque',xx,6.17,zz,1.22,.14,1.84,glass,.065)
    for k in range(3):box('Plaque figure',xx,6.085,zz+.35-k*.32,.81-.12*k,.018,.032,teal,.004)
mark('SPACE.return_to_plot',(0,-4.33,1.61),'return to original building; not a basement or scene transform');keyfill()
shot('knowledge',(4.05,-7.75,3.65),(-.25,4.62,2.52),lens=32,px=(960,620))
# Unverified collection: no hall, no foundation, no construction equipment, no rewards.
s=scene('04_PLOT_collected_unverified');collection('PLOT_soft_land')
flat('Natural island field',-.24,130);box('Natural terrain pad',0,0,-.175,24,20,.35,earth,.16)
for i in range(22):
    x=10.6*sin(4.72*i+1.);y=8.40*cos(2.72*i+.7)
    for j in range(3):beam('Salt grasses',(x+j*.12,y,0),(x+.18+j*.14,y+.14,.28+.13*(j%2)),.025,.047,reed)
mark('SAME_plot_anchor',(0,0,0),'same place; no verified evidence; no building present');keyfill()
shot('pending',(31,-44,23),(0,0,6.6),lens=45,px=(1040,680))
# Save editable source first; relative paths only. Render outputs produced by deterministic camera names.
for name,o in [(sc.name,sc) for sc in scenes]:o['scope']='A4 concept only; no learning, construction or authorization implemented'
bpy.context.window.scene=scenes[0];bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'model'/'foldleaf-v01.blend'),compress=True)
index={'unit':'m','axis':'+Z up, -Y entrance','plot':[24,20],'height_m':18,'shots':{},'concept_only':True,'blender':bpy.app.version_string,'palettes':list(M)}
for key,(sc,c,(w,h)) in shots.items():
    index['shots'][key]={'scene':sc.name,'camera':c.name,'position_m':list(c.location),'projection':c.data.type,'lens_mm':c.data.lens if c.data.type=='PERSP' else None,'ortho_width_m':c.data.ortho_scale if c.data.type=='ORTHO' else None,'pixels':[w,h]}
(ROOT/'model'/'camera-register.json').write_text(json.dumps(index,indent=2),'utf-8')
if not args.no_render:
 for key,(sc,c,(w,h)) in shots.items():
    if args.only is not None and key not in args.only:continue
    sc.camera=c;sc.render.resolution_x=w;sc.render.resolution_y=h;sc.render.filepath=str(ROOT/'renders'/(key+'.png'))
    print('FOLDLEAF RENDER '+key,flush=True);bpy.ops.render.render(write_still=True,scene=sc.name)

