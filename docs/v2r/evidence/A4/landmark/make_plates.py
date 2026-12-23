# A4 original figure assembly. Pillow 12+, no font files distributed.
# If outside Windows, set A4_CJK_REGULAR / A4_CJK_BOLD to installed CJK fonts.
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import json,math,os,sys
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent
M=json.loads((root/'measurements.json').read_text('utf-8'));S=json.loads((root/'sections.json').read_text('utf-8'))
reg=os.environ.get('A4_CJK_REGULAR',r'C:\Windows\Fonts\msyh.ttc');bold=os.environ.get('A4_CJK_BOLD',r'C:\Windows\Fonts\msyhbd.ttc')
def font(n,b=False):return ImageFont.truetype(bold if b else reg,n)
PAPER='#eae9e1';DARK='#17292e';CARD='#21353a';BORDER='#40575c';INK='#e8e6d9';MUTE='#bbc9c5';GOLD='#e9b57a';TEAL='#80b9b6'
def text(d,x,y,s,n=22,color=INK,b=False,anchor=None):d.text((x,y),s,font=font(n,b),fill=color,anchor=anchor)
def line(d,xy,col=BORDER,w=1):d.line(xy,fill=col,width=w)
def photo(im,n,xy,size):
    p=Image.open(root/(n+'.png')).convert('RGBA');p=p.resize(size,Image.Resampling.LANCZOS);im.paste(p,xy,p)
def heading(d,n,cn,en):
    text(d,55,30,'COGNISPHERE  /  AI CIVILIZATION   ·   ORIGINAL DESIGN',18,TEAL,True)
    text(d,55,67,cn,48,INK,True);text(d,59,138,en,19,MUTE)
    text(d,1713,58,'A4  /  '+n,31,GOLD,True,'ra')
def scale(d,x,y,pxperm,m,clr=MUTE):
    ex=x+pxperm*m;line(d,(x,y,ex,y),clr,3);line(d,(x,y-5,x,y+5),clr,2);line(d,(ex,y-5,ex,y+5),clr,2)
    text(d,x,y+9,'0',15,clr);text(d,ex,y+9,str(m)+' m',15,clr,anchor='ra')
def dashed(d,xy,clr):
    (x,y,x1,y1)=xy
    ll=math.hypot(x1-x,y1-y)
    if ll<1:return
    for i in range(0,int(ll),10):
        j=min(i+4,ll);line(d,(x+(x1-x)*i/ll,y+(y1-y)*i/ll,x+(x1-x)*j/ll,y+(y1-y)*j/ll),clr,1)
