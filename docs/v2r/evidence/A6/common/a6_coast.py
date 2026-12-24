"""A6 full-scale, original coast/street stress fixture. glTF +Y, +X E, -Z N; metres."""
from pathlib import Path
from math import *
import json,random,sys
import numpy as np
from a6_gltf import GLB,Faces,unit,block,footprint,prism,hilltex
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'A4'/'city'))
import city_layout as A4

def ground(x,z):return A4.height(x,-z)
def shore(x):return -A4.coast(x)
def lerp(a,b,t):return tuple(i+(j-i)*t for i,j in zip(a,b))
def step(x):return max(0,min(1,x))
def place_material(g):
 f=hilltex();tx={k:g.tex('A6.'+k,b) for k,b in f.items()}
 def m(name,lin,r,m=0,em=None,**e):return g.mat(name,lin,r,m,em,**e)
 m('A6.01.bay-basalt',(1,1,1),.81,0,kind='landscape with wet intertidal gradient; vertex colors linear')
 water=m('A6.02.tidal-water',(.032,.092,.115),.19,.27,weather='night, perturbed tideline and physical normals; image-based environment and local specular, not SSR')
 water['normalTexture']={'index':tx['WATER_NORMAL'],'scale':.48}
 p=m('A6.03.wet-paving',(1,1,1),1,0,metresPerTile=4,weather='wetted patches in linear roughness channel; no prelit emulation')
 p['pbrMetallicRoughness']['baseColorTexture']={'index':tx['QUAY_COLOR']};p['normalTexture']={'index':tx['QUAY_NORMAL'],'scale':.67};p['pbrMetallicRoughness']['metallicRoughnessTexture']={'index':tx['QUAY_ORM']};p['occlusionTexture']={'index':tx['QUAY_ORM']}
 for n,c,r,metal in [
 ('A6.04.tidelock-stone',(.22,.266,.264),.59,.04),('A6.05.salt-white',(.57,.595,.52),.52,.07),
 ('A6.06.ribbed-graphite',(.075,.119,.139),.39,.46),('A6.07.mineral-teal',(.105,.245,.247),.36,.49),
 ('A6.08.blue-storm-zinc',(.205,.304,.333),.34,.57),('A6.09.storm-glass',(.054,.133,.15),.20,.38),
 ('A6.10.brushed-trim',(.338,.412,.403),.30,.69),('A6.11.tide-scrub',(.081,.121,.096),.88,0),
 ('A6.12.cedar-mist',(.093,.16,.138),.85,0),('A6.13.wood-spar',(.124,.135,.121),.83,.02),
 ('A6.14.sand-light',(.386,.311,.197),.60,.08),('A6.15.blue-stone',(.247,.283,.31),.52,.08)]:m(n,c,r,metal)
 m('A6.16.occupied-honey',(.28,.165,.07),.42,.04,[.86,.50,.19],role='local office interior; not an individual light')
 m('A6.17.occupied-ice',(.175,.27,.27),.42,.04,[.29,.51,.52],role='local stacked workspace; not an individual light')
 m('A6.18.lantern-ceramic',(.38,.27,.15),.36,.06,[1,.68,.35],role='quay lantern')
 return list(g.matids)
def cellgrid(f,xs,zs,yfn,period,colfn=None):
 v=[];uv=[];norm=[];colors=[];idx=[]
 for iz,z in enumerate(zs):
  for ix,x in enumerate(xs):
   h=yfn(x,z);v.append((x,h,z));norm.append(unit((-(yfn(x+.5,z)-yfn(x-.5,z)),1,-(yfn(x,z+.5)-yfn(x,z-.5)))));uv.append((x/period,z/period));colors.append((1,1,1) if colfn is None else colfn(x,z,h))
 for j in range(len(zs)-1):
  for i in range(len(xs)-1):
   k=j*len(xs)+i;idx.extend((k,k+len(xs),k+1,k+1,k+len(xs),k+len(xs)+1))
 f.grid(v,norm,uv,colors,idx)
