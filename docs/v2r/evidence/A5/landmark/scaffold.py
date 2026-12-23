"""The complete concentric scaffold keeps the authored ring-junction and sphere in their A4 context."""
from geom_ops import *
def skyline(B):
 hi=B.hi;root=B.root;O=V((0,0,55)); rprops={"asset_id":"landmark.ai.core","tier":"authored"}
 rings=[]
 for ix,(name,r,w,depth,N,tilt,az) in enumerate([('R01',48.,3.8,5.8,24,0,0),('R02',36.5,2.65,3.25,18,25,48),('R03',25.,2.05,2.50,14,-58,-35)]):
  fixed=empty(B.pre+name+'.plane',B.col,root,O,rz(az)@rx(tilt),{'asset_id':'landmark.ai.core.'+name,'outer_diameter_m':2*r,'local_spin_axis':'+Y'})
  rotor=empty(B.pre+name+'.rotor',B.col,fixed,extras={'motion':'rotation local Y','radial_width_m':w,'axial_width_m':depth});rings.append(rotor)
  spine=Part();armor=Part();seams=Part();d=depth
  # Track is one stepped running way at full radius; the adjacent plate edges are NOT running surfaces.
  spine.rev([(r-w+.16,-d*.32),(r-.52,-d*.32),(r-.34,-d*.24),(r-.20,-d*.18),(r-.20,d*.18),(r-.34,d*.24),(r-.52,d*.32),(r-w+.16,d*.32)],'M05',384 if hi else 144)
  spine.rev([(r-.58,-d*.236),(r-.12,-d*.236),(r-.024,-d*.21),(r,-d*.16),(r,d*.16),(r-.024,d*.21),(r-.12,d*.236),(r-.58,d*.236)],'CONTACT' if ix==0 else 'M06',384 if hi else 144)
  spine.rev([(r-w,-d*.24),(r-w+.14,-d*.32),(r-w+.48,-d*.32),(r-w+.51,d*.32),(r-w+.14,d*.32),(r-w,d*.24)],'M04',384 if hi else 144)
  for j in range(N):
   lo=j*tau/N;en=(j+1)*tau/N; detailed=ix==0 and j==20
   if detailed:continue
   for side in (-1,1):
    p=[(r-w+.41,side*d*.298),(r-.42,side*d*.298),(r-.36,side*d*.40),(r-.47,side*d*.466),(r-w*.40,side*d*.499),(r-w+.52,side*d*.466)]
    armor.rev(p,('M03' if j%6!=4 else 'M04') if ix==0 else ('M04' if ix==1 else 'M06'),14 if hi else 6,first=lo+.009,last=en-.006)
    if j%3==0:
     seams.rev([(r-w+.78,side*d*.46),(r-w+.94,side*d*.46),(r-w+.94,side*d*.47),(r-w+.78,side*d*.47)],'M07',8 if hi else 3,first=lo+.016,last=lo+(en-lo)*.44)
    if j%5==0:
     seams.rev([(r-w+.78,side*d*.47),(r-w+1.0,side*d*.47),(r-w+1.0,side*d*.478),(r-w+.78,side*d*.478)],'M10',5 if hi else 2,first=lo+.022,last=lo+.048)
  B.place(name+'.rail',spine,rotor,'continuous track, finished contact strip and interior web')
  B.place(name+'.context-shell',armor,rotor,'articulated nested context, east-one master cassette is separate')
  B.place(name+'.index',seams,rotor,'localized calibration bands')
  if ix==0:
   bay=empty(B.pre+'R01.Bay20',B.col,rotor,extras={'asset_id':'landmark.ai.core.ring-bay','segment':'300..315deg XZ','connect_type':'circumferential bay','forward':'increasing theta about XZ'})
   for deg,label in [(300,'A'),(315,'B')]:
    a=math.radians(deg);p=V(((r-w/2)*cos(a),0,(r-w/2)*sin(a)))
    empty(B.pre+'Anchor.Join.'+label,B.col,bay,p,extras={'stable_id':'landmark.ai.core.ring-bay.join.'+label,'intended_adjacent':'R01 neighbouring segment','rail_radial_width_m':w})
   plate=Part();struct=Part();clip=Part();oc=Part();warnings=Part();lo=math.radians(300);en=math.radians(315)
   for side in (-1,1):
    y=lambda q:side*q
    # Measured panel flange, scarf-lap, relief and seal sit behind independent crown and edge skin.
    plate.rev([(44.59,y(1.72)),(47.45,y(1.72)),(47.66,y(2.20)),(47.57,y(2.54)),(47.16,y(2.70)),(45.21,y(2.70)),(44.67,y(2.55))],'M03',48 if hi else 14,first=lo+.008,last=en-.006)
    plate.rev([(46.01,y(2.65)),(47.12,y(2.65)),(47.28,y(2.725)),(47.18,y(2.835)),(46.11,y(2.865)),(46.01,y(2.78))],'M03',48 if hi else 14,first=lo+.018,last=en-.012)
    clip.rev([(44.76,y(2.555)),(44.86,y(2.555)),(44.87,y(2.615)),(44.77,y(2.615))],'M07',32 if hi else 8,first=lo+.009,last=en-.007)
    # Deep slate splice blocks and staggered bright seam shoes. Parts are deliberately not coplanar.
    for a in (lo+.010,en-.008):
     clip.rev([(44.82,y(1.97)),(47.42,y(1.97)),(47.44,y(2.50)),(44.85,y(2.50))],'M05',5 if hi else 2,first=a-.0065,last=a+.0065)
    # Surface access cassette on near bay: slats flank the registered tag, screws retain it.
    a=math.radians(308.2);cx,cz=45.58*cos(a),45.58*sin(a);t=V((-sin(a),0,cos(a)));u=V((cos(a),0,sin(a)));n=V((0,1,0))
    base=V((cx,y(2.709),cz));orient=frame(t,n,u)
    oc.box(base,(1.20,.052,.49),'M05',orient)
    for j in range(7):
     cc=base+t*(-.41+j*.13)+n*y(.045);oc.box(cc,(.047,.037,.27 if j!=3 else .34),'M06' if j!=3 else 'M10',orient)
    for tx in (-.52,.52):
     for zz in (-.175,.175):
      pp=base+t*tx+u*zz;clip.socket(pp.x,pp.z,y(2.74),.036,side,hi=hi)
    # Stiff bridging ribs occupy the web only, visible to the side of the rail.
    for j in range(6):
     a=lo+.025+j*.0365; rr=46.4;pp=V((rr*cos(a),y(1.64),rr*sin(a)));yy=V((0,y(.88),0));uu=V((cos(a),0,sin(a)))
     struct.beam(pp-uu*1.23,pp+uu*1.0-yy,.19,.39,'M04')
   B.place('R01.B20.ScarfPanel',plate,bay,'full modular faceted outer panels and raised cap')
   B.place('R01.B20.Splice',clip,bay,'shadow-pocketed metal joint and captive torques')
   B.place('R01.B20.Web',struct,bay,'fixed-to-rotor internal reinforcing ribs')
   B.place('R01.B20.ServiceCassette',oc,bay,'replaceable index insert with seven discrete slots')
 return rings
