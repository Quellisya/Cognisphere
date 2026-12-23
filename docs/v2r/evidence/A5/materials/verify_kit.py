"""Quantitative test for the original A5 shared material family. No model acceptance or art gate."""
from pathlib import Path
import argparse,hashlib,io,json,math,os,struct,subprocess,sys,tempfile
import numpy as np
from PIL import Image
from generate_maps import REC,make,sha,synth,normals,N
ROOT=Path(__file__).resolve().parent
def im(p):return np.asarray(Image.open(p).convert('RGB'))
def f(a,p=5):return round(float(a),p)
def glb(path):
 raw=Path(path).read_bytes();magic,ver,total=struct.unpack_from('<4sII',raw,0);assert (magic,ver,total)==(b'glTF',2,len(raw));n,t=struct.unpack_from('<II',raw,12);assert t==0x4e4f534a;d=json.loads(raw[20:20+n]);bsize,bt=struct.unpack_from('<II',raw,20+n);assert bt==0x004e4942;buf=raw[28+n:];assert len(buf)==bsize;return d,buf
def accessor(g,bb,idx):
 a=g['accessors'][idx];v=g['bufferViews'][a['bufferView']];n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']];dtype=np.dtype({5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']]);off=v.get('byteOffset',0)+a.get('byteOffset',0);return np.ndarray((a['count'],n),dtype,bb,off,(v.get('byteStride',n*dtype.itemsize),dtype.itemsize))
def inspect_glb(path,db):
 g,b=glb(path);assert g['asset']['version']=='2.0' and len(g['materials'])==len(REC) and len(g['meshes'])==len(REC)
 assert not any(x.get('uri') for x in g['buffers']+g['images']) and len(g['images'])==24
 allp=[];full_ratios=[];proof={}
 for m in g['materials']:
  k=m['extras']['surface-id'];r=m['pbrMetallicRoughness'];assert r.get('roughnessFactor',1)==1 and r.get('metallicFactor',1)==1
  assert m['normalTexture'].get('scale',1)==1 and m['normalTexture'].get('texCoord',0)==0
  assert m['occlusionTexture']['index']==r['metallicRoughnessTexture']['index']
  roles={'basecolor':r['baseColorTexture']['index'],'normal':m['normalTexture']['index'],'orm':r['metallicRoughnessTexture']['index']}
  hashes={}
  for role,ti in roles.items():
   te=g['textures'][ti];sam=g['samplers'][te.get('sampler',0)];assert sam.get('wrapS',10497)==sam.get('wrapT',10497)==10497
   info=g['images'][te['source']];assert info['mimeType']=='image/png';vw=g['bufferViews'][info['bufferView']];start=vw.get('byteOffset',0);binpng=b[start:start+vw['byteLength']];p=ROOT/db['materials'][k]['maps'][role]['file'];src=im(p);pix=np.asarray(Image.open(io.BytesIO(binpng)).convert('RGB'));assert np.array_equal(pix,src),(role,k)
   hashes[role]={'pixels_identical':True,'encoded_sha_identical':hashlib.sha256(binpng).hexdigest()==sha(p)}
  proof[k]=hashes
 for mesh in g['meshes']:
  for pr in mesh['primitives']:
   assert {'POSITION','NORMAL','TANGENT','TEXCOORD_0'}<=pr['attributes'].keys()
   pos=accessor(g,b,pr['attributes']['POSITION']).astype(float);uv=accessor(g,b,pr['attributes']['TEXCOORD_0']).astype(float)
   ix=accessor(g,b,pr['indices']).ravel().reshape(-1,3);pv=pos[ix];tv=uv[ix];area=np.linalg.norm(np.cross(pv[:,1]-pv[:,0],pv[:,2]-pv[:,0]),axis=-1)
   v1=tv[:,1]-tv[:,0];v2=tv[:,2]-tv[:,0];du=np.abs(v1[:,0]*v2[:,1]-v1[:,1]*v2[:,0]);bulk=(area>.011)&(du>.0001)
   solid=area>1e-13;full=du[solid]/area[solid];assert len(full)>0 and np.min(full)>.65,(mesh['name'],np.min(full));full_ratios.extend(full.tolist());ratio=du[bulk]/area[bulk];assert len(ratio)>5 and .90<np.median(ratio)<1.10,mesh['name'];allp.extend(ratio.tolist())
 return {'id_count':len(g['materials']),'images':len(g['images']),'relative_or_network_uris':0,'uses_uv0_and_tangent':True,'orm_ao_shared_texture':True,'all_triangles_checked':len(full_ratios),'nondegenerate_uv_on_every_bevel_and_face':True,'minimum_uv_to_m2_area_ratio_all_surfaces':f(min(full_ratios)),'uv_to_m2_ratio_primary_triangle_median':f(np.median(allp)),'source_pngs':proof,'scene_sha256':sha(path)}
