"""Original, deterministic C4 planet-family concept atlas (SVG, no GPU).
Only art prototypes; not runtime terrain data or screenshots.
"""
from pathlib import Path
from html import escape
import math,random,json,hashlib,re,xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parent
PUBLIC=ROOT.parents[4]/'frontend'/'public'/'planet-atlas'
# Each family has its own authored continental topology, cloud field and settlement network.
# Coordinates are normalized concept-drawing units, not persisted planet coordinates.
FAMILIES=[
dict(key='temperate-coast',name='温带滨海',tag='潮湾 · 山脊 · 港口台地',
     water='#254f68',land='#557f6c',high='#9aa88b',rim='#86cddb',accent='#d6b677',city='#d0d9d1',
     global_land=['M-20 0 L175 0 Q195 45 150 72T167 115 Q219 130 205 168T248 239L-20 250Z','M280 -15Q255 40 303 70T295 120Q312 146 353 150L420 130V-15Z','M245 195Q278 170 310 183L345 220L293 250L238 240Z'],
     highlands=['M0 10L100 15 155 75 101 120 34 106Z','M11 135L101 122 173 172 155 202 20 211Z'],
     cloud=[(44,37,35,9),(81,45,43,10),(260,36,42,9),(284,44,26,7),(120,161,35,8),(158,173,55,10)],
     topo=['M0 0H480V85Q403 74 365 101Q322 128 296 126Q257 121 237 149Q213 181 159 187Q101 190 75 230L0 260Z','M480 147Q421 148 397 183Q379 211 339 246L480 260Z'],
     natural=[('forest','M4 6H480V55Q430 40 372 72L290 65Q240 35 190 68L92 95L0 83Z'),('hill','M6 10L111 18 165 70 94 123 0 107Z'),('marsh','M11 170Q74 159 104 201L58 245L6 251Z')],
     roads=['M30 120Q115 101 179 114T291 127Q343 104 425 92','M83 126L93 160Q117 180 159 181','M178 114L178 74L232 57','M275 127L265 84L325 62','M360 106L390 54','M292 135L378 178 414 168'],
     centers=[(100,132,'港口集市'),(176,89,'中央会馆'),(264,104,'海岸研究区'),(372,78,'山脚公寓'),(45,155,'海堤仓储'),(312,153,'能源码头')],
     section=[(0,62),(33,25),(75,35),(115,65),(155,54),(180,96),(230,108),(290,108),(330,116),(370,123),(480,123)], section_town=[(209,105,'market'),(246,107,'hall'),(277,107,'dome'),(313,113,'house')],
     profile='大陆弧湾、潮滩与两翼山脊；岸上连续台地', cloud_note='断续积云、海风卷云与雨后薄雾', water_note='海水物理裁切、湾内缓波、潮池和排水',
     settlements='沿海主街+分坡支路｜港口集市、会馆、研究区、公寓、仓库、能源码头', details='潮尺栈桥、海堤、货台、路灯、坡道、海滨松林和湿草；保留天然空地',
     motion='海浪反光、移动云影、风杯；地块分件组装',
     generator='大陆低频场+弧湾凹岸+两翼山脊+保底港口台地；seaLevel=0，岸线水面共用符号裁剪',
     city_recipe='A8原台地兼容；沿岸骨架→坡边转折→海堤和潮尺；A7研究中心/潮尺、A9市场/公寓/会馆/作业仓同城。'),
dict(key='rocky-highland',name='岩谷高地',tag='峡谷 · 阶地 · 深湖',
     water='#203c56',land='#8c8170',high='#c2c7be',rim='#c0d9ed',accent='#ab8253',city='#c7c8bd',
     global_land=['M-20 -10L380 -10 380 260 -20 260Z'],
     highlands=['M0 25L65 2 119 48 165 21 223 80 280 45 380 75 380 125 292 106 239 146 182 103 110 133 54 70 0 95Z','M0 191L64 150 113 177 154 142 215 190 274 147 350 183 380 250 0 250Z'],
     global_water=['M150 -10Q181 35 152 76T185 132Q212 163 173 193T164 250L207 250Q196 209 222 181T217 120Q178 88 199 50T181 -10Z','M278 119Q300 103 340 120L352 135 301 144Z'],
     cloud=[(64,39,44,5),(100,44,25,5),(245,75,37,5),(271,82,46,5)],
     topo=['M0 0H480V260H0Z'],
     local_water=['M203 -5Q210 40 250 57T238 105Q202 127 220 156T201 220L195 260H248L260 214Q269 176 247 157T270 108Q300 83 278 55T246 -5Z'],
     natural=[('hill','M0 0H480L395 68 303 52 260 20 205 60 151 40 86 77 0 59Z'),('forest','M6 134L102 103 174 135 168 217 112 242 8 240Z'),('hill','M304 112L380 85 480 128V260H350L292 198Z')],
     roads=['M40 81L121 65 184 102 174 142 140 181 176 232','M183 102L276 87 320 68 399 98 445 137','M277 87L296 139 339 169 401 159 421 222','M140 181L65 194','M339 169L328 211'],
     centers=[(121,65,'上阶观测所'),(178,126,'峡谷会馆'),(285,110,'跨湖研究区'),(399,102,'山脊公寓'),(79,193,'谷底集市'),(330,209,'水力换热')],
     section=[(0,34),(36,0),(84,52),(114,38),(145,66),(176,86),(203,120),(264,120),(294,85),(323,79),(350,46),(396,17),(445,61),(480,30)],
     section_town=[(120,42,'house'),(177,83,'hall'),(286,91,'market'),(323,76,'dome')],
     profile='纵深岩谷与狭长湖穿过高原；两侧阶地分层',cloud_note='山脊帽云、薄谷雾和高层卷云',water_note='内陆狭长深湖，瀑布/溪流从高程排水',
     settlements='两岸台地+阶梯支道+跨湖桥｜高台观测与低谷商业分区',details='挡墙、阶梯、隧道口、桥台、缆车设施、露岩层、湖边草甸与针叶林',
     motion='谷雾流动、湖波和微雪尘；桥台先于跨谷道路装配',
     generator='ridged multifractal 山脊+宽度变化峡谷切槽+封闭湖盆；阶台沿等高线取样，坡度不合格不建',
     city_recipe='保留地貌高差；双岸主路沿等高线，公用桥穿越湖面；A9观测所、会馆、作业仓，A7折页馆改退台外构。'),
dict(key='wetland-archipelago',name='湿地群岛',tag='岛链 · 河口 · 潮道',
     water='#176163',land='#718e59',high='#b4bc79',rim='#89d7cf',accent='#c5a769',city='#c9ceaf',
     global_land=['M-20 0H110Q149 14 112 48T42 85L-20 75Z','M105 88Q153 50 198 80T203 131Q170 159 112 151T105 88Z','M232 9Q292 -12 328 39L291 76 244 62Z','M257 97Q310 72 344 118T324 156L264 149Z','M12 174Q36 146 78 176L88 215 47 242 7 221Z','M174 181Q215 153 245 197L232 234 182 247 145 216Z','M300 188L350 178 380 213 347 250 297 242 283 218Z'],
     highlands=['M111 100Q149 72 180 104L170 126 130 142Z','M249 27L285 14 312 41 267 55Z','M275 110L314 99 327 130 293 145Z'],
     cloud=[(59,33,42,9),(90,36,23,9),(210,51,31,8),(238,57,41,8),(310,159,35,9),(334,163,22,6)],
     topo=['M-7 5Q40 -6 101 15L130 49Q137 82 91 99L36 108 0 89Z','M140 68Q202 45 252 91L246 156Q214 189 164 171L110 137Z','M329 8Q419 -5 477 42L480 105Q418 119 372 95L313 58Z','M300 130Q360 98 436 137L446 199Q401 249 342 225L283 189Z','M-10 177Q65 145 110 197L102 254H0Z','M154 213Q183 195 220 215L254 260H132Z'],
     natural=[('marsh','M8 87L36 108 91 99 106 75 55 57Z'),('forest','M150 78L208 66 236 88 210 108 162 115Z'),('marsh','M316 194L342 225 406 227 438 199 400 186Z')],
     roads=['M24 42Q63 31 102 62L143 83 189 103 234 119','M190 103L174 139 151 147','M234 119L334 162 385 158 425 178','M334 162L360 199','M334 162L378 73 408 46 448 49','M174 139L72 207 30 221'],
     centers=[(64,46,'潮汐会馆'),(190,111,'中央研究岛'),(366,168,'湿地居住岛'),(420,55,'观测岛'),(49,208,'河口市集'),(170,146,'水上能源')],
     section=[(0,116),(33,110),(65,76),(115,84),(146,112),(192,121),(229,119),(255,68),(288,73),(329,113),(371,120),(395,83),(436,95),(480,121)],section_town=[(78,80,'house'),(116,87,'market'),(271,72,'hall'),(418,89,'dome')],
     profile='岛链、分汊河口、潮沟和浅滩构成多个聚落',cloud_note='低层湿团云、高空散积云、低薄雾',water_note='潮道深浅变化、波纹、水草、浮台及潮湿滩地',
     settlements='群岛多核心，以桥、渡口、步道串联｜会馆、研究、观测、集市、住宅岛',details='芦苇、泥滩、红树林状植被、桥栏、漂浮码头、排水及蓄水设施',
     motion='潮道波纹、浮标缓移、湿地风；桥与码头施工按真实阶段',
     generator='多个可控中心岛核 Voronoi/距离场+海陆阈值+河口分汊带；浅滩按海底深度赋材质',
     city_recipe='岛核连通网络只建必要桥台，保留潮道；A7潮尺及折页馆/A9集市、仓库、会馆，水边设施不计知识。'),
dict(key='arid-sandstone',name='干旱沙岩',tag='风蚀台地 · 干谷 · 绿洲',
     water='#356f74',land='#b18b56',high='#dbb986',rim='#e6b778',accent='#8f5e3d',city='#e2c797',
     global_land=['M-10 -10H380V260H-10Z'],
     highlands=['M-5 45Q81 18 145 50T283 48L375 14V75Q270 117 183 89T-5 113Z','M-8 170Q72 127 136 167T280 161L380 142V222Q286 244 219 210T-8 232Z'],
     global_water=['M166 128Q181 114 200 126L213 141 194 152 172 146Z','M316 63Q335 52 353 68L350 84 331 88Z'],
     cloud=[(44,28,50,3),(109,35,47,3),(253,167,47,3)],
     topo=['M0 0H480V260H0Z'],
     local_water=['M241 106Q263 88 285 105T292 137Q273 164 248 147T241 106Z'],
     natural=[('dune','M0 0H480L376 40 315 22 236 50 145 15 0 74Z'),('hill','M0 126L67 94 138 123 162 161 101 201 0 190Z'),('marsh','M208 96Q264 66 323 109L316 170 245 182 201 142Z'),('dune','M302 191Q390 149 480 174V260H317Z')],
     roads=['M43 92L109 72 179 101 224 126','M224 126Q219 172 255 188Q309 198 335 151L335 113Q307 76 265 79L224 126Z','M264 79L272 43 354 37 421 75','M335 151L420 173','M255 188L239 233'],
     centers=[(109,75,'岩棚居住'),(225,129,'绿洲集市'),(265,84,'公共会馆'),(331,132,'遮阳研究区'),(354,41,'山口观测'),(405,170,'太阳能站')],
     section=[(0,89),(42,81),(71,32),(117,32),(117,58),(156,58),(172,104),(228,116),(280,116),(316,99),(346,53),(397,53),(420,88),(480,95)],section_town=[(91,32,'house'),(200,108,'market'),(282,115,'hall'),(363,53,'dome')],
     profile='风蚀台地、层状断崖与沙丘走向; 绿洲为稀缺水源',cloud_note='稀疏薄卷云、低空尘霭，不画厚白云壳',water_note='小型绿洲和深井；季节性干谷不当永久河',
     settlements='遮阴环廊串联绿洲与高台｜狭街、庭院、市场、研究馆和太阳能站',details='遮阳棚、通风塔、砂岩层、碎石、耐旱灌丛、蓄水池、光伏边站',
     motion='微尘、沙纹、不遮挡的热扰动；遮棚随组装落位',
     generator='mesa 分层高度量化+风向锯齿侵蚀沟+长波沙丘；局部绿洲洼地，云覆盖低',
     city_recipe='紧凑内向庭院环+抗风弯街，向绿洲外侧稳定扩张；A9集市/仓库模块加遮阳，A7折页馆厚石与高窗。'),
dict(key='polar-ice',name='冰雪高纬',tag='冰川 · 峡湾 · 极地台地',
     water='#284956',land='#879fac',high='#eaf1ea',rim='#a9dcea',accent='#d2a477',city='#cedfe2',
     global_land=['M-20 0H380V90Q338 62 298 90T216 91Q188 120 152 98T78 118Q34 131 -20 106Z','M-20 185Q73 145 139 175T246 163Q313 123 380 159V260H-20Z','M222 113L259 99 284 120 250 139Z'],
     highlands=['M-20 -5H380V36Q329 27 267 54T147 47Q85 79 24 56L-20 65Z','M-20 235Q78 205 145 227T250 212Q320 178 380 210V260H-20Z'],
     global_water=['M72 -10Q78 29 115 49L101 81 131 94 128 112 85 97 82 59 45 36 37 -10Z','M300 157L330 127 343 153 319 180 337 208 312 239 296 207Z'],
     cloud=[(72,53,53,6),(116,58,34,6),(258,179,29,7),(295,183,46,7)],
     topo=['M0 0H480V260H0Z'],
     local_water=['M211 0Q197 29 224 65L196 101 204 127 171 152 186 206 160 260H223L240 204 223 174 249 144 237 119 269 88 241 54 256 0Z'],
     natural=[('ice','M0 0H192L176 59 127 74 85 42 0 65Z'),('ice','M305 0H480V108L401 79 349 111 278 74Z'),('forest','M0 177L80 147 124 190 106 239 0 260Z')],
     roads=['M40 123L106 107 163 125 198 141','M198 141L252 141 302 114 380 102 434 145','M106 107L109 66 154 53','M302 114L336 173 385 186','M163 125L150 183 90 197'],
     centers=[(106,107,'抗风居住区'),(157,126,'极地会馆'),(302,113,'冰川研究区'),(386,105,'供热温室'),(91,196,'补给仓'),(154,56,'极光观测所')],
     section=[(0,44),(52,18),(93,40),(126,63),(164,79),(195,118),(248,118),(279,88),(310,65),(355,31),(393,11),(432,39),(480,25)],section_town=[(130,65,'house'),(166,81,'hall'),(280,89,'market'),(311,65,'dome')],
     profile='冰川高原、雪线、裂谷和深蓝峡湾，裸岩肩部可居住',cloud_note='层云、吹雪与低烟状雾；晴夜留星空',water_note='峡湾盐水、岸缘浮冰与季节性融水沟',
     settlements='背风台地双岸组合｜紧凑供暖廊道、低体量温室、观测与仓储',details='挡风墙、雪檐、覆管、检修棚、标识桩、温室、低矮耐寒植物',
     motion='极光缓移、稀疏吹雪、水面浮冰；不遮挡道路/学区',
     generator='极区帽层+冰川流槽+深切峡湾+局部裸岩坡度阈值；冰/水/雪具独立采样',
     city_recipe='背风台地优先、保留冰川区为自然留白；连接短廊、桥与供热管，A9热交换/会馆/仓库及A7研究中心防寒变体。'),
dict(key='volcanic-geothermal',name='火山地热',tag='破火山口 · 玄武岩 · 热泉',
     water='#294c59',land='#55545b',high='#99958b',rim='#a7b2c4',accent='#dc8b57',city='#b8b4a8',
     global_land=['M-20 -10H230Q253 42 190 87T216 173Q160 234 -20 240Z','M263 89Q305 39 380 48V260H244Q278 221 248 176Z'],
     highlands=['M39 53Q87 13 145 57L170 102 132 146 71 139 32 104Z','M285 106L331 73 380 102 363 174 315 188 275 148Z'],
     global_water=['M68 66Q111 41 139 75L145 105 119 126 85 119 59 98Z','M307 114Q330 95 349 125L343 150 320 160 298 142Z'],
     vents=[(96,97,48),(324,132,39),(181,177,15)],
     cloud=[(158,36,34,8),(178,32,28,7),(300,36,39,7),(45,157,21,8),(64,161,36,8)],
     topo=['M0 0H480V260H0Z'],
     local_water=['M208 26Q280 -3 340 41L345 85Q318 121 266 115T215 87Z','M40 211Q76 177 115 210L103 241 54 244Z'],
     natural=[('ridge','M80 12Q162 -15 209 30L197 93 144 128 74 95 45 46Z'),('ridge','M341 0H480V114L416 108 373 66Z'),('hill','M315 142L389 110 480 153V250L380 231Z'),('forest','M0 154L75 136 127 165 103 196 0 208Z')],
     roads=['M34 119Q105 121 156 149L216 166 284 159 351 122 422 139','M156 149L151 89 182 67','M216 166L238 128 293 127','M284 159L307 205 371 210','M351 122L380 71 419 60','M156 149L112 203 49 231'],
     centers=[(106,133,'玄岩公寓'),(211,160,'公共会馆'),(287,138,'地热研究区'),(418,63,'远眺观测'),(116,202,'补给集市'),(370,205,'换热能源站')],
     section=[(0,74),(43,55),(77,14),(127,5),(163,58),(202,110),(238,110),(280,64),(327,72),(363,113),(420,104),(480,72)],section_town=[(285,65,'hall'),(333,80,'house'),(371,109,'exchange'),(421,101,'market')],
     profile='破火山口、玄武岩台地、热泉和火山口湖；安全城址远离热点',cloud_note='自然风云+局地地热蒸汽；不将蒸汽当全球云',water_note='火山口湖、矿化温泉与地热管路；限定地热区域',
     settlements='玄岩缓坡弧街避开活跃口｜地热能源、研究与住宅、补给分区',details='黑岩柱、矿物沉积、热泉护栏、耐热管线、稀疏耐性草及冷却林缘',
     motion='少量地热蒸汽、热泉波纹、设备低频循环；无持续灾害阻断日常',
     generator='caldera 环状隆起+径向侵蚀槽+玄武岩坡面+独立热区掩码；避热区稳定候选锚',
     city_recipe='安全坡台环街+能源远置；A9换热站/作业仓/会馆和A7折页馆，导管通路仅公设装饰。'),
]
def txt(x,y,s,size=14,fill='#e5eced',**attrs):
    a=' '.join(f'{k.replace("_","-")}="{v}"' for k,v in attrs.items())
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {a}>{escape(s)}</text>'
def path(d,fill,attrs=''): return f'<path d="{d}" fill="{fill}" {attrs}/>'
def rect(x,y,w,h,fill,rx=0,attrs=''): return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" {attrs}/>'
def primary_defs(f,prefix='p'):
    return f'''<radialGradient id="{prefix}lit" cx="30%" cy="21%" r="78%"><stop offset="0" stop-color="#e7fff4" stop-opacity=".28"/><stop offset=".55" stop-color="#b6d0df" stop-opacity=".05"/><stop offset="1" stop-color="#050a16" stop-opacity=".78"/></radialGradient>
<radialGradient id="{prefix}halo"><stop offset=".86" stop-color="{f['rim']}" stop-opacity="0"/><stop offset=".91" stop-color="{f['rim']}" stop-opacity=".27"/><stop offset=".94" stop-color="{f['rim']}" stop-opacity=".11"/><stop offset="1" stop-color="{f['rim']}" stop-opacity="0"/></radialGradient>
<pattern id="{prefix}grain" width="17" height="13" patternUnits="userSpaceOnUse"><circle cx="3" cy="2" r="1" fill="#d7e1d0" opacity=".12"/><path d="M8 11l6-2" stroke="#020b1d" stroke-opacity=".13" stroke-width="1"/></pattern>
<linearGradient id="{prefix}sky" x2="0" y2="1"><stop stop-color="#131e32"/><stop offset="1" stop-color="{f['rim']}" stop-opacity=".42"/></linearGradient>'''
def orbit(f,prefix='p'):
    # Authored orthographic concept from unique family topology, not a runtime globe.
    s=[f'<defs>{primary_defs(f,prefix)}<clipPath id="{prefix}planet"><circle cx="190" cy="125" r="109"/></clipPath><clipPath id="{prefix}land">{''.join(path(d,'white') for d in f["global_land"])}</clipPath></defs>']
    s+=[f'<circle cx="190" cy="125" r="126" fill="url(#{prefix}halo)"/>',
        f'<g clip-path="url(#{prefix}planet)">',rect(0,0,380,250,f['water'])]
    s += [path(d,f['land'],'stroke="#aac0a0" stroke-opacity=".32" stroke-width="1.2"') for d in f['global_land']]
    s += [f'<g clip-path="url(#{prefix}land)">']+[path(d,f['high'],'opacity=".8"') for d in f['highlands']]
    rng=random.Random(f['key'])
    for i in range(260):
        x,y=rng.randrange(15,365),rng.randrange(10,245)
        s.append(path(f'M{x} {y}q{rng.randrange(7,15)} -3 {rng.randrange(13,26)} 1','none','stroke="#e6e5d4" stroke-opacity=".16" stroke-width=".7"'))
    s.append(rect(0,0,380,250,f'url(#{prefix}grain)'))
    s.append('</g>')
    s += [path(d,f['water'],'stroke="#b2d7cc" stroke-opacity=".4" stroke-width="1.5"') for d in f.get('global_water',[])]
    for x,y,r in f.get('vents',[]):
        s.append(f'<circle cx="{x}" cy="{y}" r="{r*.75}" fill="none" stroke="{f["accent"]}" stroke-opacity=".58" stroke-width="4" stroke-dasharray="8 4"/>')
    # Original irregular, sparse, family-specific weather silhouettes.
    for x,y,rx,ry in f['cloud']:
        s.append(f'<g transform="translate({x} {y})" opacity=".59">')
        for dx,dy,sx,sy in [(-.53,.15,.43,.61),(0,-.1,.55,.87),(.55,.15,.45,.6)]:
            s.append(f'<ellipse cx="{dx*rx}" cy="{dy*ry}" rx="{sx*rx}" ry="{sy*ry}" fill="#c8dadb"/>')
        s.append(f'<path d="M{-rx*.78} {ry*.22}Q0 {ry*1.1} {rx*.8} {ry*.23}" fill="none" stroke="#aabcca" opacity=".75" stroke-width="1.5"/></g>')
    s.append(rect(0,0,380,250,f'url(#{prefix}lit)'))
    s.append(f'</g><circle cx="190" cy="125" r="109" fill="none" stroke="{f["rim"]}" stroke-opacity=".62" stroke-width=".85"/>')
    return ''.join(s)
