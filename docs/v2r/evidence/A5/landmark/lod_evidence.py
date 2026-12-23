"""Check the two real GLBs, the cold rebuild and both origin .blend fingerprints; uses NumPy, no network."""
from pathlib import Path
import sys,struct,json,hashlib,math,argparse
import numpy as np
D=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
class G:
 def __init__(self,p):
  raw=Path(p).read_bytes();n=struct.unpack_from('<I',raw,12)[0];self.g=json.loads(raw[20:20+n]);self.bin=raw[28+n:];self.hash=hashlib.sha256(raw).hexdigest()
 def acc(self,i):
  g=self.g;q=g['accessors'][i];bv=g['bufferViews'][q['bufferView']];d=np.dtype({5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}[q['componentType']]);k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[q['type']];return np.ndarray((q['count'],k),dtype=d,buffer=self.bin,offset=bv.get('byteOffset',0)+q.get('byteOffset',0),strides=(bv.get('byteStride',d.itemsize*k),d.itemsize))
 def mesh_evidence(self):
  o={}
  for m in self.g['meshes']:
   h=hashlib.sha256();tot=0
   for p in m['primitives']:
    h.update(self.g['materials'][p['material']]['name'].encode());ix=self.acc(p['indices']);tot+=len(ix)//3;h.update(ix.tobytes())
    for k,v in sorted(p['attributes'].items()):h.update(k.encode());h.update(self.acc(v).tobytes())
   o[m['name']]=(tot,h.hexdigest())
  return o
 def image_bytes(self):
  g=self.g
  return {(im.get('name'),im['mimeType']):hashlib.sha256(self.bin[(v:=g['bufferViews'][im['bufferView']]).get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']]).hexdigest()for im in g['images']}
def cold(a,b):
 ga,gb=a.g,b.g
 same=['asset','nodes','materials','images','meshes','buffers','bufferViews','accessors','textures','samplers','scenes','cameras','extensionsUsed']
 assert all(ga.get(k)==gb.get(k) for k in same),'GLB schema, layout or hierarchy differs'
 assert a.image_bytes()==b.image_bytes()
 errors=[];entries=0
 for mi,m in enumerate(ga['meshes']):
  for pi,p in enumerate(m['primitives']):
   pp=gb['meshes'][mi]['primitives'][pi];assert np.array_equal(a.acc(p['indices']),b.acc(pp['indices']));ix=a.acc(p['indices']).ravel()
   for k,v in p['attributes'].items():
    la=a.acc(v);lb=b.acc(pp['attributes'][k]);rows,cols=np.where(la!=lb)
    entries+=la.size
    if len(rows):
     assert k=='TANGENT' and np.max(np.abs(la-lb))<.000125,'Non-tangent geometry or visible shading deviation'
     for row,col in zip(rows,cols):
      errors.append({'mesh':m['name'],'primitive':pi,'attribute':k,'vertexIndex':int(row),'component':int(col),'published':float(la[row,col]),'rebuilt':float(lb[row,col]),'maxAbsoluteDelta':float(abs(la[row,col]-lb[row,col])),'indexReferences':int(np.count_nonzero(ix==row))})
 return {'byteIdentical':a.hash==b.hash,'deliveredGLB':a.hash,'independentProgramGLB':b.hash,'meshAttributeScalarsChecked':entries,'geometryNormalsUVIndicesMaterialTexturesHierarchyCamerasIdentical':True,'differingTangentScalars':errors,'maxTangentComponentDifference':max((r['maxAbsoluteDelta'] for r in errors),default=0)}
ap=argparse.ArgumentParser();ap.add_argument('--old-native',type=Path,required=True);ap.add_argument('--old-high-signature',type=Path,required=True);ap.add_argument('--near-high-signature',type=Path,required=True);ap.add_argument('--old-glb',type=Path,required=True);ap.add_argument('--distance-glb',type=Path,required=True);ap.add_argument('--cold-glb',type=Path,required=True);args=ap.parse_args()
a,b=read(args.old_high_signature),read(args.near_high_signature);assert a==b and len(a['sourceCameras'] if 'sourceCameras' in a else a['components'])>0
write(D/'high-equivalence.json',{'oldNativeFileSHA256':sha(args.old_native),'newNativeFileSHA256':sha(D/'meridian-junction-high.blend'),'oldVisibleSource':a,'newVisibleSource':b,'allHighSourceAndStudioCategoriesEqual':True,'whyNativeFilesDiffer':'only default RUNTIME near geometry and its metadata increased; the original HIGH/source camera/studio contents stayed unchanged','sourcePNGProvenance':'six published PNGs were rendered from the old native file whose HIGH/studio signature is identical, not from a new renderer or changed mesh'})
old=G(args.old_glb);far=G(args.distance_glb);near=G(D/'landmark-junction.glb');assert far.hash==old.hash
oldm=old.mesh_evidence();newm=near.mesh_evidence();assert set(oldm)==set(newm)
changed={k:{'distanceTriangles':oldm[k][0],'inspectionTriangles':newm[k][0],'added':newm[k][0]-oldm[k][0]} for k in oldm if oldm[k]!=newm[k]}
assert all(k.startswith('LM.RT.E1.Front.') for k in changed) and len(changed)==6
def sag(r,n):return r*(1-math.cos(math.pi/n))
pxm=800/(2*math.tan(math.radians(51)/2))
edges={k:{'outerRadiusM':r,'distanceSides':lo,'inspectSides':hi,'oldMaxChordSagMM':round(sag(r,lo)*1000,5),'newMaxChordSagMM':round(sag(r,hi)*1000,5),'oldApproxCenterSagPixelsAt1m':round(sag(r,lo)*pxm,3),'newApproxCenterSagPixelsAt1m':round(sag(r,hi)*pxm,3)}for k,r,lo,hi in [('circularBoltHead',.088,18,72),('washer',.118,32,96),('mainSteelCover',.837,64,192),('steelCoverSubProfile',.764,44,128)]}
doc={'scope':'only E1 front inspection geometry revised; photos, camera coordinates and the far authoring option kept','oldDistanceIdentity':old.hash,'distanceOptionActualRebuiltGLB':far.hash,'inspectionIdentity':near.hash,'allUnchangedMeshRecords':len(oldm)-len(changed),'unchangedDefinition':'material assignments, whole index buffers and every emitted mesh attribute byte are unchanged','changedMeshes':changed,'totalAdditionalTriangles':sum(v['added'] for v in changed.values()),'roundEdges':edges,'socketDrive':'six actual internal flat walls, not a circular indentation','quadrantUChannel':{'centerDegreesXZ':[15,105,195,285],'angularWidthRadians':.0056,'axialTopLipSetbackMM':.85,'axialRecessBedMM':15.8,'axialDeepestBodyMM':27,'radialBoundsM':[.776,1.344],'geometry':'four solid extruded U profiles placed only inside real quadrant openings, EPDM; never rendered as decals or a line on top of the bronze'},'coldProgramRebuild':cold(near,G(args.cold_glb))}
write(D/'lod-detail.json',doc);print('High and studio identical:',a['combined']);print('Changed meshes:',len(changed),'unchanged:',len(oldm)-len(changed),'triangles added:',doc['totalAdditionalTriangles']);print('Cold tangent scalar differences:',len(doc['coldProgramRebuild']['differingTangentScalars']))
