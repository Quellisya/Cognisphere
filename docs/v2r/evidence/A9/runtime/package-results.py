"""Copy verified-test outputs into A9 evidence without overwriting a prior receipt."""
import argparse,json,shutil
from pathlib import Path
from serve import A9
HERE=Path(__file__).resolve().parent
NAMES=('buildings','offline','ledger','compat')
def copy_inputs(inputs, motion):
    result=HERE/'results'
    if result.exists():raise FileExistsError(result)
    for name,source in zip(NAMES,inputs):
        d=source.resolve(strict=True)
        q=json.loads((d/'capture.json').read_text(encoding='utf-8'))
        if q.get('status')!='accepted' or q.get('group')!=name:raise ValueError(f'Not an accepted {name} capture')
    webp=motion/'real-construction.webp';proof=motion/'real-construction.json'
    if not webp.is_file() or not proof.is_file():raise ValueError('Missing actual construction proof')
    for dst in (A9/'real-render-preview.png',A9/webp.name,A9/proof.name):
        if dst.exists():raise FileExistsError(dst)
    result.mkdir()
    for name,source in zip(NAMES,inputs):
        q=json.loads((source/'capture.json').read_text(encoding='utf-8'))
        sub=result/name;sub.mkdir()
        for leaf in ['capture.json',*[i['file'] for i in q['images'].values()]]:
            if Path(leaf).name!=leaf or (leaf!='capture.json' and not leaf.endswith('.png')):raise ValueError(leaf)
            shutil.copy2(source/leaf,sub/leaf)
    shutil.copy2(result/'buildings'/'city-with-dynamics.png',A9/'real-render-preview.png')
    for p in (webp,proof):shutil.copy2(p,A9/p.name)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for n in NAMES:parser.add_argument('--'+n,required=True,type=Path)
    parser.add_argument('--motion',required=True,type=Path)
    args=parser.parse_args()
    copy_inputs([getattr(args,k) for k in NAMES],args.motion)
