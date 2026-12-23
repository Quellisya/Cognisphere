"""Cognisphere A4 / original editable SVG concept studies. Standard Python 3; deterministic; not application code."""
from math import sin,cos,pi,sqrt,radians,exp
from random import Random
from pathlib import Path
from html import escape
import argparse,json,hashlib
def f(x): return str(round(x,2))
def at(**kv): return ' '.join(f'{k.replace("_","-")}="{escape(str(v),quote=True)}"' for k,v in kv.items() if v is not None)
def elem(tag,**kv):return '<'+tag+' '+at(**kv)+'/>'
def rect(x,y,w,h,fill,**kw):return elem('rect',x=f(x),y=f(y),width=f(w),height=f(h),fill=fill,**kw)
def cir(x,y,r,fill,**kw):return elem('circle',cx=f(x),cy=f(y),r=f(r),fill=fill,**kw)
def el(x,y,rx,ry,fill,**kw):return elem('ellipse',cx=f(x),cy=f(y),rx=f(rx),ry=f(ry),fill=fill,**kw)
def ln(a,b,c,d,fill='#62848a',w=1,**kw):return elem('line',x1=f(a),y1=f(b),x2=f(c),y2=f(d),stroke=fill,stroke_width=f(w),**kw)
def pp(p): return ' '.join(f'{f(x)},{f(y)}' for x,y in p)
def poly(points,fill,stroke='none',w=0,**kw):return elem('polygon',points=pp(points),fill=fill,stroke=stroke,stroke_width=f(w),**kw)
def path(d,col='none',s='none',w=1,**kw):return elem('path',d=d,fill=col,stroke=s,stroke_width=f(w),**kw)
def points_line(points,col,w=1,**kw):return elem('polyline',points=pp(points),fill='none',stroke=col,stroke_width=f(w),**kw)
def text(x,y,t,size=17,c='#deebe8',weight=400,align='start',extra=None):
 return '<text '+at(x=f(x),y=f(y),fill=c,font_size=size,font_weight=weight,text_anchor=align,**(extra or {}))+'>'+escape(str(t))+'</text>'
def mono(x,y,t,size=14,c='#89aeb0',align='start'):
 return text(x,y,t,size,c,450,align,{'font_family':"Consolas, 'DejaVu Sans Mono', monospace",'letter_spacing':1})
def group(content,i=None,move=None,other=''):
 return f'<g {at(id=i,transform=move)} {other}>'+''.join(content)+'</g>'
def grad(id,stops,rad=False,**attrs):
 t='radialGradient' if rad else 'linearGradient';return f'<{t} '+at(id=id,**attrs)+'>'+''.join(elem('stop',offset=pos,stop_color=color,stop_opacity=op) for pos,color,op in stops)+f'</{t}>'
def starts(w,h,id,title,desc):
 return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc" font-family="Microsoft YaHei,Noto Sans CJK SC,Source Han Sans SC,sans-serif"><title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc><metadata>Original Cognisphere A4 concept • {id} • synthetic design study • no external images, fonts, texture links, or scripts</metadata>'
def cross(x,y,r,c='#7bbab7',w=1):return ln(x-r,y,x+r,y,c,w)+ln(x,y-r,x,y+r,c,w)
def hline_top(w,k,title,sub):
 return [rect(0,0,w,2000,'#0b151d'),ln(54,36,w-54,36,'#365059',1),
 mono(55,69,'COGNISPHERE   /   WORLD STUDIES',16,'#83b9bb'),mono(w-55,69,k,16,'#e6bd83','end'),
 text(54,143,title,49,'#e9ebe3',680),text(56,185,sub,22,'#a6bbbe',380)]
def badge(x,y,label,colour='#c4d4d0'):
 return rect(x,y,96,30,'#1a3037',rx=15,stroke='#3d5960',stroke_width=.8)+text(x+48,y+21,label,14,colour,500,'middle')
def common_defs():
 return grad("pane",[("0%","#111f2a",1),("100%","#0a121d",1)],False,x1="0%",y1="0%",x2="0%",y2="100%")+grad("ocean",[("0%","#6dadae",1),("48%","#356573",1),("86%","#1b354a",1),("100%","#132537",1)],True,cx="32%",cy="26%",r="78%")+grad("amber",[("0%","#fff4ca",1),("25%","#f8d191",1),("66%","#bd814f",1),("100%","#854839",1)],True,cx="38%",cy="35%",r="80%")+grad("starGlow",[("0%","#ffcf83",.8),("27%","#f7bd72",.38),("55%","#e49661",.13),("100%","#de9352",0)],True)+grad("sphereShade",[("0%","#0a1728",0),("48%","#102635",.1),("83%","#081624",.7),("100%","#08101a",.82)],True,cx="24%",cy="22%",r="91%")+grad("mist",[("0%","#47777e",.34),("100%","#43646b",0)],True)
