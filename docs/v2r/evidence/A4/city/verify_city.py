# Project-original A4 concept verification; see repository LICENSE.
"""Audit the evidence rather than declaring creator or runtime gates passed."""
from pathlib import Path
import json,sys,hashlib,math,re
from PIL import Image
from city_layout import ANCHORS,VIEW,height
D=Path(__file__).resolve().parent
def dig(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def main():
 m=json.loads((D/'linked-concepts.json').read_text(encoding='utf8'));reg=json.loads((D/'camera-register.json').read_text(encoding='utf8'))
 for key,old in m['inputs'].items():assert dig(D.parent/key)==old,('stale source',key,old,dig(D.parent/key))
 assert not m['external_libraries'];assert len(m['instances'])==2
 gallery=['v04-arrival','v05-hero','v05-ai','v06-ai','v05-generic','e17-detail','generic-detail','plan-north']
 assert set(gallery)==set(VIEW)|{'plan-north'}
 assert VIEW['v05-ai']==VIEW['v05-generic'];assert height(0,0)==height(100,-50)==height(225,75)==0
 assert m['landmark']['ring_outer_m']==[96,73,50] and m['landmark']['axial_width_m']==[5.8,3.25,2.5]
 assert m['east_terrace']['id']=='E17.K-ATTN' and m['east_terrace']['state']==3 and m['foldleaf']['id']=='generic.foldleaf.library'
 wanted={g+'.png':((1365,1001) if g=='plan-north' else (1440,810)) for g in gallery}
 wanted.update({'01-orbit-bay-atlas.jpg':(1760,1180),'02-coast-approach.jpg':(1760,1784),'03-ai-generic-comparison.jpg':(1760,1415),'04-relief-elevation.jpg':(1760,1160)})
 for name,size in wanted.items():
  with Image.open(D/name) as pic:
   assert pic.size==size and pic.mode=='RGB',(name,pic.size,pic.mode)
   ex=pic.convert('L').resize((128,72)).getextrema();assert ex[1]-ex[0]>55,(name,ex)
  with Image.open(D/name) as pic:pic.verify()
 sh={nm:dig(D/nm) for nm in wanted}
 assert len(set(sh.values()))==len(sh)
 for link in re.findall(r'\[[^\]]+\]\(([^)]+)\)',(D/'README.md').read_text(encoding='utf8')):
  if '://' not in link:assert (D/link).exists(),('missing README target',link)
 assert reg['planet_locator']['nominal_outer_ring_projection_px']<.02
 assert len(reg['perspective'])==7 and all(r['render_px']==[1440,810] for r in reg['perspective'].values())
 for opaque,other in zip(reg['perspective']['v05-ai']['anchor_xy_px'].values(),reg['perspective']['v05-generic']['anchor_xy_px'].values()):assert opaque==other
 checks={'metric_reference_m':{'center':[0,0,0],'center_ground':height(0,0),'east_plot_ground':height(225,75),'ring_diameter':96},'registered_anchors':list(ANCHORS),'source_sha256':m['inputs'],'output_sha256':sh,'native_scene_sha256':dig(D/'bay-study.blend'),'input_hashes_check':'equal','closed_libraries':m['external_libraries'],'image_headers_verified':len(wanted),'right_to_approve':'creator only; no runtime/flight/G0 acceptance'}
 (D/'validation.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 print('OK:',len(wanted),'images, three parent input digests, gallery identity, each README link, pixel registration and plan bounds.')
if __name__=='__main__':main()
