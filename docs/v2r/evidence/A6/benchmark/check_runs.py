"""Recompute the CPU-independent receipt invariants and make human-readable tables."""
from pathlib import Path
import argparse,hashlib,json,math,statistics
A6=Path(__file__).resolve().parent.parent
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pct(xs,q):return sorted(xs)[math.ceil(q*len(xs))-1]
def inspect(p):
 d=load(p/'capture.json');assert d['passed'],p;f=load(p/'frames.json');ds=[r['dtMs'] for r in f['samples']]
 s=f['stats'];assert ds and f['complete'] and d['routeSHA256']==sha(p/'frames.json')
 assert abs(1000*len(ds)/sum(ds)-s['effectiveFPS'])<.00001
 for k,q in [('medianMs',.50),('p95Ms',.95),('p99Ms',.99)]:assert s[k]==pct(ds,q),(p,k)
 assert max(ds)==s['worstMs'] and sum(x>33.4 for x in ds)==s['over33_4ms']
 assert not any(d['network'][k] for k in ('errors','external','badResponses'))
 assert [d['initial']['width'],d['initial']['height']]==[2560,1600] and d['duringRunControls']==dict(disabled=True,preserved=True,stopEnabled=True)
 assert len(d['setup']['resources'])==11 and sha(A6/'common'/'fixture.json')==d['setup']['fixtureSHA256']==f['fixtureSHA256']
 native=d['initial'].get('native',{});e=d['engine']
 if e=='three-webgpu':
  q=native['observedQueue'];assert d['initial']['backend']=='webgpu' and q['commandBuffers']>0 and q['swapTexture']['width']==2560 and q['swapTexture']['height']==1600
  assert not native['errors'] and not d['final']['native']['errors']
 else:assert d['initial']['backend']=='webgl2' and 'RTX 5070' in d['initial']['rendererString']
 for i in [d['initial'],d['final']]+[v['info'] for v in d.get('offRoutePolicyCheck',[])]:
  z=i['protection'];assert z['fullGeometryIdentityAndCountsUnchanged'] and z['terrainAndNearMaterialsNotSwapped'] and z['renderScaleUnchanged'] and z['allFourFarSets']==4 and z['reflectionFaces128'],(p,z)
 assert all(x['nodes']==d['nodes'] for x in f['samples'])
 assert all(v['shot']['sha256']==sha(p/v['shot']['filename']) and v['shot']['pixels']==[2560,1600] for v in d.get('views',[]))
 assert all(v==d['runtimeInputs'][k] for k,v in ((name,sha(A6/name)) for name in d['runtimeInputs']))
 if d['mode']=='adaptive':
  snap=d['offRoutePolicyCheck'];assert [z['quality'] for z in snap]==list(range(4))
  xs=[(w['info']['actualSettings']['rainCount'],w['info']['actualSettings']['shadowMapSize'],w['info']['actualSettings']['pointLightCount']) for w in snap]
  assert xs==[(2048,2048,12),(1024,2048,12),(1024,1024,12),(1024,1024,5)],xs
 pk=d.get('guiPick')
 if pk:assert pk['events'][-1]['object'] and sha(p/pk['workbench']['filename'])==pk['workbench']['sha256']
 return d
def main():
 q=argparse.ArgumentParser();q.add_argument('--strict',action='store_true');args=q.parse_args()
 rows=[];seen=set()
 for p in sorted((A6/'results').iterdir()):
  if not (p/'capture.json').exists():continue
  d=load(p/'capture.json')
  if not d['passed']:
   print('EXCLUDE',p.name,d.get('error','excluded'));continue
  d=inspect(p);key=(d['engine'],d['mode'],d['nodes']);assert key not in seen,key;seen.add(key);s=d['stats'];ms=d['setup']['navigationToFirstReadyMs']
  rows.append((key,'| {} | {} | {} | {:.2f} | {}/{}/{} | {:.1f} | {} | {} | {:.2f} |'.format(*key,s['effectiveFPS'],s['medianMs'],s['p95Ms'],s['p99Ms'],s['worstMs'],s['over33_4ms'],s['oneSecondWindowMinFPS'],ms/1000)))
 print('| 引擎 | 档位 | 探针 | rAF Hz | p50/p95/p99 ms | 最慢 ms | >33.4ms | 最低整秒帧数 | 首次可绘 s |');print('|---|---|---:|---:|---|---:|---:|---:|---:|')
 for k,r in sorted(rows):print(r)
 expected={(e,m,n) for e in ('three-webgl','three-webgpu','babylon') for m,n in [('locked',100),('locked',1000),('locked',10000),('adaptive',10000)]}
 print('verified',len(seen),'expected',len(expected),'pending',sorted(expected-seen))
 if args.strict:assert seen==expected,'Not all bounded runs are verified'
if __name__=='__main__':main()

