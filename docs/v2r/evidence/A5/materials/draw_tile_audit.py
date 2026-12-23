"""Original flat-surface, scale and exposure proof; no image here is a runtime surface asset."""
import os,math,numpy as np
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from generate_maps import srgb_to_linear,linear_to_srgb,output,N
D=Path(__file__).resolve().parent
def ft(sz,b=False):
 cand=[os.environ.get('COGNISPHERE_FONT_BOLD' if b else 'COGNISPHERE_FONT',''),'C:/Windows/Fonts/msyhbd.ttc' if b else 'C:/Windows/Fonts/msyh.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']
 return next(ImageFont.truetype(k,sz) for k in cand if k and Path(k).is_file())
ink='#16343b';mut='#4f6565';gold='#91612e';teal='#366f71'
def text(d,x,y,s,sz=18,c=ink,b=False):d.text((x,y),s,font=ft(sz,b),fill=c)
def bil(data,u,v):
 x=u*N-.5;y=(1-v)*N-.5;i=np.floor(x).astype(int);j=np.floor(y).astype(int);a=(x-i)[...,None];b=(y-j)[...,None]
 return ((1-b)*((1-a)*data[j%N,i%N]+a*data[j%N,(i+1)%N])+b*((1-a)*data[(j+1)%N,i%N]+a*data[(j+1)%N,(i+1)%N]))
def flat(k,w,h):
 # Two 1m fields. U seam x=1.0; V grows upward; no bevel, no altitude or left/right material change.
 u,v=np.meshgrid((np.arange(w)+.5)/w*2,.73-(np.arange(h)+.5)/w*2)
 mats={n:np.asarray(Image.open(D/'maps'/(k+'_'+n+'.png')),dtype=float)/255 for n in ['basecolor','normal','orm']}
 z=bil(mats['normal'],u,v)*2-1;z/=np.linalg.norm(z,axis=-1,keepdims=True)
 c=srgb_to_linear(bil(mats['basecolor'],u,v));o=bil(mats['orm'],u,v);L=np.array([-.28,.78,.56]);L/=np.linalg.norm(L);V=np.array([.22,-.55,.80]);V/=np.linalg.norm(V);H=L+V;H/=np.linalg.norm(H)
 ndl=np.maximum(0,z@L)[...,None];ndh=np.maximum(0,z@H);rough=o[...,1];metal=o[...,2,None]
 spec=(ndh**(2./np.maximum(.018,rough**3)))[...,None];a=.15+.52*ndl;sp=.40*(.035*(1-metal)+c*metal)
 img=linear_to_srgb(np.clip(c*(a*(1-.50*metal))+.83*sp*spec*o[...,0,None],0,1))
 return Image.fromarray(output(img))
def plate():
 im=Image.new('RGB',(1580,1050),'#f0efe6');d=ImageDraw.Draw(im);d.rectangle((0,0,1580,11),fill=teal)
 text(d,45,30,'COGNISPHERE   /   A5   MATERIAL LAB',18,teal,True);text(d,45,66,'一条 UV 接缝，两种表面变化',38,ink,True)
 text(d,46,130,'上：没有物理边缘的独立平面采样。下：同一原生弯板标定台，保留真实折弯、厚度和收边。',22,mut)
 x1,x2,w,h=50,810,716,175
 for x,k,t in [(x1,'M03','M03  /  骨白涂层'),(x2,'M06','M06  /  拉丝钢（纹理沿 U）')]:
  text(d,x,195,t,23,ink,True);text(d,x,234,'U = 0',16,mut);text(d,x+w//2-25,234,'U = 1',16,gold,True);text(d,x+w-46,234,'U = 2',16,mut);d.line((x+w//2,258,x+w//2,268),fill=gold,width=4)
  im.paste(flat(k,w,h),(x,270));d.line((x+w//2,448,x+w//2,458),fill=gold,width=4);text(d,x,473,'宽 2.0 m；两次真实纹理重复；中心无倒角、无额外画线。',18,mut)
 d.line((47,530,1530,530),fill='#a6bbb2',width=2)
 for x,k,title in [(x1,'calibration-dry','干态  /  前排受保护、局部接触、露天'),(x2,'calibration-exposed','雨后输入  /  只改变最右侧露天试片')]:
  text(d,x,551,title,22,ink,True);img=Image.open(D/(k+'.png')).convert('RGB');img=img.crop((30,190,1435,835)).resize((w,329),Image.Resampling.LANCZOS);im.paste(img,(x,603))
 text(d,48,953,'底图为 Blender CPU 源渲染裁切；各自分体收边会产生真实反光，不据此推断贴图接缝。上排简化斜光图只诊断纹理与法线，不冒充实时或棚拍。',17,mut)
 text(d,48,999,'检查：矿物涂层不出现中心亮线；金属纹理跨 U=1 延续；只有露天片湿润，图中任何变化均不表示学习状态。',18,teal,True)
 im.save(D/'tile-and-exposure.jpg',quality=92,optimize=True)
if __name__=='__main__':plate()