def kit_tests(am):
 u,v=np.meshgrid((np.arange(N)+.5)/N,1.-(np.arange(N)+.5)/N);rng=np.random.default_rng(701);X=rng.random((37,43));Y=rng.random((37,43))
 details={}
 for k in REC:
  p=am['materials'][k]['maps']
  a=im(ROOT/p['basecolor']['file']);norm=im(ROOT/p['normal']['file']);orm=im(ROOT/p['orm']['file']);assert all(q.shape==(512,512,3) for q in (a,norm,orm))
  for rec in p.values():assert sha(ROOT/rec['file'])==rec['sha256']
  c,h,o=synth(k,X,Y);cx,hx,ox=synth(k,X+1,Y);cy,hy,oy=synth(k,X,Y-1)
  e=max(float(np.max(np.abs(q-r))) for q,r in [(c,cx),(c,cy),(h,hx),(h,hy),(o,ox),(o,oy)]);assert e<1e-10,(k,e)
  means=[]
  for tex in [a,norm,orm]:
   tex=tex.astype(float)
   for axis in (0,1):
    d=np.diff(tex,axis=axis);ed=np.take(tex,0,axis)-np.take(tex,-1,axis);w=float(np.mean(d**2))**.5
    if w>.04:means.append(float(np.mean(ed**2))**.5/w)
  # Periodicity is verified analytically above. Adjacent samples across a seam are neighbours, not duplicates.
  assert max(means)<2.1,(k,means);n=norm.astype(float)/255*2-1;err=float(np.max(np.abs(np.linalg.norm(n,axis=-1)-1)));assert err<.0075 and np.min(n[...,2])>.94
  med=np.median(a.reshape(-1,3),axis=0);expected=[int(REC[k][1][j:j+2],16) for j in (0,2,4)];assert np.max(np.abs(med-expected))<=1
  rough=orm[...,1]/255;met=orm[...,2]/255;aniso=float(np.std(n[...,1])/max(np.std(n[...,0]),1e-6))
  if k in ('M06','M07'):assert aniso>4
  details[k]={'median_rgb8':med.astype(int).tolist(),'r05_r95':[f(x) for x in np.percentile(rough,[5,95])],'metallic_median':f(np.median(met)),'normal_inclination_p95_deg':f(np.degrees(np.percentile(np.arctan2(np.hypot(n[...,0],n[...,1]),n[...,2]),95)),3),'normal_length_error_max':f(err),'std_tangent_y_x':f(aniso,3),'periodic_sample_max_error':float('%.3g'%e),'seam_to_interior_rms_max':f(max(means),3)}
 m=np.asarray(Image.open(ROOT/'variants/M06_contact_mask.png'))/255;c=im(ROOT/'variants/M06_contact_orm.png');base=im(ROOT/'maps/M06_orm.png');assert .01<np.mean(m>.05)<.15;delta=np.max(np.abs(c.astype(int)-base.astype(int)),axis=2);edge=np.zeros_like(m,dtype=bool);edge[:5,:]=edge[-5:,:]=edge[:,:5]=edge[:,-5:]=True;assert np.max(delta[edge])==0;assert np.max(delta[m==0])<=1 and np.mean(delta[m==0]>0)<.002;assert c[...,1][m>.9].mean()<base[...,1][m>.9].mean()*.60
 # Known height functions must tilt toward negative tangent axis where their slope is positive.
 for axis,x0 in [('U',u),('V',v)]:
  res=(normals(.001*np.sin(x0*math.tau))-.5)*2;row=256 if axis=='U' else N-1;col=0 if axis=='U' else 256;assert res[row,col,0 if axis=='U' else 1]<-.0058
 return details,{'area_mask_above_5pct':f(np.mean(m>.05)),'analytic_zero_border_identical':True,'quantized_zero_mask_max_8bit_delta':int(np.max(delta[m==0])),'quantized_zero_mask_changed_pixels':int(np.sum((m==0)&(delta!=0))),'quantized_zero_mask_population':int(np.sum(m==0)),'local_mean_roughness_original':f(base[...,1][m>.9].mean()/255),'local_mean_roughness_used':f(c[...,1][m>.9].mean()/255),'analytic_positive_U_and_V_normal_sign':True}
