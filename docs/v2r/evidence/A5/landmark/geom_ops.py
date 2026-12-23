"""Original geometric operations for the A5 asset. No imported CAD, brushes or textures."""
import math,bpy,bmesh
from mathutils import Vector,Matrix
V=Vector; I=Matrix.Identity(3);tau=math.tau;cos=math.cos;sin=math.sin;pi=math.pi
def frame(a,b,c):return Matrix((tuple(a),tuple(b),tuple(c))).transposed()
def axes(n):
 n=V(n).normalized();ref=V((0,0,1)) if abs(n.z)<.87 else V((0,1,0));x=ref.cross(n).normalized();return x,n.cross(x).normalized(),n
def rz(deg):return Matrix.Rotation(math.radians(deg),3,'Z')
def rx(deg):return Matrix.Rotation(math.radians(deg),3,'X')
def setrot(obj,basis):obj.rotation_mode='QUATERNION';obj.rotation_quaternion=basis.to_quaternion()
def empty(name,col,parent=None,pos=(0,0,0),basis=None,extras=None):
 ob=bpy.data.objects.new(name,None);col.objects.link(ob);ob.parent=parent;ob.location=pos;ob.empty_display_size=.24
 if basis is not None:setrot(ob,basis)
 for k,v in (extras or {}).items():ob[k]=v
 return ob
