"""A7 original modular exhibit, reuses A4 authored envelope and immutable A5 mount. Blender 5.3.1, Python script, -b -t 2. No render. Apache-2.0."""
import bpy, math, sys, struct, json, hashlib, random, argparse
from pathlib import Path
from mathutils import Vector
P=Path(__file__).resolve().parent
A4=P.parents[1]/'A4/generic'
A5=P.parents[1]/'A5/generic/runtime'
ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=P);args=ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(A5/'foldleaf-entry.glb')=='eeb43663b474580341a59b642ce5759cd02bc3e2e87b754c566379de453982a6'
assert sha(A5/'matrix-marker.glb')=='f28d6058346454f9ce572e6e4b6678e5d814edbab5d96381f5f6a7ae6ee1834a'
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; sc.name='A7_Matrix_Research_Center';sc.unit_settings.system='METRIC'; sc.render.fps=24
sc['asset_id']='math.matrix-multiplication.research-center';sc['authoring']='A4 folded plates + A5 immutable entry mount + original A7 laboratory, planting, services and site'
sc.frame_start=0;sc.frame_end=144;bpy.context.preferences.filepaths.save_version=0
def empty(n,p=None,loc=(0,0,0)):
 o=bpy.data.objects.new(n,None);sc.collection.objects.link(o);o.parent=p;o.location=loc;o.empty_display_size=.2;return o
root=empty('ResearchCenter');root['asset_id']=sc['asset_id']
groups={}
def group(n,stage,delta,far=True):
 o=empty(n,root);o['stage']=stage;o['assemble_delta_gltf']=(delta[0],delta[2],-delta[1]);o['far_keep']=far;groups[n]=(o,stage,delta,far);return o
site=group('R00_Terrain',0,(0,0,0));plinth=group('R01_Plinth',1,(0,0,-1.1))
frame=group('R02_Structure',2,(0,0,-6)); roofs=[group('R03_Fold_%s'%c,3,(d,0,3.8)) for c,d in [('West',-6.5),('Nave',0),('East',6.5)]]
skin=group('R04_Envelope',4,(0,2.4,3.2));glassgrp=group('R04_Glazing',4,(-2,0,1.4))
service=group('R05_Service',5,(0,3.2,1.3));lab=group('R05_Research_Array',5,(-3.4,0,.65),False)
garden=group('R06_Landscape',6,(-1,0,1.2));signal=group('R06_Services_Online',6,(0,0,.8),False)
def material(n,color,metal=0,rough=.45,emit=0,alpha=1):
 a=bpy.data.materials.new(n);a.diffuse_color=(*color,alpha);a.use_nodes=True;q=a.node_tree.nodes['Principled BSDF'];q.inputs['Base Color'].default_value=(*color,1);q.inputs['Metallic'].default_value=metal;q.inputs['Roughness'].default_value=rough;q.inputs['Alpha'].default_value=alpha
 if emit:q.inputs['Emission Color'].default_value=(*color,1);q.inputs['Emission Strength'].default_value=emit
 if alpha<1:a.surface_render_method='DITHERED'
 return a
ivory=material('R_Porcelain',(0.64,.66,.59),.13,.46);basalt=material('R_BlueBasalt',(.104,.15,.17),.06,.76);oxide=material('R_Verdigris',(.126,.365,.32),.59,.35);iron=material('R_Graphite',(.046,.069,.078),.63,.41);brass=material('R_Brass',(.71,.43,.17),.7,.30)
soil=material('R_Substrate',(.105,.081,.051),0,.89);fern=material('R_ReedDeep',(.068,.222,.152),0,.74);leaf=material('R_ReedTips',(.22,.42,.25),0,.72);warm=material('R_Warm_Lamp',(1,.62,.245),.12,.29,1.7);teal=material('R_Telemetry',(.11,.69,.67),.13,.36,1.1)
cool=material('R_ComputeBlue',(.18,.34,.39),.54,.33);wood=material('R_OiledTimber',(.42,.241,.116),.03,.53)
transparent=material('R_Clear_Daylight',(.34,.65,.69),.08,.21,0,.20)
def mesh(n,v,fs,m,p,loc=(0,0,0),bev=0):
 me=bpy.data.meshes.new(n);me.from_pydata(v,[],fs);me.materials.append(m);me.update();o=bpy.data.objects.new(n,me);sc.collection.objects.link(o);o.parent=p;o.location=loc
 if bev:
  b=o.modifiers.new('Rolled edge','BEVEL');b.width=bev;b.segments=2
 return o
