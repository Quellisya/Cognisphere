"""Clean export from packed foldleaf-entry-hi.blend; no dependency on A4/source maps/previous GLB. Apache-2.0."""
import bpy,math,sys,json,struct,base64,zlib,hashlib,argparse
from pathlib import Path
from mathutils import Vector,Matrix
ap=argparse.ArgumentParser();ap.add_argument('--out');ap.add_argument('--freeze-native',help='Save the authoring scene and a separate explicitly triangulated + UV-frozen candidate scene. Never edits source mesh data.')
args=ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
assert bool(args.out) != bool(args.freeze_native),'choose --out or --freeze-native; first freeze after authoring, then independently export'
out=Path(args.out).resolve() if args.out else None
if out:
    assert out.suffix.lower()=='.glb';out.parent.mkdir(parents=True,exist_ok=True)
source=bpy.context.scene;assert source.name=='A5_Foldleaf_Entrance_High' and source.get('asset_id')=='generic.foldleaf.library.entry','open native high .blend first'
allow=['A00_Masonry','A01_Soffit','P01_FixedFrame','P01_LeftLeaf','P01_RightLeaf','A02_Threshold','W01_FixedCassette','J01_ClevisJoint','A03_Plinth']
pivots={'P01_LeftLeaf':(-2.135,-.132,0),'P01_RightLeaf':(2.135,-.132,0),'W01_FixedCassette':(7.03,0,1.12),'J01_ClevisJoint':(3.642,-.391,1.218)}
assert all(bpy.data.collections.get(a) for a in allow)
assets=[ob for ob in source.objects if ob.type=='MESH' and ob.get('assembly') in allow]
assert len(assets)>160
packed={im.name:len(im.packed_file.data) for im in bpy.data.images if im.source=='FILE' and im.packed_file}
assert len(packed)>=18,packed
assert not any(im.source=='FILE' and im.filepath and not im.packed_file for im in bpy.data.images)
anchors=[ob for ob in source.objects if ob.type=='EMPTY' and ob.get('assembly')=='ANCHORS']
assert len(anchors)==8
sourcecams={k:source.objects['CAM_'+k] for k in ['front','oblique','assembly','threshold']}
dg=bpy.context.evaluated_depsgraph_get()
def facecount(obs,g):
    count=0
    for o in obs:
        a=o.evaluated_get(g);a.data.calc_loop_triangles();count+=len(a.data.loop_triangles)
    return count
def source_id():
    h=hashlib.sha256()
    def fmt(x):return struct.pack('<f',float(x))
    for o in sorted(assets,key=lambda o:o.name):
        h.update(o.name.encode());h.update(o['assembly'].encode())
        for row in o.matrix_world:
            for x in row:h.update(fmt(x))
        for v in o.data.vertices:
            for x in v.co:h.update(fmt(x))
        for poly in o.data.polygons:
            h.update(struct.pack('<II',poly.loop_total,poly.material_index))
            h.update(struct.pack('<'+'I'*len(poly.vertices),*poly.vertices))
        for uv in o.data.uv_layers.active.data:
            for x in uv.uv:h.update(fmt(x))
        for m in o.modifiers:
            h.update(m.name.encode()+m.type.encode());h.update(fmt(m.width) if m.type=='BEVEL' else b'');h.update(fmt(m.segments) if m.type=='BEVEL' else b'')
        for ma in o.data.materials:h.update(ma.name.encode())
    for im in sorted((ii for ii in bpy.data.images if ii.source=='FILE' and ii.packed_file),key=lambda i:i.name):
        h.update(im.name.encode());h.update(hashlib.sha256(im.packed_file.data).digest())
    for ma in sorted(set(m for ob in assets for m in ob.data.materials),key=lambda m:m.name):
        h.update(ma.name.encode())
        bs=ma.node_tree.nodes.get('Principled BSDF')
        for field in ['Base Color','Metallic','Roughness','Transmission Weight','IOR','Emission Color','Emission Strength']:
            inp=bs.inputs[field];x=inp.default_value
            for v in (list(x) if hasattr(x,'__len__') else [x]):h.update(fmt(v))
        for l in sorted((ln.from_node.name,ln.from_socket.identifier,ln.to_node.name,ln.to_socket.identifier) for ln in ma.node_tree.links):
            h.update(str(l).encode())
    return h.hexdigest()
