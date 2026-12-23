# Project-original A4 study; see the repository LICENSE.
"""Build the A4 editorial plates from original Blender frames. Pillow + NumPy, no network.
Run 'python city_plates.py'; all outputs are original local concept illustrations."""
from pathlib import Path
import os, math, json, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from city_layout import ANCHORS, ISLE, COAST, height, coast, isle_term, VIEW
D=Path(__file__).resolve().parent
def font(sz,bold=False,latin=False):
 keys=[os.getenv('COGNISPHERE_FONT_BOLD' if bold else 'COGNISPHERE_FONT','')]
 if latin:keys+=['C:/Windows/Fonts/segoeuib.ttf' if bold else 'C:/Windows/Fonts/segoeui.ttf']
 keys+=['C:/Windows/Fonts/msyhbd.ttc' if bold else 'C:/Windows/Fonts/msyh.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc' if bold else '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']
 for v in keys:
  if v and Path(v).is_file():return ImageFont.truetype(v,sz)
 raise RuntimeError('A CJK font is required; set COGNISPHERE_FONT and COGNISPHERE_FONT_BOLD.')
paper='#eeeee5'; ink='#162d35'; accent='#97612d'; teal='#30676c'; soft='#4a615e';steel='#84988e';rule='#bbc7bc';white='#fffdf4'
def tx(d,xy,s,size=20,color=ink,bold=False,latin=False):d.text(xy,s,font=font(size,bold,latin),fill=color,stroke_width=0)
def rule_at(d,x1,x2,y):d.line((x1,y,x2,y),fill=rule,width=2)
def hdr(im,k,t,sub):
 d=ImageDraw.Draw(im);d.rectangle((0,0,im.width,12),fill='#305b60');tx(d,(50,32),'COGNISPHERE   /   CIVILIZATION SURVEY     •     A4',18,teal,True,True);tx(d,(im.width-315,32),k,17,accent,True,True);tx(d,(50,66),t,41,ink,True);tx(d,(53,132),sub,21,soft);rule_at(d,50,im.width-50,181)
def raw(name):return Image.open(D/(name+'.png')).convert('RGB')
def place(im,name,xy,w,h):
 z=raw(name).resize((w,h),Image.Resampling.LANCZOS);im.paste(z,xy)
def badge(d,xy,tag,bg=ink):
 x,y=xy;d.rounded_rectangle((x-16,y-15,x+16,y+15),4,fill=bg,outline='#f0eddf',width=2);ft=font(17,True,True);d.text((x,y),tag,font=ft,anchor='mm',fill=white)
def ui_note(d,xy,s):tx(d,xy,s,17,soft)
def gridloc(x,y):
 # Blender ORTHO; optic axis at (-60,-140) and 2100m x1540m footprint.
 return (x+1110)/2100,(630-y)/1540
def prj(view,p,wh=(1440,810)):
 a,t,l=VIEW[view];a=np.array(a,dtype=float);f=np.array(t,dtype=float)-a;f/=np.linalg.norm(f);r=np.cross(f,[0,0,1]);r/=np.linalg.norm(r);u=np.cross(r,f);v=np.asarray(p)-a;z=float(v@f);W,H=wh
 return W/2+(v@r)*W*l/(36*z),H/2-(v@u)*W*l/(36*z)
