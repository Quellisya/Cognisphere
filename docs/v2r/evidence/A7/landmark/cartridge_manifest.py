"""One stable north feed slot, two independently modelled interchangeable occupants."""
from pathlib import Path
import json
P=Path(__file__).resolve().parent
def apply():
 p=P/'manifest.json';d=json.loads(p.read_text('utf8'));e=d['entries'][0]
 e['models']=[m for m in e['models'] if m['id'] not in ('bypass','exchanger')]
 e['parts']=[m for m in e['parts'] if not m['id'].startswith('module.north.')]
 e['anchors']['moduleSlot.north']=[0,3,-32.5]
 for key,label in [('bypass','黄铜双路旁通匣'),('exchanger','青瓷竖片换热匣')]:
  e['models'].append({'id':key,'src':'./north-'+key+'.glb','position':[0,3,-32.5],'lod':'both'})
  e['parts'].append({'id':'module.north.'+key,'label':label,'model':key,'node':'$root','stage':3,'explode':[0,4,-4]})
 e['variants']=[{'id':'north-feed','label':'北站能源插槽','defaultId':'bypass','options':[{'id':'bypass','label':'黄铜双路旁通匣','visibleParts':['module.north.bypass']},{'id':'exchanger','label':'青瓷竖片换热匣','visibleParts':['module.north.exchanger']}]}]
 p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf8')
if __name__=='__main__':apply()
