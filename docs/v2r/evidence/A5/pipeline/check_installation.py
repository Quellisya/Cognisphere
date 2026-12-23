"""Validate the authored matrix research-center instance against two decoded GLBs.
Optional --blender: re-export the plaque from only the separate native + exporter.
Does not substitute for the browser that actually instantiates, selects and captions it.
"""
from __future__ import annotations
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import argparse,os,json,subprocess,shutil
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='2'
import numpy as np
from inspect_glb import read_glb,matrix,inspect
BASE=Path(__file__).resolve().parents[1]
def sha(p):return sha256(p.read_bytes()).hexdigest()
def transforms(doc):
    nodes=doc['nodes'];world={}
    def visit(i,parent):
        n=nodes[i];wm=parent@matrix(n);key=n.get('name',str(i));assert key not in world;world[key]=(wm,n)
        for k in n.get('children',[]):visit(k,wm)
    for i in doc['scenes'][doc.get('scene',0)]['nodes']:visit(i,np.eye(4))
    return world
def check(bl=None):
    root=BASE/'generic/runtime';preset=root/'matrix-research-entry.json';d=json.loads(preset.read_text(encoding='utf8'))
    assert d['instance_id']=='math.matrix-multiplication.research-center.entry' and d['template']['asset_id']=='generic.foldleaf.library.entry' and len(d['attachments'])==1
    a=d['attachments'][0];templ=root/d['template']['uri'];marker=root/a['uri'];source=(root/a['native']).resolve()
    assert source.is_relative_to(BASE) and marker.is_relative_to(BASE) and a['sha256']==sha(marker)
    tw=transforms(read_glb(templ.read_bytes())[0]);mw=transforms(read_glb(marker.read_bytes())[0]);mount=np.eye(4)
    mount=matrix({'translation':a['translation_gltf_m'],'rotation':a['quaternion_gltf'],'scale':a['scale']})
    P=tw[a['parent_node']][0];loc=P@mount@mw[a['root_node']][0];assert np.max(abs(loc[:3,3]-a['world_origin_gltf_m']))<1e-4
    assert a['parent_node'] in tw and a['root_node'] in mw
    assert all(x in mw and 'mesh'in mw[x][1] for x in a['visible_members']);cells=sum(k.startswith('MatrixCell.') and 'mesh'in n for k,(w,n) in mw.items());assert cells==12
    spec=inspect(marker);assert spec['materialsDefined'] and not spec['images']
    ret={'instanceId':d['instance_id'],'geometryTemplateId':d['template']['asset_id'],'preset':preset.relative_to(BASE).as_posix(),'presetSha256':sha(preset),'source':source.relative_to(BASE).as_posix(),'sourceSha256':sha(source),'runtime':marker.relative_to(BASE).as_posix(),'runtimeSha256':sha(marker),'runtimeBytes':spec['bytes'],'triangles':spec['drawnInstanceTriangles'],'materials':spec['materialsDefined'],'textureCount':len(spec['images']),'template':templ.relative_to(BASE).as_posix(),'templateSha256':sha(templ),'socketId':a['socket_id'],'templateParentNode':a['parent_node'],'attachmentRootNode':a['root_node'],'composedMarkerOriginGLTFm':loc[:3,3].tolist(),'raisedMatrixCellCount':int(cells),'visibleMemberNames':a['visible_members'],'meaning':'an installed original A × B = C plaque; distinct from the reusable entry template; not a complete city/building nor knowledge evidence'}
    if bl:
        with TemporaryDirectory(prefix='cognisphere-a5-marker-') as tmp:
            base=Path(tmp);copy=base/source.name;ex=base/'export_marker.py';dst=base/'new'/'matrix-marker.glb';dst.parent.mkdir();(base/'config').mkdir()
            shutil.copyfile(source,copy);shutil.copyfile(Path(__file__).with_name('export_marker.py'),ex);env={**os.environ,'BLENDER_USER_CONFIG':str(base/'config'),'BLENDER_USER_RESOURCES':str(base/'config'),'PYTHONDONTWRITEBYTECODE':'1'}
            cm=[str(bl),'--background','--threads','2','--offline-mode','--disable-autoexec','--factory-startup',str(copy),'--python-exit-code','9','-P',str(ex),'--',str(dst)]
            proc=subprocess.run(cm,cwd=base,env=env,capture_output=True,timeout=180)
            if proc.returncode:raise RuntimeError(proc.stdout.decode(errors='replace')[-3000:]+proc.stderr.decode(errors='replace')[-2000:])
            rr=inspect(dst);ret['cleanFromNative']={'rawByteIdentical':spec['sha256']==rr['sha256'],'decodedContentsIdentical':spec['decodedSceneSha256']==rr['decodedSceneSha256'],'rebuiltSha256':rr['sha256'],'sourceDecodedSceneSha256':spec['decodedSceneSha256'],'rebuiltDecodedSceneSha256':rr['decodedSceneSha256']}
    return ret
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--blender',type=Path);ap.add_argument('--out',type=Path);args=ap.parse_args();r=check(args.blender)
    if args.out:args.out.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(r,ensure_ascii=False,indent=2))
