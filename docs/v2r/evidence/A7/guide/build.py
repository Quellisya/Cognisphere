"""Original guide, Blender 5.3.1 -b -t 2 -P build.py. No external assets or render."""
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
def create(form):
    global coll
    coll=b.data.collections.new('FORM '+form);s.collection.children.link(coll)
    root=rig('Guide_'+form,None); roots[form]=root;groups[form]=coll
    root['guideAppearance']=form;root['identityScope']='same workspace guide, visual only'
    head=rig(form+'_head',root);body=rig(form+'_chassis',root);tail=rig(form+'_tail',root)
    eye=rig(form+'_pulse',head,(0,-.15,.016))
    r=partial(hoop,p=head)
    if form=='solid':
        ball('graphite-keel',(0,.011,0),(.114,.177,.093),body,dark)
        plate('dorsal-carapace',[(-.078,-.078),(0,-.133),(.078,-.078),(.081,.059),(0,.151),(-.081,.059)],.071,.036,body,bone,.012)
        for j in range(4):
            line('aft-vent-%d'%j,[(-.042,.062+j*.016,.081),(0,.078+j*.015,.1),(.042,.062+j*.016,.081)],.004,body,dark)
        r('eye-housing',(0,-.128,.017),.086,.069,.014,m=bronze)
        for j in range(2):r('eye-gasket%d'%j,(0,-.142-j*.006,.017),.066-j*.006,.048-j*.003,.004,m=dark)
        ball('eye-iris',(0,-.005,0),(.056,.025,.044),eye,life)
        ball('eye-amber',(0,-.027,.002),(.023,.009,.025),eye,amber)
        line('signal-crest',[(0,.066,.081),(0,.104,.174),(0,.136,.198)],.008,body,rim)
        ball('crest-tip',(0,.136,.198),(.012,.016,.014),body,amber)
    elif form=='hologram':
        r('orbital-cage',(0,-.113,.02),.091,.073,.007,m=holo);r('orbital-inner',(0,-.136,.02),.065,.051,.003,m=thin)
        for k in (-1,1):
            line('bow-spine'+str(k),[(0,-.15,-.045),(k*.084,-.071,.042),(k*.077,.04,.072),(0,.148,.056)],.0035,body,holo)
        ball('holo-heart',(0,-.006,0),(.044,.025,.046),eye,life);ball('holo-amber',(0,-.028,.003),(.016,.008,.019),eye,amber)
        pulse=r('sweep-arc',(0,0,0),.118,.083,.003,m=thin,lo=.22,hi=2.89)
        animate(pulse,'location',[(0,y,0) for y in (-.08,0,.09,0,-.08)])
    else:
        # Compact icon is a frontal glyph with depth and the same warm pupil.
        r('icon-bezel',(0,-.023,.018),.088,.082,.019,m=dark)
        ball('icon-iris',(0,.106,.002),(.059,.025,.056),eye,life)
        ball('icon-pupil',(0,.084,.002),(.022,.012,.024),eye,amber)
    for k,side in ((-1,'L'),(1,'R')):
        wing=rig(form+'_wing_'+side,root,(k*.076,.0,.016))
        if form=='solid':
            ball('pivot-'+side,(0,0,0),(.045,.058,.043),wing,bronze)
            for j in range(3):
                x=.006+j*.018;y=j*.05
                pts=[(k*x,-.062+y),(k*(.11-j*.008),-.072+y),(k*(.39-j*.057),.045+y),(k*(.294-j*.046),.072+y),(k*(.069+j*.001),.043+y),(k*x,.018+y)]
                plate('wing-plume-'+side+str(j),pts,.024-j*.015,.023,wing,(bone,rim,bone)[j])
                line('spar-'+side+str(j),[(k*.015,y,-.019),(k*.161,.016+y,-.011),(k*(.302-j*.05),.052+y,-.002)],.007,wing,dark)
            line('wing-wire-'+side,[(k*.027,-.043,.039),(k*.12,-.047,.044),(k*.323,.028,.038)],.004,wing,life)
        elif form=='hologram':
            path=[(k*.005,-.059,0),(k*.115,-.071,.028),(k*.39,.056,.017),(k*.263,.129,.025),(k*.058,.109,0)]
            line('volume-wing-'+side,path,.006,wing,holo,True)
            for j in range(4):
                x=.076+j*.056;line('contour-'+side+str(j),[(k*x,-.045+j*.016,.002),(k*(x+.02),.002+j*.02,.039),(k*x,.109,.016)],.0025,wing,thin)
        else:
            # Frontal icon must remain distinct at 32px; angled wings sit in XZ.
            points=[(k*.006,-.021,.025),(k*.089,-.018,.04),(k*.223,0,.139),(k*.164,.001,.001),(k*.059,-.009,-.025)]
            o=mesh('icon-feather-'+side,points,[tuple(range(5))],wing,rim if k==-1 else holo)
            mod=o.modifiers.new('Icon relief','SOLIDIFY');mod.thickness=.027
            mod=o.modifiers.new('Icon bevel','BEVEL');mod.width=.008;mod.segments=2
        if form!='icon':
            animate(wing,'rotation_euler',[(0,k*radians(v),0) for v in (0,5,0,-3,0)])
        path=[(k*.031,.113,-.022),(k*.048,.171,-.048),(k*.078,.229,-.019),(k*(.126 if k>0 else .088),(.362 if k>0 else .28),.024)]
        if form!='icon':
            line('tail-conduit-'+form+side,path,.007 if form=='solid' else .004,tail,dark if form=='solid' else thin)
            ball('biolight-'+form+side,path[-1],(.011,.016,.009),tail,amber if k>0 else life)
        if form=='icon' and k>0:
            line('icon-swept-tail',[(.031,.0,-.039),(.063,.0,-.092),(.11,0,-.107)],.01,tail,holo)
    animate(eye,'scale',[(1,1,1),(1.055,1.055,1.065),(1,1,1),(.962,.962,.975),(1,1,1)])
    s.frame_set(1)
    return coll
for f in ('solid','hologram','icon'):create(f)
s.frame_set(1)
for f,c in groups.items():
    b.ops.object.select_all(action='DESELECT')
    for o in c.objects:o.select_set(True)
    b.context.view_layer.objects.active=roots[f]
    b.ops.export_scene.gltf(filepath=str(D/('guide-'+f+'.glb')),export_format='GLB',use_selection=True,export_yup=True,export_apply=True,export_animations=True,export_animation_mode='SCENE',export_frame_range=True,export_extras=True)
for i,f in enumerate(groups):roots[f].location.x=(i-1)*1.2
s.frame_set(1)
b.ops.object.select_all(action='DESELECT');b.context.view_layer.objects.active=None
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=str(D/'guide-editable.blend'),compress=True)
