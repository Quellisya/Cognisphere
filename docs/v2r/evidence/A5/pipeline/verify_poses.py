"""Check the four author-specified comparison rays on real GLB geometry (metres).
This is independent of source ray_cast and browser ray casting. The actual WebGL
screenshots and image-based validation remain separate from this CPU check.
"""
from pathlib import Path
from hashlib import sha256
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import json,argparse
import numpy as np
from first_surface import hit
BASE=Path(__file__).resolve().parents[1]
def audit():
    rows=[]
    for key,glb,contract in [('ring','landmark/landmark-junction.glb','landmark/cameras.json'),('entry','generic/runtime/foldleaf-entry.glb','generic/runtime/entry-contract.json')]:
        g=BASE/glb;c=BASE/contract;ds=json.loads(c.read_text(encoding='utf8'))
        for name in ('front','oblique'):
            if key=='ring':
                q=next(q for q in ds['presets'] if q['id']=='v08-'+name);eye,tar,up=q['camera'],q['target'],q['up'];dist=q['surfaceDistanceM'];vfov=q['fovYDegrees'];res=[q['width'],q['height']];exp=q['expectedRuntimeNode'];sh=q['highHitNode']
            else:
                q=ds['views'][name];eye,tar,up=q['gltf']['eye'],q['gltf']['target'],q['gltf']['up'];dist=q['centre_hit']['distance_m'];vfov=q['vfov_deg'];res=q['pixels'];exp=None;sh=q['centre_hit']['mesh']
            v=hit(g,eye,tar);delta=abs(v['distanceM']-dist)
            # V08 is a 1 m contact checkpoint. V07 specifies both sources must be within 3..5 m,
            # not that a real-time bevel has exactly the high-resolution radius. Report the
            # actual signed discrepancy, enforce matching physical modules; never move the camera.
            assert (abs(v['distanceM']-1)<.005 if key=='ring' else 3<=v['distanceM']<=5),v
            if exp:assert v['node']==exp,(exp,v)
            if key=='ring':assert delta<.001,(key,name,delta)
            else:
                assert 3<=dist<=5 and v['node'].split('.')[0]==q['centre_hit']['assembly'],(key,name,v,dist)
            forward=np.array(tar)-np.array(eye);u=np.asarray(up);assert abs(float(np.dot(forward/np.linalg.norm(forward),u)))<.002 and abs(np.linalg.norm(u)-1)<.002
            rows.append({'family':key,'view':name,'runtimeFile':glb,'runtimeSha256':sha256(g.read_bytes()).hexdigest(),'poseFile':contract,'poseFileSha256':sha256(c.read_bytes()).hexdigest(),'cameraGLTFm':eye,'aimGLTFm':tar,'upGLTF':up,'verticalFovDeg':vfov,'sourcePixels':res,'sourceHitNode':sh,'sourceFirstHitM':dist,'cpuDecodedGLBFirstHit':v,'absoluteDifferenceM':delta,'runtimeMinusSourceM':v['distanceM']-dist})
    return rows
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path);arg=ap.parse_args();rows=audit()
    if arg.out:arg.out.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('\n'.join(f"{x['family']}/{x['view']}: {x['cpuDecodedGLBFirstHit']['distanceM']:.6f} m; difference vs source {x['absoluteDifferenceM']*1000:.4f} mm; {x['cpuDecodedGLBFirstHit']['node']}" for x in rows))