def sky(w,h,seed,dense=150):
 r=Random(seed);o=[rect(0,0,w,h,'url(#pane)'),el(w*.25,h*.43,w*.53,h*.79,'url(#mist)')]
 for i in range(dense):
  x=r.uniform(8,w-8);y=r.uniform(8,h-8);rr=r.uniform(.35,1.15)
  o.append(cir(x,y,rr, r.choice(['#93a8c3','#e2d7ba','#92bdc6']),opacity=f(r.uniform(.19,.65))))
  if i in (21,77):o.append(cross(x,y,2.4,'#739393',.6))
 return ''.join(o)
def proj_orbit(r,t):
 th=radians(-13);t=radians(t)
 return (391+r*cos(t)*cos(th)-r*.38*sin(t)*sin(th),227+r*cos(t)*sin(th)+r*.38*sin(t)*cos(th))
def space_entity(stage,tag,x,y,r,col,land,seed,facilities=0):
 rng=Random(seed);uid=f"clip-{stage}-{tag}"
 o=[f'<defs><clipPath id="{uid}">'+cir(0,0,r,'white')+'</clipPath></defs>',
 cir(0,0,r+2,'#0a1723',stroke=col,stroke_width=1.15,opacity=.9),cir(0,0,r,'url(#ocean)')]
 inside=[]
 for k in range(5):
  cx=rng.uniform(-.68,.68)*r;cy=rng.uniform(-.76,.68)*r;scale=r*rng.uniform(.32,.62)
  p=[]
  for a in range(26):
   t=2*pi*a/26;rr=scale*(.67+.24*sin(t*3+.9*k)+.15*cos(5*t-.4*k))
   p.append((cx+rr*cos(t),cy+.55*rr*sin(t)))
  inside.append(poly(p,land,opacity=.76))
 for k in range(11):
  cy=rng.uniform(-.97,.97)*r;cx=rng.uniform(-.75,.3)*r;span=rng.uniform(.45,1.04)*r
  inside.append(path(f'M {f(cx)},{f(cy)} q {f(span*.24)},{f(-r*.08)} {f(span*.55)},{f(-r*.03)} t {f(span*.42)},{f(-r*.08)}','none','#dbe3c7',rng.uniform(.5,1.2),opacity=.54))
 inside.append(cir(0,0,r,'url(#sphereShade)'))
 if facilities:
  # Shallow surface infrastructure, not another emissive stellar center.
  for i in range(18):
   u=rng.uniform(-.05,.72)*r;v=rng.uniform(.07,.66)*r
   inside.append(cir(u,v,max(.6,r*.026),'#e9bc77',opacity=.9))
 o+=['<g clip-path="url(#'+uid+')">'+''.join(inside)+'</g>']
 o+=[path(f'M {f(-r*.75)} {f(-r*.66)} A {r} {r} 0 0 1 {f(r*.65)} {f(-r*.76)}','none','#d3efde',1.55,opacity=.83)]
 if facilities:
  o += [path(f'M {f(r*.38)} {f(-r*1.02)} q {f(r*.52)} {f(r*.13)} {f(r*.91)} {f(r*.73)}','none','#7daba9',1.8),
        poly([(r*.91,-r*.65),(r*1.08,-r*.66),(r*1.02,-r*.52)],'#ddb77d')]
 return group(o,move=f'translate({f(x)} {f(y)})',other=f'data-entity="{tag}" data-parent="S-AI-00"')
def star(x,y):
 o=[cir(0,0,120,'url(#starGlow)'),el(0,0,68,9,'none',stroke='#bd8e60',stroke_width=.7,opacity=.45,transform='rotate(-23)'),
    cir(0,0,33,'url(#amber)',stroke='#f2ca91',stroke_width=1.7)]
 r=Random(3001)
 for k in range(155):
  a=r.uniform(0,2*pi);rr=sqrt(r.random())*31;u,v=rr*cos(a),rr*sin(a)
  o.append(el(u,v,r.uniform(.4,1.65),r.uniform(.32,.83),r.choice(['#e89660','#ffe3aa','#f0c774','#cc8253']),opacity=f(r.uniform(.25,.74)),transform=f'rotate({f(r.uniform(-50,50))} {f(u)} {f(v)})'))
 for d in ['M -24 -9 q 10 -11 17 -6 t 17 -3','M 3 13 q 5 -7 11 -9 t 8 -6','M -10 -28 q 9 -6 18 -1','M -25 -17 q -7 -15 4 -14 q 4 1 7 5']:
  o.append(path(d,'none','#ffde9c',1.13,opacity=.67))
 return group(o,move=f'translate({x} {y})',other='data-entity="S-AI-00"')
