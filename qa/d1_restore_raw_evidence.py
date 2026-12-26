"""Verify or reassemble the exact D1 CDP ZIPs too large for GitHub.
Default is read-only verification. The original is never recompressed or overwritten.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path, PurePosixPath
import json

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/"docs/v2r/evidence/D1"
MANIFEST=BASE/"raw-archive-chunks.json"

def inside(root, name):
    rel=PurePosixPath(name)
    if rel.is_absolute() or ".." in rel.parts or "\\" in name or not name.startswith("docs/v2r/evidence/D1/"):
        raise ValueError("Invalid evidence path: "+name)
    p=root.joinpath(*rel.parts)
    if not p.resolve().is_relative_to(root.resolve()) or p.is_symlink():
        raise ValueError("Unsafe evidence path: "+name)
    return p

def hash_file(p):
    h=sha256(); n=0
    with p.open("rb") as src:
        while b:=src.read(1024*1024):
            h.update(b);n+=len(b)
    return n,h.hexdigest()

def stream_parts(entry, limit, output=None):
    combined=sha256();total=0
    for i,part in enumerate(entry["parts"],1):
        if part["path"]!=entry["originalPath"]+f".part{i:02d}":raise ValueError("Unexpected part order")
        p=inside(ROOT,part["path"]);n=0;h=sha256()
        with p.open("rb") as src:
            while b:=src.read(1024*1024):
                n+=len(b);h.update(b);total+=len(b);combined.update(b)
                if output is not None:output.write(b)
        if not (0<n<=limit and n==part["bytes"] and h.hexdigest()==part["sha256"]):raise ValueError("Part verification failed: "+part["path"])
    expected=(entry["originalBytes"],entry["originalSHA256"])
    if (total,combined.hexdigest())!=expected:raise ValueError("Original recording verification failed: "+entry["originalPath"])
    return expected

def main():
    parser=ArgumentParser(description=__doc__);group=parser.add_mutually_exclusive_group()
    group.add_argument("--restore",action="store_true",help="Reassemble absent originals in this checkout, never overwrite existing files")
    group.add_argument("--restore-to",type=Path,help="Reassemble into a separate directory, retaining relative evidence paths")
    args=parser.parse_args();manifest=json.loads(MANIFEST.read_text(encoding="utf8"));limit=manifest["maxPartBytes"]
    if not 0<limit<=40*1024*1024:raise ValueError("Unexpected part limit")
    dest=ROOT if args.restore else args.restore_to.resolve() if args.restore_to else None
    if args.restore_to and dest.exists() and not dest.is_dir():raise ValueError("Restore destination is not a directory")
    for entry in manifest["archives"]:
        name=entry["originalPath"]
        if not name.endswith("-raw-screencast.zip") or not entry["parts"]:raise ValueError("Invalid raw archive entry")
        original=inside(ROOT,name);expected=stream_parts(entry,limit)
        if original.exists() and hash_file(original)!=expected:raise ValueError("Existing original differs; not overwritten: "+name)
        if dest is not None:
            target=inside(dest,name)
            if target.exists():
                if hash_file(target)!=expected:raise ValueError("Existing destination differs; not overwritten: "+str(target))
            else:
                target.parent.mkdir(parents=True,exist_ok=True);created=False
                try:
                    with target.open("xb") as out:
                        created=True;stream_parts(entry,limit,out)
                    if hash_file(target)!=expected:raise ValueError("Written original differs: "+name)
                except BaseException:
                    if created and target.is_file() and target.resolve().is_relative_to(dest.resolve()):target.unlink()
                    raise
        print(f"VERIFIED {expected[0]} bytes SHA256 {expected[1]} {name}")
    print(f"Verified {len(manifest['archives'])} exact raw archives; original recordings unchanged.")

if __name__=="__main__":main()
