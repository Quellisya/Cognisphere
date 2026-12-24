"""Combine untouched A5 mesh+texture buffer with Blender-authored site. No new dependencies."""
import json,math,struct,hashlib,pathlib,copy
from collections import Counter
ROOT=pathlib.Path(__file__).resolve().parent
A5=ROOT.parents[1]/'A5'/'landmark'
def read(path):
 b=pathlib.Path(path).read_bytes();assert b[:4]==b'glTF';n,k=struct.unpack_from('<II',b,12);q=20+n;d=json.loads(b[20:q]);n,k=struct.unpack_from('<II',b,q);return d,bytearray(b[q+8:q+8+n])
def write(path,d,b):
 d['buffers']=[{'byteLength':len(b)}]; j=json.dumps(d,ensure_ascii=False,separators=(',',':')).encode();j+=b' '*((-len(j))%4); b+=b'\0'*((-len(b))%4);path.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(j)+len(b))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(b),b'BIN\0')+b)
def build(add,path):
 d,b=read(A5/'landmark-junction.glb');e,c=read(add);assert hashlib.sha256((A5/'landmark-junction.glb').read_bytes()).hexdigest()=='9ef4b25d42c9d16a037ae932186da6c0ccb2c5b0d172551aeb464862056b8ea3'
 for k in ('skins','animations','textures','images','cameras'):assert not e.get(k),k
 b+=b'\0'*((-len(b))%4);bo=len(b);b+=c
 vo=len(d['bufferViews']);ao=len(d['accessors']);mo=len(d['meshes']);no=len(d['nodes']);ma=len(d['materials'])
 for v in e['bufferViews']:v['buffer']=0;v['byteOffset']=v.get('byteOffset',0)+bo
 for a in e['accessors']:
  assert 'sparse' not in a;a['bufferView']+=vo
 for m in e['meshes']:
  for p in m['primitives']:
   if 'indices' in p:p['indices']+=ao
   if 'material' in p:p['material']+=ma
   p['attributes']={k:i+ao for k,i in p['attributes'].items()}
 for n in e['nodes']:
  if 'mesh' in n:n['mesh']+=mo
  if 'children' in n:n['children']=[i+no for i in n['children']]
 for k in ('nodes','meshes','materials','bufferViews','accessors'):d[k]+=e[k]
 for k in ('extensionsRequired','extensionsUsed'):
  if k in e:d[k]=sorted(set(d.get(k,[])+e[k]))
 scene=d['scenes'][d.get('scene',0)];children=scene['nodes']+[x+no for x in e['scenes'][e.get('scene',0)]['nodes']];idx=len(d['nodes'])
 d['nodes'].append({'name':'TC.Whole','children':children,'extras':{'identity':'landmark.ai.core','kind':'civic-landmark','doesNotGrantMastery':True}});scene['nodes']=[idx]
 nodes=d['nodes'];by={n.get('name',''):i for i,n in enumerate(nodes)}
 def floats(seq,typ):
  size={'SCALAR':1,'VEC3':3,'VEC4':4}[typ];flat=[v for row in seq for v in row]; raw=struct.pack('<'+'f'*len(flat),*flat);b.extend(b'\0'*((-len(b))%4));view=len(d['bufferViews']);d['bufferViews'].append({'buffer':0,'byteOffset':len(b),'byteLength':len(raw)});b.extend(raw)
  x={'bufferView':view,'componentType':5126,'count':len(seq),'type':typ}
  if typ=='SCALAR':x.update(min=[min(flat)],max=[max(flat)])
  d['accessors'].append(x);return len(d['accessors'])-1
 def channel(clip,i,key,t,val,typ,interp='LINEAR'):
  s=clip['samplers'];s.append({'input':floats([(v,) for v in t],'SCALAR'),'output':floats(val,typ),'interpolation':interp});clip['channels'].append({'sampler':len(s)-1,'target':{'node':i,'path':key}})
 parts=[];loops=[]
 original={'LM.RT.Context.Plinth':(0,[0,-1,0]),'LM.RT.Context.RearRunners':(1,[0,0,-14]),'LM.RT.Frame.SaddleStruts':(1,[0,8,2]),'LM.RT.Core.Frame':(4,[0,20,0])}
 for k in ['E1','E2','W1','W2']:original['LM.RT.Bearing.'+k]=(2,([6,3,2] if k[0]=='E' else [-6,3,2]))
 for j in range(1,4):original['LM.RT.R%02d.plane'%j]=(3,[0,8*j,j*10-18])
 for i,n in enumerate(nodes):
  name=n.get('name','');extra=n.get('extras',{})
  if name in original:stage,ex=original[name]
  elif name.startswith('TC.') and name!='TC.Whole':
   stage=int(extra['stage']);ex=([0,2+stage*1.3,0] if 'Gallery' in name else [0,2,-5] if 'North' in name else ([4,1.8,0] if 'East' in name else [-4,1.8,0]))
  else:continue
  p={'id':name,'label':name,'model':'court','node':name,'stage':stage,'explode':ex}
  if name.startswith('TC.15'):p['lod']='near'
  parts.append(p)
 for name,turns,axis in [('LM.RT.R01.rotor',1,[0,0,-1]),('LM.RT.R02.rotor',-1,[0,0,-1]),('LM.RT.R03.rotor',2,[0,0,-1])]+[(x,12,[0,1,0]) for x in by if x.startswith('TC.14.Fan')]:
  loops.append({'model':'court','node':name,'axis':axis,'radiansPerSecond':turns*2*math.pi/120})
 operate={'name':'operate','samplers':[],'channels':[]}
 for loop in loops:
  i=by[loop['node']];assert 'rotation' not in nodes[i] or nodes[i]['rotation']==[0,0,0,1];ang=120*loop['radiansPerSecond'];steps=math.ceil(abs(ang)/(pi2:=math.pi/2));t=[120*j/steps for j in range(steps+1)];q=[[v*math.sin(ang*j/(2*steps)) for v in loop['axis']]+[math.cos(ang*j/(2*steps))] for j in range(steps+1)];channel(operate,i,'rotation',t,q,'VEC4')
 opening={'name':'assemble','samplers':[],'channels':[]}
 for p in parts:
  i=by[p['node']];n=nodes[i];start=.2+p['stage']*1.04+(sum(p['id'].encode())%5)*.036;done=start+1.0;pos=n.get('translation',[0,0,0]);scl=n.get('scale',[1,1,1]);ofs=3.2+p['stage']*1.2
  channel(opening,i,'translation',[0,start,done,6.6],[[pos[0],pos[1]-ofs,pos[2]]]*2+[pos,pos],'VEC3')
  channel(opening,i,'scale',[0,start,done,6.6],[[0.,0.,0.],scl,scl,scl],'VEC3','STEP')
 d['animations']=[opening,operate];d['asset']['generator']='Cognisphere A7/Tidecourt + immutable A5 original binary';write(path,d,b)
 cam=json.loads((A5/'cameras.json').read_text('utf8'))['presets'];cams={'overview':{'position':[108,72,157],'target':[0,39,0]},'back':{'position':[-105,77,-150],'target':[0,39,0]},'frontcourt':{'position':[11,8,42],'target':[11,5,24]},'service':{'position':[13.5,11,-47],'target':[13.5,5.1,-38.6]},'near':{'position':cam[0]['camera'],'target':cam[0]['target'],'meters':1},'nearOblique':{'position':cam[1]['camera'],'target':cam[1]['target'],'meters':1}}
 entry={'id':'landmark.ai.core','label':'潮汐经纬仪 · 潮庭','kind':'landmark','models':[{'id':'court','src':'./meridian-court.glb','lod':'both'}],'parts':parts,'anchors':{'root':[0,0,0],'approach':[0,3.1,47],'focus':[0,55,0],'serviceGate':[0,3,-45],'moduleSlot.east':[13.5,3,-35]},'cameras':cams,'loops':loops,'identity':{'id':'landmark.ai.core','kind':'civic-landmark','isManagementStar':False,'isCognitionCore':False}}
 (ROOT/'manifest.json').write_text(json.dumps({'schema':'a7.asset.v1','entries':[entry]},ensure_ascii=False,indent=2)+'\n','utf8')
 if (ROOT/'north-bypass.glb').exists() and (ROOT/'north-exchanger.glb').exists():
  import cartridge_manifest;cartridge_manifest.apply()
if __name__=='__main__':
 import sys
 build(sys.argv[1],ROOT/'meridian-court.glb')