def reticle(x,y,r=9,col='#82989e'):
 return cir(x,y,r,'none',stroke=col,stroke_width=1.05,stroke_dasharray='3 5')+cross(x,y,r*.43,col,.7)
def system_view(stage):
 w,h=794,443;o=[sky(w,h,11,185)]
 for r,start,end in [(237,0,360),(306,-158,184),(354,-172,161)]:
  ang=list(range(start,end,2))+[end]
  o.append(points_line([proj_orbit(r,a) for a in ang],'#567681' if r==237 else ('#364e5c' if stage else '#30404c'),1.15 if r==237 else .9,stroke_dasharray=('3 10' if r!=237 and not stage else None)))
 for t in [-2,54,98,181,243]:
  a=proj_orbit(237,t);o.append(cir(a[0],a[1],2,'#6b929a'))
 o.append(star(391,227))
 x,y=proj_orbit(237,142);o.append(space_entity(stage,'P-ML-01',x,y,33,'#7ba6a5','#96a997',17,stage))
 o+=[points_line([(x-18,y+28),(x-42,y+61),(74,y+61)],'#8fb1ae',1.15),text(72,y+88,'机器学习',23,'#cde3db',560),mono(72,y+111,'P-ML-01',13,'#94adac'),
     points_line([(411,253),(435,283),(505,283)],'#bd9a6c',1.05),text(438,308,'人工智能 · 管理恒星',20,'#e9c697',520),mono(438,328,'S-AI-00',12,'#a5967e')]
 p2,p3=proj_orbit(306,-62),proj_orbit(354,12)
 if stage==0:
  x2,y2=p2;o.append(reticle(x2,y2,11))
  o+= [points_line([(x2+12,y2-4),(x2+33,y2-22),(x2+78,y2-22)],'#6d858d',.9,stroke_dasharray='3 4'),text(x2+33,y2-28,'候选',15,'#96afb5')]
 else:
  x2,y2=p2;x3,y3=p3
  o += [space_entity(stage,'P-CV-02',x2,y2,23,'#9cabc0','#ac9e88',51),
        space_entity(stage,'P-RL-03',x3,y3,18,'#8398b4','#a1a6bb',35),
        points_line([(x2+18,y2-8),(x2+35,y2-27),(x2+84,y2-27)],'#86a4a7',1),text(x2+31,y2-34,'计算机视觉',16,'#cbd7d1'),
        points_line([(x3-4,y3+17),(x3-28,y3+48),(x3-99,y3+48)],'#86a4a7',1),text(x3-101,y3+73,'强化学习',16,'#cbd7d1')]
 o += [mono(22,32,'SYSTEM / '+('EPOCH A' if not stage else 'EPOCH B'),13), badge(w-122,16,'同机位'),
       ln(w-199,h-31,w-144,h-31,'#71908f',1),ln(w-199,h-36,w-199,h-26,'#71908f',1),ln(w-144,h-36,w-144,h-26,'#71908f',1),mono(w-132,h-27,'FIXED SCALE',11,'#768d92')]
 return group(o,i=f"system-{stage}")
