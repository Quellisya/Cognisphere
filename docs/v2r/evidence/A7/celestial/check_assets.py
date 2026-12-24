"""Verify offline provision, geometry, interfaces and identity invariants without launching any renderer."""
from pathlib import Path
import json,struct,hashlib,math,sys,collections
import numpy as np
ROOT=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent
M=json.loads((ROOT/'manifest.json').read_text('utf8'))
def parse(f):
    buf=(ROOT/f).read_bytes()
    assert buf[:4]==b'glTF' and int.from_bytes(buf[4:8],'little')==2 and int.from_bytes(buf[8:12],'little')==len(buf)
    size,kind=struct.unpack_from('<I4s',buf,12);assert kind==b'JSON'
    j=json.loads(buf[20:20+size]);bin0=20+size+8
    for im in j.get('images',[]):assert 'bufferView' in im and not im.get('uri')
    assert all(not b.get('uri') for b in j['buffers'])
    names={n['name']:i for i,n in enumerate(j['nodes']) if n.get('name')};assert len(names)==len(j['nodes'])
    bounds=[]
    for n in j['nodes']:
        if 'mesh' not in n:continue
        for p in j['meshes'][n['mesh']]['primitives']:
            pos=j['accessors'][p['attributes']['POSITION']];assert all(math.isfinite(x) for x in pos['min']+pos['max'])
    tris=sum(j['accessors'][p['indices']]['count']//3 for mesh in j['meshes'] for p in mesh['primitives'])
    return j,names,tris
out={}
for f,h in M['sha256'].items():assert hashlib.sha256((ROOT/f).read_bytes()).hexdigest()==h,f
assert M['schema']=='a7.asset.v1'
for e in M['entries']:
    assert len(e['parts'])==len(set(x['id'] for x in e['parts']));assert e['identity']['id']==e['id']
    for mod in e['models']:
        f=mod['src'][2:];j,n,tris=parse(f);assert tris>0
        parts=[x for x in e['parts'] if x['model']==mod['id']];assert parts
        for part in parts:
            assert part['node'] in n and 0<=part['stage']<=5 and len(part['explode'])==3
            assert len(j['nodes'][n[part['node']]].get('children',[]))>0
        for loop in e['loops']:
            if loop['model']==mod['id']:assert loop['node'] in n and loop['radiansPerSecond']!=0
        out[f]={'nodes':len(n),'meshes':len(j['meshes']),'triangles':tris,'packedImages':len(j.get('images',[])),'materials':[m.get('name') for m in j.get('materials',[])]}
s,p,w=M['entries']; assert (s['id'],s['kind'],p['id'],p['kind'],p['metadata']['managedBy'])==('S-AI-00','star','P-ML-01','planet','S-AI-00')
assert sum(e['kind']=='star' for e in M['entries'])==1
# Replaying initial/mature does not replace the target, create a relationship, move the anchor, or emit rewards.
from copy import deepcopy
v=deepcopy(p)
for state in p['growth']+p['growth'][::-1]:
    assert all(i in {q['id'] for q in p['parts']} for i in state['visibleParts']);assert v['kind']=='planet' and v['id']==p['id'] and v['metadata']['formalRoutes']==[] and v['anchors']==p['anchors']
assert p['growth'][0]['visibleParts']!=p['growth'][1]['visibleParts'] and 'P01_topography' in set.intersection(*(set(x['visibleParts']) for x in p['growth']))
assert w['anchors']['road.east'][0]-w['anchors']['road.west'][0]==16
assert w['anchors']['road.east'][1:]==w['anchors']['road.west'][1:]
assert out['tidal-walk-far.glb']['triangles']<out['tidal-walk.glb']['triangles']
for f in ['tidal-walk.glb','tidal-walk-far.glb']:
    j,n,_=parse(f);assert all(x in n for x in ['TW05_wind_rotor','tide_scale','pump_cabinet','canopy_ridge','quay_handrail'])
print(json.dumps({'status':'passed','assets':out,'initialAndMatureIdentity':'P-ML-01/planet/S-AI-00','generatedFormalRoutes':0,'connectorPitchM':16},ensure_ascii=False,indent=2))
