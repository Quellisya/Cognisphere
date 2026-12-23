"""Original Cognisphere surface kit 0.1.0. CPU field generator, no downloads or photo inputs.
Run: python -B generate_maps.py [--out output] .  Programme is editable; maps are exports.
Project license: see root LICENSE (Apache-2.0). Python 3, NumPy, Pillow.
"""
from pathlib import Path
import argparse,hashlib,json,math,platform,sys
import numpy as np
from PIL import Image,__version__ as pillow_v
HERE=Path(__file__).resolve().parent;N=512;SIZE=1.;VERSION='0.1.0'
# id: role, source sRGB hex, roughness center, metallic center, relief m, amplitude of color variation
REC={
'M02':('mineral-foundation','9ca8a3',.67,.00,.00089,.070),
'M03':('bone-mineral-enamel','e9deca',.32,.01,.00024,.025),
'M05':('graphite-powdercoat','263841',.44,.03,.00040,.045),
'M06':('brushed-steel','9faeaf',.29,.94,.00029,.038),
'M07':('satin-bronze-sleeve','ae8760',.35,.88,.00030,.037),
'M08':('smoked-teal-laminate','24535d',.19,.01,.000072,.019),
'M09':('jade-secondary-shell','40717a',.35,.04,.00029,.035),
'M10':('amber-local-marker','eeb368',.26,.00,.00009,.019)}
CHANNEL={'basecolor':{'role':'intrinsic base color, no shadows or highlights','encoding':'sRGB','packing':'RGB'},'normal':{'role':'tangent-space normal; +X +Y +Z, unit pre-quantization','encoding':'linear data','packing':'OpenGL +Y, blue is out; normalTexture.scale=1'},'orm':{'role':'surface factors','encoding':'linear data','packing':'R=micro AO (near white), G=roughness, B=metallic; glTF metallic/roughness factors=1'}}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def srgb_to_linear(v):return np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4)
def linear_to_srgb(v):return np.where(v<=.0031308,12.92*v,1.055*np.maximum(v,0.)**(1/2.4)-.055)
def rgb(s):return np.array([int(s[i:i+2],16)/255 for i in [0,2,4]])
def output(a):return np.uint8(np.floor(np.clip(a,0,1)*255+.5))
def field(u,v,kx,ky,seed):
 rng=np.random.Generator(np.random.PCG64(seed));g=rng.uniform(-1,1,(ky,kx));X=u*kx;Y=v*ky;ix=np.floor(X).astype(np.int32);iy=np.floor(Y).astype(np.int32)
 fx=X-ix;fy=Y-iy;fx=fx**3*(fx*(fx*6-15)+10);fy=fy**3*(fy*(fy*6-15)+10);a=g[iy%ky,ix%kx];b=g[iy%ky,(ix+1)%kx];c=g[(iy+1)%ky,ix%kx];d=g[(iy+1)%ky,(ix+1)%kx]
 return (a+(b-a)*fx)*(1-fy)+(c+(d-c)*fx)*fy
def synth(k,u,v):
 idx=int(k[1:]);seed=3701+137*idx
 role,c,r,m,h,ar=REC[k]
 a=field(u,v,7,9,seed);b=field(u,v,28,31,seed+1);grain=field(u,v,112,101,seed+2)
 floor=.34*a+.39*b+.27*grain;micro=.68*grain+.32*field(u,v,164,151,seed+3)
 if k in ('M06','M07'):
  # Long axis U; micron-scale physics is represented by resolvable grooves, not simulated literally.
  streak=.50*field(u,v,4,114,seed+4)+.31*field(u,v,9,188,seed+5)+.19*np.sin(math.tau*(103*v+u*.0+0.33*np.sin(math.tau*(2*u+v))))
  texture=.75*streak+.25*floor;H=h*(1.60*streak+.16*b+.09*grain);rough=r+.10*streak+.032*b+.014*a;met=m+.012*b
 elif k in ('M08','M10'):
  texture=.75*floor+.25*a;H=h*(.53*b+.20*grain);rough=r+.021*b+.012*a;met=m+0*a
 else:
  p=np.maximum(0.,-micro-.19)**2
  texture=.52*floor+.32*micro-.48*p;H=h*(.57*b+.59*micro-1.3*p);rough=r+.064*micro+.039*b+.025*a;met=m+.008*grain if m>.0 else 0*a
 if k=='M02':H+=h*.48*field(u,v,43,47,seed+9);rough+=.035*grain
 ao=1.-np.minimum(.075,np.maximum(0.,-texture-.23)*(.13 if k=='M02' else .043))
 albedo=linear_to_srgb(srgb_to_linear(rgb(c))[None,None,:]*(1+ar*texture[...,None]))
 return albedo,H,np.stack([ao,rough,np.broadcast_to(met,ao.shape)],axis=-1)
