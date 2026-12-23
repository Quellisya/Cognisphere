"""Original concept plates for #116. No network, textures, models or external fonts embedded.
Usage: python make_direction.py (SVG only). Portrait/landscape varies by board, 1600x1000.
Open resulting SVGs in a current browser. PNG rendering is documented separately.
"""
from pathlib import Path
from xml.sax.saxutils import escape
from math import sin,cos,pi,sqrt
from random import Random
from html import escape as aesc
D=Path(__file__).resolve().parent
INK='#101E29'; PAPER='#F0EDE4'; GRAPH='#263B43'; LABEL='#516468'; TEAL='#396E70'; PALE='#DAE6E4'; ORANGE='#EABE77'; MILK='#EEECE2'; TW='#CDDFE0'
F='Microsoft YaHei, Noto Sans CJK SC, sans-serif'; EN='Arial, sans-serif'
def tx(x,y,st,size=18,fill=GRAPH,wt=400,anchor='start',en=False,sp=0):
    return f'<text x="{x}" y="{y}" font-family="{EN if en else F}" font-size="{size}" font-weight="{wt}" text-anchor="{anchor}" fill="{fill}" letter-spacing="{sp}">{escape(str(st))}</text>'
def path(d,fill='none',stroke='none',sw=1,more=''):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round" {more}/>'
def rect(x,y,w,h,fill,rx=0,st='none',sw=1,more=''):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{st}" stroke-width="{sw}" {more}/>'
def ell(x,y,rx,ry,fill,st='none',sw=1,more=''):
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{st}" stroke-width="{sw}" {more}/>'
def ln(x,y,xe,ye,c,sw=1,more=''):
    return path(f'M{x} {y}L{xe} {ye}','none',c,sw,more)
def poly(xy,fill,stroke='none',sw=1):
    return path('M'+' L'.join(f'{x:.2f} {y:.2f}' for x,y in xy)+' Z',fill,stroke,sw)
def group(body,more=''): return '<g '+more+'>'+''.join(body)+'</g>'
def shift(body,x,y): return group(body,f'transform="translate({x} {y})"')
def tag(x,y,label,kind='light',width=None):
    dark=kind=='dark'; width=width or max(42,len(label)*13+24); bg='#263B46' if dark else '#DFE4DA'; c='#D9E5DF' if dark else TEAL
    return rect(x,y,width,25,bg,5)+tx(x+10,y+18,label,12,c,600)
def pill(x,y,w,text,selected=False,dark=True):
    bg=(ORANGE if selected else '#243742') if dark else ('#295D61' if selected else '#E2E4DA')
    return rect(x,y,w,39,bg,6,'none' if selected else ('#526366' if dark else '#A3B2A8'),1)+tx(x+w/2,y+26,text,15,'#1D2C30' if selected and dark else (MILK if selected or dark else GRAPH),600,'middle')
def num(x,y,n,heading,tail):
    return tx(x,y,n,15,TEAL,700,'start',True,1)+tx(x+38,y,heading,21,GRAPH,700)+tx(x,y+28,tail,15,LABEL)
def starfield(w,h,seed):
    r=Random(seed); out=[rect(0,0,w,h,'url(#void)'),ell(w*.25,h*.68,w*.5,h*.42,'url(#haze)')]
    for i in range(int(w*h/1120)):
        x,y=r.uniform(6,w-6),r.uniform(8,h-8); rad=r.choice([.6,.7,.9,1,1.3]); col=r.choice(['#ADC0CA','#B0B9AE','#D5DDCC'])
        out.append(ell(x,y,rad,rad,col,more=f'opacity="{r.uniform(.15,.75):.2f}"'))
    return ''.join(out)
def personalcore(cx,cy):
    # A folded crystal/seed, deliberately without astronomical orbit rings: it is a workspace entry, not a planet.
    body=[ell(0,1,91,91,'url(#glow)'),ell(0,42,43,7,'none','#76A6AC',.8,'stroke-dasharray="17 5"'),ell(0,45,29,3,'#49717B',more='opacity=".32"')]
    facets=[([(-6,-41),(-31,1),(-5,-9)],'#D9DFCE'),([(-6,-41),(-5,-9),(25,-1)],'#A3CBC9'),([(-31,1),(-5,-9),(-3,31)],'#63898D'),([(-5,-9),(25,-1),(-3,31)],'#395968'),([(-6,-41),(25,-1),(11,-18)],'#EBD6A5'),([(-3,31),(25,-1),(14,24)],'#ABD3CB')]
    for pts,c in facets: body+=[poly(pts,c,'#C3CDBC',.48)]
    body += [path('M-42 -4q0 -15 11 -25 M36 1q0 15 -11 27','none','#8AAFB0',.75),
             path('M-6 -40L-5 -9L-3 31','none','#EEE1B8',1.25),ell(-4,-9,2.2,2.2,'#F4DD94')]
    return shift(body,cx,cy)
