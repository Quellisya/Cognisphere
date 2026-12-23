"""Build a self-contained local review booklet from this A4's authored plates. No external URLs/resources.
Usage: python make_handbook.py [--pdf]  (PDF: locally installed Chromium)
"""
from pathlib import Path
from html import escape
from PIL import Image
import io,base64,json,subprocess,os,tempfile,shutil,sys,hashlib
D=Path(__file__).resolve().parent.parent
def image(rel,alt):
    raw=(D/rel).read_bytes()
    with Image.open(io.BytesIO(raw)) as im:
        if im.mode=='RGBA':
            bg=Image.new('RGBA',im.size,'#192b34'); bg.alpha_composite(im);im=bg.convert('RGB')
        else: im=im.convert('RGB')
        im.thumbnail((1670,1120),Image.Resampling.LANCZOS)
        b=io.BytesIO();im.save(b,'JPEG',quality=88,subsampling=0,optimize=True)
    return '<img data-source="'+escape(rel,quote=True)+'" data-source-sha256="'+hashlib.sha256(raw).hexdigest()+'" alt="'+escape(alt,quote=True)+'" src="data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode('ascii')+'">'
def fig(rel,label,caption):
    return '<figure>'+image(rel,label)+'<figcaption><b>'+escape(label)+'</b>'+escape(caption)+'</figcaption></figure>'
def top(n,subtitle,title):
    return '<header><span>COGNISPHERE　 /　 ORIGINAL CONCEPTS</span><span>概念设定集　｜　'+str(n).zfill(2)+'</span></header><p class="over">'+escape(subtitle)+'</p><h1>'+escape(title)+'</h1>'
def foot(l,r):return '<footer><b>知穹　/　人工智能星系</b><span>'+escape(l)+'</span><em>'+escape(r)+'</em></footer>'
def build_slide(n,k,t,lead,body,ft):
    return '<section id="p'+str(n)+'">'+top(n,k,t)+'<p class="lead">'+escape(lead)+'</p>'+body+foot(ft,f'{n:02} / 09')+'</section>'
def full(n,k,title,lead,rel,alt,memo):
    return build_slide(n,k,title,lead,'<div class="full">'+image(rel,alt)+'</div>',memo)
