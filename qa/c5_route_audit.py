"""Recompute C5 actual R06 orbit route clearance from recorded real camera,
actual stable business anchors, and frozen V2RNavigationLayers math. No GPU.
Conservative geometry clearance includes both visual rails and ribbon width.
Do not equate this CPU arithmetic receipt with an independent native draw.
"""
from pathlib import Path
from hashlib import sha256
from math import hypot,dist,sin,pi,tan,radians
import json,sys
src=Path(__file__).resolve().parents[1]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def subv(a,b):return tuple(x-y for x,y in zip(a,b))
def addv(a,b):return tuple(x+y for x,y in zip(a,b))
def mul(v,k):return tuple(x*k for x in v)
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def norm(v):return mul(v,1/dist(v,(0,)*len(v)))
def lerp(a,b,t):return addv(a,mul(subv(b,a),t))
def seg(a,b,c):
 d=subv(b,a);t=max(0,min(1,dot(subv(c,a),d)/dot(d,d))) if dot(d,d) else 0
 return dist(lerp(a,b,t),c)
def calc(A,B,obstacles,layer,scale=.35,steps=64):
 a=A[:2];b=B[:2];d=dist(a,b);axis=norm(subv(b,a));side=(-axis[1],axis[0]);canonical=-1 if axis[0]<-.001 or abs(axis[0])<=.001 and axis[1]<0 else 1
 tier={'relations':1,'jump':2,'learning':3,'candidates':4}[layer]
 gap=max(scale*2.05,min(.94,d*.052));preferred=1 if layer=='relations' else -canonical if layer in ('jump','candidates') else canonical
 amplitude=gap*(.88+.62*(tier-1));obs=[(p[:2],r+max(.15,scale*.6)+gap*.34*(tier-1)) for p,r in obstacles if dist(p[:2],a)>=r+.08 and dist(p[:2],b)>=r+.08]
 def attempt(sign):
  amount=amplitude;limit=max(18*scale,d*1.45,amplitude+gap*20)
  for i in range(100):
   if amount>limit:break
   rows=[addv(lerp(a,b,i/steps),mul(side,sign*amount*sin(pi*i/steps)**1.15)) for i in range(steps+1)]
   if all(all(seg(x,y,p)>=r for x,y in zip(rows,rows[1:])) for p,r in obs):return amount,rows
   amount+=gap*.30
 chosen=attempt(preferred)
 if not chosen or chosen[0]>max(d*.5,amplitude+gap*5):
  alt=attempt(-preferred)
  if alt and (not chosen or alt[0]+gap*.8<chosen[0]):chosen=alt
 assert chosen
 pts=[(*v,A[2]+(B[2]-A[2])*i/steps) for i,v in enumerate(chosen[1])]
 return pts,chosen[0]
def trim(points,start,end,r0,r1):
 def one(pts,anchor,r):
  i=next(i for i,p in enumerate(pts) if dist(p,anchor)>=r)
  if i==0:return pts
  lo=0;hi=1
  for j in range(16):
   t=(lo+hi)/2
   if dist(lerp(pts[i-1],pts[i],t),anchor)>=r:hi=t
   else:lo=t
  return [lerp(pts[i-1],pts[i],hi),*pts[i:]]
 return one(one(points,start,r0)[::-1],end,r1)[::-1]