def nature(f,kind,d,prefix):
    fill={'forest':'#416756','hill':f['high'],'marsh':'#779977','ridge':'#777277','ice':'#cbdfe1','dune':'#c7a570'}[kind]
    s=[path(d,fill,'opacity=".82"'),f'<clipPath id="{prefix}zone">{path(d,"white")}</clipPath><g clip-path="url(#{prefix}zone)">']
    rng=random.Random(f['key']+kind+prefix)
    for i in range(180):
        x,y=rng.randrange(0,480),rng.randrange(0,260)
        if kind in ('forest','marsh'):
            size=rng.uniform(1.9,4.2)
            s.append(path(f'M{x} {y-size}l{size} {size*1.6}h{-size*2}Z','#284e43' if kind=='forest' else '#94b89a','opacity=".7"'))
        elif kind in ('hill','ridge','ice'):
            h=rng.randrange(3,10)
            s.append(path(f'M{x-8} {y}l8 {-h} 9 {h}Z','#535e62' if kind!='ice' else '#a7b9c0','opacity=".32"'))
        else:
            s.append(path(f'M{x} {y}q8 -3 19 1','none','stroke="#8d6b49" stroke-opacity=".43" stroke-width="1"'))
    s.append('</g>')
    return ''.join(s)
def road_samples(d):
    """Sample the exact authored M/L/Q/T paths for real access connectors."""
    tokens=re.findall(r'[MLQT]|-?\d+(?:\.\d+)?',d)
    points=[]; current=(0.,0.); control=None; mode='M'; i=0
    while i<len(tokens):
        if tokens[i].isalpha():mode=tokens[i];i+=1
        count=4 if mode=='Q' else 2
        values=list(map(float,tokens[i:i+count])); i+=count
        if mode=='M':
            current=tuple(values);points.append(current);mode='L';control=None;continue
        if mode=='L':
            q=tuple(values);points.extend((current[0]+(q[0]-current[0])*t/12,current[1]+(q[1]-current[1])*t/12) for t in range(1,13));control=None
        else:
            if mode=='Q':c,q=tuple(values[:2]),tuple(values[2:])
            else:
                q=tuple(values);c=(2*current[0]-control[0],2*current[1]-control[1]) if control else current
            points.extend(((1-t/16)**2*current[0]+2*(1-t/16)*(t/16)*c[0]+(t/16)**2*q[0],(1-t/16)**2*current[1]+2*(1-t/16)*(t/16)*c[1]+(t/16)**2*q[1]) for t in range(1,17));control=c
        current=q
    return points