def box(n,x,y,z,X,Y,Z,m,p,b=.025):
 a,h,c=X/2,Y/2,Z/2
 return mesh(n,[(-a,-h,-c),(a,-h,-c),(a,h,-c),(-a,h,-c),(-a,-h,c),(a,-h,c),(a,h,c),(-a,h,c)],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m,p,(x,y,z),min(b,a*.30,h*.30,c*.30))
def beam(n,a,b,w,d,m,p):
 a,b=Vector(a),Vector(b);o=box(n,*((a+b)/2),w,d,(b-a).length,m,p);o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return o
def disc(n,x,y,z,rx,ry,h,m,p,N=18):
 v=[(rx*math.cos(i*math.tau/N),ry*math.sin(i*math.tau/N),k) for k in (-h*.5,h*.5) for i in range(N)]
 fs=[tuple(reversed(range(N))),tuple(range(N,2*N))]+[(i,(i+1)%N,N+(i+1)%N,N+i) for i in range(N)]
 return mesh(n,v,fs,m,p,(x,y,z),min(.023,h*.2))
# Reuse editorial A4 exterior whole-volume proportions but replace its didactic studio, people and duplicate door parts.
with bpy.data.libraries.load(str(A4/'model/foldleaf-v01.blend'),link=False) as (src,lib):
 lib.collections=[n for n in src.collections if n.startswith('EXT_')]
for c in lib.collections:
 for o in list(c.objects):
  if o.type!='MESH':continue
  n=o.name;bb=[o.matrix_world@Vector(t) for t in o.bound_box];cx=sum(q.x for q in bb)/8
  # mesh origin in A4 file is its centre for boxes and zero for world-authored prisms.
  if n.startswith(('studio floor','Scale ','Marker collar','Interior shade blade')):continue
  if c.name.startswith('EXT_05') and not ((n.startswith('W01') and cx<-2) or n.startswith(('Entrance rain hood','Canopy light return','Canopy knee'))):continue
  if c.name.startswith('EXT_06') and not n.startswith(('Back ceramic','Vent dark','Vent fin')):continue
  if c.name.startswith('EXT_01'):g=site if 'Plot plinth' in n else plinth
  elif c.name.startswith('EXT_03_Leaf') and 'folded_roof' in c.name:
   g=frame if any(w in n.lower() for w in ['pier','socket','rafter']) else roofs[int(c.name[11])-1]
  elif c.name.startswith('EXT_02'):g=frame
  elif c.name.startswith('EXT_06'):g=service
  elif 'glaz' in n.lower() or 'daylight' in n.lower() or 'laminated' in n.lower():g=glassgrp
  else:g=skin
  # Transfer from unloaded native collection into central editable scene.
  sc.collection.objects.link(o);c.objects.unlink(o);o.parent=g
  for slot in o.material_slots:
   if slot.material and 'SmokeGlass' in slot.material.name:slot.material=transparent
# Strong stone reveal in front right comes from A5; do not obscure the door, W01 or marker.
# Entry stairs are the A4 central approach. Pair of side entry connections; ramp fits between front wall and street.
def ramp(sign):
 x0=sign*4.10;x1=sign*10.9;y=-8.56
 xlo,xhi=min(x0,x1),max(x0,x1);dy=.96
 v=[(x,y+d,z) for x,z0 in [(x0,.90),(x1,.34)] for d in [-dy/2,dy/2] for z in [.32,z0]]
 fs=[(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3),(0,2,3,1),(4,5,7,6)];mesh('Flush side approach',v,fs,basalt,plinth)
 for q in [.01,.34,.67,1]:
  x=x0+(x1-x0)*q;z=.9-.56*q;box('Handrail shoe',x,y+.52,z+.34,.075,.075,.72,brass,garden)
 beam('Continuous ramp rail',(x0,y+.52,1.59),(x1,y+.52,1.03),.08,.08,brass,garden)