def system_board():
 w,h=1800,1160;o=[starts(w,h,'S01','同一恒星，两种文明密度','同相机对照初生及繁荣的人工智能星系；两者的管理恒星与机器学习行星完全同位。'),'<defs>'+common_defs()+'</defs>']
 o+=hline_top(w,'A4   /   S01     01 : 02','同一恒星，两种文明密度','人工智能星系的成长发生在行星表面与已收录分支，而不是把一颗行星变成另一颗恒星。')
 bx,by=54,224
 o += [rect(bx,by,1692,144,'#11212b',rx=6,stroke='#354b54')]
 # Macro cutaway, deliberately separate from the two true system compositions.
 mini=[sky(224,116,48,33)]
 for i,(xx,yy,sz) in enumerate([(29,67,2),(66,30,3),(138,52,4.7),(177,84,2.4),(202,29,1.8)]):
  mini.append(cir(xx,yy,sz,'#e8c487' if i==2 else '#7f979e'))
 mini += [points_line([(34,65),(65,32),(111,45),(131,50)],'#45636e',.8),el(138,52,25,12,'none',stroke='#af9c71',stroke_width=1,transform='rotate(-14 138 52)'),
          el(138,52,18,9,'none',stroke='#799997',stroke_width=.85),cross(138,52,11,'#b9a97f',.5)]
 o += [group(mini,move=f'translate({bx+12} {by+14})'),mono(320,265,'01   /   GALAXY MAP',14),text(320,303,'总览：电影级 2.5D',26,'#dde6e0',640),text(320,334,'平移、缩放与轻微视差；点击已选星系。',18,'#aac1c1'),
      path('M 826 297 h 91 m -13 -9 l 13 9 -13 9','none','#d9b079',2),ln(964,249,964,342,'#38505a',1),
      el(1031,294,41,14,'none',stroke='#6e999b',stroke_width=1,transform='rotate(-24 1031 294)'),el(1031,294,31,35,'none',stroke='#55797e',stroke_width=1,transform='rotate(-29 1031 294)'),cir(1031,294,9,'url(#amber)'),
      mono(1103,265,'02   /   SYSTEM SPACE',14),text(1103,303,'入系即开放完整 3D',26,'#dde6e0',640),text(1103,334,'可绕恒星背面、倾斜相机，再飞入行星轨道。',18,'#aac1c1')]
 for ix,stage in enumerate(["初生","繁荣"]):
  x=54+ix*864;y=412
  o += [mono(x,y,'A  /  START' if ix==0 else 'B  /  PROSPERITY',15,'#d9bb8e'),text(x,y+54,stage,40,'#f1ede0',630),
        text(x+103,y+50,'一颗正式行星' if not ix else '新增平级行星，原行星仍在原位',23,'#9cb8b9'),
        rect(x,y+76,828,477,'#0e1922',rx=6,stroke='#3c545d',stroke_width=1),
        group([system_view(ix)],move=f'translate({x+17} {y+93})'),
        text(x+2,y+591,'1 管理恒星    /    1 正式行星    /    候选不计入' if not ix else '1 管理恒星    /    3 正式行星    /    归属与导航入口不变',21,'#cfdbd4',520)]
 o += [ln(54,1044,1746,1044,'#365059',1),text(54,1081,'读图约定',18,'#e8c493',600),
       text(167,1081,'实色行星 = 已收录分支；虚线瞄点 = 建议；星尘与轨迹只是环境示意。新增照明表示城市繁荣，不是恒星。',19,'#adc1c3'),
       text(54,1115,'同一镜头 · 同一半径 · 相同既有 ID。重新归类需先预览影响，再由创造者确认；正常学习不触发迁移。',18,'#8ea4aa'),mono(1745,1115,'ORIGINAL CONCEPT   /   NOT RUNTIME',12,'#769194','end'),'</svg>']
 return ''.join(o)

# ---- S02: a projected and depth-sorted concept diorama; units are metres. ----
SX=8.9; WEST=-25; EAST=25; SOUTH=-13; NORTH=16
def proj(x,y,z=0):return (285+SX*(.839*x+.545*y),145+SX*(.244*x-.376*y-.893*z))
def depth(x,y):return .545*x-.839*y
def bank(x):return -6+1.5*sin(x/6.9)-1.7*cos((x+4)/9)
def ground(x,y):
 sh=bank(x)
 if y<=sh:return -.22
 t=min(1,(y-sh)/3.2)
 rise=(1.87+.30*sin(x*.28)+.25*cos((x+y)*.24))
 high=max(0,(y-5)/12)
 return t*(rise+high*(1.25+1.15*(.5+.5*sin(x*.23))))
def mix(a,b,t):
 av=[int(a[i:i+2],16) for i in (1,3,5)];bv=[int(b[i:i+2],16) for i in (1,3,5)]
 return '#'+''.join(f'{max(0,min(255,round(x+(y-x)*t))):02x}' for x,y in zip(av,bv))