def city_plan(f):
    s=[rect(0,0,480,260,f['water'],8)]
    s += [path(d,f['land'],'stroke="#c0cab1" stroke-opacity=".57" stroke-width="1.5"') for d in f['topo']]
    for i,(kind,d) in enumerate(f['natural']):s.append(nature(f,kind,d,'zone'+str(i)))
    s += [path(d,f['water'],'stroke="#c1d7cc" stroke-opacity=".48" stroke-width="1.4"') for d in f.get('local_water',[])]
    for d in f['roads']:
        s.append(path(d,'none','stroke="#202f3c" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"'))
        s.append(path(d,'none','stroke="#cfcbc1" stroke-width="2" stroke-linecap="round" stroke-dasharray="3 3" stroke-opacity=".6"'))
    # Distinguish planned bridge/trestle spans from land roads. The actual D2 mesh must verify each support.
    water_crossings={
        'temperate-coast':[(292,135,378,178)],
        'rocky-highland':[(183,102,276,87)],
        'wetland-archipelago':[(102,62,143,83),(234,119,334,162),(334,162,378,73),(174,139,72,207)],
        'polar-ice':[(198,141,252,141)]
    }.get(f['key'],[])
    for x,y,x2,y2 in water_crossings:
        s.append(path(f'M{x} {y}L{x2} {y2}','none','stroke="#142b37" stroke-width="9" stroke-linecap="round"'))
        s.append(path(f'M{x} {y}L{x2} {y2}','none',f'stroke="{f["accent"]}" stroke-width="4" stroke-opacity=".9"'))
        s.append(path(f'M{x} {y}L{x2} {y2}','none','stroke="#eff0db" stroke-width="1" stroke-dasharray="2 4"'))
    # Road-front access spurs terminate on the sampled main or secondary road, not on water by accident.
    samples=[point for d in f['roads'] for point in road_samples(d)]
    for x,y,name in f['centers']:
        ex,ey=min(samples,key=lambda p:(p[0]-x)**2+(p[1]-y)**2)
        s.append(path(f'M{x} {y}L{ex:.2f} {ey:.2f}','none','stroke="#263949" stroke-width="4" stroke-linecap="round"'))
        s.append(path(f'M{x} {y}L{ex:.2f} {ey:.2f}','none','stroke="#e6d2a9" stroke-width="1.3" stroke-linecap="round"'))
    # Distinct purpose-driven footprint families, not six identical sets of generic cubes.
    for i,(x,y,name) in enumerate(f['centers']):
        s.append(f'<g transform="translate({x} {y})">')
        def b(dx,dy,w,h):
            return [rect(dx,dy,w,h,f['city'],1,'stroke="#263a42" stroke-width=".8"'),rect(dx+1,dy+1,w-2,2,f['accent'],0,'opacity=".88"')]
        if '观测' in name:
            s += [f'<circle cx="-13" cy="-9" r="8" fill="{f["city"]}" stroke="#293c45" stroke-width="1.3"/><circle cx="-13" cy="-9" r="4" fill="{f["accent"]}" stroke="#293c45"/>']+b(4,-13,13,7)+b(-12,8,9,8)
        elif '能源' in name or '换热' in name or '供热' in name:
            s += [f'<circle cx="-12" cy="-10" r="6.5" fill="{f["accent"]}" stroke="#263a42"/><circle cx="1" cy="-11" r="5" fill="{f["city"]}" stroke="#263a42"/>']+b(7,1,14,7)+b(-15,8,8,7)
        elif '研究' in name:
            s += b(-18,-14,13,8)+b(6,-13,11,15)+b(-16,6,15,8)+[rect(-6,-8,12,16,'#789e9c',2,'stroke="#263a42" stroke-width="1"')]
        elif '会馆' in name:
            s += b(-15,-14,30,10)+b(-19,3,7,12)+b(12,3,7,12)+[rect(-9,5,18,7,'#adae91',1,'stroke="#594f42" stroke-width=".6"')]
        elif '集市' in name:
            for dx in [-15,-3,9]:s+=b(dx,-13,8,7)+b(dx,6,8,7)
            s.append(rect(-15,-2,30,4,'#c29c62',1,'opacity=".9"'))
        elif '仓' in name or '补给' in name:
            s+=b(-19,-12,27,9)+b(-15,6,28,8)+[rect(15,-6,7,10,'#92795e',1)]
        else:
            s+=b(-17,-13,11,13)+b(6,-11,10,12)+b(-13,6,10,8)+b(5,7,12,7)
        # Shared public furniture/tree clusters and courtyard paving, not knowledge objects.
        s+= [f'<circle cx="{xx}" cy="{yy}" r="1.5" fill="#31534a" stroke="#d1d6a4" stroke-width=".5"/>' for xx,yy in [(-21,-5),(20,4),(-20,15)]]
        s.append(f'<circle cx="0" cy="0" r="8.2" fill="#111f2c" stroke="{f["accent"]}" stroke-width="1.4"/>')
        s.append(txt(0,3,str(i+1),9,'#fff6df',text_anchor='middle',font_weight='700'))
        s.append('</g>')
    s += [txt(452,19,'N',11,'#f4f8f8',text_anchor='middle'),path('M452 23l-4 10h8Z','#f4f8f8')]
    return ''.join(s)
