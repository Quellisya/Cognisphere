"""Generate/check byte-level three-form assembly contract. Python standard library."""
from pathlib import Path
import json,struct,hashlib,sys
D=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def describe(f):
    p=D/('guide-'+f+'.glb');data=p.read_bytes(); magic,version,length,n=struct.unpack_from('<4sIII',data)
    assert magic==b'glTF' and version==2 and length==len(data)
    j=json.loads(data[20:20+n]); nodes=j['nodes']; names={x['name'] for x in nodes}
    assert [nodes[x]['name'] for x in j['scenes'][0]['nodes']]==['Guide_'+f]
    assert all(not x.get('uri') for x in j.get('buffers',[])+j.get('images',[]))
    mats=[x['name'] for x in j['materials']];assert 'Eye-honey' in mats and 'Pulse-mint' in mats
    parts=[]
    labels=['主体','灯眼与护架','左翼','右翼','尾部导管']
    for key,label,stage,vector in zip(['chassis','head','wing_L','wing_R','tail'],labels,[0,1,2,2,3],[[0,-.18,0],[0,.03,.24],[-.26,.06,0],[.26,.06,0],[0,-.04,-.24]]):
        node=f+'_'+key
        if node not in names and (f=='icon' and key=='chassis'):continue
        assert node in names,node
        if not next(x for x in nodes if x['name']==node).get('children'):continue
        parts.append(dict(id=key,label=label,model=f,node=node,stage=stage,explode=vector,lod='both'))
    clips=[]
    for a in j['animations']:
        assert a['channels']; targets=[nodes[x['target']['node']]['name'] for x in a['channels']]
        assert all(f in t or t=='sweep-arc' for t in targets)
        clips.append(dict(model=f,name=a['name'],mode='loop'))
    assert clips
    cam=lambda pos,target:dict(position=pos,target=target)
    return dict(id='guide.'+f,label={'solid':'向导 · 实体','hologram':'向导 · 全息投影','icon':'向导 · 简化图标'}[f],kind='guide',form=f,models=[dict(id=f,src='./'+p.name,lod='both',sha256=sha(data),bytes=len(data))],parts=parts,anchors=dict(origin=[0,0,0],eye=[0,.016,.15],focus=[0,.025,0]),cameras=dict(overview=cam([.53,.42,.95],[0,.012,0]),back=cam([-.48,.36,-.91],[0,.012,0]),near=cam([.20,.155,.54],[0,.025,.035]),front=cam([0,.064,1.02],[0,.02,0])),loops=[],clips=clips,identity=dict(id='guide.workspace',kind='guide',profileId='same-id'),metrics=dict(meshes=len(j['meshes']),triangles=sum(j['accessors'][r['indices']]['count']//3 for q in j['meshes'] for r in q['primitives']),materials=mats))
out=dict(schema='a7.asset.v1',source='guide-editable.blend',sourceSHA256=sha((D/'guide-editable.blend').read_bytes()),forms=['solid','hologram','icon'],axis='glTF +Y up +Z forward; meters',entries=[describe(f) for f in ('solid','hologram','icon')])
payload=(json.dumps(out,indent=2,ensure_ascii=False)+'\n').encode()
if '--write' in sys.argv:(D/'manifest.json').write_bytes(payload)
else:assert (D/'manifest.json').read_bytes()==payload,'manifest differs from source/GLBs'
for e in out['entries']:print(e['form'],e['metrics']['meshes'],'meshes',e['metrics']['triangles'],'triangles',len(e['clips']),'clips',e['models'][0]['sha256'])