ramp(-1);ramp(1)
# Seam lines where city paving meets front land, border drain & maintenance route
for x in [-8.2,-5.2,5.2,8.2]:
 box('Mineral apron tile',x,-9.52,.34,2.73,.76,.084,basalt,site)
 for xx in [-.88,-.42,0,.42,.88]:box('Water slot',x+xx,-9.62,.386,.2,.04,.018,iron,garden,.005)
for s in [-1,1]:
 for y in [-5.6,-2.8,0,2.8,5.6]:box('Side access paver',s*11.36,y,.37,.91,2.64,.11,basalt,plinth)
 for y in [-6.7,6.95]:
  disc('Square lamp footing',s*11.30,y,.53,.16,.16,.28,basalt,garden);disc('Wayfinding bollard',s*11.30,y,.94,.09,.09,.64,iron,garden);disc('Hooded glass top',s*11.30,y,1.26,.105,.105,.115,warm,signal)
# Rain leaders at back downspouts connect to sump.
for sx in [-9.45,9.45]:
 for z0,z1 in [(.49,4.2),(4.2,6.95)]:beam('Roof rain leader',(sx,8.28,z0),(sx,8.28,z1),.13,.16,oxide,service)
 beam('Sump elbow',(sx,8.28,.60),(sx,8.65,.45),.14,.16,oxide,service)
 for z in [1.2,3.8,6.2]:box('Rain leader clamp',sx,8.23,z,.24,.24,.075,brass,service)
# Rear service grill enclosure, real fan with five pitched blades and hub.
for xx in [-5.7,5.8]:
 box('Heat exchange skirt',xx,8.57,1.45,2.68,.98,2.12,iron,service,.09)
 box('Exchanger sloped cap',xx,8.58,2.56,2.84,1.13,.18,ivory,service,.06)
 for yy in [8.05,8.99]:
  for k in range(8):box('Condenser cooling fin',xx,yy,.65+k*.23,2.48,.09,.085,oxide,service,.01)
 for xs in [-1.19,1.19]:box('Service corner trim',xx+xs,9.08,1.51,.07,.07,2.03,brass,service)
# rear plant instrumentation/tubes: two branches, not wall-wide stripes
for x in [-2.65,2.65]:
 box('Service coupling box',x,8.06,2.01,.73,.46,.92,basalt,service)
 for z in [1.79,2.05,2.29]:disc('Power coupling',x,8.32,z,.1,.075,.105,brass,service)
 box('Top service louver',x,8.23,4.3,.43,.2,2.4,iron,service)
fan=empty('R_FanRotor',service,(5.8,8.59,2.71));disc('Bearing cover',0,0,0,.25,.25,.19,oxide,fan)
for k in range(5):
 a=k*math.tau/5; o=box('Cooling impeller blade',.45*math.cos(a),.45*math.sin(a),.01,.68,.2,.064,basalt,fan);o.rotation_euler=(.21,.08,a+.48)
# Two-sided daylight galleries; instruments are near glazing and have working surfaces & maintenance clearance.
for sx,side in [(-8.45,-1),(8.45,1)]:
 for yi in [-4.0,.15,4.1]:
  box('Scientific workstation top',sx,yi,3.30,1.72,2.8,.17,wood,lab,.055)
  for xx in [-.57,.57]:
   for yy in [-1.02,1.02]:box('Workcell foot',sx+xx,yi+yy,2.10,.12,.15,2.35,iron,lab)
  box('Workstation pedestal',sx-.4*side,yi+.42,2.68,.82,.85,1.01,ivory,lab)
  board=box('Arithmetic terminal',sx+.18*side,yi,3.9,.14,1.7,.90,iron,lab);board.rotation_euler.y=side*.12
  for jj in range(3):
   for kk in range(4):box('Bit indicator',sx+.28*side,yi-.47+kk*.31,3.65+jj*.22,.04,.185,.105,teal if (jj+kk)%3 else warm,signal,.008)
  box('Linear task lamp',sx,yi,5.84,.15,2.46,.13,warm,signal)
  for yy in [-.98,.98]:beam('Task lamp hanger',(sx,yi+yy,5.88),(sx,yi+yy,6.35),.048,.048,iron,lab)
