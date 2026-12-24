"""Original seamless spherical scalar fields. Same directions drive relief and baked albedo."""
import numpy as np
SEED=20261224
def unit(lon,lat):
    return np.cos(lat)*np.cos(lon),np.cos(lat)*np.sin(lon),np.sin(lat)
def noise(x,y,z,f,seed):
    a,b,c=x*f+13.95,y*f+19.45,z*f+7.06
    i,j,k=np.floor(a),np.floor(b),np.floor(c)
    a,b,c=a-i,b-j,c-k
    s=lambda t:t*t*(3-2*t)
    a,b,c=s(a),s(b),s(c); out=0
    for di in range(2):
        for dj in range(2):
            for dk in range(2):
                # Deterministic trilinear lattice, not wraparound planar noise.
                q=np.sin((i+di)*127.1+(j+dj)*311.7+(k+dk)*93.9+seed*.181)*43758.5453
                out=out+(q-np.floor(q))*(a if di else 1-a)*(b if dj else 1-b)*(c if dk else 1-c)
    return out
def land(lon,lat):
    x,y,z=unit(lon,lat)
    rough=noise(x,y,z,11,7)
    field=.65*noise(x,y,z,2.2,19)+.20*noise(x,y,z,5.5,30)+.10*rough+.05*noise(x,y,z,26,16)-.497
    # Local coast in angular display units, bay concave around 24E/17N.
    dx=np.arctan2(np.sin(lon-np.deg2rad(24)),np.cos(lon-np.deg2rad(24)))*np.cos(np.deg2rad(17))
    dy=lat-np.deg2rad(17)
    coastal=dy-.10*np.exp(-(dx/.09)**2)+.032*np.sin(16*dx)+.022*(rough-.5)
    strength=np.exp(-((dx/.28)**4+(dy/.23)**4))
    return field*(1-strength)+coastal*strength
def ramp(t,stops):
    return np.stack([np.interp(t,[s[0] for s in stops],[s[1][c] for s in stops]) for c in range(3)],-1)
def atlases(lon,lat):
    x,y,z=unit(lon,lat); h=land(lon,lat)
    n=noise(x,y,z,15,11); ridge=1-np.abs(2*noise(x,y,z,28,13)-1)
    c=ramp(h,[(-.4,(11,28,53)),(-.09,(15,50,83)),(-.025,(21,91,111)),(-.006,(64,148,145)),(.001,(177,177,140)),(.013,(150,153,111)),(.055,(75,116,100)),(.1,(60,101,88)),(.15,(115,117,101)),(.23,(160,164,155)),(.30,(220,226,219))])
    c+=((n-.5)*22 + (ridge-.6)*17*np.clip(h*14,0,1))[...,None]
    ice=np.clip((np.abs(lat)/np.pi*180-70+(n-.5)*16)/11,0,1)[...,None]
    c=c*(1-ice)+np.array([199,218,221])*ice
    swirl=noise(x,y,z,4.1,17); cloud=noise(x+swirl*.43,y-swirl*.16,z*.86,5.2,25)*.55+noise(x+swirl*.3,y,z,13,72)*.32+noise(x,y,z,30,65)*.13
    alpha=np.clip((cloud-.52)*4.5,0,.80)*255
    cloudrgb=np.repeat((227+14*cloud)[...,None],3,axis=-1)
    cloudrgba=np.concatenate([cloudrgb,alpha[...,None]],axis=-1)
    xx=x+.12*np.sin(lat*10); zz=z+.07*np.sin(lon*6+lat*8)*np.cos(lat)
    w=.44*noise(xx,y,zz,7,52)+.34*noise(xx,y,zz,24,43)+.15*noise(x,y,zz,71,84)+.07*noise(xx,y,zz,145,44)
    t=np.clip((w-.27)*2.65,0,1)
    star=ramp(t,[(0,(141,37,23)),(.28,(205,66,28)),(.5,(244,130,43)),(.73,(255,194,85)),(1,(255,240,177))])
    return c,cloudrgba,star
if __name__=='__main__':
    import pathlib
    from PIL import Image
    base=pathlib.Path(__file__).resolve().parent/'textures';base.mkdir(exist_ok=True)
    W,H=1024,512;lon,lat=np.meshgrid((np.arange(W)+.5)*2*np.pi/W-np.pi,np.pi/2-(np.arange(H)+.5)*np.pi/H)
    chunks=[[],[],[]]
    for j in range(0,H,32):
        for i,im in enumerate(atlases(lon[j:j+32],lat[j:j+32])): chunks[i].append(np.uint8(np.clip(im,0,255)))
    for name,rows in zip(['tidal-relief','cloud-deck','stellar-cells'],chunks): Image.fromarray(np.concatenate(rows)).save(base/(name+'.png'))
