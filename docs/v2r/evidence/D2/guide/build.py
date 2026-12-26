"""D2 original guide revision, adapted project-owned A7 modeling helpers. Blender -b -t 2 -P build.py. No render/external assets."""
import bpy, math, json, hashlib, struct
from math import pi, sin, cos, radians
from mathutils import Vector
from pathlib import Path
from functools import partial
D=Path(__file__).resolve().parent
b=bpy
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene;s.unit_settings.system='METRIC';s.unit_settings.scale_length=1
s.render.fps=24;s.frame_start=1;s.frame_end=97
def material(name,color,metal,rough,em=0):
    m=b.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*color,1)
    p=m.node_tree.nodes.get("Principled BSDF")
    for key,val in [('Base Color',(*color,1)),('Metallic',metal),('Roughness',rough),('Emission Color',(*color,1)),('Emission Strength',em)]:p.inputs[key].default_value=val
    return m
bone=material('Nacre-ceramic',(.73,.72,.59),.38,.28)
dark=material('Tide-graphite',(.035,.082,.099),.69,.31)
bronze=material('Pivot-bronze',(.53,.287,.09),.72,.26)
rim=material('Glazed-teal',(.062,.267,.29),.55,.25)
life=material('Pulse-mint',(.14,.94,.82),.1,.23,1.8)
amber=material('Eye-honey',(1,.48,.095),.17,.23,1.12)
holo=material('Volume-cyan',(.042,.54,.62),.05,.24,1.5)
thin=material('Volume-teal',(.035,.24,.34),.02,.32,.66)
roots={};groups={};family=None;coll=None
def obj(n,mesh=None,parent=None):
    o=b.data.objects.new(n,mesh);coll.objects.link(o);o.parent=parent
    return o
def adopt(o,n,p,m=None):
    for c in list(o.users_collection):c.objects.unlink(o)
    coll.objects.link(o);o.name=n;o.parent=p
    if m:o.data.materials.append(m)
    return o
def rig(n,p,loc=(0,0,0)):
    o=obj(n,parent=p);o.location=loc;o.empty_display_size=.025;return o
def mesh(n,verts,faces,p,m):
    me=b.data.meshes.new(n+'Mesh');me.from_pydata(verts,[],faces);me.update()
    o=obj(n,me,p);me.materials.append(m);return o
def plate(n,xy,z,thick,p,m,rounding=.005):
    pts=list(xy)
    area=sum(pts[i][0]*pts[(i+1)%len(pts)][1]-pts[(i+1)%len(pts)][0]*pts[i][1] for i in range(len(pts)))
    if area<0:pts.reverse()
    N=len(pts);vs=[(x,y,z+a*thick/2) for a in [-1,1] for x,y in pts];fs=[tuple(reversed(range(N))),tuple(range(N,2*N))]+[(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)]
    o=mesh(n,vs,fs,p,m)
    if rounding:
        mod=o.modifiers.new('Rolled edges','BEVEL');mod.width=rounding;mod.segments=2
        mod=o.modifiers.new('Panel normals','WEIGHTED_NORMAL');mod.keep_sharp=True
    return o
def ball(n,loc,scale,p,m):
    b.ops.mesh.primitive_uv_sphere_add(segments=20,ring_count=12)
    o=adopt(b.context.object,n,p,m);o.location=loc;o.scale=scale
    for q in o.data.polygons:q.use_smooth=True
    return o
def line(n,points,r,p,m,loop=False):
    pts=[Vector(v) for v in points]; vs=[]; fs=[]; nside=8
    for i,v in enumerate(pts):
        t=(pts[(i+1)%len(pts)]-pts[(i-1)%len(pts)]) if loop or 0<i<len(pts)-1 else (pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)])
        t.normalize(); ref=Vector((0,0,1)) if abs(t.z)<.91 else Vector((1,0,0));u=t.cross(ref).normalized();w=t.cross(u).normalized()
        for j in range(nside):vs.append(tuple(v+r*(u*cos(j*2*pi/nside)+w*sin(j*2*pi/nside))))
    for i in range(len(pts) if loop else len(pts)-1):
        k=(i+1)%len(pts)
        for j in range(nside):fs.append((i*nside+j,i*nside+(j+1)%nside,k*nside+(j+1)%nside,k*nside+j))
    if not loop:fs.extend([tuple(reversed(range(nside))),tuple(range(nside*(len(pts)-1),nside*len(pts)))])
    o=mesh(n,vs,fs,p,m)
    for q in o.data.polygons:q.use_smooth=True
    return o