def P3(seq,fill,stroke='none',width=0,**kw): return poly([proj(*p) for p in seq],fill,stroke,width,**kw)
def L3(seq,col,width=1,**kw):return points_line([proj(*p) for p in seq],col,width,**kw)
def soil():
 rng=Random(239);o=[]; ls=[]
 # Stream and bed have the same geometry and weather in every stage.
 w,h=570,255
 o += [rect(0,0,w,h,'#101e26'),el(297,218,192,15,'#10191e',opacity=.7)]
 xs=[WEST+i*2.5 for i in range(21)]
 for x0,x1 in zip(xs,xs[1:]):
  for yv in [SOUTH,NORTH]:
   a,b=ground(x0,yv),ground(x1,yv);col='#273a3e' if yv==SOUTH else '#405254'
   ls.append((depth((x0+x1)/2,yv),P3([(x0,yv,-2),(x1,yv,-2),(x1,yv,b),(x0,yv,a)],col,'#22343a',.45)))
 for xx in (WEST,EAST):
  ys=[SOUTH+i*(NORTH-SOUTH)/14 for i in range(15)]
  for y0,y1 in zip(ys,ys[1:]):
   ls.append((depth(xx,(y0+y1)/2),P3([(xx,y0,-2),(xx,y1,-2),(xx,y1,ground(xx,y1)),(xx,y0,ground(xx,y0))],'#33464b' if xx==EAST else '#425451','#293c40',.55)))
 o.extend(v for _,v in sorted(ls,key=lambda a:a[0])); faces=[]
 for x0,x1 in zip(xs,xs[1:]):
  b0,b1=bank(x0),bank(x1)
  faces.append((depth((x0+x1)/2,(SOUTH+(b0+b1)/2)/2),P3([(x0,SOUTH,-.18),(x1,SOUTH,-.18),(x1,b1,-.18),(x0,b0,-.18)],mix('#35595d','#416c6a',rng.uniform(.1,.68)))))
  for band in range(13):
   a,b=band/13,(band+1)/13;y00=b0+(NORTH-b0)*a;y01=b0+(NORTH-b0)*b;y10=b1+(NORTH-b1)*a;y11=b1+(NORTH-b1)*b
   coords=[(x0,y00),(x1,y10),(x1,y11),(x0,y01)];vs=[(xx,yy,ground(xx,yy)) for xx,yy in coords]
   for tt in [[0,1,2],[0,2,3]]:
    if band<2: material=mix('#55645d','#7e8570',rng.uniform(.05,.87))
    elif band<8:material=mix('#586b60','#788472',.22+.27*sin((x0+y01)*.35)+.13*rng.random())
    else:material=mix('#55635d','#8c917a',.27+.22*sin(x0*.24)+.18*rng.random())
    faces.append((sum(depth(*coords[j]) for j in tt)/3,P3([vs[j] for j in tt],material,material,.42)))
 o.extend(v for _,v in sorted(faces,key=lambda a:a[0]))
 for line in range(93):
  x=rng.uniform(WEST+.8,EAST-1.8); y=rng.uniform(SOUTH+.4,bank(x)-.7); span=rng.uniform(.2,1.9)
  o.append(L3([(x,y,-.13),(x+span,y+.08,-.13)],'#8fbcb6',rng.uniform(.4,1),opacity=f(rng.uniform(.24,.66))))
 for i in range(47):
  x=rng.uniform(WEST+2,EAST-2); y=bank(x)+rng.uniform(.1,3.65); h=ground(x,y)
  o.append(L3([(x-.2,y,h+.08),(x+.45,y+.06,h+.08)],'#b0ae96',rng.uniform(.4,1.2),opacity=.55))
 return ''.join(o)
def cham(cx,cy,w,d,c):return [(cx-w/2+c,cy-d/2),(cx+w/2-c,cy-d/2),(cx+w/2,cy-d/2+c),(cx+w/2,cy+d/2-c),(cx+w/2-c,cy+d/2),(cx-w/2+c,cy+d/2),(cx-w/2,cy+d/2-c),(cx-w/2,cy-d/2+c)]
BONE='#d7dac9';STONE='#9a9f8d';BLUE='#668d8c';GLASS='#598b8d'
def mass(x,y,w,d,base,h,col,c=.43,ribs=False,stroke=.53):
 shape=cham(x,y,w,d,min(c,w*.21,d*.21)); faces=[]; out=[]
 for i,(u,v) in enumerate(shape):
  p,q=shape[(i+1)%len(shape)];mx=(u+p)/2;my=(v+q)/2
  if abs(p-u)+abs(q-v)<1e-5:continue
  # Light from screen upper left; mechanical recesses remain darker than stone.
  shade=.27+.19*max(-1,min(1,(p-u)/(abs(p-u)+abs(q-v))))
  side=mix(col,'#182731',shade);seg=[P3([(u,v,base),(p,q,base),(p,q,base+h),(u,v,base+h)],side,mix(side,'#26393a',.2),stroke)]
  if ribs and max(abs(p-u),abs(q-v))>2:
   length=max(abs(p-u),abs(q-v));n=max(2,int(length/.64))
   for j in range(1,n):
    t=j/n;xx=u+(p-u)*t;yy=v+(q-v)*t
    seg.append(L3([(xx,yy,base+.05),(xx,yy,base+h-.06)],mix(side,'#c6d8ce',.52),.7))
  faces.append((depth(mx,my),''.join(seg)))
 out.extend(g for _,g in sorted(faces,key=lambda t:t[0]));out.append(P3([(a,b,base+h) for a,b in shape],col,mix(col,'#e5e7cf',.32),stroke))
 return ''.join(out)
