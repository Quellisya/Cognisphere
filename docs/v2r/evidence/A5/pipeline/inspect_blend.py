"""Read an A5 .blend in a fresh Blender process, without saving it.

blender --background --factory-startup asset.blend --python-exit-code 2 --python inspect_blend.py -- --out result.json
--include/--exclude match full collection paths to distinguish high sample geometry from a studio.
"""
import argparse, json, re, sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
import bpy
import numpy as np

def vec(a):return [round(float(x),6) for x in a]
argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path);ap.add_argument('--include',default='.');ap.add_argument('--exclude',default='(?!)');args=ap.parse_args(argv)
sc=bpy.context.scene;dg=bpy.context.evaluated_depsgraph_get();paths={}
def walk(c,prefix):
    p=f'{prefix}/{c.name}'
    for o in c.objects:paths.setdefault(o.name,[]).append(p)
    for cc in c.children:walk(cc,p)
walk(sc.collection,'')
inc=re.compile(args.include,re.I);exc=re.compile(args.exclude,re.I)
stats={};rows=[];rawtri=evaltri=rawvert=evalvert=0;allmin=np.full(3,np.inf);allmax=np.full(3,-np.inf);mods=Counter()
for o in sorted(sc.objects,key=lambda x:x.name):
    if o.type!='MESH':continue
    gr=sorted(paths.get(o.name,[]))
    if not any(inc.search(p) and not exc.search(p) for p in gr):continue
    inmesh=o.data;inmesh.calc_loop_triangles()
    oe=o.evaluated_get(dg);mesh=oe.to_mesh()
    try:
        mesh.calc_loop_triangles();tv=len(mesh.loop_triangles);nv=len(mesh.vertices);rv=len(inmesh.vertices);rt=len(inmesh.loop_triangles)
        rawvert+=rv;evalvert+=nv;rawtri+=rt;evaltri+=tv
        if nv:
            co=np.empty(nv*3,dtype=np.float32);mesh.vertices.foreach_get('co',co)
            mat=np.array(oe.matrix_world,dtype=np.float64);xyz=co.reshape(-1,3)@mat[:3,:3].T+mat[:3,3]
            assert np.isfinite(xyz).all(),o.name
            allmin=np.minimum(allmin,xyz.min(axis=0));allmax=np.maximum(allmax,xyz.max(axis=0))
        for mod in o.modifiers:mods[mod.type]+=1
        rows.append({'object':o.name,'sourceMesh':inmesh.name,'collections':gr,'rawVertexCount':rv,'evaluatedVertexCount':nv,'rawTriangulated':rt,'evaluatedTriangulated':tv,'modifiers':[m.type for m in o.modifiers]})
        for p in gr:
            ct=stats.setdefault(p,{'meshes':0,'rawTriangles':0,'evaluatedTriangles':0});ct['meshes']+=1;ct['rawTriangles']+=rt;ct['evaluatedTriangles']+=tv
    finally:oe.to_mesh_clear()
images=[]
for im in bpy.data.images:
    if im.type in ('RENDER_RESULT','COMPOSITING'):continue
    packed=bool(im.packed_file or im.packed_files)
    # Do not republish the workstation's home directory. Record relative paths for portability.
    original=im.filepath or ''; declared=original if original.startswith('//') or not original else Path(original).name
    exists=Path(bpy.path.abspath(original)).is_file() if original else False
    images.append({'name':im.name,'source':im.source,'declared':declared,'declaresAbsolutePath':bool(original and not original.startswith('//') and Path(original).is_absolute()),'packed':packed,'packedBytesSHA256':(sha256(im.packed_file.data).hexdigest() if im.packed_file else None),'accessibleAtSource':exists,'colorspace':im.colorspace_settings.name,'size':list(im.size)})
lights=[o.name for o in sc.objects if o.type=='LIGHT'];cams=[o.name for o in sc.objects if o.type=='CAMERA']
d={'source':Path(bpy.data.filepath).name,'blender':bpy.app.version_string,'units':{'system':sc.unit_settings.system,'scaleLength':sc.unit_settings.scale_length},'scene':sc.name,
   'collectionFilters':[args.include,args.exclude],'meshInstancesInSelection':len(rows),'distinctRawMeshDatablocks':len(set(o['sourceMesh'] for o in rows)),'rawTriangleCount':rawtri,'evaluatedTriangleCount':evaltri,'rawVertexCount':rawvert,'evaluatedVertexCount':evalvert,'nonDestructiveModifiers':dict(mods),'statsPerCollectionMayOverlap':stats,
   'meshBoundsBlenderM':({'min':vec(allmin),'max':vec(allmax)} if len(rows) else None),'materialDatablocks':len(bpy.data.materials),'images':images,'linkedLibraries':[Path(l.filepath).name for l in bpy.data.libraries],'actions':[a.name for a in bpy.data.actions],'studioLights':lights,'cameras':cams,'objects':rows}
out=json.dumps(d,indent=2,ensure_ascii=False)
if args.out:args.out.write_text(out+'\n',encoding='utf-8')
else:print(out)
