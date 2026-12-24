"""Blender 5.3 background authoring of independent glTF assets. All created from geometry."""
from pathlib import Path
import sys,math,json,random,hashlib
from math import sin,cos,pi
import bpy
from mathutils import Vector
import numpy as np
BASE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(BASE))
from surface_fields import land
rng=random.Random(20261224)
blendargs=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
OUT=Path(blendargs[0]).resolve() if blendargs else BASE
OUT.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene;sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1
entries=[];current=None;groups=[];materials={}
def mat(n,c,rough=.48,metal=0,emit=0,im=None,alpha=False):
    m=bpy.data.materials.new(n);m.use_nodes=True;m.diffuse_color=(*c,1)
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
    p.inputs['Emission Color'].default_value=(*c,1);p.inputs['Emission Strength'].default_value=emit
    if im:
        a=m.node_tree.nodes.new('ShaderNodeTexImage');a.image=bpy.data.images.load(str(BASE/'textures'/im),check_existing=True);a.image.pack();m.node_tree.links.new(a.outputs['Color'],p.inputs['Base Color'])
        if emit:m.node_tree.links.new(a.outputs['Color'],p.inputs['Emission Color'])
        if alpha: m.node_tree.links.new(a.outputs['Alpha'],p.inputs['Alpha']);m.surface_render_method='DITHERED'
    materials[n]=m;return m
starMat=mat('Photosphere_amber_granulation',(1,.44,.07),.82,0,.82,'stellar-cells.png')
flare=mat('Prominence_copper',(.98,.17,.025),.55,0,1.65)
rim=mat('Prominence_sunlit',(1,.59,.16),.42,0,1.15)
terrain=mat('Seamless_tidal_sphere',(.14,.3,.35),.61,.04,0,'tidal-relief.png')
cloud=mat('Isolated_thin_cloud_canopy',(.8,.85,.89),.76,0,0,'cloud-deck.png',True)
glow=mat('Settlement_amber',(.96,.50,.13),.38,.08,1.7)
steel=mat('Wet_blue_black_metal',(.056,.10,.13),.31,.68)
brass=mat('Satin_bronze',(.53,.29,.09),.28,.70)
enamel=mat('Bone_enamel',(.73,.75,.63),.33,.16)
stone=mat('Basalt_waterline',(.13,.20,.22),.79,.03)
stone2=mat('Edge_calcium',(.38,.46,.43),.77)
wood=mat('Weathered_wood',(.35,.24,.14),.64)
wood2=mat('Weathered_wood_warm',(.44,.30,.17),.61)
sea=mat('Tidal_water',(.049,.29,.33),.22,.26)
leaf=mat('Sea_reed',(.14,.31,.19),.65)
leaf2=mat('Beach_sedge',(.34,.45,.20),.71)
waterline=mat('Glancing_waterline',(.26,.56,.54),.34,.14)
soil=mat('Soil',(.16,.13,.10),.92)
roofm=mat('Pale_cyan_roof',(.43,.64,.60),.34,.28)
def obj(n,data=None):
    o=bpy.data.objects.new(n,data);current.objects.link(o);return o
def parent(o,g):o.parent=g;return o
def group(n,stage,label,sep):
    g=obj(n);g.empty_display_size=.22;groups.append((g,stage,label,sep));return g
def setmat(o,m):o.data.materials.append(m);return o
def mesh(n,vs,fs,g,m):
    me=bpy.data.meshes.new(n);me.from_pydata(vs,[],fs);me.update();o=obj(n,me);parent(o,g);return setmat(o,m)
