"""Re-read exactly the accepted A7 receipts, file identities and visible behavior evidence."""
import hashlib,json,math
from pathlib import Path
from PIL import Image
HERE=Path(__file__).resolve().parent
A7=HERE.parent
REPO=A7.parents[3]
RUNS=('webgpu-buildings-02','webgpu-world-01','webgl2-compat-01','webgpu-landmark-01')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def parts(state):return {p['id']:p for p in state['asset']['parts']}
def check():
 runs={}
 for r in RUNS:
  d=HERE/'results'/r
  j=load(d/'capture.json')
  assert j['passed'] and j['checks'] and all(j['checks'].values()),r
  assert max(t['tempC'] for t in j['hardware'])<82
  assert all(not j['network'][k] for k in ('external','writes','badResponses','errors','warnings')),j['network']
  assert j['worldFinal']['evidenceWrites']==0 and j['worldFinal']['rewards']==0 and not j['worldFinal']['authorizedOperation']
  assert j['firstRenderer']['actualSize']==[2560,1600] and j['firstRenderer']['version']=='187'
  assert len(j['catalog'])==9
  first=j['firstRenderer']['first']
  if r.startswith('webgpu'):
   assert j['firstRenderer']['kind']=='webgpu' and j['firstRenderer']['device']=='GPUDevice'
   assert first['commandBuffers']>0 and [first['swapTexture'][k] for k in ('width','height')]==[2560,1600],first
  else:assert j['firstRenderer']['kind']=='webgl2' and first['drawingBuffer']==[2560,1600]
  for i in j['images'].values():
   p=d/i['file']
   assert sha(p)==i['sha256'] and p.stat().st_size==i['bytes']
   with Image.open(p) as im:assert im.size==(2560,1600);im.verify()
  for state in j['states'].values():
   assert state['backend']['actualSize']==[2560,1600] and not state['backend']['errors']
   for s in state['asset']['source']:
    if not s['path'].startswith('/docs/'):continue
    p=REPO/s['path'][1:];assert sha(p)==s['sha256'],s['path']
  runs[r]=j
 b,w,g,l=(runs[r]['states'] for r in RUNS)
 before=l['landmark-back']['asset'];exploded=l['landmark-back-exploded']['asset'];restored=l['landmark-back-restored']['asset']
 assert before['camera']==exploded['camera']==restored['camera'] and before['camera']['eye'][2]<0
 assert before['parts']==restored['parts'] and len(runs[RUNS[3]]['landmarkRestore']['movedParts'])>=8
 assert any(x['position']!=y['position'] and x['visible'] for x,y in zip(exploded['parts'],before['parts']))
 a,bp=b['landmark-north-bypass'],b['landmark-north-exchanger']
 assert a['asset']['camera']==bp['asset']['camera'], (a['asset']['camera'],bp['asset']['camera'])
 assert a['asset']['anchors']==bp['asset']['anchors'] and a['asset']['identity']==bp['asset']['identity']
 assert parts(a)['module.north.bypass']['visible'] and not parts(a)['module.north.exchanger']['visible']
 assert parts(bp)['module.north.exchanger']['visible'] and not parts(bp)['module.north.bypass']['visible']
 assert parts(a)['module.north.bypass']['position']==parts(bp)['module.north.exchanger']['position']
 assert abs(b['landmark-native-pick']['selectedPart']['meters']-1)<1e-4
 assert abs(b['research-entry']['asset']['centerPick']['meters']-4.281578)<1e-5
 p='matrix-research.identity'
 assert parts(b['research-plaquedetached'])[p]['position']!=parts(b['research-entry'])[p]['position']==parts(b['research-plaquerestored'])[p]['position']
 assert b['research-assembly']['asset']['visibleMeshes']<b['research-finished']['asset']['visibleMeshes']
 assert b['research-finished']['asset']['visibleMeshes']>b['research-lod-far']['asset']['visibleMeshes']
 assert b['research-window']['asset']['light']=='day' and b['research-window-night']['asset']['light']=='night'
 aa,bb=[w[k]['generation'] for k in ('generic-new-biota','generic-new-printcraft')]
 assert aa['geometryPositionsSHA256']!=bb['geometryPositionsSHA256'] and aa['anchors']==bb['anchors'] and aa['parts']==bb['parts']
 assert abs(w['generic-entry']['asset']['centerPick']['meters']-4.01)<1e-5
 assert w['ml-planet-initial']['asset']['identity']==w['ml-planet-mature']['asset']['identity']
 assert w['ml-planet-initial']['asset']['visibleMeshes']<w['ml-planet-mature']['asset']['visibleMeshes']
 assert sum(x['kind']=='star' for x in runs[RUNS[1]]['catalog'])==1
 forms=[w['guide-'+k]['asset'] for k in ('solid','hologram','icon')];assert len({x['source'][0]['sha256'] for x in forms})==3
 assert len({x['identity']['id'] for x in forms})==1 and w['guide-return']['guide']['draft']=='测试草稿'
 native=load(HERE/'results'/RUNS[0]/'landmark-native-frames.json')
 ts,dt=native['tsMs'],native['dtMs'];assert native['samples']==len(ts) and len(dt)==len(ts)-1 and len(ts)>=32
 assert all(math.isclose(round(v-ts[i],5),dt[i],abs_tol=1e-5) and dt[i]>0 for i,v in enumerate(ts[1:]))
 rank=lambda p:sorted(dt)[math.ceil(p*len(dt))-1]
 return {'runs':len(runs),'images':sum(len(x['images']) for x in runs.values()),'nativeFrameSample':{'intervals':len(dt),'p50Ms':rank(.5),'p95Ms':rank(.95),'p99Ms':rank(.99),'maxMs':max(dt),'over33_4':sum(x>33.4 for x in dt)},'hashes':{r:sha(HERE/'results'/r/'capture.json') for r in runs}}
if __name__=='__main__':print(json.dumps(check(),indent=2,ensure_ascii=False))