def build(x,y,z,w,d,h,kind='hall'):
 sh=[mass(x,y,w+.6,d+.6,z,.35,'#969c8f'),mass(x,y,w,d,z+.35,h*.22,'#9aa391',ribs=True),
 mass(x,y,w-.23,d-.23,z+.35+h*.22,h*.50,'#679498',ribs=True),mass(x,y,w+.12,d+.12,z+.35+h*.72,h*.28,BONE,ribs=True),
 mass(x+.13,y+.1,w-.85,d-.63,z+.35+h,.17,'#8e9c93')]
 if kind=='hall':
  # Crescent of three offset roof blades and glass mechanical collars.
  for i in range(3):
   xx=x-w*.27+i*w*.25
   sh.extend([mass(xx,y,.32,d*.85,z+.52+h,.23,'#e1dfc9',.08),mass(xx,y+d*.21,w*.16,.68,z+.52+h,.32,'#617c78',.14)])
 elif kind=='lab':
  for i in (-1,1):
   sh +=[mass(x+i*w*.2,y,.75,d*.73,z+h+.4,.37,'#c3c8b3',.14)]
  sh.append(mass(x+.25,y+.35,w*.45,.85,z+h+.42,.6,'#6e9995',.16,True))
 else:sh.append(mass(x,y,w*.55,d*.32,z+h+.5,.36,'#839899',.2,True))
 # Set entrance back from southern glaze to keep a dark door depth.
 if w>4:
  sh += [P3([(x-.58,y-d/2-.01,z+.36),(x+.62,y-d/2-.01,z+.36),(x+.62,y-d/2-.01,z+1.78),(x-.58,y-d/2-.01,z+1.78)],'#293b40'),
          mass(x,y-d/2-.17,1.65,.52,z+1.75,.15,'#d1c6a8',.08)]
 return ''.join(sh)
def structure(x,y,z):
 o=[mass(x,y,7.8,4.9,z,.39,'#abae9a'),mass(x,y,7.48,4.64,z+.39,.31,'#858e7e')]
 for px in [-3.1,0,3.1]:
  for py in [-1.73,1.73]:o.append(mass(x+px,y+py,.25,.27,z+.7,2.68,'#d3d3b9',.05))
 for py in (-1.73,1.73):o.append(mass(x,y+py,6.5,.17,z+3.3,.18,'#c1b89d',.05))
 o.append(mass(x-2.39,y,1.62,3.9,z+3.45,.24,BONE))
 # Physical lifting gantry tied to first verified foundation only.
 gx,gy=x+4.6,y+2.5
 o.append(mass(gx,gy,.6,.66,z,6.0,'#bb9c6c',.09))
 o += [L3([(gx,gy,z+6),(gx-4,gy-.2,z+6)],'#c9a971',1.8),L3([(gx,gy,z+6.5),(gx-3.6,gy-.2,z+6)],'#c1ab80',1),
       L3([(gx-3.4,gy-.2,z+6),(gx-3.4,gy-.2,z+4.7)],'#d4d1af',.65)]
 o.append(mass(gx-3.4,gy-.2,1.35,.42,z+4.37,.31,'#95ada2',.07))
 return ''.join(o)
def shrub(x,y,s,seed):
 r=Random(seed);h=ground(x,y);o=[]
 o.append(L3([(x,y,h),(x,y,h+s*1.65)],'#43564d',1.05))
 for z,sz in [(s*.3,s*.76),(s*.7,s*.58),(s*1,s*.37)]:
  apex=(x+s*.09,y,h+z+sz*1.83)
  for a in [0,120,240]:
   aa,bb=radians(a),radians(a+120)
   p=(x+sz*cos(aa),y+sz*sin(aa),h+z);q=(x+sz*cos(bb),y+sz*sin(bb),h+z)
   o.append(P3([apex,p,q],r.choice(['#557269','#657d6c','#4b675e','#739181'])))
 return ''.join(o)
