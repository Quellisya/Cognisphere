"""A5 E1 rolling saddle: original geometry, defined in pivot-local metres."""
from geom_ops import *
def wheel(B,parent):
 hi=B.hi;n=192 if hi else 64;nf=128 if hi else 44;nm=80 if hi else 32
 def put(k,p,desc,bevel=0,parent2=None,smooth=True):return B.place(k,p,parent if parent2 is None else parent2,desc,bevel,smooth)
 roll=empty(B.pre+'E1.drum.axis',B.col,parent,extras={'module_id':'landmark.ai.core.ring-bay.roller','motion':'revolve_local_Y','units':'m'})
 # Wheel shoulder and runner surface: running band terminates in a relief/groove, not one painted cylinder.
 drum=Part();drum.rev([(.72,-1.23),(1.70,-1.23),(1.90,-1.19),(1.99,-1.13),(2.027,-1.04),(2.04,-.78),(2.04,.78),(2.027,1.04),(1.99,1.13),(1.9,1.19),(1.7,1.23),(.72,1.23)],'CONTACT',n)
 drum.rev([(.72,-1.34),(1.37,-1.34),(1.48,-1.27),(1.42,-1.23),(.72,-1.22)],'M07',nf)
 drum.rev([(.72,1.22),(1.42,1.23),(1.48,1.27),(1.37,1.34),(.72,1.34)],'M07',nf);put('E1.RollingBarrel',drum,'tempered running band; double relief shoulder',parent2=roll)
 axle=Part();axle.rod((0,-4.32,0),(0,4.32,0),.60,'M06',nf)
 for side in (-1,1):
  for d,r,w,mat in [(1.57,1.06,.24,'M07'),(2.38,.82,.32,'M06'),(3.10,.88,.34,'M06')]:
   axle.rev([(.57,side*(d-w/2)),(r-.035,side*(d-w/2)),(r,side*(d-w/2+.03)),(r,side*(d+w/2-.03)),(r-.03,side*(d+w/2)),(.57,side*(d+w/2))],mat,nf)
 put('E1.LoadAxle',axle,'fixed axle through two cheeks; collars separated from drum')
 # Variable outline cast forks. A physical bore is left open all the way through the side plate.
 cheeks=Part();webs=Part()
 for side in (-1,1):
  nn=144 if hi else 54;vs=[];fs=[]
  for typ,d in [(0,3.28),(3,3.28),(2,3.37),(2,4.13),(3,4.22),(0,4.22),(1,4.18),(1,3.32)]:
   for j in range(nn):
    a=tau*j/nn; outer=1.68+.20*cos(2*a)+1.76*max(0,-sin(a))**2
    radius=[1.205,1.15,outer,outer-.077][typ];vs.append((radius*cos(a),d*side,radius*sin(a)))
  for a in range(8):
   for j in range(nn):k=(j+1)%nn;fs.append((a*nn+j,a*nn+k,((a+1)%8)*nn+k,((a+1)%8)*nn+j))
  cheeks.add(vs,fs,'M04')
  # Separate bolted split foot and triangular webs, with negative gaps between.
  cheeks.plate([(-2.09,-3.80),(2.04,-3.80),(2.0,-3.46),(1.74,-3.29),(-1.80,-3.29),(-2.09,-3.48)],side*3.03,side*4.50,'M05')
  for sign in (-1,1):
   webs.plate([(sign*.69,-1.4),(sign*.95,-1.33),(sign*1.73,-3.32),(sign*1.31,-3.32)],side*4.06,side*4.37,'M04')
   webs.beam((sign*1.42,side*4.405,-3.44),(sign*1.73,side*4.405,-3.44),.046,.035,'M06')
 put('E1.ForkCasting',cheeks,'bored twin stationary fork; loads into plinth',.034);put('E1.CastWebs',webs,'heel gussets; separate joint pockets',.025)
 # Each of 12 true holes is mechanically cut into bronze faceplate topology. Every third part boundary is a quadrant break.
 for side in (-1,1):
  near=(not hi and getattr(B,'inspection',False) and side<0)
  fine=hi or near
  n=192 if fine else 64;nf=128 if fine else 44;nm=(96 if near else 80) if fine else 32
  named='Front' if side==-1 else 'Rear';gasket=Part();flange=Part();seat=Part();hardware=Part();cap=Part();etch=Part();glass=Part()
  ff=lambda d:side*d
  def rev(p,profile,mat,N=n):p.rev([(r,ff(depth))for r,depth in profile],mat,N)
  rev(gasket,[(.65,4.17),(1.44,4.17),(1.47,4.21),(1.46,4.25),(1.38,4.31),(.68,4.31)],'M05')
  gasket.torus((0,ff(4.289),0),1.388,.024,'SEAL',nf,12 if fine else 6)
  for j in range(12):
   # Bolt 0 at top (+Z), with +X slight offset in the near inspection field.
   a=pi/2-j*tau/12
   g1=.0028 if j%3==2 else 0;g2=.0028 if j%3==0 else 0
   flange.through_wedge(a,pi/12-g1,pi/12-g2,.775,1.345,ff(4.278),ff(4.468),1.101,.078,.114,'M07',10 if fine else 4)
   x,z=1.101*cos(a),1.101*sin(a);pilot=j in (4,10)
   if pilot:
    hardware.rev([(.03,ff(4.419)),(.071,ff(4.419)),(.075,ff(4.493)),(.070,ff(4.504)),(.03,ff(4.504))],'M06',32 if fine else 14,(x,0,z));hardware.rod((x,ff(4.486),z),(x,ff(4.503),z),.033,'M05',16)
   else:
    seat.rev([(.052,ff(4.464)),(.114,ff(4.464)),(.118,ff(4.469)),(.118,ff(4.481)),(.110,ff(4.486)),(.052,ff(4.486))],'M05',nm,(x,0,z))
    hardware.socket(x,z,ff(4.487),.088,side,'M06',hi,(j%3)*.19,radial_segments=72 if near else None)
   # Precise alignment ticks and a few torque witness dashes, not grime everywhere.
   if j in (0,3,6,9):
    rr=1.265;tt=V((-sin(a),0,cos(a)));uu=V((cos(a),0,sin(a)));cc=uu*rr+V((0,ff(4.470),0))
    etch.beam(cc-uu*.048,cc+uu*.048,.012,.003,'INLAY')
   if j in (0,6):
    etch.beam((x+.025,ff(4.552),z+.030),(x+.068,ff(4.550),z+.068),.007,.003,'PAINT')
  if near:
   # A physically recessed, extruded sealing channel INSIDE each of the four true split openings.
   # Existing face remains bronze to either side; there is no dark line on either top face.
   # At each split, thin side cheeks sit just below the top lip and turn into the lower bed.
   xsect=[(-.995,.00085),(-.76,.00145),(-.65,.0075),(-.55,.0115),(-.36,.0158),(.36,.0158),(.55,.0115),(.65,.0075),(.76,.00145),(.995,.00085),(.995,.027),(-.995,.027)]
   for boundary in (15,105,195,285):
    angle=math.radians(boundary);v=[];f=[];nt=len(xsect)
    for rr in (.776,1.344):
     for t,dep in xsect:
      a=angle+t*.0028;v.append((rr*cos(a),ff(4.468-dep),rr*sin(a)))
    f.append(tuple(reversed(range(nt))));f.append(tuple(range(nt,2*nt)))
    for j in range(nt):k=(j+1)%nt;f.append((j,k,nt+k,nt+j))
    gasket.add(v,f,'SEAL')
  # Faceplate has real separate hard edges: graphite wiper, steel labyrinth, bronze retaining snap.
  rev(cap,[(.34,4.26),(.82,4.26),(.837,4.31),(.837,4.48),(.815,4.518),(.782,4.518),(.775,4.487),(.752,4.487),(.745,4.520),(.705,4.526),(.693,4.57),(.670,4.591),(.445,4.591),(.433,4.569),(.407,4.569),(.392,4.596),(.34,4.61)],'M06')
  cap.torus((0,ff(4.489),0),.764,.010,'SEAL',nf,10 if fine else 6)
  cap.torus((0,ff(4.572),0),.421,.008,'M07',nf,10 if fine else 6)
  rev(cap,[(.302,4.34),(.368,4.34),(.371,4.55),(.352,4.611),(.309,4.615),(.299,4.592)],'M05',nf)
  cap.rod((0,ff(4.365),0),(0,ff(4.41),0),.326,'M05',nf)
  # Tiny original dial behind purposeful smoked instrument glass (no commercial mark, no glyph font).
  for j in range(24):
   a=tau*j/24;u=V((cos(a),0,sin(a)));c=V((0,ff(4.435),0))
   etch.beam(c+u*(.202 if j%6==0 else .222),c+u*.248,.007,.004,'PAINT' if j%6 else 'M10')
  etch.beam((-.152,ff(4.449),-.12),(.176,ff(4.449),.133),.013,.007,'M10');etch.rod((0,ff(4.44),0),(0,ff(4.457),0),.032,'M06',20)
  glass.rod((0,ff(4.47),0),(0,ff(4.49),0),.303,'LENS',nf)
  # Fine radial score bands: true source fillets at sub-millimetre lips, a few hero grooves retained in runtime.
  for j in range(11 if fine else 3):
   if not fine: jj=(0,5,10)[j]
   else:jj=j
   rr=.498+.0065*jj
   rev(cap,[(rr,4.5905),(rr+.0013,4.5905),(rr+.00155,4.5921),(rr+.0004,4.5921)],'M06',nf)
  if side<0:
   # One specified 0.44 x 0.27m removable inspection shoe uses the localized polished contact patch only.
   etch.plate([(-1.44,-.94),(-1.05,-.94),(-1.00,-.90),(-1.00,-.69),(-1.05,-.665),(-1.44,-.665)],ff(4.219),ff(4.242),'WEAR')
  # Locator plate with shallow-fitted dark ceramic and a short original part mark on an otherwise untextured plane.
  locangle=math.radians(74);c=V((.907*cos(locangle),ff(4.472),.907*sin(locangle)))
  etch.plate([(c.x-.173,c.z-.065),(c.x+.152,c.z-.065),(c.x+.180,c.z-.034),(c.x+.180,c.z+.065),(c.x-.159,c.z+.065),(c.x-.173,c.z+.047)],ff(4.469),ff(4.476),'M05')
  stamp(etch,'E1',c.x,c.z,ff(4.478),.091,'INLAY')
  # Coded short strokes at the service bore; glaze is non-emissive on the long edges.
  for j in range(15):
   a=math.radians(31+j*2.6);u=V((cos(a),0,sin(a)));c0=V((0,ff(4.594),0))
   etch.beam(c0+u*(.609 if j%5 else .583),c0+u*.654,.008,.003,'M05')
  # A press-fit service inlet and a fastened blanking plug, both distinguishable from division marks.
  for angle in (math.radians(-57),math.radians(147)):
   x,z=1.52*cos(angle),1.52*sin(angle);a=V((x,ff(4.219),z));b=V((x,ff(4.36),z));hardware.rod(a,b,.115,'M07',6)
   hardware.rod(b,b+V((.025,ff(.09),.03)),.063,'M06',nm,.05)
  put('E1.'+named+'.Seal',gasket,'replaceable wiper/retainer and stationary seat')
  put('E1.'+named+'.PerforatedFlange',flange,'four split quadrants; 12 actual counterbored holes in rail datum ring')
  put('E1.'+named+'.Washers',seat,'ten screw seats; two fitted locator pins')
  put('E1.'+named+'.Fasteners',hardware,'deep six-sided screw drives, two dowels and service inlet')
  put('E1.'+named+'.SteelLabyrinth',cap,'stepped milled cover and O-ring, separate telescoping shoulder')
  put('E1.'+named+'.Index',etch,'original geometric serial, torque marks and low-power service dial')
  put('E1.'+named+'.SightGlass',glass,'part-specific smoked inspection lens, thin solid')
