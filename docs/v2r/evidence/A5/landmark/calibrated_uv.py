"""Authored metric UV islands on four bevel-sensitive meshes. No geometry, images or external dependencies."""
import bpy,sys,json,struct,zlib,hashlib,argparse,array
from pathlib import Path
HERE=Path(__file__).resolve().parent
TARGETS=('LM.RT.E1.ForkCasting','LM.RT.Context.RearRunners','LM.RT.E1.CastWebs','LM.RT.Frame.SaddleStruts')
def topology(me):
 h=hashlib.sha256()
 for v in me.vertices:h.update(struct.pack('<3f',*v.co))
 for p in me.polygons:h.update(struct.pack('<4I',p.material_index,*p.vertices))
 return h.hexdigest()
def table(mode,path):
 records=[];wdata=bytearray();maxdiff=0.
 if mode=='apply':
  f=Path(path).read_bytes()
  if f[:8]!=b'LMUV01\0\0':raise ValueError('UV calibration schema')
  n=struct.unpack_from('<I',f,8)[0];meta=json.loads(f[12:12+n]);data=zlib.decompress(f[12+n:])
 for k in TARGETS:
  ob=bpy.data.objects[k];me=ob.data;lay=me.uv_layers.active;values=array.array('f',[0.])*(2*len(me.loops))
  lay.uv.foreach_get('vector',values);top=topology(me)
  if mode=='capture':
   native=values.tobytes() if sys.byteorder=='little' else struct.pack('<%sf'%len(values),*values);records.append({'node':k,'topologyAndPositionSHA256':top,'floatCount':len(values),'offset':len(wdata),'sha256':hashlib.sha256(native).hexdigest()});wdata.extend(native);continue
  elem=next(e for e in meta if e['node']==k)
  assert elem['topologyAndPositionSHA256']==top,'Authored topology changed: '+k
  assert elem['floatCount']==len(values);offset=elem['offset'];raw=data[offset:offset+4*len(values)];assert hashlib.sha256(raw).hexdigest()==elem['sha256']
  canon=array.array('f');canon.frombytes(raw)
  if sys.byteorder!='little':canon.byteswap()
  delta=max(abs(x-y)for x,y in zip(values,canon));maxdiff=max(maxdiff,delta)
  if delta>0.00002:raise ValueError('Authored UV differs by over 0.02 mm/m; re-review design: '+k+' '+str(delta))
  lay.uv.foreach_set('vector',canon);me.update()
 if mode=='capture':
  j=json.dumps(records,sort_keys=True,separators=(',',':')).encode();Path(path).write_bytes(b'LMUV01\0\0'+struct.pack('<I',len(j))+j+zlib.compress(wdata,9))
 else:print('A5 retained authored bevel UVs; maximum rebuilt UV correction:',maxdiff,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--capture',type=Path,required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);table('capture',a.capture)
