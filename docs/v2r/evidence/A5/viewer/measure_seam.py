"""Read-only fixed-ROI photometry for the actual E1 bronze quadrant. No pixel is edited.
Run: python -B measure_seam.py
Optional: --image /path/to/another/landmark-front.png (same frozen front pose)
"""
from pathlib import Path
import argparse, math, json, struct, hashlib, statistics
from PIL import Image

def local_measure(landmark, png):
    digest=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    cams=json.loads((landmark/'cameras.json').read_bytes())
    cam=next(q for q in cams['presets'] if q['id']=='v08-front')
    assert cam['width']==1280 and cam['height']==800 and abs(cam['fovYDegrees']-51)<1e-6
    assert max(abs(i-j) for i,j in zip(cam['direction'],[0,0,-1]))<1e-6
    gb=(landmark/'landmark-junction.glb').read_bytes()
    assert gb[:4]==b'glTF'; gj=json.loads(gb[20:20+struct.unpack_from('<I',gb,12)[0]])
    pivot=next(q for q in gj['nodes'] if q.get('name')=='LM.RT.Bearing.E1')
    local=pivot['translation'];qx,qy,qz,qw=pivot['rotation'];assert abs(qx)+abs(qy)<1e-8
    inc=math.degrees(2*math.atan2(qz,qw));assert abs(inc-38)<.0001
    im=Image.open(png).convert('L');assert im.size==(1280,800)
    eye=cam['camera'];focal=cam['height']*.5/math.tan(math.radians(cam['fovYDegrees']*.5))
    pixel=focal/(eye[2]-(local[2]+4.468))
    def line(a):
        rad=math.radians(a+inc);nx,ny=math.sin(rad),math.cos(rad);out=[]
        for i in range(87,130,3):
            r=i/100;x=640+pixel*(local[0]+r*math.cos(rad)-eye[0]);y=400-pixel*(local[1]+r*math.sin(rad)-eye[1])
            if not(16<x<1264 and 16<y<784):continue
            def v(t):return im.getpixel((round(x+nx*t),round(y+ny*t)))
            shoulder=statistics.median(v(t) for t in (-8,-7,-6,6,7,8));low=min(v(t) for t in (-2,-1,0,1,2))
            out.append({'rM':r,'pixelXY':[round(x,2),round(y,2)],'neighborsLuma':shoulder,'centerMinLuma':low,'difference':shoulder-low})
        return {'localAngleDegrees':a,'rangeOfDifferences':[min(z['difference'] for z in out),max(z['difference']for z in out)],'medianDifference':statistics.median(z['difference']for z in out),'sites':out}
    def hf(x,y):
        vals=[]
        for j in range(y,y+32):
            for i in range(x,x+32):
                adj=sum(im.getpixel((i+dx,j+dy)) for dx,dy in [(-1,0),(1,0),(0,-1),(0,1)])/4
                vals.append(abs(im.getpixel((i,j))-adj))
        return round(statistics.mean(vals),4)
    return {'imageSHA256':digest(png),'method':'Displayed 8-bit PIL luma. Analytically project local bronze front plane z=4.468m, bearing rotation from GLB; differences are median shoulders at +-6..8px minus darkest central +-2px normal to the line. These fixed-pose checks are not a perceptual equivalence or other-camera test.','trueQuadrant':line(105),'adjacentUncutSector':line(45),'clearPlatePatches':[{ 'xy':[x,y],'width':32,'height':32,'meanAbsLocalHighpass':hf(x,y)} for x,y in [(220,480),(435,490),(160,562),(130,530)]]}

if __name__=='__main__':
    base=Path(__file__).resolve().parent
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--image',type=Path,default=base/'proof'/'landmark-front.png');p.add_argument('--landmark',type=Path,default=base.parent/'landmark');args=p.parse_args()
    print(json.dumps(local_measure(args.landmark,args.image),ensure_ascii=False,indent=2))