def hoop(n,loc,rx,rz,r,p,m,lo=0,hi=2*pi):
    closed=abs(hi-lo-2*pi)<1e-6
    return line(n,[(loc[0]+rx*cos(lo+(hi-lo)*i/48),loc[1],loc[2]+rz*sin(lo+(hi-lo)*i/48)) for i in range(48 if closed else 49)],r,p,m,closed)
def animate(o,path,vals):
    for frame,val in zip((1,25,49,73,97),vals):
        setattr(o,path,val);o.keyframe_insert(data_path=path,frame=frame)

# A distinct volumetric three-quarter silhouette shared by both forms.
# Every wing has three overlapping rounded ceramic feathers and hinge rings.
# Metres, Blender +Z up, -Y forward; glTF export +Y up.
cream=material('Ivory nacre ceramic',(.78,.80,.69),.22,.29)
jade=material('Sea glass jade',(.17,.54,.53),.48,.23)
titanium=material('Deep blue titanium',(.043,.105,.14),.72,.32)
gold=material('Warm champagne optic',(.79,.45,.18),.67,.23)
mint=material('Cool mint light',(.35,.9,.81),.12,.21,1.5)
glass=material('Optic sea turquoise',(.15,.61,.67),.4,.12,.32)
goldlight=material('Amber pupil', (1,.51,.11),.12,.2,1.55)
ice=material('Holographic frosted cyan',(.13,.56,.69),.22,.23,.42)
ice_dark=material('Holographic ink blue',(.018,.13,.19),.42,.35,.12)
ice_edge=material('Holographic line cyan',(.19,.87,.94),.05,.16,1.6)
ice_warm=material('Holographic warm gold',(.98,.5,.16),.15,.25,1.2)

def face(n,pts,y,thick,p,m,rounding=.007):
    # Extruded x/z silhouette facing the viewer (y is depth).
    area=sum(x*z2-x2*z for (x,z),(x2,z2) in zip(pts,pts[1:]+pts[:1]))
    if area<0:pts=list(reversed(pts))
    N=len(pts);vs=[(x,y+d*thick/2,z) for d in [-1,1] for x,z in pts]
    fs=[tuple(range(N)),tuple(reversed(range(N,2*N)))]+[(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)]
    o=mesh(n,vs,fs,p,m)
    if rounding:
        mod=o.modifiers.new('Soft panel edge','BEVEL');mod.width=rounding;mod.segments=2
        mod=o.modifiers.new('Panel normals','WEIGHTED_NORMAL');mod.keep_sharp=True
    return o

def round_rim(n,loc,rx,rz,r,parent,mat):
    return hoop(n,loc,rx,rz,r,parent,mat)

def join_materials(collection):
    # Keep animated rig hierarchy but batch static meshes per parent/material,
    # applying panel bevels once prior to joining. No animation degradation.
    groups={}
    for o in list(collection.objects):
        if o.type=='MESH' and o.parent and len(o.data.materials)==1:
            key=(o.parent.name,o.data.materials[0].name)
            groups.setdefault(key,[]).append(o)
    for key,objects in groups.items():
        if len(objects)<2:continue
        for o in objects:
            b.context.view_layer.objects.active=o;o.select_set(True)
            for mod in list(o.modifiers):
                try:b.ops.object.modifier_apply(modifier=mod.name)
                except RuntimeError:pass
            o.select_set(False)
        b.ops.object.select_all(action='DESELECT')
        for o in objects:o.select_set(True)
        b.context.view_layer.objects.active=objects[0]
        b.ops.object.join()
        b.context.object.name=key[0]+'::'+key[1]
    b.ops.object.select_all(action='DESELECT')

