"""Run the two original pixel generators in newly allocated temporary trees."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import argparse,json,shutil,subprocess,sys
from PIL import Image
BASE=Path(__file__).resolve().parents[1]
sha=lambda p:sha256(p.read_bytes()).hexdigest()
def run():
    checks=[]
    for name,relative,expected,outpath,args in [
        ('shared','materials/generate_maps.py','materials','surface',['--out','surface']),
        ('threshold','generic/source/make_threshold.py','generic/textures','generic/textures',[])]:
        src=BASE/relative;exp=BASE/expected
        with TemporaryDirectory(prefix='cognisphere-a5-maps-') as st:
            t=Path(st);f=t/relative;f.parent.mkdir(parents=True);shutil.copy2(src,f)
            arg=[sys.executable,'-B','-X','utf8',str(f),*args];run=subprocess.run(arg,cwd=t,check=True,capture_output=True)
            actual={p.relative_to(t/outpath).as_posix():p for p in (t/outpath).rglob('*.png')};originals={p.relative_to(exp).as_posix():p for p in ([*list((exp/'maps').rglob('*.png')),*list((exp/'variants').rglob('*.png'))] if name=='shared' else exp.rglob('*.png'))}
            if name=='shared':assert len(actual)==28
            else:assert len(actual)==4
            assert set(originals)==set(actual),(set(originals)-set(actual),set(actual)-set(originals))
            records=[]
            for k,p in sorted(actual.items()):
                orig=originals[k];a,b=sha(p),sha(orig)
                with Image.open(p) as i, Image.open(orig) as j:
                    i.load();j.load();assert i.mode==j.mode and i.size==j.size and i.tobytes()==j.tobytes(),k
                    pixels=sha256(i.tobytes()).hexdigest();mode=i.mode;size=list(i.size)
                assert a==b,k
                records.append({'file':k,'byteIdentical':True,'sha256':a,'size':size,'mode':mode,'decodedPixelSHA256':pixels})
            checks.append({'generator':relative,'sourceSha256':sha(src),'inputOtherThanGenerator':False,'countByteAndPixelIdentical':len(records),'files':records})
    return checks
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--out',type=Path);opts=a.parse_args();d=run()
    if opts.out:opts.out.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8')
    print('New temporary trees: '+', '.join(str(f['countByteAndPixelIdentical'])+' original images byte- and pixel-identical for '+f['generator'] for f in d))
