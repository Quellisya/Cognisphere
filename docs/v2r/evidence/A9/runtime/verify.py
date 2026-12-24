"""Offline evidence byte readback and independent invariant checks (never starts Chrome)."""
import hashlib, json, math, struct
from collections import Counter
from pathlib import Path
from PIL import Image
from serve import A9, allowed
HERE=Path(__file__).resolve().parent
GROUPS=('buildings','offline','ledger','compat')
SIZE=(2560,1600)
def check(v,msg):
    if not v: raise AssertionError(msg)
    return v
def h(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def p(id,state):return next(r for r in state['view']['growth']['plots'] if r['siteId']==id)
def real_backend(d,kind):
    t=d['scene']['render']
    check(t['kind']==kind and tuple(t['actualSize'])==SIZE and not t['errors'] and not t['lost'],t)
    check(tuple(d['viewport']['internal'])==SIZE,'actual buffer differs')
    if kind=='webgpu':
        f=t['first'];s=f['swapTexture']
        check(f['commandBuffers']>0 and (s['width'],s['height'])==SIZE,'native GPU queue and swap image required')
    else:
        check(tuple(t['first']['drawingBuffer'])==SIZE and 'swiftshader' not in t['hardware'].lower(),'software or invalid WebGL2')
    check(d['realWorkspaceOpens']==d['realLearningWrites']==d['appRewardWrites']==0,'production mutation')
def network(n):
    check(not any(n[k] for k in ('external','errors','warnings','failures','writes')),'page network/errors not clean')
    for name,sha in n['localHashes'].items():
        f=allowed(name)
        check(f and h(f)==sha,'changed asset '+name)
def riiff(path):
    data=path.read_bytes()
    check(data[:4]==b'RIFF' and data[8:12]==b'WEBP','invalid WebP')
    i=12;ds=[]
    while i+8<=len(data):
        tag=data[i:i+4];n=struct.unpack_from('<I',data,i+4)[0];i+=8
        if tag==b'ANMF':ds.append(int.from_bytes(data[i+12:i+15],'little'))
        i+=n+(n&1)
    return ds
def percentile(seq,q):return sorted(seq)[max(0,math.ceil(len(seq)*q)-1)]
def main():
    counts=Counter();summary={}
    for group in GROUPS:
        b='webgl2' if group=='compat' else 'webgpu'
        folder=HERE/'results'/group
        file=folder/'capture.json';rec=read(file)
        check(rec['status']=='accepted' and rec['requestedBackend']==b and rec['group']==group,group)
        real_backend(rec['initial'],b);real_backend(rec['completion'],b)
        check(all(g['tempC']<82 for g in rec['hardware']),'thermal limit')
        network(rec['network'])
        for key,png in rec['images'].items():
            image=folder/png['file'];check(h(image)==png['sha256'],image)
            with Image.open(image) as im:check(im.size==SIZE and im.format=='PNG',image);im.verify()
            d=rec['states'][key];real_backend(d,b)
            for obj in d['scene']['sourceFiles']:
                asset=allowed(obj['path']);check(asset and h(asset)==obj['sha256'],obj['path'])
            counts['png']+=1
        check(rec['states'].keys()==rec['images'].keys(),'PNG/run receipt mismatch')
        stats=rec['frameIntervalsMs'];check(all(math.isfinite(x) and x>0 for x in stats),'invalid performance sample')
        summary[group]={'sha256':h(file),'png':len(rec['images']),'hardware':b,
            'clampedSimulationStepSample':{'n':len(stats),'p95_ms':percentile(stats,.95),'worst_ms':max(stats),'over33_4':sum(x>33.4 for x in stats)}}
        k=rec['checks']
        if group=='buildings':
            for row in k['phases']:
                check(len(set(tuple(x) for x in row['positions']))==1 and len(row['liveLayers'])==5,'phase changed location')
                check(all(len(x)<len(y) for x,y in zip(row['liveLayers'],row['liveLayers'][1:])) and row['practiceVisible'],'5 physical stages missing')
            check(k['recommendation']['manual']['mastery'] is None and k['recommendation']['manual']['phase']==1,'planning drove mastery')
            v,w,x=k['liveGeneration']
            check(v['asset']['sha256']==w['asset']['sha256']!=x['asset']['sha256'] and v['anchor']==w['anchor']==x['anchor'],'not same/different physical assembly')
            check(v['model']['choices']!=x['model']['choices'],'only a rename')
            check(k['motion']['sameCamera'] and len(k['motion']['moved'])>0,'no sampled movement')
            check(k['constructionMotion']['before'][0]['local']!=k['constructionMotion']['after'][0]['local'],'static crane')
            check(k['storage']['onlyIsolatedKey'] and k['storage']['sentinelSame'],'write boundary')
        elif group=='offline':
            v=k['offline'];check(v['elapsedWallSecs']>=15 and v['beforeCompleted']+1==v['afterCompleted'] and v['completion']['siteId']=='P-ML-01|E17','offline eligibility')
            check(v['sourceStable'] and v['skipAndTraceNoWrite'],'recovery affected ledger')
            check(v['before']['sentinelSame'] and v['after']['sentinelSame'] and v['after']['onlyIsolatedKey'],'non-demo storage mutated')
            y=k['visualEligibility']
            check(not y['naturalMatrix']['full'] and not y['naturalMatrix']['foundation'],'unverified matrix appeared complete')
            check(y['auditedMatrix']['full'] and y['auditedMatrix']['pendingAuditMarker'] and not y['auditedMatrix']['verifiedFacility'],'pending audit rendered as complete expansion')
            check(y['waitingWest']['waitingStakes'] and not y['waitingWest']['foundation'] and not y['waitingWest']['full'],'pending west displayed construction')
            check(k['weatherSeparate']['before']!=k['weatherSeparate']['after'] and k['weatherSeparate']['persistedUnchanged'],'weather wrote learning state')
            c=k['ceremony'];check(c['skipReplayExitNoWrite'] and c['repeatReloadNoReward'],'ceremony side effect')
            check([i['outcome'] for i in c['outcomes']['items']]==['pass','pass','fail','uncovered'],'wrong results')
            d=k['sharedPractice'];check(d[0]['practice']['facilities'] and not d[1]['practice']['facilities'],'per-domain practice boundary')
        elif group=='ledger':
            rate=k['sameEnergyComparison'];r=rate['rows']
            check(rate['sameInput'] and rate['sameOutput'] and r[0]['inputEnergy']==r[1]['inputEnergy'] and r[0]['elapsedMs']!=r[1]['elapsedMs'] and r[0]['outputResources']==r[1]['outputResources'],'conversion not conserved')
            a=k['decoration'];check(a['duplicateRejected'] and a['oneCost']==18 and len(a['afterStyle']['applications'])==2 and len(a['afterMove']['entities'])==1,'inventory double spend')
            c=k['correction'];check(c['priorStage']==c['historicalStage']==c['recoveredStage']==1 and c['effectiveStage']==0 and c['visualBefore']==c['visualAfter'],'historical visual regression')
    proof=read(A9/'real-construction.json');media=A9/'real-construction.webp';d=riiff(media)
    check(proof['previewSHA256']==h(media) and sum(d)==proof['durationMs'] and proof['noAudio'],'animation evidence changed')
    check(proof['phases']==[2,3] and proof['distinctConstructionPoints']>10,'construction did not move')
    network(proof['network'])
    check(h(A9/'real-render-preview.png')==h(HERE/'results'/'buildings'/'city-with-dynamics.png'),'root shot was edited')
    print(json.dumps({'acceptedRuns':len(GROUPS),'images':counts['png'],'results':summary,
        'silentMotion':{'recordedFrames':proof['capturedFrameCount'],'encodedFrames':len(d),'durationMs':sum(d),'sha256':h(media)}},ensure_ascii=False,indent=1))
if __name__=='__main__':main()
