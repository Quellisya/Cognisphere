"""Record a fixed same-camera 1:1 viewport sampling of the E1 near-LOD correction.
Does not draw onto any input, retouch images or replace the renderer. Curators still
inspect normals, roundness, hole design, shading and readable plate separation.
"""
from pathlib import Path
from PIL import Image,ImageDraw
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
import argparse, json, hashlib
import numpy as np
BASE=Path(__file__).resolve().parents[1]
CROPS=[('bolt and hex socket',(230,220,510,500)),('plate seam',(44,390,324,670)),('steel rim',(530,400,810,680))]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def samples(f):
    im=Image.open(f).convert('RGB');assert im.size==(1280,800)
    c=np.asarray(im,dtype=float)/255;c=np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
    g=c@np.array([.2126,.7152,.0722]);profile=[]
    # Same original-image centreline and side bands for every build; seven x columns
    # per cross section and ±3 pixels in Y absorb subpixel rasterization, not camera translation.
    for x in range(80,281,10):
        trough=[];side=[]
        for j in range(x-3,x+4):
            y=round(374.7+.759*j);trough.append(float(g[y-3:y+4,j].min()))
            side.extend(g[y-13:y-7,j].tolist()+g[y+8:y+14,j].tolist())
        tg=float(np.median(trough));sg=float(np.median(side));profile.append((x,tg,sg,1-tg/sg))
    row=Image.new('RGB',(840,280),'white')
    for i,(_,rect) in enumerate(CROPS):row.paste(im.crop(rect),(280*i,0))
    return row,{'imageSha256':sha(f),'view':'V08 front, exactly 1280x800','sampleCount':len(profile),'plateSurroundMedianLinearLuminance':float(np.median([q[2] for q in profile])),'grooveMedianLinearLuminance':float(np.median([q[1] for q in profile])),'medianLocalContrastFraction':float(np.median([q[3] for q in profile])),'columns':profile}
def run(mode):
    d=BASE/'comparison';d.mkdir(exist_ok=True);current=BASE/'viewer/proof/landmark-front.png';src=BASE/'landmark/source-v08-front.png'
    oldim=d/'e1-first-runtime-crops.png';oldj=d/'e1-first-runtime.json'
    if mode=='before':
        if oldim.exists() or oldj.exists():raise ValueError('Before image is immutable: use original staging, do not overwrite the old evidence.')
        im,data=samples(current);im.save(oldim);data['glbSHA256']=sha(BASE/'landmark/landmark-junction.glb');data['purpose']='Retired A5 runtime at 1 m; fixed crops only, not current acceptance.';oldj.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8');print(data['medianLocalContrastFraction']);return
    source,ds=samples(src);final,df=samples(current);db=json.loads(oldj.read_text(encoding='utf8'));before=Image.open(oldim).convert('RGB')
    assert df['imageSha256']!=db['imageSha256'],'latest runtime screen must differ from rejected first candidate'
    board=Image.new('RGB',(920,3*(280+40)+24),'#102229');draw=ImageDraw.Draw(board)
    for i,(label,im) in enumerate([('Editable source / Cycles',source),('Rejected initial runtime / WebGL',before),('Revised near geometry / WebGL',final)]):
        y=10+i*320;draw.text((24,y),label,fill='#eff3ee');board.paste(im,(24,y+20))
    board.save(d/'e1-near-revision.jpg',quality=94,subsampling=0)
    out={'method':'matched 1:1 raw pixel boxes; same eye/aim in all originals. Local groove contrast = 1 - linear-light groove Y / neighboring plate Y, 21 cross sections. Not a universal pass threshold or a substitute for geometry review.','cropRegions':CROPS,'originalSource':ds,'firstRuntime':db,'revisedRuntime':{**df,'glbSHA256':sha(BASE/'landmark/landmark-junction.glb')}}
    (d/'e1-near-revision.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf8');print([(k,round(out[k]['medianLocalContrastFraction'],3)) for k in ('originalSource','firstRuntime','revisedRuntime')])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=['before','after']);run(p.parse_args().stage)
