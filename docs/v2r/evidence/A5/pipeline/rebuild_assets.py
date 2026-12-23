"""A5 independent clean re-export from the submitted, packed .blend + ONE exporter.
Py 3 / NumPy / Pillow, Blender 5.3.1. No need to checkout or overwrite other branches.
"""
from __future__ import annotations
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
from PIL import Image
import argparse, json, os, shutil, subprocess, sys
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='2'
from inspect_glb import inspect
from uv_equivalence import attempt as compare_uv_only
BASE=Path(__file__).resolve().parents[1]
RECIPES={
    'ring':{'id':'landmark.ai.core.ring-bay','parent':'landmark.ai.core','source':'landmark/meridian-junction-high.blend','exporter':'landmark/export_runtime.py','published':'landmark/landmark-junction.glb','include':r'/A5_LANDMARK_HIGH$','cameras':'landmark/cameras.json','connectors':'landmark/modules.json'},
    'entry':{'id':'generic.foldleaf.library.entry','parent':'generic.foldleaf.library','source':'generic/model/foldleaf-entry-hi.blend','exporter':'generic/source/export_entry.py','published':'generic/runtime/foldleaf-entry.glb','include':r'/(A00_Masonry|A01_Soffit|P01_FixedFrame|P01_LeftLeaf|P01_RightLeaf|A02_Threshold|W01_FixedCassette|J01_ClevisJoint|A03_Plinth)$','cameras':'generic/runtime/entry-contract.json','connectors':'generic/runtime/entry-contract.json'}}
def sha(p):return sha256(p.read_bytes()).hexdigest()
def field(s,*k):return {a:s[a] for a in k}
def run(args,env,cwd):
    p=subprocess.run([str(x) for x in args],env=env,cwd=cwd,capture_output=True,timeout=600)
    st=(p.stdout+p.stderr).decode('utf-8',errors='replace')
    if p.returncode:raise RuntimeError(st[-7000:])
    return st
def refs(x,ims):
    results={};fhash=sha(x)
    with Image.open(x) as im:
        im.load();pix=sha256(im.convert('RGBA').tobytes()).hexdigest()
    for q in ims:
        if q['sha256']==fhash or q['decodedRgbaSha256']==pix:results[q['name']]=(q['sha256']==fhash)
    return results