def starsel(x,y):
    o=[rect(x,y,17,17,'#DCBC7C',3),path(f'M{x+4} {y+8}l3.5 3.5l6 -7','none','#213D40',1.8)]
    return ''.join(o)
defs='''<defs>
 <linearGradient id="void" x1="0" y1="0" x2="1" y2="0.95" gradientUnits="objectBoundingBox"><stop stop-color="#0A1723"/><stop offset=".56" stop-color="#152632"/><stop offset="1" stop-color="#0B1520"/></linearGradient>
 <linearGradient id="fog" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#718D9A"/><stop offset=".63" stop-color="#BFC9BD"/><stop offset="1" stop-color="#8DAEAB"/></linearGradient>
 <linearGradient id="floor" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#ABC0AF"/><stop offset="1" stop-color="#385A5E"/></linearGradient>
 <linearGradient id="glass" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#243943"/><stop offset="1" stop-color="#15212C"/></linearGradient>
 <linearGradient id="metal" x1="0" y1="0" x2="1" y2=".85"><stop stop-color="#D4DFCA"/><stop offset=".3" stop-color="#849E9C"/><stop offset=".53" stop-color="#486873"/><stop offset="1" stop-color="#243F4A"/></linearGradient>
 <radialGradient id="haze"><stop stop-color="#6A9096" stop-opacity=".22"/><stop offset="1" stop-color="#334B5B" stop-opacity="0"/></radialGradient>
 <radialGradient id="glow"><stop stop-color="#94C4BF" stop-opacity=".43"/><stop offset=".5" stop-color="#527B82" stop-opacity=".2"/><stop offset="1" stop-color="#35545F" stop-opacity="0"/></radialGradient>
 <radialGradient id="core" cx=".33" cy=".22" r=".78"><stop stop-color="#E6DDBD"/><stop offset=".32" stop-color="#A3BDB8"/><stop offset=".72" stop-color="#4B7680"/><stop offset="1" stop-color="#203844"/></radialGradient>
 </defs>'''
def base(num,kicker,title,subtitle):
    return [rect(0,0,1600,1000,PAPER),rect(0,0,1600,11,'#365C64'),tx(52,57,'COGNISPHERE  /  FORM STUDIES',14,TEAL,700,'start',True,2.3),tx(1548,57,'A4     •     PLATE '+num,14,TEAL,700,'end',True,2),ln(52,77,1548,77,'#AABBB2'),tx(52,143,title,45,INK,700),tx(1548,132,kicker,14,LABEL,700,'end',True,1.5),tx(54,182,subtitle,19,LABEL),ln(52,205,1548,205,'#C4CBC1')]
def footer(n,detail):
    return [ln(52,944,1548,944,'#9AAEA6'),tx(52,974,'知穹  /  原创概念板',15,TEAL,700),tx(271,974,detail,14,LABEL),tx(1548,974,n+'   /   02',14,LABEL,700,'end',True,1.7)]
def write(name,a,title,desc):
    svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 1000" width="1600" height="1000" role="img" aria-labelledby="title desc"><title id="title">'+escape(title)+'</title><desc id="desc">'+escape(desc)+'</desc>'+defs+''.join(a)+'</svg>'
    (D/(name+'.svg')).write_text(svg,encoding='utf8')