# Front west high-contrast museum window specifically displays factors A, B and product in physical inset cells.
for off in [-1.42,0,1.42]:
 x=-6.88+off
 box('Matrix display cradle',x,-5.93,3.38,1.23,.182,1.12,iron,lab,.045)
 for j in range(3):
  for k in range(3):
   shade=(brass if off>0 else teal) if (j*2+k+(1 if off<0 else 0))%4 else warm
   box('Inset array electrode',x+(k-1)*.275,-6.035,3.38+(j-1)*.25,.205,.083,.154,shade,lab,.019)
 box('Control cabinet drawer',x,-5.65,2.25,1.13,.82,.91,ivory,lab)
 box('Warm shelf washer',x,-5.96,4.15,.99,.1,.105,warm,signal)
for x in [-3.0,-1.3,.4,2.1]:
 box('Rear computation cabinet',x,4.97,3.06,1.42,1.25,4.13,iron,lab,.055)
 for k in range(8):box('Compute sled',x,4.29,1.37+k*.47,1.20,.11,.29,cool,lab,.012);box('Rack telemetry',x-.27,4.21,1.37+k*.47,.29,.045,.06,teal,signal,.006)
# A low landscape ribbon forms both courtyards; sculpted foil leaves and seedheads in grouped local beds.
rng=random.Random(4109)
for x,y,w,depth in [(-8.45,-9.08,3.1,.70),(8.45,-9.08,3.1,.70),(-8.51,9.36,3.7,.69),(8.41,9.36,3.7,.69),(-.2,9.55,4.6,.53)]:
 box('Folded planter casing',x,y,.59,w,depth,.51,basalt,garden,.075);box('Root well',x,y,.85,w-.12,depth-.09,.071,soil,garden,.013)
 for cl in range(8):
  bx=x+(cl-3.5)*(w-.48)/8+rng.uniform(-.06,.06); by=y+rng.uniform(-.15,.15)
  for k in range(6):
   phi=rng.uniform(0,math.tau);h=rng.uniform(.32,.67);r=rng.uniform(.17,.34);dx,dy=math.cos(phi),math.sin(phi);nx,ny=-dy,dx
   vx=[(bx,by,.86),(bx+dx*r*.38+nx*.042,by+dy*r*.38+ny*.042,.86+h*.48),(bx+dx*r*.38,by+dy*r*.38,.86+h*.53),(bx+dx*r*.38-nx*.042,by+dy*r*.38-ny*.042,.86+h*.48),(bx+dx*r,by+dy*r,.86+h)]
   mesh('Salt fern folded blade',vx,[(0,1,2),(0,2,3),(1,4,2),(2,4,3)],leaf if (cl+k)%3==0 else fern,garden)
for x in [-5.2,5.2]:
 for y in [9.11,9.40]:box('Terrace bench slat',x,y,.92,1.58,.19,.11,wood,garden,.04)
 for dx in [-.59,.59]:box('Bench shoe',x+dx,9.25,.65,.15,.59,.54,iron,garden)
# Site anchors stay identity even when animated construction/scrubbing.
anchors={'EntryInstall':(0,-7.18,.91),'EntryReturn':(0,-7.85,1.0),'MainRoadPort':(0,-10,.32),'BackServicePort':(0,10,.32),'LeftDaylight':(-6.88,-7.17,3.6),'RightDaylight':(7.03,-7.17,3.6)}
for n,loc in anchors.items():empty('Anchor_'+n,root,loc)

# Compact runtime meshes without modifying native geometry; one mesh per assembly with true material groups.
groups['R_FanRotor']=(fan,5,(0,0,0),True)
world=sc.world=bpy.data.worlds.new('Coastal neutral');world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.22,.26,.31,1)
for nm,loc,aim in [('overview',(28,-33,22),(0,0,5)),('back',(-23,28,16),(0,1.8,5)),('entry',(-.65,-11.38,3.03),(0,-7.08,3.05)),('gallery',(-7,-11.4,4.1),(-6.88,-5.9,3.4))]:
 cam=bpy.data.cameras.new(nm);o=bpy.data.objects.new('Camera_'+nm,cam);sc.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector(aim)-Vector(loc)).to_track_quat('-Z','Y').to_euler();cam.lens=39
 if nm=='overview':sc.camera=o