def main():
    pg=[]
    pg.append(build_slide(1,'01　/　COASTAL VALLEY','潮汐学城：从一个海湾找到同一座楼','先看地貌，再认机械环。城市地标、星系恒星和个人宇宙的认知核心是三种不同对象。','<div class="cover"><div class="large">'+image('city/v05-ai.png','同一滨海山谷中的 AI 专属聚落概念草模')+'</div><aside><i>01</i><h2>固定方位</h2><p>南侧海湾进场，东西两翼山脊围合。中央台基中心是世界坐标原点。</p><i>02</i><h2>可复认的尺度</h2><p>台基外缘 Ø120 m；主环 Ø96 m；球核 Ø32 m，球心高 55 m。</p><i>03</i><h2>本册的边界</h2><p>全部为本次隔离工作树原创设计。不是实际飞行、渲染性能、生产资产或 G0 放行。</p></aside></div>','A4 / #116 原创概念；资料库 A3 与原创图分开。'))
    pg.append(build_slide(2,'02　/　APPROACH & COMPARISON','从海湾的轮廓，找到两座身份不同的楼','上排在 AI 城看中央经纬仪，再看东台地 E17 的注意力机制建筑；下排同地形换通用文明，中央公共中庭与街区折页馆仍是两栋楼。','<div class="city4">'+fig('city/v06-ai.png','AI / 南轴进近','机械环、支座和球核分层。')+fig('city/e17-detail.png','AI / 东台地 E17','三肋平屋顶、南门与侧翼。')+fig('city/v05-generic.png','通用 / 海湾全景','公共中庭在中央，不是 AI 球核。')+fig('city/generic-detail.png','通用 / G 地块折页馆','三片坡屋顶，与第 4 页同源。')+'</div>','四张是可对照的概念机位，不是预录过场；不能证明可自由转向。'))
    pg.append(build_slide(3,'03　/　MERIDIAN LOOM','看同一地标的四个方向','正交视图共享比例：正视（南面）、侧视（东面）、后视（北面）、顶视。环的轴宽、球的位置与台基立面可在不同投影间核对。','<div class="quads">'+''.join(fig(rel,lab,cap) for rel,lab,cap in [('landmark/front.png','正视 / 南侧','中间是入口。'),('landmark/side.png','侧视 / 东侧','主环在此变窄。'),('landmark/back.png','后视 / 北侧','后支撑在此可见。'),('landmark/top.png','顶视 / +Z','核、环与台基在同平面投影对位。')])+'</div>','专属原件：meridian-loom.blend；A4 几何研究，不宣称动力学或近距实机通过。'))
    pg.append(full(4,'04　/　FOLDLEAF','通用馆：三折屋顶，没有机械环','同一原创普通馆的正、侧、背、顶视。它是可复用的通用建筑，不是中央公共中庭，也不是东台地的注意力机制建筑。','generic/plates/02-orthographic.png','折页馆同一模型四个等比例正交方向','对应可编辑 foldleaf-v01.blend；概念分镜不代替运行引擎的拾取与返回。'))
    pg.append(build_slide(5,'05　/　DETAIL & MATERIAL','从轮组到门窗，看看结构在哪一层','爆炸示意看装配顺序；实际剖切看材料、毫米数与接触面。不要把“零件摊开”误当成真正剖面。','<div class="pair details">'+fig('landmark/joint.png','专属地标 / 承座与滚轮','近景草模，保留机械面、壳体、局部标识的明暗差。')+fig('generic/plates/04-sections.png','常规馆 / 门框与窗框剖面','右侧可回看原始矢量剖面并放大毫米标注。')+'</div>','剖面在仓库还提供 SVG 可放大；预览图上的打印尺寸并非 1:1 实物尺。'))
    pg.append(full(6,'06　/　SYSTEM','初生与繁荣，始终是同一颗恒星','左右两格使用同一机位。只新增平级行星或地表设施；已有行星不因学习进步自动升成恒星。','growth/S01-system.png','同一 AI 单恒星系统初生与繁荣两阶段的原创对照','S-AI-00 / 管理恒星；P-ML-01 / 机器学习行星。'))
    pg.append(full(7,'07　/　TERRACE E17','东台地的一次施工，需要什么依据？','先看自然与待建的差别，再看同一建筑怎样逐步完成。最后一格只换装饰，不是第六级；实践设施不能用看书时长兑换。','growth/S02-site.png','人工智能文明东台地同一建筑的五阶段与只换装饰反例','K-ATTN / TERRACE-E17，(+225,+75)；本页是同锚点状态图，不是施工动画。'))
    pg.append(full(8,'08　/　GUIDE','空图、对话、确认，分开三步','个人工作区先是空白。用户手动建好领域后，普通问题只收到答案；选择性收录还需要查看并确认具体变化。','direction/K01-first-orbit.png','独立向导、范围澄清、可取消的分项选择','阅读样张不会调用任何模型，不产生学习记录或费用。'))
    pg.append(full(9,'09　/　KNOWLEDGE SPACE','回到东台地，再走进注意力机制','左格直接复用第七页第 4 格的 K-ATTN 建筑和原地形；中格为主动展开的领域知识场；右格只剩正文，退出顺序遵循真实来路。','direction/K02-read-the-building.png','同一东台地建筑、知识空间与专注阅读概念分镜','此册为可离线读的设计交接；正式 UI、存储、实时镜头仍待独立验收。'))
    css='''*{box-sizing:border-box}html{background:#192b34;color:#24393e;font-family:"Microsoft YaHei","Noto Sans CJK SC",sans-serif}body{margin:0}
    section{position:relative;background:#f0ede4;width:1200px;height:750px;margin:30px auto;overflow:hidden;padding:31px 42px 42px;border-top:7px solid #3a6468;break-after:page}
    header,footer{display:flex;justify-content:space-between;align-items:center;font-size:12px;letter-spacing:1.6px;color:#40666a;border-bottom:1px solid #9cafaa;padding:0 0 12px}
    .over{font:bold 12px Arial,sans-serif;letter-spacing:2px;color:#457277;margin:22px 0 8px}h1{font-size:34px;line-height:1.15;margin:0 0 10px;color:#142b37}
    .lead{font-size:14px;line-height:1.55;margin:0 0 18px;color:#4f6568}figure{margin:0;background:#203842;display:flex;flex-direction:column;height:100%;border:1px solid #9dafaa}
    figcaption{background:#e5e8de;font-size:13px;padding:10px 13px;line-height:1.5}figcaption b{display:block;color:#234a51;margin-bottom:2px}img{display:block;width:100%;height:100%;object-fit:contain;min-height:0}
    .cover{display:grid;grid-template-columns:2.2fr 1fr;gap:23px;height:472px}.large{min-height:0;background:#1a3039}.large img{object-fit:cover}
    aside{padding:20px 22px;background:#e0e7dd}aside i{font:600 13px Arial;color:#856b38;letter-spacing:2px}aside h2{font-size:18px;margin:3px 0 5px}aside p{font-size:14px;line-height:1.67;margin:0 0 19px;color:#40575c}
    .pair{height:427px;display:grid;grid-template-rows:minmax(0,1fr);grid-template-columns:1fr 1fr;gap:17px;padding-top:5px}.pair figure{height:100%;min-height:0}.pair figure img{flex:1 1 0;height:0;min-height:0}figcaption{flex:none}.details{grid-template-columns:.85fr 1.25fr}
    .city4{height:459px;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));grid-template-rows:repeat(2,minmax(0,1fr));gap:10px 14px}.city4 figure{display:grid;grid-template-rows:minmax(0,1fr) 36px;min-height:0}.city4 img{width:100%;height:100%;object-fit:contain}.city4 figcaption{display:flex;align-items:center;gap:10px;font-size:11px;line-height:1.13;padding:5px 7px}.city4 figcaption b{margin:0;font-size:12px}.quads{height:476px;display:grid;grid-template-columns:repeat(4,1fr);gap:10px;align-items:center}.quads figure{height:354px}.quads figure img{flex:1}
    .full{height:486px;background:#1b2e37}.full img{object-fit:contain}footer{position:absolute;bottom:21px;left:42px;right:42px;border:0;border-top:1px solid #a7b7ac;padding:11px 0 0;letter-spacing:0;color:#556c6c}
    footer b{color:#375d62}footer span{font-size:11px}footer em{font:600 12px Arial;color:#4e6c6c}
    @page{size:1200px 750px;margin:0}@media print{html,body{background:white}section{margin:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}section:last-child{break-after:auto}}'''
    output=D/'creator-preview.html'; output.write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>知穹 A4 原创概念图册</title><style>'+css+'</style><main>'+''.join(pg)+'</main></html>',encoding='utf8')
    print('standalone html',output.stat().st_size,'bytes')
    if '--pdf' in sys.argv:
        exe=next((Path(s) for s in [os.environ.get('COGNISPHERE_CHROME',''),r'C:\Program Files\Google\Chrome\Application\chrome.exe',r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'] if s and Path(s).is_file()),None)
        if not exe: raise SystemExit('Set COGNISPHERE_CHROME')
        tmpbase=Path(tempfile.gettempdir()).resolve(); p=Path(tempfile.mkdtemp(prefix='cog-a4-pdf-',dir=str(tmpbase))).resolve()
        assert p.parent==tmpbase and p.name.startswith('cog-a4-pdf-')
        try:
            subprocess.run([str(exe),'--headless=new','--disable-gpu','--no-first-run','--disable-background-networking',f'--user-data-dir={p}','--no-pdf-header-footer',f'--print-to-pdf={D / "creator-preview.pdf"}',output.as_uri()],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=60,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        finally:
            if p.is_dir() and p.parent==tmpbase and p.name.startswith('cog-a4-pdf-'):shutil.rmtree(p,ignore_errors=True)
        import fitz
        with fitz.open(D/'creator-preview.pdf') as pdf:
            assert len(pdf)==len(pg),(len(pdf),len(pg))
            for i,page in enumerate(pdf):
                assert page.get_images() and len(page.get_text().strip())>65, i
                if i in (1,4):
                    cap=page.search_for('三片坡屋顶，与第 4 页同源。' if i==1 else '右侧可回看原始矢量剖面并放大毫米标注。')
                    ft=page.search_for('知穹')
                    assert cap and ft and max(r.y0 for r in ft)-max(r.y1 for r in cap)>=7, (i,cap,ft)
        print('print pdf',len(pg),'pages')
if __name__=='__main__': main()

