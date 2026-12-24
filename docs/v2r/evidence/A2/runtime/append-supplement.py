"""Append a verified, independent A2 supplement without replacing any original receipt."""
import argparse,hashlib,importlib.util,json,os
from pathlib import Path
from serve import A2,allowed
R=A2/'runtime/results'
ORIGINAL_INDEX='c40ae080c58fbd528709252952834bc2b67f5ecd6161b24bedf737df7e3d2fac'
def need(v,m):
    if not v:raise RuntimeError(str(m))
def digest(b):return hashlib.sha256(b).hexdigest()
def load_verifier():
    spec=importlib.util.spec_from_file_location('a2_integration_supplement',Path(__file__).with_name('capture-supplement.py'))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod.verify_receipt
def append(src):
    old=(R/'index.json').read_bytes();index=json.loads(old);need(index['creatorDecision'] is None,'G0 not signed')
    if 'supplement' not in index['sections']:need(digest(old)==ORIGINAL_INDEX,'original evidence index differs')
    for rel,q in index['files'].items():need(digest((R/rel).read_bytes())==q['sha256'],('prior file differs',rel))
    d=json.loads((src/'capture.json').read_bytes());summary=load_verifier()(d)
    need(summary==json.loads((src/'supplement-check.json').read_bytes()),'post-close independent summary differs')
    for url,h in d['network']['assets'].items():
        p=allowed(url);need(p and digest(p.read_bytes())==h,('served source differs',url))
    files={'capture.json':(src/'capture.json').read_bytes(),'supplement-check.json':(src/'supplement-check.json').read_bytes()}
    for row in d['images'].values():
        f=row['path'];need(Path(f).name==f,'untrusted filename');raw=(src/f).read_bytes();need(digest(raw)==row['sha256'],f)
        files[f]=raw
    folder=R/'supplement';folder.mkdir(exist_ok=True)
    for f,raw in files.items():
        need(len(raw)<100_000_000,'oversized evidence')
        p=folder/f
        if p.exists():need(p.read_bytes()==raw,'refuse replace existing evidence '+f)
        else:
            with p.open('xb') as out:out.write(raw)
        index['files']['supplement/'+f]={'bytes':len(raw),'sha256':digest(raw)}
    index['sections']['supplement']={'screenshots':4,'viewport':d['viewport'],'originalIndexSHA256':ORIGINAL_INDEX,'summary':summary,
                                      'maxTempC':max(x['tempC'] for x in d['hardware'])}
    new=json.dumps(index,ensure_ascii=False,indent=1).encode('utf-8')+b'\n'
    tmp=R/'index.supplement.pending'
    if tmp.exists():need(tmp.read_bytes()==new,'unexpected pending index')
    else:
        with tmp.open('xb') as out:out.write(new)
    os.replace(tmp,R/'index.json')
    return {'index':digest(new),'files':len(index['files']),'totalBytes':sum(x['bytes'] for x in index['files'].values()),
            'supplement':index['sections']['supplement'],'captureSHA256':digest(files['capture.json']),
            'largest':max(index['files'].items(),key=lambda x:x[1]['bytes'])}
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--source',type=Path,required=True)
    print(json.dumps(append(ap.parse_args().source),ensure_ascii=False))
