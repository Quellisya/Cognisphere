"""Detachable, project-original matrix multiplication research-center entrance marker. Apache-2.0."""
import bpy, math, json, hashlib, struct
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;sc.name='matrix_research_identity_authoring';sc.unit_settings.system='METRIC'
coll=bpy.data.collections.new('MATRIX_identity');sc.collection.children.link(coll)
def lin(x):return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def mat(n,c,m,r):
    a=tuple(lin(int(c[i:i+2],16)/255) for i in (0,2,4))+(1,);mt=bpy.data.materials.new(n);mt.use_nodes=True;bs=mt.node_tree.nodes.get('Principled BSDF')
    mt.diffuse_color=a;bs.inputs['Base Color'].default_value=a;bs.inputs['Metallic'].default_value=m;bs.inputs['Roughness'].default_value=r;return mt
slate=mat('Matrix.BlackenedCeramic','2A3B42',.11,.57);bronze=mat('Matrix.AgedBronze','A47B52',.72,.38);steel=mat('Matrix.CutMetal','A4AEAA',.72,.39);pale=mat('Matrix.PaleEnamel','BDCEC5',.05,.38);jade=mat('Matrix.JadeEnamel','6B9692',.09,.38)
root=bpy.data.objects.new('MatrixResearchRoot',None);coll.objects.link(root);root['stable_id']='math.matrix-multiplication.research-center.identity';root['scope']='detachable identity only; no automatic knowledge or reward'
def make(n,xy,y0,y1,m,bev=.004):
    # CCW planar profile in XZ. Local Y negative is the front.
    vs=[(x,y,z) for y in (y0,y1) for x,z in xy];nc=len(xy)
    fs=[tuple(range(nc)),tuple(reversed(range(nc,2*nc)))]+[(i,i+nc,(i+1)%nc+nc,(i+1)%nc) for i in range(nc)]
    me=bpy.data.meshes.new(n);me.from_pydata(vs,[],fs);me.update();o=bpy.data.objects.new(n,me);coll.objects.link(o);o.parent=root;me.materials.append(m);o['assembly_member']=n
    layer=me.uv_layers.new(name='UVMap')
    for f in me.polygons:
        face=f.normal;ax=max(range(3),key=lambda j:abs(face[j]))
        for j in f.loop_indices:
            x,y,z=vs[me.loops[j].vertex_index];layer.data[j].uv=((x,z) if ax==1 else (y,z) if ax==0 else (x,y))
    if bev:
        b=o.modifiers.new('Small rolled edge','BEVEL');b.width=bev;b.segments=3;b.limit_method='ANGLE';b.harden_normals=True
    tri=o.modifiers.new('Game triangles','TRIANGULATE');return o
def rect(n,x,z,w,h,y0,y1,m,b=.003,c=.0):
    l=x-w/2;r=x+w/2;u=z+h/2;d=z-h/2
    profile=[(l,d),(r,d),(r,u),(l,u)] if not c else [(l,d+c),(l+c,d),(r-c,d),(r,d+c),(r,u-c),(r-c,u),(l+c,u),(l,u-c)]
    return make(n,profile,y0,y1,m,b)
def slant(n,x1,z1,x2,z2,w,ma):
    vx=x2-x1;vz=z2-z1;le=math.hypot(vx,vz);nx=-vz*w/(2*le);nz=vx*w/(2*le)
    return make(n,[(x1+nx,z1+nz),(x1-nx,z1-nz),(x2-nx,z2-nz),(x2+nx,z2+nz)],-.076,-.061,ma,.0011)
def roundel(n,x,z,r0,sides,y0,y1,ma):return make(n,[(x+r0*math.cos(i*math.tau/sides),z+r0*math.sin(i*math.tau/sides)) for i in range(sides)],y0,y1,ma,.0009)
# Two collars physically wrap the existing leaf upper horizontal retainer, z v world=3.07.
for k in (-1,1):
    x=k*.37;rect('CarrierEar.'+str(k),x,.100,.075,.191,-.021,.017,steel,.003)
    rect('RailContactPacker.'+str(k),x,.153,.075,.066,.013,.040,slate,.003)
    roundel('RailClampScrew.'+str(k),x,.158,.016,12,-.026,-.018,bronze)