light=bpy.data.lights.new('Neutral daylight','SUN');light.energy=2.3;sun=bpy.data.objects.new('Native studio sun',light);sc.collection.objects.link(sun);sun.rotation_euler=(.6,-.53,-.3)
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
sources=[o for o in sc.objects if o.type=='MESH']
# When building far LOD retain the outline and material families; omit narrow detail, many interface props and conditionally glass.
def keep_far(o):
 g=o.parent.name if o.parent else ''
 if g in ('R05_Research_Array','R06_Services_Online','R_FanRotor'):return False
 if any(p in o.name.lower() for p in ['fastener','gasket','telemetry','socket','hanger','landing ribbon','clamp','capillary','water slot','coupling','leaf folded blade','facade screen','baffle','standing seam','strap','ferns','foil','bit indicator','salt fern','corner trim','mullion','seam','division','retainer']):return False
 return True
def export(lod):
 rt=bpy.data.scenes.new('Runtime_'+lod);roots={}
 for node in [root]+[t[0] for t in groups.values()]+[o for o in sc.objects if o.name.startswith('Anchor_')]:
  if node.name in roots:continue
  copy=bpy.data.objects.new('RT__'+node.name,None);rt.collection.objects.link(copy);roots[node.name]=copy
  copy['source_name']=node.name;copy['stable_id']=node.get('asset_id',node.name);copy.location=node.location;copy.rotation_euler=node.rotation_euler
  if node.parent:copy.parent=roots[node.parent.name]
 for n, (groupob,stage,delta,fkeep) in groups.items():
  coords=[];polys=[];indices=[];smooth=[];mats=[]
  if lod=='far' and not fkeep:continue
  inv=groupob.matrix_world.inverted_safe()
  groupmeshes=sorted([ob for ob in sources if ob.parent==groupob],key=lambda o:o.name)
  for ob in groupmeshes:
   if lod=='far' and not keep_far(ob):continue
   eo=ob.evaluated_get(dg) if lod=='near' else ob;me=eo.to_mesh() if lod=='near' else ob.data;mx=inv@eo.matrix_world;start=len(coords);coords.extend([mx@v.co for v in me.vertices]); slots=[s.material or basalt for s in eo.material_slots] or [basalt]
   for f in me.polygons:
    ma=slots[min(len(slots)-1,f.material_index)]
    if lod=='far' and ma==transparent:ma=cool
    if ma not in mats:mats.append(ma)
    polys.append(tuple(start+i for i in f.vertices));indices.append(mats.index(ma));smooth.append(f.use_smooth)
   if lod=='near':eo.to_mesh_clear()
  if not polys:continue
  me=bpy.data.meshes.new('batch_'+n);me.from_pydata(coords,[],polys);me.update();[me.materials.append(x) for x in mats]
  for pol,i,sm in zip(me.polygons,indices,smooth):pol.material_index=i;pol.use_smooth=sm
  obj=bpy.data.objects.new('RT__'+n+'_Geometry',me);rt.collection.objects.link(obj);obj.parent=roots[n]
 if lod=='far':
  # Genuine low-draw portal, two recesses; only shown at distance when frozen 160+ mesh entry is culled.
  for n,x,z,dx,dz,ma in [('Door',0,3.33,5.1,4.8,iron),('W01',7.03,3.6,4.91,3.08,cool),('PortalLintel',0,5.76,5.5,.23,ivory),('PlaqueColor',1.12,3.82,.96,.345,brass)]:
   o=box('RT__Far_'+n,x,-7.29,z,dx,.18,dz,ma,roots['R04_Envelope']);sc.collection.objects.unlink(o);rt.collection.objects.link(o)
 bpy.context.window.scene=rt
 bpy.ops.export_scene.gltf(filepath=str(out/('research-center'+('-far' if lod=='far' else '')+'.glb')),export_format='GLB',use_active_scene=True,export_animations=False,export_yup=True,export_apply=True,export_extras=True,export_cameras=False,export_lights=False,export_image_format='AUTO')
 bpy.context.window.scene=sc;bpy.data.scenes.remove(rt)
 for o in list(bpy.data.objects):
  if o.name.startswith('RT__'):bpy.data.objects.remove(o,do_unlink=True)
 # Rewrite ONLY exact node labels and append authored translation channels using meters in glTF +Y.
 path=out/('research-center'+('-far' if lod=='far' else '')+'.glb');blob=path.read_bytes();jl=struct.unpack_from('<I',blob,12)[0];jj=json.loads(blob[20:20+jl]);binary=bytearray(blob[28+jl:])
 for node in jj['nodes']:
  if node.get('name','').startswith('RT__'):node['name']=node['name'][4:]
 names={nd.get('name'):i for i,nd in enumerate(jj['nodes'])}
 if lod=='near':
  def acc(values,kind,dim,target=0):
   vals=[q for v in values for q in v];data=struct.pack('<'+'f'*len(vals),*vals)
   while len(binary)%4:binary.append(0)
   view=len(jj['bufferViews']);jj['bufferViews'].append({'buffer':0,'byteOffset':len(binary),'byteLength':len(data)});binary.extend(data)
   idx=len(jj['accessors']);jj['accessors'].append({'bufferView':view,'componentType':5126,'count':len(values),'type':kind,'min':[min(x[k] for x in values) for k in range(dim)],'max':[max(x[k] for x in values) for k in range(dim)]});return idx
  anim={'name':'Research_Assembly','channels':[],'samplers':[]}
  for n,(o,st,delta,keep) in groups.items():
   if not st or n=='R_FanRotor' or n not in names:continue
   when=.38+(st-1)*.74;end=when+.68; ax,ay,az=delta;dgltf=(ax,az,-ay)
   idx=acc([(0.,),(when,),(end,),(5.8,)],'SCALAR',1)
   idxv=acc([dgltf,dgltf,(0,0,0),(0,0,0)],'VEC3',3); w=len(anim['samplers']);anim['samplers'].append({'input':idx,'output':idxv,'interpolation':'LINEAR'});anim['channels'].append({'sampler':w,'target':{'node':names[n],'path':'translation'}})
   vi=acc([(0.,),(when,),(when+.045,),(5.8,)],'SCALAR',1);vv=acc([(.0001,)*3,(.0001,)*3,(1.,)*3,(1.,)*3],'VEC3',3);w=len(anim['samplers']);anim['samplers'].append({'input':vi,'output':vv,'interpolation':'LINEAR'});anim['channels'].append({'sampler':w,'target':{'node':names[n],'path':'scale'}})
  jj['animations']=[anim];jj['buffers'][0]['byteLength']=len(binary)
 pack=json.dumps(jj,separators=(',',':'),ensure_ascii=True).encode('utf-8');pack+=b' '*((-len(pack))%4);binary.extend(b'\0'*((-len(binary))%4))
 path.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(pack)+len(binary))+struct.pack('<I4s',len(pack),b'JSON')+pack+struct.pack('<I4s',len(binary),b'BIN\x00')+binary)
 return names