def terrain(g,mats):
 geo=g.group('A6_COAST_TERRAIN',{'a6Shadow':'receive','protected':True,'category':'terrain','coordinates':'A4 shoreline/relief height function; spacing 12m central / 23m distant'})
 stone=geo[mats[0]]
 def color(x,z,h):
  dist=shore(x)-z;slope=abs(ground(x+1,z)-ground(x-1,z))*.5+abs(ground(x,z+1)-ground(x,z-1))*.5
  sediment=step((30-abs(dist))/32)*.8
  brush=step((h-18)/110)*step((.97-slope)/.7)
  l=.04*cos(.034*x+.081*z)+.03*sin(.054*x-.021*z)+.025*sin(.19*x+.07*z);ridge=step((h-110)/180)*.08
  base=(.163+l,.216+l,.199+l);turf=(.084+l*.55,.132+l*.77,.115+l*.7);sand=(.31+l,.298+l,.22+l)
  return np.clip(np.array(lerp(lerp(base,turf,brush),sand,sediment))+ridge,.024,.8)
 xs=sorted(set([*range(-1152,-408,24),*range(-408,409,12),*range(432,1153,24)]))
 zs=sorted(set([*range(-1056,-384,24),*range(-384,313,12),*range(336,913,24)]))
 cellgrid(stone,xs,zs,ground,60,color)
 # Parametric clipped ocean: it never lies on the inland civic plain. Geometric swell amplitude <=12cm.
 water=g.group('A6_WATER_SURFACE',{'a6Shadow':'receive','protected':True,'category':'tidal-water','waterLevelM':0,'reflection':'image-based and direct local light; not planar tracing'})[mats[1]]
 v=[];nn=[];uv=[];idx=[];nx=157;nz=70
 def wave(x,z):return .057*sin(x*.075+z*.091)+.033*sin(-x*.131+z*.073)+.023*cos(z*.173+x*.059)
 for j in range(nz):
  t=j/(nz-1)
  for i in range(nx):
   x=-1250+2500*i/(nx-1);s=shore(x);z=s+(1300-s)*t
   v.append((x,wave(x,z)-.13*exp(-t*80),z));nn.append(unit((-(wave(x+.5,z)-wave(x-.5,z)),1,-(wave(x,z+.5)-wave(x,z-.5)))));uv.append((x/7.,z/7.))
 for j in range(nz-1):
  for i in range(nx-1):
   k=j*nx+i;idx.extend((k,k+nx,k+1,k+1,k+nx,k+nx+1))
 water.grid(v,nn,uv,[(1.,1.,1.)]*len(v),idx)
 return (len(xs),len(zs),nx,nz)
def yzroof(f,x0,x1,x2,h0,h1,h2,zn,zs,ground0=0):
 # actual double-faced solid sheets and visible roof edges; z positive is south frontage.
 for a,b,ha,hb in [(x0,x1,h0,h1),(x1,x2,h1,h2)]:
  ha+=ground0;hb+=ground0; pp=[(a,ha,zn),(a,ha,zs),(b,hb,zs),(b,hb,zn)]
  f.poly(pp);lo=[(x,y-.37,z) for x,y,z in pp]
  f.poly(lo[::-1])
  for i in range(4):j=(i+1)%4;f.poly([pp[i],lo[i],lo[j],pp[j]])
def lamp(post,em,x,ht,z,h):
 block(post,x,ht,z,.33,h,.33);block(post,x,ht+h-.2,z+.37,.35,.22,1.15)
 block(em,x,ht+h-.46,z+.75,.54,.24,.68)
