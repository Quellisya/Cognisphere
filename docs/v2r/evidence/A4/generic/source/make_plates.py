"""Compose original A4 concept sheets. Requires Pillow; optional FOLIO_FONT / FOLIO_BOLD paths. No downloads. SPDX-License-Identifier: Apache-2.0."""
from pathlib import Path
import os, math, sys, re, json
from html import escape
from PIL import Image,ImageDraw,ImageFont,ImageOps
BASE=Path(__file__).resolve().parent.parent
R=BASE/'renders';OUT=BASE/'plates';OUT.mkdir(exist_ok=True)
def font_path(b):
    for p in [os.getenv('FOLIO_BOLD' if b else 'FOLIO_FONT'), 'C:/Windows/Fonts/msyhbd.ttc' if b else 'C:/Windows/Fonts/msyh.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc' if b else '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']:
        if p and Path(p).is_file():return p
    raise SystemExit('Set FOLIO_FONT and FOLIO_BOLD to suitable CJK fonts')
from functools import lru_cache
@lru_cache(None)
def f(n,b=False):return ImageFont.truetype(font_path(b),n)
W,H=1664,1120
bg='#111c24';panel='#1b2b36';panel2='#23343d';text='#e9eddf';muted='#adbec1';aqua='#9ac5bc';ochre='#dfb888';line='#425968'
swatches={'stone':'#75838a','ivory':'#cfd1c1','basalt':'#36444d','zinc':'#668a88','glass':'#526d7b','steel':'#59656a','rubber':'#202c34','amber':'#daac77','void':'#18272d'}
class Board:
    def __init__(self,title,n,sub):
        self.i=Image.new('RGB',(W,H),bg);self.d=ImageDraw.Draw(self.i);self.svg=[]
        self.rect((0,0,W,H),bg);self.rule((48,38,1616,38),line,1)
        self.label(48,49,'COGNISPHERE    /    MATERIAL & FORM STUDY',15,aqua,True)
        self.label(1290,49,'G0   ·   A4   /   FOLIO   '+n,15,aqua,True)
        self.label(48,79,title,43,text,True);self.label(50,142,sub,20,muted)
    def rect(self,bb,fill,stroke=None,th=1):
        x,y,r,b=bb;self.d.rectangle(bb,fill,stroke,th);self.svg.append(f'<rect x="{x:g}" y="{y:g}" width="{r-x:g}" height="{b-y:g}" fill="{fill}" stroke="{stroke or "none"}" stroke-width="{th}"/>')
    def rule(self,coords,color=line,width=2):
        self.d.line(coords,fill=color,width=width);x,y,r,b=coords;self.svg.append(f'<line x1="{x:g}" y1="{y:g}" x2="{r:g}" y2="{b:g}" stroke="{color}" stroke-width="{width}"/>')
    def dot(self,x,y,rad,color):
        self.d.ellipse((x-rad,y-rad,x+rad,y+rad),fill=color);self.svg.append(f'<circle cx="{x:g}" cy="{y:g}" r="{rad}" fill="{color}"/>')
    def label(self,x,y,t,sz=20,color=text,bold=False):
        self.d.text((x,y),t,font=f(sz,bold),fill=color,anchor='lt');self.svg.append(f'<text x="{x:g}" y="{y+sz*.92:g}" fill="{color}" font-family="Microsoft YaHei,Noto Sans CJK SC,sans-serif" font-size="{sz}" font-weight="{700 if bold else 400}">{escape(t)}</text>')
    def photo(self,id,bb,mode='contain'):
        x,y,r,b=bb;w=r-x;h=b-y;im=Image.open(R/(id+'.png')).convert('RGB')
        if mode=='cover': im=ImageOps.fit(im,(w,h),method=Image.Resampling.LANCZOS)
        else:im=ImageOps.contain(im,(w,h),method=Image.Resampling.LANCZOS)
        self.d.rectangle(bb,fill=panel);self.i.paste(im,(x+(w-im.width)//2,y+(h-im.height)//2))
    def tag(self,x,y,k,t):
        self.label(x,y,k,17,aqua,True);self.label(x+46,y-2,t,22,text,True)
    def foot(self,n):
        self.rule((48,1060,1616,1060),line,1);self.label(48,1079,'折页馆    /    原创可编辑概念研究 · 非可运行产品、非真人验收记录',16,muted);self.label(1395,1079,'FOLIO  /  '+n,15,aqua,True)
    def save(self,name,vector=False):
        self.i.save(OUT/(name+'.png'),optimize=True)
        if vector:(OUT/(name+'.svg')).write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d">'%(W,H)+''.join(self.svg)+'</svg>','utf-8')
def lineblock(g,x,y,arr,gap=39,sz=20,c=muted):
    for v in arr:g.label(x,y,v,sz,c);y+=gap
# Overview / same camera shown with physical conditions, not an automatic before/after.
g=Board('折页馆  /  以三道屋脊组织一座知识建筑','01','通用建筑模板　·　地块 24 × 20 m　·　最高点 18.0 m　·　门朝 −Y，Z 轴向上')
g.photo('hero',(48,200,1085,883))
g.tag(1110,208,'A','外部轮廓');lineblock(g,1110,257,['三条折板屋面依次抬升。','中段引入高侧光，两侧容纳窗匣。','后部双叶风井收束天际线；','它不悬浮，也不是另一个核心。'],38,19)
g.tag(1110,455,'B','来源与状态');lineblock(g,1110,504,['下图与主图使用同一组相机参数。','收录但未核验：保留地表，不施工。','主图是解锁后逐步形成的成形示意，','不是首次核验时立即出现整栋楼。'],35,18)
g.photo('pending',(1110,656,1608,901));g.label(1110,916,'同一锚点  /  待建地块 · 不产生奖励',18,muted)
g.label(48,909,'01   骨白边框与压条形成近景尺度；琥珀仅用于入口把手和指示。',21,text)
for i,(n,k) in enumerate([('基座矿物灰','stone'),('骨白外框','ivory'),('青灰合金','zinc'),('雾蓝夹层玻璃','glass'),('低亮琥珀','amber')]):
    x=48+i*204;g.rect((x,978,x+28,1006),swatches[k]);g.label(x+38,981,n,17,muted)
g.foot('01');g.save('01-form')
# Every elevation same image dimensions, pixel scale, camera height.
g=Board('三面正投影 ＋ 屋顶平面','02','同一模型与装配 · 三个立面统一 36 m 水平视宽、镜头标高 8.9 m · 平面图上方为 +Y')
for key,heading,sub,x,y in [('front','01  正视 / 从 −Y','深门廊、双扇门、左右采光窗',48,202),('right','02  右视 / 从 +X','纵向开间、檐下支座、抬高侧窗',851,202),('rear','03  后视 / 从 +Y','后立面狭窗、后部风井、竖向百叶',48,634),('top','04  俯视 / 从 +Z','三条平行屋脊；入口雨篷位于图下方',851,634)]:
    g.label(x,y,heading,22,text,True);g.label(x+330,y+3,sub,16,muted)
    g.photo(key,(x,y+36,x+760,y+375))
    g.rule((x+12,y+392,x+154,y+392),aqua,2);g.rule((x+12,y+386,x+12,y+398),aqua,2);g.rule((x+154,y+386,x+154,y+398),aqua,2)
    # visual denominator: contained raster 512/800 pixels -> ~5 m = 71 px, not an arbitrary photographic scale.
    g.label(x+164,y+383,'10 m',14,aqua)
g.foot('02');g.save('02-orthographic')
# Measured distance close-ups and exploded mechanical assembly. Alignment via separate cut plate.
g=Board('入口与窗匣  /  近景及分件','03','V07 · 距受检正面约 4 m 的两张透视，与分件照合看；不是运行时贴图或帧率证明。')
g.tag(48,207,'D','门框 / 4.01 m');g.photo('portal_near',(48,247,813,638))
g.tag(849,207,'W','窗框 / 4.20 m');g.photo('window_near',(849,247,1615,638))
g.photo('parts',(48,675,875,1034));g.tag(916,688,'↘','分解方向：朝外 −Y 拉开')
lineblock(g,916,742,['D  石质双门套 → 承托框 → 密封条 → 可开门扇。','     脚下另置门槛，上方有独立雨篷与转接。','W  洞口边框 → 钢承托 → 密封 → 两片玻璃。','     外格栅与带出挑的滴水件分别可换。','此图拉大分件间距以便辨认，不能据它量安装间隙。','实体在同一剖切位置的真实接合与厘米／毫米值见 04。'],42,18)
g.foot('03');g.save('03-assemblies')
# Exact diagram: horizontal sections THROUGH right jamb of P01/W01, from dimensions in build_folio.py.
g=Board('两条实切剖线  /  看见深度，不只看爆炸图','04','在构件当地坐标的右侧门／窗边框取水平切片；下方朝室外 −Y。两图同为 238 px/m，数值是概念设计值。')
def section(g,x,name,ident,desc,specs,items,depth,ylim):
    g.rect((x,207,x+766,1000),panel);g.label(x+25,232,ident,16,aqua,True);g.label(x+25,266,name,31,text,True);g.label(x+25,323,desc,18,muted)
    left=x+45;cy=575;scale=238;x0=1.77
    tr=lambda u,v: (left+(u-x0)*scale,cy-v*scale)
    g.label(x+32,374,'室内   +Y',15,muted);g.label(x+32,752,'室外   −Y',15,muted)
    for code,rect,m in items:
        u,v,du,dv=rect;p1=tr(u,v);p2=tr(u+du,v+dv)
        rec=(min(p1[0],p2[0]),min(p1[1],p2[1]),max(p1[0],p2[0]),max(p1[1],p2[1]))
        g.rect(rec,swatches[m],'#bdc9c6' if m=='rubber' else bg,1)
        # Physically cut solid material: parallel hatch in the broad material members, assuming opaque laminate.
        if m in ['ivory','steel'] and rec[2]-rec[0]>16 and rec[3]-rec[1]>30:
            X,Y,U,V=rec
            for off in range(16,int(U-X+V-Y),13):
                sx=X+min(off,U-X);sy=Y+max(0,off-(U-X));ex=X+max(0,off-(V-Y));ey=Y+min(off,V-Y)
                if sy<V and ex<U:g.rule((sx,sy,ex,ey),'#859693',1)
        if code:
            g.label(rec[0]+4,rec[1]+5,code,12,bg if m=='ivory' else text,True)
    xdim=x+392
    y1=cy-ylim[1]*scale;y2=cy-ylim[0]*scale
    g.rule((xdim,y1,xdim,y2),ochre,2);g.rule((xdim-8,y1,xdim+8,y1),ochre,2);g.rule((xdim-8,y2,xdim+8,y2),ochre,2);g.label(xdim+12,(y1+y2)/2-8,depth,16,ochre,True)
    for i,(a,b,m) in enumerate(specs):
        xx=x+468;yy=389+i*64;g.rect((xx,yy+1,xx+16,yy+17),swatches[m],'#91a1a3');g.label(xx+24,yy,a,17,text,True);g.label(xx+24,yy+26,b,15,muted)
    return x
door=[('01',(2.35,-.57,.50,1.24),'ivory'),('02',(2.18,-.41,.20,1.04),'steel'),('',(2.12,.34,.08,.10),'rubber'),('',(1.78,.35,.3105,.1),'glass'),('',(1.9615,.253,.105,.12),'zinc'),('',(2.055,.34,.10,.12),'zinc'),('',(2.51,-.625,.18,.07),'zinc')]
window=[('01',(2.375,-.34,.27,.72),'ivory'),('02',(2.25,-.16,.14,.56),'steel'),('',(2.1875,.085,.045,.09),'rubber'),('',(2.1875,.175,.045,.09),'rubber'),('',(1.78,.103,.485,.024),'glass'),('',(1.78,.183,.485,.024),'glass')]
section(g,48,'P01  双扇入口 · 右边框','CUT D—D  /  取 z = 3.41 m','屋外标高 +0.91 m 为门的当地零点。剖线穿过门扇和门套。',[('01 矿物门套','宽 500；深 1240 mm','ivory'),('02 钢承托','宽 200；深 1040 mm','steel'),('03 密封条','宽 80；深 100 mm','rubber'),('04 门扇组合','厚 100 mm（非纯玻璃）','glass'),('05 外侧压条','单列紧固、可拆','zinc')],door,'1240 mm',(-.57,.67))
section(g,851,'W01  可换窗匣 · 右边框','CUT W—W  /  取 z = 3.53 m','窗台基准 +2.03 m；此高度避开横档，切到两片玻璃。',[('01 窗洞石框','宽 270；深 720 mm','ivory'),('02 钢承托','宽 140；深 560 mm','steel'),('03 内外密封条','各宽 45；深 90 mm','rubber'),('04 双层雾玻璃','各 24；中心距 80 mm','glass'),('05 中间净距','两片之间 56 mm','void')],window,'720 mm',(-.34,.38))
for xx,lines_ in [(74,['只画右边框局部；4700 mm 是整洞宽，不是图幅。','门扇边包条搭接密封；外压条固定于石套。','门槛、雨篷不与本剖线相交，见 03。']),(878,['窗框轴距 5020 × 3140 mm；轴间距不是净洞尺寸。','外框搭接钢承托；内外两道密封各压一片玻璃。','滴水板位于窗台以下，本剖面不将它误画在玻璃中部。'])]:
    lineblock(g,xx,828,lines_,35,17,muted)
g.foot('04');g.save('04-sections',True)
# Knowledge space vs focus reading. Reading pane as deliberate flat drawing, not runtime UI.
g=Board('同一知识，两种注意方式','05','建筑外的聚焦 ≠ 展开领域空间 ≠ 打开纯净正文。以下均为 A4 的视觉约定，不运行学习或计分逻辑。')
g.tag(48,211,'01','独立空间 / 探索关系');g.photo('knowledge',(48,252,817,714))
g.tag(849,211,'02','专注阅读 / 面向正文')
g.rect((849,252,1615,714),'#e9e8dc');g.rect((849,252,1615,306),'#d9dcd1');g.label(873,269,'←  返回知识空间',16,'#344c52');g.label(1280,269,'声学  /  驻波',16,'#344c52')
g.label(892,349,'声学笔记',17,'#54706b',True);g.label(892,392,'驻波的节点为什么不动？',32,'#23343c',True)
g.rule((892,458,1574,458),'#b3bfb7',2);lineblock(g,892,492,['相同频率、振幅相同的两列波沿相反方向传播，','可形成空间上固定的节点与腹点。','节点处位移相消，并非整根弦都不振动。'],43,21,'#2e424a')
g.label(892,664,'来源：个人笔记（示意）  ·  位置 1 / 3',16,'#54706b')
lineblock(g,50,752,['地表点中知识建筑：原地聚焦、看详情与一阶关联。','明确点「进入知识空间」才换到此声学展厅。','从这里可点节点、腹点与叠加条件，亦可返回原地标。'],47,20)
lineblock(g,851,752,['纯净视图停止装饰动效，正文不贴在三维墙面上。','个人原稿与 AI 笔记应标明来源，不混写。','退出阅读恢复阅读位置与真实来路，不新增核验、建筑或资源。'],47,20)
g.label(50,976,'↑ 材料与外部同源，内部装配、镜头、对象锚点独立。',17,aqua);g.label(851,976,'↑ 排版对照是二维概念图；未实现按钮、阅读器或模型调用。',17,aqua)
g.foot('05');g.save('05-spaces')
print('Original plates:',', '.join(p.name for p in sorted(OUT.iterdir())))

