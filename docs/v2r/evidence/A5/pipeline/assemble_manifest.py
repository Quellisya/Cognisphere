"""Assemble A5's integrated first-party asset index from frozen tested artifacts.
This program verifies hashes before copying facts. Never hashes its own manifest.
"""
from pathlib import Path
from hashlib import sha256
import json,argparse
BASE=Path(__file__).resolve().parents[1];REPO=BASE.parents[3]
def sha(p):return sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads((BASE/p).read_text(encoding='utf8'))
def doc(p,role,license_):
    f=BASE/p;assert f.is_file() and f.stat().st_size
    return {'file':p,'bytes':f.stat().st_size,'sha256':sha(f),'role':role,'originAndLicense':license_}
def main():
    ds=[read('pipeline/'+f+'-run.json') for f in ('ring','entry')];assert all(d['baseline']==ds[0]['baseline'] for d in ds)
    samples=[]
    for data in ds:
        x=data['samples'][0];s=x['source'];r=x['runtime'];rc=x['newProcess']
        assert s['sha256']==sha(BASE/s['file']) and r['sha256']==sha(BASE/r['file']) and s['exporterSha256']==sha(BASE/s['exporter'])
        assert rc['rawByteIdentical'] and rc['decodedSceneIdentical'] and rc['blenderThreads']==2
        assert all(im['originalPixelMatches'] for im in r['embeddedImages'])
        x['highGeometryAccounting']='raw triangulated, then evaluated non-destructive modifiers; only the declared high collections, no studio, camera, or runtime clone'
        x['glbGeometryAccounting']='unique geometry and active-scene triangle instances; not a frame-time or a product budget'
        samples.append(x)
    t=read('pipeline/installation-run.json');assert t['cleanFromNative']['rawByteIdentical'] and t['cleanFromNative']['decodedContentsIdentical']
    assert all(t[h]==sha(BASE/t[p]) for p,h in [('template','templateSha256'),('source','sourceSha256'),('runtime','runtimeSha256'),('preset','presetSha256')])
    tex=read('pipeline/texture-rebuild.json');sumfiles=sum(q['countByteAndPixelIdentical'] for q in tex);assert sumfiles==32
    pose=read('pipeline/pose-evidence.json');assert len(pose)==4
    for x in pose:
        assert sha(BASE/x['runtimeFile'])==x['runtimeSha256'] and sha(BASE/x['poseFile'])==x['poseFileSha256']
    frames=read('comparison/frame-sources.json');assert len(frames)==8
    for x in frames:assert sha(BASE/x['source'])==x['sourceSha256']
    # Bind the browser's live bytes, pixel evidence, material-slot inventory and the
    # near-LOD before/after proof to the actual shipping objects. A dropped refresh
    # from an earlier visual rejection must fail even when its PNG still looks valid.
    locks=read('viewer/asset-lock.json'); browser=read('viewer/browser-run.json'); byid={x['id']:x for x in samples}
    assert sorted(z['sha256'] for z in read('materials/assets-verified.json')['assets'])==sorted(x['runtime']['sha256'] for x in samples)
    for id_,x in byid.items():
        assert locks[id_]['glbSHA256']==browser['assetPaths'][id_]['sha256']==x['runtime']['sha256']
        assert locks[id_]['cameraSHA256']==browser['assetPaths'][id_]['contractSHA256']==sha(BASE/browser['assetPaths'][id_]['contractSource'])
    assert locks['matrix-research.identity']['glbSHA256']==t['runtimeSha256'] and locks['matrix-research.identity']['presetSHA256']==t['presetSha256']
    assert browser['network']['offsitePageRequests']==browser['network']['pageExceptions']==0
    for view,measurement in browser['captures'].items():
        observed=measurement['observation'];assert not observed['fixture'] and observed['ready'] and not observed['error']
        assert observed['asset']['sha256']==byid[observed['assetId']]['runtime']['sha256']
        assert browser['images'][view]['pixels']==measurement['sourceCamera']['pixels']==observed['renderBuffer']
    for proof in browser['images'].values():
        assert sha(BASE/'viewer'/proof['path'])==proof['sha256']
    near=read('comparison/e1-near-revision.json')
    assert near['revisedRuntime']['glbSHA256']==byid['landmark.ai.core.ring-bay']['runtime']['sha256']
    assert near['revisedRuntime']['imageSha256']==browser['images']['landmark-front']['sha256']
    assert near['originalSource']['imageSha256']==sha(BASE/'landmark/source-v08-front.png')
    assert near['firstRuntime']['imageSha256']!=near['revisedRuntime']['imageSha256']
    assert sha(BASE/'v08-webgl-1m.png')==browser['images']['landmark-front']['sha256']
    originals='first-party project-generated surfaces, geometry, scripts and evidence; repository Apache-2.0; no A3 artwork embedded'
    upstream='Three.js authors, MIT; not original project artwork; shipped upstream notice'
    evidence=[doc(x,role,orig) for x,role,orig in [
        ('materials/generate_maps.py','original pixel generator',originals),('materials/family.json','shared PBR map families / scope',originals),
        ('generic/source/make_threshold.py','dedicated threshold capture / source',originals),('materials/surface-studio.blend','editable materials source/check studio',originals),
        ('materials/surface-probe.glb','secondary material-probe GLB; not a third primary architectural sample',originals),('materials/verification.json','materials clean export results',originals),
        ('materials/assets-verified.json','GLB embedded pixel/slot to original material map',originals),('pipeline/texture-rebuild.json','32 independent source/byte/pixel records',originals),
        ('pipeline/pose-evidence.json','four decoded first triangle records',originals),('pipeline/installation-run.json','installed detachable research sample and independent reconstruction',originals),
        ('comparison/frame-sources.json','eight source/runtime image fingerprints',originals),('comparison/e1-near-revision.json','fixed camera early rejection and final correction, physical image strip',originals),('comparison/e1-near-revision.jpg','matched 1:1 source/first/final crops of real images; no retouch',originals),('viewer/asset-lock.json','actual GLB and camera contract identities recorded before loading',originals),
        ('v08-webgl-1m.png','unmodified root copy of formal WebGL front, 1 m; same SHA as viewer proof',originals),('viewer/browser-run.json','real Chrome hardware WebGL specimen measurements',originals),('viewer/vendor/THREE-LICENSE.txt','third-party program license',upstream),
        ('viewer/vendor/three.r187.js','runtime inspection library, including GLTFLoader and OrbitControls',upstream)]]
    result={'schema':'cognisphere.a5.source-runtime/1','sourceBranchBaseline':ds[0]['baseline'],'assetRevision':'0.1.0','interchangeTrial':'glTF 2.0 binary (GLB), embedded buffers/images; this trial is not an A6 engine choice','units':'metres; right handed Blender +Z, glTF +Y, (x,y,z) to (x,z,-y)','provenance':{'rootLicense':'LICENSE','rootLicenseSHA256':sha(REPO/'LICENSE'),'ownership':'Project-created high/real-time meshes, original pixel generators, output textures, native Blender and derived A5 proofs. Third-party imagery: none. Three.js code has a separate MIT notice.','externalPublication':'F3 distribution review and G0 creative owner review not implied.'},'samples':samples,'optionalResearchInstance':t,'otherSourcesAndEvidence':evidence,'measurementsLimits':'Only the submitted assets and poses; profile measurements and source images are not a performance floor or handheld/whole-city certification.'}
    return result
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();q=main();a.out.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(f"{len(q['samples'])} primary sources + 1 detachable research identity indexed; strict raw / decoded re-exports matched; actual frame and file fingerprints current.")
