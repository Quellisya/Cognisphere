"""Build (write) or independently verify (check) the case-sensitive A5 byte inventory.
This is an inventory of committed evidence, not a creative gate or a replacement for
new-process .blend/GLB reconstruction. No external dependencies or network requests.
"""
from hashlib import sha256
from pathlib import Path
import argparse
BASE=Path(__file__).resolve().parents[1]
OUT=BASE/'SHA256SUMS.txt'
def current():
    rows=[]
    for p in sorted(BASE.rglob('*'),key=lambda p:p.relative_to(BASE).as_posix()):
        rel=p.relative_to(BASE).as_posix()
        if '__pycache__' in p.parts or rel.endswith(('.pyc','.blend1','.tmp')) or p.is_symlink():
            raise ValueError('temporary, linked, or cached artifact: '+rel)
        if p.is_file() and p!=OUT: rows.append((sha256(p.read_bytes()).hexdigest(),rel))
    return ''.join(h+'  '+rel+'\n' for h,rel in rows).encode('utf8')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('mode',choices=['write','check']);a=parser.parse_args()
    payload=current()
    if a.mode=='write':OUT.write_bytes(payload)
    if not OUT.is_file() or payload!=OUT.read_bytes():raise SystemExit('A5 package or inventory changed; compare actual contents before regenerating.')
    print(f"{len(payload.splitlines())} files (excluding the inventory), index SHA256 {sha256(payload).hexdigest()}")