def ball(size=495,R=1400000.,anc=(24.,17.),obs=(9.,12.)):
 # Orthographic globe; local ENU patch is constrained to the actual planning coast.
 t=np.linspace(-1.04,1.04,size);X,Y=np.meshgrid(t,-t);valid=X*X+Y*Y<=1.;Z=np.sqrt(np.maximum(0.,1-X*X-Y*Y))
 phi0,lam0=np.radians(obs[1]),np.radians(obs[0]);lng=np.arctan2(X,Z*np.cos(phi0)-Y*np.sin(phi0))+lam0;lat=np.arcsin(np.clip(Y*np.cos(phi0)+Z*np.sin(phi0),-1,1));la0,lo0=np.radians(anc[1]),np.radians(anc[0]);x=R*np.cos(la0)*((lng-lo0+np.pi)%(np.pi*2)-np.pi);y=R*(lat-la0)
 def relief(a,b):
  return .74*np.sin(3*a+1.25*np.cos(3*b))+.41*np.cos(4.5*b-1.8*a)+.27*np.sin(10*a+6*b)+.16*np.sin(13*b-9*a)+.11*np.cos(23*a+11*b)+.04*np.sin(38*a-43*b)
 f=relief(lng,lat)-relief(lo0,la0);gl=f>0
 nei=(abs(x)<1400)&(abs(y)<1500);local=np.zeros_like(nei)
 for i,j in zip(*np.nonzero(nei)):local[i,j]=(y[i,j]>=coast(x[i,j]) or isle_term(x[i,j],y[i,j])>=0)
 gl[nei]=local[nei]
 tex=np.sin(lng*46+6*np.cos(lat*17))*.04+np.cos(lat*58-lng*48)*.035
 lith=np.clip(.34+.50*f+tex,0,1)
 landRGB=np.stack((.36+.25*lith,.43+.19*lith,.39+.13*lith),axis=-1)
 waterRGB=np.stack((.115+.025*np.cos(lat*6),.255+.035*np.cos(lat*5),.30+.035*np.cos(lng*4)),axis=-1)
 diffuse=np.clip(-.58*X+.57*Y+.58*Z,0,1)
 r=np.where(gl[...,None],landRGB,waterRGB)*(.47+.63*diffuse[...,None])
 sw=np.sin(10*lat+2.7*np.sin(4*lng+5*lat)+4*np.sin(2*lng))+np.sin(17*lat-4*lng+.7*np.cos(16*lng))+ .29*np.cos(34*lat+17*lng)
 clouds=np.clip((sw-.63)/1.25,0,.64)
 r=(1-clouds[...,None])*r+clouds[...,None]*np.array([.77,.80,.76])*(.53+.45*diffuse[...,None])
 limb=np.power(1-Z,6)*.70;r+=np.stack((.16*limb,.32*limb,.35*limb),axis=-1)
 bg=np.zeros_like(r)+np.array([.057,.116,.143]);r=np.where(valid[...,None],r,bg);img=Image.fromarray(np.uint8(np.clip(r*255,0,255)))
 dl=lo0-lam0;xp=np.cos(la0)*np.sin(dl);yp=np.sin(la0)*np.cos(phi0)-np.cos(la0)*np.cos(dl)*np.sin(phi0)
 px,py=((xp/1.04+1)*(size-1)/2,(1-yp/1.04)*(size-1)/2);d=ImageDraw.Draw(img);d.ellipse((px-7,py-7,px+7,py+7),outline='#f2c17b',width=2);d.line((px+9,py,px+56,py-25,px+78,py-25),fill='#f2c17b',width=2);tx(d,(px+61,py-49),'A',16,'#ffe0a5',True,True)
 return img
def atlas():
 im=Image.new('RGB',(1760,1180),paper);d=ImageDraw.Draw(im);hdr(im,'PLATE 01  /  GEOGRAPHY','从轨道定位一座海湾','先确认同一颗行星，再用同一条岸线、岬角与分叉山脊逐级找回城市。北向上；中心台基为局部坐标原点。')
 tx(d,(54,204),'01    轨道定位盘',25,ink,True);tx(d,(609,204),'02    海湾与山谷｜正射总平面',25,ink,True)
 im.paste(ball(510),(54,253));tx(d,(68,713),'ORBIT REGISTER  /  24° E   17° N',15,'#d8e9e5',True,True)
 mx,my,mw,mh=609,253,1097,805
 place(im,'plan-north',(mx,my),mw,mh);d.rectangle((mx,my,mx+mw,my+mh),outline='#71867d',width=1)
 for k,(x,y) in ANCHORS.items():
  if k.startswith('G'):continue
  U,V=gridloc(x,y);badge(d,(round(mx+mw*U),round(my+mh*V)),k[0],accent if k.startswith('A') else ink)
 # scale and true north are not rotated by a map-artist convention
 d.rounded_rectangle((mx+18,my+15,mx+257,my+59),5,fill='#e8e9de');tx(d,(mx+29,my+19),'0',14);tx(d,(mx+124,my+19),'200 m',14);lx=mx+30;ly=my+49;dx=round(mw*200/2100);d.line((lx,ly,lx+dx,ly),fill=ink,width=4)
 nx=mx+mw-36;ny=my+65;d.polygon([(nx,ny-34),(nx-8,ny-10),(nx+8,ny-10)],fill=white,outline=ink);d.line((nx,ny-8,nx,ny+4),fill=ink,width=3);tx(d,(nx-6,ny+8),'N',16,ink,True,True)
 tx(d,(56,794),'A  圈出的是地理位置，不是可见的机械环。',20,ink,True)
 for j,s in enumerate(['本图假设球半径 1,400 km；这不是产品常量。','直径 96 m 的环，在 510 px 整球图上不足 0.02 px。','放大框由同一坐标的局部地形实绘，非第二座预制城。']):tx(d,(56,837+j*38),s,18,soft)
 rule_at(d,56,559,966);tx(d,(57,992),'图例  /  平面坐标按米记录',19,teal,True)
 tx(d,(57,1033),'A 台基 (0, 0)     B 西长岬 (−655, −805)',17,ink);tx(d,(57,1067),'C 东钩岬 (555, −595)     D 潮汐岛 (308, −464)',17,ink)
 tx(d,(609,1082),'E 西北分叉脊 (−480, 280)     F 东台地 (225, 75)     ┃     纵向入城：从 −Y（南）到 +Y（北）',19,ink,True)
 rule_at(d,50,1710,1120);ui_note(d,(54,1137),'A4 原创概念图｜轨道圆盘为原创示意，正射为同一 Blender 城市场景；未验证连续自由飞行、交互或成品环境。')
 im.save(D/'01-orbit-bay-atlas.jpg',quality=91,optimize=True)