def structure(x,y,kind,f):
    # Architectural silhouette variants based on A7/A9 kit grammar, not exact GLB exports.
    w,h={'market':(31,18),'hall':(34,27),'dome':(31,25),'house':(29,24),'exchange':(36,28)}[kind]
    x-=w/2
    s=[rect(x,y-3,w,3,'#192b35'),rect(x+2,y-h,w-4,h-3,f['city'],1,'stroke="#283640" stroke-width="1"')]
    if kind=='market':
        s.append(path(f'M{x} {y-h}l10 -10 10 10 10 -10 6 10Z',f['accent'],'stroke="#283640" stroke-width="1"'))
    elif kind=='hall': s += [rect(x-2,y-h,w+4,4,f['accent']),rect(x+7,y-h-5,w-14,5,'#697b82')]
    elif kind=='dome':s.append(f'<path d="M{x-1} {y-h}Q{x+w/2} {y-h-29} {x+w+1} {y-h}Z" fill="{f["accent"]}" stroke="#283640"/>')
    elif kind=='exchange':
        s += [rect(x+2,y-h-6,9,h-1,f['accent'],3),rect(x+w-13,y-h+1,9,h-8,'#a7b8b6',3)]
    else:s+=[rect(x+4,y-h-8,w-10,8,f['accent'],1),rect(x,y-h,w,3,'#697b82')]
    for col in range(3):s.append(rect(x+5+col*7,y-h+6,4,5,'#f3da9a',1,'stroke="#263746" stroke-width=".7"'))
    s.append(rect(x+w/2-3,y-11,6,9,'#1e303b',1))
    return ''.join(s)
