"""Recompute native A10 evidence from raw browser observations and approved paths."""
import argparse,hashlib,json,math,struct,subprocess,sys
from pathlib import Path
from PIL import Image
from serve import A10,allowed

W,H=2560,1600
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def exact_png(p,item):
    assert p.is_file() and p.stat().st_size==item['bytes'] and sha(p)==item['sha256'],p.name
    with Image.open(p) as img:
        assert img.format=='PNG' and img.size==(W,H);img.verify()
def native(s,kind):
    b=s['render'];assert b['kind']==kind and b['actualSize']==[W,H] and s['viewport']==[W,H] and not b['lost'] and not b['errors']
    f=b['first']
    if kind=='webgpu':
        assert b['device']=='GPUDevice' and b['queue']=='GPUQueue' and b['context']=='GPUCanvasContext'
        assert f['commandBuffers']>0 and [f['swapTexture'][k] for k in ('width','height')]==[W,H]
    else:assert f['drawingBuffer']==[W,H] and 'swiftshader' not in b['hardware'].lower()
    assert s['authority']['realWorkspaceOpens']==s['authority']['realLearningWrites']==s['authority']['formalGraphWrites']==s['authority']['realRewardWrites']==s['authority']['modelCalls']==0
def webp(p,d):
    assert sha(p)==d['encodedSha256'] and d['recordedViewport']==[W,H] and d['silent']
    r=p.read_bytes();assert r[:4]==b'RIFF' and r[8:12]==b'WEBP'
    n=t=0;i=12
    while i+8<len(r):
        name=r[i:i+4];size,=struct.unpack_from('<I',r,i+4)
        if name==b'ANMF':n+=1;t+=int.from_bytes(r[i+20:i+23],'little')
        i+=8+size+(size%2)
    assert 12<=n<=d['sourceFrames'] and t==d['durationMs']==sum(d['duration'])
    p=d['shots'];assert p[0]['phase']=='orbit' and p[-1]['coordinate'][1]<100
    assert all(x['manualFrame']<=y['manualFrame'] and x['ms']<y['ms'] for x,y in zip(p,p[1:])),d
    return dict(encodedFrames=n,sourceFrames=d['sourceFrames'],durationMs=t,sha256=d['encodedSha256'])
def scenario(r,name):
    x=r['checks']
    if name in ['east','west']:
        obs=r['observations']
        site=obs['first-real-building-focus'];holo=obs['hologram-picked']
        proof=site['hits'][-1];assert proof['layer']=='ground' and proof['verified'] and proof['trusted'] and proof['faceIndex'] is not None and site['room'] is None
        assert holo['hits'][-1]['layer']=='hologram' and holo['hits'][-1]['trusted'] and holo['holo']['id']
        assert obs['independent-knowledge-space']['world']['identity']==obs['site-approach']['world']['identity']
        assert any(e['type']=='synthetic-note-saved' and e['changed'] for e in r['events'])
        ra=x['restoration'];sr=x['surfaceRestore']
        assert ra['buildingBefore']==ra['buildingRestored'] and ra['topologySame'] and math.dist(sr['before'],sr['after'])<1e-7
        assert obs['restored-original-building']['projection']=='network'
        inputs=[e for e in r['events'] if e['type'] in ['key-down','drag'] and e.get('trusted')]
        assert any(e.get('code')=='KeyQ' for e in inputs) and any(e.get('code')==('KeyA' if name=='west' else 'KeyD') for e in inputs)
        assert any(e.get('layer')=='galaxy' for e in inputs if e['type']=='drag')
        if name=='east':
            f=x['layerToggles'];assert f['before']==f['after'] and f['gray'] and f['formalDisabledOnly'] and f['originalAnchors']
            assert set(['formal','jump','study'])<=set(f['shapes']) and any(e['kind']=='study' for e in f['visibleLabels'])
            assert x['temporaryFreeJump']['removedOnArrival'] and x['temporaryFreeJump']['priorCameraRestored']
            assert x['manualAscentAndReturn']['formalUnchanged'] and x['manualAscentAndReturn']['depth']==0
    else:assert name=='compat'
def verify(root):
    results={}
    for name in ['east','west','compat']:
        folder=root/name;f=folder/'capture.json';r=json.loads(f.read_text(encoding='utf-8'));kind='webgl2' if name=='compat' else 'webgpu'
        assert r['ok'] and r['group']==name and r['backend']==kind
        n=r['network'];assert not n['external'] and not n['writes'] and not n['errors'] and not n['bad']
        assert r['hardware'][0]['tempC']<70 and max(x['tempC'] for x in r['hardware'])<82
        for p,h in n['sha256'].items():
            path=allowed(p);assert path is not None and sha(path)==h,p
        for k,item in r['images'].items():
            native(r['observations'][k],kind);exact_png(folder/item['file'],item)
        d=next(v for k,v in r['observations'].items() if 'orbit' in k)
        assert d['bridge']['terrainShared'] and d['bridge']['maxNdcError']<1e-7
        cuts=[]
        for t in r['transfers']:
            q=t['samples'];entering=t['name']=='chart-to-3d-galaxy'
            assert len(q)>=(2 if entering else 10) and q[0]['u']<.13 and q[-1]['u']==1,(name,t['name'],len(q))
            assert all(a['u']<b['u'] for a,b in zip(q,q[1:]))
            gap=max((b['u']-a['u'])*t['durationMs'] for a,b in zip(q,q[1:]))
            cuts.append(dict(name=t['name'],observations=len(q),largestObservedGapMs=round(gap,1),warmupNeeded=entering and (len(q)<10 or gap>250)))
        scenario(r,name)
        results[name]={'backend':kind,'captureSHA256':sha(f),'nativePNG':len(r['images']),'requestsHashed':len(n['sha256']),
             'thermalPeakC':max(x['tempC'] for x in r['hardware']),'rawFrameIntervals':len(r['frameIntervalsMs']),'cameraTransfers':cuts,
             'manualMedia':webp(folder/r['motion']['file'],r['motion']) if name!='compat' else None}
    out=subprocess.run(['node',str(A10/'runtime/verify-flights.mjs'),str(root)],check=True,capture_output=True,text=True,encoding='utf-8')
    return dict(verifiedRuns=3,originalPngs=sum(v['nativePNG'] for v in results.values()),results=results,flight=json.loads(out.stdout))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--results',default=str(A10/'runtime/results'));a=ap.parse_args()
    print(json.dumps(verify(Path(a.results)),ensure_ascii=False,indent=1))