def sheet1():
    a=base('01','FROM A QUESTION TO AN OBJECT','第一颗行星，从一句话开始','合成工作区「潮汐手记」的三个时刻。先看空图，再看对话；只有最后的明确确认会把候选变成正式对象。')
    a += [num(52,243,'01','空图里，先认出入口','V01 个人宇宙 · 尚未创建任何学科'),num(630,243,'02','说一句，不必建一颗星','V11 独立向导 · 普通消息不改星图'),num(1084,243,'03','确认前，先看改什么','V12 方案草稿 · 按项选择')]
    x,y,w,h=52,298,554,504
    q=[starfield(w,h,21),tx(25,43,'潮汐手记',23,MILK,650),tx(w-22,40,'个人宇宙  /  0 个星系',13,'#B0C6C5',500,'end')]
    for i in range(6):
        rr=72+i*6
        q.append(path(f'M{w-161+i*4} 2 q{19+i*3} {28+i*1.7} {57+i*2} {38+i*1.6} t {80+i*1.2} {0-i*1.5}','none','#49717B',.6,'opacity=".28"'))
    q += [personalcore(252,192),ln(287,178,335,148,'#A3BEBB',.8),ln(335,148,361,148,'#A3BEBB',.8),tx(368,153,'认知核心',14,'#C5D7D6',550),
        tx(28,325,'这里还没有星系。',28,MILK,620),tx(29,358,'可以自己创建，也可以先和向导聊聊。',17,'#B3C5C6'),
        pill(28,384,145,'手动创建星系',True),pill(184,384,124,'打开向导'),ln(27,448,w-27,448,'#395059'),tx(29,478,'没有预置课程、假行星或预填笔记。',15,'#B2C3BE')]
    a += [shift(q,x,y),rect(x,y,w,h,'none',0,'#344D52',1.1)]
    q=[rect(0,0,426,504,'url(#glass)'),tx(22,40,'向导',23,MILK,650),tag(282,17,'当前：仅对话','dark',123),ln(22,61,404,61,'#40565C'),
       tx(22,95,'范围 / 潮汐手记 › 人工智能',14,'#ABC3C1',500),rect(98,123,306,83,'#314A51',11),
       tx(114,156,'为什么学习注意力机制，',18,MILK),tx(114,182,'会遇到矩阵乘法？',18,MILK),
       tx(22,252,'向导',14,'#C8DAD1',650),tx(22,286,'计算一批查询与键的匹配程度时，',17,MILK),
       tx(22,316,'可以用矩阵乘法同时算出多组得分。',17,MILK),tx(22,356,'星图没有改动。',17,ORANGE,600),
       ln(22,397,404,397,'#435761'),rect(22,419,382,58,'#132731',7,'#638087'),tx(36,454,'继续问，或提出建星请求…',16,'#B7C9C9'),tx(382,454,'↗',23,ORANGE,600,'middle')]
    a += [shift(q,630,y),rect(630,y,426,h,'none',0,'#344D52',1.1)]
    x=1084; w=464
    q=[rect(0,0,w,504,'#172932'),tx(21,40,'建图影响预览',23,MILK,650),tag(326,17,'未写入','dark',112),
       ln(22,61,442,61,'#425961'),tx(22,94,'“先收机器学习，矩阵乘法暂不建。”',17,'#C7D6D2'),
       rect(19,117,426,65,'#20363D',6),tx(35,143,'复用',13,'#B0C9C3',700),tx(96,145,'人工智能星系',17,MILK,600),tx(96,168,'已有父级，仅定位，不重复建立',13,'#A3BAB9'),
       rect(19,190,426,72,'#284147',6,'#879C91'),starsel(34,210),tx(66,226,'新增',13,ORANGE,700),tx(124,226,'机器学习行星',17,MILK,650),tx(124,250,'目标：人工智能星系',13,'#BED2C8'),
       rect(19,270,426,71,'#1D3239',6,'#526A6C',1,'stroke-dasharray="5 5"'),rect(34,292,17,17,'none',3,'#91A9A6'),tx(66,307,'候选',13,'#ADC3BD',650),tx(124,307,'矩阵乘法',17,MILK,550),tx(124,329,'未选，不收录；之后仍可讨论',13,'#AEC2BC'),
       tx(22,378,'此次仅新增 1 颗行星',19,ORANGE,600),tx(22,406,'不新增知识航道、掌握记录或奖励。',15,'#C2D1CD'),pill(21,442,118,'取消'),pill(154,442,286,'确认收录所选 1 项',True)]
    a += [shift(q,x,y),rect(x,y,w,h,'none',0,'#344D52',1.1)]
    for x,w,k,txt,txt2 in [(52,554,'01  /  CHOICE','深空留给核心；向导不是散落在星图上的表单。','空白状态可以跳过引导，直接手动创建。'),(630,426,'02  /  SCOPE','此时用户已手动建立「人工智能」星系。','同一输入可继续讨论，不因提问自动收录。'),(1084,464,'03  /  CONSENT','复用、新增、候选分别明示；取消不落库。','表单是意图稿：不声称已执行 API 或真实写入。')]:
        a += [tx(x,840,k,13,TEAL,700,'start',True,1.5),tx(x,873,txt,15,GRAPH,600),tx(x,901,txt2,14,LABEL)]
    a+=footer('01','V01 / V11 / V12　·　纯设计图，不是产品截图或可运行交互。')
    write('K01-first-orbit',a,'第一颗行星，从一句话开始','空图、仅对话、待确认方案；人工智能星系由用户在中间手动建好，首次接受的行星为机器学习。')