def section(f,prefix='p'):
    s=[rect(0,0,480,152,f'url(#{prefix}sky)')]
    pts=' '.join(f'{x},{y+10}' for x,y in f['section'])
    s.append(f'<polygon points="{pts} 480,152 0,152" fill="{f["land"]}" stroke="{f["high"]}" stroke-width="1.8"/>')
    for dy in [15,26]:
        s.append(f'<polyline points="{(" ".join(f"{x},{min(151,y+10+dy)}" for x,y in f["section"]))}" fill="none" stroke="{f["high"]}" stroke-opacity=".43" stroke-width="1.2"/>')
    for i in range(len(f['section'])-1):
        x,y=f['section'][i]; x2,y2=f['section'][i+1]
        if y>=109 and y2>=109:
            s.append(rect(x,122,x2-x,15,f['water'],0,'opacity=".95"'))
            s.append(path(f'M{x} 122h{x2-x}','none','stroke="#bfdde3" stroke-width="1.1" opacity=".8"'))
    for x,y,kind in f['section_town']:s.append(structure(x,y+10,kind,f))
    for x,y,rx,ry in f['cloud'][:3]:
        sx=x*480/380
        s.append(f'<ellipse cx="{sx}" cy="{12+y*.19}" rx="{rx*.73}" ry="{ry*.6}" fill="#cadce0" opacity=".54"/>')
    if f['key']=='volcanic-geothermal':
        for x in [95,114,129]:s.append(path(f'M{x} 22q-8 -8 0 -14t0 -10','none','stroke="#d1d2ca" stroke-width="2" stroke-opacity=".5"'))
    return ''.join(s)