im=Image.new('RGB',(1768,1660),DARK);d=ImageDraw.Draw(im);heading(d,'01','潮汐经纬仪 · 等比四视图','同一模型、同一米制比例。正、侧、背三幅采用同一地面标高；俯视北向为上。')
s=574
cards=[('front','01 / 南正立面','从南入口看向 +Y','XZ',49),('side','02 / 东侧立面','从东侧看向 −X','YZ',49),('top','03 / 顶视平面','从 +Z 俯看；上北 +Y','XY',0),('back','04 / 北背立面','从后部检修廊看向 −Y','XZ',49)]
for i,(img,title,info,plane,z0) in enumerate(cards):
    left=50+(i%2)*843;top=190+(i//2)*674;w=825;h=653
    d.rounded_rectangle((left,top,left+w,top+h),radius=14,fill=CARD,outline=BORDER,width=1)
    text(d,left+24,top+18,title,26,INK,True);text(d,left+25,top+56,info,17,MUTE)
    px,py=left+28,top+58;photo(im,img,(px,py),(s,s))
    if img!='top':
        for height,cap in ((103,'外环顶'),(55,'球心轴'),(0,'完成地面')):
            yp=py+(0.5-(height-z0)/138)*s;dashed(d,(px+s*.69,yp,left+w-105,yp),'#52696b');text(d,left+w-20,yp-12,f'{height} m',18,GOLD,True,'ra');text(d,left+w-20,yp+13,cap,14,MUTE,anchor='ra')
    else:
        x=left+698;y=top+184; line(d,(x,y+52,x,y),GOLD,3);d.polygon([(x,y-9),(x-8,y+11),(x+8,y+11)],fill=GOLD);text(d,x,y-40,'N / +Y',17,GOLD,True,'ma')
        text(d,left+w-20,top+337,'Ø120 m',21,GOLD,True,'ra');text(d,left+w-20,top+369,'台基外缘',15,MUTE,anchor='ra')
        text(d,left+w-20,top+451,'−Y',20,GOLD,True,'ra');text(d,left+w-20,top+481,'南向进入',15,MUTE,anchor='ra')
    scale(d,left+39,top+h-52,s/138,20);text(d,left+w-20,top+h-34,plane+'  /  ORTHOGRAPHIC',15,MUTE,anchor='ra')
line(d,(55,1553,1713,1553));text(d,58,1576,'三环外径  96 / 73 / 50 m     ·     悬球名义外径  32 m     ·     向内量环带厚度，沿轴量全宽。',22,INK,True)
text(d,58,1622,'A4 原创离线概念图   /   非浏览器截图、非建筑施工图、非 G0 通过证明',16,MUTE)
im.save(root/'orthographic-board.png',optimize=True)
# Assembly / section plate. Every annotated part on the exploded figure uses a real projected source point.
im=Image.new('RGB',(1768,1690),DARK);d=ImageDraw.Draw(im);heading(d,'02','从轴承到门窗 · 装配与剖面','这三张截面直接切自当前 .blend 的求值网格。剖切位置和单位可在 sections.json 及脚本中核查。')
def card(x,y,w,h,title,sub):
    d.rounded_rectangle((x,y,x+w,y+h),radius=13,fill=CARD,outline=BORDER,width=1);text(d,x+19,y+12,title,24,INK,True);text(d,x+20,y+48,sub,16,MUTE)
card(50,190,984,601,'B / 东主承座：沿本地 Y 轴拆开','同一套原生轴承网格的链接副本。只为观察把前后盖错开，轴心与滚轮不移动。')
card(1052,190,663,601,'C / 接触面与固定轴座','整体和局部是同一东侧前轴盖。1 m 指中央视线至实际受检表面。')
x,y,w,h=69,273,946,410
p=Image.open(root/'exploded.png').convert('RGB');p.thumbnail((w,h),Image.Resampling.LANCZOS);ex=x+(w-p.width)//2;ey=y+(h-p.height)//2;im.paste(p,(ex,ey))
tags=[('front fasteners','1',(-45,71)),('front bearing cover','2',(-22,-42)),('front cheek','3',(51,57)),('wheel','4',(-44,-62)),('axle','5',(23,76)),('rear cheek','6',(50,57)),('rear cover','7',(15,-40)),('rear fasteners','8',(63,-20))]
for key,num,(dx,dy) in tags:
    xx,yy=M['plate_anchors_uv'][key];a=ex+p.width*xx;b=ey+p.height*yy;cx=a+dx;cy=b+dy;line(d,(a,b,cx,cy),DARK,3);line(d,(a,b,cx,cy),GOLD,1)
    d.ellipse((cx-12,cy-12,cx+12,cy+12),fill=DARK,outline=GOLD,width=2);text(d,cx,cy-1,num,14,INK,True,'mm')
text(d,75,703,'① 前紧固件　② 前轴承盖　③ 前叉板　④ 滚筒 / 轨道接触　⑤ 轴与隔圈',17,INK)
text(d,75,738,'⑥ 后叉板　⑦ 后盖　⑧ 后紧固件。固定叉板把力传给下承座，不随环转。',17,MUTE)
def contained(img,box):
    p=Image.open(root/(img+'.png')).convert('RGB');x,y,w,h=box;p.thumbnail((w,h),Image.Resampling.LANCZOS);im.paste(p,(x+(w-p.width)//2,y+(h-p.height)//2))
contained('joint',(1069,271,630,238));contained('contact',(1069,522,630,183))
text(d,1074,717,'上：整体斜视　／　下：距前轴承盖 1.000 m 的静态近看。',16,INK)
# Color-coded real slice lines. Source material colors are lightened on technical dark paper.
sec_colors={'M01':'#94a8a7','M02':'#b4c5b8','M03':'#f3e4c9','M04':'#b9cfca','M05':'#7b93a0','M06':'#c5dbe1','M07':'#d69e63','M08':'#50c2c8','M09':'#6cafac','M10':'#f1b75f','M11':'#8b8a96','M12':'#7db9be'}
def drawsection(k,xx,yy,w,h,label):
    r=S[k];a,b,c,e=r['bounds'];z=min(w/(c-a),h/(e-b));x=xx+(w-(c-a)*z)/2;y=yy+(h-(e-b)*z)/2
    for mat,x0,y0,x1,y1 in r['segments']:
        line(d,(x+(x0-a)*z,y+(e-y0)*z,x+(x1-a)*z,y+(e-y1)*z),sec_colors.get(mat,MUTE),2)
    text(d,xx,yy+h+16,label,15,GOLD);scale(d,xx+w-135,yy+h+30,z,.25 if k=='window' else 1)
for i,(k,title,sub,cap) in enumerate([('ring','A–A / 外环材料截面','R01 · 方位角 +6.65° · 轴向横读','轨头实体外缘、叠壳、芯腹板'),('window','B–B / 南翼高窗','X = +5.471 m · 竖向切真实开口','玻璃退入窗框；上楣与下槛分开'),('entry','C–C / 门厅退进','X = +0.691 m · 南侧门扇中心','檐口、过梁、玻璃与地槛')]):
    xx=50+i*560
    card(xx,814,544,452,title,sub);drawsection(k,xx+23,907,497,255,cap)
card(50,1291,1665,327,'材质分区 / 分件有本色，天气不负责区分结构','用于交接的 sRGB 色样。粗糙度、金属度与玻璃透射的具体参数见报告，不按照片反推颜色。')
chips=[('M01','矿石基座','647675'),('M03','骨白涂层','e9deca'),('M04','珍珠合金','c1ccc8'),('M05','石墨腹板','263841'),('M06','裸露精钢','9faeaf'),('M07','轴套青铜','ae8760'),('M08','烟青玻璃','24535d'),('M10','局部琥珀','eeb368')]
for i,(kk,cn,hx) in enumerate(chips):
    x=73+(i%4)*409;y=1380+(i//4)*98
    d.rounded_rectangle((x,y,x+74,y+57),radius=6,fill='#'+hx,outline='#71868a',width=1);text(d,x+88,y-1,kk+' · '+cn,19,INK,True);text(d,x+88,y+34,'#'+hx.upper(),16,MUTE)
text(d,56,1642,'A4 原创装配研究  /  几何间隙不是结构强度、寿命或实时性能验证。',17,MUTE)
im.save(root/'assembly-board.png',optimize=True)

