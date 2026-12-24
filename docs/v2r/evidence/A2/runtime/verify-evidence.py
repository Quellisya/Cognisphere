"""A2 independent package verification (no browser, network, or GPU)."""
import hashlib,json,sys
from pathlib import Path
from serve import A2,allowed
IDS=tuple(f'V{i:02}' for i in range(1,13))
R=A2/'runtime/results'
def required(v,msg):
    if not v:raise RuntimeError(str(msg))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
    index=read(R/'index.json')
    required(index['creatorDecision'] is None,'G0 may not be signed by technical automation')
    wanted={'walk','matrix','performance','review','supplement'}
    required(set(index['sections'])==wanted,'incomplete A2 evidence sections')
    for p,d in index['files'].items():
        path=(R/p).resolve(strict=True)
        required(path.is_relative_to(R.resolve()) and path.stat().st_size==d['bytes'] and digest(path)==d['sha256'],p)
    for f in ['walk/capture.json','performance/capture.json','review/capture.json','supplement/capture.json']:
        d=read(R/f);n=d['network']
        required(d['ok'] and not any(n[k] for k in ('errors','external','bad','writes')),f)
        required(d['hardware'] and d['hardware'][0]['tempC']<70 and max(x['tempC'] for x in d['hardware'])<82,f)
        for path,h in n['assets'].items():
            x=allowed(path)
            required(x and digest(x)==h,('source snapshot differs',path))
    walk=read(R/'walk/journey.json');matrix=read(R/'matrix/matrix.json')
    required(walk['complete'] and tuple(walk['shots'])==IDS and len(matrix['shots'])==36,'incomplete browser shots')
    def png(path,expected):
        b=path.read_bytes();required(b[:16]==b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' and (int.from_bytes(b[16:20],'big'),int.from_bytes(b[20:24],'big'))==tuple(expected),path.name)
    for id,x in walk['shots'].items():
        p=R/'walk'/x['file'];png(p,x['viewport'])
        required(digest(p)==x['pngSha256'] and x['buffer']==[2560,1600] and id in IDS,id)
    for _,x in matrix['shots'].items():
        png(R/'matrix'/x['file'],x['viewport'])
        required(digest(R/'matrix'/x['file'])==x['sha256'] and x['buffer']==[2560,1600],x['file'])
    import importlib.util
    spec=importlib.util.spec_from_file_location('a2_integration_supplement',Path(__file__).with_name('capture-supplement.py'))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    supplemental=read(R/'supplement/capture.json')
    supplement_check=mod.verify_receipt(supplemental)
    required(supplement_check==read(R/'supplement/supplement-check.json') and supplement_check==index['sections']['supplement']['summary'],'nested integration supplement differs')
    for item in supplemental['images'].values():
        png(R/'supplement'/item['path'],item['pixels'])
        required(digest(R/'supplement'/item['path'])==item['sha256'] and item['actualGPU']==[2560,1600],'supplement runtime capture mismatch')
    raw=read(R/'performance/capture.json')
    sys.path.insert(0,str(A2/'performance'))
    from audit import audit
    result=audit(raw)
    required(result['runEvidenceInternallyComplete'] and not result['g0CreatorAcceptance'],'performance evidence audit incomplete')
    required(all(result[m]['stats']['minimumFullSecondFps']>=30 for m in ('locked','adaptive')) if 'stats' in result['locked'] else all(raw[m]['stats']['minimumFullSecondFps']>=30 for m in ('locked','adaptive')),'below 30 FPS in strict A2 route')
    checked={'schema':'a2-evidence-verification/1','files':len(index['files']),'screenshots':len(walk['shots'])+len(matrix['shots']),
             'performance':result,'supplement':supplement_check,'creatorDecision':None}
    print(json.dumps(checked,ensure_ascii=False,indent=1))
if __name__=='__main__':main()