def normals(H):
 # Image top points to +V. One tile covers one physical metre.
 sx=(np.roll(H,-1,1)-np.roll(H,1,1))*N/(2*SIZE);sy=(np.roll(H,1,0)-np.roll(H,-1,0))*N/(2*SIZE)
 n=np.stack([-sx,-sy,np.ones_like(sx)],-1);n/=np.linalg.norm(n,axis=-1,keepdims=True)
 return n*.5+.5
def make(out):
 out=Path(out);(out/'maps').mkdir(parents=True,exist_ok=True);(out/'variants').mkdir(exist_ok=True)
 u,v=np.meshgrid((np.arange(N)+.5)/N,1.-(np.arange(N)+.5)/N);manifest={'id':'cognisphere.surface-kit','version':VERSION,'original_design':'Project-created from periodic mathematical fields; no imported art, scans, or third-party imagery. See repository LICENSE.','generator_sha256':sha(Path(__file__)),'software':{'python':platform.python_version(),'numpy':np.__version__,'Pillow':pillow_v},'size_px':[N,N],'texels_per_m':512,'uv':'TEXCOORD_0: +U follows long physical brush; one repeat=1.0 metre both axes. No embedded lamp or wetness; repeat/linear/trilinear.','channels':CHANNEL,'materials':{},'variants':{}}
 def png(rel,arr):
  f=out/rel;im=Image.fromarray(output(arr));im.save(f,format='PNG',compress_level=7,optimize=False);return {'file':rel,'sha256':sha(f),'bytes':f.stat().st_size}
 for k,(role,c,r,m,h,ar) in REC.items():
  color,H,orm=synth(k,u,v);n=normals(H)
  maps={nm:png('maps/'+k+'_'+nm+'.png',arr) for nm,arr in [('basecolor',color),('normal',n),('orm',orm)]}
  manifest['materials'][k]={'role':role,'nominal_srgb_hex':'#'+c.upper(),'nominal_roughness':r,'nominal_metallic':m,'maps':maps,'nominal_ior':1.48 if k in ('M08','M10') else 1.5,'optional_transmission':.15 if k=='M08' else 0,'optional_emissive_strength':.30 if k=='M10' else 0}
  if k=='M06':
   # Deliberately single, clamp-only strip; polish never distributed around every metal piece.
   mask=np.exp(-np.maximum(0,abs(u-.5)-.16)**2/.0045-(v-.53)**2/.0014)*np.clip(1+.25*field(u,v,16,51,4011),0,1)
   mask[:5,:]=mask[-5:,:]=mask[:,:5]=mask[:,-5:]=0
   worn=orm.copy();worn[...,1]=np.clip(orm[...,1]*(1.-.47*mask),.1,1);wcol=linear_to_srgb(srgb_to_linear(color)*(1.+.032*mask[...,None]));wn=normals(H*(1-.42*mask))
   mp={nm:png('variants/M06_contact_'+nm+'.png',a) for nm,a in [('basecolor',wcol),('normal',wn),('orm',worn)]}
   manifest['variants']['M06_contact']={'use':'single named high-contact coupon, one metre square, CLAMP_TO_EDGE; not for arbitrary facade or all thresholds','maps':mp,'mask':png('variants/M06_contact_mask.png',mask),'full_contact_roughness_multiplier':.53,'height_response':.58,'weather_baked':False}
 (out/'family.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 print('wrote',len(REC),'original families, 28 PNG files to',out)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--out',type=Path,default=HERE);make(a.parse_args().out)