rect('MatrixObservationPlate',0,-.047,.960,.345,-.056,.0,slate,.005,.028)
rect('MatrixThinOuterLip',0,-.047,.919,.309,-.062,-.053,bronze,.002,.013)
rect('MatrixEnamelBed',0,-.047,.895,.282,-.066,-.060,slate,.002,.008)
for pos,label in [(-.295,'A'),(0,'B'),(.295,'C')]:
    for side in [-1,1]:
        xx=pos+side*.111;rect('BracketSpine.'+label+str(side),xx,-.047,.013,.181,-.077,-.065,pale,.001)
        for sz in [-1,1]:
            rect('BracketReturn.'+label+str(side)+str(sz),xx-side*.013,-.047+sz*.084,.034,.012,-.077,-.065,pale,.001)
    for rr in range(2):
        for cc in range(2):
            x=pos+(cc-.5)*.076;z=-.047+(.5-rr)*.070
            m=(bronze if label=='C' else jade) if (rr+cc)%2==0 else pale
            rect('MatrixCell.'+label+'.'+str(rr)+str(cc),x,z,.051,.041,-.081,-.065,m,.002,.005)
for sgn in (-1,1):slant('ProductCross.'+str(sgn),-.169,-.047-sgn*.019,-.13,-.047+sgn*.019,.009,bronze)
for i in [-1,1]:rect('EqualsBar.'+str(i),.148,-.047+i*.012,.041,.009,-.076,-.065,bronze,.001)
for xx in [-.444,.444]:
    for zz in [-.160,.066]:roundel('FaceRivet',xx,zz,.010,10,-.069,-.059,steel)
root['installation']='P01_RightLeaf (same pivot as DOOR_R_Pivot); twins clip to upper captive retainer, not a pasted screen label'
bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(R/'model/matrix-marker.blend'),compress=True)
for obj in list(sc.objects):obj.select_set(True)
dst=R/'runtime/matrix-marker.glb'
bpy.ops.export_scene.gltf(filepath=str(dst),use_selection=True,export_format='GLB',export_yup=True,export_apply=True,export_texcoords=False,export_extras=True,export_materials='EXPORT',export_cameras=False,export_lights=False,export_animations=False)
raw=dst.read_bytes();sz=struct.unpack_from('<I',raw,12)[0];g=json.loads(raw[20:20+sz])
assert sum(n.get('name','').startswith('MatrixCell.') and 'mesh' in n for n in g['nodes'])==12 and any(n.get('name')=='MatrixObservationPlate' and 'mesh' in n for n in g['nodes'])
preset={'protocol':'0.1.0','instance_id':'math.matrix-multiplication.research-center.entry','subject':'矩阵乘法研究中心','template':{'asset_id':'generic.foldleaf.library.entry','uri':'foldleaf-entry.glb'},'attachments':[{'id':'matrix-research.identity','uri':'matrix-marker.glb','native':'../model/matrix-marker.blend','root_node':'MatrixResearchRoot','parent_node':'P01_RightLeaf','socket_id':'DOOR_R_Pivot','translation_gltf_m':[-1.015,2.91,-.018],'quaternion_gltf':[0,0,0,1],'scale':[1,1,1],'world_origin_gltf_m':[1.12,2.91,.114],'blender_world_m':[1.12,-.114,2.91],'visible_members':['MatrixObservationPlate','MatrixCell.A.00','MatrixCell.B.00','MatrixCell.C.00'],'meaning':'Two factor matrices, product cross and equals leading to the bronze result matrix. All are detachable 3-D relief pieces; 2 mounts fix to the existing upper leaf retainer.','sha256':hashlib.sha256(raw).hexdigest()}],'width_m':.960,'face_height_m':.345,'shell_semantics':'Reusable ordinary knowledge entrance, not E17, not a complete research building, not a UI overlay or new evidence of learning.'}
(R/'runtime/matrix-research-entry.json').write_text(json.dumps(preset,ensure_ascii=False,indent=2)+'\n','utf8')
print('RESEARCH IDENTITY READY',len(raw),preset['attachments'][0]['sha256'],len(g['nodes']),flush=True)

