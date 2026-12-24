"""Serial capture only. Cold route per lane/tier, enforced cooling/lock. Never overwrites evidence."""
import argparse,json,subprocess,sys,time
from pathlib import Path
from run_camera import A6,HERE,readgpu
def cooldown():
 time.sleep(16)
 for _ in range(10):
  v=readgpu()
  if v['tempC']<69 and v['utilPct']<30:return
  time.sleep(5)
 raise RuntimeError('GPU not cool/idle; no more runs')
def main():
 p=argparse.ArgumentParser();p.add_argument('--engines',nargs='+',choices=('three-webgl','three-webgpu','babylon'),required=True);p.add_argument('--tiers',nargs='+',choices=('locked:100','locked:1000','locked:10000','adaptive:10000'),required=True);a=p.parse_args()
 for item in a.tiers:
  mode,nodes=item.split(':')
  for engine in a.engines:
   root=A6/'results';name=f'{engine}-{mode}-{nodes}';attempt=1
   while (root/f'{name}-{attempt:02}').exists():attempt+=1
   folder=root/f'{name}-{attempt:02}';cooldown();print('START',folder.name,flush=True)
   cmd=[sys.executable,'-B','-X','utf8',str(HERE/'run_camera.py'),'--engine',engine,'--mode',mode,'--nodes',nodes,'--out',str(folder)]
   if item=='locked:10000':cmd+=['--views','0','2','3','4']
   result=subprocess.run(cmd,timeout=145)
   if result.returncode:raise SystemExit('Failed; abort remaining queue: '+folder.name)
   data=json.loads((folder/'capture.json').read_bytes());print('OK',folder.name,data['stats']['effectiveFPS'],flush=True)
if __name__=='__main__':main()