class Part:
 def __init__(self):self.v=[];self.faces=[];self.mats=[]
 def add(self,vs,fs,m):
  st=len(self.v);self.v.extend(tuple(v) for v in vs);self.faces.extend(tuple(st+j for j in f) for f in fs);self.mats.extend(m if isinstance(m,list) else [m]*len(fs))
 def box(self,p,d,m,b=I):
  v=[V(p)+b@V((x*d[0]/2,y*d[1]/2,z*d[2]/2)) for x,y,z in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
  self.add(v,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
 def beam(self,a,b,w,h,m,up=(0,1,0)):
  a,b=V(a),V(b);z=(b-a).normalized();y=V(up)-z*z.dot(V(up));y=y.normalized() if y.length>.01 else axes(z)[1];self.box((a+b)/2,(w,h,(b-a).length),m,frame(y.cross(z),y,z))
 def rod(self,a,b,r,m,n=24,r1=None):
  a,b=V(a),V(b);x,y,z=axes(b-a);rr=r if r1 is None else r1;v=[p+t*(x*cos(tau*j/n)+y*sin(tau*j/n)) for p,t in [(a,r),(b,rr)]for j in range(n)]
  f=[tuple(reversed(range(n))),tuple(range(n,n*2))]
  for j in range(n):k=(j+1)%n;f.append((j,k,n+k,n+j))
  self.add(v,f,m)
 def rev(self,profile,m,n=64,at=(0,0,0),first=0,last=tau):
  # A closed cross-section swept around a local Y shaft. Profile points (radius, axial coordinate).
  entire=abs(last-first-tau)<1.e-5; nn=n if entire else n+1; np=len(profile);o=V(at);v=[];f=[]
  if not all(r>0 for r,y in profile):raise ValueError('revolved axes must retain bore / use rod for solids')
  for j in range(nn):
   a=first+(last-first)*j/n
   for r,y in profile:v.append(o+V((r*cos(a),y,r*sin(a))))
  for j in range(n):
   jj=(j+1)%nn
   for k in range(np):kk=(k+1)%np;f.append((j*np+k,jj*np+k,jj*np+kk,j*np+kk))
  if not entire:f.extend([tuple(reversed(range(np))),tuple(n*np+i for i in range(np))])
  self.add(v,f,m)
 def plate(self,poly,y1,y2,m):
  n=len(poly);v=[(x,y,z) for y in (y1,y2) for x,z in poly];f=[tuple(reversed(range(n))),tuple(range(n,n*2))]
  for j in range(n):k=(j+1)%n;f.append((j,k,n+k,n+j))
  self.add(v,f,m)
 def sphere(self,center,r,m,nu,nv):
  # Triangular poles, no coincident vertices.
  x,y,z=V(center);v=[(x,y,z-r)]
  for j in range(1,nv):
   l=-pi/2+pi*j/nv
   for i in range(nu):
    a=tau*i/nu;v.append((x+r*cos(l)*cos(a),y+r*cos(l)*sin(a),z+r*sin(l)))
  v.append((x,y,z+r));f=[]
  for i in range(nu):
   k=(i+1)%nu;f.append((0,1+k,1+i));f.append((len(v)-1,1+(nv-2)*nu+i,1+(nv-2)*nu+k))
  for j in range(nv-2):
   a=1+j*nu
   for i in range(nu):k=(i+1)%nu;f.append((a+i,a+k,a+nu+k,a+nu+i))
  self.add(v,f,m)
 def torus(self,at,major,minor,m,n=64,q=8,first=0,last=tau):
  self.rev([(major+minor*cos(tau*j/q),minor*sin(tau*j/q)) for j in range(q)],m,n,at,first,last)
 def through_wedge(self,ang,half_lo,half_hi,ri,ro,y0,y1,rbolt,rhole,rpilot,m,n=12):
  # Exact through-bore: front/back faces interpolate between wedge boundary and concentric drilled hole.
  a0=ang-half_lo;a1=ang+half_hi;bound=[]
  for j in range(n): a=a0+(a1-a0)*j/n;bound.append((ro*cos(a),ro*sin(a)))
  for j in range(n): rr=ro+(ri-ro)*j/n;bound.append((rr*cos(a1),rr*sin(a1)))
  for j in range(n): a=a1+(a0-a1)*j/n;bound.append((ri*cos(a),ri*sin(a)))
  for j in range(n): rr=ri+(ro-ri)*j/n;bound.append((rr*cos(a0),rr*sin(a0)))
  cx,cz=rbolt*cos(ang),rbolt*sin(ang);N=len(bound);v=[]
  for mode,y in [(0,y0),(0,y1),(2,y1),(1,y1+.022*(1 if y0>y1 else -1)),(1,y0)]:
   for x,z in bound:
    if mode:
     rr=rhole if mode==1 else rpilot;dx=x-cx;dz=z-cz;inv=rr/math.hypot(dx,dz);x,z=cx+dx*inv,cz+dz*inv
    v.append((x,y,z))
  f=[]
  for row in range(5):
   jj=(row+1)%5
   for j in range(N):k=(j+1)%N;f.append((row*N+j,row*N+k,jj*N+k,jj*N+j))
  self.add(v,f,m)
 def socket(self,x,z,y,rad,side,m_head='M06',hi=True,angle=0,radial_segments=None):
  # Physical recessed 6-sided drive: washer + chamfer + six walls + recessed dark socket floor.
  h=rad*.72;n=radial_segments or (48 if hi else 18);vs=[];fs=[];ms=[]
  for r,dep,hexagon in [(rad*.98,0,False),(rad,rad*.09,False),(rad,rad*.54,False),(rad*.88,h,False),(rad*.56,h,True),(rad*.46,h-rad*.10,True),(rad*.46,rad*.16,True)]:
   for i in range(n):
    a=tau*i/n+angle; local=(a-angle+pi/6)%(pi/3)-pi/6
    rr=r*cos(pi/6)/cos(local) if hexagon else r
    vs.append((x+rr*cos(a),y+side*dep,z+rr*sin(a)))
  for j in range(6):
   for i in range(n):k=(i+1)%n;fs.append((j*n+i,j*n+k,(j+1)*n+k,(j+1)*n+i));ms.append(m_head if j<5 else 'SEAL')
  fs.append(tuple(6*n+i for i in range(n)));ms.append('SEAL');fs.append(tuple(reversed(range(n))));ms.append(m_head)
  self.add(vs,fs,ms)
 def object(self,name,col,parent,palette,bevel=0,smoothing=True,props=None):
  m=bpy.data.meshes.new(name);m.from_pydata(self.v,[],self.faces);m.update()
  for key in dict.fromkeys(self.mats):m.materials.append(palette[key])
  mid={key:i for i,key in enumerate(dict.fromkeys(self.mats))}
  for poly,k in zip(m.polygons,self.mats):poly.material_index=mid[k]
  bm=bmesh.new();bm.from_mesh(m);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(m);bm.free();m.update()
  if smoothing:
   for p in m.polygons:p.use_smooth=True
   m.set_sharp_from_angle(angle=math.radians(35))
  uv=m.uv_layers.new(name='METRE_TILE');vert=[tuple(v.co) for v in m.vertices];loops=m.loops
  for p in m.polygons:
   n=p.normal;ax=max(range(3),key=lambda k:abs(n[k]));sg=1 if n[ax]>=0 else -1
   for li in p.loop_indices:
    x,y,z=vert[loops[li].vertex_index]
    if m.materials[p.material_index].name=='LM_A5_SingleContactCoupon' and ax==1:
     uv.data[li].uv=(x+1.22+.5,z+.80+.5);continue
    uv.data[li].uv=(sg*y,z) if ax==0 else ((-sg*x,z) if ax==1 else (sg*x,y))
  obj=bpy.data.objects.new(name,m);col.objects.link(obj);obj.parent=parent
  if bevel:
   be=obj.modifiers.new('Machined corner radius','BEVEL');be.width=bevel;be.segments=3 if '.HI.' in name else 1;be.limit_method='ANGLE';be.angle_limit=math.radians(34);be.harden_normals=True
  for k,v in (props or {}).items():obj[k]=v
  return obj
# Tiny original single stroke technical lettering, built from filled strips, not a redistributed font.
glyph={'E':['ab','ad','de','ef','gh'],'1':['kb','bc','cf','ef'],'0':['ab','bc','cf','ef','de','ad'],'2':['ab','bc','gh','de','ef'],'3':['ab','bc','gh','cf','ef'],'4':['ad','gh','bc','cf'],'5':['ab','ad','gh','cf','ef'],'6':['ab','ad','gh','de','ef','cf'],'7':['ab','bc','cf'],'8':['ab','ad','bc','gh','de','cf','ef'],'9':['ab','ad','bc','gh','cf','ef'],'L':['ad','de','ef'],'R':['ab','ad','bc','gh','de','hf'],'M':['ae','bf','ak','bk'],'I':['ab','ef','kn'],'A':['ab','ad','bc','de','cf','gh'],'V':['an','bn'],'X':['af','be']}
coords={'a':(0,1),'b':(.61,1),'c':(.61,.5),'d':(0,.5),'e':(0,0),'f':(.61,0),'g':(0,.5),'h':(.61,.5),'k':(.305,.52),'n':(.305,0)}
def stamp(part,content,cx,cz,y,h,m):
 advance=.85*h; x0=cx-(len(content)-1)*advance/2-.3*h
 for i,ch in enumerate(content):
  for st in glyph.get(ch,[]):
   a,b=[coords[j] for j in st];p=(x0+i*advance+a[0]*h,y,cz+(a[1]-.5)*h);q=(x0+i*advance+b[0]*h,y,cz+(b[1]-.5)*h)
   part.beam(p,q,h*.065,.0025,m)