def audit(receipt):
 record=json.loads(receipt.read_text('utf8'));row=next(x for x in record['timeline'] if x['step']=='actual_C5_original_celestials_three_forms_orbital_rails_four_semantic_layers')
 coords={k:tuple(map(float,v[2:])) for k,v in row['rawGalaxyCoordinates'].items()};A,B,C=(coords[f'galaxy-test-{i}'] for i in (0,1,4));core=(0.,0.,0.);R=1.62
 obs=[(core,R),*((v,1.82) for v in coords.values())]
 cam=row['initialCamera']['position'];target=row['initialCamera']['target'];width=float(row["canvasPx"]["width"]);height=float(row["canvasPx"]["height"]);f=height/(2*tan(radians(46)/2))
 def project(v):return (width/2+(v[0]-cam[0])*f/(cam[2]-v[2]),height/2-(v[1]-cam[1])*f/(cam[2]-v[2]))
 core_px=project(core);conservative_px=R*f/(cam[2]-R)
 def clearance(pts):
  return min(seg(x,y,core) for x,y in zip(pts,pts[1:])),min(seg(project(x),project(y),core_px) for x,y in zip(pts,pts[1:]))
 out=[];formal_rails=[]
 for layer,source,dest in [('relations',A,C),('jump',A,B),('learning',B,A),('learning',A,C),('candidates',B,C)]:
  full,bend=calc(source,dest,obs,layer);radius=min(1.65,dist(source[:2],dest[:2])*.23);pts=trim(full,source,dest,radius,radius)
  rows=[pts]
  if layer=='relations':
   rows=[]
   for sign in (-1,1):
    rail=[]
    for i,v in enumerate(pts):
     tang=subv(pts[min(i+1,len(pts)-1)],pts[max(i-1,0)])
     rail.append(addv(v,mul(norm(cross(tang,(0,0,1))),sign*.35*.43)))
    rows.append(rail)
   formal_rails=rows
  ribbon=.35*(.075 if layer=='candidates' else .10);c=[clearance(r) for r in rows]
  world=min(v[0] for v in c)-R-ribbon
  pixels=min(v[1] for v in c)-conservative_px-ribbon*f/(cam[2]-max(p[2] for p in pts)-ribbon)
  out.append(dict(layer=layer,start=source,end=dest,bend=bend,railCoreWorldClearance=world,screenConservativeGapPx=pixels,minimumRailDistanceFromCore=min(v[0] for v in c)))
 proof=dict(boundary='CPU recomputation of actual R06 real coordinates and camera; native screenshot separately proves apparent separation. Conservative sphere bound; not an exact per-art-pixel mask.',sourceFile='frontend/src/V2RNavigationLayers.ts',sourceSha=sha256((src/'frontend/src/V2RNavigationLayers.ts').read_bytes()).hexdigest(),coreRadius=R,camera=row['initialCamera'],canvas=[width,height],projectedCoreCenter=core_px,conservativeCoreRadiusPx=conservative_px,routes=out)
 # Native pixel confirmation in the original screenshot: restrict the
 # actual color-segmentation lane to its computed path vicinity; the core
 # mask is a bounded region around its exact recorded center. The conservative
 # bounding projection can overlap a theoretical sphere; actual instrument
 # has open rings, so quantify separately.
 imfile=receipt.parent/"actual-C5-native-only-relations.png"
 try:
  from PIL import Image
  im=Image.open(imfile).convert("RGB");actual_w,actual_h=im.size
  # CSS locator screenshot size can differ from backing canvas by 2 px.
  assert abs(actual_w-width)<=1 and abs(actual_h-height)<=1
  coords2=[list(map(project,rail)) for rail in formal_rails]
  cc=core_px;core_mask=[];gold_mask=[]
  for y in range(max(0,int(cc[1]-85)),min(actual_h,int(cc[1]+85))):
   for x in range(max(0,int(cc[0]-85)),min(actual_w,int(cc[0]+85))):
    rad=dist((x,y),cc);r,g,b=im.getpixel((x,y))
    if rad<=57 and max(r,g,b)>=85 and max(r,g,b)-min(r,g,b)>=16 and not (x>cc[0] and rad>=57):core_mask.append((x,y))
    if rad>57 and r>=95 and r>=g and r-b>=22 and g>=b and any(seg(a,bp,(x,y))<=4 for rail in coords2 for a,bp in zip(rail,rail[1:])):gold_mask.append((x,y))
  assert core_mask and gold_mask
  nearest=min((dist(a,b),a,b) for a in core_mask for b in gold_mask)
  proof["actualPixelAudit"]={"sourceImage":imfile.name,"sourceImageSha":sha256(imfile.read_bytes()).hexdigest(),"imagePx":[actual_w,actual_h],"coreBrightSampleCount":len(core_mask),"routeGoldSampleCount":len(gold_mask),"coreBrightMaxRadiusPx":max(dist(p,cc) for p in core_mask),"routeGoldMinRadiusPx":min(dist(p,cc) for p in gold_mask),"closestBrightPixelSeparationPx":nearest[0],"closestCorePixel":nearest[1],"closestRoutePixel":nearest[2],"maskBoundary":"Original PNG actual bright instrument pixels in fixed 57px disk, actual gold pixels outside it and within 4px of replayed true rail. Thresholds are explicit; not a claim of zero faint bloom overlap."}
 except ImportError:pass
 return proof
if __name__=='__main__':
 p=audit(Path(sys.argv[1]));print(json.dumps(p,ensure_ascii=False,indent=2))