def proof(k,r,bl):
    src,ex,release=[BASE/r[key] for key in ('source','exporter','published')]
    with TemporaryDirectory(prefix=f'cognisphere-A5-{k}-clean-') as temp:
        temp=Path(temp); inp=temp/'input';out=temp/'empty-output';user=temp/'fresh-profile';inp.mkdir();out.mkdir();user.mkdir()
        hi=inp/src.name;eo=inp/ex.name;shutil.copyfile(src,hi);shutil.copyfile(ex,eo)
        assert len(list(inp.glob('*')))==2 and not list(out.glob('*'))
        cfg=temp/'new-config'; cfg.mkdir()
        env={**os.environ,'BLENDER_USER_RESOURCES':str(user),'BLENDER_USER_CONFIG':str(cfg),'PYTHONDONTWRITEBYTECODE':'1'}
        head=[bl,'--background','--threads','2','--offline-mode','--disable-autoexec','--factory-startup',hi,'--python-exit-code','9','--python']
        outglb=out/release.name;run([*head,eo,'--','--out',outglb],env,inp);assert outglb.is_file()
        proofsrc=out/'high-audit.json';run([*head,Path(__file__).with_name('inspect_blend.py'),'--','--include',r['include'],'--out',proofsrc],env,inp)
        source=json.loads(proofsrc.read_text(encoding='utf-8'));assert source['blender'].startswith('5.3.1')
        assert source['meshInstancesInSelection']>0 and source['evaluatedTriangleCount']>0,source['statsPerCollectionMayOverlap']
        missing=[im['name'] for im in source['images'] if im['source'] in ('FILE','SEQUENCE','MOVIE','TILED') and not im['packed']]
        assert not missing and not source['linkedLibraries'],('source package not self-contained',missing,source['linkedLibraries'])
        a=inspect(release);b=inspect(outglb);matchbytes=a['sha256']==b['sha256'];matchscene=a['decodedSceneSha256']==b['decodedSceneSha256']
        uvcheck=None if matchscene else compare_uv_only(release,outglb,max((max(im['size']) for im in a['images']),default=1))
        assert matchscene or uvcheck['equivalent'],('decoded rebuilt asset differs',a['sha256'],b['sha256'],uvcheck)
        originalmaps=sorted([*(BASE/'materials/maps').glob('*.png'),*(BASE/'materials/variants').glob('*.png'),*(BASE/'generic/textures').glob('*.png')])
        matches={i['name']:[] for i in a['images']}
        for p in originalmaps:
            for im,by in refs(p,a['images']).items():matches[im].append({'projectOriginal':p.relative_to(BASE).as_posix(),'proof':'identical compressed bytes' if by else 'identical decoded RGBA'})
        imout=[]
        for j in a['images']:
            imout.append({**j,'originalPixelMatches':matches[j['name']]})
        return {'id':r['id'],'semanticVersion':'0.1.0','parentId':r['parent'],'source':{'file':r['source'],'sha256':sha(src),'bytes':src.stat().st_size,'exporter':r['exporter'],'exporterSha256':sha(ex),'selection':r['include'],**field(source,'blender','units','meshInstancesInSelection','distinctRawMeshDatablocks','rawTriangleCount','evaluatedTriangleCount','rawVertexCount','evaluatedVertexCount','nonDestructiveModifiers','meshBoundsBlenderM','images','linkedLibraries')},
        'runtime':{'file':r['published'],**field(a,'bytes','sha256','decodedSceneSha256','generator','glTFVersion','extensionsUsed','activeNodes','meshInstances','uniqueMeshCount','primitivesUniqueMeshSum','uniqueMeshTriangles','drawnInstanceTriangles','drawnVertexAttributeRows','activeMeshBoundsGLTFm','materialsDefined','materialsBoundByGeometry','materials','semanticEmptyNodes','animations'),'embeddedImages':imout},
        'interface':{'connectors':r['connectors'],'pose':r['cameras'],'coordinates':'Blender (x,y,z) -> glTF (x,z,-y); metres; active world transforms retained'},
        'newProcess':{'filesBeforeExport':sorted([hi.name,eo.name]),'existingOutputs':0,'factoryStartup':True,'blenderThreads':2,'automaticBlendScripts':False,'blenderOfflineMode':True,'freshUserProfile':True,'externalProcessFirewall':'not claimed','comparison':'raw bytes; canonical decoded accessors, active data, image RGBA, materials, node layout and transforms','rebuiltSha256':b['sha256'],'rebuiltDecodedSceneSha256':b['decodedSceneSha256'],'rawByteIdentical':matchbytes,'decodedSceneIdentical':matchscene,'float32UVOnlyEquivalenceIfNeeded':uvcheck},
        'origin':'project-original procedural geometry and maps; no commercial model, photograph, CAD, font, recording or third-party texture in this asset'}
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--blender',required=True,type=Path);ap.add_argument('--only',choices=list(RECIPES));ap.add_argument('--out',type=Path)
    a=ap.parse_args();bl=a.blender.resolve();data={'baseline':'974bdc1d03133f17378ab19717e7edb1be18a091','schema':'cognisphere.a5.asset-manifest/1','rights':'See repository LICENSE and A5/origin-and-rights.md. Tool licenses are separate from the original sample assets.','samples':[]}
    for k,r in RECIPES.items():
        if not a.only or a.only==k:
            out=proof(k,r,bl);data['samples'].append(out)
            print(f"{r['id']}: clean raw = {out['newProcess']['rawByteIdentical']}, decoded scene = {out['newProcess']['decodedSceneIdentical']}, triangles = {out['runtime']['drawnInstanceTriangles']}")
    if a.out:a.out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
