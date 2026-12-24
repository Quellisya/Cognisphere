"""Audit committed A8 receipts without starting Chromium, Blender or any GPU."""
from pathlib import Path
from math import acos,hypot,atan2,sin,cos,pi,dist
import hashlib,itertools,json,struct,sys
from PIL import Image,ImageStat,ImageChops
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
GROUPS={'webgpu-descent-01':'descent','webgpu-environment-01':'environment','webgpu-ecology-01':'ecology','webgl2-compat-01':'compat'}
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def world(e,h,s):
    r=hypot(e,s);d=sin(r/36000)/r if r else 1/36000
    return (e*d*(36000+h),cos(r/36000)*(36000+h)-36000,s*d*(36000+h))
def route(path,summary):
    x=read(path)
    assert len(x)==summary['samples'] and len(x)>=260 and all(len(i['world'])==len(i['local'])==3 for i in x),path
    assert {i['transitionSerial'] for i in x}=={0} and len({i['id'] for i in x})==1,path
    assert all(a['ms']<=b['ms'] and dist(a['world'],b['world'])<780 for a,b in zip(x,x[1:])),path
    assert all(dist(i['world'],world(*i['local']))<.000025 for i in x),path
    assert all(i['clearance']>0 for i in x) and round(max((i['insideCloud'] or 0) for i in x),4)==summary['maxCloudInterior'],path
    assert sorted({i['phase'] for i in x})==summary['phases'] and sorted({i['biome'] for i in x})==summary['biomes'],path
    return len(x)
def cinema(p,r):
    raw=p.read_bytes()
    assert sha(p)==r['sha256'] and len(raw)==r['bytes']
    assert raw[:4]==b'RIFF' and raw[8:12]==b'WEBP'
    i=12; count=0;total=0
    while i<len(raw):
        tag=raw[i:i+4];s=int.from_bytes(raw[i+4:i+8],'little')
        if tag==b'ANMF':count+=1;total+=int.from_bytes(raw[i+20:i+23],'little')
        i+=8+s+(s%2)
    with Image.open(p) as b:
        assert b.size==(1280,800) and b.n_frames==count==r['framesEncoded']
        b.seek(0);start=b.convert('RGB');b.seek(count-1);end=b.convert('RGB')
    assert sum(ImageStat.Stat(ImageChops.difference(start,end)).mean)>7
    assert abs(total-sum(r['frameDurationsMs']))<=10
    assert r['finalBackend']['actualSize']==[2560,1600] and r['initialBackend']['first']['commandBuffers']>0
    assert r['traceChecks']['maxCloudInterior']>.12 and r['continuousSingleScene'] and not r['audio']
    return {'acquired':r['framesAcquired'],'encoded':count,'durationMs':total,'sha256':r['sha256']}
def main():
    counts={'acceptedRuns':0,'originalPngs':0,'worldTraceSamples':0}; shared=None
    for group,kind in GROUPS.items():
        folder=HERE/'results'/group; d=read(folder/'capture.json')
        assert d['status']=='accepted' and d['kind']==kind and not any(d['network'][k] for k in ('external','errors','warnings','failures','writes')),group
        assert d['initialRenderer']['actualSize']==d['completion']['render']['actualSize']==[2560,1600]
        assert d['initialRenderer']['logDepth']
        x=d['initialRenderer']
        if x['kind']=='webgpu':
            assert x['first']['commandBuffers']>0 and x['first']['swapTexture']['width']==2560 and x['first']['swapTexture']['height']==1600 and not x['adapter']['isFallbackAdapter']
        else:
            assert x['kind']=='webgl2' and 'NVIDIA' in x['hardware'] and x['first']['drawingBuffer']==[2560,1600]
        assert d['hardware'][0]['tempC']<70 and all(q['tempC']<82 for q in d['hardware'])
        assets={v['path']:v['sha256'] for v in d['glbSources']}
        for p,h in assets.items():assert sha(ROOT/p.lstrip('/'))==h,p
        if not shared:shared=assets
        assert assets==shared and len(assets)==10,(group,len(assets))
        cases={x['key']:x for x in d.get('claims',[])}
        for key,im in d['images'].items():
            path=folder/im['file'];assert sha(path)==im['sha256'] and path.stat().st_size==im['bytes']
            with Image.open(path) as q:assert q.size==(2560,1600);q.verify()
            st=d['states'][key]
            assert st['geometry']==d['initialGeometry'] and st['world']['learningWrites']==0
            assert st['world']['worldRebuilds']==0 and st['pose']['transitionSerial']==0
            note=st['anchors']
            for a,v in note.items():assert dist(v['world'],world(*v['local']))<.000004,(group,a)
            counts['originalPngs']+=1
        for name,r in d['checks'].items():
            if name in ('descent','reopened-descent','ecology'):counts['worldTraceSamples']+=route(folder/r['file'],r)
        if kind=='descent':
            assert d['checks']['manual']['positionMetres']>1
            assert d['checks']['manual']['changedDirection'] and d['checks']['manual']['assetsUnmoved']
            steps=[d['states'][i] for i in ('V03-orbit','atmosphere-entry','V04-inside-cloud','V05-south-bay','V06-low-city')]
            assert all(x['anchors']['landmark']['world']==steps[0]['anchors']['landmark']['world'] for x in steps)
            assert steps[2]['atmosphere']['insideCloud']>.12 and steps[-1]['pose']['coordinate'][1]==66
        if kind=='environment':
            r=d['checks']['lockPersistence'];assert r['learningSentinelSame'] and r['matchesPreviousCamera'] and r['sameEnvironmentValue']
            keys=['phase','hhmm','elapsedSec','weather','locked','wetness','effectiveRate','biomeId']
            assert all(r['lockedBefore'][k]==r['sameBayAfterReload'][k] for k in keys)
            names=['dawn','noon','dusk','night','after-rain']
            ps=[d['states']['bay-'+k]['pose']['position'] for k in names]
            assert all(v==ps[0] for v in ps)
            channels=[]
            for name in names:
                with Image.open(folder/('bay-'+name+'.png')) as png:channels.append(png.convert('RGB').resize((80,50)))
            diffs=[sum(ImageStat.Stat(ImageChops.difference(a,b)).mean)/3 for a,b in itertools.combinations(channels,2)]
            assert min(diffs)>1.25,diffs
            counts['minimumLightingRGBDifference']=round(min(diffs),3)
        counts['acceptedRuns']+=1
    q=HERE.parent/'real-descent.webp';counts['recording']=cinema(q,read(q.with_suffix('.json')))
    print(json.dumps(counts,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