def page(f,i):
    p='p'+str(i)
    s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="900" viewBox="0 0 1440 900" role="img" aria-labelledby="title desc"><title id="title">{f["name"]}设计图册</title><desc id="desc">概念图：轨道、城镇平面、自然地貌剖面。非运行截图。</desc><g font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif">']
    s+=[rect(0,0,1440,900,'#101b2a'),rect(42,40,1356,4,f['accent']),txt(48,72,'COGNISPHERE    /    PLANETARY ATLAS    /    C4',16,'#9eb6c9',letter_spacing='2'),txt(48,128,f['name']+'    '+f['tag'],37,'#f2e8d1',font_weight='700'),txt(1394,72,f'0{i+1} / 06    ·    设计原型 / 非实机',15,'#c8d7e2',text_anchor='end'),txt(48,159,f['key']+'    •    同一生态语义：轨道地貌 / 城镇拓扑 / 地势剖面',16,'#b8c7d4')]
    for x,y,w,h in [(45,190,500,365),(562,190,833,365),(45,578,835,271),(897,578,498,271)]:
        s.append(rect(x,y,w,h,'#172b3c',13,'stroke="#3e5367" stroke-width="1"'))
    s += [txt(64,225,'01 / 轨道正射概念',19,'#f0d6a0',font_weight='700'),f'<g transform="translate(76 234) scale(1.15)">{orbit(f,p)}</g>',txt(64,536,f['profile'],15,'#b9cbda')]
    s += [txt(583,225,'02 / 城镇平面：自然留白与真实道路接点',19,'#f0d6a0',font_weight='700'),f'<g transform="translate(583 244) scale(1.08)">{city_plan(f)}</g>']
    for j,(_,_,name) in enumerate(f['centers']):
        s += [f'<circle cx="1132" cy="{264+j*40}" r="11" fill="#172b3c" stroke="{f["accent"]}" stroke-width="1.6"/>',txt(1132,268+j*40,str(j+1),12,'#fff2d2',text_anchor='middle'),txt(1150,269+j*40,name,16,'#e1ecee')]
    s += [txt(64,616,'03 / 地貌与聚落剖面：由自然进入城市',19,'#f0d6a0',font_weight='700'),f'<g transform="translate(66 632) scale(1.64 1.02)">{section(f,p)}</g>',txt(64,828,'剖面展示自然高差与建筑组合，不代表最终模型尺寸及精确测绘。',15,'#b9cbda')]
    s += [txt(918,616,'04 / 气候、配套与动效',19,'#f0d6a0',font_weight='700')]
    y=649
    for label,value in [('云与空气',f['cloud_note']),('水与自然',f['water_note']),('城镇设施',f['details']),('环境动效',f['motion'])]:
        s.append(txt(918,y,label,14,'#a9c3d3',font_weight='700'))
        # Explicit line wrap handles Chinese and keeps the panel bounded.
        for k in range(0,len(value),28):
            s.append(txt(918,y+20+(k//28)*17,value[k:k+28],14,'#e0e9e9'))
        y+=43 if len(value)<=28 else 59
    s += [txt(49,881,'原创概念绘制 · SVG 可编辑源 / 稳定视觉族 · 仅作为后续 D1–D4 制作输入 · 不改变知识、身份、地块和成长状态',15,'#829bad'),'</g></svg>']
    return ''.join(s)
def thumbnail(f,i):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="380" height="250" viewBox="0 0 380 250" role="img"><title>{f["name"]}轨道概念</title><rect width="380" height="250" rx="12" fill="#0e1a2b"/>{orbit(f,"thumb"+str(i))}</svg>'
def main():
    PUBLIC.mkdir(parents=True,exist_ok=True)
    hashes={}
    for i,f in enumerate(FAMILIES):
        for dest,value in [(ROOT/(f['key']+'.svg'),page(f,i)),(PUBLIC/(f['key']+'.svg'),thumbnail(f,i))]:
            b=value.encode('utf-8'); ET.fromstring(b); dest.write_bytes(b)
            hashes[str(dest.relative_to(ROOT.parents[4])).replace('\\','/')]=hashlib.sha256(b).hexdigest()
    data={'schema':'cognisphere.c4.planet-atlas.design.v1','status':'concept-only','recipeContract':{'version':1,'visualType':'stable key','seed':'uint32 from persisted planet identity, not learning data'},'families':[{k:v for k,v in f.items() if k in ('key','name','tag','profile','cloud_note','water_note','settlements','details','motion','generator','city_recipe')} for f in FAMILIES],'sha256':hashes}
    (ROOT/'design-catalog.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Generated',len(hashes),'original SVGs, XML parsed.')
if __name__=='__main__':main()