def create(form):
    global coll
    coll=b.data.collections.new('D2 FORM '+form);s.collection.children.link(coll)
    root=rig('Qingqiong_'+form,None);roots[form]=root;groups[form]=coll
    root['guideAppearance']=form;root['guideIdentity']='guide.workspace';root['visualRevision']='D2'
    body=rig(form+'_body',root);eye=rig(form+'_optic',root,(0,-.116,.025));tail=rig(form+'_tail',root)
    holo=form=='hologram'
    shell,inner,rimcol,shine,pupil=(ice,ice_dark,ice_edge,ice_edge,ice_warm) if holo else (cream,titanium,jade,mint,goldlight)
    mount=ice_dark if holo else gold
    ball('closed inner keel',(0,.005,0),(.123,.114,.135),body,inner)
    ball('rounded upper shell',(0,.006,.045),(.118,.111,.102),body,shell)
    ball('rear ceramic shell',(0,.068,-.027),(.112,.085,.113),body,shell)
    # Complete recessed eye assembly: inner silhouette, metal lens ring,
    # blue-optic lens, warm single pupil and tiny neutral reflection.
    round_rim('optical outer bezel',(0,-.102,.025),.105,.103,.014,body,mount)
    round_rim('optical isolation gasket',(0,-.121,.025),.083,.081,.009,body,inner)
    round_rim('precision inner halo',(0,-.135,.025),.072,.070,.006,body,rimcol)
    ball('convex aqua iris',(0,-.018,0),(.064,.031,.062),eye,glass if not holo else shell)
    ball('warm single pupil',(0,-.043,0),(.031,.013,.035),eye,pupil)
    ball('optic catchlight',(-.012,-.055,.018),(.008,.003,.008),eye,shine)
    # Back seam, short cooling slots and one crest retain a readable rear view.
    round_rim('edge housing seam',(0,.034,.006),.11,.119,.005,body,inner)
    for i in range(3):
        zz=-.039+i*.033
        line('rear cooling slit %d'%i,[(-.052,.137,zz),(0,.154,zz),(.052,.137,zz)],.0036,body,mount)
    line('crest arm',[(0,.009,.126),(0,.035,.173),(.026,.044,.19)],.007,body,rimcol)
    ball('crest light',(.026,.044,.19),(.012,.013,.012),body,pupil)
    for k,side in ((-1,'short'),(1,'long')):
        wing=rig(form+'_wing_'+side,root,(k*.09,.015,.014))
        factor=.89 if k==-1 else 1.0
        ball('gimbal pivot '+side,(0,0,0),(.044,.047,.043),wing,mount)
        round_rim('hinge bearing '+side,(0,-.037,0),.036,.034,.005,wing,inner)
        for j in range(3):
            # Span and elevation are asymmetric but share a single profile.
            a=.032*j;span=(.31-j*.056)*factor;tip=(.145-j*.018)*factor
            pts=[(k*.01,-.033+j*.018),(k*(.102+a),-.057+j*.018),
                 (k*span,tip),(k*(span-.052),tip+.038),(k*(.103+a),.055+j*.02),(k*.01,.022+j*.018)]
            face('rounded wing panel '+side+str(j),pts,-.005+j*.023,.032,wing,(shell,rimcol,shell)[j])
            line('feather spine '+side+str(j),[(k*.035,-.025+j*.023,.002+j*.018),
                 (k*.137,-.025+j*.023,.037+j*.015),(k*(span-.038),-.022+j*.023,tip-.006)],.0045,wing,inner)
        line('mint leading edge '+side,[(k*.045,-.029,.016),(k*.16,-.028,.055),(k*.266*factor,-.032,.127*factor)],.004,wing,shine)
        animate(wing,'rotation_euler',[(0,k*radians(deg),0) for deg in (0,4,0,-3,0)])
    # A short offset tail, physically connected and lit at the end.
    stem=[(.025,.045,-.102),(.059,.074,-.152),(.12,.094,-.19)]
    line('tail structural link',stem,.012,tail,inner)
    face('tail stabilizer',[(.036,-.108),(.089,-.14),(.155,-.181),(.13,-.211),(.073,-.173)],.073,.026,tail,rimcol)
    ball('tail lamp',stem[-1],(.016,.013,.012),tail,pupil)
    if holo:
        # Holographic form preserves the volume; two open scanning arcs
        # reveal the inside silhouette without a fake unrelated avatar.
        arc=rig('scan_arc',root)
        hoop('outer scan arc',(0,-.16,.025),.134,.123,.003,arc,ice_edge,.18,2.7)
        hoop('inner moving scan',(0,-.16,.025),.119,.112,.0026,arc,ice_edge,3.38,5.85)
        animate(arc,'location',[(0,y,0) for y in (0,.026,0,-.018,0)])
    animate(eye,'scale',[(1,1,1),(1.055,1,1.055),(1,1,1),(.975,1,.975),(1,1,1)])
    animate(root,'location',[(0,0,z) for z in (0,.012,0,-.009,0)])
    s.frame_set(1)
    join_materials(coll)
    return coll
for f in ('solid','hologram'):create(f)
s.frame_set(1)
for f,c in groups.items():
    b.ops.object.select_all(action='DESELECT')
    for o in c.objects:o.select_set(True)
    b.context.view_layer.objects.active=roots[f]
    b.ops.export_scene.gltf(filepath=str(D/('guide-'+f+'.glb')),export_format='GLB',use_selection=True,
        export_yup=True,export_apply=True,export_animations=True,export_animation_mode='SCENE',
        export_frame_range=True,export_extras=True)
for i,f in enumerate(groups):roots[f].location.x=(i-.5)*1.1
s.frame_set(1)
b.ops.object.select_all(action='DESELECT')
b.context.view_layer.objects.active=None
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=str(D/'guide-editable.blend'),compress=True)