sid=source_id()
if args.freeze_native:
    oldscene=bpy.data.scenes.get('A5_GLB_RUNTIME_ONLY')
    if oldscene:
        # Remove only our derivative, not linked shared data/materials, in memory before an explicit freeze-save.
        previous=list(oldscene.objects)
        assert oldscene.get('high_signature') and all(o.name not in source.objects for o in previous)
        bpy.data.scenes.remove(oldscene)
        for o in previous:
            if o.users==0:bpy.data.objects.remove(o)
        bpy.data.orphans_purge(do_recursive=True)
    hi=facecount(assets,dg)
    origmods=[(m,m.segments) for o in assets for m in o.modifiers if m.type=='BEVEL'];added=[]
    for o in assets:
        for mod in o.modifiers:
            if mod.type=='BEVEL':mod.segments=2 if mod.width>=.018 else 1
        # Preserve the source's explicit construction; exporter requires triangles for MikkTSpace.
        tri=o.modifiers.new('Candidate triangulation','TRIANGULATE');tri.quad_method='FIXED';tri.ngon_method='CLIP';added.append((o,tri))
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
    rscene=bpy.data.scenes.new('A5_GLB_RUNTIME_ONLY');rscene.unit_settings.system='METRIC'
    temp={a:[] for a in allow}
    # Enforce a usable metric UV Jacobian on bevels/caps where interpolation collapsed an island.
    def repair_degenerate_uv(me,pv):
        layer=me.uv_layers.active.data;fixed=0
        for face in me.polygons:
            ids=list(face.loop_indices); assert len(ids)==3
            a,b,c=[layer[j].uv.copy() for j in ids]
            vert=[me.vertices[me.loops[j].vertex_index].co+pv for j in ids]
            if abs((b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x))>1.e-11:continue
            if (vert[1]-vert[0]).cross(vert[2]-vert[0]).length<1.e-11:continue
            n=face.normal.copy().normalized()
            if abs(n.z)<.85:t=Vector((0,0,1)).cross(n).normalized()
            else:t=(Vector((1,0,0))-n*n.x).normalized()
            bt=n.cross(t).normalized()
            for j,v in zip(ids,vert):layer[j].uv=(v.dot(t),v.dot(bt))
            fixed+=1
        return fixed
    repaired=0
    for o in assets:
        grp=o['assembly'];pv=Vector(pivots.get(grp,(0,0,0)))
        me=bpy.data.meshes.new_from_object(o.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
        me.transform(Matrix.Translation(-pv)@o.matrix_world);me.update();repaired+=repair_degenerate_uv(me,pv)
        # Frozen low mesh trim grid; <= 0.0078125 px even on a 1024 texel axis. High UV unchanged.
        for item in me.uv_layers.active.data:
            u,v=item.uv;item.uv=(round(u*65536)/65536,round(v*65536)/65536)
        assert len(me.uv_layers)>0,o.name
        t=bpy.data.objects.new('_staging_'+o.name,me);rscene.collection.objects.link(t);temp[grp].append(t)
    bpy.context.window.scene=rscene
    def node(n,parent=None,local=(0,0,0)):
        o=bpy.data.objects.new(n,None);rscene.collection.objects.link(o);o.parent=parent;o.location=local;o.empty_display_size=.12;return o
    root=node('generic.foldleaf.library.entry');root['asset_id']=source['asset_id'];root['parent_template']=source['parent_template_id'];root['protocol']='0.1.0'
    outnodes=[]
    # Normalize frozen topology. Degenerate faces have no visible area but can contaminate Mikk tangent vertices.
    import bmesh
    removed=0;short_uv=0
    def area(vs):
        a,b,c=[[float(v[k]) for k in range(3)] for v in vs]
        l=[b[k]-a[k] for k in range(3)];u=[c[k]-a[k] for k in range(3)]
        return .5*math.sqrt(sum(t*t for t in (l[1]*u[2]-l[2]*u[1],l[2]*u[0]-l[0]*u[2],l[0]*u[1]-l[1]*u[0])))
    def clean_mesh(me):
        bm=bmesh.new();bm.from_mesh(me)
        bad=[f for f in bm.faces if area([v.co for v in f.verts])<=1.e-10]
        nbad=len(bad)
        if bad:bmesh.ops.delete(bm,geom=bad,context='FACES')
        bm.normal_update();bm.to_mesh(me);bm.free();me.update()
        layer=me.uv_layers.active.data;patched=0
        for f in me.polygons:
            ids=list(f.loop_indices);uv=[layer[j].uv.copy() for j in ids]
            v=[me.vertices[me.loops[j].vertex_index].co for j in ids]
            ux=uv[1]-uv[0];uy=uv[2]-uv[0]
            if abs(ux.x*uy.y-ux.y*uy.x)>1.e-12:continue
            # A sub-texel bevel: construct an oriented metric UV island, never a zero derivative.
            ia,ib=max([(0,1),(1,2),(2,0)],key=lambda q:(v[q[1]]-v[q[0]]).length_squared);ic=3-ia-ib
            long=(v[ib]-v[ia]);L=long.length;assert L>0
            e=long.normalized();span=area(v)*2/L;grid=65536.;base=uv[ia]
            xx=(v[ic]-v[ia]).dot(e);w=max(1,int(round(L*grid)))/grid;h=max(1,int(round(span*grid)))/grid
            layer[ids[ia]].uv=tuple(base);layer[ids[ib]].uv=(base.x+w,base.y);layer[ids[ic]].uv=(base.x+round(xx*grid)/grid,base.y+h);patched+=1
        return nbad,patched
    for g in allow:
        pv=tuple(pivots.get(g,(0,0,0)));parent=node(g,root,pv);parent['stable_id']=source['asset_id']+'.'+g;parent['pickable']=True
        bpy.ops.object.select_all(action='DESELECT')
        for o in temp[g]:o.select_set(True)
        ob=temp[g][0];bpy.context.view_layer.objects.active=ob
        if len(temp[g])>1:bpy.ops.object.join()
        ob.name=g+'.surface';ob.data.name=g+'.batched-mesh';ob.parent=parent;ob['assembly']=g;nbad,nuv=clean_mesh(ob.data);removed+=nbad;short_uv+=nuv;ob.data.normals_split_custom_set([tuple(c.vector) for c in ob.data.corner_normals]);ob.data.calc_tangents(uvmap='UVMap');outnodes.append(ob)
    for a in anchors:
        n=node(a.name+'__glb',root,a.location);n['anchor_id']=a.name;n['purpose']=a['purpose']
    bpy.context.view_layer.update();dr=bpy.context.evaluated_depsgraph_get();lo=facecount(outnodes,dr)
    assert lo<hi*.82 and lo>1000,(lo,hi)
    for o,m in added:o.modifiers.remove(m)
    for m,seg in origmods:m.segments=seg
    rscene['high_signature']=sid;rscene['high_triangles']=hi;rscene['candidate_triangles']=lo;rscene['uv_repair_count']=repaired;rscene['uv_grid']=65536;rscene['degenerate_faces_removed']=removed;rscene['near_collapse_uv_triangles_repaired']=short_uv
    rscene['info']='Independent editable candidate meshes; triangles, explicit split normals and metric UV float snapshots stored. Parent authoring source is intact.'
    bpy.context.window.scene=source;bpy.context.view_layer.update();assert source_id()==sid,'authoring scene must be unchanged after freezing'
    bpy.context.preferences.filepaths.save_version=0
    target=Path(args.freeze_native).resolve();target.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    print('FROZEN EDITABLE LOW SCENE',sid,hi,lo,'triangle count; '+str(target),flush=True)
else:
    rscene=bpy.data.scenes.get('A5_GLB_RUNTIME_ONLY');assert rscene and rscene.get('high_signature')==sid,'missing or stale derivative; regenerate --freeze-native from the updated high source'
    hi=rscene['high_triangles'];repaired=rscene['uv_repair_count']
    bpy.context.window.scene=rscene;bpy.context.view_layer.update();dr=bpy.context.evaluated_depsgraph_get()
    outnodes=[rscene.objects[g+'.surface'] for g in allow];lo=facecount(outnodes,dr)
    removed=rscene['degenerate_faces_removed'];short_uv=rscene['near_collapse_uv_triangles_repaired']
    assert lo==rscene['candidate_triangles'] and all(not o.modifiers and len(o.data.uv_layers)>0 for o in outnodes)
    viewstats={}
    for k,c in sourcecams.items():
        eye=c.matrix_world.translation.copy();direction=(c.matrix_world.to_quaternion()@Vector((0,0,-1))).normalized()
        hit,pt,normal,_,ob,_=rscene.ray_cast(dr,eye,direction,distance=120)
        assert hit,k
        dist=(pt-eye).length
        if k in ['front','oblique']:assert 3<=dist<=5 and ob.type=='MESH',(k,dist)
        viewstats[k]={'first_mesh':ob.name,'distance_m':round(dist,5),'hit_gltf_m':[pt.x,pt.z,-pt.y]}
    bpy.ops.object.select_all(action='SELECT')
    result=bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',use_selection=True,export_yup=True,export_apply=False,export_texcoords=True,export_normals=True,export_tangents=True,export_materials='EXPORT',export_extras=True,export_cameras=False,export_lights=False,export_animations=False,export_image_format='AUTO',export_optimize_animation_size=False)
    assert 'FINISHED' in result and out.is_file()
    data=out.read_bytes();magic,version,length=struct.unpack_from('<4sII',data,0);assert magic==b'glTF' and version==2 and length==len(data)
    sz,typ=struct.unpack_from('<I4s',data,12);js=json.loads(data[20:20+sz].decode('utf8'));assert typ==b'JSON'
    # Correct numerical tangent-frame singularities from exceptionally thin bevels in the exported float model.
    # Only TANGENT.xyz/w bytes can change. Position, topology, UV0, normal, material and every image are untouched.
    raw=bytearray(data);bo=20+sz+8
    def ac(index):
        ai=js['accessors'][index];bv=js['bufferViews'][ai['bufferView']];ncomp={'VEC2':2,'VEC3':3,'VEC4':4,'SCALAR':1}[ai['type']]
        fmt={5126:'f',5123:'H',5125:'I',5121:'B'}[ai['componentType']];size=struct.calcsize(fmt)*ncomp
        start=bo+bv.get('byteOffset',0)+ai.get('byteOffset',0);stride=bv.get('byteStride',size);f='<'+fmt*ncomp
        return ai['count'],f,start,stride
    def get(acdata,i):
        cnt,fmt,off,step=acdata;return struct.unpack_from(fmt,raw,off+i*step)
    def dot(a,b):return sum(x*y for x,y in zip(a,b))
    def sub(a,b):return tuple(x-y for x,y in zip(a,b))
    def mul(a,s):return tuple(x*s for x in a)
    def unit(v):
        l=math.sqrt(dot(v,v));return tuple(x/l for x in v) if l>1.e-15 else None
    def cr(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
    framefixed=0;basisfallback=0;framecount=0
    minarea=1e99;maxerr=0.;minuv=1.e99
    for m in js['meshes']:
        for prim in m['primitives']:
            attrs=prim['attributes'];pa=ac(attrs['POSITION']);uv=ac(attrs['TEXCOORD_0']);norm=ac(attrs['NORMAL']);ta=ac(attrs['TANGENT']);idx=ac(prim['indices'])
            hint={}
            for k in range(0,idx[0],3):
                ids=[get(idx,k+i)[0] for i in range(3)];P=[get(pa,i) for i in ids];U=[get(uv,i) for i in ids]
                L=sub(P[1],P[0]);R=sub(P[2],P[0]);area=.5*math.sqrt(dot(cr(L,R),cr(L,R)));minarea=min(area,minarea)
                u,v=sub(U[1],U[0]);x,y=sub(U[2],U[0]);det=u*y-v*x;minuv=min(minuv,abs(det))
                assert area>1.e-10 and abs(det)>1.e-13,(m['name'],'degenerate triangle or UV',area,det)
                tt=mul(sub(mul(L,y),mul(R,v)),1/det);bb=mul(sub(mul(R,u),mul(L,x)),1/det)
                for i in ids:
                    if area>hint.get(i,(-1,None,None))[0]:hint[i]=(area,tt,bb)
            for i in range(ta[0]):
                n=unit(get(norm,i));assert n is not None
                orig=get(ta,i);t=orig[:3];sign=orig[3];err=max(abs(math.sqrt(dot(t,t))-1),abs(dot(n,t)),abs(abs(sign)-1))
                if err>1.e-5:
                    t=unit(sub(t,mul(n,dot(n,t))))
                    if t is None:
                        _,vec,bb=hint.get(i,(-1,None,None))
                        if vec is not None:t=unit(sub(vec,mul(n,dot(n,vec))))
                        if t is None:
                            axis=min([(1.,0,0),(0,1.,0),(0,0,1.)],key=lambda a:abs(dot(n,a)));t=unit(sub(axis,mul(n,dot(n,axis))))
                        if bb is not None:sign=1. if dot(cr(n,t),bb)>=0 else -1.
                        basisfallback+=1
                    sign=1. if sign>=0 else -1.;struct.pack_into(ta[1],raw,ta[2]+i*ta[3],*t,sign);framefixed+=1
                vv=get(ta,i);err=max(abs(math.sqrt(dot(vv[:3],vv[:3]))-1),abs(dot(n,vv[:3])),abs(abs(vv[3])-1));maxerr=max(maxerr,err)
    assert maxerr<=1.e-5,maxerr
    data=bytes(raw);out.write_bytes(data)
    assert not js.get('cameras') and 'KHR_lights_punctual' not in js.get('extensionsUsed',[])
    assert all('uri' not in it and 'bufferView' in it for it in js.get('images',[]));assert all('uri' not in it for it in js['buffers'])
    nodes=js['nodes'];N={n['name']:n for n in nodes};assert 'generic.foldleaf.library.entry' in N and all(k+'.surface' in N for k in allow)
    assert set(a.name for a in anchors)=={n.get('extras',{}).get('anchor_id') for n in nodes if 'anchor_id' in n.get('extras',{})}
    assert all(('STUDIO' not in q and 'CAM_' not in q) for q in N),list(N)
    mats=js['materials'];summary={}
    for m in mats:
        P=m.get('pbrMetallicRoughness',{});dat={'baseColor':P.get('baseColorTexture',{}).get('index'),'normal':m.get('normalTexture',{}).get('index'),'ORM':P.get('metallicRoughnessTexture',{}).get('index'),'AO':m.get('occlusionTexture',{}).get('index'),'extensions':list(m.get('extensions',{}))}
        if m['name'].startswith(('M03','M05','M06','M07','M09','G11')):
            assert None not in [dat[x] for x in ['baseColor','normal','ORM','AO']] and dat['ORM']==dat['AO'],(m['name'],dat)
        summary[m['name']]=dat
    prims=[p for m in js['meshes'] for p in m['primitives']]
    assert all('TEXCOORD_0' in p['attributes'] and 'POSITION' in p['attributes'] and 'NORMAL' in p['attributes'] for p in prims)
    assert all('TANGENT' in p['attributes'] for p in prims if 'normalTexture' in mats[p['material']]),[(mats[p['material']]['name'],list(p['attributes'])) for p in prims if 'normalTexture' in mats[p['material']] and 'TANGENT' not in p['attributes']]
    tris=sum(js['accessors'][p['indices']]['count']//3 for p in prims);assert tris==lo,(tris,lo)
    audit={'result':'PASS','protocol':'0.1.0','native_packed_images':len(packed),'source_select':'explicit 9-collection whitelist; no studio, lamp, camera or unrelated mesh exported','native_parts':len(assets),'frozen_runtime_scene':rscene.name,'high_revision_signature':sid,'UV_grid_per_unit':65536,'max_runtime_uv_quantization_error_texels_at_1024':.0078125,'degenerate_uv_triangles_repaired':repaired,'zero_area_faces_removed_in_native_runtime_mesh':removed,'GLB_tangent_frames_reconditioned':framefixed,'GLB_tangent_degenerate_fallbacks':basisfallback,'GLB_max_tangent_frame_error':maxerr,'GLB_min_true_triangle_area_m2':minarea,'GLB_min_abs_determinant_UV':minuv,'post_snap_tiny_uv_reprojected':short_uv,'native_evaluated_triangles':hi,'candidate_triangles':tris,'fraction_of_hi':round(tris/hi,4),'candidate_scene_nodes':len(nodes),'candidate_mesh_batches':len(js['meshes']),'primitives_by_material':len(prims),'UV0_primitives':sum('TEXCOORD_0' in p['attributes'] for p in prims),'tangent_primitives':sum('TANGENT' in p['attributes'] for p in prims),'embedded_images':len(js['images']),'external_uri_count':0,'embedded_material_usage':summary,'anchors':len(anchors),'runtime_ray_checks':viewstats,'runtime_source_blend_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),'glb_size_bytes':len(data),'glb_sha256':hashlib.sha256(data).hexdigest(),'tool':'Blender '+bpy.app.version_string}
    (out.parent/'export-audit.json').write_text(json.dumps(audit,indent=2)+'\n','utf8')
    print('ENTRY GLB VALIDATED',len(data),tris,'/',hi,'triangles;',len(prims),'primitives;',len(js['images']),'embedded textures;',viewstats,flush=True)