def core_shell(B):
 hi=B.hi;root=empty(B.pre+'Core.Frame',B.col,B.root,(0,0,55),extras={'asset_id':'landmark.ai.core.floating-shell','radius_m':16.,'anchoring':'independent suspended local sphere, no through rod'})
 sub=Part();sub.sphere((0,0,0),15.60,'M05',112 if hi else 48,56 if hi else 24);B.place('Core.CarbonBed',sub,root,'visible in intentional shadow joints')
 man=Part();trace=Part()
 def sp(a,l,r):return V((r*cos(l)*cos(a),r*cos(l)*sin(a),r*sin(l)))
 for row,(lo,en,n) in enumerate([(-88,-55,6),(-54.65,-27,8),(-26.65,-3,9),(-2.65,23,9),(23.35,53,8),(53.35,88,6)]):
  nu=20 if hi else 7;nv=9 if hi else 4
  for j in range(n):
   off=(row%2)*19+row*4;start=math.radians(360*j/n+off+.27);end=math.radians(360*(j+1)/n+off-.27);v=[];f=[];sz=(nu+1)*(nv+1)
   for layer,rad in enumerate([15.76,16.]):
    for iy in range(nv+1):
     l=math.radians(lo+(en-lo)*iy/nv)
     for ix in range(nu+1):
      a=start+(end-start)*ix/nu+.24*sin(1.6*l);v.append(sp(a,l,rad))
   for iy in range(nv):
    for ix in range(nu):
     k=iy*(nu+1)+ix;qq=(k,k+1,k+nu+2,k+nu+1);f.extend([tuple(reversed(qq)),tuple(a+sz for a in qq)])
   edge=list(range(nu+1))+[j*(nu+1)+nu for j in range(1,nv+1)]+list(range(nv*(nu+1)+nu-1,nv*(nu+1)-1,-1))+[j*(nu+1) for j in range(nv-1,0,-1)]
   for k,i in enumerate(edge):m=edge[(k+1)%len(edge)];f.append((i,m,m+sz,i+sz))
   man.add(v,f,'M08' if (j+row*2)%7 not in (2,5) else 'M09')
 for lo,az0,az1 in [(23.17,-128,-45),(-2.82,16,72),(-26.82,-79,-37)]:
  la=math.radians(lo);s=47 if hi else 17
  for j in range(s):
   a=math.radians(az0+(az1-az0)*j/s)+.24*sin(1.6*la);b=math.radians(az0+(az1-az0)*(j+1)/s)+.24*sin(1.6*la)
   trace.rod(sp(a,la,15.88),sp(b,la,15.88),.043,'M07' if j%13 else 'M10',9 if hi else 5)
 B.place('Core.Scalework',man,root,'staggered smoke and jade skin sections; hollows between skin and liner',.022 if hi else 0)
 B.place('Core.Conductors',trace,root,'recessed broken meridians, not emissive stars')
 # A gasketed external diagnostic pod sits flush on the south-east shell. Its blind meter and dark backing both sit above the curved skin; this fitting does not promise an opening into the sphere.
 nrm=sp(math.radians(-67),math.radians(13),1);u,v,n=axes(nrm)
 # local -Y points outwards, X & Z span the tangent plane.
 orient=frame(u,-n,u.cross(-n));dat=empty(B.pre+'Core.Optic',B.col,root,nrm*16.085,orient,{'asset_id':'landmark.ai.core.diagnostic-aperture'})
 high=136 if hi else 52;ring=Part();bolts=Part();glass=Part();t=Part()
 ring.rev([(.65,-.12),(1.69,-.12),(1.79,-.04),(1.79,.22),(1.7,.28),(.70,.28)],'M05',high)
 ring.rev([(.76,-.137),(1.63,-.137),(1.69,-.151),(1.65,-.186),(1.28,-.191),(1.23,-.163),(1.16,-.163),(1.11,-.208),(.77,-.208)],'M04',high)
 ring.torus((0,-.19,0),1.21,.021,'M07',high,10 if hi else 6)
 ring.rev([(.67,-.018),(.84,-.018),(.88,-.161),(.86,-.229),(.80,-.237),(.67,-.187)],'M06',high)
 glass.rod((0,-.156,0),(0,-.18,0),.69,'LENS',high);t.rod((0,-.11,0),(0,-.115,0),.69,'M08',high)
 for j in range(12):
  a=tau*j/12+.1;x,z=1.5*cos(a),1.5*sin(a);bolts.socket(x,z,-.194,.080,-1,hi=hi,angle=.1*j)
 for j in range(20):
  a=-.6+j*.062;u=V((cos(a),0,sin(a)));p=V((0,-.198,0));t.beam(p+u*1.31,p+u*(1.39 if j%5 else 1.44),.022,.005,'INLAY' if j%5 else 'M10')
 B.place('Core.InstrumentBezel',ring,dat,'nested inspection rings and O-ring')
 B.place('Core.InstrumentFittings',bolts,dat,'twelve genuine hex drives')
 B.place('Core.InstrumentDial',t,dat,'matte fiducial and scale')
 B.place('Core.InstrumentLens',glass,dat,'tinted front plate')
 return root, (V((0,0,55))+nrm*16.085), nrm