def build(out_dir):
 out_dir=Path(out_dir).resolve();out_dir.mkdir(parents=True,exist_ok=True)
 if any((out_dir/name).exists() for name in ('arclight-tidebay.glb','city-layout.json')):raise FileExistsError('Choose an empty output directory; no existing baseline is overwritten.')
 rng=random.Random(620118);g=GLB();m=place_material(g);dims=terrain(g,m)
 roads=g.group('A6_WET_STREETS',{'category':'wet-paver','protected':True,'a6Shadow':'receive','tilesM':4})
 quay=g.group('A6_QUAY_AND_PIERS',{'category':'harbor-structure','protected':True,'a6Shadow':'both'})
 lamps=g.group('A6_BEACON_HOUSINGS',{'category':'street-structure','protected':True,'a6Shadow':'both'})
 lights=g.group('A6_LANTERN_EMITTERS',{'category':'emissive','a6Shadow':'none'})
 # Axial processional way and branch ribbons, with raised curbs; no overlapping paving at junctions (different y).
 block(roads[m[2]],0,.028,120,15,.14,110)
 for j,z in enumerate([-242,-170,-97,-53,65,116,153]):
  w=760 if z<0 else (635 if z<130 else 453)
  gap=64 if abs(z)<65 else 0
  for lo,hi in [(-w/2,-gap),(gap,w/2)] if gap else [(-w/2,w/2)]:
   block(roads[m[2]],(lo+hi)/2,.17+j*.006,z,hi-lo,.045,6.9 if j%3 else 9.3)
 for x in [-330,-232,-151,-76,77,153,230,330]:
  x1=x
  for a,b in [(-270,-172),(-165,-101),(-93,-57),(-49,60),(70,111),(121,149)]:
   if abs(x)<100 and a==-49:continue
   block(roads[m[2]],x1,.087,(a+b)/2,5.3,.052,b-a)
 # Quay deck follows the *actual* asymmetric coast knots; both stone retaining face and lower fenders are geometry.
 quaypos=[]
 for i in range(132):
  x0=-440+i*7.;x1=x0+7;z0=shore(x0);z1=shore(x1); y0=ground(x0,z0-3)+.82; y1=ground(x1,z1-3)+.82
  p=[(x0,y0,z0-4.6),(x0,y0,z0+1.8),(x1,y1,z1+1.8),(x1,y1,z1-4.6)]
  roads[m[2]].poly(p);quay[m[3]].poly([p[1],(x0,y0-2,z0+1.8),(x1,y1-2,z1+1.8),p[2]])
  if i%3==0:
   quaypos.append([x0,z0]);block(quay[m[5]],x0,y0-1.05,z0+2.05,.55,1.20,.51)
   lamp(lamps[m[5]],lights[m[17]],x0,y0,z0-3.9,3.65)
 for x,length in [(-254,31),(-182,58),(-104,27),(68,35),(130,62)]:
  z=shore(x)+length/2
  block(quay[m[3]],x,.22,z,6.6,.48,length);block(roads[m[2]],x,.71,z,6.3,.085,length-.32)
  for j in range(4):
   for sgn in [-1,1]:block(quay[m[5]],x+sgn*2.72,-2.75,shore(x)+3+j*(length-6)/3,.68,3.0,.69)
  lamp(lamps[m[5]],lights[m[17]],x,.79,z+length*.5-2,4.8)
 # Per district, ordinary structural mesh sets are protected; separate sets have only distant trim, not removals in Q0..3.
 gg=[g.group('A6_STRUCTURE_'+s,{'category':'building','protected':True,'a6Shadow':'both'}) for s in ['WEST','NORTH','EAST','WATERFRONT']]
 windows=g.group('A6_WINDOW_LANTERNS',{'category':'lit-windows','a6Shadow':'none'})
 far=[g.group('A6_FAR_DECOR_'+str(i),{'category':'secondary-roof-detail','protected':False,'a6Shadow':'both'}) for i in range(4)]
 plants=g.group('A6_RIDGE_CEDARS',{'category':'vegetated relief','protected':True,'a6Shadow':'both'})
 lots=[]; typ=['courtyard','saw-roof','stack','arch-house','terrace']; reserve=[]
 for iz in range(13):
  for ix in range(24):
   x=-405+35.2*ix+rng.uniform(-3.1,3.1);z=-298+37.3*iz+rng.uniform(-2.9,2.9)
   if z>shore(x)-16 or x*x+z*z<85**2 or (abs(x-100)<21 and abs(z-50)<19) or (abs(x-225)<24 and abs(z+75)<20) or (abs(x)<18 and z>60):continue
   # Reserved east-west and N/S avenues. Small strips extend outside large lots but no visible buildings are on a street.
   for road in [-242,-170,-97,-53,65,116,153]:
    if abs(z-road)<10:z+=10.5 if z>=road else -10.5;break
   for road in [-330,-232,-151,-76,77,153,230,330]:
    if abs(x-road)<9:x+=10.2 if x>=road else -10.2;break
   if abs(x-100)<22 and abs(z-50)<20:continue
   w=rng.uniform(12,21);d=rng.uniform(11,19);h=rng.uniform(8.8,20.2)+(15 if (ix+iz*2)%8==0 else 0)+(14 if (ix*7+iz)%23==0 else 0)
   if (ix,iz) in ((4,3),(17,3),(20,6)):h+=21.
   if x*x+z*z<110**2:h=min(h,20.)
   code=rng.randrange(5);hh=ground(x,z);district=3 if z>70 else 0 if x<-91 else 2 if x>100 else 1
   bb=gg[district];baseMat=m[[4,14,3,4,6][(iz+ix*3)%5]];roof=m[[7,6,5][(ix+iz)%3]];ww=m[8];body=bb[baseMat]
   block(bb[m[3]],x,hh-.21,z,w+.74,.9,d+.8,clip=1.7); y=hh+.69
   if code in (0,3):
    prism(body,footprint(x,z,w,d,0,min(w,d)*(.08 if code==0 else .19)),y,y+h*.72,.99)
    prism(bb[ww],footprint(x,z,w*.94,d*.92,0,1.7),y+h*.72,y+h*.86)
    prism(bb[roof],footprint(x,z,w*.99,d*.98,0,1.7),y+h*.86,y+h*.93,.975)
    block(body,x,y+h*.91,z,w*.65,h*.10,d*.58,clip=.8)
   elif code==1:
    block(body,x,y,z,w,h*.74,d)
    for k in range(3):
     a=x-w/2+k*w/3;b=a+w/3;yzroof(bb[roof],a,a+.65*w/3,b,h*.74,h,h*.8,z-d*.53,z+d*.54,y)
   elif code==2:
    prism(body,footprint(x,z,w,d,0,3.0),y,y+h*.53,.98)
    prism(bb[ww],footprint(x,z,w*.83,d*.85,0,1.7),y+h*.53,y+h*.83,.94)
    block(bb[roof],x+1,y+h*.83,z,w*.60,h*.17,d*.71,clip=1.9)
   else:
    for k in range(3):
     scale=1-k*.18
     block(body if k!=1 else bb[roof],x+1.22*k,y+k*h/3,z-k*.64,w*scale,h/3,d*scale,clip=1.0)
   # Real windows: southern walls and selected west returns; stagger windows vertically across occupied storeys.
   nh=max(2,int(min(h*.49/2.7,7)));nw=int(w/3.5)
   for floor in range(nh):
    for col in range(nw):
     if rng.random()<.48:continue
     cx=x-w*.34+(col+.25)*w*.67/max(1,nw-1); wy=y+1.8+floor*2.64; wz=z+d*.5+.043
     wx=.50+min(1.65,w/(nw+1)*.45); wh=.46 if code==3 else .63; pane=windows[m[15 if rng.random()<.55 else 16]]
     pane.poly([(cx-wx*.5,wy,wz),(cx+wx*.5,wy,wz),(cx+wx*.5,wy+wh,wz),(cx-wx*.5,wy+wh,wz)])
    if floor%2==0:
     xx=x-w*.505-.02;wz=z+d*.10;wh=.43
     windows[m[16]].poly([(xx,wy,wz-.9),(xx,wy,wz+.9),(xx,wy+wh,wz+.9),(xx,wy+wh,wz-.9)])
   if (iz+ix)%4==0 and abs(x)+abs(z)>170:
    blink=far[((ix+3*iz)//4)%4]
    block(blink[m[5]],x,y+h*.92,z,.31,h*.15+1,.31)
    block(blink[m[6]],x+2,y+h*.9,z+.7,1.9,.82,1.2)
   lots.append({'id':'port.%02d.%02d'%(ix,iz),'position':[round(x,4),round(hh,4),round(z,4)],'size':[round(w,4),round(h,4),round(d,4)],'type':typ[code],'district':district})
 # Concrete identity: three transverse folded bays. South front open for exact A5 entry (no proxy in front of it).
 hall=g.group('A6_FOLDLEAF_SHELL',{'category':'template-support','protected':True,'a6Shadow':'both','stableId':'generic.foldleaf.library','localSubject':'matrix math demonstration, not E17'})
 block(hall[m[3]],100,-.065,50,24,.975,20,clip=.42)
 for h,w,x in [(6.3,.25,89.82),(6.4,.25,110.18)]:block(hall[m[14]],x,.91,50,w,h,14.60)
 block(hall[m[14]],100,.91,42.60,20.38,6.4,.31)
 for a,b,c,h0,h1,h2 in [(-10.64,-7,-3.30,6.72,9.70,7.02),(-3.71,1.20,4.29,10.12,15.55,10.44),(3.88,7.30,10.64,7.12,10.48,6.86)]:
  yzroof(hall[m[7]],100+a,100+b,100+c,h0,h1,h2,41.98,57.75,0)
 for x in [98.47,99.29]:block(hall[m[5]],x,13.2,44.8,.21,4.8,1.39)
 for x in [96.37,104.14]:block(hall[m[8]],x,7.25,50,.22,3.0,14.80)
 # Original E17 flat-roof sibling landmark; keep it separate from portable Foldleaf and from civic rings.
 e=gg[2];block(e[m[3]],225,.02,-75,24,.74,20,clip=1.0);block(e[m[14]],225,.77,-76.4,14,8.4,11.4)
 for x in [-5,-3.2,-1.4,1.4,3.2,5]:block(e[m[7]],225+x,.9,-70.60,.25,8.3,.51)
 for j in [-1,1]:block(e[m[7]],225+j*9,.79,-75.8,3.7,4.46,9.2)
 for j in [-1,0,1]:block(e[m[5]],225+j*3.75,9.14,-76.4,1.68,.39,9.8)
 # Coastal pine silhouette pockets located on the actual elevated flanks, with sparse low salt scrub.
 for k in range(670):
  centre=rng.choice([(-625,-370),(-580,0),(-470,240),(550,-220),(585,156),(660,225),(-214,-471),(306,-550)])
  x=centre[0]+rng.gauss(0,69);z=centre[1]+rng.gauss(0,80);hh=ground(x,z)
  if hh<10 or z>shore(x)-5:continue
  ht=rng.uniform(3.1,11.7);rad=ht*rng.uniform(.19,.34); ang=rng.uniform(-pi,pi);nv=6
  loop=[(x+cos(ang-q*tau/nv)*rad,z+sin(ang-q*tau/nv)*rad) for q in range(nv)]
  prism(plants[m[12 if k%7 else 11]],loop,hh+ht*.12,hh+ht*.70,.23)
  loop=[(x+cos(ang-q*tau/nv)*rad*.62,z+sin(ang-q*tau/nv)*rad*.62) for q in range(nv)]
  prism(plants[m[11]],loop,hh+.53*ht,hh+ht,.045)
  if k%5==0:block(plants[m[12]],x,hh-.09,z,rad*.26,ht*.31,rad*.28)
 # Shore fog/mood is interface, not baked; blue stone and occupied windows are geometry as above.
 for group in g.groups.values():
  if m[2] in group:face=group[m[2]];face.uv=[(u/4.,v/4.) for u,v in face.uv]
 path=out_dir/'arclight-tidebay.glb';g.finish(path)
 out={'description':'Stress-block coast record (not the A7 city). Tile shore and heights sample the original A4 study.', 'coordinates':'RH +Y m, +X east -Z north','cellGridShape':dims,'buildingCount':len(lots),'occupiedLots':lots,'a4AnchorsGltf':{k:[x,ground(x,-n),-n] for k,(x,n) in A4.ANCHORS.items()},'glbNodes':{n['name']:n['extras'] for n in g.d['nodes']}}
 (out_dir/'city-layout.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
 return out

if __name__ == '__main__':
 import argparse
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--out-dir',type=Path,required=True)
 a=ap.parse_args()
 print('A6 reproducibility output:',build(a.out_dir)['buildingCount'],'occupied lots')