cubevs=[(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]
cubefs=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
def box(n,p,d,g,m,bev=0):
    o=mesh(n,[tuple(q[k]*d[k]*.5 for k in range(3)) for q in cubevs],cubefs,g,m);o.location=p
    if bev:
        mod=o.modifiers.new('Manufactured edge','BEVEL');mod.width=bev;mod.segments=2
        mod=o.modifiers.new('Flat panel normals','WEIGHTED_NORMAL')
    return o
def tube(n,pts,r,g,m,sides=7):
    vs=[];fs=[];pts=[Vector(p) for p in pts]
    last=None
    for i,p in enumerate(pts):
        direction=(pts[min(len(pts)-1,i+1)]-pts[max(i-1,0)]).normalized()
        if last is None: normal=direction.cross(Vector((0,0,1)) if abs(direction.z)<.85 else Vector((1,0,0))).normalized()
        else: normal=(last-direction*last.dot(direction)).normalized()
        other=direction.cross(normal);last=normal
        for j in range(sides):vs.append(p+r*(cos(2*pi*j/sides)*normal+sin(2*pi*j/sides)*other))
    for i in range(len(pts)-1):
        for j in range(sides):fs.append((i*sides+j,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,(i+1)*sides+j))
    fs += [tuple(reversed(range(sides))),tuple(range((len(pts)-1)*sides,len(pts)*sides))]
    o=mesh(n,vs,fs,g,m)
    for f in o.data.polygons[:-2]:f.use_smooth=True
    return o
def surface(n,r,nu,nv,g,m,relief=False):
    vs=[(0,0,-r)];uv=[];fs=[]
    for j in range(1,nv):
        lat=-pi/2+j*pi/nv;lons=np.arange(nu)*2*pi/nu-pi
        h=np.maximum(0,np.asarray(land(lons,np.full(nu,lat))))*.42 if relief else np.zeros(nu)
        for i,lo in enumerate(lons):
            d=r+h[i];vs.append((d*cos(lat)*cos(lo),d*cos(lat)*sin(lo),d*sin(lat)))
    top=len(vs);vs.append((0,0,r))
    ix=lambda i,j:1+(j-1)*nu+i%nu
    def face(ids,coords):fs.append(ids);uv.extend(coords)
    for i in range(nu):
        u=i/nu;u1=(i+1)/nu
        face((0,ix(i+1,1),ix(i,1)),[((u+u1)/2,0),(u1,1/nv),(u,1/nv)])
        for j in range(1,nv-1):
            v=j/nv;v1=(j+1)/nv;face((ix(i,j),ix(i+1,j),ix(i+1,j+1),ix(i,j+1)),[(u,v),(u1,v),(u1,v1),(u,v1)])
        face((ix(i,nv-1),ix(i+1,nv-1),top),[(u,(nv-1)/nv),(u1,(nv-1)/nv),((u+u1)/2,1)])
    o=mesh(n,vs,fs,g,m);uvs=o.data.uv_layers.new(name='Spherical_seam')
    for v,coord in zip(uvs.data,uv):v.uv=coord
    for q in o.data.polygons:q.use_smooth=True
    return o
def sph(v):
    d=Vector(v).normalized();return d
def split(o,file,slug,id,label,kind,cams,anchors,loops=None,growth=None,metadata=None):
    for b in bpy.context.selected_objects:b.select_set(False)
    for b in current.objects:b.select_set(True)
    bpy.context.view_layer.objects.active=o
    bpy.ops.export_scene.gltf(filepath=str(OUT/file),export_format='GLB',use_selection=True,export_yup=True,export_extras=True,export_animations=False)
    e={'id':id,'label':label,'kind':kind,'models':[{'id':slug,'src':'./'+file,'lod':'both'}],'parts':[{'id':g.name,'label':l,'model':slug,'node':g.name,'stage':s,'explode':d} for g,s,l,d in groups],'anchors':anchors,'cameras':{k:{'position':p,'target':t} for k,(p,t) in cams.items()},'loops':loops or [],'identity':{'id':id,'kind':kind,'role':{'star':'domain-management','planet':'primary-branch','surface':'public-environment'}[kind]},'growth':growth or [],'metadata':metadata or {}}
    entries.append(e)
def begin(n):
    global current,groups
    current=bpy.data.collections.new(n);sc.collection.children.link(current);groups=[]
begin('01__AI_management_star')
s=group('S00_photosphere',0,'光球表面',[0,0,0]);surface('S00_granulated_surface',6,96,48,s,starMat)
g=group('S00_coronal_arc',0,'低拱日珥',[0,1.4,0]);p=group('S00_high_corona',0,'极区磁弧',[0,-1.4,0])
for i,(lo,la,w,peak,az) in enumerate([(0,.53,.24,.72,.2),(.9,-.24,.27,.5,.8),(1.84,.09,.26,.65,-.5),(-1.36,.27,.22,.83,.57),(-2.32,-.45,.20,.44,-.55),(2.72,.76,.17,.36,1.2)]):
    direction=Vector((cos(la)*cos(lo),cos(la)*sin(lo),sin(la)));east=Vector((-sin(lo),cos(lo),0));north=direction.cross(east)
    tangent=east*cos(az)+north*sin(az)
    for lane in range(3):
        pts=[]
        for j in range(29):
            t=j/28;v=(direction+tangent*((2*t-1)*w)+north*((lane-1)*.012+sin(pi*t)*.019)).normalized()*(5.97+peak*sin(pi*t)**.72*(1+(lane-1)*.115));pts.append(v)
        tube(f'prominence_{i:02}_{lane}',pts,.029 if lane==1 else .016,g if i%2==0 else p,flare if lane==1 else rim,6)
split(s,'management-star.glb','star','S-AI-00','人工智能领域管理恒星','star',{'overview':([12,8,17],[0,0,0]),'back':([-13,6,-16],[0,0,0]),'near':([6,4,7],[1,1,2])},{'center':[0,0,0]},[{'model':'star','node':g.name,'axis':[0,1,0],'radiansPerSecond':.015},{'model':'star','node':p.name,'axis':[0,1,0],'radiansPerSecond':.011}],metadata={'scope':'demo-scale metres; not Universe cognition core','defaultStarCount':1})
begin('02__ML_planet')
g=group('P01_topography',0,'海洋、双岬与山脊',[0,0,0]);surface('P01_ocean_and_terrain',5,128,64,g,terrain,True)
atm=group('P01_cloud_deck',0,'可分离云带',[0,1,0]);surface('P01_sheared_clouds',5.19,96,48,atm,cloud)
cities=group('P01_coastal_settlement',5,'滨海文明灯群',[0,-.8,0]);citparts=[]
baseLon,baseLat=math.radians(24),math.radians(17)
for i in range(34):
    lo=baseLon+rng.uniform(-.22,.22);la=baseLat+rng.uniform(.065,.145)
    elev=float(land(np.array(lo),np.array(la)));norm=Vector((cos(la)*cos(lo),cos(la)*sin(lo),sin(la)));r=5+.42*max(elev,0)
    o=box(f'P01_beacon_{i:02}',norm*(r+.018),(.019+rng.random()*.02,.016,.035),cities,glow);o.rotation_mode='QUATERNION';o.rotation_quaternion=norm.to_track_quat('Z','Y')
d=Vector((cos(baseLat)*cos(baseLon),cos(baseLat)*sin(baseLon),sin(baseLat)))*5
split(g,'ml-planet.glb','planet','P-ML-01','机器学习行星','planet',{'overview':([13,6,-8],[0,0,0]),'back':([-13,5,9],[0,0,0]),'near':([8.3,3.8,-4.5],[3,1.2,-1.2])},{'center':[0,0,0],'bay24E17N':[d.x,d.z,-d.y]},[{'model':'planet','node':atm.name,'axis':[0,1,0],'radiansPerSecond':.009}],[{'id':'initial','visibleParts':[g.name,atm.name]},{'id':'mature','visibleParts':[g.name,atm.name,cities.name]}],{'managedBy':'S-AI-00','formalRoutes':[],'positionPolicy':'fixed; display growth only','geographicSite':{'lat':17,'lon':24}})
begin('03__Tide_gauge_promontory')
base=group('TW00_intertidal_ground',0,'潮池与岩基',[0,0,0]);box('tidal_basin',(0,0,-.43),(16,12,.84),base,stone,.14);box('blue_water',(0,-4.65,.015),(15.85,2.48,.11),base,sea,.055)
for i in range(19):
    x=rng.uniform(-7.5,6.9);y=rng.uniform(-5.65,-3.75);tube(f'wave_glint_{i:02}',[(x,y,.076),(x+.13,y+.025,.081),(x+.32+rng.random()*.32,y+.015,.076)],.009,base,waterline,4)
deck=group('TW01_deck_and_edges',1,'东西步道与亲水台阶',[0,.45,0]);box('promenade_plinth',(0,.86,.23),(16,8.75,.45),deck,stone2,.06)
for j in range(34):box(f'board_{j:02}',(-7.75+j*15.5/33,-.33,.49),(.442,4.9,.115),deck,wood if j%3 else wood2,.012)
for x in [-7.2,-3.7,0,3.7,7.2]:
    box('tidewall_buttress',(x,-3.31,.24),(.42,.4,.57),deck,stone,.04)
for j in range(3):box(f'gauge_access_step_{j}',(3.85,-3.10-j*.28,.40-.13*j),(2.03,.48,.23),deck,stone2,.025)
for x in [-6,0,6]:
    box('kerb_grate',(x,2.24,.47),(1.82,.48,.055),deck,steel,.015)
    for j in range(10):box('grate_cross_slit',(x-.82+.18*j,2.24,.507),(.063,.40,.025),deck,stone2)
structure=group('TW02_shelter_frame',2,'遮棚承重与栏杆',[0,.8,0])
for x in [-5.7,-.5]:
    for y in [1.35,3.8]:box('shelter_column',(x,y,2.02),(.16,.18,3.03),structure,steel,.02)
for x in [-5.7,-.5]:box('shelter_crossbeam',(x,2.57,3.48),(.19,3.3,.20),structure,steel,.03)
for a,b in [(-7.7,2.4),(5.2,7.7)]:
    steps=max(2,round((b-a)/1.7)+1)
    for x in np.linspace(a,b,steps):box('quay_stanchion',(float(x),-2.94,1.02),(.09,.09,1.08),structure,steel,.012)
    for h in [.88,1.48]:tube('quay_handrail',[(a,-2.94,h),(b,-2.94,h)],.041,structure,brass,8)
roof=group('TW03_seam_canopy',3,'双坡薄棚与雨槽',[0,1.35,0])
for j in range(8):
    x=-6.30+j*.88
    for side in [-1,1]:
        o=box('rain_canopy_leaf',(x,2.58+side*.91,3.69),(.87,1.91,.12),roof,roofm,.025);o.rotation_euler.x=side*(-.105)
tube('canopy_ridge',[(-6.74,2.58,3.83),(.45,2.58,3.83)],.08,roof,enamel)
for y in [.72,4.44]:tube('rain_gutter',[(-6.7,y,3.57),(.36,y,3.57)],.055,roof,steel)
tube('rear_downpipe',[(-5.7,4.44,3.57),(-5.7,4.44,3.25),(-5.7,3.94,3.02),(-5.7,3.94,.59)],.052,roof,steel)
furn=group('TW04_instruments',4,'潮位尺、坐凳、生态设备',[.75,.6,0])
for x in [-4.68,-2.21]:
    for off in [-.89,.89]:box('bench_frame',(x+off,3.13,.78),(.11,.48,.58),furn,steel,.024)
    for j in range(3):box('seat_slat',(x,2.96+.16*j,1.04),(2.15,.145,.095),furn,wood2,.025)
    for j in range(2):box('back_slat',(x,3.37,1.29+.2*j),(2.15,.10,.155),furn,wood,.025)
box('tide_scale',(5.32,-3.48,1.07),(.25,.18,2.14),furn,enamel,.03)
for j in range(12):box('gauge_mark',(5.32+(.035 if j%3 else 0),-3.583,.20+j*.15),(.10 if j%3 else .18,.025,.032),furn,steel)
for x in [1.2,5.7]:
    box('salt_planter',(x,3.86,.75),(2.42,1.22,.55),furn,stone2,.14);box('planting_bed',(x,3.86,1.036),(2.22,1.02,.055),furn,soil,.09)
    for k in range(47):
        px=x+rng.uniform(-1,1);py=3.86+rng.uniform(-.4,.4);h=rng.uniform(.27,.83);w=rng.uniform(.026,.083);a=rng.uniform(0,2*pi);bend=rng.uniform(.08,.27)
        dx,dy=cos(a),sin(a);vs=[(px-w*dy,py+w*dx,1.06),(px+w*dy,py-w*dx,1.06),(px+bend*dx+.35*w*dy,py+bend*dy-.35*w*dx,1.06+h*.63),(px+bend*1.8*dx,py+bend*1.8*dy,1.06+h),(px+bend*dx-.35*w*dy,py+bend*dy+.35*w*dx,1.06+h*.63)]
        mesh('reed_blade',vs,[(0,1,2,4),(4,2,3)],furn,leaf2 if k%4==0 else leaf)
# Raised service cabinet with visible grille, hinges and door seam on north approach.
box('pump_cabinet',(3.95,4.17,1.25),(1.06,.71,1.49),furn,enamel,.07);box('cabinet_door',(3.95,3.79,1.25),(.93,.065,1.35),furn,steel,.03)
for i in range(7):box('air_louvre',(3.95,3.74,1.10+i*.065),(.73,.06,.028),furn,stone2,.006)
for x in [3.58,4.30]:box('service_hinge',(x,3.74,.88),(.035,.035,.1),furn,brass)
light=group('TW05_lights_and_wind',5,'照明与风杯',[-.65,.85,0]);ax=3.05;ay=2.22
tube('anemometer_mast',[(ax,ay,.54),(ax,ay,3.24)],.065,light,steel,10)
rot=obj('TW05_wind_rotor');parent(rot,light);rot.location=(ax,ay,3.24)
for k in range(3):
    a=k*2*pi/3;tip=Vector((.31*cos(a),.31*sin(a),0))
    tube('wind_arm',[(0,0,0),tip],.025,rot,brass)
    # Open hemispherical cup, not a sphere.
    vv=[];ff=[];t=Vector((-sin(a),cos(a),0));u=Vector((cos(a),sin(a),0));z=Vector((0,0,1))
    for ii in range(5):
        ph=ii*pi/8
        for jj in range(12):
            v=tip+t*(.105*cos(ph))+(.125*sin(ph))*(cos(2*pi*jj/12)*u+sin(2*pi*jj/12)*z);vv.append(v)
    for ii in range(4):
        for jj in range(12):ff.append((ii*12+jj,ii*12+(jj+1)%12,(ii+1)*12+(jj+1)%12,(ii+1)*12+jj))
    mesh('wind_cup',vv,ff,rot,brass)
for x,y in [(-7.18,.31),(6.96,.31),(-.61,3.15)]:
    box('path_light_post',(x,y,1.10),(.14,.14,1.11),light,steel,.02);box('path_light_diffuser',(x,y,1.68),(.24,.24,.19),light,glow,.022);box('path_light_cap',(x,y,1.80),(.29,.29,.066),light,brass,.02)
split(base,'tidal-walk.glb','walk','surface.ai.tidal-walk','潮尺栈桥 · 公共环境模块','surface',{'overview':([14,12,18],[0,1,0]),'back':([-13,8,-14],[0,1,0]),'near':([6,3.1,2],[3.7,1.2,-2.3])},{'road.west':[-8,.55,.33],'road.east':[8,.55,.33],'tideGauge':[5.32,1.07,3.48],'windPivot':[ax,3.24,-ay]},[{'model':'walk','node':rot.name,'axis':[0,1,0],'radiansPerSecond':.73}],metadata={'cellSizeM':[16,12],'connectorFamily':'boardwalk.4m','semantic':'no learning or relation writes','stagePolicy':'staged review only; production needs authorized construction state'})
# Alternate assembly with the same physical footprint and anchors. Replace individual narrow
# leaf blades by folded clusters; simplify slat seams and gauge detail beyond viewing range.
walk=entries[-1];walk['models'][0]['lod']='near'
aux=[]
for i in range(2):
    room=[1.2,5.7][i]
    for j in range(9):
        xx=room+((j%3)-1)*.65;yy=3.86+((j//3)-1)*.25
        verts=[];faces=[]
        for a in [.3,1.6,2.7]:
            w=.14;h=.50+(j%3)*.035
            c,sn=cos(a),sin(a);basepos=Vector((xx,yy,1.055));l=Vector((c,sn,0))
            start=len(verts);verts.extend([basepos-l*w,basepos+l*w,basepos+Vector((.2,.05,h))]);faces.append((start,start+1,start+2))
        aux.append(mesh('FAR_sedge_folded',verts,faces,furn,leaf2 if j%3==1 else leaf))
for q in current.objects:
    if q.name.startswith(('reed_blade','grate_cross_slit','gauge_mark','wave_glint_')):q.select_set(False)
for q in aux:q.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(OUT/'tidal-walk-far.glb'),export_format='GLB',use_selection=True,export_yup=True,export_extras=True,export_animations=False)
for q in aux:bpy.data.objects.remove(q,do_unlink=True)
walk['models'].append({'id':'walkFar','src':'./tidal-walk-far.glb','lod':'far'})
walk['parts'] += [{**x,'id':x['id']+'_far','model':'walkFar','lod':'far'} for x in list(walk['parts'])]
walk['loops'].append({**walk['loops'][0],'model':'walkFar'})
walk['metadata']['lodPolicy']='Near uses individual reeds, water glints, gauge ticks and drains. Far keeps folded sedge clusters, ground, road, canopy, equipment, benches, lights, operative rotor and all anchors.'
# Source collections and component geometry kept editable at their own local originals.
for c,dx in zip(sc.collection.children,[0,18,38]):
    for o in c.objects:
        if o.parent is None:o.location.x+=dx
sc['semantic_note']='Separated for source inspection only. GLBs local-origin; no knowledge or astronomy writes.'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'tidal-atlas.blend'),compress=True)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
manifest={'schema':'a7.asset.v1','seed':20261224,'units':'metres','axes':'glTF Y-up; Blender +Z up','entries':entries,'source':'tidal-atlas.blend','sha256':{name:sha(OUT/name) for name in ['management-star.glb','ml-planet.glb','tidal-walk.glb','tidal-walk-far.glb','tidal-atlas.blend']}}
(OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('CELESTIAL_READY',manifest['sha256'])