def plate_thumbnail():
    # Use the very same AI knowledge site's editable geometry, not the other civilization's Foldleaf archive.
    import base64
    from xml.etree import ElementTree as XML
    src=D.parent/'growth'/'S02-site.svg'; root=XML.parse(src).getroot(); qq='{http://www.w3.org/2000/svg}'
    node=next(g for g in root.iter(qq+'g') if g.get('id')=='site-state-3')
    assert node.get('data-anchor')=='TERRACE-E17' and node.get('data-knowledge')=='K-ATTN'
    XML.register_namespace('',qq[1:-1])
    boxed=XML.Element(qq+'svg',{'viewBox':'133 51 305 157','width':'610','height':'314'})
    boxed.append(root.find(qq+'defs')); boxed.append(node)
    return 'data:image/svg+xml;base64,'+base64.b64encode(XML.tostring(boxed,encoding='utf8')).decode('ascii')
def studio():
    w,h=558,299
    out=[starfield(w,h,104),ell(283,150,290,144,'url(#haze)'),ell(285,202,220,40,'#1E3944'),
        ell(285,200,208,38,'none','#577A7E',1),ell(285,201,176,28,'none','#668789',.65),
        path('M67 200Q270 287 501 198L501 207Q271 294 67 208Z','#1B333E','#42616A',1)]
    for i in range(12):
        ang=pi*(i/11)
        xx=285+204*cos(ang); yy=200+35*sin(ang)
        out.append(ln(xx,yy,xx,yy+5,'#68807F',.9))
    # Each fan of ribs is an original projected plane: query, keys and values.
    sheets=[(155,133,-.28,'#77A3A7'),(280,118,.20,'#B2C9B7'),(404,142,-.22,'#A18967')]
    tips=[]
    for ix,(cx,cy,dip,c) in enumerate(sheets):
        side=58 if ix!=1 else 69; top=[]
        for j in range(13):
            t=j/12; xx=cx+(t-.5)*side*1.8; yb=cy+35+dip*(t-.5)*side*1.8
            yt=cy-(30+26*sin(pi*t)) + dip*(t-.5)*side*1.8 + (ix-1)*5; xt=xx+10*sin(pi*t)
            top.append((xt,yt)); out.append(path(f'M {xx:.1f} {yb:.1f}Q {xx+3:.1f} {(yb+yt)*.5:.1f} {xt:.1f} {yt:.1f}','none',c,1.35,'opacity=".88"')); out.append(ell(xt,yt,1.7,1.7,c))
        out.append(path('M'+' L'.join(f'{px:.1f} {py:.1f}' for px,py in top),'none',c,1.2))
        out.append(ell(cx,cy+43,side*.8,8,'none',c,1.2));tips.append((cx,cy))
    for i in range(7):
        y=130+i*5
        out.append(path(f'M177 {y} C204 {y-45-i*1.2} 232 {y-55} 263 {y-9}','none','#9ABEC0',.8,'opacity=".76"'))
        out.append(path(f'M295 {y-11} C339 {y-73+i*2.5} 354 {y-36} 386 {y+2}','none','#DBB679',.85,'opacity=".84"'))
    for x,y,z in [(116,77,'查询 Q'),(260,38,'键 K'),(427,78,'值 V')]:
        out += [rect(x-7,y-17,61,23,'#172C37',3,'#4B7074',.7),tx(x,y,z,12,'#DBE6DA',550)]
    return group(out)
