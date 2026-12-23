"""Localized threshold material. 1 isolated UV rectangle; seed fixed. No borrowed assets. Apache-2.0."""
from pathlib import Path
import numpy as np
from PIL import Image,ImageFilter,ImageDraw
root=Path(__file__).resolve().parents[1]/'textures';root.mkdir(exist_ok=True)
w,h=1024,256;rng=np.random.default_rng(5217)
Y,X=np.mgrid[0:h,0:w];u=(X+.5)/w;v=1-(Y+.5)/h
def f(x):return np.clip(x,0,255).astype(np.uint8)
def noise(sx,sy):
    r=rng.integers(0,256,(sy,sx),dtype='uint8')
    return np.asarray(Image.fromarray(r).resize((w,h),Image.Resampling.BICUBIC),dtype=float)/255.0-.5
sweeps=np.exp(-(((u-.30+.05*(v-.4))/.111)**2+((v-.53)/.45)**2))*1.00+ .88*np.exp(-(((u-.706-.06*(v-.5))/.125)**2+((v-.63)/.40)**2))
grain=noise(122,26)*.36+noise(18,6)*.64;fine=noise(560,170)
wear=np.clip(sweeps*(.78+.52*grain)+.06*fine,0,1)
# Few local scratches only inside the two traffic bands; never a full-surface rust edge.
scar=Image.new('L',(w,h));draw=ImageDraw.Draw(scar)
for i in range(136):
    x=int(rng.normal([.30,.70][i%2]*w,62));y=int(rng.uniform(.10,.92)*h)
    if not(0<=x<w and wear[y,x]>.22):continue
    n=rng.integers(4,20);draw.line((x,y,x+int(n),y+int(rng.normal(0,2))),fill=int(rng.integers(36,140)),width=1)
scratch=np.asarray(scar,dtype=float)/255;dirt=np.exp(-((v-.93)/.13)**2)*.5
mix=np.clip(wear+.30*scratch,0,1);tone=6.7*grain+2*fine
base=np.stack([np.full((h,w),q) for q in (65.,77.,80.)],2)*(1-mix[:,:,None])+np.array((141,149,145))[None,None,:]*mix[:,:,None]+tone[:,:,None]-dirt[:,:,None]*6
rough=155-57*mix+11*grain+19*dirt;metal=183+37*mix-26*dirt
height=.20*grain+.055*fine-.43*scratch
dy,dx=np.gradient(height);N=np.stack((-dx*.75,dy*.75,np.ones_like(dx)),2);N/=np.linalg.norm(N,axis=2,keepdims=True)
for n,a in [('basecolor',f(base)),('normal',f((N*.5+.5)*255)),('orm',f(np.stack((251-4*dirt,rough,metal),2))),('wear-mask',f(wear*255))]:
    Image.fromarray(a).save(root/('G11_threshold_'+n+'.png'),optimize=True)
print('G11 local wear: deterministic 1024x256, paired tread masks, ORM OpenGL normal')