def context_supports(B):
 hi=B.hi;p=Part();q=Part();z=3.0
 for r,lo,en,mat in [(60,0,.65,'STONE'),(56,.65,1.20,'STONE'),(53,1.20,1.80,'STONE'),(50,1.80,2.44,'MINERAL'),(47.5,2.44,3.,'MINERAL')]:
  p.rod((0,0,lo),(0,0,en),r,mat,176 if hi else 88)
 p.rod((0,0,3),(0,0,3.07),21.4,'M05',136 if hi else 64)
 B.place('Context.Plinth',p,B.root,'A4 datum, simplified contextual podium; not a production city')
 east=None
 for side in (-1,1):
  for j,deg in enumerate((-52,-69)):
   a=math.radians(deg if side>0 else -180-deg);u=V((cos(a),0,sin(a)));t=V((-sin(a),0,cos(a)));n=V((0,1,0));basis=frame(t,n,-u);pc=V((0,0,55))+u*(48+2.04);name=('E' if side>0 else 'W')+str(j+1)
   pivot=empty(B.pre+'Bearing.'+name,B.col,B.root,pc,basis,{'stable_id':'landmark.ai.core.bearing.'+name,'mounting':'fixed fork, roller spins local Y'})
   if name=='E1':east=(pivot,pc,basis)
   else:
    blank=Part();blank.rod((0,-1.1,0),(0,1.1,0),2.04,'CONTACT',60 if hi else 28)
    for s in (-1,1):
     blank.plate([(-1.8,-3.3),(1.6,-3.3),(1.55,.7),(.75,1.5),(-.64,1.5),(-1.49,.88)],s*3.28,s*4.12,'M04')
     blank.rod((0,s*4.10,0),(0,s*4.36,0),1.26,'M07',48 if hi else 24)
     blank.rod((0,s*4.36,0),(0,s*4.43,0),.79,'M06',48 if hi else 24)
    B.place('Context.'+name+'.Follower',blank,pivot,'context-only bearing')
   for s in (-1,1):
    foot=V((pc.x+side*(3.4 if j==0 else 2.4),s*(6.0 if j==0 else 5.2),3.38))
    top=pc+basis@V((0,s*3.73,-3.12));q.box((foot.x,foot.y,3.40),(5.1,3.15,.62),'M05');q.beam(foot,top,3.25,1.48,'M03')
    q.beam(foot+V((side*.75,s*.81,.27)),top+V((side*.73,s*.72,-.21)),.48,.19,'M06')
 B.place('Frame.SaddleStruts',q,B.root,'visible splayed load path from fork to fixed feet',.07)
 back=Part()
 for key,R,tilt,az,ang,foot in [('R02',36.5,25,48,-40,(17,39,3.4)),('R03',25,-58,-35,-168,(-30,31,3.4))]:
  rot=rz(az)@rx(tilt);aa=math.radians(ang);center=V((0,0,55))+rot@V(((R+1.)*cos(aa),0,(R+1.)*sin(aa)));ax=rot@V((0,1,0))
  for s in (-1,1):
   b=V(foot)+V((s*2.3,s*1.4,0));a=b+V((-1.4,-3.1,17 if key=='R02' else 36));d=center+ax*s*2.
   back.beam(b,a,1.7,1.32,'M03');back.beam(a,d,1.38,1.14,'M04')
  back.rod(center-ax*1.1,center+ax*1.1,1.,'M06',48 if hi else 24)
 B.place('Context.RearRunners',back,B.root,'independent rear guides for middle and inner rings',.065)
 return east