near=export('near');far=export('far')
# Include immutable A5 installed and detachable in the editable scene as well as in the runtime manifest.
def load_model(path):
 before=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(path));return [o for o in bpy.data.objects if o not in before]
entryroot=empty('A5_Entry_Attachment',root,(0,-7.18,.91))
obs=load_model(A5/'foldleaf-entry.glb');[setattr(o,'parent',entryroot) for o in obs if o.parent is None]
leafnode=next(o for o in obs if o.name=='P01_RightLeaf')
obs=load_model(A5/'matrix-marker.glb');mark=next(o for o in obs if o.name=='MatrixResearchRoot');mark.parent=leafnode;mark.location=(-1.015,.018,2.91);mark['stable_id']='matrix-research.identity'
bpy.context.view_layer.update();expect=Vector((1.12,-7.294,3.82));assert (mark.matrix_world.translation-expect).length<.0002,mark.matrix_world.translation
for n,(o,st,delta,_ke) in list(groups.items())+[('A5_Entry_Attachment',(entryroot,4,(0,-2,1.5),False))]:
 if not st or n=='R_FanRotor':continue
 born=8+18*(st-1);pos=o.location.copy();o.location=pos+Vector(delta);o.scale=(.0001,)*3;o.keyframe_insert(data_path='location',frame=0);o.keyframe_insert(data_path='scale',frame=0);o.keyframe_insert(data_path='location',frame=born);o.keyframe_insert(data_path='scale',frame=born);o.scale=(1,1,1);o.keyframe_insert(data_path='scale',frame=born+1);o.location=pos;o.keyframe_insert(data_path='location',frame=born+16)