def stone(x,y,s,seed):
 h=ground(x,y);r=Random(seed);out=[];sh=cham(x,y,s*2,s*1.15,s*.35)
 for i,(xx,yy) in enumerate(sh):
  b,c=sh[(i+1)%len(sh)]; out.append(P3([(xx,yy,h),(b,c,h),(x-.28*s,y+.16*s,h+s*.64)],r.choice(['#979d89','#8b9580','#abb09a','#717e72'])))
 return ''.join(out)
def people(x,y,n,base=2.0):
 out=[];r=Random(9214+int(x))
 for j in range(n):
  xx=x+r.uniform(-1.25,1.25);yy=y+r.uniform(-.48,.48);u,v=proj(xx,yy,base)
  out.extend([ln(u,v,u+.1,v-4.0,'#354c4f',1.2),cir(u,v-4.95,.83,'#d9c49e')])
 return ''.join(out)
def anchor_site(stage):
 rng=Random(485);o=[soil()]; objects=[];a,b=0,1.4;h0=ground(a,b);bound=cham(a,b,13.4,9.6,.7)
 for j in range(48):
  x=rng.uniform(WEST+1,EAST-1);y=rng.uniform(bank(x)+.7,NORTH-.5)
  if abs(x)<11.4 and abs(y-2)<7.0:continue
  if j%4==1:
   val=stone(x,y,rng.uniform(.46,1.38),461+j)
  else:val=shrub(x,y,rng.uniform(.82,1.97),351+j)
  objects.append((depth(x,y),val))
 if stage>=1:
  # Review boundary is a diagram overlay on an empty site, not jobs or physical construction.
  seq=[(x,y,ground(x,y)+.16) for x,y in bound+[bound[0]]]
  if stage==1:o.append(L3(seq,'#d8c69c',1.45,stroke_dasharray='4 4'))
 if stage>=2:
  o.append(P3([(x,y,h0+.04) for x,y in bound],'#929c8c','#b3bba5',.9))
  for off in [-3,-1,1,3]:
   o.append(L3([(-5,off,h0+.08),(6,off,h0+.08)],'#a9b2a0',.55))
  for k in range(6):
   o.append(mass(-2.4,-3.7-.25*k,4.4,.42,h0-.12*k,.24,'#a4a894',.1))
  main=structure(a,b,h0+.12) if stage==2 else build(a,b,h0+.12,7.6,4.8,3.86+(.78 if stage>=4 else 0))
  objects.append((depth(a,b),main))
 if stage>=3:
  def add(x,y,v):objects.append((depth(x,y),v))
  add(-5.35,3.7,build(-5.35,3.7,h0,2.6,3.2,2.18,'aux'))
  add(5.35,3.3,build(5.35,3.3,h0,2.9,3.1,2.37,'aux'))
  # Raised porticos / sheltered walks, not independent evidence objects.
  add(-4.1,.15,mass(-4.1,.15,2.1,.6,h0+1.55,.25,'#c4ccb8',.15))
  add(4.15,.15,mass(4.15,.15,1.98,.66,h0+1.55,.25,'#c4ccb8',.16))
  add(-1.2,-2.4,people(-1.2,-2.4,5,h0+.08))
  for x in [-5.6,5.6]:
   for ky in range(3):add(x,-1.7+ky*.9,shrub(x,-1.7+ky*.9,.63,110+ky))
 if stage>=4:
  # Practices earn a context-specific annex only where supporting project evidence exists.
  for x,y,w,d,hh,t in [(-9.4,-.8,4.15,3.25,2.75,'lab'),(8.55,2.6,3.38,3.07,2.34,'aux'),(7.3,6.5,2.17,3.3,1.7,'aux')]:
   tz=ground(x,y)
   add(x,y,build(x,y,tz,w,d,hh,t))
  o.append(L3([(-9.3,-2.7,h0),(-5.2,-2.8,h0),(1.3,-2.8,h0),(8.6,.3,h0)],'#d0bb92',2.2))
  if stage==5:
   # A paid aesthetic screen: free-standing copper wind fins on a retained existing plinth.
   for i in range(6):
    x,y=3+i*.36,-3.4
    add(x,y,P3([(x,y,h0+.15),(x+.12,y,h0+.13),(x+.28,y+.06,h0+2.4+i*.14),(x-.05,y+.05,h0+1.9+i*.12)],'#c59d70','#e3ba86',.55))
 o.extend(v for _,v in sorted(objects,key=lambda item:item[0]))
 # Fixed survey pin projected from the very same world coordinates in all six panels.
 px,py=proj(-7.1,-3.6,ground(-7.1,-3.6)+.22)
 o.append(cross(px,py,5.2,'#f1d194',.9));o.append(cir(px,py,3.4,'none',stroke='#d1bc86',stroke_width=.6))
 o+= [mono(13,20,'TERRACE  E17',10,'#8eabab'),mono(555,20,'+225 E   +075 N',10,'#8eabab','end')]
 return group(o,i=f'site-state-{stage}',other=f'data-anchor="TERRACE-E17" data-knowledge="'+('none' if stage==0 else 'K-ATTN')+'"')