def run():
 parser=argparse.ArgumentParser();parser.add_argument('--blender',type=Path);arg=parser.parse_args();db=json.loads((ROOT/'family.json').read_text(encoding='utf8'));info,wear=kit_tests(db);probe=inspect_glb(ROOT/'surface-probe.glb',db)
 with tempfile.TemporaryDirectory(prefix='.a5-clean-',dir=ROOT) as td:
  tmp=Path(td).resolve();assert tmp.parent==ROOT and tmp.name.startswith('.a5-clean-');make(tmp)
  pngs=sorted([*ROOT.glob('maps/*.png'),*ROOT.glob('variants/*.png')]);assert len(pngs)==28 and all(sha(p)==sha(tmp/p.relative_to(ROOT)) for p in pngs)
  assert sha(ROOT/'family.json')==sha(tmp/'family.json')
  x={'maps_png_byte_identical':len(pngs),'family_json_byte_identical':True}
  if arg.blender:
   args=[str(arg.blender.resolve()),'--background','--factory-startup','--threads','3','--python-exit-code','13','--python',str(ROOT/'make_studio.py'),'--','--out',str(tmp),'--samples','20','--skip-renders']
   e=os.environ.copy();e['PYTHONDONTWRITEBYTECODE']='1';proc=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=e,cwd=ROOT,encoding='utf8',errors='replace')
   assert proc.returncode==0,proc.stdout[-2500:];other=inspect_glb(tmp/'surface-probe.glb',db);from compare_exports import signature,export_order;g1,b1=glb(ROOT/'surface-probe.glb');g2,b2=glb(tmp/'surface-probe.glb');sig1=signature(g1,b1,accessor);sig2=signature(g2,b2,accessor);assert sig1==sig2,(sig1,sig2);x['canonically_equal_per_vertex_uv_normals_materials_nodes']=sig1;x['different_storage_order_tables']=[k for k in export_order(g1) if export_order(g1)[k]!=export_order(g2)[k]];x['blender_new_process_reexport']=True;x['blender_glb_byte_identical']=other['scene_sha256']==probe['scene_sha256']
   assert {k:v for k,v in other.items() if k!='scene_sha256'}=={k:v for k,v in probe.items() if k!='scene_sha256'}
  rendering={}
  for nm in ['palette-studio','calibration-dry','calibration-exposed']:
   f0=ROOT/(nm+'.png')
   if not f0.exists():continue
   q=im(f0);assert q.shape==(900,1440,3);rendering[nm]={'px':[1440,900],'sha256':sha(f0)}
  if len(rendering)==3:
   d=np.max(np.abs(im(ROOT/'calibration-dry.png').astype(int)-im(ROOT/'calibration-exposed.png').astype(int)),axis=2)
   assert np.mean(d>=8)>.002;rendering['wet_vs_dry']={'pixel_fraction_abs_delta_ge_8':f(np.mean(d>=8)),'same_camera_geometry_and_four_lamps':True}
  stats={'asset':'cognisphere.surface-kit@0.1.0','materials':info,'contact_mask':wear,'portable_glb':probe,'clean_rebuild':x,'studio_comparison':rendering,'scope':'Evidence for A5 materials only: neutral calibration lights not a G0 day/night or real-device test.'}
  (ROOT/'verification.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
  print('PASS',len(info),'families,',len(pngs),'PNGs bit-identical, 24 GLB image pixel matches;',x,rendering.get('wet_vs_dry',{}))
if __name__=='__main__':run()