def numbered(d,num,x,y,title,body):
 tx(d,(x,y),num,18,accent,True,True);tx(d,(x+47,y-6),title,26,ink,True)
 for i,v in enumerate(body):tx(d,(x+47,y+39+i*31),v,17,soft)
def approach():
 im=Image.new('RGB',(1760,1784),paper);d=ImageDraw.Draw(im);hdr(im,'PLATE 02  /  APPROACH','由海入城：地形先于建筑被认出','三张照片均由同一份可编辑的城市模型离线渲染。改变的是镜头，不是山脊、岸线、路网或构件的比例。')
 place(im,'v05-hero',(54,212),1652,929);d.rounded_rectangle((66,223,362,263),5,fill='#ebebe0');tx(d,(78,230),'V05  /  南湾西侧，向东北望',17,ink,True)
 numbered(d,'01',56,1179,'V04  穿过海岬，找回山谷',['云带留在航线两侧。长短两岬围出湾口；分叉山脊在城后。'])
 numbered(d,'02',905,1179,'V06  低位抵达，确认是同一个核心',['入口在南侧；环内能看到深青晶球，地台和两侧承台接地。'])
 place(im,'v04-arrival',(54,1268),801,450);place(im,'v06-ai',(905,1268),801,450)
 rule_at(d,54,1706,1735);ui_note(d,(54,1747),'A4 原创概念图｜港口、城区和山谷为可转动的真实几何；不是实时画面，也不是最终贴图、材质或大气品质承诺。')
 im.save(D/'02-coast-approach.jpg',quality=92,optimize=True)
def marker(d,view,p,rect,tag,col):
 x,y,w,h=rect;a,b=prj(view,p);xx=round(x+w*a/1440);yy=round(y+h*b/810)
 d.ellipse((xx-4,yy-4,xx+4,yy+4),fill=white,outline=col,width=2);d.line((xx+4,yy-3,xx+28,yy-27,xx+43,yy-27),fill=col,width=3)
 badge(d,(xx+51,yy-27),tag,col)
def comparison():
 im=Image.new('RGB',(1760,1415),paper);d=ImageDraw.Draw(im);hdr(im,'PLATE 03  /  IDENTITY','同一片海湾，两种城市身份','上排固定摄影机、海岸、道路和地理原点；下排用真实近景澄清小建筑身份。两列是互斥的城市设定，不是并排的双城。')
 for i,(name,title,sub) in enumerate([('v05-ai','专属 AI 城','三层立环＋悬浮晶球；外围只有三座空中小平台。'),('v05-generic','通用示例城','公共中庭占据中心；独立的折页知识馆坐落于东南街区。')]):
  x=54+i*846;tx(d,(x,206),title,29,ink,True);tx(d,(x,253),sub,18,soft);place(im,name,(x,297),806,453)
  marker(d,name,(0,0,70 if i==0 else 26),(x,297,806,453),'A' if not i else 'H',teal)
  marker(d,name,(225,76.4,3.4) if i==0 else (100,-50,12),(x,297,806,453),'F' if not i else 'G',accent)
 for i,(v,t,ls) in enumerate([('e17-detail','F  /  AI 东台地 · K-ATTN',['同一 (+225,+75) 地块：扁长方馆、三道屋顶板、南门及两侧附廊。','按 S02 状态三尺寸重建；岩涧是 S02 近尺度局部意向。']),('generic-detail','G  /  通用街区 · 折页知识馆',['(+100,−50) 引入同一原生外立面：三折坡屋顶、后双通风刃、南门。','不是中心 H：H 是沿轴线展开的公共中庭，没有机械环或知识馆身份。'])]):
  x=54+i*846;tx(d,(x,788),t,25,ink,True);place(im,v,(x,843),806,453)
  for j,line in enumerate(ls):tx(d,(x,1311+j*31),line,17,soft)
 rule_at(d,54,1706,1383)
 im.save(D/'03-ai-generic-comparison.jpg',quality=92,optimize=True)