def sheet2():
    a=base('02','THE SHORE ARCHIVE / KNOWLEDGE INTERIOR','点开建筑，不等于离开地表','同一条合成知识「注意力机制」有三个阅读距离：原位告诉你它和谁相连，独立空间展示结构，专注模式只留下正文。')
    a += [num(52,243,'01','原位选中','V07 后的地表侧栏 · 未进入室内'),
          num(524,243,'02','主动展开知识空间','V09 独立场景 · 人工智能领域'),
          num(1105,243,'03','把场景让给正文','V10 专注阅读 · 安静模式')]
    x,y,w,h=52,300,447,502
    thumb=plate_thumbnail()
    q=[rect(0,0,w,h,'#192C35'),rect(0,0,w,39,'#203943'),tx(15,25,'机器学习  /  东台地 E17  /  +225 E, +075 N',13,'#CCE0DB',550),
       f'<image x="0" y="39" width="447" height="229" href="{thumb}" preserveAspectRatio="xMidYMid slice"/>',
       path('M211 142l-21 -16h-59','none','#F1CD8B',1.75),ell(211,142,5,5,'#FACF84','#2A4648',2),
       rect(42,114,92,26,'#233840',4),tx(51,133,'注意力机制',14,MILK,600),ln(0,268,447,268,'#718C87'),
       tx(19,300,'选中 / 知识建筑',13,'#A4C2BD',650),tx(19,333,'注意力机制',22,MILK,650),
       tx(20,361,'我的笔记 1 条　·　首验已过，当前待复核',15,'#C4D3CD'),
       path('M21 391H43 C51 391 51 382 60 382h38','none','#B7CBBE',1.6),ell(20,391,3,3,ORANGE),tx(110,392,'一阶关联：矩阵乘法',15,MILK),
       tx(20,424,'选中只聚焦，不自动进入知识空间。',15,'#B3C8C4'),pill(20,446,217,'展开独立知识空间 →',True),pill(249,446,146,'收起侧栏')]
    a += [shift(q,x,y),rect(x,y,w,h,'none',0,'#425C61',1)]
    x=524; w=557
    q=[rect(0,0,w,h,'#172931'),rect(0,0,w,39,'#243C45'),tx(15,25,'东台地 E17 › 注意力机制 › 知识空间',13,'#CCDDD7',550),shift([studio()],0,39),ln(12,340,545,340,'#446365'),tx(21,376,'把“匹配”与“汇总”分开看',21,MILK,650),
       tx(21,408,'查询与键决定权重；沿着不同权重，汇总对应的值。',16,'#C5D3CB'),
       pill(21,450,156,'进入专注阅读',True),pill(191,450,125,'回到原建筑')]
    a += [shift(q,x,y),rect(x,y,w,h,'none',0,'#435E64',1)]
    x=1105; w=443
    q=[rect(0,0,w,h,'#F9F7EE'),rect(0,0,w,39,'#DCE5DB'),tx(16,25,'专注阅读  /  我的正文',13,TEAL,650),
       tx(23,92,'注意力机制',32,INK,650),tx(23,122,'笔记示例   /   人工智能',14,LABEL),ln(23,146,419,146,'#C4CFC2'),
       tx(23,187,'给定一个查询，先与各个键匹配，',19,GRAPH),tx(23,223,'得到一组权重；再按权重对对应',19,GRAPH),tx(23,259,'的值求和。',19,GRAPH),rect(23,296,4,59,'#83A7A2'),
       tx(37,317,'我的理解',13,TEAL,650),tx(37,345,'匹配看键，最后汇总的是值。',17,GRAPH),
       tx(23,408,'阅读不等于核验；不会因停留而升级。',15,LABEL),
       pill(23,450,172,'返回知识空间',True,False),pill(210,450,162,'前往所属建筑',False,False)]
    a += [shift(q,x,y),rect(x,y,w,h,'none',0,'#A7B8AE',1)]
    for x,k,l1,l2 in [(52,'01  /  SELECT','左图复用 S02 东台地 E17 第 4 格的原始建筑与地形。','首验已过才建设；现有建筑可保留而依据待复核。'),(524,'02  /  EXPLORE','扇形数据幕是知识关系的抽象场，不是外壳室内还原。','只有主动展开才切场景，不用坐标变化代表知识变化。'),(1105,'03  /  READ','退出顺序遵循实际访问：正文 → 知识空间 → 原建筑。','“前往所属建筑”是目的地，不冒充真实历史。')]:
        a += [tx(x,840,k,13,TEAL,700,'start',True,1.5),tx(x,873,l1,14,GRAPH,600),tx(x,901,l2,14,LABEL)]
    a+=footer('02','UI 分镜、数据场均为原创；本次真实操作、持久化、键鼠或触屏验证均未实施。')
    write('K02-read-the-building',a,'点开建筑，不等于离开地表','原位知识建筑、主动进入独立知识空间、专注阅读与真实返回栈的同一合成例。')
if __name__=='__main__':
    sheet1(); sheet2()

