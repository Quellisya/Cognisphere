"""Package only accepted A8 runs. Copies original screenshot bytes; never overwrites a file."""
import argparse,json,shutil
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from verify import HERE, GROUPS, read,sha
def main(args):
    src=Path(args.source).resolve(); extra=Path(args.descent).resolve()
    runs=HERE/'results'
    accepted={name:(extra if kind=='descent' else src/name) for name,kind in GROUPS.items()}
    for name,path in accepted.items():
        d=read(path/'capture.json')
        assert d['status']=='accepted' and d['kind']==GROUPS[name],(name,d.get('cause'))
        assert not (runs/name).exists()
        assert not any(p.is_symlink() for p in path.iterdir())
    a8=HERE.parent; rq=['real-descent.webp','real-descent.json','real-render-preview.png','lighting-comparison.jpg']
    assert not any((a8/k).exists() for k in rq)
    r=read(src/'real-descent.json');assert sha(src/'real-descent.webp')==r['sha256']
    for name,path in accepted.items():shutil.copytree(str(path),str(runs/name))
    for n in ['real-descent.webp','real-descent.json']:shutil.copyfile(src/n,a8/n)
    v06=next(path for n,path in accepted.items() if GROUPS[n]=='descent')/'V06-low-city.png'
    shutil.copyfile(v06,a8/'real-render-preview.png')
    # Review board shows the same five full original frames, scaled equally and labeled outside the images.
    passed=next(path for n,path in accepted.items() if GROUPS[n]=='environment')
    names=['dawn','noon','dusk','night','after-rain'];labels=['DAWN','NOON','DUSK','NIGHT','AFTER RAIN']
    w,h,pad=448,280,28; board=Image.new('RGB',(w*3,h*2+pad*2),(12,24,37))
    draw=ImageDraw.Draw(board)
    for i,name in enumerate(names):
        q=passed/('bay-'+name+'.png')
        x,y=i%3*w,i//3*(h+pad)
        with Image.open(q) as im:board.paste(im.convert('RGB').resize((w,h),Image.Resampling.LANCZOS),(x,y+pad))
        draw.text((x+9,y+7),labels[i],fill=(221,241,249))
    x,y=2*w,h+pad
    draw.text((x+20,y+35),'A8 / TRUE BROWSER CAPTURES\nP-ML-01 / SAME CAMERA\nNATIVE 2560x1600 SOURCE FRAMES\nSHOWN AT EQUAL SCALE',fill=(221,241,249),spacing=9)
    board.save(a8/'lighting-comparison.jpg',quality=90,subsampling=0,optimize=True)
    print('accepted sources copied immutably; root preview is exact V06')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',required=True);p.add_argument('--descent',required=True)
    main(p.parse_args())