def section():
 im=Image.new('RGB',(1760,1160),paper);d=ImageDraw.Draw(im);hdr(im,'PLATE 04  /  SECTIONS','把海、城市和山脊放回同一把尺','上图为城市中心纬线（Y=0）的真实地形截面；下图仅绘原点地标正立投影。图中不把远处建筑硬贴在剖切面上。')
 x0,y0,sc=863,651,.83
 X=lambda v:x0+v*sc
 Y=lambda z:y0-z*sc
 tx(d,(54,206),'01    东西向地形截面  /  水平＝垂直',23,ink,True)
 for z in [0,100,200,300,400]:
  y=Y(z);d.line((103,y,1620,y),fill=rule,width=1);tx(d,(57,y-15),str(z),15,soft,False,True)
 coords=[(X(i),Y(height(i,0))) for i in range(-910,911,4)]
 d.polygon(coords+[(X(910),y0+2),(X(-910),y0+2)],fill='#89978b');d.line(coords,fill=teal,width=4);d.line((103,y0,1620,y0),fill=ink,width=2)
 for a in [-900,-600,-300,0,300,600,900]:
  x=X(a);d.line((x,y0,x,y0+9),fill=ink,width=2);tx(d,(x-22,y0+17),str(a)+'m',15,soft,False,True)
 for rad,col in [(48,accent),(36.5,teal),(25,soft)]:
  d.ellipse((X(-rad),Y(55+rad),X(rad),Y(55-rad)),outline=col,width=2)
 d.ellipse((X(-16),Y(71),X(16),Y(39)),fill=teal);d.line((X(-60),Y(3),X(60),Y(3)),fill=ink,width=3)
 tx(d,(185,272),'西山脊',22,teal,True);tx(d,(790,509),'A 台基  z = 0',21,ink,True);tx(d,(1338,405),'东侧山坡',21,teal,True)
 rule_at(d,54,1706,719);tx(d,(54,739),'02    子午环正立投影  /  从南往北',22,ink,True)
 # Physical ring outlines, rotations are Rz(yaw) @ Rx(tilt). X right, z up.
 px,py,scale=560,1083,2.76
 def front(x,z):return px+x*scale,py-z*scale
 d.line((260,py,867,py),fill=rule,width=3);d.line((*front(-60,2),*front(60,2)),fill=ink,width=6)
 for R,bw,t,q,c,w in [(48,3.8,0,0,'#718888',4),(36.5,2.65,25,48,'#426671',4),(25,2.05,-58,-35,'#a88761',3)]:
  t,q=math.radians(t),math.radians(q)
  for r in [R,R-bw]:
   pts=[]
   for j in range(181):
    a=j*math.tau/180;o=r*math.cos(a);s=r*math.sin(a);xx=math.cos(q)*o+math.sin(q)*math.sin(t)*s;zz=55+math.cos(t)*s;pts.append(front(xx,zz))
   d.line(pts,fill=c,width=w)
 x1,y1=front(-16,71);x2,y2=front(16,39);d.ellipse((x1,y1,x2,y2),fill='#56828c',outline=ink,width=3)
 for x in [-29,29]:d.polygon([front(x-7,2),front(x-3,20),front(x+4,20),front(x+7,2)],fill='#627573')
 tx(d,(905,768),'地标基座中心 (0, 0, 0)   ·   +Z 为上',24,ink,True)
 for j,v in enumerate(['台基 Ø120 m；最大立环 Ø96 m，环顶约 z = 103 m。','三环圈心、悬浮核心共用 (0, 0, 55)；球直径 32 m。','主立环站在 XZ 平面，南入口面向 −Y。','浅色是受力外圈；深色是活动与阴影，琥珀仅作导航提示。','上图地标只标范围；下图才按真实倾角投影。']):tx(d,(907,828+j*43),v,19,soft)
 rule_at(d,54,1706,1107);ui_note(d,(54,1120),'依据：同一高度函数与 landmark 原始坐标。只比较尺度和轮廓，不代表日后道路净空、施工结构或运行时动力学已验收。')
 im.save(D/'04-relief-elevation.jpg',quality=90,optimize=True)
def register():
 records={name:{'position_m':a,'target_m':t,'lens_mm':lens,'sensor_mm':36,'render_px':[1440,810],'anchor_xy_px':{k:[round(n,2) for n in prj(name,(x,y,height(x,y)))] for k,(x,y) in ANCHORS.items()}} for name,(a,t,lens) in VIEW.items()}
 obj={'basis':'+X east +Y north +Z up; meter','not_product_camera':True,'perspective':records,'plan-north':{'camera_m':[-60,-140,3200],'width_m':2100,'height_m':1540,'x_range':[-1110,990],'y_range':[-910,630],'resolution_px':[1365,1001]},'planet_locator':{'longitude_east':24,'latitude_north':17,'illustrative_radius_km':1400,'globe_px':510,'nominal_outer_ring_projection_px':round(510*96/2800000,5),'native_orbit_render':False}}
 (D/'camera-register.json').write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
if __name__=='__main__':
 atlas();approach();comparison();section();register()