def site_board():
 w,h=1920,1360;o=[starts(w,h,'S02','同一块台地，五种学习状态','五种发展状态和一个反例均为同机位、同地形的合成样板。琥珀十字是固定测绘参照，不是学习资产。'),'<defs>'+common_defs()+'</defs>']
 o+=hline_top(w,'A4   /   S02     02 : 02','同一块台地，五种学习状态','人工智能星系 › 机器学习行星 › 东侧台地。读每格中央同一处地块：什么让第一根承重柱真正出现？')
 dat=[
 ('01','自然原貌','NATURAL','未收录','岩涧、树影与基岩先于知识存在。','琥珀十字是测绘参照，不是设施。'),
 ('02','收录待建','REGISTERED','仅留边界','同一地形，K-ATTN 已收录，仅叠加虚线范围。','记笔记、指定重点或等上一夜，仍不动土。'),
 ('03','首次核验后初建','UNLOCKED','获准施工','K-ATTN 原位出现台基、梁柱与吊装。','触发：首次独立核验通过；只结算一次。'),
 ('04','有效复习后成组','RETAINED','持续学习','原址主体、连廊、庭院与侧翼逐步形成。','持续学习与有效复习 ≠ 取得实践设施。'),
 ('05','深度掌握的街区','ESTABLISHED','分项取证','主体仍是原楼；经验证的实践成果才开实验翼。','同一成果共用记录，附楼不增加知识点。'),
 ('≠','只换装饰，不升级','CONTROL','独立反例','与 05 同样的建筑，只多了一列铜色风叶。','消费、重播、切昼夜、重复提交均不加掌握。')]
 for i,(num,title,en,tag,c1,c2) in enumerate(dat):
  x=54+(i%3)*609;y=234+(i//3)*429
  o += [rect(x,y,594,401,'#12222c',rx=7,stroke='#34515b',stroke_width=1),
        mono(x+18,y+32,num+' / '+en,13,'#d0b388' if i<5 else '#8fc4bb'),
        text(x+18,y+75,title,30,'#ebebe1',640),text(x+568,y+69,tag,17,'#a2bfbd',500,'end'),
        group([anchor_site(i)],move=f'translate({x+12} {y+85})'),
        text(x+18,y+360,c1,17,'#d7ded4',480),text(x+18,y+386,c2,16,'#9fb5b7')]
 o += [ln(54,1116,w-54,1116,'#3b555d',1),
       mono(54,1152,'FIELD NOTE   /   INTERPRETATION',15,'#d1b385'),
       text(54,1196,'地块与身份',26,'#e0e5dc',600),text(54,1230,'东侧台地 (+225, +75) m；收录后知识 ID 始终是 K-ATTN。',17,'#b0c2bf'),text(54,1257,'同一正交视角与日照；球体、布局与进入建筑的身份不变。',17,'#a0b7b9'),
       text(696,1196,'开放设施不等于新增知识',26,'#e0e5dc',600),text(696,1230,'有效证据决定学习与实践，环境和装饰没有学习收益。',17,'#b0c2bf'),text(696,1257,'功能附楼引用既有成果，不重记贡献，也不扩大分母。',17,'#a0b7b9'),
       text(1321,1196,'成长有边界',26,'#e0e5dc',600),text(1321,1230,'主体成长有上限。复核纠错可降级，保留历史与建设。',17,'#b0c2bf'),text(1321,1257,'离线只推进已解锁工程，待抽查扩建不自动完工。',17,'#a0b7b9'),
       ln(54,1287,w-54,1287,'#2e4650',1),
       text(54,1322,'合成概念图，不写入学习数据；不代表运行时建模、施工动画、画质、帧率或真用户验收。',16,'#839da2'),mono(w-54,1322,'ORIGINAL VECTOR STUDY   /   A4',12,'#839da2','end'),'</svg>']
 return ''.join(o)
def main(out):
 out.mkdir(parents=True,exist_ok=True)
 for name,svg in [('S01-system',system_board()),('S02-site',site_board())]:
  (out/(name+'.svg')).write_bytes((svg+'\n').encode('utf8'))
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=Path(__file__).resolve().parent);main(ap.parse_args().out)