fan.rotation_euler.z=0;fan.keyframe_insert(data_path='rotation_euler',frame=1);fan.rotation_euler.z=math.tau;fan.keyframe_insert(data_path='rotation_euler',frame=145)
sc.frame_set(144);bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(out/'research-center.blend'),compress=True)
models=[{'id':'shell','src':'./research-center.glb','lod':'near'},{'id':'far-shell','src':'./research-center-far.glb','lod':'far'},{'id':'entry','src':'../../A5/generic/runtime/foldleaf-entry.glb','position':[0,.91,7.18],'lod':'near'},{'id':'plaque','src':'../../A5/generic/runtime/matrix-marker.glb','parent':'entry:P01_RightLeaf','position':[-1.015,2.91,-.018],'lod':'near'}]
for model in models: model['sha256']=sha((out/model['src']) if model['id'] in ('shell','far-shell') else A5/Path(model['src']).name)
parts=[]
for n,label in [('R00_Terrain','地块与市政铺装'),('R01_Plinth','基座、台阶与无障碍侧坡'),('R02_Structure','框架与支承'),('R03_Fold_West','西翼折板'),('R03_Fold_Nave','中厅折脊'),('R03_Fold_East','东翼折板'),('R04_Envelope','可替换墙体与立面'),('R04_Glazing','采光廊及侧窗'),('R05_Service','后部热交换及雨水设备'),('R05_Research_Array','输入阵列与乘积计算台'),('R06_Landscape','庭院与耐风植物'),('R06_Services_Online','控制台与照明')]:
 ob,st,delta,_=groups[n];ax,ay,az=delta
 for model,nodes,lod in [('shell',near,'near'),('far-shell',far,'far')]:
  if n in nodes:parts.append({'id':model+'.'+n,'label':label,'model':model,'node':n,'stage':min(5,st),'explode':[ax*.46,az*.46,-ay*.46],'lod':lod})
parts.extend([{'id':'A5_ENTRY','label':'原版入口/右窗总成','model':'entry','node':'$root','stage':4,'explode':[0,.4,1.8],'lod':'near'},{'id':'matrix-research.identity','label':'可拆卸 12 格矩阵观察牌','model':'plaque','node':'$root','stage':5,'explode':[0,.0,1.15],'lod':'near'}])
ent={'id':'math.matrix-multiplication.research-center','label':'矩阵乘法研究中心','kind':'research','models':models,'parts':parts,'anchors':{n:[x,z,-y] for n,(x,y,z) in anchors.items()},'cameras':{'overview':{'position':[24,21,32],'target':[0,5.4,0]},'back':{'position':[-22,17,-31],'target':[0,6,-1]},'near':{'position':[-.65,3.03,11.38],'target':[0,3.05,7.08],'meters':4.281578},'oblique':{'position':[5.05,3.49,11.63],'target':[7.02,3.54,7.41],'meters':4.60307},'window':{'position':[-7,4.1,11.4],'target':[-6.88,3.38,5.93]}},'loops':[{'model':'shell','node':'R_FanRotor','axis':[0,1,0],'radiansPerSecond':.54}],'identity':{'id':'math.matrix-multiplication.research-center','kind':'knowledge-building'},'a5Preset':'../../A5/generic/runtime/matrix-research-entry.json'}
obj={'schema':'a7.asset.v1','entries':[ent],'validatedSurfaceDistances':'Same A5 near camera reinstalled; A7 whole-scene distance must be ray-tested with final geometry.'}
(out/'manifest.json').write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n','utf8')
(out/'source-check.json').write_text(json.dumps({'source_objects':len(sc.objects),'a4_sha256':sha(A4/'model/foldleaf-v01.blend'),'a5_entry_sha256':sha(A5/'foldleaf-entry.glb'),'a5_marker_sha256':sha(A5/'matrix-marker.glb'),'sha256':{n:sha(out/n) for n in ['research-center.blend','research-center.glb','research-center-far.glb','manifest.json']},'marker_world_gltf_m':[1.12,3.82,7.294]},indent=2)+'\n','utf8')
print('A7_RESEARCH_COMPLETE',out)
