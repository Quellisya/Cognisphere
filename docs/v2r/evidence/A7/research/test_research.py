"""Offline CPU audit of the complete A7 compound asset. Does not draw GPU frames or author product state."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import struct,hashlib,math,json,sys,unittest,argparse
from pathlib import Path
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parents[1]/'A5/pipeline'))
from first_surface import hit
from inspect_glb import read_glb
E=json.loads((P/'manifest.json').read_bytes())['entries'][0]
models={m['id']:m for m in E['models']}
paths={i:(P/m['src']).resolve() for i,m in models.items()}
g={k:read_glb(f.read_bytes())[0] for k,f in paths.items()}
result={}
def triples(d):return sum(d['accessors'][p['indices']]['count']//3 for m in d['meshes'] for p in m['primitives'])
def names(doc):return {x.get('name'):x for x in doc['nodes']}
class TestResearch(unittest.TestCase):
 def test_materials_and_geometry(self):
  near,far=g['shell'],g['far-shell'];t,f=triples(near),triples(far)
  self.assertTrue(all(len(j['scenes'])==1 and len({n.get('name') for n in j['nodes']})==len(j['nodes']) for j in [near,far]));self.assertGreater(t,3000);self.assertLess(f,t*.25); self.assertGreaterEqual(len(near['materials']),12)
  self.assertTrue(any(m.get('alphaMode')=='BLEND' for m in near['materials']))
  self.assertTrue(any((m.get('emissiveFactor') or [0,0,0])!=[0,0,0] for m in near['materials']))
  result['shell_triangles']={'near':t,'far':f};result['triangles_with_A5_near']=t+triples(g['entry'])+triples(g['plaque'])
 def test_part_contract(self):
  for p in E['parts']:
   self.assertIn(p['stage'],range(6));self.assertIn(p['lod'],('near','far','both'));self.assertTrue(p['node']=='$root' or p['node'] in names(g[p['model']]),p)
  for n in ['R03_Fold_West','R03_Fold_Nave','R03_Fold_East','R02_Structure','R04_Glazing','R_FanRotor']:self.assertIn(n,names(g['shell']))
  self.assertIn('R05_Research_Array_Geometry',names(g['shell']));self.assertNotIn('R05_Research_Array_Geometry',names(g['far-shell']))
  self.assertGreaterEqual(len(g['shell']['animations'][0]['channels']),18)
 def test_installed_assets(self):
  for k,h in [('entry','eeb43663b474580341a59b642ce5759cd02bc3e2e87b754c566379de453982a6'),('plaque','f28d6058346454f9ce572e6e4b6678e5d814edbab5d96381f5f6a7ae6ee1834a')]:
   self.assertEqual(hashlib.sha256(paths[k].read_bytes()).hexdigest(),h)
  rest=names(g['entry'])['P01_RightLeaf']['translation'];orig=models['entry']['position'];mount=models['plaque']
  self.assertEqual(mount['parent'],'entry:P01_RightLeaf')
  pos=[x+y+z for x,y,z in zip(rest,orig,mount['position'])]; self.assertLess(math.dist(pos,[1.12,3.82,7.294]),1e-5)
  cells=[x for x in names(g['plaque']) if x and x.startswith('MatrixCell.')];self.assertEqual(len(cells),12)
  result['installed_plaque_world_m']=pos
 def test_near_front_oblique(self):
  for cam_key,part in [('near','P01_LeftLeaf'),('oblique','W01_FixedCassette')]:
   pose=E['cameras'][cam_key];hits=[]
   for i in ['shell','entry','plaque']:
    pos=models[i].get('position',[0]*3) if i!='plaque' else [1.12,3.82,7.294]
    v=lambda xyz:[x-y for x,y in zip(xyz,pos)]
    try:h=hit(paths[i],v(pose['position']),v(pose['target']))
    except ValueError as ex:
     if str(ex)!='no physical GLB triangle was hit':raise
    else:hits.append((h['distanceM'],i,h['node']))
   d,i,node=min(hits);result[cam_key]={'distance_m':round(d,6),'model':i,'mesh':node}
   self.assertEqual(i,'entry');self.assertTrue(node.startswith(part),(d,node));self.assertTrue(3<d<5);self.assertAlmostEqual(d,pose['meters'],places=4)
 def test_hashes(self):
  ck=json.loads((P/'source-check.json').read_bytes())
  for n,h in ck['sha256'].items():self.assertEqual(hashlib.sha256((P/n).read_bytes()).hexdigest(),h)
if __name__=='__main__':
 r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(TestResearch));print(json.dumps(result,ensure_ascii=False,indent=2))
 if r.wasSuccessful() and '--write' in sys.argv:(P/'cpu-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8')
 sys.exit(0 if r.wasSuccessful() else 1)
