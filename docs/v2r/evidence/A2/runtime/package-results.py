"""A2 evidence bundle: original PNGs/raw timing, and a timed silent playback derivative."""
import argparse,hashlib,io,json,sys
from pathlib import Path
from PIL import Image,features
from serve import A2,allowed
IDS=tuple(f'V{i:02}' for i in range(1,13))
HERE=Path(__file__).resolve().parent
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def demand(ok,reason):
    if not ok:raise RuntimeError(str(reason))
def write_new(p,raw):
    demand(p.resolve().is_relative_to((A2/'runtime/results').resolve()),'invalid evidence destination')
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():demand(p.read_bytes()==raw,('refusing to overwrite different bytes',p.name))
    else:
        with p.open('xb') as f:f.write(raw)
def encoded_playback(src,smallest_step_ms=136):
    data=read(src/'frames.json');rows=data['frames'];demand(len(rows)>=24 and data['silent'],'unsupported stream')
    chosen=[];last=-10**9
    for r in rows:
        raw=(src/r['file']).read_bytes();demand(sha(raw)==r['sha256'],r['file'])
        if r['ms']-last>=smallest_step_ms or r is rows[-1]:
            chosen.append((r,raw));last=r['ms']
    images=[];dur=[]
    for k,(r,raw) in enumerate(chosen):
        with Image.open(io.BytesIO(raw)) as im:
            rgb=im.convert('RGB');rgb.thumbnail((682,426),Image.Resampling.LANCZOS)
            frame=Image.new('RGB',(682,426),(6,13,22));frame.paste(rgb,((682-rgb.width)//2,(426-rgb.height)//2))
            images.append(frame)
        dur.append(chosen[k+1][0]['ms']-r['ms'] if k+1<len(chosen) else 800)
    demand(len(images)>1,'capture too short')
    result=io.BytesIO()
    images[0].save(result,format='WEBP',save_all=True,append_images=images[1:],duration=dur,loop=0,quality=74,method=3)
    output=result.getvalue()
    with Image.open(io.BytesIO(output)) as clip:demand(clip.format=='WEBP' and clip.n_frames>1,'bad playback')
    return output,{'rawFrameCount':len(rows),'encodedFrameCount':len(images),'sourceFirstMs':rows[0]['ms'],'sourceLastMs':rows[-1]['ms'],
                   'durationMs':sum(dur),'sourceClock':'CDP composited recording + monotonic timestamps',
                   'audio':False,'format':'timed animated WebP, actual input session','sha256':sha(output),'derivative':True}
def verify_capture(d,name,strict):
    demand(d['ok'] and not any(d['network'][k] for k in ('bad','errors','external','writes')),('invalid capture',name))
    if strict:
        for url,h in d['network']['assets'].items():
            file=allowed(url);demand(file and sha(file.read_bytes())==h,('capture source differs',url))
def pack(args):
    results=HERE/'results'
    index={'schema':'cognisphere.a2.evidence/1','creatorDecision':None,'sections':{},'files':{}}
    def add(rel,raw):
        write_new(results/rel,raw);index['files'][rel]={'bytes':len(raw),'sha256':sha(raw)}
    if args.walk:
        src=args.walk.resolve(strict=True);d=read(src/'capture.json');verify_capture(d,'walk',args.strict)
        walk=src/'journey';audit=read(walk/'walkthrough-evidence.json')
        demand(audit['complete'] and tuple(audit['shots'])==IDS,'walk lacked complete original shots')
        add('walk/capture.json',(src/'capture.json').read_bytes());add('walk/journey.json',(walk/'walkthrough-evidence.json').read_bytes())
        for id in IDS:
            info=audit['shots'][id];raw=(walk/info['file']).read_bytes();demand(sha(raw)==info['pngSha256'],id)
            add(f'walk/{id}.png',raw)
        data,receipt=encoded_playback(walk/'continuous')
        add('walk/continuous.webp',data);add('walk/continuous.raw-index.json',(walk/'continuous'/'frames.json').read_bytes())
        index['sections']['walk']={'viewport':d['viewport'],'screenshots':12,'playback':receipt}
    if args.matrix:
        src=args.matrix.resolve(strict=True);d=read(src/'capture.json');verify_capture(d,'matrix',args.strict)
        d1=read(src/'matrix.json');demand(len(d1['shots'])==36,('missing responsive shots',len(d1['shots'])))
        add('matrix/matrix.json',(src/'matrix.json').read_bytes())
        for key,info in d1['shots'].items():
            file=src/'matrix'/info['file'];raw=file.read_bytes();demand(sha(raw)==info['sha256'],key);add('matrix/'+info['file'],raw)
        index['sections']['matrix']={'sizes':d1['sizes'],'screenshots':36,'inputs':d.get('viewportChecks')}
    if args.benchmark:
        src=args.benchmark.resolve(strict=True);d=read(src/'capture.json');verify_capture(d,'benchmark',args.strict)
        demand(all(not d[k]['error'] and d[k]['frames'] for k in ('locked','adaptive')),'pressure raw needed')
        add('performance/capture.json',(src/'capture.json').read_bytes())
        index['sections']['performance']={k:d[k]['stats'] for k in ('locked','adaptive')}
    if args.review:
        src=args.review.resolve(strict=True);d=read(src/'capture.json');verify_capture(d,'supplemental review',args.strict)
        add('review/capture.json',(src/'capture.json').read_bytes())
        for key,entry in d['images'].items():
            b=(src/entry['path']).read_bytes();demand(sha(b)==entry['sha256'],key);add('review/'+entry['path'],b)
        index['sections']['review']={'checks':d.get('review',{})}
    out=json.dumps(index,ensure_ascii=False,indent=1).encode('utf-8')+b'\n';write_new(results/'index.json',out)
    return {'payloadBytes':sum(x['bytes'] for x in index['files'].values()),'sections':list(index['sections']),'files':len(index['files'])}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('walk','matrix','benchmark','review'):p.add_argument('--'+k,type=Path)
    p.add_argument('--strict',action='store_true')
    print(json.dumps(pack(p.parse_args()),ensure_ascii=False))
