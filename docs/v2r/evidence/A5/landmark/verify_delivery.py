"""Check or record this lane's deliverables; never renders, changes input art, or contacts a service."""
import argparse,hashlib,json,struct,sys
from pathlib import Path
D=Path(__file__).resolve().parent
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
 return h.hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
gl='landmark-junction.glb';native='meridian-junction-high.blend';shots=['source-'+v+'.png' for v in ('v08-front','v08-oblique','ring-splice','core-port','service-context','assembly')]
files=['README.md','build.py','geom_ops.py','scaffold.py','bearing.py','finishes.py','calibrated_uv.py','bevel-uv.cal','export_runtime.py','inspect_glb.py','render_source.py','verify_delivery.py','high_signature.py','lod_evidence.py','high-equivalence.json','lod-detail.json',gl,native,'cameras.json','modules.json','glb-audit.json','reproduction.json']+shots
ap=argparse.ArgumentParser();ap.add_argument('--native-reexport',type=Path);ap.add_argument('--from-program-output',type=Path);args=ap.parse_args()
if bool(args.native_reexport)!=bool(args.from_program_output):ap.error('For a new proof supply both independent outputs; without either, verify the existing proof.')
if args.native_reexport:
 h=sha(D/gl);m=read(D/'modules.json');a=read(D/'glb-audit.json');assert a['sha256']==h and a['independentExportIdentical']
 nr=sha(args.native_reexport);pg=sha(args.from_program_output/gl);pc=sha(args.from_program_output/'cameras.json');pm=sha(args.from_program_output/'modules.json')
 lod=read(D/'lod-detail.json');cold=lod['coldProgramRebuild'];hi=read(D/'high-equivalence.json')
 assert nr==h and pg==cold['independentProgramGLB'] and cold['deliveredGLB']==h and cold['geometryNormalsUVIndicesMaterialTexturesHierarchyCamerasIdentical'] and cold['maxTangentComponentDifference']<.000125 and pc==sha(D/'cameras.json') and pm==sha(D/'modules.json') and hi['newNativeFileSHA256']==sha(D/native)
 assert a['trianglesWithZeroUVArea']==0 and not a['noTexcoordMeshes'] and not a['missingTangentsOn']
 imgs={}
 for f in shots:
  dat=(D/f).read_bytes();assert dat[:8]==b'\x89PNG\r\n\x1a\n' and dat[12:16]==b'IHDR';w,h1=struct.unpack('>II',dat[16:24]);assert (w,h1)==(1280,800);assert b'IEND' in dat[-12:];imgs[f]={'size':[w,h1],'sha256':sha(D/f)}
 assert len({i['sha256'] for i in imgs.values()})==6
 write(D/'reproduction.json',{
  'asset':'landmark.ai.core.ring-bay@0.1.0','scope':'A5 source, self-contained export and same-view source evidence; not G0, physics or measured realtime framerate',
  'environment':{'OS':'Windows','Blender':'5.3.1 (6dba84d904e6)','sourceRenderer':'Cycles OptiX','renderDevice':'NVIDIA GeForce RTX 5070 Laptop GPU','CPUThreadCap':2,'samples':32,'viewTransform':'AgX + None, 0 EV','isolatedInputsOnly':True},
  'nativeReexport':{'inputs':[native,'export_runtime.py'],'emptyOutputAtStart':True,'externalTextureFoldersProvided':False,'authorTestPythonSocketAudit':'getaddrinfo, connect, bind, sendto denied; not an operating-system-wide air gap','sourceFileSHA256':sha(D/native),'deliveredGLBSHA256':h,'newGLBSHA256':nr,'byteIdentical':nr==h},
  'fromAuthorProgram':{'inputs':['authoring *.py','bevel-uv.cal','../materials/blender_materials.py','../materials/family.json','../materials/maps/','../materials/variants/'],'nativeFileSupplied':False,'previousGLBSupplied':False,'UVCalibrationIsSourceArt':'canonical values for only 4 original runtime bevel charts; position, topology and near-equality checked, no third-party input or model geometry','newGLBSHA256':pg,'newCamerasSHA256':pc,'newModulesSHA256':pm,'allThreeByteIdentical':(pg==h),'camerasAndModulesByteIdentical':True,'coldGeometryAndShadingDetails':'lod-detail.json','maxTangentComponentDifference':cold['maxTangentComponentDifference'],'nativeSerializationByteGuarantee':False},
  'scenes':{'highMeshObjects':m['high']['meshObjects'],'highTriangles':m['high']['evaluatedTriangles'],'runtimeMeshObjects':a['meshNodes'],'runtimeTriangles':a['trianglesInstanced'],'uvDegenerateRuntimeTriangles':a['trianglesWithZeroUVArea'],'firstHitDistancesMetres':{r['id']:r['runtimeFirstSurfaceM'] for r in a['firstHits']}},
  'sourceViews':imgs,'unproven':['engine selection','comprehensive product performance','G0 sign-off','structural strength','dynamic simulation']})
 manifest={'algorithm':'SHA-256','scope':'all delivered files in this lane except this self-referential manifest','files':{f:{'bytes':(D/f).stat().st_size,'sha256':sha(D/f)} for f in files}};write(D/'sha256.json',manifest)
manifest=read(D/'sha256.json');assert set(manifest['files'])==set(files)
for f in files:
 rec=manifest['files'][f];assert rec['bytes']==(D/f).stat().st_size and rec['sha256']==sha(D/f),f
print('A5 landmark: '+str(len(files))+' verified files plus sha256.json; GLB '+sha(D/gl))
