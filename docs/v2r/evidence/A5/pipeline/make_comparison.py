"""Put the ORIGINAL camera frames side by side without cropping, recoloring or retouching.
Creates two review-size JPGs and source fingerprints; full-res PNGs remain authoritative.
"""
from pathlib import Path
import argparse, hashlib, json, os
from PIL import Image,ImageDraw,ImageFont
BASE=Path(__file__).resolve().parents[1]
def fnt(size,bold=False):
    tests=[os.environ.get('A5_CJK_BOLD' if bold else 'A5_CJK_REGULAR',''),r'C:\Windows\Fonts\msyhbd.ttc' if bold else r'C:\Windows\Fonts\msyh.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc' if bold else '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']
    for p in tests:
        if p and Path(p).is_file():return ImageFont.truetype(p,size=size)
    raise RuntimeError('Set A5_CJK_REGULAR / A5_CJK_BOLD to local Chinese Unicode fonts. Fonts are not redistributed.')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--landmark-front',required=True,type=Path);ap.add_argument('--landmark-oblique',required=True,type=Path)
    ap.add_argument('--generic-front',required=True,type=Path);ap.add_argument('--generic-oblique',required=True,type=Path)
    ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    record=[]
    for s,title,sub,sid in [('landmark','机械地标 · 球核环段','V08｜从相机量到受检面 1 米','landmark.ai.core.ring-bay'),('generic','折页研究中心 · 门窗入口','V07｜从相机量到受检面 3–5 米','generic.foldleaf.library.entry')]:
        pic=Image.new('RGB',(1776,1384),'#0d171d');dr=ImageDraw.Draw(pic)
        dr.rectangle([0,0,1776,6],fill='#b49769');dr.text((49,32),'COGNISPHERE   /   MATERIAL & FORM STUDY     ·     05',font=fnt(17),fill='#b7d6d1')
        dr.text((47,61),title,font=fnt(49,True),fill='#f4efe2');dr.text((49,132),sub+'    '+sid,font=fnt(22),fill='#b0c1c4')
        for col,heading in enumerate(['01  可编辑源 / Blender','02  实际运行 / 浏览器 GLB']):
            x=48+854*col;dr.text((x,191),heading,font=fnt(25,True),fill='#e6e5db')
        for ri,vn in enumerate(['front','oblique']):
            for ci,kind in enumerate(['source','live']):
                filename=getattr(a,s+'_'+vn) if ci==0 else BASE/'viewer'/'proof'/(s+'-'+vn+'.png')
                filename=filename.resolve();assert filename.is_file()
                x=48+854*ci;y=241+538*ri;rect=(x,y,x+824,y+469);dr.rectangle(rect,fill='#172a32',outline='#344c53',width=1)
                with Image.open(filename) as im:
                    im.load();wh=im.size;im=im.convert('RGB');im.thumbnail((822,467),Image.Resampling.LANCZOS);pic.paste(im,(x+(824-im.width)//2,y+(469-im.height)//2))
                mode='正面' if ri==0 else '斜侧';dr.text((x,y+479),f'{mode}   /   {wh[0]} × {wh[1]} px 原件',font=fnt(19),fill='#afc4c7')
                try: rel=filename.relative_to(BASE).as_posix()
                except ValueError:raise ValueError('Input shall be under A5, not an absolute/private file')
                record.append({'sheet':s,'view':vn,'kind':kind,'source':rel,'sourceSha256':sha(filename),'pixels':list(wh)})
        dr.line((48,1312,1728,1312),fill='#3b4c50');dr.text((48,1333),'完整原帧按比例缩放，不裁切。两列为不同渲染器的真实画面，不要求像素相同；不代表 G0 美术验收。',font=fnt(21),fill='#d0d1c7')
        pic.save(a.out/(s+'-source-live.jpg'),quality=91,subsampling=0,optimize=True)
    (a.out/'frame-sources.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':main()
